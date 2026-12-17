#!/usr/bin/env python3
"""v113 (operator, 2026-12-17: "Give me updated file for trading view").

Website since v112 (5dcd5f2e -> 0f90dae9): no engine change (quantum/ untouched apart from research; no new D-row in
docs/PLATFORM.md, only display rows: terminal design, sideways phone, the 4-hour high / low lines, MT5 tick footprint, the
hourly live-tick check; the freeze key is still web.11's 744b1af2106fd6b4). The forward records grew; the verdicts did not
change: H4 5m N 460, t -4.91 (losing, as in v111); 15m N 151, t -0.84; 1h N 36; 4h N 10; H3 1h N 0 (unchanged).
v113 retypes the records as of the ledger at 2026-12-17 22:04 UTC (last closed trade 21:03). Records only; no code.
Usage: python3 audit/tools/fix_v113.py (from the repo root), then build_brief.py"""
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
PANEL = "audit/tools/brief_panel.pine"
OLD = "web.11 live, to 2026-12-13 11:42 UTC"
ASOF = "web.11 live, to 2026-12-17 22:04 UTC"
V_REC = [
    (f'lgAsof = input.string("{OLD}",', f'lgAsof = input.string("{ASOF}",'),
    ('lgN = input.int(105,', 'lgN = input.int(151,'), ('lgW = input.int(37,', 'lgW = input.int(58,'),
    ('lgMean = input.float(-0.0891,', 'lgMean = input.float(-0.0516,'), ('lgSd = input.float(0.7293,', 'lgSd = input.float(0.7528,'),
    ('lgPF = input.float(0.7365,', 'lgPF = input.float(0.8432,'),
    ('lgNote = input.string("5m: N 285, mean -0.19R, interval below 0 (LOSING)',
     'lgNote = input.string("5m: N 460, mean -0.19R, interval below 0 (LOSING)'),
]
P_REC = [
    (f'brH4Asof = input.string("{OLD}",', f'brH4Asof = input.string("{ASOF}",'),
    ('brH4N5 = input.int(285,', 'brH4N5 = input.int(460,'), ('brH4M5 = input.float(-0.1876,', 'brH4M5 = input.float(-0.1892,'),
    ('brH4S5 = input.float(0.8134,', 'brH4S5 = input.float(0.8269,'),
    ('brH4N15 = input.int(105,', 'brH4N15 = input.int(151,'), ('brH4M15 = input.float(-0.0891,', 'brH4M15 = input.float(-0.0516,'),
    ('brH4S15 = input.float(0.7293,', 'brH4S15 = input.float(0.7528,'),
    ('brH4N60 = input.int(22,', 'brH4N60 = input.int(36,'), ('brH4M60 = input.float(-0.1352,', 'brH4M60 = input.float(-0.1173,'),
    ('brH4S60 = input.float(0.7853,', 'brH4S60 = input.float(0.7807,'),
    ('brH4N240 = input.int(7,', 'brH4N240 = input.int(10,'), ('brH4M240 = input.float(0.1427,', 'brH4M240 = input.float(0.0900,'),
    ('brH4S240 = input.float(0.3311,', 'brH4S240 = input.float(0.3727,'),
    ("// (t -1.25), 1h N 22, 4h N 7.\n",
     "// (t -1.25), 1h N 22, 4h N 7.\n"
     "// v113: no engine change on the website (display only since); retyped as of the ledger at 2026-12-17 22:04 UTC:\n"
     "// 5m N 460 (losing, t -4.91), 15m N 151 (t -0.84), 1h N 36, 4h N 10.\n"),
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
    v = stamp(apply(open(V, encoding="utf-8").read(), V_REC), "v113  (web.11 records to 12-17)")
    p = apply(open(PANEL, encoding="utf-8").read(), P_REC)
    open(V, "w", encoding="utf-8").write(v)
    open(PANEL, "w", encoding="utf-8").write(p)
    print("wrote", V, PANEL)
