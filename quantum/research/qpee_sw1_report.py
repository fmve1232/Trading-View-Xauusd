"""QPEE-SW1: the tables of docs/qpee/SWEEP_STUDY_RESULTS.md, generated from the committed result files so no number is
copied by hand. RESEARCH ONLY.

  python -m quantum.research.qpee_sw1_report --results research/results > docs/qpee/SWEEP_STUDY_TABLES.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ENTRIES = ("R1", "R2", "R3", "C1")
NAMES = {"R1": "R1 reversal, market", "R2": "R2 reversal, limit at the level", "R3": "R3 reversal after displacement",
         "C1": "C1 continuation (failed sweep)"}


def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}%"


def num(x, d=3):
    return "–" if x is None else f"{x:+.{d}f}"


def pts(x):
    return "–" if x is None else f"{100 * x:+.1f}"


def ci(b, scale=1.0, d=3, as_pct=False):
    if not b or not b.get("ci95"):
        return "–"
    lo, hi = b["ci95"]
    if as_pct:
        return f"[{100 * lo:+.1f}, {100 * hi:+.1f}]"
    return f"[{lo * scale:+.{d}f}, {hi * scale:+.{d}f}]"


def load(path):
    return json.load(open(path)) if os.path.exists(path) else None


def cell_row(name, c):
    lift = c.get("lift") or {}
    nr, ns = c.get("net_r") or {}, c.get("net_r_per_signal") or {}
    return (f"| {name} | {c.get('signals', '–')} | {pct(c.get('fill_rate'))} | {c.get('taken', c.get('n', '–'))} | "
            f"{c.get('decided', '–')} | {pct(c.get('tp_first'))} | {pct(c.get('control_tp_first'))} | "
            f"{pts(lift.get('mean') if lift else None)} {ci(lift, as_pct=True) if lift else ''} | "
            f"{num(nr.get('mean'))} {ci(nr)} | {num(ns.get('mean'))} | {c.get('status', '')} |")


HEAD = ("| Cell | Signals | Filled | Taken | Decided | TP first | Matched random | Lift (pts, 95%) | Net R / trade (95%) "
        "| Net R / signal | Status |\n|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|")


def partition_tables(res: dict, title: str) -> list:
    out = [f"## {title}", ""]
    ev = res["tables"]["events"]
    out += [f"Events: {ev.get('events')} sweeps; {ev.get('excluded')} excluded ({ev.get('excluded_by_reason')}); "
            f"{ev.get('kept')} kept.", "",
            f"- by level type: {ev.get('kept_by_type')}", f"- by session: {ev.get('kept_by_session')}",
            f"- by side: {ev.get('kept_by_side')}", f"- by year: {ev.get('kept_by_year')}", ""]
    cells = res["tables"]["cells"]
    out += ["### Primary cell: today's cost, 60 s delay, structural stop", "", HEAD]
    for e in ENTRIES:
        for T in ("15", "20"):
            k = f"{e}|{T}|today|60|struct"
            if k in cells:
                out.append(cell_row(f"{e} +{T} s", cells[k]))
    out += ["", "### Sensitivities (descriptive)", "", HEAD]
    for e in ENTRIES:
        for T in ("15", "20"):
            for mode, delay, rule, lab in (("zero", 60, "struct", "zero cost"), ("era", 60, "struct", "era spread"),
                                           ("today", 0, "struct", "0 s delay"), ("today", 180, "struct", "180 s delay"),
                                           ("today", 60, "fixed", "fixed 13 s stop"),
                                           ("today", 60, "usd", "fixed dollars")):
                k = f"{e}|{T}|{mode}|{delay}|{rule}"
                if k in cells:
                    out.append(cell_row(f"{e} +{T} {lab}", cells[k]))
    c5 = (res.get("tables_5m") or {}).get("cells") or {}
    if c5:
        ev5 = res["tables_5m"]["events"]
        out += ["", f"### 5-minute sweeps (descriptive; {ev5.get('kept')} kept events)", "", HEAD]
        for e in ENTRIES:
            for T in ("15", "20"):
                k = f"{e}|{T}|today|60|struct"
                if k in c5:
                    out.append(cell_row(f"5m {e} +{T}", c5[k]))
    idn = res["tables"].get("identity") or {}
    if idn:
        out += ["", "### Entry price and timing against R1 (B37 identity, per signal, missed = 0)", "",
                "| Entry | Fill rate | Per-signal difference (95%) | Price-and-timing term | Abstention term |",
                "|---|---:|---|---:|---:|"]
        for k, v in idn.items():
            if v.get("signals"):
                out.append(f"| {k} | {pct(v['fill_rate'])} | {num(v['per_signal_diff']['mean'])} "
                           f"{ci(v['per_signal_diff'])} | {num(v['price_and_timing_term'])} | {num(v['abstention_term'])} |")
    out += ["", "### Excursions and entry price (primary cells)", "",
            "| Cell | Stop (s) p50 | MFE (s) p50 / p75 | MAE (s) p50 / p75 | Minutes to target p50 | Minutes to stop p50 "
            "| Entry vs immediate fill (s) p50 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for e in ENTRIES:
        for T in ("15", "20"):
            c = cells.get(f"{e}|{T}|today|60|struct") or {}
            g = lambda k, q: (c.get(k) or {}).get(q)  # noqa: E731
            f = lambda x: "–" if x is None else f"{x:.1f}"  # noqa: E731
            out.append(f"| {e} +{T} | {f(g('stop_s', 'p50'))} | {f(g('mfe_s', 'p50'))} / {f(g('mfe_s', 'p75'))} | "
                       f"{f(g('mae_s', 'p50'))} / {f(g('mae_s', 'p75'))} | {f(g('minutes_to_target', 'p50'))} | "
                       f"{f(g('minutes_to_stop', 'p50'))} | {f(g('entry_vs_immediate_s', 'p50'))} |")
    n9 = res.get("ninety") or {}
    b = n9.get("best") or {}
    out += ["", f"**90% question:** highest TP-first rate among {n9.get('cells_scanned')} cells with >= 100 decided: "
            f"{b.get('cell')} at {pct(b.get('tp_first'))} (Wilson 95% {b.get('wilson95')}, n = {b.get('decided')}, "
            f"matched random {pct(b.get('control_tp_first'))}, stop / target {b.get('stop_over_target')}). "
            f"Wording: **{n9.get('wording')}**.", ""]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="research/results")
    a = ap.parse_args(argv)
    r = lambda n: load(os.path.join(a.results, f"qpee_sw1_{n}.json"))  # noqa: E731
    integ, gate, dev, val, sealed = r("integrity"), r("gate"), r("selection"), r("validation"), r("sealed")
    out = ["# QPEE-SW1 result tables (generated)", "",
           "Generated by `quantum/research/qpee_sw1_report.py` from `research/results/qpee_sw1_*.json`. "
           "Units: s = price / 3600 at the sweep bar's close (+15 s = +$15 at $3,600). R = $650 including cost.", ""]
    if integ:
        cov = integ["coverage"]
        out += ["## Data (integrity scan, counts only)", "",
                f"Trading hours cached: {cov.get('cached')} of {cov.get('hours')}. Months with more than 5% of hours "
                f"missing: {integ.get('months_over_5pct_missing') or 'none'}.", "",
                "| Year | Minutes with quotes | Spread p50 (USD) | Crossed | 8-sigma minute moves | Price range | "
                "Gaps > 60 min (weekend / other) |", "|---|---:|---:|---:|---:|---|---|"]
        for y, q in integ["quotes"].items():
            if isinstance(q, dict):
                g = integ["gaps"].get(y) or integ["gaps"].get(str(y)) or {}
                out.append(f"| {y} | {q['minutes']} | {q['spread_usd_p50']:.3f} | {q['crossed']} | {q['moves_over_8sd']} | "
                           f"{q['price_min']:.0f}-{q['price_max']:.0f} | {g.get('weekend')} / {g.get('other')} |")
        out += ["", f"UTC / DST check (least-active hour of 20-23 UTC): {integ.get('dst_check')}", "",
                f"Independent daily closes (GC futures, Yahoo): {integ.get('reference_check')}", ""]
    if gate:
        out += ["## Data gate", "", f"PASS = **{gate['pass']}**", ""]
        for k, v in gate["checks"].items():
            out.append(f"- {k}: ok = {v.get('ok')}; " + "; ".join(f"{a_}: {b_}" for a_, b_ in v.items() if a_ != "ok"))
        out.append("")
    if dev:
        out += partition_tables(dev, "Development 2010-2015 (the only search)")
        out += ["### Selection (frozen before validation)", "",
                "| Entry, target | Chosen rule | Development lower 95% bound of net R |", "|---|---|---:|"]
        for k, v in dev["selection"]["chosen"].items():
            out.append(f"| {k} | {'none (no rule had >= 300 trades)' if not v else ':'.join(str(x) for x in v['rule'])} | "
                       f"{'–' if not v else num(v['dev_lower_net_r'])} |")
        out += ["", "Tercile cut points per entry (development): " + json.dumps(dev["selection"]["cuts"]), ""]
    if val:
        out += partition_tables(val, "Validation 2016-2017 (read once)")
        out += ["### Verdicts (Holm over the carried candidates)", "",
                "| Candidate | Rule | Decided | TP first | Matched random | Lift (95%) | One-sided p | Holm p | "
                "Net R / trade (95%) | Verdict |", "|---|---|---:|---:|---:|---|---:|---:|---|---|"]
        for k, v in val["verdicts"].items():
            lift = v.get("lift") or {}
            out.append(f"| {k} | {':'.join(str(x) for x in v['rule'])} | {v.get('decided')} | {pct(v.get('tp_first'))} | "
                       f"{pct(v.get('control_tp_first'))} | {pts(lift.get('mean'))} {ci(lift, as_pct=True)} | "
                       f"{lift.get('p_one_sided', '–')} | {v.get('holm_p', '–')} | {num((v.get('net_r') or {}).get('mean'))} "
                       f"{ci(v.get('net_r'))} | **{v.get('verdict')}** |")
        out += ["", f"Validation verdict: **{val.get('verdict')}**", ""]
    if sealed:
        out += partition_tables(sealed, "Sealed 2018-2019 (read once)")
        out += [f"Sealed verdict: **{sealed.get('verdict')}**", ""]
    elif val:
        out += ["## Sealed 2018-2019", "", "Not opened: no candidate passed validation (the code's lock).", ""]
    sys.stdout.write("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
