#!/usr/bin/env python3
"""v111 (operator, 2026-12-13: "We have developed the website and developed some new rules. Do we need to update our pine
files as well?").

Website since v110 (8dd8f592 -> 5dcd5f2e): no engine change (quantum/engine.py, features.py, config.py, data/market.py,
arm_h3 / arm_h4 untouched; docs/PLATFORM.md has no new D-row; the freeze key is still web.11's). The new work is research
(QPEE-A/B, SW1, NR1, LB1, F4-WF, F4-FP: no candidate passed; the research phase closed with NO VALIDATED EDGE = NO TRADE),
alert delivery (fast lane, ntfy fallback) and site display. Every parity checker passes.

What did change is the website's VERDICT: its H4 5m record (web.11) reached N 285 with t -3.89, so the site's
losingRec(5m) is now TRUE (DO NOW no longer says "wait for a trigger"; the H4 playbook is not for live money). The typed
records were web.11 as of 2026-12-06 05:46 (5m N 34); the checkers read the ledger AS OF that time, so they still passed.
v111 retypes the records as of the ledger at 2026-12-13 11:42 UTC (last trade 2026-12-11 21:19). Records only; no code.
Usage: python3 audit/tools/fix_v111.py (from the repo root), then build_brief.py"""
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
PANEL = "audit/tools/brief_panel.pine"
ASOF = "web.11 live, to 2026-12-13 11:42 UTC"
V_REC = [
    ('lgAsof = input.string("web.11 live, to 2026-12-06 05:46 UTC",', f'lgAsof = input.string("{ASOF}",'),
    ('lgN = input.int(13,', 'lgN = input.int(105,'), ('lgW = input.int(5,', 'lgW = input.int(37,'),
    ('lgMean = input.float(0.1760,', 'lgMean = input.float(-0.0891,'), ('lgSd = input.float(0.9802,', 'lgSd = input.float(0.7293,'),
    ('lgPF = input.float(1.6844,', 'lgPF = input.float(0.7365,'),
    ('lgNote = input.string("web.11 since 2026-12-03 · 5m: N 34, mean +0.20R: too few trades for a verdict",',
     'lgNote = input.string("5m: N 285, mean -0.19R, interval below 0 (LOSING) · the Brief\'s H4 playbook: not for live money",'),
]
P_REC = [
    ('brH4Asof = input.string("web.11 live, to 2026-12-06 05:46 UTC",', f'brH4Asof = input.string("{ASOF}",'),
    ('brH4N5 = input.int(34,', 'brH4N5 = input.int(285,'), ('brH4M5 = input.float(0.1963,', 'brH4M5 = input.float(-0.1876,'),
    ('brH4S5 = input.float(1.1070,', 'brH4S5 = input.float(0.8134,'),
    ('brH4N15 = input.int(13,', 'brH4N15 = input.int(105,'), ('brH4M15 = input.float(0.1760,', 'brH4M15 = input.float(-0.0891,'),
    ('brH4S15 = input.float(0.9802,', 'brH4S15 = input.float(0.7293,'),
    ('brH4N60 = input.int(4,', 'brH4N60 = input.int(22,'), ('brH4M60 = input.float(0.6122,', 'brH4M60 = input.float(-0.1352,'),
    ('brH4S60 = input.float(0.7856,', 'brH4S60 = input.float(0.7853,'),
    ('brH4N240 = input.int(2,', 'brH4N240 = input.int(7,'), ('brH4M240 = input.float(0.4230,', 'brH4M240 = input.float(0.1427,'),
    ('brH4S240 = input.float(0.4971,', 'brH4S240 = input.float(0.3311,'),
    ("// ledger at 2026-12-06 05:46 UTC: 5m N 34, 15m N 13, 1h N 4, 4h N 2.\n",
     "// ledger at 2026-12-06 05:46 UTC: 5m N 34, 15m N 13, 1h N 4, 4h N 2.\n"
     "// v111: no engine change on the website; its 5m record is now LOSING (web.11, N 285, t -3.89), so the site's DO NOW no\n"
     "// longer says \"wait for a trigger\" on 5m. Retyped as of the ledger at 2026-12-13 11:42 UTC: 5m N 285 (losing), 15m N 105\n"
     "// (t -1.25), 1h N 22, 4h N 7.\n"),
]


def stamp(src, txt):
    L = src.split("\n")
    old = L[2]
    assert "BUILD STAMP" in old, old
    body = "// ║  BUILD STAMP — this file last CHANGED in " + txt
    L[2] = body + " " * (len(old) - len(body) - 1) + "║"
    return "\n".join(L)


def apply(src, edits):
    out = src
    for o, n in edits:
        assert out.count(o) == 1, (o[:70], out.count(o))
        out = out.replace(o, n)
    return out


if __name__ == "__main__":
    v = stamp(apply(open(V, encoding="utf-8").read(), V_REC), "v111  (web.11 records to 12-13)")
    p = apply(open(PANEL, encoding="utf-8").read(), P_REC)
    open(V, "w", encoding="utf-8").write(v)
    open(PANEL, "w", encoding="utf-8").write(p)
    print("wrote", V, PANEL)
