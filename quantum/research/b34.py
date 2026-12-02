"""Phase B34 (research/registrations/B34.json; written after the registration was committed).

The operator's institutional audit mandate (2026-12-02), sections 5, 6, 8 and 9, and the Time Machine question of 7:
  B. mechanisms A-O on 5m / 15m / 30m / 1h / 4h decision bars, each at TP +$10 x s before a fixed $13 x s stop (the
     production phone plan's stop), market fill at the next 5m open, against matched random entries taken on the same
     timeframe's decision bars; the M (multi-timeframe) and O (news proxy) filters as incremental tests; 5m entries
     confirmed by their 15m bar (delayed) against the immediate entry;
  C. logistic regression, gradient boosting and random forest on the entries, Platt / isotonic calibration, Brier,
     reliability, a decision threshold, yearly walk-forward;
  D. the Day Trader Skill's Time Machine method adapted to gold, tested for calibration;
  E. the production engine's own signals (store rebuild) at the same geometry, descriptive.

Reuses quantum/research/b32.py and b33.py unchanged (data load, integrity, market-closed drop, race, cost model,
bootstrap, Holm, sizing). Every value used at a decision is known at that decision's close; outcomes read later bars
only through b32.race. Research code: never imported by production. scikit-learn is imported inside Part C only.

  python -m quantum.research.b34 --rd <research-data checkout> --store <market-data checkout>
         --engine <dir with the engine payloads 5m/15m/30m/1h/4h.json> --out research/results/b34_<date>.json
         [--registry research/trials.jsonl]

Implementation choices fixed here, before the run (not stated in the registration):
- A decision-timeframe bar is the fixed UTC bucket of b32.htf; its decision index is its last 5m bar (it may be short
  at the daily break or a gap; it is used at that bar's close, which is when it is known).
- "Previous bar" swing levels: a break or sweep at bar i is measured against the last confirmed swing as of bar i-1.
- A: a bar sweeping both sides gives no signal. One signal per bar and direction per unit; when one bar gives both
  directions in a unit (possible only in I and J at once), neither is taken.
- Sizing cost: b32.trade_cost at the fill bar for a stop exit (B33's choice). MFE / MAE: the furthest favourable and
  adverse prices from the entry over the fill bar .. exit bar, in dollars scaled to 3600 (/ s).
- Regime of a trade: the 5m ATR(14) tercile of its partition, and the 1h trend (EMA50 vs EMA200 of the last completed
  1h bar: up / down / flat when equal or unknown).
- Part C's mechanism indicators are every primary-unit SIGNAL at the same 5m decision bar and direction (taken or not);
  a row is a distinct (decision bar, direction) that some unit traded; its matched random is the first such trade's.
- Part D's trading-day slot is the 5-minute index since the New York 18:00 open (276 slots); the replay's slot for step
  m is (entry slot + m) mod 276, +- 2, wrapping; a missing pool bar is redrawn up to 3 times, then a flat bar is used.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import zlib

import numpy as np
import pandas as pd

from .. import ta
from . import b32 as B
from . import b33 as B3
from . import harness as H

REG = "B34"
SEED = 34
TP = 10.0
SL = 13.0
GEOM = SL / (SL + TP)                      # 0.5652: the no-edge TP-first rate of this geometry
K_RND = 50
TFS = (("5m", 300), ("15m", 900), ("30m", 1800), ("1h", 3600), ("4h", 14400))
MECHS = ("A", "B", "C", "D", "E", "F", "G20", "G100", "G200", "H", "I", "J", "K", "L", "N")
PARTS = ("development", "validation", "oos", "fresh")
FILTERS = ("M", "O", "MO")
WIN, LOSS, TMO = 1, 0, 2
TM_SLOTS = 276
TM_DAYS = 60
TM_REPLAYS = 1000


def part_of(t: pd.Timestamp) -> str:
    p = B3.part33(t)
    return "oos" if p in ("holdout", "recent") else p


# ---------------------------------------------------------------- the outcome of every decision bar (both directions)
def outcome_table(X: B.Ctx, start_i: int) -> dict:
    """For each 5m decision bar i >= start_i and direction: market fill at bar i+1's open, b32.race at 13 x s / 10 x s."""
    n = len(X.c)
    T = {}
    for d in (1, -1):
        out = np.full(n, -1, dtype=np.int8)
        ex = np.full(n, -1, dtype=np.int64)
        R = np.full(n, np.nan)
        usd = np.full(n, np.nan)
        lots = np.full(n, np.nan)
        mfe = np.full(n, np.nan)
        mae = np.full(n, np.nan)
        mins = np.full(n, np.nan)
        for i in range(start_i, n - 2):
            k = i + 1
            E, s = X.o[k], X.s[i]
            o_, j, px = B.race(X, k, k, d, E, SL * s, TP * s)
            cst = B.trade_cost(X, k, j, o_)
            net = d * (px - E) - cst
            lt = B3.size(SL * s, B.trade_cost(X, k, k, "LOSS"))
            out[i] = WIN if o_ == "WIN" else TMO if o_ == "TIMEOUT" else LOSS
            ex[i] = j
            R[i] = net / (SL * s)
            usd[i] = lt * 100.0 * net
            lots[i] = lt
            hh, ll = X.h[k:j + 1].max(), X.l[k:j + 1].min()
            mfe[i] = ((hh - E) if d == 1 else (E - ll)) / s
            mae[i] = ((E - ll) if d == 1 else (hh - E)) / s
            if o_ == "WIN":
                mins[i] = (X.t[j] + 300 - X.t[k]) / 60.0
        T[d] = {"out": out, "exit": ex, "R": R, "usd": usd, "lots": lots, "mfe": mfe, "mae": mae, "min": mins}
    return T


# ---------------------------------------------------------------- decision-timeframe bars and mechanisms
def _prev(x: np.ndarray, k: int = 1) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    return np.r_[np.full(k, np.nan), x[:-k]] if len(x) > k else np.full(len(x), np.nan)


def tf_bars(X: B.Ctx, sec: int) -> dict:
    m = B.htf(X.t, X.o, X.h, X.l, X.c, sec)
    o, h, l, c = m["o"], m["h"], m["l"], m["c"]
    m["atr"] = ta.atr(h, l, c, 14)
    m["atr100"] = ta.atr(h, l, c, 100)
    m["e20"], m["e50"], m["e100"], m["e200"] = ta.ema(c, 20), ta.ema(c, 50), ta.ema(c, 100), ta.ema(c, 200)
    ph, pl = B.pivots(h, l, 2)
    m["sh1"], m["sh0"], _ = B.last_two_confirmed(ph, h, 2, len(c))
    m["sl1"], m["sl0"], _ = B.last_two_confirmed(pl, l, 2, len(c))
    with np.errstate(invalid="ignore"):
        m["up"] = (m["sh1"] > m["sh0"]) & (m["sl1"] > m["sl0"])
        m["dn"] = (m["sh1"] < m["sh0"]) & (m["sl1"] < m["sl0"])
    return m


def detect34(X: B.Ctx, m: dict, sec: int) -> dict:
    """{mechanism: (5m decision indices, directions)} on one decision timeframe; every input is known at the bar's close."""
    o, h, l, c, L5 = m["o"], m["h"], m["l"], m["c"], m["last5"]
    n = len(c)
    atr = m["atr"]
    sh, sl = _prev(m["sh1"]), _prev(m["sl1"])
    upP, dnP = _prev(m["up"].astype(float)) == 1, _prev(m["dn"].astype(float)) == 1
    pc = _prev(c)
    F = X.f
    pdh, pdl, pwh, pwl = F["PDH"][L5], F["PDL"][L5], F["PWH"][L5], F["PWL"][L5]
    sig = {}
    with np.errstate(invalid="ignore"):
        sw_hi = ((h > sh) & (c < sh)) | ((h > pdh) & (c < pdh))
        sw_lo = ((l < sl) & (c > sl)) | ((l < pdl) & (c > pdl))
        both = sw_hi & sw_lo
        sw_hi, sw_lo = sw_hi & ~both, sw_lo & ~both
        xup = (c > sh) & (pc <= sh)
        xdn = (c < sl) & (pc >= sl)
        sig["A"] = (sw_lo, sw_hi)
        sig["B"] = (xup & upP, xdn & dnP)
        sig["C"] = (xup & dnP, xdn & upP)
        any_lo = pd.Series(sw_lo.astype(float)).rolling(6, min_periods=1).max().to_numpy() > 0
        any_hi = pd.Series(sw_hi.astype(float)).rolling(6, min_periods=1).max().to_numpy() > 0
        sig["D"] = (xup & ((c - o) >= atr) & any_lo, xdn & ((o - c) >= atr) & any_hi)
        eb, es = np.zeros(n, bool), np.zeros(n, bool)
        for b in np.nonzero(xup)[0]:
            lvl = sh[b]
            for i in range(b + 1, min(b + 11, n)):
                if l[i] <= lvl + 0.25 * atr[i] and c[i] > lvl:
                    eb[i] = True
                    break
        for b in np.nonzero(xdn)[0]:
            lvl = sl[b]
            for i in range(b + 1, min(b + 11, n)):
                if h[i] >= lvl - 0.25 * atr[i] and c[i] < lvl:
                    es[i] = True
                    break
        sig["E"] = (eb, es)
        sig["F"] = (sw_lo & upP, sw_hi & dnP)
        e20, e100, e200 = m["e20"], m["e100"], m["e200"]
        stk_up = (e20 > e100) & (e100 > e200) & (c > e200)
        stk_dn = (e20 < e100) & (e100 < e200) & (c < e200)
        sig["G20"] = (stk_up & (l <= e20) & (c > e20), stk_dn & (h >= e20) & (c < e20))
        sig["G100"] = (stk_up & (l <= e100) & (c > e100), stk_dn & (h >= e100) & (c < e100))
        sig["G200"] = ((e100 > e200) & (l <= e200) & (c > e200), (e100 < e200) & (h >= e200) & (c < e200))
        sm = F["smean"][L5]
        below = (c < sm)
        above = (c > sm)
        b3 = (_prev(below.astype(float), 1) == 1) & (_prev(below.astype(float), 2) == 1) & (_prev(below.astype(float), 3) == 1)
        a3 = (_prev(above.astype(float), 1) == 1) & (_prev(above.astype(float), 2) == 1) & (_prev(above.astype(float), 3) == 1)
        sig["H"] = (above & b3, below & a3)
        tol = 0.1 * atr
        ib = np.zeros(n, bool)
        isl = np.zeros(n, bool)
        for lv in (pdl, pwl):
            ib |= (l <= lv + tol) & (l >= lv - tol) & (c > lv) & (c > o)
        for lv in (pdh, pwh):
            isl |= (h >= lv - tol) & (h <= lv + tol) & (c < lv) & (c < o)
        sig["I"] = (ib, isl)
        hh20 = pd.Series(h).shift(1).rolling(20).max().to_numpy()
        ll20 = pd.Series(l).shift(1).rolling(20).min().to_numpy()
        tight = (hh20 - ll20) <= 1.5 * _prev(m["atr100"])
        wide = (h - l) >= 1.5 * atr
        sig["J"] = (tight & wide & (c > hh20), tight & wide & (c < ll20))
        hc20 = pd.Series(c).shift(1).rolling(20).max().to_numpy()
        lc20 = pd.Series(c).shift(1).rolling(20).min().to_numpy()
        sig["K"] = ((e20 > e100) & (e100 > e200) & (c > hc20), (e20 < e100) & (e100 < e200) & (c < lc20))
        lb, ls = np.zeros(n, bool), np.zeros(n, bool)
        if sec <= 3600:
            hr = ((X.t[L5] + 300) % 86400) / 3600.0
            ash, asl = F["ASH"][L5], F["ASL"][L5]
            td = F["tdate"][L5]
            seen = set()
            for i in np.nonzero((hr > 7.0) & (hr <= 12.0))[0]:
                if td[i] in seen:
                    continue
                if c[i] > ash[i]:
                    lb[i] = True
                    seen.add(td[i])
                elif c[i] < asl[i]:
                    ls[i] = True
                    seen.add(td[i])
        sig["L"] = (lb, ls)
        nb, ns = np.zeros(n, bool), np.zeros(n, bool)
        for b in np.nonzero(c > hh20)[0]:
            lvl = hh20[b]
            for i in range(b + 1, min(b + 4, n)):
                if c[i] < lvl:
                    ns[i] = True
                    break
        for b in np.nonzero(c < ll20)[0]:
            lvl = ll20[b]
            for i in range(b + 1, min(b + 4, n)):
                if c[i] > lvl:
                    nb[i] = True
                    break
        sig["N"] = (nb, ns)
    out = {}
    for mech, (bu, se) in sig.items():
        bu, se = np.asarray(bu, bool), np.asarray(se, bool)
        clash = bu & se
        ib_, is_ = np.nonzero(bu & ~clash)[0], np.nonzero(se & ~clash)[0]
        ii = np.r_[L5[ib_], L5[is_]]
        dd = np.r_[np.ones(len(ib_), np.int64), -np.ones(len(is_), np.int64)]
        o_ = np.argsort(ii, kind="stable")
        out[mech] = (ii[o_].astype(np.int64), dd[o_])
    return out


# ---------------------------------------------------------------- filters (M, O) and regimes
def trends(X: B.Ctx) -> dict:
    """Sign of EMA50 - EMA200 on the last COMPLETED 1h / 4h bar and on the previous trading day, at every 5m bar."""
    out = {}
    for nm, sec in (("1h", 3600), ("4h", 14400)):
        m = B.htf(X.t, X.o, X.h, X.l, X.c, sec)
        sg = np.sign(ta.ema(m["c"], 50) - ta.ema(m["c"], 200))
        k = m["k"]
        v = sg[np.clip(k, 0, len(sg) - 1)].astype(float)
        v[(k < 0) | np.isnan(v)] = 0.0
        out[nm] = v
    td = X.f["tdate"]
    days = np.unique(td)
    dc = pd.Series(X.c).groupby(td).last().reindex(days).to_numpy()
    sg = np.sign(ta.ema(dc, 50) - ta.ema(dc, 200))
    di = np.searchsorted(days, td) - 1
    v = np.where(di >= 0, sg[np.maximum(di, 0)], 0.0)
    out["D"] = np.nan_to_num(v.astype(float))
    return out


def keep(i: np.ndarray, d: np.ndarray, flt: str, TR: dict, X: B.Ctx) -> np.ndarray:
    ok = np.ones(len(i), bool)
    if "M" in flt:
        ok &= (TR["1h"][i] == d) & (TR["4h"][i] == d) & (TR["D"][i] == d)
    if "O" in flt:
        ok &= ~X.f["news30"][np.minimum(i + 1, len(X.c) - 1)]
    return ok


# ---------------------------------------------------------------- one unit: one position at a time
def take(ii: np.ndarray, dd: np.ndarray, OT: dict, start_i: int, n: int) -> list[tuple[int, int]]:
    out, busy = [], -1
    for i, d in zip(ii, dd):
        if i < start_i or i >= n - 2 or i <= busy:
            continue
        if OT[int(d)]["out"][i] < 0:
            continue
        out.append((int(i), int(d)))
        busy = int(OT[int(d)]["exit"][i])
    return out


# ---------------------------------------------------------------- matched random on the same timeframe's decision bars
class Pool:
    PIDX = {p: k for k, p in enumerate(PARTS)}

    def __init__(self, X: B.Ctx, OT: dict, start_i: int, sec: int):
        n = len(X.c)
        ii = np.arange(start_i, n - 2)
        ii = ii[(X.t[ii] + 300) % sec == 0] if sec > 300 else ii
        self.X, self.OT = X, OT
        pc = np.array([self.PIDX[part_of(t)] for t in X.idx[ii]]) if len(ii) else np.zeros(0, int)
        self.q, self.g = {}, {}
        terc = np.zeros(len(ii), dtype=np.int64)
        for p in range(len(PARTS)):
            msk = pc == p
            if msk.sum() > 10:
                self.q[p] = np.nanquantile(X.atr5[ii[msk]], [1 / 3, 2 / 3])
                terc[msk] = np.where(X.atr5[ii[msk]] <= self.q[p][0], 0, np.where(X.atr5[ii[msk]] <= self.q[p][1], 1, 2))
        nym = X.f["nymin"][ii]
        for p in range(len(PARTS)):
            for tc in range(3):
                msk = (pc == p) & (terc == tc)
                sel = ii[msk]
                o = np.argsort(nym[msk], kind="stable")
                self.g[(p, tc)] = (sel[o], nym[msk][o])

    def terc(self, i: int) -> tuple[int, int]:
        p = self.PIDX[part_of(self.X.idx[i])]
        q = self.q.get(p)
        a = self.X.atr5[i]
        return p, (0 if q is None or a <= q[0] else 1 if a <= q[1] else 2)

    def draw(self, i: int, key: int) -> np.ndarray:
        p, tc = self.terc(i)
        sel, nym = self.g.get((p, tc), (np.zeros(0, np.int64), np.zeros(0)))
        if not len(sel):
            return sel
        m0 = self.X.f["nymin"][i]
        rngs = []
        for lo, hi in ((m0 - 60, m0 + 60), (m0 - 60 + 1440, m0 + 60 + 1440), (m0 - 60 - 1440, m0 + 60 - 1440)):
            a, b = np.searchsorted(nym, lo, "left"), np.searchsorted(nym, hi, "right")
            if b > a:
                rngs.append((a, b))
        pos = np.concatenate([np.arange(a, b) for a, b in rngs]) if rngs else np.zeros(0, np.int64)
        cand = sel[pos]
        cand = cand[self.X.f["tdate"][cand] != self.X.f["tdate"][i]]
        if not len(cand):
            return cand
        rng = H.seeded_rng([SEED, key])
        return rng.choice(cand, size=min(K_RND, len(cand)), replace=False)

    def rate(self, i: int, d: int, key: int) -> dict:
        pick = self.draw(i, key)
        if not len(pick):
            return {"hit": None, "net": None, "n": 0}
        oc = self.OT[d]["out"][pick]
        dec = oc != TMO
        return {"hit": float(np.mean(oc[dec] == WIN)) if dec.any() else None,
                "net": float(np.nanmean(self.OT[d]["R"][pick])), "n": int(len(pick))}


# ---------------------------------------------------------------- statistics of one unit in one partition
def sess_of(hour: int) -> str:
    return "Asia" if hour < 7 else "London" if hour < 12 else "New York" if hour < 21 else "Late"


def stats(X: B.Ctx, trs: list[dict], months: float, seed: int, TR: dict, pool: Pool | None) -> dict:
    out = {"n": len(trs), "per_month": round(len(trs) / months, 2) if months > 0 else None}
    if not trs:
        return out
    oc = np.array([z["out"] for z in trs])
    dec = oc != TMO
    w = int((oc == WIN).sum())
    nd = int(dec.sum())
    out.update(decided=nd, wins=w, tp_first=w / nd if nd else None, sl_first=(nd - w) / nd if nd else None,
               neither_pct=float((~dec).mean()), wilson95=list(H.wilson(w, nd)) if nd else None)
    days = np.array([X.f["tdate"][z["i"]] for z in trs])
    pr = [(z, k) for k, z in enumerate(trs) if z["out"] != TMO and z["rnd"]["hit"] is not None]
    if pr:
        out["random_rate"] = float(np.mean([z["rnd"]["hit"] for z, _ in pr]))
        diff = np.array([(1.0 if z["out"] == WIN else 0.0) - z["rnd"]["hit"] for z, _ in pr])
        out["minus_random"] = B.day_boot(diff, days[[k for _, k in pr]], seed)
    R = np.array([z["R"] for z in trs])
    usd = np.array([z["usd"] for z in trs])
    out["net_r"] = B.day_boot(R, days, seed + 1)
    gp, gl = usd[usd > 0].sum(), -usd[usd < 0].sum()
    out["net_usd"] = {"mean": float(usd.mean()), "sum": float(usd.sum()), "max_dd": float(B.max_dd(usd)),
                      "profit_factor": float(gp / gl) if gl > 0 else None}
    out["mfe_mean_usd_oz"] = float(np.mean([z["mfe"] for z in trs]))
    out["mae_mean_usd_oz"] = float(np.mean([z["mae"] for z in trs]))
    wm = [z["min"] for z in trs if z["out"] == WIN]
    out["median_min_to_tp"] = float(np.median(wm)) if wm else None
    out["median_lots"] = float(np.median([z["lots"] for z in trs]))
    groups = {}
    for z in trs:
        g1 = "sess:" + sess_of(int(X.idx[z["i"]].hour))
        tc = pool.terc(z["i"])[1] if pool is not None else -1
        g2 = "vol:" + ("low", "mid", "high", "?")[tc]
        t1 = TR["1h"][z["i"]]
        g3 = "trend1h:" + ("up" if t1 > 0 else "down" if t1 < 0 else "flat")
        for g in (g1, g2, g3):
            a = groups.setdefault(g, {"n": 0, "dec": 0, "win": 0, "rnd": [], "R": 0.0})
            a["n"] += 1
            a["R"] += z["R"]
            if z["out"] != TMO:
                a["dec"] += 1
                a["win"] += z["out"] == WIN
                if z["rnd"]["hit"] is not None:
                    a["rnd"].append(z["rnd"]["hit"])
    out["groups"] = {g: {"n": a["n"], "decided": a["dec"], "tp_first": a["win"] / a["dec"] if a["dec"] else None,
                         "random_rate": float(np.mean(a["rnd"])) if a["rnd"] else None, "net_r_mean": a["R"] / a["n"]}
                     for g, a in sorted(groups.items())}
    return out


def verdict(u: dict) -> str:
    dv, va, oo = u.get("development", {}), u.get("validation", {}), u.get("oos", {})
    if (oo.get("decided") or 0) < 30:
        return "INSUFFICIENT"
    ok_dev = (dv.get("tp_first") or 0) > (dv.get("random_rate") or 1) and ((dv.get("net_r") or {}).get("mean") or -1) > 0
    vm = va.get("minus_random") or {}
    ok_val = (va.get("decided") or 0) >= 30 and (vm.get("mean") or -1) > 0 and (vm.get("p_le_0") if vm.get("p_le_0") is not None else 1) < 0.05
    om = oo.get("minus_random") or {}
    stat = (oo.get("holm_p") if oo.get("holm_p") is not None else 1) < 0.05 and (om.get("mean") or -1) > 0
    econ = ((oo.get("net_r") or {}).get("ci95") or [-1])[0] > 0
    if ok_dev and ok_val and stat and econ:
        return "SUPPORTED"
    if stat and not econ:
        return "NOT ECONOMICALLY MEANINGFUL"
    return "NOT SUPPORTED"


def trade(X: B.Ctx, OT: dict, i: int, d: int) -> dict:
    t = OT[d]
    return {"i": i, "d": d, "out": int(t["out"][i]), "R": float(t["R"][i]), "usd": float(t["usd"][i]),
            "lots": float(t["lots"][i]), "mfe": float(t["mfe"][i]), "mae": float(t["mae"][i]),
            "min": float(t["min"][i]) if not np.isnan(t["min"][i]) else None, "part": part_of(X.idx[i])}


def by_part(X, trs, months, seed, TR, pool) -> dict:
    return {p: stats(X, [z for z in trs if z["part"] == p], months[p], seed + k, TR, pool) for k, p in enumerate(PARTS)}


# ---------------------------------------------------------------- 5m entries confirmed by their 15m bar
def confirm15(X: B.Ctx, m15: dict, i: int, d: int) -> int | None:
    """The 15m bar holding 5m bar i; if it closes in direction d, the decision moves to its last 5m bar (>= i)."""
    g = int(np.searchsorted(m15["end"], X.t[i] + 300, side="left"))
    if g >= len(m15["c"]) or m15["end"][g] - 900 > X.t[i]:
        return None
    if d * (m15["c"][g] - m15["o"][g]) <= 0:
        return None
    return int(m15["last5"][g])


# ---------------------------------------------------------------- Part C: models
FEATS_BASE = ("dir", "s_asia", "s_london", "s_ny", "s_late", "vol", "t1h", "t4h", "tD", "room_t", "room_s", "news",
              "hsin", "hcos", "dow")


def features(X: B.Ctx, i: int, d: int, TR: dict, fired: dict) -> list[float]:
    hr = int(X.idx[i].hour)
    s = sess_of(hr)
    atr = X.f["atr1h"][i]
    c = X.c[i]
    up = (X.f["PDH"][i] - c) / atr if atr and atr > 0 else 0.0
    dn = (c - X.f["PDL"][i]) / atr if atr and atr > 0 else 0.0
    room_t, room_s = (up, dn) if d == 1 else (dn, up)
    v = [float(d), s == "Asia", s == "London", s == "New York", s == "Late", X.f["vol"][i], d * TR["1h"][i], d * TR["4h"][i],
         d * TR["D"][i], room_t, room_s, float(X.f["news30"][min(i + 1, len(X.c) - 1)]),
         math.sin(2 * math.pi * hr / 24), math.cos(2 * math.pi * hr / 24), float(X.idx[i].dayofweek)]
    v = [0.0 if (x is None or (isinstance(x, float) and math.isnan(x))) else float(x) for x in v]
    return v + [1.0 if (i, d) in fired.get(k, ()) else 0.0 for k in sorted(fired)]


def brier_block(y: np.ndarray, p: np.ndarray, ref: np.ndarray, days: np.ndarray, seed: int) -> dict:
    em, er = (y - p) ** 2, (y - ref) ** 2
    ud, inv = np.unique(days, return_inverse=True)
    sm, sr = np.bincount(inv, em), np.bincount(inv, er)
    rng = H.seeded_rng(seed)
    bs = np.empty(2000)
    for b in range(2000):
        pk = rng.integers(0, len(ud), len(ud))
        bs[b] = 1.0 - sm[pk].sum() / max(sr[pk].sum(), 1e-12)
    return {"brier": float(em.mean()), "brier_ref": float(er.mean()), "skill": float(1.0 - em.sum() / er.sum()),
            "skill_ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def reliability(y: np.ndarray, p: np.ndarray) -> dict:
    bins = np.clip((p * 10).astype(int), 0, 9)
    rows, ece = [], 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            rows.append({"bin": f"{b / 10:.1f}-{(b + 1) / 10:.1f}", "n": int(m.sum()), "mean_p": float(p[m].mean()), "freq": float(y[m].mean())})
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    return {"rows": rows, "ece": float(ece)}


def calib_slope(y: np.ndarray, p: np.ndarray) -> dict:
    from sklearn.linear_model import LogisticRegression
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / np.clip(1 - p, 1e-6, 1))
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(z.reshape(-1, 1), y)
    return {"slope": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}


def models(rows: list[dict], seed: int) -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import log_loss, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    import sklearn

    def mk(nm):
        if nm == "logistic":
            return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))
        if nm == "gbm":
            return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=200, random_state=SEED)
        return RandomForestClassifier(n_estimators=300, max_depth=6, min_samples_leaf=200, random_state=SEED, n_jobs=4)

    dec = [r for r in rows if r["out"] != TMO]
    P = {p: [r for r in dec if r["part"] == p] for p in PARTS}
    Xm = {p: np.array([r["x"] for r in P[p]]) for p in PARTS}
    Y = {p: np.array([1.0 if r["out"] == WIN else 0.0 for r in P[p]]) for p in PARTS}
    D = {p: np.array([r["day"] for r in P[p]]) for p in PARTS}
    res = {"sklearn": sklearn.__version__, "rows": {p: len(P[p]) for p in PARTS}, "timeouts_excluded": len(rows) - len(dec),
           "base_rate": {p: float(Y[p].mean()) if len(Y[p]) else None for p in PARTS}, "geometric": GEOM, "models": {}}
    if min(len(Y["development"]), len(Y["validation"])) < 200:
        res["note"] = "too few rows"
        return res
    dev_rate = float(Y["development"].mean())
    for nm in ("logistic", "gbm", "rf"):
        mdl = mk(nm).fit(Xm["development"], Y["development"])
        raw = {p: (mdl.predict_proba(Xm[p])[:, 1] if len(Y[p]) else np.zeros(0)) for p in PARTS}
        zv = np.log(np.clip(raw["validation"], 1e-6, 1 - 1e-6) / np.clip(1 - raw["validation"], 1e-6, 1))
        platt = LogisticRegression(C=1e6, max_iter=1000).fit(zv.reshape(-1, 1), Y["validation"])
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw["validation"], Y["validation"])
        cal = {"raw": lambda p: p,
               "platt": lambda p: platt.predict_proba(np.log(np.clip(p, 1e-6, 1 - 1e-6) / np.clip(1 - p, 1e-6, 1)).reshape(-1, 1))[:, 1],
               "isotonic": lambda p: iso.predict(p)}
        mres = {}
        for cn, f in cal.items():
            ent = {}
            for p in ("development", "validation", "oos", "fresh"):
                if len(Y[p]) < 30:
                    ent[p] = {"n": int(len(Y[p]))}
                    continue
                pp = np.clip(f(raw[p]), 1e-6, 1 - 1e-6)
                e = {"n": int(len(Y[p])), "geometric": brier_block(Y[p], pp, np.full(len(pp), GEOM), D[p], seed),
                     "vs_dev_rate": brier_block(Y[p], pp, np.full(len(pp), dev_rate), D[p], seed + 1),
                     "log_loss": float(log_loss(Y[p], pp, labels=[0, 1])),
                     "auc": float(roc_auc_score(Y[p], pp)) if 0 < Y[p].mean() < 1 else None,
                     "reliability": reliability(Y[p], pp), "calibration": calib_slope(Y[p], pp),
                     "mean_p": float(pp.mean()), "rate": float(Y[p].mean())}
                ent[p] = e
            mres[cn] = ent
        # decision threshold on validation (Platt), applied once to oos and fresh
        pv = cal["platt"](raw["validation"])
        Rv = np.array([r["R"] for r in P["validation"]])
        best = None
        for th in np.round(np.arange(0.50, 0.81, 0.01), 2):
            m = pv >= th
            if m.sum() >= 30:
                v = float(Rv[m].mean())
                if best is None or v > best[1]:
                    best = (float(th), v, int(m.sum()))
        dt = {"threshold": None}
        if best:
            dt = {"threshold": best[0], "validation_net_r": best[1], "validation_n": best[2]}
            for p in ("oos", "fresh"):
                if not len(Y[p]):
                    continue
                pp = cal["platt"](raw[p])
                sel = [r for r, q in zip(P[p], pp) if q >= best[0]]
                if not sel:
                    dt[p] = {"n": 0}
                    continue
                y = np.array([1.0 if r["out"] == WIN else 0.0 for r in sel])
                rr = [r["rnd"] for r in sel]
                ok = [k for k, x in enumerate(rr) if x is not None]
                diff = np.array([y[k] - rr[k] for k in ok])
                dd = np.array([sel[k]["day"] for k in ok])
                dt[p] = {"n": len(sel), "tp_first": float(y.mean()), "wilson95": list(H.wilson(int(y.sum()), len(y))),
                         "random_rate": float(np.mean([rr[k] for k in ok])) if ok else None,
                         "minus_random": B.day_boot(diff, dd, seed + 7) if ok else None,
                         "net_r": B.day_boot(np.array([r["R"] for r in sel]), np.array([r["day"] for r in sel]), seed + 8)}
        mres["decision"] = dt
        o = mres["platt"].get("oos", {})
        g = o.get("geometric", {})
        sl_ = (o.get("calibration") or {}).get("slope")
        mres["verdict"] = ("PROBABILITY USABLE" if g and g["skill_ci95"][0] > 0 and sl_ is not None and 0.8 <= sl_ <= 1.2
                           else "NO VALIDATED PROBABILITY")
        res["models"][nm] = mres
    # walk-forward: expanding window by calendar year
    wf = {}
    years = sorted({r["year"] for r in dec})
    for Y0 in (2023, 2024, 2025, 2026):
        tr = [r for r in dec if r["year"] < Y0]
        te = [r for r in dec if r["year"] == Y0]
        if len(tr) < 500 or len(te) < 100:
            continue
        xt, yt = np.array([r["x"] for r in tr]), np.array([1.0 if r["out"] == WIN else 0.0 for r in tr])
        xe, ye = np.array([r["x"] for r in te]), np.array([1.0 if r["out"] == WIN else 0.0 for r in te])
        de = np.array([r["day"] for r in te])
        ent = {"train_n": len(tr), "test_n": len(te), "test_rate": float(ye.mean())}
        for nm in ("logistic", "gbm"):
            pp = mk(nm).fit(xt, yt).predict_proba(xe)[:, 1]
            ent[nm] = brier_block(ye, np.clip(pp, 1e-6, 1 - 1e-6), np.full(len(ye), GEOM), de, seed + Y0)
            ent[nm]["auc"] = float(roc_auc_score(ye, pp)) if 0 < ye.mean() < 1 else None
        wf[str(Y0)] = ent
    res["walk_forward"] = wf
    res["years_present"] = years
    return res


# ---------------------------------------------------------------- Part D: the Time Machine method on gold
def tm_matrix(X: B.Ctx) -> dict:
    """Dense [trading day, slot] arrays of (open, high, low, close) / previous close; slot = 5-minute index since 18:00 New York."""
    nymin = X.f["nymin"]
    slot = ((nymin - 18 * 60) % 1440) // 5
    td = X.f["tdate"]
    days, di = np.unique(td, return_inverse=True)
    pc = np.r_[np.nan, X.c[:-1]]
    M = np.full((len(days), TM_SLOTS, 4), np.nan)
    ok = (slot < TM_SLOTS) & ~np.isnan(pc)
    for k, a in enumerate((X.o, X.h, X.l, X.c)):
        M[di[ok], slot[ok], k] = a[ok] / pc[ok]
    return {"M": M, "days": days, "di": di, "slot": slot}


def tm_prob(TMX: dict, i: int, d: int, E: float, s: float, key: int) -> float | None:
    """P(target first | target or stop) from TM_REPLAYS replays of the next 288 bars drawn from the previous 60 trading days."""
    di = int(TMX["di"][i])
    if di < TM_DAYS:
        return None
    M = TMX["M"][di - TM_DAYS:di]                      # only days BEFORE the entry's trading day
    rng = H.seeded_rng([SEED, 9, key])
    steps = np.arange(1, B.HOR + 1)
    sl0 = int(TMX["slot"][i])
    base = (sl0 + steps) % TM_SLOTS
    jit = rng.integers(-2, 3, size=(TM_REPLAYS, B.HOR))
    sl_ = (base[None, :] + jit) % TM_SLOTS
    day = rng.integers(0, TM_DAYS, size=(TM_REPLAYS, B.HOR))
    R = M[day, sl_]                                    # (replays, steps, 4)
    for _ in range(3):
        bad = np.isnan(R[..., 3])
        if not bad.any():
            break
        day2 = rng.integers(0, TM_DAYS, size=bad.sum())
        R[bad] = M[day2, sl_[bad]]
    R = np.where(np.isnan(R), 1.0, R)
    prev = E * np.cumprod(np.c_[np.ones((TM_REPLAYS, 1)), R[:, :-1, 3]], axis=1)
    hi, lo = prev * R[..., 1], prev * R[..., 2]
    tgt, stp = E + d * TP * s, E - d * SL * s
    hs = (lo <= stp) if d == 1 else (hi >= stp)
    ht = (hi >= tgt) if d == 1 else (lo <= tgt)
    BIG = B.HOR + 1
    fs = np.where(hs.any(1), hs.argmax(1), BIG)
    ft = np.where(ht.any(1), ht.argmax(1), BIG)
    win = (ft < fs)                                    # the stop is checked first in a bar: equal index = stop
    loss = (fs <= ft) & (fs < BIG)
    nd = int(win.sum() + loss.sum())
    return float(win.sum() / nd) if nd else None


def time_machine(X: B.Ctx, OT: dict, start_i: int, unit_trades: list[dict], seed: int) -> dict:
    TMX = tm_matrix(X)
    n = len(X.c)
    oos = [i for i in range(start_i, n - 2, 12) if part_of(X.idx[i]) == "oos"]
    rng = H.seeded_rng([SEED, 4])
    pick = rng.choice(np.array(oos), size=min(1500, len(oos)), replace=False) if oos else []
    dirs = rng.choice(np.array([1, -1]), size=len(pick))
    sets = {"random_hourly": [(int(i), int(d)) for i, d in zip(pick, dirs)]}
    ut = [(z["i"], z["d"]) for z in unit_trades if z["part"] == "oos"]
    if ut:
        sel = rng.choice(len(ut), size=min(1500, len(ut)), replace=False)
        sets["unit_trades"] = [ut[k] for k in sorted(sel)]
    out = {"replays": TM_REPLAYS, "pool_days": TM_DAYS, "slots": TM_SLOTS}
    for nm, ent in sets.items():
        ys, ps, ds = [], [], []
        for key, (i, d) in enumerate(ent):
            oc = OT[d]["out"][i]
            if oc == TMO or oc < 0:
                continue
            p = tm_prob(TMX, i, d, X.o[i + 1], X.s[i], key + (0 if nm == "random_hourly" else 100000))
            if p is None:
                continue
            ys.append(1.0 if oc == WIN else 0.0)
            ps.append(p)
            ds.append(X.f["tdate"][i])
        y, p, dd = np.array(ys), np.clip(np.array(ps), 1e-6, 1 - 1e-6), np.array(ds)
        if len(y) < 30:
            out[nm] = {"n": int(len(y))}
            continue
        e = {"n": int(len(y)), "rate": float(y.mean()), "mean_p_tm": float(p.mean()),
             "geometric": brier_block(y, p, np.full(len(y), GEOM), dd, seed), "reliability": reliability(y, p),
             "calibration": calib_slope(y, p)}
        try:
            from sklearn.metrics import roc_auc_score
            e["auc"] = float(roc_auc_score(y, p))
        except Exception:                               # noqa: BLE001 - AUC is optional in this report
            e["auc"] = None
        g, sl_ = e["geometric"], e["calibration"]["slope"]
        e["verdict"] = "RELIABLE" if g["skill_ci95"][0] > 0 and 0.8 <= sl_ <= 1.2 else "NOT RELIABLE"
        out[nm] = e
    return out


# ---------------------------------------------------------------- Part E: the production engine's own signals
def engine_signals(X: B.Ctx, OT: dict, start_i: int, eng_dir: str, seed: int, TR: dict, months_fn) -> dict:
    out = {}
    for tf, sec in TFS:
        p = os.path.join(eng_dir, f"{tf}.json")
        if not os.path.exists(p):
            continue
        D = json.load(open(p))
        tfs = int(D["meta"].get("tf_sec", sec))
        sig = [m for m in D["markers"] if m.get("type") == "SIGNAL"]
        end5 = X.t + 300
        pool = Pool(X, OT, start_i, 300)                 # the engine's 4h bars are New York aligned: any 5m decision bar
        trs = []
        for k, m in enumerate(sig):
            dec_t = int(m["t"]) + tfs
            i = int(np.searchsorted(end5, dec_t, side="right")) - 1
            if i < start_i or i >= len(X.c) - 2 or X.idx[i] < pd.Timestamp("2026-09-10", tz="UTC") or end5[i] < dec_t - 3600:
                continue
            d = 1 if m["dir"] > 0 else -1
            z = trade(X, OT, i, d)
            z["rnd"] = pool.rate(i, d, 700000 + k)
            trs.append(z)
        st = stats(X, trs, months_fn(trs), seed, TR, pool)
        st["engine"] = D["meta"].get("engine_version") if isinstance(D.get("meta"), dict) else None
        out[tf] = st
    return out


# ---------------------------------------------------------------- the run
def run(rd: str, store: str | None, outp: str, eng_dir: str | None = None, registry: str | None = None, log=print) -> dict:
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, REG)          # seal check (raises if sealed)
    df, rep = B3.load(rd, store)
    dh = H.data_hash(df)
    log(f"[b34] {len(df)} bars {df.index[0]} .. {df.index[-1]} hash {dh}")
    X = B.build(df)
    n = len(X.c)
    start_i = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    bounds = {"development": (X.idx[start_i], H.DEV[1]), "validation": H.VAL, "oos": (H.HOLD[0], B3.FRESH),
              "fresh": (B3.FRESH, X.idx[-1])}
    months = {p: max((b[1] - b[0]).days, 1) / 30.44 for p, b in bounds.items()}
    res = {"registration": REG, "data_hash": dh, "bars": n, "first": str(df.index[0]), "last": str(df.index[-1]), "seed": SEED,
           "integrity": rep, "geometry": {"tp": TP, "sl": SL, "geometric_rate": GEOM}, "months": months}
    OT = outcome_table(X, start_i)
    log("[b34] outcome table done")
    TR = trends(X)
    units, fired, all_trades, mtf = {}, {}, [], {}
    key = 0
    m15 = B.htf(X.t, X.o, X.h, X.l, X.c, 900)
    for tf, sec in TFS:
        m = tf_bars(X, sec)
        S = detect34(X, m, sec)
        pool = Pool(X, OT, start_i, sec)
        for mech in MECHS:
            if mech == "L" and sec > 3600:
                continue
            ii, dd = S[mech]
            fired[f"{mech}@{tf}"] = set(zip(ii.tolist(), dd.tolist()))
            for flt in ("",) + FILTERS:
                kp = keep(ii, dd, flt, TR, X) if flt else np.ones(len(ii), bool)
                pairs = take(ii[kp], dd[kp], OT, start_i, n)
                trs = []
                for i, d in pairs:
                    key += 1
                    z = trade(X, OT, i, d)
                    z["rnd"] = pool.rate(i, d, key)
                    trs.append(z)
                name = f"{mech}_{tf}" + (f"+{flt}" if flt else "")
                units[name] = by_part(X, trs, months, SEED + zlib.crc32(name.encode()) % 1000, TR, pool)
                if not flt:
                    for z in trs:
                        z["unit"] = name
                    all_trades.extend(trs)
                    if tf == "5m":
                        # the same signals, entered after their 15m bar closes in the signal's direction
                        conf = []
                        for i, d in zip(ii, dd):
                            j = confirm15(X, m15, int(i), int(d))
                            if j is not None:
                                conf.append((j, int(d), int(i)))
                        cpairs = take(np.array([c[0] for c in conf], np.int64), np.array([c[1] for c in conf], np.int64), OT, start_i, n)
                        orig = {(c[0], c[1]): c[2] for c in conf}
                        ctr, imm, delay, given = [], [], [], []
                        for j, d in cpairs:
                            key += 1
                            z = trade(X, OT, j, d)
                            z["rnd"] = pool.rate(j, d, key)
                            ctr.append(z)
                            i0 = orig[(j, d)]
                            z0 = trade(X, OT, i0, d)
                            key += 1
                            z0["rnd"] = pool.rate(i0, d, key)
                            imm.append(z0)
                            delay.append((X.t[j] - X.t[i0]) / 60.0)
                            given.append(d * (X.o[j + 1] - X.o[i0 + 1]) / X.s[i0])
                        mtf[mech] = {"confirmed": by_part(X, ctr, months, SEED + 5, TR, pool),
                                     "immediate_same_signals": by_part(X, imm, months, SEED + 6, TR, pool),
                                     "delay_min_mean": float(np.mean(delay)) if delay else None,
                                     "price_given_up_usd_oz_mean": float(np.mean(given)) if given else None}
                u = units[name]
                log(f"[b34] {name}: " + json.dumps({p: (u[p].get("decided"), None if u[p].get("tp_first") is None else round(u[p]["tp_first"], 3),
                                                        None if u[p].get("random_rate") is None else round(u[p]["random_rate"], 3)) for p in PARTS}))
    # Holm: primary family and the filter family, per partition
    prim = [k for k in units if "+" not in k]
    sec_ = [k for k in units if "+" in k]
    for fam in (prim, sec_):
        for p in PARTS:
            ps = [(units[k][p].get("minus_random") or {}).get("p_le_0") for k in fam]
            for k, a in zip(fam, B.holm([x if x is not None else 1.0 for x in ps])):
                units[k][p]["holm_p"] = a
    res["units"] = units
    res["verdicts"] = {k: verdict(u) for k, u in units.items()}
    res["mtf_5m_with_15m"] = mtf
    log("[b34] units done")
    # Part C rows: one per distinct (decision bar, direction) traded by a primary unit
    seen, rows = set(), []
    for z in sorted(all_trades, key=lambda z: (z["i"], z["d"])):
        if (z["i"], z["d"]) in seen:
            continue
        seen.add((z["i"], z["d"]))
        rows.append({"x": features(X, z["i"], z["d"], TR, fired), "out": z["out"], "part": z["part"], "R": z["R"],
                     "rnd": z["rnd"]["hit"], "day": int(X.f["tdate"][z["i"]]), "year": int(X.idx[z["i"]].year)})
    res["feature_names"] = list(FEATS_BASE) + sorted(fired)
    res["models"] = models(rows, SEED + 11)
    log("[b34] models done")
    res["time_machine"] = time_machine(X, OT, start_i, all_trades, SEED + 12)
    log("[b34] time machine done")
    if eng_dir:
        lo = pd.Timestamp("2026-09-10", tz="UTC")
        res["engine_signals"] = engine_signals(X, OT, start_i, eng_dir, SEED + 13, TR,
                                               lambda trs: max((X.idx[-1] - lo).days, 1) / 30.44)
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    if registry:
        for k in prim:
            u = units[k]
            H.log_trial(registry, {"registration": REG, "unit": k, "target": "+$10", "stop": "fixed 13", "verdict": res["verdicts"][k],
                                   "data_hash": dh, **{p: {x: u[p].get(x) for x in ("decided", "tp_first", "random_rate")} for p in PARTS}})
        for nm, mr in (res["models"].get("models") or {}).items():
            H.log_trial(registry, {"registration": REG, "unit": f"model_{nm}", "verdict": mr.get("verdict"), "data_hash": dh,
                                   "oos_platt": {x: (mr.get("platt", {}).get("oos", {}).get("geometric") or {}).get(x) for x in ("skill", "skill_ci95")}})
        tmv = {k: v.get("verdict") for k, v in res["time_machine"].items() if isinstance(v, dict)}
        H.log_trial(registry, {"registration": REG, "unit": "time_machine", "verdict": tmv, "data_hash": dh})
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--engine", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--registry", default=None)
    a = ap.parse_args(argv)
    run(a.rd, a.store, a.out, a.engine, a.registry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
