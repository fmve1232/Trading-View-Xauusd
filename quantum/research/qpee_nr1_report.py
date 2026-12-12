"""QPEE-NR1 result tables, generated from the committed result files (no number copied by hand). RESEARCH ONLY.

  python -m quantum.research.qpee_nr1_report --results research/results > docs/qpee/NR1_TABLES.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys

FAM = {"NR": ["E0", "W15", "W30", "W60"], "PB": ["B100", "B200", "B300", "B400", "B500", "B618", "B786"], "CD": ["R1", "C1"]}
LABEL = {"E0": "E0 immediate (60 s)", "W15": "W15 no retest for 15 min", "W30": "W30 no retest for 30 min",
         "W60": "W60 no retest for 60 min", "B100": "limit 10%", "B200": "limit 20%", "B300": "limit 30%",
         "B400": "limit 40%", "B500": "limit 50%", "B618": "limit 61.8%", "B786": "limit 78.6%",
         "R1": "CD sweep reversal", "C1": "CD sweep continuation"}
HZ = ["15", "30", "60", "240", "session"]


def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}%"


def pts(x):
    return "–" if x is None else f"{100 * x:+.1f}"


def num(x, d=3):
    return "–" if x is None else f"{x:+.{d}f}"


def ci(b, scale=1.0, d=3, as_pts=False):
    if not b or not b.get("ci95"):
        return ""
    lo, hi = b["ci95"]
    return f"[{100 * lo:+.1f}, {100 * hi:+.1f}]" if as_pts else f"[{lo * scale:+.{d}f}, {hi * scale:+.{d}f}]"


def retest_block(r: dict, title: str) -> list:
    out = [f"#### {title} ({r.get('events')} breakouts)", "",
           "| Horizon | P(no retest) [Wilson 95%] | Matched pseudo-level, P(no touch) | Lift (pts) [95%] |", "|---|---|---|---|"]
    for H in HZ:
        e = r.get(H) or {}
        w = e.get("wilson95") or [None, None]
        lift = e.get("lift") or {}
        lab = f"{H} min" if H != "session" else "rest of session"
        out.append(f"| {lab} | {pct(e.get('p_no_retest'))} [{pct(w[0])}, {pct(w[1])}] | {pct(e.get('control_p_no_touch'))} | "
                   f"{pts(lift.get('mean'))} {ci(lift, as_pts=True)} |")
    q = r.get("minutes_to_retest")
    if q:
        out += ["", f"Minutes to the first retest (breakouts retested within 24 h): p25 {q['p25']:.1f}, p50 {q['p50']:.1f}, "
                f"p75 {q['p75']:.1f}, p90 {q['p90']:.1f}."]
    return out + [""]


def retest_compact(groups: list) -> list:
    out = ["| Group | Breakouts | " + " | ".join(f"{h} min" if h != "session" else "rest of session" for h in HZ) + " |",
           "|---|---|" + "---|" * len(HZ)]
    for name, r in groups:
        cells = []
        for H in HZ:
            e = r.get(H) or {}
            lift = e.get("lift") or {}
            cells.append(f"{pct(e.get('p_no_retest'), 0)} ({pts(lift.get('mean'))} {ci(lift, as_pts=True)})")
        out.append(f"| {name} | {r.get('events')} | " + " | ".join(cells) + " |")
    return out + ["", "Cell: share of breakouts with no retest (lift over the matched pseudo-level, points, 95% day-cluster "
                  "bootstrap).", ""]


def _d(x: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(x.items(), key=lambda kv: -kv[1])) or "none"


def part(res: dict, title: str) -> list:
    t = res["tables"]
    out = [f"## {title}", "", f"Code `{res['code_sha256']}` (uses QPEE-SW1 `{res['sw1_code_sha256']}`); minute files "
           f"`{res['input_sha256']}`, content `{res.get('minutes_content_sha256')}`.", ""]
    for kind, e in t.get("events", {}).items():
        out.append(f"- {'Breakouts' if kind == 'break' else 'Sweeps'}: {e['events']} events, {e['excluded']} excluded "
                   f"({_d(e['excluded_by_reason'])}), {e['kept']} kept; by level: {_d(e['kept_by_type'])}"
                   + (f"; with no leg for the bands: {e['no_leg']}" if kind == "break" else ""))
    out += ["", "### Q1: does price come back to a broken level?", ""]
    rt = t.get("retest", {})
    if rt.get("all"):
        out += retest_block(rt["all"], "All breakouts")
        cuts = rt.get("cuts") or {}
        out += [f"#### By level and by breakout-bar tercile (cut points from development: distance / ATR "
                f"{[round(x, 3) for x in cuts.get('dist_atr', [])]}, body share {[round(x, 3) for x in cuts.get('body', [])]})", ""]
        out += retest_compact([(f"Level {ty}", r) for ty, r in sorted(rt.get("by_type", {}).items())] +
                              [(k.replace("dist_atr", "distance/ATR").replace("body", "body share"), r)
                               for k, r in rt.get("by_feature", {}).items()])
    out += ["### Q2–Q4: entries (+15 s / +20 s before −13 s, or SW1's structural stop for CD; today's cost)", "",
            "| Entry | T | Signals | Filled | Decided | Target first | Matched random | Lift (pts) [95%] | Net R / trade [95%] | Net R / signal | Status |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for fam, ents in FAM.items():
        for e in ents:
            for T in ("15", "20"):
                c = t["cells"].get(f"{e}|{T}") or {}
                lift = c.get("lift") or {}
                nr, ns = c.get("net_r") or {}, c.get("net_r_per_signal") or {}
                out.append(f"| {LABEL[e]} | +{T} | {c.get('signals')} | {pct(c.get('fill_rate'))} | {c.get('decided')} | "
                           f"{pct(c.get('tp_first'))} | {pct(c.get('control_tp_first'))} | {pts(lift.get('mean'))} "
                           f"{ci(lift, as_pts=True)} | {num(nr.get('mean'))} {ci(nr)} | {num(ns.get('mean'))} | {c.get('status', '')} |")
    out += ["", "### Against immediate entry E0, per signal (missed = 0)", "",
            "| Entry | T | Fill rate | Per-signal difference [95%] | Price-and-timing term | Abstention term | Fill vs E0 (s), p50 |",
            "|---|---|---|---|---|---|---|"]
    for k, v in t.get("identity", {}).items():
        if not v.get("signals"):
            continue
        e, T = k.split("|")
        imp = ((t["cells"].get(k) or {}).get("entry_vs_immediate_s") or {}).get("p50")
        out.append(f"| {LABEL[e]} | +{T} | {pct(v['fill_rate'])} | {num(v['per_signal_diff']['mean'])} {ci(v['per_signal_diff'])} | "
                   f"{num(v['price_and_timing_term'])} | {num(v['abstention_term'])} | {'–' if imp is None else f'{imp:+.2f}'} |")
    out += ["", "### Verdicts (Holm within each family)", "",
            "| Candidate | Family | Decided | Target first | Random | Lift [95%] | One-sided p | Holm p | Net R / trade [95%] | Verdict |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        lift = v.get("lift") or {}
        out.append(f"| {k} | {v.get('family')} | {v.get('decided')} | {pct(v.get('tp_first'))} | {pct(v.get('control_tp_first'))} | "
                   f"{pts(lift.get('mean'))} {ci(lift, as_pts=True)} | {lift.get('p_one_sided', '–')} | "
                   f"{'–' if v.get('holm_p') is None else round(v['holm_p'], 4)} | {num((v.get('net_r') or {}).get('mean'))} "
                   f"{ci(v.get('net_r'))} | **{v.get('verdict')}** |")
    n9 = res.get("ninety") or {}
    b = n9.get("best") or {}
    w9 = b.get("wilson95") or [None, None]
    out += ["", (f"90%: highest target-first among the {n9.get('cells_scanned')} cells with at least 100 decided trades: "
                 f"{b.get('cell')} {pct(b.get('tp_first'))} (Wilson {pct(w9[0])} to {pct(w9[1])}; matched random "
                 f"{pct(b.get('control_tp_first'))}). " if b else "90%: no cell has 100 decided trades. ")
            + f"**{n9.get('wording')}**.", ""]
    if res.get("verdict"):
        out += [f"**Partition verdict: {res['verdict']}**", ""]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="research/results")
    a = ap.parse_args(argv)
    out = ["# QPEE-NR1 result tables (generated)", "",
           "Generated by `quantum/research/qpee_nr1_report.py` from `research/results/qpee_nr1_*.json`. "
           "s = price / 3600 at the breakout bar's close. R = $650 including cost.", ""]
    for name, title in (("development", "Development 2010–2015 (descriptive)"), ("validation", "Validation 2016–2017 (the test)"),
                        ("sealed", "Sealed 2018–2019")):
        p = os.path.join(a.results, f"qpee_nr1_{name}.json")
        if os.path.exists(p):
            out += part(json.load(open(p)), title)
        elif name == "sealed":
            vp = os.path.join(a.results, "qpee_nr1_validation.json")
            why = ("not run yet: validation has no result" if not os.path.exists(vp) else
                   "not opened: no candidate passed validation (the code's lock)"
                   if not any(v.get("verdict") == "PASS" for v in json.load(open(vp))["verdicts"].values()) else
                   "no result file")
            out += ["## Sealed 2018–2019", "", why[0].upper() + why[1:] + ".", ""]
    sys.stdout.write("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
