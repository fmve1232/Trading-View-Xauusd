"""B36 (research/registrations/B36.json): multi-bot research system. Bots 1-5 (trend, liquidity, structure, volatility /
regime, macro) score each hourly decision in both directions; four aggregators are compared by development forward-
chaining; Bot 7 recalibrates; Bot 8 vetoes; Bot 6 simulates ten entry methods with a bid / ask fill model.

  python -m quantum.research.b36 --rd <research-data checkout> --store <market-data checkout> --out <json>

Research code: never imported by production. Every value at a decision uses bars closed by it (tests/test_research_b36.py).
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import os
from statistics import NormalDist

import numpy as np
import pandas as pd

from .. import ta
from . import b32 as B
from . import b33 as B3
from . import b35 as B35
from . import harness as H

REG = "B36"
VAL0 = pd.Timestamp("2023-01-24 02:00", tz="UTC")
OOS0 = pd.Timestamp("2024-07-01", tz="UTC")
FRESH0 = pd.Timestamp("2026-12-02 22:00", tz="UTC")
PARTS = ("development", "validation", "oos", "fresh")
SCORED = ("validation", "oos")
STEP, HOR, WAIT = 12, 288, 12
SL0, TP0 = 13.0, 10.0
TPS = (10.0, 15.0, 20.0)
GEOM_SL = (8.0, 13.0, 20.0)
SLIP_IN, STOP_SLIP, LIMIT_MARGIN, COMM = 0.20, 0.07, 0.05, 0.000016
SWAP = {1: -1.07, -1: -0.47}
RISK, OZ = 650.0, 100.0
BOOT, SEED = 2000, 36
METHODS = ("A", "A5", "A15", "B", "C", "D", "E", "F", "G", "H")
BOTS = ("B1", "B2", "B3", "B4", "B5")
AGGS = ("O2", "O3", "O1", "O4")                                  # simplest first (the registered tie order)
NONMARKET = ("B", "C", "D", "E", "F", "G")                       # P2 candidates: A5 / A15 are delayed market orders
FAMILY_ENTRY = ("A5", "A15", "B", "C", "D", "E", "F", "G")       # the registered secondary family (8, each vs A on S2)
SENS = {"spread_x1.5": {"spread_mult": 1.5}, "spread_x2": {"spread_mult": 2.0},   # registered single-input sensitivities
        "slip_in_0": {"slip_in": 0.0}, "slip_in_0.40": {"slip_in": 0.40}}
PURGE = pd.Timedelta(hours=24)


def part36(t: pd.Timestamp) -> str:
    return "development" if t < VAL0 else "validation" if t < OOS0 else "oos" if t < FRESH0 else "fresh"


def spread_by_hour(idx: pd.DatetimeIndex) -> np.ndarray:
    """The broker's readings by UTC hour (B36: OBSERVED): Asia $0.50, London / New York $0.37, 20-22 UTC $0.80."""
    h = idx.hour.to_numpy()
    return np.where((h >= 22) | (h < 7), 0.50, np.where(h >= 20, 0.80, 0.37))


# ---------------------------------------------------------------- hourly bars, pivots and structure (as-of)
def hourly(X: B.Ctx, gi: np.ndarray) -> dict:
    starts = np.r_[max(gi[0] - STEP + 1, 0), gi[:-1] + 1]
    end = gi[-1] + 1
    Hh = np.maximum.reduceat(X.h[:end], starts)
    Ll = np.minimum.reduceat(X.l[:end], starts)
    return {"O": X.o[starts], "H": Hh, "L": Ll, "C": X.c[gi]}


def confirmed_pivots(Hh: np.ndarray, Ll: np.ndarray, w: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """ph[g] / pl[g]: a pivot at g - w confirmed at g (w points on each side)."""
    n = len(Hh)
    ph, pl = np.zeros(n, bool), np.zeros(n, bool)
    for g in range(2 * w, n):
        j = g - w
        if Hh[j] > Hh[j - w:j].max() and Hh[j] > Hh[j + 1:j + w + 1].max():
            ph[g] = True
        if Ll[j] < Ll[j - w:j].min() and Ll[j] < Ll[j + 1:j + w + 1].min():
            pl[g] = True
    return ph, pl


def structure(Hh, Ll, C, atr, w: int = 2) -> dict:
    """State (+1 rising highs and lows, -1 falling), BOS / CHoCH crossings at g, the last confirmed swing levels, recent
    confirmed pivots (for pools) and the breaks list (for retests). All from pivots confirmed by g."""
    n = len(C)
    ph, pl = confirmed_pivots(Hh, Ll, w)
    st, bos, choch = np.zeros(n, int), np.zeros(n, int), np.zeros(n, int)
    sh, sl_ = np.full(n, np.nan), np.full(n, np.nan)
    highs, lows, brk = [], [], []
    pools_h, pools_l = [], []
    breaks = []
    state = 0
    for g in range(n):
        if ph[g]:
            highs.append(Hh[g - w])
            pools_h.append((g - w, Hh[g - w]))
        if pl[g]:
            lows.append(Ll[g - w])
            pools_l.append((g - w, Ll[g - w]))
        if len(highs) >= 2 and len(lows) >= 2:
            state = 1 if (highs[-1] > highs[-2] and lows[-1] > lows[-2]) else -1 if (highs[-1] < highs[-2] and lows[-1] < lows[-2]) else 0
        st[g] = state
        if highs:
            sh[g] = highs[-1]
            if g > 0 and C[g] > highs[-1] >= C[g - 1]:
                (bos if state == 1 else choch if state == -1 else bos)[g] = 1 if state != 0 else 0
                breaks.append((g, highs[-1], 1))
        if lows:
            sl_[g] = lows[-1]
            if g > 0 and C[g] < lows[-1] <= C[g - 1]:
                (bos if state == -1 else choch if state == 1 else bos)[g] = -1 if state != 0 else 0
                breaks.append((g, lows[-1], -1))
        brk.append(len(breaks))
    return {"state": st, "bos": bos, "choch": choch, "sh": sh, "sl": sl_, "pools_h": pools_h, "pools_l": pools_l,
            "breaks": breaks, "brk_n": np.array(brk), "ph": ph, "pl": pl}


def recent_breaks(S: dict, g: int, k: int) -> list:
    """The breaks confirmed by g whose point is within the last k points (g - k .. g), oldest first."""
    out, br = [], S["breaks"]
    j = int(S["brk_n"][g]) - 1
    while j >= 0 and br[j][0] >= g - k:
        out.append(br[j])
        j -= 1
    return out[::-1]


def _asof_map(n: int, k: int, phase: int) -> np.ndarray:
    """Index into an every-k series for each grid point: the last k-point close at or before g (-1 before the first)."""
    g = np.arange(n)
    return np.where(g >= phase, (g - phase) // k, -1)


# ---------------------------------------------------------------- the five predictive bots' features
def features(X: B.Ctx, gi: np.ndarray, eur: pd.DataFrame | None, hmm: dict | None) -> dict:
    G = B35.grid_features(X, gi, eur, hmm)
    hb = hourly(X, gi)
    O, Hh, Ll, C = hb["O"], hb["H"], hb["L"], hb["C"]
    n = len(gi)
    atr = ta.atr(Hh, Ll, C, 14)
    pc = np.r_[C[0], C[:-1]]
    tr = np.maximum.reduce([Hh - Ll, np.abs(Hh - pc), np.abs(Ll - pc)])
    atr = np.where(np.isnan(atr), pd.Series(tr).expanding().mean().to_numpy(), atr)       # warm-up: as-of mean true range
    G.update(O=O, H=Hh, L=Ll, atr=atr)
    e20, e100, e200 = ta.ema(C, 20), ta.ema(C, 100), ta.ema(C, 200)
    c5 = X.c
    e5_20, e5_100 = ta.ema(c5, 20)[gi], ta.ema(c5, 100)[gi]
    k4 = _asof_map(n, 4, 3)
    C4 = C[3::4]
    e4_20, e4_100 = ta.ema(C4, 20), ta.ema(C4, 100)
    s4 = np.where(k4 >= 0, np.sign(e4_20[np.clip(k4, 0, None)] - e4_100[np.clip(k4, 0, None)]), 0.0)
    td = G["tdate"]
    dclose = pd.Series(C).groupby(td).last()
    de20, de100 = ta.ema(dclose.to_numpy(), 20), ta.ema(dclose.to_numpy(), 100)
    pos = np.searchsorted(dclose.index.to_numpy(), td) - 1                       # the previous, completed trading day
    sD = np.where(pos >= 0, np.sign(de20[np.clip(pos, 0, None)] - de100[np.clip(pos, 0, None)]), 0.0)
    G.update(e5_20=e5_20, e5_100=e5_100, e20=e20, e100=e100, e200=e200)     # intermediates, kept for the truncation test
    G["align"] = np.nan_to_num(np.sign(e5_20 - e5_100)) + np.nan_to_num(np.sign(e20 - e100)) + np.nan_to_num(s4) + np.nan_to_num(sD)
    G["s100_200"] = np.nan_to_num(np.sign(e100 - e200))
    sig = G["sigma"]
    roc = np.r_[np.full(12, np.nan), C[12:] / C[:-12] - 1.0]
    G["momz"] = np.nan_to_num(roc / (sig * math.sqrt(12)))
    G["exh"] = np.nan_to_num((C - e20) / atr)
    G["rsi"] = np.nan_to_num((ta.rsi(C, 14) - 50.0) / 50.0)
    stack_up = (e20 > e100) & (e100 > e200)
    stack_dn = (e20 < e100) & (e100 < e200)
    hi20 = pd.Series(C).rolling(20, min_periods=20).max().to_numpy()
    lo20 = pd.Series(C).rolling(20, min_periods=20).min().to_numpy()
    G["krule"] = np.where(stack_up & (C >= hi20), 1, np.where(stack_dn & (C <= lo20), -1, 0))
    S1 = structure(Hh, Ll, C, atr)
    G["S1"] = S1
    # liquidity
    eq = np.zeros(n, int)
    jh, vh = [j for j, _ in S1["pools_h"]], [v for _, v in S1["pools_h"]]
    jl, vl = [j for j, _ in S1["pools_l"]], [v for _, v in S1["pools_l"]]
    for g in range(n):
        lim = 0.1 * atr[g]
        ph_ = vh[bisect.bisect_right(jh, g - 48):bisect.bisect_right(jh, g - 2)]
        pl_ = vl[bisect.bisect_right(jl, g - 48):bisect.bisect_right(jl, g - 2)]
        bear = any(abs(a - b) <= lim and Hh[g] >= max(a, b) + lim and C[g] < max(a, b)
                   for x_, a in enumerate(ph_) for b in ph_[x_ + 1:])
        bull = any(abs(a - b) <= lim and Ll[g] <= min(a, b) - lim and C[g] > min(a, b)
                   for x_, a in enumerate(pl_) for b in pl_[x_ + 1:])
        eq[g] = -1 if (bear and not bull) else 1 if (bull and not bear) else 0
    G["eqsweep"] = eq
    rmaxH = pd.Series(Hh).shift(1).rolling(20, min_periods=20).max().to_numpy()
    rminL = pd.Series(Ll).shift(1).rolling(20, min_periods=20).min().to_numpy()
    fb = np.zeros(n, int)
    for g in range(4, n):
        bear = any(not np.isnan(rmaxH[j]) and C[j] > rmaxH[j] and C[g] < rmaxH[j] for j in range(g - 3, g))
        bull = any(not np.isnan(rminL[j]) and C[j] < rminL[j] and C[g] > rminL[j] for j in range(g - 3, g))
        fb[g] = -1 if (bear and not bull) else 1 if (bull and not bear) else 0
    G["failbo"] = fb
    G["disp"] = np.nan_to_num((C - O) / atr)
    sw = np.where(G["sweep"] != 0, G["sweep"], eq)
    ps = np.zeros(n, int)
    for g in range(3, n):
        for j in range(g - 3, g):
            if sw[j] != 0 and sw[j] * (C[g] - C[j]) > 0.5 * atr[g]:
                ps[g] = sw[j]
    G["postsweep"] = ps
    G["sweep_any"] = sw
    # structure
    rt = np.zeros(n, int)
    for g in range(n):
        for (gb, lvl, sgn) in recent_breaks(S1, g, 10):                          # oldest first: the latest wins
            if gb < g and abs(C[g] - lvl) <= 0.25 * atr[g]:
                rt[g] = sgn
    G["retest"] = rt
    H4 = np.maximum.reduceat(Hh, np.arange(0, n, 4)) if n >= 4 else Hh
    L4 = np.minimum.reduceat(Ll, np.arange(0, n, 4)) if n >= 4 else Ll
    k4c = _asof_map(n, 4, 3)
    n4 = len(C4)
    S4 = structure(H4[:n4], L4[:n4], C4, ta.atr(H4[:n4], L4[:n4], C4, 14))
    G["state4"] = np.where(k4c >= 0, S4["state"][np.clip(k4c, 0, n4 - 1)], 0)
    # volatility / regime
    ad = np.abs(np.diff(C, prepend=C[0]))
    G["er"] = np.nan_to_num(np.abs(C - np.r_[np.full(24, np.nan), C[:-24]]) / pd.Series(ad).rolling(24, min_periods=24).sum().to_numpy())
    s_ = X.s[gi]
    sd24 = sig * C * math.sqrt(24)
    G["f10"] = 2.0 * (1.0 - np.array([NormalDist().cdf(x) for x in np.nan_to_num(10 * s_ / np.maximum(sd24, 1e-9), nan=9.0)]))
    G["news"] = X.f["news30"][gi].astype(float)
    return G


def bot_matrices(G: dict, g: np.ndarray, d: np.ndarray) -> dict:
    """Direction-applied feature matrices of bots 1-5 for rows (g, d)."""
    df_ = d.astype(float)
    return {
        "B1": np.c_[G["align"][g] * df_, G["s100_200"][g] * df_, G["momz"][g] * df_, G["exh"][g] * df_, G["rsi"][g] * df_, (G["krule"][g] * df_ > 0)],
        "B2": np.c_[G["sweep"][g] * df_, G["eqsweep"][g] * df_, G["failbo"][g] * df_, G["disp"][g] * df_, G["postsweep"][g] * df_],
        "B3": np.c_[G["S1"]["state"][g] * df_, G["S1"]["bos"][g] * df_, G["S1"]["choch"][g] * df_, G["retest"][g] * df_, G["state4"][g] * df_],
        "B4": np.c_[np.log(np.maximum(G["vratio"][g], 1e-6)), G["er"][g], G["phv"][g], np.sign(G["mnext"][g]) * df_, G["cp_sign"][g] * df_, G["f10"][g]],
        "B5": np.c_[G["eur1"][g] * df_, G["eur4"][g] * df_, G["news"][g]],
    }


# ---------------------------------------------------------------- Bot 6: the execution simulator (bid / ask model)
class Sim:
    """mult scales the spread, both slippages and the commission (1.5 = the registered 1.5x cost); spread_mult and slip_in
    override one input for the registered sensitivities; swap_mult scales the DOCUMENTED swap (tests only)."""
    def __init__(self, X: B.Ctx, mult: float = 1.0, slip_in: float | None = None, spread_mult: float | None = None,
                 swap_mult: float = 1.0):
        self.X, self.m = X, mult
        self.sp = spread_by_hour(X.idx) * (mult if spread_mult is None else spread_mult)
        self.slip_in = SLIP_IN * mult if slip_in is None else slip_in
        self.stop_slip, self.comm = STOP_SLIP * mult, COMM * mult
        self.swap_mult = swap_mult
        self.td = X.f["tdate"]

    def market(self, k: int, d: int):
        X = self.X
        if k >= len(X.o):
            return None
        return k, X.o[k] + d * (self.sp[k] / 2 + self.slip_in), False

    def limit(self, i: int, d: int, L: float):
        """Buy limit: a later bar's ask trades through L by the margin (mid low <= L - spread / 2 - margin); fill at L, or
        at the open's ask when it gaps below L. Sells mirror on the bid."""
        X = self.X
        for j in range(i + 1, min(i + 1 + WAIT, len(X.o))):
            half = self.sp[j] / 2
            if d == 1 and X.l[j] + half <= L - LIMIT_MARGIN:
                return j, min(L, X.o[j] + half), True
            if d == -1 and X.h[j] - half >= L + LIMIT_MARGIN:
                return j, max(L, X.o[j] - half), True
        return None

    def stop_entry(self, i: int, d: int, lvl: float):
        """Buy stop: triggered when the ask reaches the level; fill max(level, open ask) + entry slippage. Sells mirror."""
        X = self.X
        for j in range(i + 1, min(i + 1 + WAIT, len(X.o))):
            half = self.sp[j] / 2
            if d == 1 and X.h[j] + half >= lvl:
                return j, max(lvl, X.o[j] + half) + self.slip_in, True
            if d == -1 and X.l[j] - half <= lvl:
                return j, min(lvl, X.o[j] - half) - self.slip_in, True
        return None

    def exits(self, f: int, d: int, sl: float, tps: tuple, fill_bar_ambiguous: bool) -> list:
        """For each target: (outcome, exit bar, exit price); outcome WIN / LOSS / AMBIGUOUS / TIMEOUT."""
        X = self.X
        j1 = min(f + HOR, len(X.o))
        o, h, l = X.o[f:j1], X.h[f:j1], X.l[f:j1]
        half = self.sp[f:j1] / 2
        if d == 1:
            eo, eh, el = o - half, h - half, l - half                           # the bid
            st = el <= sl
        else:
            eo, eh, el = o + half, h + half, l + half                           # the ask
            st = eh >= sl
        ks = int(np.argmax(st)) if st.any() else None
        out = []
        for tp in tps:
            tt = (eh >= tp) if d == 1 else (el <= tp)
            kt = int(np.argmax(tt)) if tt.any() else None
            if kt is not None and (ks is None or kt < ks):
                if kt == 0 and fill_bar_ambiguous:
                    out.append(("AMBIGUOUS", f, sl - d * self.stop_slip))
                else:
                    out.append(("WIN", f + kt, max(tp, eo[kt]) if d == 1 else min(tp, eo[kt])))
            elif ks is not None and kt is not None and ks == kt:
                if (d == 1 and eo[ks] >= tp) or (d == -1 and eo[ks] <= tp):
                    out.append(("WIN", f + ks, eo[ks]))
                elif (d == 1 and eo[ks] <= sl) or (d == -1 and eo[ks] >= sl):
                    out.append(("LOSS", f + ks, eo[ks] - d * self.stop_slip))
                else:
                    out.append(("AMBIGUOUS", f + ks, sl - d * self.stop_slip))
            elif ks is not None:
                if ks == 0 and fill_bar_ambiguous:
                    out.append(("AMBIGUOUS", f, sl - d * self.stop_slip))
                else:
                    px = min(sl, eo[ks]) if d == 1 else max(sl, eo[ks])
                    out.append(("LOSS", f + ks, px - d * self.stop_slip))
            else:
                last = j1 - 1
                out.append(("TIMEOUT", last, X.c[last] - d * self.sp[last] / 2))
        return out

    def excursion(self, f: int, j: int, d: int, fill: float) -> tuple[float, float]:
        """MFE and MAE in $ / oz on the exit side (bid for a long) over the fill bar .. the exit bar."""
        X = self.X
        half = self.sp[f:j + 1] / 2
        if d == 1:
            return float((X.h[f:j + 1] - half).max() - fill), float(fill - (X.l[f:j + 1] - half).min())
        return float(fill - (X.l[f:j + 1] + half).min()), float((X.h[f:j + 1] + half).max() - fill)

    def swap_oz(self, f: int, j: int, d: int) -> float:
        a, b = self.td[f], self.td[j]
        if b <= a:
            return 0.0
        nights = 0
        for day in np.unique(self.td[f:j + 1])[:-1]:
            nights += 3 if (int(day) + 3) % 7 == 2 else 1                     # the rollover after a Wednesday counts 3
        return SWAP[d] * nights * self.swap_mult

    def r_of(self, fill: float, d: int, sl: float, ex: tuple, f: int, size_px: float | None = None) -> tuple[float, float]:
        """Net R at the planned risk of $650 including cost. Size from the fill's own stop distance (registered); size_px
        replaces the fill only when the fill is on the wrong side of the stop (sized at the order's planned price).
        Volume step 0.01, minimum 0.01, maximum 50 lots (DOCUMENTED symbol specification)."""
        comm = self.comm * fill
        risk_oz = abs((fill if size_px is None else size_px) - sl) + comm + self.stop_slip
        lot = min(max(math.floor(RISK / (risk_oz * OZ) / 0.01 + 1e-9) * 0.01, 0.01), 50.0)
        out, j, px = ex
        pnl = d * (px - fill) - comm + self.swap_oz(f, j, d)
        return lot * OZ * pnl / RISK, lot * OZ

    def trade(self, i: int, d: int, method: str, G: dict, g: int, sl_d: float, tps_d: tuple, relative: bool = False) -> dict:
        """One signal with one entry method. Primary: levels anchored to ref = the next open (registered); relative=True:
        the registered secondary, SL and TP measured from the method's own fill."""
        X = self.X
        s = X.s[i]
        ref = X.o[i + 1] if i + 1 < len(X.o) else X.c[i]
        sl = ref - d * sl_d * s
        tps = tuple(ref + d * t * s for t in tps_d)
        c, atr = X.c[i], G["atr"][g]
        f, plan = None, ref
        if method == "H":
            return {"placed": False, "filled": False}
        if method in ("A", "A5", "A15"):
            f = self.market(i + {"A": 1, "A5": 2, "A15": 4}[method], d)
            if f is not None:
                plan = X.o[f[0]]
        else:
            L = None
            if method == "B":
                L = c - d * 2.0 * s
            elif method == "C":
                L = c - d * 0.5 * atr
            elif method == "G":
                L = c - d * 0.5 * G["sigma"][g] * c * math.sqrt(2)
            elif method == "D":
                sw = G["S1"]["sl"][g] if d == 1 else G["S1"]["sh"][g]
                if not np.isnan(sw):
                    L = sw + d * 0.1 * atr
                    if not (0 < d * (c - L) <= 1.5 * atr):                    # below the close and within 1.5 ATR
                        L = None
            elif method == "F":
                for (_gb, lvl, sgn) in reversed(recent_breaks(G["S1"], g, 10)):
                    if sgn == d and d * (c - lvl) > 0:
                        L = lvl
                        break
            if method == "E":
                if G["sweep_any"][g] == d:
                    lvl = (X.h[i] + 0.05) if d == 1 else (X.l[i] - 0.05)
                    f, plan = self.stop_entry(i, d, lvl), lvl
                else:
                    return {"placed": False, "filled": False}
            elif L is None or (not relative and d * (L - sl) <= 0.5 * s):     # a limit at or near the stop is not placed
                return {"placed": False, "filled": False}
            else:
                f, plan = self.limit(i, d, L), L
        if f is None:
            return {"placed": True, "filled": False}
        k, fill, amb = f
        if relative:
            sl = fill - d * sl_d * s
            tps = tuple(fill + d * t * s for t in tps_d)
        base = self.market(i + 1, d)
        imp = d * (base[1] - fill) if base else 0.0
        if d * (fill - sl) <= 0:
            # filled on the wrong side of the stop (a gap through both): closed at once at the fill bar's open exit price
            half = self.sp[k] / 2
            px = (min(sl, X.o[k] - half) if d == 1 else max(sl, X.o[k] + half)) - d * self.stop_slip
            return {"placed": True, "filled": True, "fill_bar": k, "fill": fill, "sl": sl, "ex": [("LOSS", k, px)] * len(tps),
                    "improve": imp, "size_px": plan, "degenerate": True}
        ex = self.exits(k, d, sl, tps, amb)
        return {"placed": True, "filled": True, "fill_bar": k, "fill": fill, "ex": ex, "sl": sl, "improve": imp}


def per_signal_r(sim: Sim, t: dict, d: int, k: int = 0) -> float:
    """A signal's net R in the per-signal accounting: a missed or unplaced order stays in it at 0 R."""
    if not t.get("filled"):
        return 0.0
    return sim.r_of(t["fill"], d, t["sl"], t["ex"][k], t["fill_bar"], t.get("size_px"))[0]


# ---------------------------------------------------------------- statistics helpers
def _days_boot(vals: np.ndarray, days: np.ndarray, seed: int) -> dict:
    if len(vals) == 0:
        return {"n": 0}
    ud, inv = np.unique(days, return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(ud))
    c = np.bincount(inv, minlength=len(ud)).astype(float)
    bi = H.seeded_rng(seed).integers(0, len(ud), (BOOT, len(ud)))
    bs = s[bi].sum(1) / np.maximum(c[bi].sum(1), 1)
    return {"n": int(len(vals)), "days": int(len(ud)), "mean": float(vals.mean()),
            "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "p_le_0": float(np.mean(bs <= 0))}


def max_dd(r: np.ndarray, days: np.ndarray, seed: int) -> dict:
    if len(r) == 0:
        return {}
    ud, inv = np.unique(days, return_inverse=True)
    daily = np.bincount(inv, weights=r, minlength=len(ud))
    def dd(x):
        cs = np.cumsum(x, axis=-1)
        return np.max(np.maximum.accumulate(cs, axis=-1) - cs, axis=-1)
    bi = H.seeded_rng(seed).integers(0, len(ud), (BOOT, len(ud)))
    return {"observed_R": float(dd(daily)), "mc95_R": float(np.percentile(dd(daily[bi]), 95))}


def holm(ps: list) -> list:
    return B.holm(ps)


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


# ---------------------------------------------------------------- orchestrator
def _brier(p, y):
    return float(np.mean((p - y) ** 2))


def agg_fit(name: str, L: np.ndarray, y: np.ndarray, phv: np.ndarray, p0: float) -> dict:
    if name == "O1":
        return {"w": B.logit_fit(L, y, lam=1.0)}
    if name == "O4":
        hi = phv > 0.5
        return {"w_hi": B.logit_fit(L[hi], y[hi], lam=1.0) if hi.sum() > 50 else B.logit_fit(L, y, lam=1.0),
                "w_lo": B.logit_fit(L[~hi], y[~hi], lam=1.0) if (~hi).sum() > 50 else B.logit_fit(L, y, lam=1.0)}
    P = 1 / (1 + np.exp(-L))
    if name == "O2":
        bss = np.array([1 - _brier(P[:, k], y) / _brier(np.full(len(y), p0), y) for k in range(L.shape[1])])
        return {"w": np.maximum(bss, 0.0)}
    ll = np.array([np.sum(y * np.log(np.clip(P[:, k], 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - P[:, k], 1e-9, 1))) for k in range(L.shape[1])])
    sc = ll - 0.5 * np.array([6, 5, 5, 6, 3][:L.shape[1]]) * math.log(max(len(y), 2))
    w = np.exp(sc - sc.max())
    return {"w": w / w.sum()}


def agg_pred(name: str, prm: dict, L: np.ndarray, phv: np.ndarray, p0: float) -> np.ndarray:
    if name == "O1":
        return B.logit_pred(prm["w"], L)
    if name == "O4":
        hi = phv > 0.5
        return np.where(hi, B.logit_pred(prm["w_hi"], L), B.logit_pred(prm["w_lo"], L))
    if name == "O2":
        w = prm["w"]
        if w.sum() <= 0:
            return np.full(len(L), p0)
        z = logit(np.array([p0]))[0] + (w * (L - logit(np.array([p0]))[0])).sum(1) / w.sum()
        return 1 / (1 + np.exp(-z))
    return (prm["w"] * (1 / (1 + np.exp(-L)))).sum(1)


# ---------------------------------------------------------------- the study
def _nz(x, default=-9.0) -> float:
    return default if x is None else float(x)


def analyse(df: pd.DataFrame, eur: pd.DataFrame | None, light: bool = False, log=print, keep_masks: bool = False,
            cost: float = 1.0) -> dict:
    """cost scales every cost input including swap (1 = the registered model; 0 = a cost-free check in the tests)."""
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, STEP)
    G = features(X, gi, eur, None)
    n = len(gi)
    g = np.repeat(np.arange(n), 2)
    d = np.tile([1, -1], n)
    ti = X.idx[gi[g]]
    part = np.array([part36(t) for t in ti])
    days = G["tdate"][g]
    SC = tuple(p for p in SCORED if (part == p).sum() > 100)
    sim = Sim(X, cost, swap_mult=cost)
    sim15 = Sim(X, 1.5 * cost, swap_mult=cost)
    log(f"rows {len(g)}; simulating market entries")
    # market entry (A) at the primary geometry: the bots' label and the arms' outcome
    tr = [sim.trade(int(gi[a]), int(b), "A", G, int(a), SL0, TPS) for a, b in zip(g, d)]
    def outcome_arrays(trs, k=0, sim_=sim):
        out = np.array([t["ex"][k][0] if t.get("filled") else "MISSED" for t in trs])
        r = np.array([per_signal_r(sim_, t, int(dd_), k) for t, dd_ in zip(trs, d)])
        return out, r
    outA, rA = outcome_arrays(tr, 0)
    y = (outA == "WIN").astype(float)
    dec = np.isin(outA, ("WIN", "LOSS", "AMBIGUOUS"))
    M = bot_matrices(G, g, d)
    devfit = (part == "development") & (ti < VAL0 - PURGE) & dec
    p0 = float(y[devfit].mean())
    # development forward-chaining: 4 time blocks
    dev_t = ti[part == "development"]
    edges = [dev_t.min() + (dev_t.max() - dev_t.min()) * k / 4 for k in range(5)]
    block = np.full(len(g), -1)
    for k in range(4):
        block[(part == "development") & (ti >= edges[k]) & (ti <= edges[k + 1])] = k
    oof = {b: np.full(len(g), np.nan) for b in BOTS}
    for k in (1, 2, 3):
        fitm = dec & (block >= 0) & (block < k) & (ti < edges[k] - PURGE)
        sc = block == k
        for b in BOTS:
            w = B.logit_fit(M[b][fitm], y[fitm], lam=1.0)
            oof[b][sc] = B.logit_pred(w, M[b][sc])
    Wfinal = {b: B.logit_fit(M[b][devfit], y[devfit], lam=1.0) for b in BOTS}
    P = {b: B.logit_pred(Wfinal[b], M[b]) for b in BOTS}
    for b in BOTS:
        P[b][block >= 1] = oof[b][block >= 1]                       # development rows carry out-of-fold values
    Lmat = np.c_[[logit(P[b]) for b in BOTS]].T
    Loof = np.c_[[logit(oof[b]) for b in BOTS]].T
    phv = G["phv"][g]
    # level 2: aggregators evaluated out of fold on blocks 2, 3
    agg_oof = {a: np.full(len(g), np.nan) for a in AGGS}
    for k in (2, 3):
        fitm = dec & (block >= 1) & (block < k) & (ti < edges[k] - PURGE)
        sc = block == k
        for a in AGGS:
            agg_oof[a][sc] = agg_pred(a, agg_fit(a, Loof[fitm], y[fitm], phv[fitm], p0), Loof[sc], phv[sc], p0)
    l2 = (block >= 2) & dec
    agg_brier = {a: _brier(agg_oof[a][l2], y[l2]) for a in AGGS}
    best = min(agg_brier.values())
    chosen = next(a for a in AGGS if agg_brier[a] - best <= 0.0001)
    fitall = dec & (block >= 1)
    aggs_final = {a: agg_fit(a, Loof[fitall], y[fitall], phv[fitall], p0) for a in AGGS}
    PE = {a: agg_pred(a, aggs_final[a], Lmat, phv, p0) for a in AGGS}
    for a in AGGS:
        PE[a][block >= 2] = agg_oof[a][block >= 2]
    pens = PE[chosen]
    thr_agg = {a: float(np.percentile(agg_oof[a][l2], 80)) for a in AGGS}
    thr_ens = thr_agg[chosen]
    thr_bot = {b: float(np.percentile(oof[b][(block >= 1) & dec], 80)) for b in BOTS}
    # Bot 7: Platt recalibration on level-2 out-of-fold
    wcal = B.logit_fit(logit(agg_oof[chosen][l2])[:, None], y[l2], lam=1e-6)
    pcal = B.logit_pred(wcal, logit(pens)[:, None])
    # Bot 8: vetoes
    sig = G["sigma"][g]
    devg = part == "development"
    gap = np.r_[False, np.diff(X.t[gi]) > 3600 + 1800][g]
    veto = {"V1_reopen": gap,
            "V2_conflict": np.sum([P[b] < thr_low for b, thr_low in ((b, np.percentile(oof[b][(block >= 1) & dec], 20)) for b in BOTS)], axis=0) >= 2,
            "V3_abnormal_vol": sig > np.nanpercentile(sig[devg], 99),
            "V4_infeasible": G["f10"][g] < np.nanpercentile(G["f10"][g][devg], 10),
            "V5_cost": (sim.sp[gi[g] + 1] + sim.slip_in + sim.comm * X.c[gi[g]]) > 0.15 * TP0 * X.s[gi[g]],  # spread + entry slip + commission
            "V6_release_window": G["news"][g] > 0}
    vetoed = np.any(np.c_[list(veto.values())].T, axis=1)
    corr = np.corrcoef(Lmat[devg].T).tolist()
    # matched strata (session x direction x volatility tercile; terciles from development)
    lv = np.log(np.maximum(G["vratio"][g], 1e-6))
    q1, q2 = np.percentile(lv[devg], [100 / 3, 200 / 3])
    strata = G["sess"][g] * 6 + (d > 0) * 3 + np.digitize(lv, [q1, q2])
    sel = {f"bot_{b}": P[b] >= thr_bot[b] for b in BOTS}
    sel.update({f"agg_{a}": PE[a] >= thr_agg[a] for a in AGGS})
    sel["ensemble"] = pens >= thr_ens
    sel["ensemble_veto"] = sel["ensemble"] & ~vetoed
    sel["k_rule"] = G["krule"][g] * d > 0
    sel["trend_baseline"] = G["ret24"][g] * d > 0
    sel["random_all"] = np.ones(len(g), bool)
    res = {"scored": list(SC), "p0_development": p0, "rows": {p: int((part == p).sum()) for p in PARTS}, "decided": {p: int(((part == p) & dec).sum()) for p in PARTS},
           "ambiguous_share_market": {p: float(np.mean(outA[part == p] == "AMBIGUOUS")) if (part == p).any() else None for p in PARTS},
           "aggregator_oof_brier": agg_brier, "aggregator_chosen": chosen,
           "thresholds": {"ensemble": thr_ens, **thr_bot, **{f"agg_{a}": v_ for a, v_ in thr_agg.items()}},
           "bot_logit_correlation_dev": corr, "duplicated_pairs": [[BOTS[i_], BOTS[j_]] for i_ in range(5) for j_ in range(i_ + 1, 5) if abs(corr[i_][j_]) > 0.8],
           "veto_counts": {k: int(v.sum()) for k, v in veto.items()}, "calibration_platt": wcal.tolist()}
    # market-entry arms at the primary geometry, 1x and 1.5x cost
    tr15 = [sim15.trade(int(gi[a]), int(b), "A", G, int(a), SL0, (TP0,)) for a, b in zip(g, d)]
    out15, r15 = outcome_arrays(tr15, 0, sim15)
    y15, dec15 = (out15 == "WIN").astype(float), np.isin(out15, ("WIN", "LOSS", "AMBIGUOUS"))
    probs = {**{f"bot_{b}": P[b] for b in BOTS}, **{f"agg_{a}": PE[a] for a in AGGS}, "ensemble": pens, "ensemble_calibrated": pcal}
    thr_of = {**{f"bot_{b}": thr_bot[b] for b in BOTS}, **{f"agg_{a}": thr_agg[a] for a in AGGS}, "ensemble": thr_ens}
    arms = {}
    for name, m in sel.items():
        arms[name] = {}
        for pi_, p in enumerate(PARTS):
            mm = part == p
            if not mm.any():
                continue
            if name in thr_of:
                pr, thr = probs[name], thr_of[name]
            else:
                pr, thr = m.astype(float), 0.5
            sc = B35.score(pr[mm], p0, y[mm], dec[mm], rA[mm], r15[mm], strata[mm], days[mm], thr, SEED + 10 * pi_)
            if name not in thr_of:                       # a 0 / 1 selection is not a probability: no Brier skill or AUC
                for k_ in ("brier", "brier_base", "bss", "bss_ci95", "auc", "calibration"):
                    sc.pop(k_, None)
                sc["probability_fields"] = ("the veto selects; p is arm 3's" if name == "ensemble_veto" else "a rule, not a probability")
            sm = m & mm
            sc["net_r_test"] = _days_boot(rA[sm], days[sm], SEED + 7)
            sc["max_dd"] = max_dd(rA[sm], days[sm], SEED + 8)
            arms[name][p] = sc
    for pi_, p in enumerate(PARTS):                      # arm 4 at 1.5x cost: the lift and net R the edge rule reads
        mm = part == p
        if p in arms["ensemble_veto"]:
            s15 = B35.score(sel["ensemble_veto"][mm].astype(float), p0, y15[mm], dec15[mm], r15[mm], r15[mm], strata[mm], days[mm], 0.5,
                            SEED + 20 + pi_)
            arms["ensemble_veto"][p]["at_1_5x_cost"] = {"selected_decided": s15.get("selected_decided"), "selected_rate": s15.get("selected_rate"),
                                                        "matched_rate": s15.get("matched_rate"), "lift": s15.get("lift"),
                                                        "lift_ci95": s15.get("lift_ci95"), "net_r": s15.get("net_r_1x")}
    if "ensemble_calibrated" in probs:
        arms["ensemble_calibrated"] = {p: B35.score(pcal[part == p], p0, y[part == p], dec[part == p], rA[part == p], r15[part == p],
                                                    strata[part == p], days[part == p], 1.1, SEED + 99) for p in PARTS if (part == p).any()}
    res["arms"] = arms
    calci = {}
    for p in SC:
        mm = (part == p) & dec
        if mm.sum() < 30:
            continue
        ud, inv = np.unique(days[mm], return_inverse=True)
        lp, yy = logit(pcal[mm]), y[mm]
        rng = H.seeded_rng(SEED + 77)
        groups = [[] for _ in range(len(ud))]
        for r_i, k_ in enumerate(inv):
            groups[k_].append(r_i)
        groups = [np.array(x_) for x_ in groups]
        sl_, ic_ = [], []
        for _ in range(200):
            pick = rng.integers(0, len(ud), len(ud))
            rows = np.concatenate([groups[k_] for k_ in pick])
            w = B.logit_fit(lp[rows][:, None], yy[rows], lam=1e-6)
            ic_.append(w[0]); sl_.append(w[1])
        calci[p] = {"slope_ci95": [float(np.percentile(sl_, 2.5)), float(np.percentile(sl_, 97.5))],
                    "intercept_ci95": [float(np.percentile(ic_, 2.5)), float(np.percentile(ic_, 97.5))]}
    res["calibration_ci"] = calci
    # ablation: leave one bot out of the chosen aggregator
    abl = {}
    for k_, b in enumerate(BOTS):
        keep = [x for x in range(5) if x != k_]
        prm = agg_fit(chosen, Loof[fitall][:, keep], y[fitall], phv[fitall], p0)
        pa = agg_pred(chosen, prm, Lmat[:, keep], phv, p0)
        ta_ = float(np.percentile(agg_pred(chosen, prm, Loof[l2][:, keep], phv[l2], p0), 80))
        abl[b] = {}
        for p in SC:
            mm = (part == p)
            if p not in arms["ensemble"]:
                continue
            s1 = B35.score(pa[mm], p0, y[mm], dec[mm], rA[mm], r15[mm], strata[mm], days[mm], ta_, SEED + 50 + k_)
            full = arms["ensemble"][p]
            md = mm & dec
            inc = (pa[md] - y[md]) ** 2 - (pens[md] - y[md]) ** 2               # > 0: removing the bot worsens the Brier score
            abl[b][p] = {"bss_without": s1.get("bss"), "bss_with": full.get("bss"), "net_r_without": s1.get("net_r_1x"),
                         "net_r_with": full.get("net_r_1x"), "brier_increase_without": _days_boot(inc, days[md], SEED + 60 + k_)}
    for p in SC:
        bs_ = [b for b in BOTS if p in abl[b]]
        for b, a in zip(bs_, holm([abl[b][p]["brier_increase_without"].get("p_le_0", 1.0) for b in bs_])):
            abl[b][p]["holm_p"] = a
    res["ablation"] = abl
    res["veto_cost"] = {k: {p: {"vetoed_selected": int((sel["ensemble"] & v & (part == p)).sum()),
                               "their_tp_first": float(y[sel["ensemble"] & v & (part == p) & dec].mean()) if (sel["ensemble"] & v & (part == p) & dec).any() else None,
                               "their_net_r": float(rA[sel["ensemble"] & v & (part == p)].mean()) if (sel["ensemble"] & v & (part == p)).any() else None}
                           for p in SC} for k, v in veto.items()}
    if keep_masks:
        res["masks"] = {"vetoed": vetoed, "ensemble": sel["ensemble"], "ensemble_veto": sel["ensemble_veto"], "part": part, **veto,
                        "probs": probs, "t": X.t[gi[g]], "d": d}
    if light:
        res["verdicts"] = verdicts(res)
        return res
    # target test: market entry, 9 geometries
    log("target test")
    tt = {}
    for slv in GEOM_SL:
        trs = tr if slv == SL0 else [sim.trade(int(gi[a]), int(b), "A", G, int(a), slv, TPS) for a, b in zip(g, d)]
        for k, tpv in enumerate(TPS):
            o_, r_ = outcome_arrays(trs, k)
            rub = np.where(o_ == "AMBIGUOUS", np.array([sim.r_of(t["fill"], int(dd_), t["sl"], ("WIN", t["ex"][k][1], t["sl"] + dd_ * (tpv + slv) * X.s[gi[a]]), t["fill_bar"])[0]
                                                        if t.get("filled") else 0.0 for t, dd_, a in zip(trs, d, g)]), r_)
            bars = np.array([(t["ex"][k][1] - t["fill_bar"]) if t.get("filled") else 0 for t in trs])
            be = (slv + 0.0) / (slv + tpv)
            win_r, loss_r = r_[o_ == "WIN"], -r_[np.isin(o_, ("LOSS", "AMBIGUOUS"))]
            be_cost = float(loss_r.mean() / (win_r.mean() + loss_r.mean())) if len(win_r) and len(loss_r) else None
            for name in ("random_all", "ensemble", "ensemble_veto", "k_rule", "trend_baseline") + tuple(f"bot_{b}" for b in BOTS):
                for p in PARTS:
                    mm = sel[name] & (part == p)
                    if not mm.any():
                        continue
                    dd2 = np.isin(o_[mm], ("WIN", "LOSS", "AMBIGUOUS"))
                    tt.setdefault(name, {}).setdefault(f"sl{slv:g}_tp{tpv:g}", {})[p] = {
                        "n": int(mm.sum()), "decided": int(dd2.sum()), "tp_first": float(np.mean(o_[mm][dd2] == "WIN")) if dd2.any() else None,
                        "sl_first": float(np.mean(o_[mm][dd2] == "LOSS")) if dd2.any() else None,
                        "ambiguous": float(np.mean(o_[mm][dd2] == "AMBIGUOUS")) if dd2.any() else None,
                        "no_edge_rate": be, "break_even_after_cost": be_cost, "net_r": _days_boot(r_[mm], days[mm], SEED + 3), "net_r_upper_bound": float(r_[mm].mean() + (rub[mm] - r_[mm]).mean()),
                        "net_usd_per_trade": float(r_[mm].mean() * RISK), "max_dd": max_dd(r_[mm], days[mm], SEED + 4),
                        "median_bars_to_exit": float(np.median(bars[mm]))}
    res["target_test"] = tt
    # entry-price study: S2 (every row) and S1 (ensemble + veto); levels anchored; missed = 0 R
    log("entry study")
    ent, per_signal = {}, {}
    sx = X.s[gi[g]]
    for meth in METHODS:
        trs = tr if meth == "A" else [sim.trade(int(gi[a]), int(b), meth, G, int(a), SL0, TPS) for a, b in zip(g, d)]
        trr = [sim.trade(int(gi[a]), int(b), meth, G, int(a), SL0, (TP0,), relative=True) for a, b in zip(g, d)]
        placed = np.array([bool(t.get("placed", True)) for t in trs])
        filled = np.array([bool(t.get("filled")) for t in trs])
        outs = [np.array([t["ex"][k][0] if t.get("filled") else "MISSED" for t in trs]) for k in range(len(TPS))]
        r_ = np.array([per_signal_r(sim, t, int(dd_)) for t, dd_ in zip(trs, d)])
        r_rel = np.array([per_signal_r(sim, t, int(dd_)) for t, dd_ in zip(trr, d)])
        imp = np.array([t.get("improve", 0.0) if t.get("filled") else np.nan for t in trs])
        hold = np.array([(t["ex"][0][1] - t["fill_bar"]) if t.get("filled") else np.nan for t in trs], float)
        exc = np.array([sim.excursion(t["fill_bar"], t["ex"][0][1], int(dd_), t["fill"]) if t.get("filled") else (np.nan, np.nan)
                        for t, dd_ in zip(trs, d)], float).reshape(len(trs), 2)
        degen = np.array([bool(t.get("degenerate")) for t in trs])
        per_signal[meth] = r_
        for setname, smask in (("S2", np.ones(len(g), bool)), ("S1", sel["ensemble_veto"])):
            for p in PARTS:
                mm = smask & (part == p)
                if not mm.any():
                    continue
                fm = mm & filled
                missed = mm & ~filled
                row = {"signals": int(mm.sum()), "placed": float(placed[mm].mean()), "fill_rate": float(filled[mm].mean()),
                       "entry_improvement_usd_oz": float(np.nanmean(imp[fm])) if fm.any() else None}
                for k, tpv in enumerate(TPS):
                    dk = fm & np.isin(outs[k], ("WIN", "LOSS", "AMBIGUOUS"))
                    row[f"tp{tpv:g}_first_filled"] = float(np.mean(outs[k][dk] == "WIN")) if dk.any() else None
                    if k == 0:
                        row["sl_first_filled"] = float(np.mean(outs[0][dk] == "LOSS")) if dk.any() else None
                        row["ambiguous_filled"] = float(np.mean(outs[0][dk] == "AMBIGUOUS")) if dk.any() else None
                        row["timeout_filled"] = float(np.mean(outs[0][fm] == "TIMEOUT")) if fm.any() else None
                row.update({
                    "mfe_usd_oz_median": float(np.median(exc[fm, 0])) if fm.any() else None,
                    "mae_usd_oz_median": float(np.median(exc[fm, 1])) if fm.any() else None,
                    "mfe_s_median": float(np.median(exc[fm, 0] / sx[fm])) if fm.any() else None,
                    "mae_s_median": float(np.median(exc[fm, 1] / sx[fm])) if fm.any() else None,
                    "hold_bars_median": float(np.median(hold[fm])) if fm.any() else None,
                    "net_r_per_signal": _days_boot(r_[mm], days[mm], SEED + 5),
                    "net_r_per_fill": float(r_[fm].mean()) if fm.any() else None,
                    "r_max_fill": float(r_[fm].max()) if fm.any() else None,
                    "gap_through_stop_fills": int((degen & mm).sum()),
                    "missed_signals": int(missed.sum()), "missed_winners_share": float(np.mean(outA[missed] == "WIN")) if missed.any() else None,
                    "missed_market_net_r": float(rA[missed].mean()) if missed.any() else None,
                    "relative_levels_net_r_per_signal": float(r_rel[mm].mean())})
                ent.setdefault(setname, {}).setdefault(meth, {})[p] = row
    # P2: the best non-market method on development S2 (net R per signal), paired against A per signal
    devm = part == "development"
    best_m = max(NONMARKET, key=lambda m_: per_signal[m_][devm].mean())
    res["entry_best_method_dev"] = best_m
    res["entry_dev_ranking"] = {m_: float(per_signal[m_][devm].mean()) for m_ in METHODS}
    trb15 = [sim15.trade(int(gi[a]), int(b), best_m, G, int(a), SL0, (TP0,)) for a, b in zip(g, d)]
    rb15 = np.array([per_signal_r(sim15, t, int(dd_)) for t, dd_ in zip(trb15, d)])
    p2 = {}
    for p in SC:
        mm = part == p
        diff = per_signal[best_m][mm] - per_signal["A"][mm]
        p2[p] = {**_days_boot(diff, days[mm], SEED + 6), "sd_of_difference": float(np.std(diff)),
                 "diff_at_1_5x_cost": float((rb15[mm] - r15[mm]).mean())}
        for m_ in FAMILY_ENTRY:
            ent["S2"][m_][p]["paired_vs_A"] = _days_boot(per_signal[m_][mm] - per_signal["A"][mm], days[mm], SEED + 9)
        s1m = mm & sel["ensemble_veto"]
        if s1m.any():
            for m_ in FAMILY_ENTRY:
                ent["S1"][m_][p]["paired_vs_A"] = _days_boot(per_signal[m_][s1m] - per_signal["A"][s1m], days[s1m], SEED + 11)
    res["entry"] = ent
    res["P2"] = p2
    for p in SC:
        for m_, a in zip(FAMILY_ENTRY, holm([ent["S2"][m_][p]["paired_vs_A"]["p_le_0"] for m_ in FAMILY_ENTRY])):
            ent["S2"][m_][p]["paired_vs_A"]["holm_p"] = a
    # the registered sensitivities: spread x1.5 / x2, entry slippage $0 / $0.40 (one input at a time)
    log("sensitivities")
    sens = {}
    for nm, kw in SENS.items():
        sm_ = Sim(X, cost, swap_mult=cost, **kw)
        rs = {"H": np.zeros(len(g))}
        for meth in METHODS[:-1]:
            trs = [sm_.trade(int(gi[a]), int(b), meth, G, int(a), SL0, (TP0,)) for a, b in zip(g, d)]
            rs[meth] = np.array([per_signal_r(sm_, t, int(dd_)) for t, dd_ in zip(trs, d)])
        sens[nm] = {}
        for p in PARTS:
            mm = part == p
            if not mm.any():
                continue
            a4 = sel["ensemble_veto"] & mm
            sens[nm][p] = {"arm4_market_net_r": float(rs["A"][a4].mean()) if a4.any() else None,
                           "random_all_market_net_r": float(rs["A"][mm].mean()),
                           "S2_net_r_per_signal": {m_: float(rs[m_][mm].mean()) for m_ in METHODS},
                           "S2_best_minus_A": float((rs[best_m][mm] - rs["A"][mm]).mean()),
                           "S1_net_r_per_signal": {m_: (float(rs[m_][a4].mean()) if a4.any() else None) for m_ in METHODS}}
    res["sensitivity"] = sens
    # P1 and the primary Holm
    prim = {}
    for p in SC:
        a4 = arms["ensemble_veto"][p]
        ps = [a4.get("lift_p", 1.0), a4["net_r_test"].get("p_le_0", 1.0), p2[p]["p_le_0"]]
        adj = holm(ps)
        prim[p] = {"P1a_lift_p": ps[0], "P1b_net_r_p": ps[1], "P2_p": ps[2], "holm": dict(zip(("P1a", "P1b", "P2"), adj))}
    res["primary"] = prim
    for p in SC:
        ps = [arms[f"bot_{b}"][p].get("lift_p", 1.0) for b in BOTS]
        for b, a in zip(BOTS, holm(ps)):
            arms[f"bot_{b}"][p]["holm_p_family"] = a
    res["verdicts"] = verdicts(res)
    return res


def verdicts(res: dict) -> dict:
    """The registered acceptance rules. A positive verdict needs BOTH validation and oos scored; else it is negative."""
    A = res["arms"]
    sc_ = tuple(res.get("scored", SCORED))
    both = set(sc_) == set(SCORED)
    v = {}
    for b in BOTS:
        ok = both and all(A[f"bot_{b}"][p].get("bss_ci95", [0])[0] > 0 and A[f"bot_{b}"][p].get("lift_ci95", [0])[0] > 0
                          and A[f"bot_{b}"][p].get("holm_p_family", 1.0) < 0.05 for p in sc_)
        v[f"bot_{b}"] = "PREDICTIVE VALUE (HISTORICAL CANDIDATE)" if ok else "NO DEMONSTRATED PREDICTIVE VALUE"
    # ensemble vs the best single bot, per partition: the best bot's Brier skill and the best bot's selected net R
    cmp_ = {}
    for p in sc_:
        bb = max(BOTS, key=lambda b: _nz(A[f"bot_{b}"][p].get("bss")))
        bn = max(BOTS, key=lambda b: _nz(A[f"bot_{b}"][p].get("net_r_1x")))
        cmp_[p] = {"best_bss_bot": bb, "bss_margin": _nz(A["ensemble"][p].get("bss")) - _nz(A[f"bot_{bb}"][p].get("bss")),
                   "best_net_r_bot": bn, "net_r_margin": _nz(A["ensemble"][p].get("net_r_1x")) - _nz(A[f"bot_{bn}"][p].get("net_r_1x"))}
    carry = both and all(cmp_[p]["bss_margin"] > 0.0005 and cmp_[p]["net_r_margin"] > 0.02 for p in sc_)
    v["ensemble_vs_best_bot"] = {"per_partition": cmp_, "ensemble_carried_forward": bool(carry)}
    if "primary" in res:
        bm = res["entry_best_method_dev"]
        P2ok = both and all(res["primary"][p]["holm"]["P2"] < 0.05 and res["P2"][p]["mean"] > 0 and res["P2"][p]["diff_at_1_5x_cost"] > 0
                            for p in sc_)
        v["entry_optimisation"] = {"method": bm, "verdict": "IMPROVES NET EXPECTANCY (HISTORICAL CANDIDATE)" if P2ok else "NO IMPROVEMENT"}
        edge = both and all(res["primary"][p]["holm"]["P1a"] < 0.05 and res["primary"][p]["holm"]["P1b"] < 0.05 and
                            _nz(A["ensemble_veto"][p].get("net_r_15x")) > 0 and _nz(A["ensemble_veto"][p]["at_1_5x_cost"].get("lift")) > 0
                            for p in sc_)
        v["edge"] = "CANDIDATE FOR A FORWARD TEST" if edge else "NO DEMONSTRATED EDGE"
    cal, ci = A.get("ensemble_calibrated", {}), res.get("calibration_ci", {})
    v["calibration"] = "CALIBRATED (HISTORICAL, CONTAMINATED)" if both and all(
        cal.get(p, {}).get("bss_ci95", [-1])[0] > 0 and ci.get(p, {}).get("slope_ci95", [9, 9])[0] <= 1 <= ci.get(p, {}).get("slope_ci95", [9, 9])[1]
        and ci.get(p, {}).get("intercept_ci95", [9, 9])[0] <= 0 <= ci.get(p, {}).get("intercept_ci95", [9, 9])[1] for p in sc_) else "NOT CALIBRATED"
    return v


def run(rd: str, store: str | None, outp: str) -> dict:
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, REG)          # seal check
    df, rep = B3.load(rd, store)
    eur = B35.load_eur(rd)
    res = {"registration": REG, "data_hash": H.data_hash(df), "code_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16],
           "bars": len(df), "first": str(df.index[0]), "last": str(df.index[-1]), **analyse(df, eur)}
    rec = {}
    try:
        b34 = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "research", "results", "b34_2026-12-02.json")))
        rec["engine_signals_B34"] = {tf: {k: x.get(k) for k in ("decided", "tp_first", "random_rate", "minus_random", "net_r")} for tf, x in b34["engine_signals"].items()}
        b35 = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "research", "results", "b35_2026-12-07.json")))
        rec["B35_T11"] = {p: {k: b35["techniques"]["T11_COMBINED"][p].get(k) for k in ("bss", "bss_ci95", "auc", "lift_ci95", "net_r_1x", "net_r_1x_ci95")} for p in res.get("scored", SCORED)}
    except (OSError, KeyError) as e:
        rec["error"] = str(e)
    res["recorded"] = rec
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(a.rd, a.store, a.out)
    print(json.dumps({"chosen": r["aggregator_chosen"], "verdicts": r["verdicts"], "primary": r["primary"]}, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
