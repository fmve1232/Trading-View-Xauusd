#!/usr/bin/env python3
"""v112 (operator, 2026-12-13: "Go ahead with the macro rule build"): the website's D-19 (Amendment I with revision 1,
web.11; our F-A91, the macro stale guard, "website first").

The website (quantum/features.py, macro_current / _valid_age / present):
  * an INTRADAY macro series (DXY, the 10-year factor, silver, EUR/USD, S&P 500, TIPS when intraday) COUNTS at a chart
    bar only while the bar whose close it reads ended within MACRO_CURRENT_BARS = 2 of the series' own bars before the
    chart bar closes: its votes, its momentum and other macro-score terms, its gated weights (S&P 500, EUR/USD), the count
    of valid series and its correlation health. A daily or slower series keeps the 5-day limit (MACRO_STALE_DAYS).
  * the correlation HISTORY (returns and windows, hence the |correlation| weights) still uses every value up to 5 days
    old (revision 1), so one non-current bar does not blank the windows around it.
The Pine before v112: request.security returns the last value however old (gaps_off), so the S&P 500's last cash-session
close voted through the night and the weekend (website audit G-07: > 8 h old on 47.5% of 15m bars).

v112, in every engine copy (Master, the three twins, Brief / Diagnostics by rebuild) and Visuals' MX block (verbatim):
  1 each of the six requests also returns time_close[1]: the END of the bar whose close it reads (same context, same
    lookahead as the value);
  2 xxxHas = the old validity AND that bar ended at most 5 days before this chart bar closes (the website's *_has);
    xxxValid = xxxHas AND it ended within 2 of the series' own bars (macroTF for DXY / 10Y / TIPS, the chart timeframe for
    silver / EUR/USD / S&P 500; 5 days when that timeframe is a day or longer) = the website's *_valid;
  3 the returns and the correlation windows read xxxHas; everything else keeps reading xxxValid (votes, momentum, score
    terms, weights, valid count, correlation health, displays, SMT).
Usage: python3 audit/tools/fix_v112.py (from the repo root), then build_brief.py and build_diag.py"""
import re

A = "artefacts/XAUUSD_Quantum_5_0_"
M = A + "Master.pine"
V = "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"
TWINS = [A + "Strategy.pine", A + "Strategy_OLDGATES.pine", A + "Strategy_CHALLENGER.pine"]

SER = [("DXY", "dxy", "M"), ("Yield", "yield", "M"), ("Silver", "silver", "C"), ("EURUSD", "eurusd", "C"),
       ("SPX", "spx", "C"), ("TIPS", "tips", "M")]
RET = {"dxy": "dxyRet", "yield": "yieldRet", "silver": "silverRet", "eurusd": "eurRet", "spx": "spxRet", "tips": "tipsRet"}
DAY5 = "432000000"     # 5 days in ms (MACRO_STALE_DAYS)


def edits(src):
    out = []
    for raw, low, _ in SER:
        line = next(l for l in src.split("\n") if l.startswith(f"[_raw{raw},"))
        new = line.replace("] = request.security(", f", _t{raw}] = request.security(", 1)
        i = new.index("[close[1],")
        j = new.index("], barmerge", i)
        new = new[:j] + ", time_close[1]" + new[j:]
        out.append((line + "\n", new + "\n"))
        vline = next(l for l in src.split("\n") if l.startswith(f"{low}Valid = "))
        expr = vline[len(f"{low}Valid = "):]
        lim = "_mxLimM" if _ == "M" else "_mxLimC"
        head = ""
        if low == "dxy":
            head = ("// v112 (the website's D-19, Amendment I; F-A91): a macro value COUNTS (xxxValid: votes, score terms, weights,\n"
                    "// the valid count, correlation health) only while the bar whose close it reads ended within 2 of the series'\n"
                    "// own bars (5 days on D and above); the correlation HISTORY reads xxxHas (ended at most 5 days ago).\n"
                    f"_mxLimM = timeframe.in_seconds(macroTF) >= 86400 ? {DAY5}.0 : 2000.0 * timeframe.in_seconds(macroTF)\n"
                    f"_mxLimC = timeframe.in_seconds() >= 86400 ? {DAY5}.0 : 2000.0 * timeframe.in_seconds()\n")
        newv = (head + f"{low}Has = {expr} and time_close - _t{raw} <= {DAY5}.0\n"
                f"{low}Valid = {low}Has and time_close - _t{raw} <= {lim}\n")
        out.append((vline + "\n", newv))
        r = RET[low]
        rline = next(l for l in src.split("\n") if l.startswith(f"{r} = {low}Valid and "))
        out.append((rline + "\n", rline.replace(f"{r} = {low}Valid and ", f"{r} = {low}Has and ", 1) + "\n"))
        cline = next(l for l in src.split("\n") if re.match(rf"^\[corrGold\w+_30, .*\] = f_cc3\(\w+, {r}, {low}Valid,", l))
        out.append((cline + "\n", cline.replace(f", {r}, {low}Valid,", f", {r}, {low}Has,", 1) + "\n"))
    return out


def apply(src, ed):
    out = src
    for o, n in ed:
        assert out.count(o) == 1, (o[:70], out.count(o))
        out = out.replace(o, n)
    return out


def stamp(src, txt):
    L = src.split("\n")
    old = L[2]
    assert "BUILD STAMP" in old, old
    body = "// ║  BUILD STAMP — this file last CHANGED in " + txt
    L[2] = body + " " * (len(old) - len(body) - 1) + "║"
    return "\n".join(L)


def fix(src):
    return apply(src, edits(src))


def unfix(src):
    """the exact inverse of fix() (code; stamps are ignored by its users)"""
    out = src
    a = out.index("// v112 (the website's D-19, Amendment I; F-A91)")
    b = out.index("_mxLimC = ", a)
    b = out.index("\n", b) + 1
    out = out[:a] + out[b:]
    for raw, low, kind in SER:
        lim = "_mxLimM" if kind == "M" else "_mxLimC"
        m = re.search(rf"^{low}Has = (.*) and time_close - _t{raw} <= {DAY5}\.0\n{low}Valid = {low}Has and time_close - _t{raw} <= {lim}\n",
                      out, re.M)
        out = out[:m.start()] + f"{low}Valid = {m.group(1)}\n" + out[m.end():]
        out = re.sub(rf"(?m)^(\[_raw{raw},.*?), _t{raw}\] = request\.security\(", rf"\1] = request.security(", out)
        out = re.sub(rf"(?m)^(\[_raw{raw},.*?), time_close\[1\]\], barmerge", r"\1], barmerge", out)
        r = RET[low]
        out = out.replace(f"{r} = {low}Has and ", f"{r} = {low}Valid and ", 1).replace(f", {r}, {low}Has,", f", {r}, {low}Valid,", 1)
    return out


# ---- Master only (tokens): _dowBiasStr() written out at its only call. A function called once counts twice in the
# compiled total (F-A66); the v112 lines need the room. Same text: the function's last line `_res := _res != "" ? _res :
# ""` is the identity, and its locals are renamed so they shadow nothing (v112_check executes both).
DOW_FN = """_dowBiasStr() =>
    string[] _names = array.from("", "Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")
    string _res = ""
    for _d = 2 to 6
        float _b = array.get(_dowBull, _d)
        float _r = array.get(_dowBear, _d)
        float _tot = _b + _r
        if _tot > 5.0
            string _pct = str.tostring(int(_b / _tot * 100.0))
            _res := _res + array.get(_names, _d) + _pct + " "
    _res := _res != "" ? _res : ""
    _res

"""
DOW_CALL = '        string _dowStr = showDowTracker ? _dowBiasStr() : ""\n'
DOW_INL = """        // v112 (tokens): _dowBiasStr() written out at its only call (a function called once counts twice); same text
        string _dowStr = ""
        if showDowTracker
            _dwNames = array.from("", "Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")
            for _dwD = 2 to 6
                _dwB = array.get(_dowBull, _dwD)
                _dwTot = _dwB + array.get(_dowBear, _dwD)
                if _dwTot > 5.0
                    _dowStr := _dowStr + array.get(_dwNames, _dwD) + str.tostring(int(_dwB / _dwTot * 100.0)) + " "
"""


def dow_fix(src):
    return apply(src, [(DOW_FN, ""), (DOW_CALL, DOW_INL)])


def dow_unfix(src):
    i = src.index("float vdK = volDelta50 / 1000.0\n")
    out = apply(src, [(DOW_INL, DOW_CALL)])
    return out[:i] + DOW_FN + out[i:]


def master(src):
    return stamp(dow_fix(fix(src)), "v112  (macro values only while current: D-19)")


if __name__ == "__main__":
    texts = {M: "v112  (macro values only while current: D-19)", V: "v112  (MX: macro values only while current)",
             TWINS[0]: "v112  (macro values only while current: D-19)", TWINS[1]: "v112  (macro values only while current: D-19)",
             TWINS[2]: "v112  (challenger H1; macro current: D-19)"}
    out = {}
    for p, t in texts.items():
        s = open(p, encoding="utf-8").read()
        n = fix(s)
        assert unfix(n) == s, ("not invertible", p)
        if p == M:
            n = dow_fix(n)
            assert unfix(dow_unfix(n)) == s, ("not invertible", p)
        out[p] = stamp(n, t)
    for p, s in out.items():
        open(p, "w", encoding="utf-8").write(s)
    print("wrote", ", ".join(out))
