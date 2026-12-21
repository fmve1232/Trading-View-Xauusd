"""QPEE-SQ1 result tables, generated from the committed result files (no number typed by hand). RESEARCH ONLY.

  python -m quantum.research.qpee_sq1_report --results research/results > docs/qpee/SQ1_TABLES.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys

STEP = {"S1": "S1, first previous-day high / low touch", "S2": "S2, London takes the Asia high / low",
        "S3": "S3, New York takes the London high / low"}
KIND = {"sweep": "sweep, reversal (R1)", "break": "breakout, continuation (E0)"}
WHICH = {"cond": "the sequence", "all": "every day", "not": "days outside the sequence"}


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


def diff(b, scale=100.0, fmt="{:+.1f}"):
    if not b or b.get("diff") is None:
        return "–"
    lo, hi = b["ci95"]
    return f"{fmt.format(scale * b['diff'])} [{fmt.format(scale * lo)}, {fmt.format(scale * hi)}]"


def wil(w):
    return "–" if not w else f"{100 * w[0]:.1f}–{100 * w[1]:.1f}%"


def cand_label(key: str) -> str:
    st, k = key.split("-")
    return f"{STEP[st]}: {KIND['sweep' if k == 'SW' else 'break']}"


def part(res: dict, title: str) -> list:
    t = res["tables"]
    c = t["counts"]
    h = res["code_sha256"]
    out = [f"## {title}", "",
           "Code " + ", ".join(f"{k} `{v}`" for k, v in h.items()) +
           f"; loaded years {res['loaded_years']}; minute files `{res['input_sha256']}`, content `{res['minutes_content_sha256']}`.",
           "", "### How often the sequence happened (counts)", "",
           f"Trading days with a previous day: {c['days']}; the open inside the middle half (C1): {c['c1_days']} "
           f"({pct(c['c1_days'] / c['days'] if c['days'] else None)}); previous day with no range: {c['flat_previous_day']}.", "",
           "| Step | Days with a typed touch | Beyond both (left out) | Exactly at the level (left out) | No touch | In the sequence |",
           "|---|---|---|---|---|---|"]
    for st in ("S1", "S2", "S3"):
        out.append(f"| {STEP[st]} | {c[st + '_touch']} | {c[st + '_both']} | {c[st + '_at']} | {c[st + '_none']} | {c[st + '_cond']} |")
    out += ["", "| Step and event | Every day | In the sequence | Excluded in the sequence | Excluded by reason (every day) |",
            "|---|---|---|---|---|"]
    for k, e in t["events"].items():
        st, kind = k.split("-")
        by = ", ".join(f"{a} {b}" for a, b in e["excluded_by_reason"].items()) or "–"
        out.append(f"| {STEP[st]}: {kind} | {e['all_days']} | {e['sequence']} | {e['excluded_sequence']} | {by} |")
    out += ["", "### Registered candidates at +10 s (Holm over the candidates listed)", "",
            "| Candidate | Decided | Target first [Wilson 95%] | Matched random | Stop size alone | Lift, points [95%] | "
            "One-sided p | Holm p | Net R / trade [95%] | Detectable lift (pts) | Verdict |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        md = v.get("mde_lift")
        hp = v.get("holm_p")
        out.append(f"| {cand_label(k)} | {v.get('decided')} | {pct(v.get('tp_first'))} [{wil(v.get('wilson95'))}] | "
                   f"{pct(v.get('control_tp_first'))} | {pct(v.get('no_info_tp_first'))} | {pts(v.get('lift'))} | "
                   f"{(v.get('lift') or {}).get('p_one_sided', '–')} | {'–' if hp is None else f'{hp:.3g}'} | "
                   f"{rr(v.get('net_r'))} | {'–' if md is None else f'{100 * md:.1f}'} | **{v.get('verdict')}** |")
    out += ["", "### Every cell: the sequence, every day, and the days outside it", "",
            "| Step and entry | Target | Days | Decided | Target first | Matched random | Stop size alone | Lift, points [95%] | Net R / trade [95%] |",
            "|---|---|---|---|---|---|---|---|---|"]
    for k, v in t.get("cells", {}).items():
        sk, T, which = k.split("|")
        st, kind = sk.split("-")
        out.append(f"| {st} {KIND[kind]} | +{T} s | {WHICH[which]} | {v.get('decided', 0)} | {pct(v.get('tp_first'))} | "
                   f"{pct(v.get('control_tp_first'))} | {pct(v.get('no_info_tp_first'))} | {pts(v.get('lift'))} | {rr(v.get('net_r'))} |")
    out += ["", "### The sequence's own effect at +10 s (the sequence minus the days outside it, days resampled jointly)", "",
            "| Step and entry | Target first, points [95%] | Net R / trade [95%] |", "|---|---|---|"]
    for k, v in t.get("sequence_effect", {}).items():
        sk = k.split("|")[0]
        st, kind = sk.split("-")
        out.append(f"| {st} {KIND[kind]} | {diff(v.get('tp_first'))} | {diff(v.get('net_r'), 1.0, '{:+.3f}')} |")
    n = res.get("ninety") or {}
    b = n.get("best")
    out += ["", "### 90%", "",
            (f"The highest target-first rate among {n.get('cells_scanned')} sequence cells with at least 100 decided trades: "
             f"{pct(b['tp_first'])} ({b['cell']}, {b['decided']} decided, Wilson {wil(b.get('wilson95'))}; matched random "
             f"{pct(b.get('control_tp_first'))}; stop size alone {pct(b.get('no_info_tp_first'))}). " if b else
             "No sequence cell has 100 decided trades. ") + f"**{n.get('wording')}.**", "",
            f"**Verdict of this partition:** {res.get('verdict')}", ""]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="research/results")
    a = ap.parse_args(argv)
    out = ["# QPEE-SQ1 tables", "", "Generated by `quantum/research/qpee_sq1_report.py` from the result files; nothing here is "
           "typed by hand. Registration: `research/registrations/QPEE-SQ1.json`. Units: s = price / 3600 at the event bar's "
           "close (+10 s = $10 at $3,600). R = the $650 risk unit including today's FundedNext cost.", ""]
    dev = os.path.join(a.results, "qpee_sq1_development.json")
    if not os.path.exists(dev):
        print("Not run yet: no development result.")
        return 1
    out += part(json.load(open(dev)), "Development 2010–2019 (descriptive: decides only whether 2009 is opened)")
    test = os.path.join(a.results, "qpee_sq1_test.json")
    gate = os.path.join(a.results, "qpee_sq1_gate2009.json")
    if os.path.exists(test):
        out += part(json.load(open(test)), "Test 2009 (never read before; read once)")
    elif os.path.exists(gate):
        g = json.load(open(gate))
        out += ["## Test 2009", "", f"Not run: the 2009 data gate did not pass ({json.dumps(g.get('checks'))}).", ""]
    else:
        out += ["## Test 2009", "", "Not run: no candidate passed on development, so 2009 stays sealed (registration).", ""]
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
