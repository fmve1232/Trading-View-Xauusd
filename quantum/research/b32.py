"""Phase B32 (research/registrations/B32.json, research/B32_PLAN.md; written after the registration was committed).

High-precision entry identification on the operator's fixed geometry: stop $13, targets +$10 / +$15 / +$20 (dollars x
s, s = close / 3600), six human-style setup families on 5-minute execution with 15m / 1h context, market and limit
entries, a matched random control for each (random limit orders for limit entries), costs with news-slot stress and
stop slippage, and two precision ladders (a fitted probability and a no-fit checklist) from 60% to 90%.

Every value used for a decision at bar i is known at bar i's close; 15m / 1h values come from the last COMPLETED bar.
The outcome of a trade reads later bars only through the race. Research code: never imported by production.

  python -m quantum.research.b32 --rd <research-data checkout> --out research/results/b32_<date>.json
                                 [--registry research/trials.jsonl] [--manual entries.csv]

Implementation choices fixed here, before the run (not stated in the registration):
- One position at a time is held until the +$10 race of that fill exits (the primary plan); the +$15 / +$20 races are
  measured on the same fills.
- A repeat is a setup of the same family and direction decided within 12 bars of the previous one that produced an
  order (traded, cancelled or unfilled alike).
- The ladders' selected trades are taken one at a time (a single trader): a selected trade whose fill falls while an
  earlier selected trade's +$10 race is open is skipped.
- disp for the 15m families is the 15m trigger body / atr5 (the registration's atr5 for every family).
- vol is the rank of atr5 among the previous 5,760 bars (20 trading days), as a fraction.
- F5's CHoCH is the first close beyond the pivot (the bar before closed on the other side); F1 / F2 take the first
  qualifying bar after each sweep.
- A random control has no structure check (it has no invalidation); it is otherwise executed exactly as the strategy.
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
import math
import os
import zlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .. import sessions, ta
from . import harness as H

REG = "B32"
REF = 3600.0
TPS = (10.0, 15.0, 20.0)
SL = 13.0
HOR = 288
CHECK = 12.0                 # (E - X) x d <= 12 x s
SWEEP_TT, BREAK_TT, LIM_OFF, LIM_TT = 0.30, 0.30, 0.20, 0.10
V_SHORT, V_LONG = 6, 24
REPEAT = 12
K_RND, SEED, BOOT = 30, 32, 4000
WARMUP = pd.Timedelta(days=30)
FAMS = ("F1", "F2", "F3", "F4", "F5", "F6")
MODES = ("M", "L")
LEVELS = (0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90)
FEATS = ("trend_align", "day_align", "pd_pos", "room", "inval", "disp", "kz", "vol", "news", "asia")
OP_COST = 0.26
STOP_SLIP = 0.20
NEWS_MULT = 3.0
NY = "America/New_York"
SELL_POOLS = ("PDL", "PWL", "ASL", "LOL")      # swept -> BUY (F1); broken -> SELL (F3)
BUY_POOLS = ("PDH", "PWH", "ASH", "LOH")


# ---------------------------------------------------------------- data
def load_5m(rd: str) -> pd.DataFrame:
    fs = sorted(glob.glob(os.path.join(rd, "TD_XAU_USD_5min", "*.csv")))
    df = pd.concat([pd.read_csv(f, index_col=0) for f in fs])
    df.index = pd.to_datetime(df.index, utc=True)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df[["open", "high", "low", "close"]].astype(float)


def htf(t: np.ndarray, o, h, l, c, sec: int) -> dict:
    """Higher-timeframe bars from 5m bars; k[i] = index of the last COMPLETED htf bar at 5m bar i's close."""
    g = t // sec
    starts, first = np.unique(g, return_index=True)
    last = np.r_[first[1:] - 1, len(t) - 1]
    end = starts * sec + sec
    return {"o": o[first], "h": np.maximum.reduceat(h, first), "l": np.minimum.reduceat(l, first), "c": c[last],
            "end": end, "last5": last, "full": t[last] + 300 == end,
            "k": np.searchsorted(end, t + 300, side="right") - 1}


def pivots(hh: np.ndarray, ll: np.ndarray, w: int) -> tuple[np.ndarray, np.ndarray]:
    lmax = pd.Series(hh).shift(1).rolling(w).max().to_numpy()
    rmax = pd.Series(hh[::-1]).shift(1).rolling(w).max().to_numpy()[::-1]
    lmin = pd.Series(ll).shift(1).rolling(w).min().to_numpy()
    rmin = pd.Series(ll[::-1]).shift(1).rolling(w).min().to_numpy()[::-1]
    with np.errstate(invalid="ignore"):
        return (hh > lmax) & (hh >= rmax), (ll < lmin) & (ll <= rmin)


def last_two_confirmed(flag: np.ndarray, val: np.ndarray, w: int, n_out: int, k_map: np.ndarray | None = None):
    """Latest and previous pivot values confirmed (pivot index + w <= bar). With k_map, the pivots live on an htf series
    and are mapped to 5m bars through k_map (index of the last completed htf bar); also returns the latest pivot's htf
    index (its identity)."""
    p = np.nonzero(flag)[0]
    conf = p + w
    m = len(flag)
    last = np.full(m, np.nan)
    prev = np.full(m, np.nan)
    ident = np.full(m, -1, dtype=np.int64)
    if len(p):
        pos = np.searchsorted(conf, np.arange(m), side="right") - 1
        ok = pos >= 0
        last[ok] = val[p[pos[ok]]]
        ident[ok] = p[pos[ok]]
        ok2 = pos >= 1
        prev[ok2] = val[p[pos[ok2] - 1]]
    if k_map is None:
        return last, prev, ident
    kk = np.clip(k_map, 0, m - 1)
    bad = k_map < 0
    a, b, cc = last[kk], prev[kk], ident[kk]
    a[bad], b[bad], cc[bad] = np.nan, np.nan, -1
    return a, b, cc


@dataclass
class Ctx:
    idx: pd.DatetimeIndex
    t: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    s: np.ndarray
    atr5: np.ndarray
    f: dict = field(default_factory=dict)


def build(df: pd.DataFrame) -> Ctx:
    idx = df.index
    t = ta.epoch_s(idx)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    n = len(c)
    X = Ctx(idx, t, o, h, l, c, c / REF, ta.atr(h, l, c, 14))
    F = X.f
    cal = sessions.calendar(idx)
    F["kz"] = cal["in_killzone"].to_numpy(bool)
    F["cost"] = H.cost_pts(idx)
    F["tdate"] = np.asarray((pd.DatetimeIndex(cal["trading_date"]) - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1), dtype=np.int64)
    hour = idx.hour.to_numpy()
    F["hour"] = hour
    F["asia"] = hour < 7
    ny = idx.tz_convert(NY)
    nymin = (ny.hour * 60 + ny.minute).to_numpy()
    F["nymin"] = nymin
    wd = ny.dayofweek.to_numpy()
    d830 = np.abs(nymin - 510)
    d1400 = np.abs(nymin - 840)
    F["news30"] = ((wd < 5) & (d830 <= 30)) | ((wd == 2) & (d1400 <= 30))       # cost stress window
    F["news60"] = ((wd < 5) & (d830 <= 60)) | ((wd == 2) & (d1400 <= 60))       # ladder feature
    # daily and weekly pools (previous trading day / week)
    days = np.unique(F["tdate"])
    dh = pd.Series(h).groupby(F["tdate"]).max().reindex(days).to_numpy()
    dl = pd.Series(l).groupby(F["tdate"]).min().reindex(days).to_numpy()
    dc = pd.Series(c).groupby(F["tdate"]).last().reindex(days).to_numpy()
    di = np.searchsorted(days, F["tdate"])
    F["PDH"] = np.where(di >= 1, dh[np.maximum(di - 1, 0)], np.nan)
    F["PDL"] = np.where(di >= 1, dl[np.maximum(di - 1, 0)], np.nan)
    F["PDC"] = np.where(di >= 1, dc[np.maximum(di - 1, 0)], np.nan)
    wk_of_day = pd.DatetimeIndex(pd.to_datetime(days, unit="D")).isocalendar()
    wkey_day = (wk_of_day["year"].astype(int) * 100 + wk_of_day["week"].astype(int)).to_numpy()
    wkey = wkey_day[di]
    weeks = np.unique(wkey)
    wh = pd.Series(h).groupby(wkey).max().reindex(weeks).to_numpy()
    wl = pd.Series(l).groupby(wkey).min().reindex(weeks).to_numpy()
    wi = np.searchsorted(weeks, wkey)
    F["PWH"] = np.where(wi >= 1, wh[np.maximum(wi - 1, 0)], np.nan)
    F["PWL"] = np.where(wi >= 1, wl[np.maximum(wi - 1, 0)], np.nan)
    # Asian (00-07 UTC) and London-morning (07-12 UTC) pools of the current trading day, valid once complete
    for nm, lo_h, hi_h, valid_from in (("AS", 0, 7, 7), ("LO", 7, 12, 12)):
        inside = (hour >= lo_h) & (hour < hi_h)
        key = np.where(inside, F["tdate"], -1)
        gh = pd.Series(h[inside]).groupby(key[inside]).max()
        gl = pd.Series(l[inside]).groupby(key[inside]).min()
        valid = (hour >= valid_from) & (hour < 21)
        F[nm + "H"] = np.where(valid, gh.reindex(F["tdate"]).to_numpy(), np.nan)
        F[nm + "L"] = np.where(valid, gl.reindex(F["tdate"]).to_numpy(), np.nan)
    # 5m swings (3 each side)
    ph, pl = pivots(h, l, 3)
    F["ph_last"], _, _ = last_two_confirmed(ph, h, 3, n)
    F["pl_last"], F["pl_prev"], _ = last_two_confirmed(pl, l, 3, n)
    # 15m
    m15 = htf(t, o, h, l, c, 900)
    F["m15"] = m15
    m15["atr"] = ta.atr(m15["h"], m15["l"], m15["c"], 14)
    ph15, pl15 = pivots(m15["h"], m15["l"], 2)
    F["pl15"], _, F["pl15_id"] = last_two_confirmed(pl15, m15["l"], 2, len(m15["c"]), m15["k"])
    F["ph15"], _, F["ph15_id"] = last_two_confirmed(ph15, m15["h"], 2, len(m15["c"]), m15["k"])
    # 1h
    m60 = htf(t, o, h, l, c, 3600)
    e50, e200 = ta.ema(m60["c"], 50), ta.ema(m60["c"], 200)
    a60 = ta.atr(m60["h"], m60["l"], m60["c"], 14)
    rh = pd.Series(m60["h"]).rolling(24).max().to_numpy()
    rl = pd.Series(m60["l"]).rolling(24).min().to_numpy()
    k60 = m60["k"]
    kk = np.clip(k60, 0, len(m60["c"]) - 1)
    bad = k60 < 0
    def al(x):
        y = x[kk].astype(float)
        y[bad] = np.nan
        return y
    c60, E50, E200 = al(m60["c"]), al(e50), al(e200)
    with np.errstate(invalid="ignore"):
        F["trend"] = np.where((c60 > E50) & (E50 > E200), 1, np.where((c60 < E50) & (E50 < E200), -1, 0))
        F["ema_sign"] = np.sign(E50 - E200)
    F["atr1h"], F["rh24"], F["rl24"] = al(a60), al(rh), al(rl)
    # session mean of the trading day so far (typical price)
    tp = (h + l + c) / 3.0
    F["smean"] = pd.Series(tp).groupby(F["tdate"]).cumsum().to_numpy() / (pd.Series(np.ones(n)).groupby(F["tdate"]).cumsum().to_numpy())
    # atr5 rank among the previous 5,760 bars
    F["vol"] = pd.Series(X.atr5).rolling(5761, min_periods=1000).rank(pct=True).to_numpy()
    # displacement
    rng_ = np.maximum(h - l, 1e-12)
    F["disp_up"] = ((c - o) >= X.atr5) & ((c - l) >= 0.7 * rng_)
    F["disp_dn"] = ((o - c) >= X.atr5) & ((h - c) >= 0.7 * rng_)
    return X


# ---------------------------------------------------------------- setups
def _setup(fam, i, d, X_inv, lim, V, body, X: Ctx, extra=None) -> dict:
    return {"fam": fam, "i": int(i), "d": int(d), "X": float(X_inv), "lim": float(lim), "V": int(V),
            "disp": float(body / X.atr5[i]) if X.atr5[i] > 0 else 0.0, **(extra or {})}


def detect(X: Ctx, start_i: int = 0) -> list[dict]:
    F, o, h, l, c, s = X.f, X.o, X.h, X.l, X.c, X.s
    n = len(c)
    out: list[dict] = []
    td = F["tdate"]
    # ---- F1 / F2: sweep then volume-free MSS with displacement within 6 bars
    swept_day = -1
    swept = set()
    swept15 = set()
    pend: list[tuple] = []       # (fam, a, d, H_ref)
    for i in range(1, n):
        if td[i] != swept_day:
            swept_day, swept = td[i], set()
        # resolve pending sweeps first (bars after a)
        keep = []
        for (fam, a, d, ref) in pend:
            if i - a > 6:
                continue
            ok = (c[i] > ref and F["disp_up"][i]) if d == 1 else (c[i] < ref and F["disp_dn"][i])
            if ok:
                xinv = l[a:i + 1].min() if d == 1 else h[a:i + 1].max()
                if i >= start_i:
                    out.append(_setup(fam, i, d, xinv, (o[i] + c[i]) / 2.0, V_SHORT, abs(c[i] - o[i]), X, {"a": a}))
            else:
                keep.append((fam, a, d, ref))
        pend = keep
        # F1 sweeps of external pools
        for nm in SELL_POOLS + BUY_POOLS:
            P = F[nm][i]
            if not np.isfinite(P) or nm in swept:
                continue
            if nm in SELL_POOLS and l[i] <= P - SWEEP_TT * s[i]:
                swept.add(nm)
                if c[i] > P and np.isfinite(F["ph_last"][i]):
                    pend.append(("F1", i, 1, F["ph_last"][i]))
            elif nm in BUY_POOLS and h[i] >= P + SWEEP_TT * s[i]:
                swept.add(nm)
                if c[i] < P and np.isfinite(F["pl_last"][i]):
                    pend.append(("F1", i, -1, F["pl_last"][i]))
        # F2 sweeps of internal 15m swings, trend-aligned
        P, pid = F["pl15"][i], F["pl15_id"][i]
        if np.isfinite(P) and pid not in swept15 and l[i] <= P - SWEEP_TT * s[i]:
            swept15.add(pid)
            if F["trend"][i] == 1 and c[i] > P and np.isfinite(F["ph_last"][i]):
                pend.append(("F2", i, 1, F["ph_last"][i]))
        P, pid = F["ph15"][i], F["ph15_id"][i]
        if np.isfinite(P) and (-1 - pid) not in swept15 and h[i] >= P + SWEEP_TT * s[i]:
            swept15.add(-1 - pid)
            if F["trend"][i] == -1 and c[i] < P and np.isfinite(F["pl_last"][i]):
                pend.append(("F2", i, -1, F["pl_last"][i]))
    # ---- F3 / F4 at 15m closes
    m15 = F["m15"]
    broken_day, broken = -1, set()
    for b in range(len(m15["c"])):
        if not m15["full"][b]:
            continue
        i = int(m15["last5"][b])
        if td[i] != broken_day:
            broken_day, broken = td[i], set()
        ob, cb, hb, lb, a15 = m15["o"][b], m15["c"][b], m15["h"][b], m15["l"][b], m15["atr"][b]
        for nm in BUY_POOLS + SELL_POOLS:
            P = F[nm][i]
            if not np.isfinite(P) or nm in broken:
                continue
            up = nm in BUY_POOLS
            if (up and cb > P) or ((not up) and cb < P):
                broken.add(nm)
                body = (cb - ob) if up else (ob - cb)
                if up and cb >= P + BREAK_TT * s[i] and ob < P and body >= 0.8 * a15 and i >= start_i:
                    out.append(_setup("F3", i, 1, P, P + LIM_OFF * s[i], V_LONG, body, X, {"lv": nm}))
                if (not up) and cb <= P - BREAK_TT * s[i] and ob > P and body >= 0.8 * a15 and i >= start_i:
                    out.append(_setup("F3", i, -1, P, P - LIM_OFF * s[i], V_LONG, body, X, {"lv": nm}))
        if b >= 8 and np.isfinite(F["atr1h"][i]) and i >= start_i:
            bh, bl = m15["h"][b - 8:b].max(), m15["l"][b - 8:b].min()
            if (bh - bl) <= F["atr1h"][i] and (hb - lb) >= 1.5 * a15:
                mid = (bh + bl) / 2.0
                if cb >= bh + BREAK_TT * s[i]:
                    out.append(_setup("F4", i, 1, mid, bh + LIM_OFF * s[i], V_LONG, abs(cb - ob), X))
                elif cb <= bl - BREAK_TT * s[i]:
                    out.append(_setup("F4", i, -1, mid, bl - LIM_OFF * s[i], V_LONG, abs(cb - ob), X))
    # ---- F5: discount / premium CHoCH in the 1h trend
    for i in range(max(start_i, 1), n):
        tr = F["trend"][i]
        if tr == 0:
            continue
        RH, RL = F["rh24"][i], F["rl24"][i]
        if not (np.isfinite(RH) and np.isfinite(RL) and RH > RL):
            continue
        if tr == 1:
            ref, pl_, pp = F["ph_last"][i], F["pl_last"][i], F["pl_prev"][i]
            if (np.isfinite(ref) and np.isfinite(pl_) and np.isfinite(pp) and c[i] <= RL + 0.5 * (RH - RL) and pl_ < pp
                    and c[i] > ref and c[i - 1] <= ref and F["disp_up"][i]):
                out.append(_setup("F5", i, 1, pl_, (o[i] + c[i]) / 2.0, V_SHORT, c[i] - o[i], X))
        else:
            ref = F["pl_last"][i]
            ph_ = F["ph_last"][i]
            # the latest confirmed 5m pivot high above the one before it (a pullback leg up)
            if (np.isfinite(ref) and np.isfinite(ph_) and c[i] >= RH - 0.5 * (RH - RL) and _ph_higher(X, i)
                    and c[i] < ref and c[i - 1] >= ref and F["disp_dn"][i]):
                out.append(_setup("F5", i, -1, ph_, (o[i] + c[i]) / 2.0, V_SHORT, o[i] - c[i], X))
    # ---- F6: exhaustion fade with room to the session mean
    for i in range(max(start_i, 1), n):
        a1, m = F["atr1h"][i], F["smean"][i]
        if not (np.isfinite(a1) and np.isfinite(m)):
            continue
        mid = (h[i - 1] + l[i - 1]) / 2.0
        if (c[i] <= m - 2.5 * a1 and (o[i - 1] - c[i - 1]) >= 2.0 * X.atr5[i - 1] and c[i] > o[i] and c[i] > mid
                and m - c[i] >= 10.0 * s[i]):
            out.append(_setup("F6", i, 1, min(l[i - 1], l[i]), (o[i] + c[i]) / 2.0, V_SHORT, c[i] - o[i], X))
        elif (c[i] >= m + 2.5 * a1 and (c[i - 1] - o[i - 1]) >= 2.0 * X.atr5[i - 1] and c[i] < o[i] and c[i] < mid
              and c[i] - m >= 10.0 * s[i]):
            out.append(_setup("F6", i, -1, max(h[i - 1], h[i]), (o[i] + c[i]) / 2.0, V_SHORT, o[i] - c[i], X))
    out.sort(key=lambda z: (z["i"], FAMS.index(z["fam"])))
    return out


def _ph_higher(X: Ctx, i: int) -> bool:
    """For a SELL in F5: the latest confirmed 5m pivot high is above the previous one (a higher high = the pullback)."""
    if "ph_prev" not in X.f:
        ph, _ = pivots(X.h, X.l, 3)
        X.f["ph_last2"], X.f["ph_prev"], _ = last_two_confirmed(ph, X.h, 3, len(X.c))
    a, b = X.f["ph_last2"][i], X.f["ph_prev"][i]
    return bool(np.isfinite(a) and np.isfinite(b) and a > b)


# ---------------------------------------------------------------- execution and the race
def fill(X: Ctx, i: int, d: int, mode: str, lim: float, V: int, stop_off: float):
    """Returns (fill bar k, entry E, first bar where the target may count) or None. M: next open. L: trade-through."""
    n = len(X.c)
    if i + 1 >= n:
        return None
    if mode == "M":
        return i + 1, X.o[i + 1], i + 1
    s = X.s[i]
    for k in range(i + 1, min(i + V, n - 1) + 1):
        if d == 1:
            if X.o[k] <= lim - stop_off:          # opens beyond the stop: cancelled
                return None
            if X.l[k] <= lim - LIM_TT * s:
                return k, min(lim, X.o[k]), k + 1
        else:
            if X.o[k] >= lim + stop_off:
                return None
            if X.h[k] >= lim + LIM_TT * s:
                return k, max(lim, X.o[k]), k + 1
    return None


def race(X: Ctx, k: int, kt0: int, d: int, E: float, sl_d: float, tp_d: float):
    """Stop counts from bar k, the target from bar kt0. Returns (outcome, exit bar, exit price)."""
    n = len(X.c)
    j1 = min(k + HOR, n)
    o, h, l = X.o[k:j1], X.h[k:j1], X.l[k:j1]
    if d == 1:
        stp, tgt = E - sl_d, E + tp_d
        st = (o <= stp) | (l <= stp)
        tt = (h >= tgt)
    else:
        stp, tgt = E + sl_d, E - tp_d
        st = (o >= stp) | (h >= stp)
        tt = (l <= tgt)
    tt[: max(kt0 - k, 0)] = False
    ks = int(np.argmax(st)) if st.any() else None
    kt = int(np.argmax(tt)) if tt.any() else None
    if kt is not None and (ks is None or kt < ks):
        px = max(tgt, o[kt]) if d == 1 else min(tgt, o[kt])
        return "WIN", k + kt, px
    if ks is not None and kt is not None and ks == kt:
        if (d == 1 and o[ks] >= tgt) or (d == -1 and o[ks] <= tgt):
            return "WIN", k + ks, o[ks]
        if (d == 1 and o[ks] <= stp) or (d == -1 and o[ks] >= stp):
            return "LOSS", k + ks, o[ks]
        return "AMBIGUOUS", k + ks, stp
    if ks is not None:
        px = min(stp, o[ks]) if d == 1 else max(stp, o[ks])
        return "LOSS", k + ks, px
    return "TIMEOUT", j1 - 1, X.c[j1 - 1]


def trade_cost(X: Ctx, k: int, j: int, outcome: str) -> float:
    base = X.f["cost"][k]
    comm = 0.07
    var = base - comm                                    # spread + 2 x slippage, half on each leg
    leg_in = var / 2 * (NEWS_MULT if X.f["news30"][k] else 1.0)
    leg_out = var / 2 * (NEWS_MULT if X.f["news30"][j] else 1.0)
    return comm + leg_in + leg_out + (STOP_SLIP if outcome in ("LOSS", "AMBIGUOUS") else 0.0)


def execute(X: Ctx, i: int, d: int, mode: str, lim: float, V: int, X_inv: float | None) -> dict | None:
    s = X.s[i]
    sl_d = SL * s
    f = fill(X, i, d, mode, lim, V, sl_d)
    if f is None:
        return {"status": "NOT FILLED"} if mode == "L" else None
    k, E, kt0 = f
    if X_inv is not None and (E - X_inv) * d > CHECK * s:
        return {"status": "STRUCTURE"}
    res = {"status": "FILLED", "k": int(k), "E": float(E), "s": float(s)}
    for T in TPS:
        out, j, px = race(X, k, kt0, d, E, sl_d, T * s)
        g = d * (px - E)
        cst = trade_cost(X, k, j, out)
        R = sl_d
        res[int(T)] = {"out": out, "j": int(j), "g": g / R, "net": (g - cst) / R, "op": (g - OP_COST) / R,
                       "stress": (g - 2 * cst) / R, "min": (X.t[j] + 300 - X.t[k]) / 60.0}
    return res


# ---------------------------------------------------------------- features
def features(X: Ctx, z: dict, E: float) -> dict:
    F, i, d, s = X.f, z["i"], z["d"], X.s[z["i"]]
    RH, RL = F["rh24"][i], F["rl24"][i]
    if np.isfinite(RH) and np.isfinite(RL) and RH > RL:
        pd_pos = ((X.c[i] - RL) if d == 1 else (RH - X.c[i])) / (RH - RL)
    else:
        pd_pos = 0.5
    names = BUY_POOLS if d == 1 else SELL_POOLS
    room = 5.0
    for nm in names:
        P = F[nm][i]
        if np.isfinite(P) and (P - E) * d > 0:
            room = min(room, (P - E) * d / (10.0 * s))
    pdc = F["PDC"][i]
    return {"trend_align": float(F["ema_sign"][i] * d) if np.isfinite(F["ema_sign"][i]) else 0.0,
            "day_align": float(np.sign(X.c[i] - pdc) * d) if np.isfinite(pdc) else 0.0,
            "pd_pos": float(np.clip(pd_pos, -0.5, 1.5)), "room": float(room),
            "inval": float((E - z["X"]) * d / (SL * s)), "disp": float(min(z["disp"], 10.0)),
            "kz": float(F["kz"][i]), "vol": float(F["vol"][i]) if np.isfinite(F["vol"][i]) else 0.5,
            "news": float(F["news60"][i]), "asia": float(F["asia"][i])}


def checklist(fe: dict) -> int:
    return int(fe["trend_align"] > 0) + int(fe["day_align"] > 0) + int(fe["pd_pos"] < 0.5) + int(fe["room"] >= 1) + \
        int(fe["kz"] > 0) + int(fe["inval"] <= 0.6) + int(fe["disp"] >= 1.5) + int(fe["news"] == 0)


# ---------------------------------------------------------------- running the families
def run_trades(X: Ctx, setups: list[dict], fams: tuple, mode: str, label: str) -> list[dict]:
    """One position at a time across `fams` (a single family, or all for ANY); repeats skipped."""
    trades = []
    busy_until = -1
    last_dec: dict = {}
    for z in setups:
        if z["fam"] not in fams:
            continue
        key = (z["fam"], z["d"])
        if key in last_dec and z["i"] - last_dec[key] <= REPEAT:
            continue
        if z["i"] < busy_until:
            continue
        last_dec[key] = z["i"]
        ex = execute(X, z["i"], z["d"], mode, z["lim"], z["V"], z["X"])
        if ex is None or ex["status"] != "FILLED":
            trades.append({**z, "mode": mode, "unit": label, "status": ex["status"] if ex else "NONE"})
            continue
        busy_until = ex[10]["j"] + 1
        fe = features(X, z, ex["E"])
        trades.append({**z, **ex, "mode": mode, "unit": label, "fe": fe, "chk": checklist(fe)})
    return trades


def part_of(t: pd.Timestamp) -> str:
    if t < H.DEV[1]:
        return "development"
    if t < H.VAL[1]:
        return "validation"
    if t < H.HOLD[1]:
        return "holdout"
    return "recent"


# ---------------------------------------------------------------- matched random
def candidates(X: Ctx, start_i: int) -> dict:
    n = len(X.c)
    ii = np.arange(start_i, n - HOR - 30)
    tt = X.idx[ii]
    part = np.where(tt < H.DEV[1], 0, np.where(tt < H.VAL[1], 1, np.where(tt < H.HOLD[1], 2, 3)))
    terc = np.zeros(len(ii), dtype=np.int64)
    for p in range(4):
        m = part == p
        if m.sum() > 10:
            q1, q2 = np.nanquantile(X.atr5[ii[m]], [1 / 3, 2 / 3])
            terc[m] = np.where(X.atr5[ii[m]] <= q1, 0, np.where(X.atr5[ii[m]] <= q2, 1, 2))
    return {"i": ii, "part": part, "terc": terc, "nymin": X.f["nymin"][ii], "tdate": X.f["tdate"][ii],
            "q": {p: np.nanquantile(X.atr5[ii[part == p]], [1 / 3, 2 / 3]) for p in range(4) if (part == p).sum() > 10}}


PIDX = {"development": 0, "validation": 1, "holdout": 2, "recent": 3}


def random_for(X: Ctx, C: dict, tr: dict, seed_key: int) -> dict:
    i, d, mode = tr["i"], tr["d"], tr["mode"]
    p = PIDX[part_of(X.idx[i])]
    q1, q2 = C["q"][p]
    a = X.atr5[i]
    terc = 0 if a <= q1 else 1 if a <= q2 else 2
    dm = np.abs(C["nymin"] - X.f["nymin"][i])
    dm = np.minimum(dm, 1440 - dm)
    pool = np.nonzero((C["part"] == p) & (C["terc"] == terc) & (dm <= 60) & (C["tdate"] != X.f["tdate"][i]))[0]
    rng = np.random.default_rng([SEED, seed_key])
    pick = rng.choice(pool, size=min(K_RND, len(pool)), replace=False) if len(pool) else []
    off = (tr["lim"] - X.c[i]) / X.s[i]
    hits = {T: [] for T in (10, 15, 20)}
    nets = []
    for q in pick:
        j = int(C["i"][q])
        lim = X.c[j] + off * X.s[j]
        ex = execute(X, j, d, mode, lim, tr["V"], None)
        if ex is None or ex["status"] != "FILLED":
            continue
        for T in (10, 15, 20):
            if ex[T]["out"] != "TIMEOUT":
                hits[T].append(1.0 if ex[T]["out"] == "WIN" else 0.0)
        nets.append(ex[10]["net"])
    return {"hit": {T: (float(np.mean(v)) if v else None) for T, v in hits.items()}, "net": float(np.mean(nets)) if nets else None,
            "n": len(nets)}


# ---------------------------------------------------------------- statistics
def day_boot(vals: np.ndarray, days: np.ndarray, seed: int) -> dict:
    if len(vals) == 0:
        return {"n": 0}
    ud = np.unique(days)
    groups = [vals[days == u] for u in ud]
    sums = np.array([g.sum() for g in groups])
    cnts = np.array([len(g) for g in groups])
    rng = np.random.default_rng(seed)
    bs = np.empty(BOOT)
    for b in range(BOOT):
        pick = rng.integers(0, len(ud), len(ud))
        bs[b] = sums[pick].sum() / max(cnts[pick].sum(), 1)
    return {"n": len(vals), "days": len(ud), "mean": float(vals.mean()),
            "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "p_le_0": float(np.mean(bs <= 0))}


def holm(ps: list) -> list:
    m = len(ps)
    order = sorted(range(m), key=lambda k: ps[k] if ps[k] is not None else 1.0)
    adj = [1.0] * m
    run = 0.0
    for r, k in enumerate(order):
        p = ps[k] if ps[k] is not None else 1.0
        run = max(run, min(1.0, (m - r) * p))
        adj[k] = run
    return adj


def max_dd(r: np.ndarray) -> float:
    if len(r) == 0:
        return 0.0
    cum = np.cumsum(r)
    return float((np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:] - cum).max())


def evaluate(X: Ctx, trs: list[dict], months: float, seed: int) -> dict:
    """Statistics of a list of FILLED trades that already carry their matched random results (key 'rnd')."""
    out = {"n_filled": len(trs), "per_month": round(len(trs) / months, 2) if months > 0 else None}
    if not trs:
        return out
    days = np.array([X.f["tdate"][z["k"]] for z in trs])
    for T in (10, 15, 20):
        dec = [z for z in trs if z[T]["out"] != "TIMEOUT"]
        k = sum(z[T]["out"] == "WIN" for z in dec)
        nd = len(dec)
        lo, hi = H.wilson(k, nd) if nd else (math.nan, math.nan)
        rr = [z["rnd"]["hit"][T] for z in dec if z["rnd"]["hit"][T] is not None]
        diff = np.array([(1.0 if z[T]["out"] == "WIN" else 0.0) - z["rnd"]["hit"][T] for z in dec if z["rnd"]["hit"][T] is not None])
        dd = np.array([X.f["tdate"][z["k"]] for z in dec if z["rnd"]["hit"][T] is not None])
        net = np.array([z[T]["net"] for z in trs])
        wins_min = [z[T]["min"] for z in trs if z[T]["out"] == "WIN"]
        out[f"T{T}"] = {
            "decided": nd, "wins": int(k), "rate": k / nd if nd else None, "wilson95": [lo, hi],
            "timeouts": len(trs) - nd, "ambiguous": sum(z[T]["out"] == "AMBIGUOUS" for z in trs),
            "random_rate": float(np.mean(rr)) if rr else None,
            "minus_random": day_boot(diff, dd, seed + T) if len(diff) else {"n": 0},
            "gross_r": float(np.mean([z[T]["g"] for z in trs])), "net_r": day_boot(net, days, seed + 100 + T),
            "net_r_operator_cost": float(np.mean([z[T]["op"] for z in trs])),
            "net_r_stress": float(np.mean([z[T]["stress"] for z in trs])),
            "max_dd_r": max_dd(net), "median_min_to_target": float(np.median(wins_min)) if wins_min else None,
            "break_even_rate": float(np.mean([(SL * z["s"] + (z[T]["g"] - z[T]["net"]) * SL * z["s"]) / ((T + SL) * z["s"]) for z in trs])),
        }
    rn = np.array([z[10]["net"] - z["rnd"]["net"] for z in trs if z["rnd"]["net"] is not None])
    rd = np.array([X.f["tdate"][z["k"]] for z in trs if z["rnd"]["net"] is not None])
    out["net_minus_random_T10"] = day_boot(rn, rd, seed + 7) if len(rn) else {"n": 0}
    return out


# ---------------------------------------------------------------- precision ladder (numpy logistic)
def logit_fit(Xm: np.ndarray, y: np.ndarray, lam: float = 1.0, iters: int = 50) -> np.ndarray:
    A = np.c_[np.ones(len(Xm)), Xm]
    w = np.zeros(A.shape[1])
    R = np.eye(A.shape[1]) * lam
    R[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(A @ w, -30, 30)))
        g = A.T @ (p - y) + R @ w
        Hm = (A * (p * (1 - p))[:, None]).T @ A + R
        step = np.linalg.solve(Hm, g)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def logit_pred(w: np.ndarray, Xm: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(np.c_[np.ones(len(Xm)), Xm] @ w, -30, 30)))


def design(trs: list[dict]) -> np.ndarray:
    rows = []
    for z in trs:
        r = [float(z["fam"] == f) for f in FAMS[1:]] + [float(z["mode"] == "L")] + [z["fe"][k] for k in FEATS]
        rows.append(r)
    return np.array(rows, float)


def ladder_p(dev: list[dict], T: int) -> dict:
    """Out-of-fold probabilities on development (5 chronological folds, one-day purge), thresholds per level, and the
    final model fitted on all development trades."""
    dec = [z for z in dev if z[T]["out"] != "TIMEOUT"]
    dec.sort(key=lambda z: z["k"])
    Xd = design(dec)
    y = np.array([1.0 if z[T]["out"] == "WIN" else 0.0 for z in dec])
    tk = np.array([z["t_dec"] for z in dec])
    mu, sd = Xd.mean(0), Xd.std(0)
    sd[sd == 0] = 1.0
    Z = (Xd - mu) / sd
    oof = np.full(len(dec), np.nan)
    edges = np.linspace(0, len(dec), 6).astype(int)
    for a, b in itertools.pairwise(edges):
        lo_t, hi_t = tk[a], tk[b - 1]
        tr_m = (tk < lo_t - 86400) | (tk > hi_t + 86400)
        w = logit_fit(Z[tr_m], y[tr_m])
        oof[a:b] = logit_pred(w, Z[a:b])
    w_all = logit_fit(Z, y)
    order = np.argsort(-oof)
    cum_k = np.cumsum(y[order])
    nn = np.arange(1, len(order) + 1)
    prec = cum_k / nn
    thr = {}
    for lv in LEVELS:
        ok = np.nonzero((prec >= lv) & (nn >= 30))[0]
        if len(ok):
            m = ok.max()
            thr[str(lv)] = {"tau": float(oof[order[m]]), "oof_n": int(nn[m]), "oof_precision": float(prec[m])}
        else:
            thr[str(lv)] = None
    best = None
    ok30 = nn >= 30
    if ok30.any():
        m = int(np.argmax(np.where(ok30, prec, -1)))
        best = {"oof_n": int(nn[m]), "oof_precision": float(prec[m]), "tau": float(oof[order[m]])}
    return {"mu": mu.tolist(), "sd": sd.tolist(), "w": w_all.tolist(), "thresholds": thr, "best_oof_n30": best,
            "oof_auc": _auc(oof, y), "n_dev_decided": len(dec), "base_rate_dev": float(y.mean()) if len(y) else None,
            "coef_names": ["intercept"] + [f"fam_{f}" for f in FAMS[1:]] + ["mode_L"] + list(FEATS)}


def _auc(p: np.ndarray, y: np.ndarray) -> float | None:
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return None
    r = pd.Series(np.r_[pos, neg]).rank().to_numpy()
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def one_at_a_time(trs: list[dict]) -> list[dict]:
    out, busy = [], -1
    for z in sorted(trs, key=lambda z: (z["k"], z["fam"], z["mode"])):
        if z["k"] < busy:
            continue
        out.append(z)
        busy = z[10]["j"] + 1
    return out


# ---------------------------------------------------------------- manual entries (benchmark hook; never committed)
def score_manual(X: Ctx, C: dict, path: str) -> list[dict]:
    """CSV columns: utc (bar time or later), dir (BUY / SELL), entry (price). Each entry is raced from the first 5m bar
    at or after its time, at its own price, against the same matched random control (market mode)."""
    rows = pd.read_csv(path)
    out = []
    for r_, row in rows.iterrows():
        t = pd.Timestamp(row["utc"], tz="UTC") if pd.Timestamp(row["utc"]).tzinfo is None else pd.Timestamp(row["utc"])
        k = int(np.searchsorted(X.t, int(t.timestamp())))
        if k >= len(X.c) - 1:
            continue
        d = 1 if str(row["dir"]).upper().startswith("B") else -1
        E, s = float(row["entry"]), X.s[k]
        res = {"utc": str(t), "d": d, "E": E}
        for T in TPS:
            o_, _j, _px = race(X, k, k, d, E, SL * s, T * s)
            res[int(T)] = o_
        res["rnd"] = random_for(X, C, {"i": max(k - 1, 0), "d": d, "mode": "M", "lim": X.c[max(k - 1, 0)], "V": 1}, 900000 + int(r_))
        out.append(res)
    return out


# ---------------------------------------------------------------- the run
def run(rd: str, outp: str, registry: str | None = None, manual: str | None = None, log=print) -> dict:
    H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), "validation", REG)     # seal check (raises if sealed)
    H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), "holdout", REG)
    df = load_5m(rd)
    dh = H.data_hash(df)
    log(f"[b32] {len(df)} bars {df.index[0]} .. {df.index[-1]} hash {dh}")
    X = build(df)
    start_i = int(np.searchsorted(X.t, int((df.index[0] + WARMUP).timestamp())))
    setups = detect(X, start_i)
    for z in setups:
        z["t_dec"] = int(X.t[z["i"]])
        z["part"] = part_of(X.idx[z["i"]])
    log("[b32] setups: " + json.dumps({f: sum(z['fam'] == f for z in setups) for f in FAMS}))
    C = candidates(X, start_i)
    bounds = {"development": (X.idx[start_i], H.DEV[1]), "validation": H.VAL, "holdout": H.HOLD,
              "recent": (H.HOLD[1], X.idx[-1])}
    months = {p: (b[1] - b[0]).days / 30.44 for p, b in bounds.items()}
    months["oos"] = months["holdout"] + months["recent"]
    units = [(f, (f,)) for f in FAMS] + [("ANY", FAMS)]
    res = {"registration": REG, "data_hash": dh, "bars": len(df), "first": str(df.index[0]), "last": str(df.index[-1]),
           "seed": SEED, "k_random": K_RND, "units": {}, "funnel": {}, "ladders": {}}
    all_tr: dict = {}
    key = 0
    for name, fams in units:
        for mode in MODES:
            trs = run_trades(X, setups, fams, mode, name)
            filled = [z for z in trs if z.get("status") == "FILLED"]
            for z in filled:
                key += 1
                z["rnd"] = random_for(X, C, z, key)
                z["t_dec"] = int(X.t[z["i"]])
            all_tr[(name, mode)] = filled
            fun = {}
            for p in ("development", "validation", "holdout", "recent"):
                pt = [z for z in trs if z["part"] == p]
                fun[p] = {s_: sum(z.get("status") == s_ for z in pt) for s_ in ("FILLED", "NOT FILLED", "STRUCTURE", "NONE")}
            res["funnel"][f"{name}/{mode}"] = fun
            u = {}
            for p in ("development", "validation", "holdout", "recent", "oos"):
                sel = [z for z in filled if (z["part"] in ("holdout", "recent") if p == "oos" else z["part"] == p)]
                u[p] = evaluate(X, sel, months[p], SEED + zlib.crc32(f"{name}/{mode}/{p}".encode()) % 1000)
            res["units"][f"{name}/{mode}"] = u
            log(f"[b32] {name}/{mode}: filled dev {len([z for z in filled if z['part']=='development'])} "
                f"val {len([z for z in filled if z['part']=='validation'])} oos {len([z for z in filled if z['part'] in ('holdout','recent')])}")
    # verdicts (36 family primaries; Holm per partition on TP-first minus random)
    fam_keys = [(f"{f}/{m}", T) for f in FAMS for m in MODES for T in (10, 15, 20)]
    for p in ("validation", "oos"):
        ps = [res["units"][u][p].get(f"T{T}", {}).get("minus_random", {}).get("p_le_0") for u, T in fam_keys]
        adj = holm(ps)
        for (u, T), a in zip(fam_keys, adj):
            if f"T{T}" in res["units"][u][p]:
                res["units"][u][p][f"T{T}"]["holm_p"] = a
    verdict = {}
    for u, T in fam_keys + [(f"ANY/{m}", T) for m in MODES for T in (10, 15, 20)]:
        dv, vl, oo = (res["units"][u][p].get(f"T{T}") for p in ("development", "validation", "oos"))
        if not dv or not oo or oo["decided"] < 30:
            verdict[f"{u}/T{T}"] = "INSUFFICIENT"
            continue
        dev_ok = dv["decided"] > 0 and dv["net_r"]["mean"] > 0 and dv["random_rate"] is not None and dv["rate"] > dv["random_rate"]
        val_ok = bool(vl) and vl["decided"] >= 30 and vl["minus_random"].get("mean", 0) > 0 and vl["minus_random"].get("p_le_0", 1) < 0.05
        oos_ok = oo["minus_random"].get("mean", 0) > 0 and oo.get("holm_p", 1.0) < 0.05 and oo["net_r"]["ci95"][0] > 0
        verdict[f"{u}/T{T}"] = "SUPPORTED" if (dev_ok and val_ok and oos_ok) else "NOT SUPPORTED"
    res["verdicts"] = verdict
    # ladders, from every family-mode fill (not ANY)
    fam_fills = [z for (nm, m), v in all_tr.items() if nm != "ANY" for z in v]
    for T in (10, 15, 20):
        dev = [z for z in fam_fills if z["part"] == "development"]
        L = ladder_p(dev, T)
        mu, sd, w = np.array(L["mu"]), np.array(L["sd"]), np.array(L["w"])
        for z in fam_fills:
            z.setdefault("pp", {})[T] = float(logit_pred(w, ((design([z]) - mu) / sd))[0])
        rows = {}
        for lv in LEVELS:
            th = L["thresholds"][str(lv)]
            if th is None:
                rows[str(lv)] = {"status": "UNREACHABLE ON DEVELOPMENT"}
                continue
            r_ = {"tau": th["tau"], "dev_oof_n": th["oof_n"], "dev_oof_precision": th["oof_precision"]}
            for p in ("validation", "oos"):
                sel = one_at_a_time([z for z in fam_fills if (z["part"] in ("holdout", "recent") if p == "oos" else z["part"] == p)
                                     and z["pp"][T] >= th["tau"]])
                r_[p] = evaluate(X, sel, months[p], SEED + int(lv * 100) + T).get(f"T{T}", {"decided": 0})
                r_[p]["n_filled"] = len(sel)
                r_[p]["per_month"] = round(len(sel) / months[p], 2)
            oo = r_["oos"]
            r_["DEMONSTRATED"] = bool(oo.get("decided", 0) >= 30 and oo["rate"] >= lv and oo["random_rate"] is not None
                                      and oo["wilson95"][0] > max(oo["random_rate"], oo["break_even_rate"])
                                      and oo["net_r"]["ci95"][0] > 0)
            rows[str(lv)] = r_
        L["levels"] = rows
        chk = {}
        for kmin in range(3, 9):
            r_ = {}
            for p in ("development", "validation", "oos"):
                sel = one_at_a_time([z for z in fam_fills if (z["part"] in ("holdout", "recent") if p == "oos" else z["part"] == p)
                                     and z["chk"] >= kmin])
                r_[p] = evaluate(X, sel, months[p], SEED + kmin + T).get(f"T{T}", {"decided": 0})
                r_[p]["n_filled"] = len(sel)
                r_[p]["per_month"] = round(len(sel) / months[p], 2)
            chk[str(kmin)] = r_
        res["ladders"][f"T{T}"] = {"P": L, "C": chk}
    if manual:
        res["manual"] = {"n": len(score_manual(X, C, manual)), "note": "scored privately; rows not saved"}
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    if registry:
        for u, uv in res["units"].items():
            for p in ("development", "validation", "oos"):
                for T in (10, 15, 20):
                    x = uv[p].get(f"T{T}")
                    if not x:
                        continue
                    H.log_trial(registry, {"phase": REG, "partition": p, "signal": f"B32 {u} T{T}", "tf": "5min", "k": T, "h": HOR,
                                           "n": uv[p]["n_filled"], "resolved": x["decided"], "win_rate_resolved": x["rate"],
                                           "gross_r": x["gross_r"], "net_r": x["net_r"]["mean"], "max_dd_r": x["max_dd_r"],
                                           "data_hash": dh})
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--registry")
    ap.add_argument("--manual")
    a = ap.parse_args(argv)
    run(a.rd, a.out, a.registry, a.manual)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
