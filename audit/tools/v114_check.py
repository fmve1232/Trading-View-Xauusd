#!/usr/bin/env python3
"""v114 check: Visuals' FOOTPRINT TABLE (free plan), EXECUTED from the Pine text against independent Python references.

1 structure: the block (audit/tools/ft_block_v114.pine) is the END of Visuals (fix_v114.unfix gives v113 back), its request
  asks for 1-minute data only while the table is ON, and nothing outside the block reads its values (display only).
2 the 1-minute proxy: each candle's intrabars spread evenly over the rows their high-low touched, up / down / half by the
  minute's direction, the auto row size = the website's rule (smallest step showing ATR in <= 12 rows); random candles.
3 the live recorder (varip): a simulated tick stream over several realtime bars, incl. a bundled update (volume +3), an
  unchanged price (keeps the previous direction), a price move with no volume (counts 1), the partial first candle and
  the column cap; vs a reference.
4 the drawing: every cell is "down × up" of the column's source (live when recorded, else proxy), the row window holds
  the last close and at most `rows` rows, POC gold, the delta sign, the live marks ● / ◐.
5 positive controls: a direction rule without the zero-tick carry, and a proxy that puts each minute at its close (the
  pre-v114 engine's binning), are each detected.
Usage: python3 audit/tools/v114_check.py"""
import math
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pine_exec as P  # noqa: E402
import fix_v114 as F  # noqa: E402

V = open("artefacts/XAUUSD_Quantum_5_5_Visuals.pine", encoding="utf-8").read()
B = F.BLOCK
fails = 0


def report(ok, msg):
    global fails
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  {msg}")


# ---- 1 structure
prev = subprocess.run(["git", "log", "--format=%h", "-n", "1", "--", "artefacts/XAUUSD_Quantum_5_5_Visuals.pine"],
                      capture_output=True, text=True).stdout.strip()
base = subprocess.run(["git", "show", f"{prev}:artefacts/XAUUSD_Quantum_5_5_Visuals.pine"], capture_output=True,
                      text=True).stdout
strip = lambda s: "\n".join(l for l in s.split("\n") if "BUILD STAMP" not in l)
inv_ok = strip(F.unfix(V)) == strip(base) if F.BLOCK in base else strip(F.unfix(V)) == strip(base.rstrip("\n") + "\n")
req = re.findall(r"^\[ftO, ftH, ftL, ftC, ftV\] = request\.security_lower_tf\(syminfo\.tickerid, ftOn \? fpTf : timeframe\.period,", V, re.M)
outside = V[:V.index(B)]
names = set(re.findall(r"^(?:var |varip )?(?:float|int|bool|string|table|float\[\]|int\[\])?\s*(ft\w+)\s*=", B, re.M))
leak = sorted(n for n in names if re.search(r"\b" + n + r"\b", outside))
report(V.endswith(B) and inv_ok and len(req) == 1 and not leak,
       f"block at the END of Visuals, inverse == the previous build ({prev}): {inv_ok}; one request, 1-minute only while ON: "
       f"{len(req) == 1}; {len(names)} names, none read before the block: {not leak} {leak[:3]}")

L = B.split("\n")


def span(start, stop):
    a = next(i for i, l in enumerate(L) if l.startswith(start))
    b = next(i for i in range(a + 1, len(L)) if L[i].startswith(stop))
    return L[a:b]


_pa = next(i for i, l in enumerate(L) if l.startswith("if ftOn and bar_index >= last_bar_index - ftCols + 1"))
PROXY = L[_pa:next(i for i in range(_pa + 1, len(L)) if L[i] and not L[i].startswith(" "))]
REC = span("if ftOn and ftTick and barstate.isrealtime", "var table ftTab")
REC = [l for l in REC if l.strip()]
DRAW = [re.sub(r"(?<![\"\w])#([0-9A-Fa-f]{6})\b", r'"#\1"', l) for l in span("f_ftDraw() =>", "if ftOn and barstate.islast")]   # colour literals as strings
NFN = span("f_ftN(float x) =>", "// drawn on the last bar")

P.BUILTINS.update({
    "array.new_int": lambda n=0, v=0: [v] * int(n), "array.shift": lambda a: a.pop(0),
    "array.indexof": lambda a, x: float(a.index(x)) if x in a else -1.0,
    "str.format_time": lambda t, f, z: f"T{int(t)}", "color.new": lambda c, t: (c, t), "color": lambda x: ("na",),
    "table.clear": lambda *a: None, "table.merge_cells": lambda *a: None,
})
STEPS = [0.1, 0.25, 0.5, 1.0, 2.0, 2.5, 5.0, 10.0, 25.0, 50.0]


def auto_step(atr):
    return next(x for x in STEPS if atr / x <= 12.0) if atr / 50.0 <= 12.0 else 50.0


def ref_proxy(cand, ds, binning="span"):
    o, h, l, c, bars = cand
    b0 = math.floor(l / ds)
    nr = min(math.floor(h / ds) - b0 + 1, 40)
    up, dn = [0.0] * 40, [0.0] * 40
    for (bo, bh, bl, bc, bv) in bars:
        if binning == "span":
            r0 = min(max(math.floor(bl / ds) - b0, 0), nr - 1)
            r1 = min(max(math.floor(bh / ds) - b0, 0), nr - 1)
        else:
            r0 = r1 = min(max(math.floor(bc / ds) - b0, 0), nr - 1)
        fu = 1.0 if bc > bo else 0.0 if bc < bo else 0.5
        for r in range(r0, r1 + 1):
            up[r] += bv / (r1 - r0 + 1) * fu
            dn[r] += bv / (r1 - r0 + 1) * (1 - fu)
    return b0, nr, up, dn


def make_candle(rng, px):
    bars, p = [], px
    for _ in range(rng.choice([1, 5, 15])):
        o = p
        c = round(o + rng.choice([-1, 1, 0]) * rng.uniform(0, 3), 2)
        h = round(max(o, c) + rng.uniform(0, 1.5), 2)
        l = round(min(o, c) - rng.uniform(0, 1.5), 2)
        bars.append((o, h, l, c, float(rng.randint(0, 400))))
        p = c
    return (bars[0][0], max(b[1] for b in bars), min(b[2] for b in bars), bars[-1][3], bars)


def run_proxy(cands, atr, step=0.0, cols=6, lines=PROXY):
    e = P.Env(ftOn=True, ftCols=float(cols), ftStep=step, ftAtr=atr, ftDs=P.NA, last_bar_index=float(len(cands) - 1),
              ftTm=[], ftOp=[], ftCl=[], ftB0=[], ftNr=[], ftUp=[], ftDn=[])
    for i, (o, h, l, c, bars) in enumerate(cands):
        e.update(bar_index=float(i), time=float(1000 * i), open=o, high=h, low=l, close=c,
                 ftO=[b[0] for b in bars], ftH=[b[1] for b in bars], ftL=[b[2] for b in bars], ftC=[b[3] for b in bars],
                 ftV=[b[4] for b in bars])
        P.run(lines, e)
    return e


print("== 2 the 1-minute proxy, executed")
rng = random.Random(114)
bad = n = 0
for trial in range(150):
    cands, px = [], 4000.0 + rng.uniform(-50, 50)
    for _ in range(rng.randint(2, 12)):
        cd = make_candle(rng, px)
        cands.append(cd)
        px = cd[3]
    atr = rng.choice([0.4, 1.3, 2.7, 6.0, 14.0, 40.0, 700.0])
    step = rng.choice([0.0, 0.0, 0.5, 2.0])
    cols = rng.randint(2, 10)
    e = run_proxy(cands, atr, step, cols)
    ds = step if step > 0 else auto_step(atr)
    keep = cands[-cols:]
    n += 1
    ok = abs(e["ftDs"] - ds) < 1e-12 and len(e["ftTm"]) == len(keep)
    for k, cd in enumerate(keep):
        b0, nr, up, dn = ref_proxy(cd, ds)
        ok &= e["ftB0"][k] == b0 and e["ftNr"][k] == nr
        ok &= all(abs(e["ftUp"][k * 40 + r] - up[r]) < 1e-9 and abs(e["ftDn"][k * 40 + r] - dn[r]) < 1e-9 for r in range(40))
    bad += not ok
report(bad == 0, f"rows, row size (website rule / typed), up / down per row, column cap: {n} random charts, mismatches {bad}")


print("== 3 the live recorder (varip), executed on a simulated tick stream")


def run_rec(stream, ds, cols, lines=REC):
    e = P.Env(ftOn=True, ftTick=True, ftDs=ds, ftCols=float(cols), ftKpx=P.NA, ftKvl=P.NA, ftKbi=-1.0, ftKdir=1.0,
              ftKt=[], ftKb=[], ftKp=[], ftKn=[], ftKu=[], ftKd=[])
    e["barstate.isrealtime"] = True
    for (bi, t, o, c, vol) in stream:
        e.update(bar_index=float(bi), time=float(t), open=o, close=c, volume=vol)
        P.run(lines, e)
    return e


def ref_rec(stream, ds, cols, carry=True):
    cols_, px, vl, bi_, dr = [], None, None, -1, 1.0
    for (bi, t, o, c, vol) in stream:
        if bi != bi_:
            cols_.append({"t": t, "b": math.floor(o / ds) - 20, "p": 1 if bi_ < 0 else 0, "n": 0.0, "u": [0.0] * 40, "d": [0.0] * 40})
            vl = vol if bi_ < 0 else 0.0
            bi_ = bi
            cols_ = cols_[-cols:]
        dv = max(vol - vl, 0.0)
        dv = 1.0 if dv == 0 and px is not None and c != px else dv
        d = (1.0 if c >= o else 0.0) if px is None else 1.0 if c > px else 0.0 if c < px else (dr if carry else 0.5)
        col = cols_[-1]
        r = min(max(math.floor(c / ds) - col["b"], 0), 39)
        col["u"][r] += dv * d
        col["d"][r] += dv * (1 - d)
        col["n"] += dv
        px, vl, dr = c, vol, d
    return cols_


def make_stream(rng, nbars):
    out, p = [], 4000.0
    for b in range(nbars):
        vol, o = 0.0, p
        for _ in range(rng.randint(1, 30)):
            kind = rng.random()
            if kind < 0.1:
                pass                                 # unchanged price, volume +1 (zero tick: previous direction)
            elif kind < 0.15:
                p = round(p + rng.choice([-0.05, 0.05]), 2)
                out.append((b, 900 * b, o, p, vol))   # a price move with no volume
                continue
            else:
                p = round(p + rng.choice([-1, 1]) * rng.uniform(0.01, 0.6), 2)
            vol += rng.choice([1, 1, 1, 3])           # 3 = a bundled update
            out.append((b, 900 * b, o, p, vol))
    return out


bad = n = 0
for trial in range(200):
    s = make_stream(rng, rng.randint(1, 9))
    ds, cols = rng.choice([0.1, 0.25, 0.5, 1.0]), rng.randint(2, 10)
    e = run_rec(s, ds, cols)
    ref = ref_rec(s, ds, cols)
    ok = len(e["ftKt"]) == len(ref)
    for j, c in enumerate(ref):
        ok &= e["ftKt"][j] == c["t"] and e["ftKb"][j] == c["b"] and e["ftKp"][j] == c["p"] and abs(e["ftKn"][j] - c["n"]) < 1e-9
        ok &= all(abs(e["ftKu"][j * 40 + r] - c["u"][r]) < 1e-9 and abs(e["ftKd"][j * 40 + r] - c["d"][r]) < 1e-9 for r in range(40))
    n += 1
    bad += not ok
report(bad == 0, f"ticks per row, up / down (zero tick = previous direction), bundled volume, move without volume, partial "
                 f"first candle, column cap: {n} streams, mismatches {bad}")

print("== 4 the drawing, executed (table.cell recorded)")
cells = {}
P.BUILTINS["table.cell"] = lambda tab, c, r, txt, *a: cells.__setitem__((int(c), int(r)), (txt,) + a)
bad = n = 0
for trial in range(120):
    cands, px = [], 4000.0
    for _ in range(rng.randint(2, 8)):
        cd = make_candle(rng, px)
        cands.append(cd)
        px = cd[3]
    rows = rng.randint(6, 40)
    e = run_proxy(cands, rng.choice([1.0, 3.0, 8.0]), 0.0, 10)
    ds = e["ftDs"]
    live = rng.random() < 0.5
    # a live record for the last candle when `live`: real ticks replace the proxy column
    e.update(ftTick=live, ftKt=[], ftKb=[], ftKp=[], ftKn=[], ftKu=[], ftKd=[])
    if live:
        o, h, l, c, _ = cands[-1]
        b = math.floor(o / ds) - 20
        u, d = [0.0] * 40, [0.0] * 40
        for _ in range(rng.randint(1, 20)):
            r = min(max(math.floor(rng.uniform(l, h) / ds) - b, 0), 39)
            u[r] += rng.randint(0, 3)
            d[r] += rng.randint(0, 3)
        tot = sum(u) + sum(d)
        e.update(ftKt=[e["ftTm"][-1]], ftKb=[b], ftKp=[rng.choice([0, 1])], ftKn=[tot], ftKu=u, ftKd=d)
    e.update(ftRows=float(rows), ftTab="T", close=cands[-1][3], fpTf="1", cBull="G", cBear="R")
    for k_, v_ in {"size.tiny": "tiny", "syminfo.timezone": "UTC", "format.mintick": "#.##", "color.white": "W"}.items():
        e[k_] = v_
    cells.clear()
    P.define(NFN, e)
    fn = P.define(DRAW, e)
    fn()
    n += 1
    ok = True
    nc = len(e["ftTm"])
    srcs = []
    for k in range(nc):
        lv = live and k == nc - 1 and e["ftKn"][0] > 0
        if lv:
            idx = [r for r in range(40) if e["ftKu"][r] + e["ftKd"][r] > 0]
            lo_, hi_ = min(idx), max(idx)
            srcs.append((int(e["ftKb"][0]) + lo_, hi_ - lo_ + 1, e["ftKu"][lo_:hi_ + 1], e["ftKd"][lo_:hi_ + 1], 2 if e["ftKp"][0] else 1))
        else:
            nr_ = int(e["ftNr"][k])
            srcs.append((int(e["ftB0"][k]), nr_, e["ftUp"][k * 40:k * 40 + nr_], e["ftDn"][k * 40:k * 40 + nr_], 0))
    top = max(s_[0] + s_[1] - 1 for s_ in srcs)
    bot = min(s_[0] for s_ in srcs)
    cr = math.floor(cands[-1][3] / ds)
    hi = min(top, cr + rows // 2) if top - bot + 1 > rows else top
    lo = max(bot, hi - rows + 1)
    hi = min(top, lo + rows - 1)
    ok &= hi - lo + 1 <= rows and (bot > cr or top < cr or lo <= cr <= hi or top - bot + 1 <= rows)
    N = lambda x: (P._tostr(x / 1000.0, "#.#") + "k") if x >= 1000 else P._tostr(P._round(x))
    for k, (b0, nr, up, dn, lvk) in enumerate(srcs):
        mark = " ●" if lvk == 1 else " ◐" if lvk == 2 else ""
        ok &= cells.get((k + 1, 0), ("",))[0] == f"T{int(e['ftTm'][k])}" + mark
        pv, pr = -1, -1
        for r in range(nr):
            if up[r] + dn[r] >= pv:
                pv, pr = up[r] + dn[r], r
        for row in range(lo, hi + 1):
            r, y = row - b0, hi - row + 1
            got = cells.get((k + 1, y))
            if 0 <= r < nr:
                ok &= got is not None and got[0] == f"{N(dn[r])} × {N(up[r])}"
                ok &= (got[1] == ("#FFD54F", 0)) == (r == pr) if got else False
            else:
                ok &= got is None
        dl = tot_ = 0.0
        for r in range(nr):                      # summed row by row, as the Pine does (float order matters at x.x5k)
            dl += up[r] - dn[r]
            tot_ += up[r] + dn[r]
        ft = cells.get((k + 1, hi - lo + 2), ("",))[0]
        ok &= ft.startswith("Δ " + ("+" if dl > 0 else "−" if dl < 0 else "")) and ft.endswith("Σ " + N(tot_))
    bad += not ok
report(bad == 0, f"cells = down × up of the column's source (live record or proxy), window <= rows around the last close, "
                 f"POC gold, delta sign, ● / ◐ marks: {n} tables, mismatches {bad}")

print("== 5 positive controls")
mut = [l.replace("close < ftKpx ? 0.0 : ftKdir", "close < ftKpx ? 0.0 : 0.5") for l in REC]
s = make_stream(random.Random(7), 6)
e1, r1 = run_rec(s, 0.25, 6, mut), ref_rec(s, 0.25, 6)
diff1 = any(abs(e1["ftKu"][j * 40 + r] - c["u"][r]) > 1e-9 for j, c in enumerate(r1) for r in range(40))
report(diff1, "a direction rule without the zero-tick carry is detected")
mutp = [l.replace("int(math.floor(array.get(ftL, _i) / ftDs))", "int(math.floor(array.get(ftC, _i) / ftDs))")
        .replace("int(math.floor(array.get(ftH, _i) / ftDs))", "int(math.floor(array.get(ftC, _i) / ftDs))") for l in PROXY]
cands, px = [], 4000.0
r_ = random.Random(3)
for _ in range(5):
    cd = make_candle(r_, px)
    cands.append(cd)
    px = cd[3]
e2 = run_proxy(cands, 2.0, 0.25, 6, mutp)
b0, nr, up, dn = ref_proxy(cands[-1], 0.25)
k = len(e2["ftTm"]) - 1
report(any(abs(e2["ftUp"][k * 40 + r] - up[r]) > 1e-9 for r in range(40)), "close-only binning (the pre-v114 engine's) is detected")

print(f"RESULT: {'PASS' if not fails else 'FAIL'} -- Pine text executed in Python vs references; TradingView's realtime "
      f"updates (how many ticks it bundles) and the drawing on the chart are NOT exercised")
sys.exit(1 if fails else 0)
