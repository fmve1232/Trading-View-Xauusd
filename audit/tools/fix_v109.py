#!/usr/bin/env python3
"""v109 (operator, 2026-11-30: "We have updated our site. Do we need to update the pine files?"; chosen: follow all three
website engine fixes). The website (system of record, A7) changed its engine twice since v102 and recorded the
differences from the Pine as docs/PLATFORM.md D-14 .. D-17. The Pine now follows the three rule fixes:

D-14 (Amendment F1, IA-05 = our F-A88, "website first, then the Pine follows"): the weekly high / low accumulators
     skipped the first bar of every trading day except the week's first; PWH / PWL understated the previous week's
     range (4h replay: 270 of 1,106 bars, up to $30.29). Fix = the website's: on a new day that is not a new week the
     week's extremes take this bar too (quantum/engine.py, commit 0120ae4e). Master, the three twins (Brief /
     Diagnostics by rebuild) and Visuals' own copy.
D-15 (Amendment F2 / F3 / F3b, IA-02 / IA-04): the calibration veto (_calVeto) and the negative-EV veto no longer block a
     signal; both stay computed and shown (the cross-check's "P✗", the plan's EV). tqVeto = the TQ floor (the risk lock
     is still folded in below, unchanged). The race-grid EV no longer enters trade quality (its 0.10 term; the "-F"
     basis tag goes with it, as on the website). quantum/engine.py, commits 1b4bd14c and cfa56db0. Master + twins.
D-17 (Amendment G2): with "Invert Yield Logic" on (a ZN1! futures price), the 10-year momentum term uses the negated
     rate of change, so rising yields score against gold. With the default TVC:US10Y (inversion off) nothing changes.
     Master, twins, Visuals' MX block (v88_check: verbatim).
D-16 (Amendment G1, the website's 10-year source ZN=F) is NOT followed: TradingView carries TVC:US10Y, the series the
     website lacks a free source for; the Pine keeps it (the website's own reason for the difference).
RECORDS: the website restarted at web.9 (2026-11-30 08:23:29 UTC, key 0302b60eab39b86c:944ec2fd008cdde7); its H4 verdict
     reads losingRec(current) OR losingRec(archived = the Amendment F key 1f88aad357497da4:4440d52587f5cc6b,
     2026-11-15 11:46 -> 2026-11-30 08:23). The current records are empty, so the archived ones are typed (Brief: H4 per
     timeframe, 5m losing N 471 t -3.85; Visuals: H4 15m, H3 1H = the current N 0).
Usage: python3 audit/tools/fix_v109.py (from the repo root), then build_brief.py and build_diag.py"""
A = "artefacts/XAUUSD_Quantum_5_0_"
M = A + "Master.pine"
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
TWINS = [A + "Strategy.pine", A + "Strategy_OLDGATES.pine", A + "Strategy_CHALLENGER.pine"]
PANEL = "audit/tools/brief_panel.pine"

WK_OLD = ("        nyWeeklyHigh := high\n"
          "        nyWeeklyLow := low\n"
          "else\n")
WK_NEW = ("        nyWeeklyHigh := high\n"
          "        nyWeeklyLow := low\n"
          "    else\n"
          "        // v109 (F-A88 = the website's D-14 / IA-05, Amendment F1): a new day that is not a new week belongs to the\n"
          "        // week too; its first bar was left out of the week's high / low (PWH / PWL understated, up to $30 on 4h)\n"
          "        nyWeeklyHigh := math.max(nz(nyWeeklyHigh, high), high)\n"
          "        nyWeeklyLow := math.min(nz(nyWeeklyLow, low), low)\n"
          "else\n")
RP_OLD = "ratePressure = znROC\n"
RP_NEW = ("// v109 (the website's D-17, Amendment G2): a futures price (Invert Yield Logic on) falls when yields rise, so the\n"
          "// momentum term is negated with it; off (TVC:US10Y, the default) this is znROC, unchanged\n"
          "ratePressure = invertYield ? -znROC : znROC\n")
TQ_FC_HEAD = "    // Q5.2-F4: forecast alignment — analog 1R expectancy in the plan's direction.\n"
TQ_FC_END = "        _tqSum += _tqFc * 0.10\n        _tqW += 0.10\n"
VETO_OLD = "bool tqVeto = (effTqMinCot > 0 and tradeQuality < effTqMinCot) or (not na(planExpectancy) and planExpectancy < 0.0) or _calVeto\n"
VETO_NEW = ("// v109 (the website's D-15, Amendment F2 / F3): the calibration veto and the negative-EV veto no longer block -- the\n"
            "// p is uncalibrated (34.9% won vs 62.5% predicted on 43 forward trades, F-A78) and the EV rests on the same race\n"
            "// grid. Both stay computed and shown (the cross-check's P✗, the plan's EV); only the TQ floor (and the risk lock,\n"
            "// folded in below) blocks. OLD: ... or (not na(planExpectancy) and planExpectancy < 0.0) or _calVeto\n"
            "bool tqVeto = (effTqMinCot > 0 and tradeQuality < effTqMinCot)\n")
HASFC_OLD = "    bool _tqHasFc = not na(planExpectancy)\n"
BASIS_OLD = '    string tqBasis = (_tqHasHist ? "" : "-H") + (_tqHasFc ? "" : "-F")\n'
BASIS_NEW = ('    // v109 (D-15, Amendment F3b): no "-F" tag -- the EV is not part of trade quality any more\n'
             '    string tqBasis = _tqHasHist ? "" : "-H"\n')


def tq_fc(src):
    """the EV term of trade quality, from its header comment to its weight line, as one text (identical in every copy)"""
    a = src.index(TQ_FC_HEAD)
    b = src.index(TQ_FC_END, a) + len(TQ_FC_END)
    return src[a:b]


def tq_fc_new(old):
    return ("    // v109 (the website's D-15, Amendment F3b): the race-grid EV no longer enters trade quality (it fed the TQ floor);\n"
            "    // the term below is kept as the record, commented out. planExpectancy is still computed and shown.\n"
            + "".join("    // " + l[4:] + "\n" if l.startswith("    ") else "// " + l + "\n" for l in old.rstrip("\n").split("\n")))


def apply(src, edits):
    out = src
    for o, n in edits:
        assert out.count(o) == 1, (o[:70], out.count(o))
        if "BUILD STAMP" in o:
            assert len(o) == len(n), ("stamp width", len(o), len(n))
        out = out.replace(o, n)
    return out


def engine(src, stamp):
    fc = tq_fc(src)
    return apply(src, [(WK_OLD, WK_NEW), (RP_OLD, RP_NEW), (fc, tq_fc_new(fc)), (HASFC_OLD, ""), (BASIS_OLD, BASIS_NEW),
                       (VETO_OLD, VETO_NEW), stamp])


ST = {
    M: ("// ║  BUILD STAMP — this file last CHANGED in v108  (run time: H2 VP, quantiles)   ║",
        "// ║  BUILD STAMP — this file last CHANGED in v109  (website F + G rules)          ║"),
    V: ("// ║  BUILD STAMP — this file last CHANGED in v108  (H2 VP where it is read)       ║",
        "// ║  BUILD STAMP — this file last CHANGED in v109  (web.9 records; PWH; 10Y inv)  ║"),
    TWINS[0]: ("// ║  BUILD STAMP — this file last CHANGED in v108  (quantile copy native)         ║",
               "// ║  BUILD STAMP — this file last CHANGED in v109  (website F + G rules)          ║"),
    TWINS[1]: ("// ║  BUILD STAMP — this file last CHANGED in v108  (quantile copy native)         ║",
               "// ║  BUILD STAMP — this file last CHANGED in v109  (website F + G rules)          ║"),
    TWINS[2]: ("// ║  BUILD STAMP — this file last CHANGED in v108  (challenger H1; quantiles)     ║",
               "// ║  BUILD STAMP — this file last CHANGED in v109  (challenger H1; web F + G)     ║"),
}

ASOF = "web.8 F archived, 2026-11-15 to 2026-11-30 08:23 UTC"
V_REC = [
    ('lgAsof = input.string("web.8 live, to 2026-11-14 00:55 UTC",', f'lgAsof = input.string("{ASOF}",'),
    ('lgN = input.int(95,', 'lgN = input.int(171,'),
    ('lgW = input.int(40,', 'lgW = input.int(70,'),
    ('lgMean = input.float(-0.0153,', 'lgMean = input.float(-0.0698,'),
    ('lgSd = input.float(0.9362,', 'lgSd = input.float(0.8104,'),
    ('lgPF = input.float(0.9549,', 'lgPF = input.float(0.8084,'),
    ('lgNote = input.string("5m: N 334, mean -0.17R, interval below 0 · the Brief\'s H4 playbook: not for live money",',
     'lgNote = input.string("5m: N 471, mean -0.14R, interval below 0 · the Brief\'s H4 playbook: not for live money",'),
    ('lg2Note = input.string("no 1H trade yet · 5m reported: N 12, mean -0.41R (-0.99 … +0.16): not enough trades yet",',
     'lg2Note = input.string("web.9 since 2026-11-30: no 1H trade yet · F key: 1H N 1, 5m N 9 (mean +0.62R): not enough trades yet",'),
]
P_REC = [
    ('brH4Asof = input.string("web.8 live, to 2026-11-14 00:55 UTC",', f'brH4Asof = input.string("{ASOF}",'),
    ('brH4N5 = input.int(334,', 'brH4N5 = input.int(471,'), ('brH4M5 = input.float(-0.1669,', 'brH4M5 = input.float(-0.1428,'),
    ('brH4S5 = input.float(0.8605,', 'brH4S5 = input.float(0.8054,'),
    ('brH4N15 = input.int(95,', 'brH4N15 = input.int(171,'), ('brH4M15 = input.float(-0.0153,', 'brH4M15 = input.float(-0.0698,'),
    ('brH4S15 = input.float(0.9362,', 'brH4S15 = input.float(0.8104,'),
    ('brH4N60 = input.int(29,', 'brH4N60 = input.int(42,'), ('brH4M60 = input.float(0.1164,', 'brH4M60 = input.float(-0.2875,'),
    ('brH4S60 = input.float(1.0691,', 'brH4S60 = input.float(0.6878,'),
    ('brH4N240 = input.int(13,', 'brH4N240 = input.int(9,'), ('brH4M240 = input.float(-0.0295,', 'brH4M240 = input.float(0.5779,'),
    ('brH4S240 = input.float(0.8399,', 'brH4S240 = input.float(0.9159,'),
    ("// are not losing under either key and the live one is typed. brief_trace.py 7 recomputes them as of that time.\n",
     "// are not losing under either key and the live one is typed. brief_trace.py 7 recomputes them as of that time.\n"
     "// v109: the website restarted at web.9 (Amendment G, 2026-11-30 08:23:29 UTC); the current records are empty, so the\n"
     "// archived ones (the Amendment F key, 2026-11-15 11:46 -> 2026-11-30 08:23) are typed: 5m is losing (N 471, t -3.85);\n"
     "// 15m (N 171, t -1.13), 1h (N 42 < 50) and 4h (N 9) are not.\n"),
]


def master(src):
    return engine(src, ST[M])


def unengine(src):
    """The exact inverse of engine() on the code (stamps are ignored by its users): used by refactor_check's arm check."""
    a = src.index("    // v109 (the website's D-15, Amendment F3b): the race-grid EV no longer enters trade quality")
    b = src.index("    //     _tqW += 0.10\n", a) + len("    //     _tqW += 0.10\n")
    body = src[a:b].split("\n")[2:-1]
    old_fc = "".join(("    " + l[7:] if l.startswith("    // ") else l[3:]) + "\n" for l in body)
    out = src[:a] + old_fc + src[b:]
    return apply(out, [(WK_NEW, WK_OLD), (RP_NEW, RP_OLD), (BASIS_NEW, BASIS_OLD), (VETO_NEW, VETO_OLD),
                       ("    bool _tqHasHist = oOosNeff >= 10\n", "    bool _tqHasHist = oOosNeff >= 10\n" + HASFC_OLD)])


def twin(path, src):
    return engine(src, ST[path])


def visuals(src):
    return apply(src, [(WK_OLD, WK_NEW), (RP_OLD, RP_NEW), ST[V]] + V_REC)


def panel(src):
    return apply(src, P_REC)


if __name__ == "__main__":
    out = {M: master(open(M, encoding="utf-8").read()), V: visuals(open(V, encoding="utf-8").read()),
           PANEL: panel(open(PANEL, encoding="utf-8").read())}
    for p in TWINS:
        out[p] = twin(p, open(p, encoding="utf-8").read())
    for p, s in out.items():
        open(p, "w", encoding="utf-8").write(s)
    print("wrote", ", ".join(out))
