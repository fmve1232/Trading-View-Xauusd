"""QPEE-LB1 result tables, generated from the committed result files (no number typed by hand). RESEARCH ONLY.

  python -m quantum.research.qpee_lb1_report --results research/results > docs/qpee/LB1_TABLES.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ENTRY = {"R1": "sweep, enter at once", "R1T": "sweep, at once, with trend", "H2C": "sweep + H2 confirmation bar",
         "H2CT": "sweep + H2 confirmation, with trend", "E0": "breakout, enter at once", "E0T": "breakout, at once, with trend"}
TYPES = ("PMH", "PML", "PWH", "PWL", "PDH", "PDL", "SWH", "SWL")


def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}%"


def pts(b):
    if not b or b.get("mean") is None:
        return "–"
    lo, hi = b.get("ci95") or (None, None)
    return f"{100 * b['mean']:+.1f}" + (f" [{100 * lo:+.1f}, {100 * hi:+.1f}]" if lo is not None else "")


def rr(b):
    if not b or b.get("mean") is None:
        return "–"
    lo, hi = b.get("ci95") or (None, None)
    return f"{b['mean']:+.3f}" + (f" [{lo:+.3f}, {hi:+.3f}]" if lo is not None else "")


def label(key: str) -> str:
    if key.startswith("LEAD:"):
        return "previous-week-high breakout, at once (LEAD)"
    grp, rest = key.split("-", 1)
    e, T = rest.split("|")
    return f"{grp.lower()} {ENTRY[e]}, +{T}"


def part(res: dict, title: str) -> list:
    t = res["tables"]
    out = [f"## {title}", "",
           f"Code `{res['code_sha256']}` (QPEE-SW1 `{res['sw1_code_sha256']}`, QPEE-NR1 `{res['nr1_code_sha256']}`); "
           f"loaded years {res['loaded_years']}; minute files `{res['input_sha256']}`, content `{res['minutes_content_sha256']}`; "
           f"{t.get('trading_days')} trading days.", "", "### Events", "",
           "| Kind | Group | Events | Excluded | Kept | Per trading day | Kept by level |", "|---|---|---|---|---|---|---|"]
    for k, e in t.get("events", {}).items():
        kind, grp = k.split(":")
        by = ", ".join(f"{a} {b}" for a, b in sorted(e["kept_by_type"].items(), key=lambda x: -x[1]))
        out.append(f"| {kind} | {grp} | {e['events']} | {e['excluded']} | {e['kept']} | {e['per_trading_day']:.2f} | {by} |")
    out += ["", "### Registered candidates (Holm within each family)", "",
            "| Candidate | Family | Decided | Target first | Matched random | Lift, points [95%] | One-sided p | Holm p | "
            "Net R / trade [95%] | Detectable lift (pts) | Verdict |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        md = v.get("mde_lift")
        out.append(f"| {label(k)} | {v['family']} | {v.get('decided')} | {pct(v.get('tp_first'))} | "
                   f"{pct(v.get('control_tp_first'))} | {pts(v.get('lift'))} | {(v.get('lift') or {}).get('p_one_sided', '–')} | "
                   f"{'–' if v.get('holm_p') is None else round(v['holm_p'], 4)} | {rr(v.get('net_r'))} | "
                   f"{'–' if md is None else f'{100 * md:.1f}'} | **{v.get('verdict')}** |")
    out += ["", "### Every cell, including +10 s (reported, decides nothing)", "",
            "| Cell | Signals | Taken | Decided | Target first | Matched random | Lift [95%] | Net R / trade [95%] | "
            "Net R / signal | Stop (s), p50 | MFE (s), p50 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, c in t.get("cells", {}).items():
        out.append(f"| {label(k)} | {c.get('signals')} | {c.get('taken_n')} | {c.get('decided')} | {pct(c.get('tp_first'))} | "
                   f"{pct(c.get('control_tp_first'))} | {pts(c.get('lift'))} | {rr(c.get('net_r'))} | "
                   f"{rr({'mean': (c.get('net_r_per_signal') or {}).get('mean')})} | "
                   f"{'–' if not c.get('stop_s') else round(c['stop_s']['p50'], 1)} | "
                   f"{'–' if not c.get('mfe_s') else round(c['mfe_s']['p50'], 1)} |")
    out += ["", "### By level, +15 s (both groups; descriptive)", "",
            "| Entry | " + " | ".join(TYPES) + " |", "|---|" + "---|" * len(TYPES)]
    for e in ENTRY:
        cells = []
        for ty in TYPES:
            c = t.get("by_type", {}).get(f"{e}|15|{ty}")
            cells.append("–" if not c or not c.get("decided") else
                         f"{pct(c.get('tp_first'), 0)} vs {pct(c.get('control_tp_first'), 0)} (n {c['decided']})")
        out.append(f"| {ENTRY[e]} | " + " | ".join(cells) + " |")
    out += ["", "Cell: target first vs matched random (decided trades).", "", "### By session, +15 s (descriptive)", "",
            "| Entry | Asia | London | New York | late |", "|---|---|---|---|---|"]
    for e in ENTRY:
        cells = []
        for ses in ("asia", "london", "new_york", "late"):
            c = t.get("by_session", {}).get(f"{e}|15|{ses}")
            cells.append("–" if not c or not c.get("decided") else
                         f"{pct(c.get('tp_first'), 0)} vs {pct(c.get('control_tp_first'), 0)} (n {c['decided']})")
        out.append(f"| {ENTRY[e]} | " + " | ".join(cells) + " |")
    n9 = res.get("ninety") or {}
    b = n9.get("best") or {}
    w9 = b.get("wilson95") or [None, None]
    out += ["", (f"90%: highest target-first among the {n9.get('cells_scanned')} cells (+15 / +20) with at least 100 decided "
                 f"trades: {label(b['cell'])} {pct(b.get('tp_first'))} (Wilson {pct(w9[0])} to {pct(w9[1])}; matched random "
                 f"{pct(b.get('control_tp_first'))}). " if b else "90%: no cell has 100 decided trades. ")
            + f"**{n9.get('wording')}**.", ""]
    if res.get("verdict"):
        out += [f"**Verdict of the test years: {res['verdict']}**", ""]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="research/results")
    a = ap.parse_args(argv)
    out = ["# QPEE-LB1 result tables (generated)", "",
           "Generated by `quantum/research/qpee_lb1_report.py` from `research/results/qpee_lb1_*.json`. "
           "s = price / 3600 at the event bar's close. R = $650 including cost. Lift = target-first minus matched random.", ""]
    for name, title in (("test", "Test 2018–2019 (decides; read once)"), ("development", "Development 2010–2017 (descriptive)")):
        p = os.path.join(a.results, f"qpee_lb1_{name}.json")
        out += part(json.load(open(p)), title) if os.path.exists(p) else [f"## {title}", "", "Not run yet.", ""]
    sys.stdout.write("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
