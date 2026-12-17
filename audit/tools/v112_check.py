#!/usr/bin/env python3
"""v112 check: the website's D-19 (Amendment I revision 1, our F-A91) in every Pine engine copy, EXECUTED.

1 structure, all seven engine files (Master, three twins, Brief, Diagnostics, Visuals' MX block): fix_v112.unfix (and,
  for the Master, dow_unfix; for the Diagnostics, the mirror unwrap) gives back the v111 file byte for byte (stamp lines
  aside), so v112 changed only the six requests (+ time_close[1]), the limits, the Has / Valid lines, the six returns and
  the six f_cc3 calls; everything else still reads xxxValid.
2 the Pine lines executed (pine_exec) vs the website's own rule (quantum/features.py on the default branch: macro_current,
  _valid_age, MACRO_CURRENT_BARS, MACRO_STALE_DAYS read from the file), on contiguous bars, for chart 1m..1D and macroTF
  15m..1W, ages swept across each boundary, and a missing feed.
3 positive controls: a 3-bar limit, a 4-day stale limit and a return reading Valid are each detected.
4 the Master's _dowBiasStr() inline: v111 function and v112 inline executed on the same arrays (incl. sums <= 5, ties).
5 the Diagnostics mirror: _dgMirror()'s body is the v111 block's body, line for line, called under the same condition.

Known, documented differences from the website (not hidden, not tested as equal): the Pine reads ONE time per series, the
END of the bar whose close it reads (time_close[1]). The website uses that bar's open + the series' bar length for the
intraday rule (equal except on a session-truncated bar, e.g. the S&P 500's 15:30-16:00 bar on a 1H chart, where the Pine
is stricter by the missing half hour) and the OPEN of the aligned bar for the 5-day limit (equal when the aligned bar
follows the read bar; after a gap the Pine's age is longer, so it is stricter, and only gaps over ~5 days change a verdict).
Usage: python3 audit/tools/v112_check.py"""
import io
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pine_exec as P  # noqa: E402
import fix_v112 as F  # noqa: E402
import fix_v113 as G113  # noqa: E402
import fix_v114 as F114  # noqa: E402

V111 = "a8f09b05"
WEB = "origin/claude/audit-prompt-real-artefacts-nekqv6"
A = "artefacts/XAUUSD_Quantum_5_0_"
FILES = [A + "Master.pine", A + "Strategy.pine", A + "Strategy_OLDGATES.pine", A + "Strategy_CHALLENGER.pine",
         A + "Brief.pine", A + "Diagnostics.pine", "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"]
fails = 0


def report(ok, msg):
    global fails
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {msg}")


def nostamp(s):
    return "\n".join(l for l in s.split("\n") if "BUILD STAMP" not in l)


MIR_HEAD = ("// v112 (F-A92, CE10295): the mirror's cells are drawn by a function (the main body was over its limit with the v112\n"
            "// macro lines); the function body is the v111 block's body, line for line (v112_check.py)\n_dgMirror() =>\n")
MIR_CALL = "\nif barstate.islast and not dgCompact\n    _dgMirror()"


def unmirror(s):
    a = s.index(MIR_HEAD)
    b = s.index(MIR_CALL, a)
    body = s[a + len(MIR_HEAD):b]
    return s[:a] + "if barstate.islast and not dgCompact\n" + body + s[b + len(MIR_CALL):]


print("== 1 structure: v112 = v111 + the D-19 lines only (inverse executed on every engine copy)")
for p in FILES:
    cur = open(p, encoding="utf-8").read()
    old = subprocess.run(["git", "show", f"{V111}:{p}"], capture_output=True, text=True, check=True).stdout
    back = cur
    if p.endswith("Master.pine"):
        back = F.dow_unfix(back)
    if p.endswith("Diagnostics.pine"):
        back = unmirror(back)
    if p.endswith("Visuals.pine"):
        back = F114.unfix(back)   # v114 appended the footprint table (display only)
    back = F.unfix(back)
    # later records-only builds (v113+) retype the typed forward records in Visuals and the Brief: undone here exactly
    for o_, n_ in (G113.V_REC if p.endswith("Visuals.pine") else G113.P_REC if p.endswith("Brief.pine") else []):
        assert back.count(n_) == 1, (p, n_[:60])
        back = back.replace(n_, o_)
    n_has = len(re.findall(r"\b(dxy|yield|silver|eurusd|spx|tips)Has\b", cur))
    n_t = len(re.findall(r"\b_t(DXY|Yield|Silver|EURUSD|SPX|TIPS)\b", cur))
    report(nostamp(back) == nostamp(old) and n_has == 6 * 4 and n_t == 6 * 3,
           f"{p.split('/')[-1]}: inverse == v111 ({'same' if nostamp(back) == nostamp(old) else 'DIFFERENT'}); "
           f"xxxHas {n_has} times (6 x decl, Valid, return, window), _tX {n_t} (6 x request, Has, Valid)")

# ---- 2 executed vs the website's rule
web = subprocess.run(["git", "show", f"{WEB}:quantum/features.py"], capture_output=True, text=True, check=True).stdout
CUR_BARS = float(re.search(r"^MACRO_CURRENT_BARS = ([\d.]+)", web, re.M).group(1))
STALE_D = float(re.search(r"^MACRO_STALE_DAYS = ([\d.]+)", web, re.M).group(1))
assert "return (~np.isnan(read_open)) & ((close_epoch - (read_open + sec)) <= MACRO_CURRENT_BARS * sec)" in web
assert "return (~np.isnan(open_epoch)) & ((close_epoch - open_epoch) <= MACRO_STALE_DAYS * 86400)" in web
assert "if sec is None or sec >= 86400:\n        return _valid_age(al_open, close_epoch)" in web
assert 'F[f"{name}_has"] = _valid_age(al["_open"], close_epoch) & ~np.isnan(al["c1"])' in web


def web_rule(close, read_open, sec):
    """the website: (valid, has) for a contiguous series (aligned open = read open + sec); read_open None = missing"""
    if read_open is None:
        return False, False
    al_open = read_open + sec
    has = close - al_open <= STALE_D * 86400
    valid = has if sec >= 86400 else close - (read_open + sec) <= CUR_BARS * sec
    return valid, has


TF = {"1": 60, "5": 300, "15": 900, "60": 3600, "240": 14400, "D": 86400, "W": 604800}
SER = [(raw, low, kind) for raw, low, kind in F.SER]


def pine_lines(src):
    L = src.split("\n")
    a = next(i for i, l in enumerate(L) if l.startswith("_mxLimM = "))
    out = [L[a], L[a + 1]]
    for raw, low, kind in SER:
        out += [next(l for l in L if l.startswith(f"{low}Has = ")), next(l for l in L if l.startswith(f"{low}Valid = "))]
    return out


def run_case(lines, chart, mtf, ages, present=True):
    """ages: {raw: age in seconds of the read bar's END at the chart bar's close}; returns {low: (valid, has)}"""
    P.BUILTINS["timeframe.in_seconds"] = lambda *a: TF[a[0]] if a else TF[chart]
    close = 1.8e12
    e = P.Env(macroTF=mtf, time_close=close, MACRO_STALE_MAX=2.0, _tipsOn=True)
    for raw, low, kind in SER:
        for k in ("Close",):
            e[low + k] = 1.0 if present else P.NA
        e[low + "StaleCount"] = 0.0
        e[f"_t{raw}"] = close - ages[raw] * 1000.0 if present else P.NA
    for nm in ("_rawDXYFast", "_rawDXYSlow", "_rawYieldFast", "_rawYieldSlow", "_rawSilverEMA", "_rawEURFast",
               "_rawEURSlow", "_rawSPXFast", "_rawSPXSlow", "_rawTIPSFast", "_rawTIPSSlow"):
        e[nm] = 1.0 if present else P.NA
    P.run(lines, e)
    return {low: (bool(e[f"{low}Valid"]), bool(e[f"{low}Has"])) for raw, low, kind in SER}


def sweep(lines, label, control=False):
    rng = random.Random(112)
    bad, n = [], 0
    for chart in ("1", "5", "15", "60", "240", "D"):
        for mtf in ("15", "60", "240", "D", "W"):
            secs = {"M": TF[mtf], "C": TF[chart]}
            for _ in range(60):
                ages = {}
                for raw, low, kind in SER:
                    sec = secs[kind]
                    lims = [CUR_BARS * sec, STALE_D * 86400]
                    b = rng.choice(lims)
                    ages[raw] = max(0.0, b + rng.choice([-1.0, 0.0, 1.0, -0.001 * sec, rng.uniform(-b, b)]))
                got = run_case(lines, chart, mtf, ages)
                for raw, low, kind in SER:
                    sec = secs[kind]
                    want = web_rule(1.8e9, 1.8e9 - ages[raw] - sec, sec)
                    n += 1
                    if got[low] != want:
                        bad.append(f"chart {chart} macroTF {mtf} {low} age {ages[raw]:.0f}s: pine {got[low]} web {want}")
            miss = run_case(lines, chart, mtf, {r: 0.0 for r, _, _ in SER}, present=False)
            for raw, low, kind in SER:
                n += 1
                if miss[low] != (False, False):
                    bad.append(f"missing {low}: {miss[low]}")
    if control:
        return bad, n
    report(not bad, f"{label}: Has / Valid executed == the website's rule (MACRO_CURRENT_BARS {CUR_BARS:g}, "
                    f"MACRO_STALE_DAYS {STALE_D:g}), {n} cases, 6 charts x 5 macroTFs, boundaries +-1 s, missing feed; "
                    f"mismatches {len(bad)}" + "".join("\n        " + b for b in bad[:4]))
    return bad, n


print("== 2 the Pine lines executed vs the website's macro_current / _valid_age")
texts = {p: open(p, encoding="utf-8").read() for p in FILES}
ref = pine_lines(texts[FILES[0]])
for p in FILES:
    L = pine_lines(texts[p])
    if L != ref:
        report(False, f"{p.split('/')[-1]}: its D-19 lines differ from the Master's")
for p in FILES[:1] + FILES[-1:]:
    sweep(pine_lines(texts[p]), p.split("/")[-1])
report(all(pine_lines(texts[p]) == ref for p in FILES), "the 14 D-19 lines are identical in all seven engine copies")

print("== 3 positive controls")
base = pine_lines(texts[FILES[0]])
c1 = [l.replace("2000.0 *", "3000.0 *") for l in base]
c2 = [l.replace("432000000.0", "345600000.0") for l in base]
b1, n1 = sweep(c1, "", control=True)
b2, n2 = sweep(c2, "", control=True)
report(len(b1) > 0, f"a 3-bar intraday limit is caught: {len(b1)} of {n1} cases differ")
report(len(b2) > 0, f"a 4-day stale limit is caught: {len(b2)} of {n2} cases differ")
mut = texts[FILES[0]].replace("spxRet = spxHas and ", "spxRet = spxValid and ", 1)
n_has = len(re.findall(r"\b(dxy|yield|silver|eurusd|spx|tips)Has\b", mut))
report(n_has != 6 * 4, f"a return reading Valid instead of Has is caught by the count in 1 ({n_has}, 24 expected; the "
                       f"inverse alone cannot see it)")

print("== 4 the Master's _dowBiasStr() written out at its call: executed, v111 function vs v112 inline")
fn = [l[4:] for l in F.DOW_FN.rstrip("\n").split("\n")[1:]]
fn[-1] = "_out = " + fn[-1]
inl = [l[8:] for l in F.DOW_INL.rstrip("\n").split("\n") if not l.strip().startswith("//")]
rng = random.Random(5)
bad = n = 0
for _ in range(3000):
    bull = [rng.choice([0.0, 0.0, 1.0, 2.5, rng.uniform(0, 9), 5.0]) for _ in range(8)]
    bear = [rng.choice([0.0, 2.5, 3.0, rng.uniform(0, 9)]) for _ in range(8)]
    on = rng.random() < 0.8
    e1 = P.Env(_dowBull=list(bull), _dowBear=list(bear))
    P.run(fn, e1)
    want = e1["_out"] if on else ""
    e2 = P.Env(_dowBull=list(bull), _dowBear=list(bear), showDowTracker=on)
    P.run(inl, e2)
    n += 1
    bad += e2["_dowStr"] != want
report(bad == 0 and n == 3000, f"_dowStr: {n} cases (sums <= 5 / > 5, ties, tracker off), mismatches {bad}")
M = texts[FILES[0]]
code = "\n".join(l.split("//")[0] for l in M.split("\n"))
report("_dowBiasStr" not in code and M.count("string _dowStr = \"\"\n") == 1,
       "no _dowBiasStr left in the Master's code (only in the comment that names it); one _dowStr")

print("== 5 the Diagnostics mirror")
D = texts[A + "Diagnostics.pine"]
old = subprocess.run(["git", "show", f"{V111}:{A}Diagnostics.pine"], capture_output=True, text=True, check=True).stdout
ob = old[old.index("if barstate.islast and not dgCompact\n    color _hc"):]
ob = ob[:ob.index("\n\n// ---- 11.")].split("\n", 1)[1]
a = D.index(MIR_HEAD) + len(MIR_HEAD)
nb = D[a:D.index(MIR_CALL, a)]
report(ob == nb and D.count("_dgMirror()") == 2,
       f"_dgMirror() body == the v111 block body ({len(nb.splitlines())} lines), called once under the same condition")

print(f"RESULT: {'PASS' if not fails else 'FAIL'} -- Pine lines executed in Python vs the website's code; the request "
      f"semantics (time_close[1] in the requested context) are TradingView's and NOT exercised")
sys.exit(1 if fails else 0)
