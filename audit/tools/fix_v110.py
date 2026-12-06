#!/usr/bin/env python3
"""v110 (operator, 2026-12-06: "We have updated these sites. Do we need to update our pine files as well?"; chosen:
"Records + costs now, macro rule next").

Website changes since v109 (docs/PLATFORM.md):
  * web.10, Amendment H, D-18 (2026-12-02): the website's daily bars are now the New York 17:00 session -- what the Pine
    already reads ("the difference from v32 is removed, not added"). Nothing to change here.
  * web.11, Amendment I, D-19 (2026-12-03): an intraday macro series counts only while current. NOT in this build (the
    operator chose a separate build, so its run-time cost on the free plan's 20 s is measured on its own).
  * D-20 (Amendment I): the engine's costs are the operator's broker's: spread $0.37, commission $6 per lot (slippage
    $0.20 and the off-session floor $0.50 unchanged). FOLLOWED: the input defaults in every copy (Master, the three twins,
    Brief / Diagnostics by rebuild, Visuals' "as in the Master" copies), and the strategy() cash constant re-derived by
    the twins' own formula: 6 / 100 / 2 + (0.37 + 2 x 0.20) / 2 = 0.03 + 0.385 = 0.415 per side (was 0.385), in all four
    strategy files (Treatment, OLDGATES, CHALLENGER, H2) so the A/B stays identical. A value saved on the chart is kept.
  * RECORDS: the website restarted at web.10 (2026-12-02 21:09) and web.11 (2026-12-03 21:52 UTC, key
    744b1af2106fd6b4:fd1bc3030895d77e). Its H4 verdict reads web.11 (current) OR web.10 (archived); neither is losing, so
    the current web.11 records as of the ledger at 2026-12-06 05:46 UTC are typed.
Usage: python3 audit/tools/fix_v110.py (from the repo root), then build_brief.py and build_diag.py"""
A = "artefacts/XAUUSD_Quantum_5_0_"
M = A + "Master.pine"
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
TWINS = [A + "Strategy.pine", A + "Strategy_OLDGATES.pine", A + "Strategy_CHALLENGER.pine"]
H2 = A + "Strategy_H2.pine"
PANEL = "audit/tools/brief_panel.pine"

COST = [
    ('spreadCost = input.float(0.3, "Spread Cost (points)", minval=0.0, maxval=5.0, step=0.1,',
     'spreadCost = input.float(0.37, "Spread Cost (points)", minval=0.0, maxval=5.0, step=0.01,'),
    ('commissionL = input.float(7.0, "Commission per Lot (USD, round turn) [BROKER CONFIG]", minval=0.0, maxval=50.0, step=0.5,',
     'commissionL = input.float(6.0, "Commission per Lot (USD, round turn) [BROKER CONFIG]", minval=0.0, maxval=50.0, step=0.5,'),
]
COST_V = [
    ('spreadCost = input.float(0.3, "Spread Cost (points), as in the Master", minval=0.0, maxval=5.0, step=0.1,',
     'spreadCost = input.float(0.37, "Spread Cost (points), as in the Master", minval=0.0, maxval=5.0, step=0.01,'),
    ('commissionL = input.float(7.0, "Commission per Lot (USD, round turn), as in the Master",',
     'commissionL = input.float(6.0, "Commission per Lot (USD, round turn), as in the Master",'),
]
STRAT = [
    ("commission_value=0.385, slippage=0)", "commission_value=0.415, slippage=0)"),
    ("//                        = 7 / 100 / 2 + (0.30 + 0.40) / 2 = 0.035 + 0.35 = 0.385 per side\n",
     "//                        = 7 / 100 / 2 + (0.30 + 0.40) / 2 = 0.035 + 0.35 = 0.385 per side   (to v109)\n"
     "//   v110 (the website's D-20, Amendment I: the operator's broker, spread $0.37, commission $6 per lot):\n"
     "//                        = 6 / 100 / 2 + (0.37 + 0.40) / 2 = 0.03 + 0.385 = 0.415 per side\n"),
]

ASOF = "web.11 live, to 2026-12-06 05:46 UTC"
V_REC = [
    ('lgAsof = input.string("web.8 F archived, 2026-11-15 to 2026-11-30 08:23 UTC",', f'lgAsof = input.string("{ASOF}",'),
    ('lgN = input.int(171,', 'lgN = input.int(13,'), ('lgW = input.int(70,', 'lgW = input.int(5,'),
    ('lgMean = input.float(-0.0698,', 'lgMean = input.float(0.1760,'), ('lgSd = input.float(0.8104,', 'lgSd = input.float(0.9802,'),
    ('lgPF = input.float(0.8084,', 'lgPF = input.float(1.6844,'),
    ('lgNote = input.string("5m: N 471, mean -0.14R, interval below 0 · the Brief\'s H4 playbook: not for live money",',
     'lgNote = input.string("web.11 since 2026-12-03 · 5m: N 34, mean +0.20R: too few trades for a verdict",'),
    ('lg2Note = input.string("web.9 since 2026-11-30: no 1H trade yet · F key: 1H N 1, 5m N 9 (mean +0.62R): not enough trades yet",',
     'lg2Note = input.string("web.11 since 2026-12-03: no 1H trade yet · 15m N 1 (-1.14R): not enough trades yet",'),
]
P_REC = [
    ('brH4Asof = input.string("web.8 F archived, 2026-11-15 to 2026-11-30 08:23 UTC",', f'brH4Asof = input.string("{ASOF}",'),
    ('brH4N5 = input.int(471,', 'brH4N5 = input.int(34,'), ('brH4M5 = input.float(-0.1428,', 'brH4M5 = input.float(0.1963,'),
    ('brH4S5 = input.float(0.8054,', 'brH4S5 = input.float(1.1070,'),
    ('brH4N15 = input.int(171,', 'brH4N15 = input.int(13,'), ('brH4M15 = input.float(-0.0698,', 'brH4M15 = input.float(0.1760,'),
    ('brH4S15 = input.float(0.8104,', 'brH4S15 = input.float(0.9802,'),
    ('brH4N60 = input.int(42,', 'brH4N60 = input.int(4,'), ('brH4M60 = input.float(-0.2875,', 'brH4M60 = input.float(0.6122,'),
    ('brH4S60 = input.float(0.6878,', 'brH4S60 = input.float(0.7856,'),
    ('brH4N240 = input.int(9,', 'brH4N240 = input.int(2,'), ('brH4M240 = input.float(0.5779,', 'brH4M240 = input.float(0.4230,'),
    ('brH4S240 = input.float(0.9159,', 'brH4S240 = input.float(0.4971,'),
    ("// 15m (N 171, t -1.13), 1h (N 42 < 50) and 4h (N 9) are not.\n",
     "// 15m (N 171, t -1.13), 1h (N 42 < 50) and 4h (N 9) are not.\n"
     "// v110: restarts at web.10 (Amendment H, 2026-12-02 21:09) and web.11 (Amendment I, 2026-12-03 21:52 UTC); the verdict\n"
     "// reads web.11 OR web.10, neither losing (web.10's 1h t -4.01 has N 5 < 50), so the web.11 records are typed as of the\n"
     "// ledger at 2026-12-06 05:46 UTC: 5m N 34, 15m N 13, 1h N 4, 4h N 2.\n"),
]
STAMP_TXT = {M: "v110  (broker costs: D-20)", V: "v110  (web.11 records; broker costs)",
             TWINS[0]: "v110  (broker costs: D-20)", TWINS[1]: "v110  (broker costs: D-20)",
             TWINS[2]: "v110  (challenger H1; broker costs)", H2: "v110  (broker cost constant: D-20)"}


def stamp(src, txt):
    L = src.split("\n")
    old = L[2]
    assert "BUILD STAMP" in old, old
    body = "// ║  BUILD STAMP — this file last CHANGED in " + txt
    assert len(body) < len(old) - 1, "stamp too long"
    L[2] = body + " " * (len(old) - len(body) - 1) + "║"
    return "\n".join(L)


def apply(src, edits):
    out = src
    for o, n in edits:
        assert out.count(o) == 1, (o[:70], out.count(o))
        out = out.replace(o, n)
    return out


def master(src):
    return stamp(apply(src, COST), STAMP_TXT[M])


def twin(path, src):
    return stamp(apply(src, COST + STRAT), STAMP_TXT[path])


def untwin(src):
    """the exact inverse of twin()'s code edits (stamps are ignored by its users)"""
    return apply(src, [(n, o) for o, n in COST + STRAT])


def h2arm(src):
    return stamp(apply(src, STRAT), STAMP_TXT[H2])


def visuals(src):
    return stamp(apply(src, COST_V + V_REC), STAMP_TXT[V])


def panel(src):
    return apply(src, P_REC)


if __name__ == "__main__":
    out = {M: master(open(M, encoding="utf-8").read()), V: visuals(open(V, encoding="utf-8").read()),
           H2: h2arm(open(H2, encoding="utf-8").read()), PANEL: panel(open(PANEL, encoding="utf-8").read())}
    for p in TWINS:
        out[p] = twin(p, open(p, encoding="utf-8").read())
    for p, s in out.items():
        open(p, "w", encoding="utf-8").write(s)
    print("wrote", ", ".join(out))
