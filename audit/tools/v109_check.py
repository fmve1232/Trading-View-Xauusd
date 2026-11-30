#!/usr/bin/env python3
"""v109: the Pine follows the website's engine fixes D-14 / D-15 / D-17 (docs/PLATFORM.md, Amendments F and G).

  1 D-17, EXECUTED from each copy's own lines (Master, the three twins, Visuals' MX block): the 10-year momentum term
    msRate's yield part for invertYield off (TVC:US10Y, the default: unchanged, +5 when the yield falls) and on (a
    ZN1! price: +5 when the PRICE rises = the yield falls) -- the website's G2 rule; control: the pre-v109 line scores
    a rising futures price (falling yields... wrong way round) with the wrong sign
  2 D-15 in every engine copy: tqVeto has no EV / calibrated-P term, the cross-check still shows P✗ (shadow flag), the
    EV term of trade quality is a comment, tqBasis has no "-F" (decision_check executes the veto, formula_trace the
    absence of the EV term)
  3 D-14 in every level copy: the week takes the first bar of a new day (level_check executes it bar by bar on real and
    generated bars against the calendar-true week)
  4 D-16 is NOT followed (TradingView has TVC:US10Y): the yield symbol default stays TVC:US10Y, invertYield false
Usage: python3 audit/tools/v109_check.py"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pine_exec as P  # noqa: E402

A = "artefacts/XAUUSD_Quantum_5_0_"
ENG = {n: A + n + ".pine" for n in ("Master", "Strategy", "Strategy_OLDGATES", "Strategy_CHALLENGER", "Brief", "Diagnostics")}
VIS = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
fails = 0


def report(ok, msg):
    global fails
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {msg}")


def code_line(src, start):
    return next(l.split("//")[0].rstrip() for l in src.split("\n") if l.startswith(start))


def yield_part(lines, inv, roc):
    e = P.Env(invertYield=inv, znROC=roc, yieldValid=True, eurusdValid=False, dxyValid=True, eurusdROC=0.0)
    P.run(lines, e)
    return e["msRate"]


bad, n = [], 0
for name, path in list(ENG.items()) + [("Visuals", VIS)]:
    s = open(path, encoding="utf-8").read()
    lines = [code_line(s, "ratePressure = "), code_line(s, "ratePressureUp = "), code_line(s, "ratePressureDown = "),
             code_line(s, "msRate = ")]
    for roc in (-0.5, -0.05, 0.0, 0.05, 0.5):
        for inv in (False, True):
            n += 1
            yld_change = -roc if inv else roc            # the YIELD's direction: a futures price moves the other way
            want = 5.0 if yld_change < -0.1 else -5.0 if yld_change > 0.1 else 0.0
            got = yield_part(lines, inv, roc)
            if got != want:
                bad.append((name, inv, roc, got, want))
old = ["ratePressure = znROC", "ratePressureUp = ratePressure > 0.1", "ratePressureDown = ratePressure < -0.1",
       code_line(open(ENG["Master"], encoding="utf-8").read(), "msRate = ")]
ctl = yield_part(old, True, 0.5)
report(not bad and ctl == -5.0, f"1 D-17 executed in 7 copies, {n} cases: the 10-year term follows the YIELD's direction, inverted "
       f"for a futures price ({len(bad)} wrong{'' if not bad else ' ' + str(bad[:2])}); control: the pre-v109 line scores a rising "
       f"T-note price (falling yields) {ctl:+.0f} instead of +5")

ok2 = []
for name, path in ENG.items():
    s = open(path, encoding="utf-8").read()
    veto = code_line(s, "bool tqVeto = ")
    ok2.append(veto == "bool tqVeto = (effTqMinCot > 0 and tradeQuality < effTqMinCot)"
               and 'string tqBasis = _tqHasHist ? "" : "-H"' in s
               and not any("_tqHasFc" in l.split("//")[0] for l in s.split("\n") if not l.lstrip().startswith("//")))
m = open(ENG["Master"], encoding="utf-8").read()
shadow = '_calVeto ? "P✗"' in m
report(all(ok2) and shadow, f"2 D-15 in all {len(ENG)} engine copies (tqVeto = the TQ floor, no -F tag): {sum(ok2)}; the "
       f"calibrated-P flag still shown on the Master's cross-check ({shadow})")

wk = "    else\n"
want_wk = ("        nyWeeklyHigh := math.max(nz(nyWeeklyHigh, high), high)\n        nyWeeklyLow := math.min(nz(nyWeeklyLow, low), low)\nelse\n")
ok3 = {name: open(p, encoding="utf-8").read().count(want_wk) == 1 for name, p in list(ENG.items()) + [("Visuals", VIS)]}
report(all(ok3.values()), f"3 D-14 in all 7 level copies (the week takes the first bar of a new day): {ok3}")

d16 = all(re.search(r'yieldSymbol = input\.symbol\("TVC:US10Y"', open(p, encoding="utf-8").read()) and
          re.search(r'invertYield = input\.bool\(false', open(p, encoding="utf-8").read())
          for p in list(ENG.values()) + [VIS])
report(d16, "4 D-16 not followed: TVC:US10Y stays the 10-year input, Invert Yield Logic off, in every copy")
print(f"RESULT: {'PASS' if not fails else 'FAIL'} -- Pine lines executed / read in Python; TradingView runtime NOT exercised")
sys.exit(1 if fails else 0)
