"""QPEE Study B (research/registrations/QPEE-B.json): the four-part breakdown of why the existing Quantum entries have
not shown positive expectancy. DESCRIPTIVE. RESEARCH ONLY (never imported by production). Reuses b32.race, b33.load,
b36.Sim (+ trade), b35.ewma_sigma, quantum.trade_diag unchanged.

Four SEPARATE measurements (operator requirement 5): directional accuracy, target-first probability at the own stop,
entry timing / entry-price improvement, and the trading-frequency (abstention) effect. None is evidence for another.

  python -m quantum.research.qpee_b --rd <research-data> --store <market-data> --ledger <forward-ledger> --out <json>
"""
from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict

import numpy as np
import pandas as pd

from . import b32 as B
from . import b33 as B3
from . import b35
from . import b36
from . import harness as H
from . import qpee_a as QA
from . import qpee_formulas as F
from . import qpee_stats as Q
from .. import ta

REG = "QPEE-B"
TFS = ("5m", "15m", "30m", "1h", "4h")
TF_SEC = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
SYM = (10.0, 15.0, 20.0)
HORIZ = (3, 12, 48, 288)
TPS = (15.0, 20.0)
DELAYS = (0, 1, 3, 6, 12)
METHODS = ("A", "A5", "A15", "B", "C", "G")
NON_A = ("A5", "A15", "B", "C", "G")
VOL_WIN = 480
MIN_N = 30
DIAG_CUTOFF = "2026-11-26T13:53:00+00:00"
DIAG_KEY = "1f88aad357497da4:4440d52587f5cc6b"
DIAG_RECORDED = {"5m": -0.037, "15m": -0.007, "1h": -0.270}


# ------------------------------------------------------------------------------------------------ features (as-of)
def atr_sigma(X: B.Ctx, gi: np.ndarray) -> dict:
    """ATR_1h and sigma_1h on B36's grid, with the same lines as b36.features / b35.grid_features (parity tested)."""
    hb = b36.hourly(X, gi)
    Hh, Ll, C = hb["H"], hb["L"], hb["C"]
    atr = ta.atr(Hh, Ll, C, 14)
    pc = np.r_[C[0], C[:-1]]
    tr = np.maximum.reduce([Hh - Ll, np.abs(Hh - pc), np.abs(Ll - pc)])
    atr = np.where(np.isnan(atr), pd.Series(tr).expanding().mean().to_numpy(), atr)
    c = X.c[gi]
    r = np.r_[np.nan, np.diff(np.log(c))]
    return {"atr": atr, "sigma": b35.ewma_sigma(r)}


def vol_tercile(atr: np.ndarray) -> np.ndarray:
    """As-of percentile of ATR_1h against the previous 480 grid points; tercile = min(floor(3 p), 2); -1 in warm-up."""
    out = np.full(len(atr), -1, np.int8)
    for g in range(VOL_WIN, len(atr)):
        p = float(np.mean(atr[g - VOL_WIN:g] < atr[g]))
        out[g] = min(int(3 * p), 2)
    return out


class Ctx:
    def __init__(self, X: B.Ctx, gi: np.ndarray):
        self.X, self.gi = X, gi
        self.G = atr_sigma(X, gi)
        self.terc = vol_tercile(self.G["atr"])
        self.sim = QA.make_sim(X, "C2")
        self.sim3 = QA.make_sim(X, "C3")
        self.day = X.f["tdate"]
        self.week = np.asarray(X.idx.isocalendar().week) + 100 * np.asarray(X.idx.isocalendar().year)
        self.mod = np.asarray(X.idx.hour) * 60 + np.asarray(X.idx.minute)
        self.t0 = int(X.t[0]) + 30 * 86400
        self.cache = {}

    def g_of(self, i: int) -> int:
        return int(np.searchsorted(self.gi, i, side="right")) - 1

    def terc_of(self, k: int) -> int:
        g = self.g_of(k - 1)
        return int(self.terc[g]) if g >= 0 else -1


# ------------------------------------------------------------------------------------------------ outcomes of an entry
def sym_and_dir(C: Ctx, k: int, d: int, E: float) -> dict:
    """Direction measures from a fill at the start of bar k (mid, zero cost). Cached per (k, d, E)."""
    key = (k, d, round(E, 6))
    if key in C.cache:
        return C.cache[key]
    X = C.X
    out = {}
    for x in SYM:
        oc = B.race(X, k, k, d, E, x, x)[0]
        out[f"sym{x:g}"] = 1.0 if oc == "WIN" else (np.nan if oc == "TIMEOUT" else 0.0)
    for h in HORIZ:
        j = k + h - 1
        if j >= len(X.c):
            out[f"dir{h}"] = np.nan
        else:
            v = d * (X.c[j] - E)
            out[f"dir{h}"] = 1.0 if v > 0 else (0.0 if v < 0 else np.nan)
    C.cache[key] = out
    return out


def own_stop(C: Ctx, k: int, d: int, E: float, S: float) -> dict:
    """Target-first at the own stop: mid gross race from E, and executable C2 (market fill at bar k, levels from it)."""
    X, sim = C.X, C.sim
    out = {}
    for T in TPS:
        oc = B.race(X, k, k, d, E, S, T)[0]
        out[f"mid{T:g}"] = 1.0 if oc == "WIN" else (np.nan if oc == "TIMEOUT" else 0.0)
    f = sim.market(k, d)
    if f is None:
        return out
    _k, fill, _ = f
    ex = sim.exits(k, d, fill - d * S, tuple(fill + d * T for T in TPS), False)
    for T, e in zip(TPS, ex):
        out[f"exe{T:g}"] = 1.0 if e[0] == "WIN" else (np.nan if e[0] == "TIMEOUT" else 0.0)
        out[f"exeR{T:g}"] = sim.r_of(fill, d, fill - d * S, e, k)[0]
    return out


def candidates(C: Ctx, k: int, wide: bool = False) -> np.ndarray:
    X = C.X
    span = 120 if wide else 60
    same_week = np.where(C.week == C.week[k])[0]
    j = same_week[(C.day[same_week] != C.day[k]) & (X.t[same_week] >= C.t0)]
    dm = np.abs(C.mod[j] - C.mod[k])
    dm = np.minimum(dm, 1440 - dm)
    j = j[dm <= span]
    tk = C.terc_of(k)
    return np.array([x for x in j if C.terc_of(int(x)) == tk and x + 1 < len(X.c)], dtype=int)


def matched(C: Ctx, k: int, d: int, S: float | None) -> dict | None:
    js = candidates(C, k)
    if len(js) < 5:
        js = candidates(C, k, wide=True)
    if len(js) < 5:
        return None
    acc = defaultdict(list)
    for j in js:
        E = C.X.o[j]
        for kk, v in sym_and_dir(C, int(j), d, E).items():
            acc[kk].append(v)
        if S is not None:
            for kk, v in own_stop(C, int(j), d, E, S).items():
                acc[kk].append(v)
    return {kk: (float(np.nanmean(v)) if np.any(~np.isnan(v)) else np.nan) for kk, v in acc.items()} | {"n_cand": len(js)}


# ------------------------------------------------------------------------------------------------ P1 trades
def p1_trades(C: Ctx, ledger: str, pin: str, arm: str = "h4") -> list[dict]:
    rows, excluded = [], 0
    for t in QA.ledger_trades(ledger, pin):
        if t["arm"] != arm or t["tf"] not in TFS:
            continue
        tf = t["tf"]
        t_fill = int(pd.Timestamp(t["entry_time"]).timestamp()) + TF_SEC[tf]
        k = int(np.searchsorted(C.X.t, t_fill))
        if k >= len(C.X.t) or C.X.t[k] - t_fill > 300 or k < 1:
            excluded += 1
            continue
        d = 1 if t["dir"] == "LONG" else -1
        E, sl = float(t["entry"]), float(t["sl"])
        j_exit = min(int(np.searchsorted(C.X.t, int(pd.Timestamp(t["exit_time"]).timestamp()))), len(C.X.t) - 1)
        rows.append({"t": t, "tf": tf, "key": t.get("freeze_key") or "", "k": k, "i": k - 1, "d": d, "E": E,   # QPEE-B-A1
                     "S": abs(E - sl), "tp1d": abs(float(t["tp1"]) - E), "day": int(C.day[k]), "j_exit": max(j_exit, k),
                     "terc": C.terc_of(k), "session": t.get("session"), "regime": t.get("regime")})
    return rows, excluded


def per_trade_measures(C: Ctx, r: dict) -> dict:
    X, sim = C.X, C.sim
    k, d, E, S = r["k"], r["d"], r["E"], r["S"]
    m = {**sym_and_dir(C, k, d, E), **own_stop(C, k, d, E, S)}
    m["ctrl"] = matched(C, k, d, S)
    # Part 2 descriptive
    f = sim.market(k, d)
    _k, F0, _ = f
    for h in (3, 6, 12):
        j = min(k + h - 1, len(X.c) - 1)
        m[f"mae{h}"] = sim.excursion(k, j, d, F0)[1]
    m["half_stop_first"] = 1.0 if B.race(X, k, k, d, E, 0.5 * S, 5.0)[0] in ("LOSS", "AMBIGUOUS") else 0.0
    for x in (5.0, 10.0, 15.0):
        oc, j, _ = B.race(X, k, k, d, E, 1e9, x)
        m[f"bars_to_{x:g}"] = float(j - k + 1) if oc == "WIN" else np.nan
    m["delay_usd"] = d * (X.o[k] - E)
    j1 = min(k + B.HOR, len(X.c))
    hi, lo = X.h[k:j1], X.l[k:j1]
    fav, adv = (int(np.argmax(hi)), int(np.argmin(lo))) if d == 1 else (int(np.argmin(lo)), int(np.argmax(hi)))
    m["mae_before_mfe"] = 1.0 if adv < fav else 0.0
    # Part 2 counterfactual delays and Part 3 methods
    m["delay"] = delays(C, k, d, S)
    m["methods"] = methods(C, r)
    return m


def r_legs(sim: b36.Sim, fill: float, d: int, sl: float, e: tuple, k: int) -> tuple[float, float]:
    R, oz = sim.r_of(fill, d, sl, e, k)
    return R, R - oz * sim.comm * e[2] / b36.RISK


def delays(C: Ctx, k: int, d: int, S: float) -> dict:
    X, sim = C.X, C.sim
    f0 = sim.market(k, d)
    _k, F0, _ = f0
    out = {}
    for T in TPS:
        sl0, tp0 = F0 - d * S, F0 + d * T
        for dl in DELAYS:
            kk = k + dl
            f = sim.market(kk, d) if kk < len(X.o) else None
            if f is None:
                out[f"a|{dl}|{T:g}"] = out[f"b|{dl}|{T:g}"] = (np.nan, np.nan, np.nan)
                continue
            _, Fd, _ = f
            ea = sim.exits(kk, d, Fd - d * S, (Fd + d * T,), False)[0]
            out[f"a|{dl}|{T:g}"] = (*r_legs(sim, Fd, d, Fd - d * S, ea, kk), d * (Fd - F0) / T)
            half = sim.sp[k:kk] / 2
            if d == 1:
                touched = bool(dl) and (np.any(X.l[k:kk] - half <= sl0) or np.any(X.h[k:kk] - half >= tp0))
                beyond = Fd <= sl0 or Fd >= tp0
            else:
                touched = bool(dl) and (np.any(X.h[k:kk] + half >= sl0) or np.any(X.l[k:kk] + half <= tp0))
                beyond = Fd >= sl0 or Fd <= tp0
            if touched or beyond:
                out[f"b|{dl}|{T:g}"] = (0.0, 0.0, d * (Fd - F0) / T)                 # MISSED: 0 R per signal
            else:
                eb = sim.exits(kk, d, sl0, (tp0,), False)[0]
                out[f"b|{dl}|{T:g}"] = (*r_legs(sim, Fd, d, sl0, eb, kk), d * (Fd - F0) / T)
    return out


def methods(C: Ctx, r: dict) -> dict:
    X, sim = C.X, C.sim
    i, d, S = r["i"], r["d"], r["S"]
    g = C.g_of(i)
    s = X.s[i]
    out = {}
    if g < 0:
        return out
    for meth in METHODS:
        for rel in (False, True):
            t = sim.trade(i, d, meth, C.G, g, S / s, tuple(T / s for T in TPS), relative=rel)
            row = {"placed": bool(t.get("placed")), "filled": bool(t.get("filled"))}
            if t.get("filled"):
                row["fill"] = float(t["fill"])
                for n_, T in enumerate(TPS):
                    e = t["ex"][n_]
                    R1, R2 = r_legs(sim, t["fill"], d, t["sl"], e, t["fill_bar"]) if t.get("size_px") is None else \
                        (b36.per_signal_r(sim, t, d, n_), b36.per_signal_r(sim, t, d, n_))
                    row[f"R{T:g}"], row[f"R2_{T:g}"] = R1, R2
                    row[f"win{T:g}"] = 1.0 if e[0] == "WIN" else (np.nan if e[0] == "TIMEOUT" else 0.0)
                    j = e[1]
                    row[f"mfe{T:g}"], row[f"mae{T:g}"] = sim.excursion(t["fill_bar"], j, d, t["fill"])
                    if e[0] == "WIN" and meth == "A" and not rel:
                        row[f"hindsight_mae_before_tp{T:g}"] = sim.excursion(t["fill_bar"], max(j - 1, t["fill_bar"]), d, t["fill"])[1]
            out[f"{meth}|{'rel' if rel else 'anchored'}"] = row
    return out


# ------------------------------------------------------------------------------------------------ summaries
def rate_tests(y: np.ndarray, ctrl: np.ndarray, day: np.ndarray) -> dict:
    ok = ~np.isnan(y)
    res = {"decided": int(ok.sum()), "rate": float(np.mean(y[ok])) if ok.any() else None,
           "wilson95": Q.wilson(int(np.nansum(y[ok])), int(ok.sum())),
           "vs50": Q.boot(y[ok] - 0.5, day[ok]) if ok.sum() else None}
    okc = ok & ~np.isnan(ctrl)
    res["matched_rate"] = float(np.mean(ctrl[okc])) if okc.any() else None
    res["vs_matched"] = Q.boot(y[okc] - ctrl[okc], day[okc]) if okc.sum() else None
    res["n_matched"] = int(okc.sum())
    return res


def classify(t: dict) -> str:
    v50, vm = t.get("vs50") or {}, t.get("vs_matched") or {}
    if t["decided"] < MIN_N:
        return "INSUFFICIENT"
    lo50, hi50 = (v50.get("ci95") or [None, None])
    lom = (vm.get("ci95") or [None])[0]
    if lo50 is not None and lo50 > 0 and lom is not None and lom > 0:
        return "direction-informative"
    if hi50 is not None and hi50 < 0:
        return "direction-adverse"
    return "no directional information demonstrated"


def summarise_tf(C: Ctx, rows: list[dict], M: list[dict]) -> dict:
    day = np.array([r["day"] for r in rows])
    n = len(rows)
    out = {"n": n, "days": int(len(np.unique(day))) if n else 0}
    if n < MIN_N:
        out["status"] = "INSUFFICIENT"
        return out
    col = lambda f: np.array([f(m) for m in M], float)
    ctrl = lambda kk: np.array([(m["ctrl"] or {}).get(kk, np.nan) if m["ctrl"] else np.nan for m in M], float)
    out["matched_excluded"] = int(sum(m["ctrl"] is None for m in M))
    # Part 1: direction
    p1 = {}
    for x in SYM:
        p1[f"sym{x:g}"] = rate_tests(col(lambda m, x=x: m[f"sym{x:g}"]), ctrl(f"sym{x:g}"), day)
        p1[f"sym{x:g}"]["class"] = classify(p1[f"sym{x:g}"])
    for h in HORIZ:
        p1[f"dir{h}"] = rate_tests(col(lambda m, h=h: m[f"dir{h}"]), ctrl(f"dir{h}"), day)
    fam = [p1[f"sym{x:g}"][c]["p"] if p1[f"sym{x:g}"].get(c) else None for x in SYM for c in ("vs50", "vs_matched")]
    p1["holm"] = dict(zip([f"sym{x:g}|{c}" for x in SYM for c in ("vs50", "vs_matched")], Q.holm(fam)))
    s15 = col(lambda m: m["sym15"])
    p1["icc_sym15"] = Q.icc(s15[~np.isnan(s15)], day[~np.isnan(s15)])
    out["part1_direction"] = p1
    # Part 1b: target-first at the own stop
    p1b = {}
    for T in TPS:
        y = col(lambda m, T=T: m[f"mid{T:g}"])
        p1b[f"mid{T:g}"] = rate_tests(y, ctrl(f"mid{T:g}"), day)
        p1b[f"mid{T:g}"]["p0_mean"] = float(np.mean([r["S"] / (r["S"] + T) for r, v in zip(rows, y) if not np.isnan(v)]))
        p1b[f"exe{T:g}"] = rate_tests(col(lambda m, T=T: m.get(f"exe{T:g}", np.nan)), ctrl(f"exe{T:g}"), day)
        p1b[f"exeR{T:g}"] = Q.boot(np.nan_to_num(col(lambda m, T=T: m.get(f"exeR{T:g}", np.nan))), day)
    p1b["holm"] = dict(zip([f"mid{T:g}" for T in TPS], Q.holm([(p1b[f"mid{T:g}"]["vs_matched"] or {}).get("p") for T in TPS])))
    out["part1b_target_first"] = p1b
    # Part 2: timing
    p2 = {f"mae{h}": Q.quant(col(lambda m, h=h: m[f"mae{h}"])) for h in (3, 6, 12)}
    p2["mae12_share_of_S"] = Q.quant(col(lambda m: m["mae12"]) / np.array([r["S"] for r in rows]))
    p2["half_stop_before_plus5"] = Q.boot(col(lambda m: m["half_stop_first"]), day)
    for x in (5, 10, 15):
        v = col(lambda m, x=x: m[f"bars_to_{x}"])
        p2[f"bars_to_{x}"] = {"reached": int((~np.isnan(v)).sum()), **(Q.quant(v[~np.isnan(v)], (25, 50, 75)) or {})}
    p2["delay_usd"] = Q.quant(col(lambda m: m["delay_usd"]))
    p2["mae_before_mfe"] = Q.boot(col(lambda m: m["mae_before_mfe"]), day)
    flips = {}
    for b_ in (1, 3, 6):
        fl = np.array([str(r["t"].get("exit_reason")) == "FLIP" and (r["t"].get("bars") or 99) <= b_ for r in rows])
        gr = np.array([float(r["t"]["gross_pts"]) / r["S"] if r["S"] else 0.0 for r in rows])
        flips[f"within{b_}"] = {"share": float(fl.mean()), "n": int(fl.sum()),
                                "mean_gross_r": float(gr[fl].mean()) if fl.any() else None}
    p2["flip_deterioration"] = flips
    cf, ps, names = {}, [], []
    for anc in ("a", "b"):
        for T in TPS:
            base = np.array([m["delay"][f"{anc}|0|{T:g}"][0] for m in M], float)
            for dl in DELAYS:
                v = np.array([m["delay"][f"{anc}|{dl}|{T:g}"] for m in M], float)
                ok = ~np.isnan(v[:, 0]) & ~np.isnan(base)
                cell = {"net_r_signal": Q.boot(v[ok, 0], day[ok]), "net_r_signal_legs2": float(np.mean(v[ok, 1])),
                        "share_T_travelled": Q.quant(v[ok, 2], (25, 50, 75)),
                        "missed": int(((v[:, 0] == 0) & (v[:, 1] == 0)).sum()) if anc == "b" else 0}
                if dl:
                    cell["vs_delay0"] = Q.boot(v[ok, 0] - base[ok], day[ok])
                    ps.append(cell["vs_delay0"]["p"])
                    names.append(f"{anc}|{dl}|{T:g}")
                cf[f"{anc}|{dl}|{T:g}"] = cell
    cf["holm"] = dict(zip(names, Q.holm(ps)))
    p2["delay_counterfactual"] = cf
    out["part2_timing"] = p2
    # Part 3: entry price (same signals)
    out["part3_entry_price"] = part3(rows, M, day)
    # adverse conditions + loss attribution
    out["adverse_conditions"] = adverse(C, rows, M, day)
    out["loss_attribution"] = attribution(C, rows, day)
    return out


def part3(rows, M, day) -> dict:
    res, ps, names = {}, [], []
    for anc in ("anchored", "rel"):
        for T in TPS:
            mk = lambda meth: np.array([(m["methods"].get(f"{meth}|{anc}") or {}).get(f"R{T:g}", 0.0) for m in M], float)
            filled = lambda meth: np.array([bool((m["methods"].get(f"{meth}|{anc}") or {}).get("filled")) for m in M])
            Mk, fA = mk("A"), filled("A")
            ctrl = np.array([(m["ctrl"] or {}).get(f"exeR{T:g}", np.nan) if m["ctrl"] else np.nan for m in M], float)
            for meth in METHODS:
                Xr, f = mk(meth), filled(meth)
                fr = float(f.mean())
                cell = {"fill_rate": fr, "placed": float(np.mean([bool((m["methods"].get(f"{meth}|{anc}") or {}).get("placed"))
                                                                    for m in M])),
                        "net_r_signal": Q.boot(Xr, day), "net_r_fill": Q.boot(Xr[f], day[f]) if f.any() else None}
                win = np.array([(m["methods"].get(f"{meth}|{anc}") or {}).get(f"win{T:g}", np.nan) for m in M], float)
                cell["tp_first_fill"] = float(np.nanmean(win[f])) if f.any() and np.any(~np.isnan(win[f])) else None
                cell["tp_first_signal"] = float(np.nansum(win[f] == 1) / len(win)) if len(win) else None
                for e_ in ("mfe", "mae"):
                    cell[e_] = Q.quant(np.array([(m["methods"].get(f"{meth}|{anc}") or {}).get(f"{e_}{T:g}", np.nan)
                                                 for m in M], float))
                if meth != "A":
                    both = f & fA
                    fq_usd = np.array([rows[n]["d"] * ((M[n]["methods"].get(f"A|{anc}") or {}).get("fill", np.nan) -
                                                       (M[n]["methods"].get(f"{meth}|{anc}") or {}).get("fill", np.nan))
                                       for n in range(len(M))], float)
                    cell["fill_quality_usd"] = Q.quant(fq_usd[both], (25, 50, 75))
                    cell["fill_quality_r"] = Q.boot(Xr[both] - Mk[both], day[both]) if both.any() else None
                    dsig = Xr - Mk
                    price = float(fr * np.mean((Xr - Mk)[f])) if f.any() else 0.0
                    abst = float(-(1 - fr) * np.mean(Mk[~f])) if (~f).any() else 0.0
                    cell["identity"] = {"per_signal_diff": float(dsig.mean()), "price_and_timing_term": price,
                                        "abstention_term": abst, "sum_check": price + abst - float(dsig.mean())}
                    cell["vs_A"] = Q.boot(dsig, day)
                    okc = f & ~np.isnan(ctrl)
                    cell["selection_market_r_filled_minus_matched"] = Q.boot(Mk[okc] - ctrl[okc], day[okc]) if okc.any() else None
                    if anc == "anchored":
                        ps.append(cell["vs_A"]["p"])
                        names.append(f"{meth}|{T:g}")
                if meth == "A" and anc == "anchored":
                    hs = np.array([(m["methods"].get("A|anchored") or {}).get(f"hindsight_mae_before_tp{T:g}", np.nan) for m in M], float)
                    cell["HINDSIGHT_mae_before_target_not_available_in_real_time"] = Q.quant(hs)
                res[f"{meth}|{anc}|{T:g}"] = cell
    res["holm_anchored"] = dict(zip(names, Q.holm(ps)))
    return res


def adverse(C: Ctx, rows, M, day) -> dict:
    from quantum import trade_diag as TD
    y = np.array([m["mid15"] for m in M], float)
    sf = np.where(np.isnan(y), np.nan, 1.0 - y)                                   # stop before +$15 at the own stop
    ok = ~np.isnan(sf)
    base = float(np.mean(sf[ok])) if ok.any() else None
    X = C.X
    strata = defaultdict(lambda: np.zeros(len(rows), bool))
    for n, r in enumerate(rows):
        strata[f"session:{r['session']}"][n] = True
        strata[f"regime:{r['regime']}"][n] = True
        strata[f"vol_tercile:{r['terc']}"][n] = True
        k = r["k"]
        nw = TD.news(int(X.t[k]), int(X.t[r["j_exit"]]))
        strata[f"news_fill_window:{bool(nw.get('fill_in_window'))}"][n] = True
        reopen = False
        for back in range(0, 7):
            kb = k - back
            if kb >= 1 and X.t[kb] - X.t[kb - 1] > 24 * 3600:
                reopen = True
                break
        strata[f"first_30min_after_reopen:{reopen}"][n] = True
        h = X.idx[k].hour
        strata[f"spread_band:{0.50 if (h >= 22 or h < 7) else 0.80 if h >= 20 else 0.37}"][n] = True
    out = {"stop_first_rate_all": base, "decided": int(ok.sum())}
    for name, msk in sorted(strata.items()):
        mm = msk & ok
        if mm.sum() == 0:
            continue
        rate = float(np.mean(sf[mm]))
        cell = {"n": int(mm.sum()), "stop_first_rate": rate, "concentration_ratio": rate / base if base else None}
        if mm.sum() >= MIN_N:
            cell["ratio_ci95"] = ratio_boot(sf, ok, mm, day)
        else:
            cell["status"] = "INSUFFICIENT"
        out[name] = cell
    return out


def ratio_boot(y, ok, mm, day, b=Q.BOOT, seed=Q.SEED) -> list:
    u, inv = np.unique(day, return_inverse=True)
    G = len(u)
    s_all = np.bincount(inv[ok], weights=y[ok], minlength=G)
    c_all = np.bincount(inv[ok], minlength=G).astype(float)
    s_m = np.bincount(inv[mm], weights=y[mm], minlength=G)
    c_m = np.bincount(inv[mm], minlength=G).astype(float)
    bi = H.seeded_rng(seed).integers(0, G, (b, G))
    a = s_all[bi].sum(1) / np.maximum(c_all[bi].sum(1), 1)
    m = s_m[bi].sum(1) / np.maximum(c_m[bi].sum(1), 1)
    rr = np.where(a > 0, m / np.where(a > 0, a, 1), np.nan)
    return [float(np.nanpercentile(rr, 2.5)), float(np.nanpercentile(rr, 97.5))]


def attribution(C: Ctx, rows, day) -> dict:
    X = C.X
    out = {}
    for label, sims in (("C2x1", (C.sim, 1)), ("C2x2", (C.sim, 2)), ("C3x1", (C.sim3, 1))):
        sim, legs = sims
        for tgt in ("usd15", "tp1"):
            race_r, exit_r, cost_r, net_r = [], [], [], []
            for r in rows:
                k, d, E, S = r["k"], r["d"], r["E"], r["S"]
                c = sim.comm * E
                ru = F.r_unit_oz(S, sim.stop_slip, c)
                T = 15.0 if tgt == "usd15" else r["tp1d"]
                if T <= 0 or S <= 0:
                    continue
                oc, j, px = B.race(X, k, k, d, E, S, T)
                rr = d * (px - E) / ru
                gross = float(r["t"]["gross_pts"]) / ru
                stop_exit = str(r["t"].get("exit_reason", "")).startswith("SL")
                cost = (sim.sp[k] + sim.slip_in + legs * c + (sim.stop_slip if stop_exit else 0.0)
                        - sim.swap_oz(k, r["j_exit"], d)) / ru
                race_r.append(rr)
                exit_r.append(gross - rr)
                cost_r.append(cost)
                net_r.append(gross - cost)
            race_r, exit_r, cost_r, net_r = map(np.array, (race_r, exit_r, cost_r, net_r))
            out[f"{label}|{tgt}"] = {"net_r": Q.boot(net_r, day), "race_r": Q.boot(race_r, day),
                                     "exit_management_r": Q.boot(exit_r, day), "cost_r": Q.boot(cost_r, day),
                                     "sum_check": float(np.max(np.abs(race_r + exit_r - cost_r - net_r))),
                                     "cost_share_of_loss": float(cost_r.mean() / -net_r.mean()) if net_r.mean() < 0 else None}
    return out


# ------------------------------------------------------------------------------------------------ P2 confirm panel
def p2_panel(C: Ctx, ledger: str) -> dict:
    X, sim = C.X, C.sim
    rows = json.load(open(os.path.join(ledger, "research_forward", "CONFIRM-LIVE.json")))["rows"]
    R = []
    excl = 0
    for r in rows:
        if r.get("status") not in ("CONFIRMED", "INVALIDATED", "EXPIRED"):
            continue
        d = int(r["dir"])
        k = int(np.searchsorted(X.t, int(r["t_close"])))
        if k >= len(X.t) or X.t[k] - int(r["t_close"]) > 300:
            excl += 1
            continue
        row = {"status": r["status"], "kind": r.get("kind"), "tf": r.get("tf"), "backfill": bool(r.get("backfill")),
               "day": int(C.day[k]), "k": k, "d": d}
        f = sim.market(k, d)
        _k, Fi, _ = f
        ex = sim.exits(k, d, Fi - d * 13.0, tuple(Fi + d * T for T in TPS), False)
        for T, e in zip(TPS, ex):
            row[f"imm{T:g}"] = r_legs(sim, Fi, d, Fi - d * 13.0, e, k)[0]
            row[f"immwin{T:g}"] = 1.0 if e[0] == "WIN" else (np.nan if e[0] == "TIMEOUT" else 0.0)
        oc = {T: B.race(X, k, k, d, X.o[k], 13.0, T)[0] for T in TPS}
        row["ctrl"] = matched(C, k, d, 13.0)
        for T in TPS:
            row[f"mid{T:g}"] = 1.0 if oc[T] == "WIN" else (np.nan if oc[T] == "TIMEOUT" else 0.0)
        if r["status"] == "CONFIRMED" and r.get("t_conf"):
            kc = int(np.searchsorted(X.t, int(r["t_conf"])))
            if kc < len(X.t) and X.t[kc] - int(r["t_conf"]) <= 300:
                _k, Fc, _ = sim.market(kc, d)
                exc = sim.exits(kc, d, Fc - d * 13.0, tuple(Fc + d * T for T in TPS), False)
                for T, e in zip(TPS, exc):
                    row[f"conf{T:g}"] = r_legs(sim, Fc, d, Fc - d * 13.0, e, kc)[0]
                    row[f"confwin{T:g}"] = 1.0 if e[0] == "WIN" else (np.nan if e[0] == "TIMEOUT" else 0.0)
        R.append(row)
    df = pd.DataFrame(R)
    out = {"setups": len(df), "excluded_no_bar": excl, "by_status": df["status"].value_counts().to_dict(),
           "by_backfill": df["backfill"].value_counts().to_dict(), "by_kind": df["kind"].value_counts().to_dict()}
    conf = (df["status"] == "CONFIRMED").to_numpy()
    rej = ~conf
    day = df["day"].to_numpy()
    ps, names = [], []
    for T in TPS:
        imm = df[f"imm{T:g}"].to_numpy(float)
        win = df[f"immwin{T:g}"].to_numpy(float)
        ctl = np.array([(c or {}).get(f"mid{T:g}", np.nan) if c else np.nan for c in df["ctrl"]], float)
        mid = df[f"mid{T:g}"].to_numpy(float)
        cell = {"immediate_tp_first_confirmed": float(np.nanmean(win[conf])), "immediate_tp_first_rejected": float(np.nanmean(win[rej])),
                "immediate_r_confirmed": float(imm[conf].mean()), "immediate_r_rejected": float(imm[rej].mean()),
                "selection_r": Q.boot_diff(imm[conf], day[conf], imm[rej], day[rej]),
                "selection_tp_first": Q.boot_diff(win[conf & ~np.isnan(win)], day[conf & ~np.isnan(win)],
                                                  win[rej & ~np.isnan(win)], day[rej & ~np.isnan(win)])}
        okc = ~np.isnan(mid) & ~np.isnan(ctl)
        cell["confirmed_vs_matched_mid"] = Q.boot(mid[okc & conf] - ctl[okc & conf], day[okc & conf]) if (okc & conf).any() else None
        cell["rejected_vs_matched_mid"] = Q.boot(mid[okc & rej] - ctl[okc & rej], day[okc & rej]) if (okc & rej).any() else None
        cf = df.get(f"conf{T:g}")
        has = conf & (cf.notna().to_numpy() if cf is not None else np.zeros(len(df), bool))
        if has.any():
            Rc = cf.to_numpy(float)
            cell["price_and_timing_confirmed"] = Q.boot(Rc[has] - imm[has], day[has])
            cell["confirmation_tp_first_fill"] = float(np.nanmean(df[f"confwin{T:g}"].to_numpy(float)[has]))
            Xs = np.where(has, Rc, 0.0)
            f = has
            fr = float(f.mean())
            price = float(fr * np.mean((Xs - imm)[f]))
            abst = float(-(1 - fr) * np.mean(imm[~f])) if (~f).any() else 0.0
            cell["per_signal"] = Q.boot(Xs - imm, day)
            cell["identity"] = {"per_signal_diff": float((Xs - imm).mean()), "price_and_timing_term": price,
                                "abstention_term": abst, "sum_check": price + abst - float((Xs - imm).mean())}
            cell["confirmation_strategy_net_r_signal"] = Q.boot(Xs, day)
            cell["immediate_all_net_r_signal"] = Q.boot(imm, day)
            cell["missed_opportunity_rejected_r"] = Q.boot(imm[rej], day[rej])
            for nm in ("selection_r", "price_and_timing_confirmed", "per_signal"):
                ps.append((cell[nm] or {}).get("p"))
                names.append(f"{nm}|{T:g}")
        out[f"T{T:g}"] = cell
    out["holm"] = dict(zip(names, Q.holm(ps)))
    return out


# ------------------------------------------------------------------------------------------------ arms, P3, P4, reproduction
def arm_overlap(ledger: str, pin: str) -> dict:
    tr = QA.ledger_trades(ledger, pin)
    h4 = {(t["tf"], t["entry_time"], t["dir"]) for t in tr if t["arm"] == "h4"}
    out = {}
    for arm in sorted({t["arm"] for t in tr} - {"h4"}):
        for tf in TFS:
            xs = [t for t in tr if t["arm"] == arm and t["tf"] == tf]
            if not xs:
                continue
            share = float(np.mean([(t["tf"], t["entry_time"], t["dir"]) in h4 for t in xs]))
            out[f"{arm}|{tf}"] = {"n": len(xs), "share_coinciding_with_h4": share,
                                  "usable_as_gated_split": share >= 0.95 and len(xs) >= MIN_N}
    return out


def p3_small(C: Ctx, ledger: str) -> dict:
    X = C.X
    out = {}
    for name, fn, tkey, dkey in (("B9-GRAB-FWD", "B9-GRAB-FWD.json", "t_close", "dir"),
                                 ("B15e-ENGINE-FWD", "B15e-ENGINE-FWD.json", "t_dec", "dir")):
        tr = json.load(open(os.path.join(ledger, "research_forward", fn)))["trades"]
        ys = []
        for t in tr:
            tt = t.get(tkey)
            if tt is None:
                continue
            k = int(np.searchsorted(X.t, int(tt)))
            if k >= len(X.t) or X.t[k] - int(tt) > 300:
                continue
            dv = t.get(dkey)
            d = 1 if dv in (1, "1", "LONG", "BUY", "long", "buy") else -1
            ys.append(sym_and_dir(C, k, d, float(t.get("entry") or X.o[k]))["sym15"])
        ys = np.array(ys, float)
        out[name] = {"trades": len(tr), "measured": int((~np.isnan(ys)).sum()),
                     "sym15_rate": float(np.nanmean(ys)) if len(ys) and np.any(~np.isnan(ys)) else None,
                     "status": "INSUFFICIENT for inference"}
    return out


def recorded_refs() -> dict:
    root = QA.ROOT
    out = {}
    try:
        b36r = json.load(open(os.path.join(root, "research", "results", "b36_2026-12-07.json")))
        out["B36_engine_signals_from_B34"] = (b36r.get("recorded") or {}).get("engine_signals_B34")
    except (OSError, ValueError) as e:
        out["B36_error"] = str(e)
    try:
        b37r = json.load(open(os.path.join(root, "research", "results", "b37_2026-12-08.json")))
        out["B37_keys"] = list(b37r.keys())[:40]
    except (OSError, ValueError) as e:
        out["B37_error"] = str(e)
    out["B37_identity_reported"] = "research/REJECTIONS.md: Method E's gain over market entry is 102% / 107% abstention"
    return out


def reproduce_diag(ledger: str) -> dict:
    tr = QA.ledger_trades(ledger, "9999")
    out = {}
    for tf, rec in DIAG_RECORDED.items():
        xs = [t for t in tr if t["arm"] == "h4" and t["tf"] == tf and str(t.get("freeze_key", "")).startswith(DIAG_KEY)  # QPEE-B-A1
              and t["exit_time"] <= DIAG_CUTOFF]
        g = [float(t["gross_pts"]) / abs(float(t["entry"]) - float(t["sl"])) for t in xs if float(t["entry"]) != float(t["sl"])]
        m = float(np.mean(g)) if g else None
        out[tf] = {"n": len(g), "mean_gross_r": m, "recorded": rec,
                   "verdict": "REPRODUCED" if m is not None and abs(m - rec) <= 0.005 else "DIFFERS"}
    return out


# ------------------------------------------------------------------------------------------------ run
def run(rd: str, store: str, ledger: str, outp: str, pin_utc: str) -> dict:
    df, rep = B3.load(rd, store)
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b36.STEP)
    C = Ctx(X, gi)
    rows, excl = p1_trades(C, ledger, pin_utc)
    res = {"registration": REG, "pin_utc": pin_utc, "data_hash": H.data_hash(df), "bars": len(df), "last": str(df.index[-1]),
           "inputs": {"research_data": QA.git_head(rd), "market_data": QA.git_head(store), "forward_ledger": QA.git_head(ledger),
                      "code_sha256": {f: QA.sha_file(os.path.join(QA.HERE, f))[:16] for f in
                                      ("qpee_b.py", "qpee_a.py", "qpee_stats.py", "b36.py", "b32.py")},
                      "confirm_live_sha256": QA.sha_file(os.path.join(ledger, "research_forward", "CONFIRM-LIVE.json"))[:16]},
           "reproduction_first": reproduce_diag(ledger), "P1_excluded_no_bar": excl}
    P1 = {}
    by_tf = defaultdict(list)
    for r in rows:
        by_tf[r["tf"]].append(r)
    for tf in TFS:
        rs = by_tf.get(tf, [])
        M = [per_trade_measures(C, r) for r in rs]
        P1[tf] = {"all_keys": summarise_tf(C, rs, M)}
        P1[tf]["fresh_after_2026-12-02"] = {"n": int(sum(X.idx[r["k"]] >= b36.FRESH0 for r in rs))}
        keys = defaultdict(list)
        for r, m in zip(rs, M):
            keys[r["key"]].append((r, m))
        for key, lst in keys.items():
            if len(lst) >= MIN_N:
                P1[tf][f"key:{key}"] = summarise_tf(C, [a for a, _ in lst], [b for _, b in lst])
            else:
                P1[tf][f"key:{key}"] = {"n": len(lst), "status": "INSUFFICIENT"}
    res["P1_h4"] = P1
    res["P1b_arm_overlap"] = arm_overlap(ledger, pin_utc)
    res["P2_confirm_panel"] = p2_panel(C, ledger)
    res["P3"] = p3_small(C, ledger)
    res["P4_recorded"] = recorded_refs()
    res["P5"] = QA.A4
    res["ninety"] = ninety(res)
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
    return res


def ninety(res: dict) -> dict:
    best, scanned = None, 0
    for tf, blk in res["P1_h4"].items():
        a = blk.get("all_keys", {})
        for T in TPS:
            c = (a.get("part1b_target_first") or {}).get(f"mid{T:g}")
            if not c or c["decided"] < MIN_N:
                continue
            scanned += 1
            lo = ((c.get("vs50") or {}).get("ci95") or [None])[0]
            if best is None or c["rate"] > best["rate"]:
                best = {"cell": f"P1|{tf}|mid{T:g}", "rate": c["rate"], "decided": c["decided"], "p0_mean": c["p0_mean"],
                        "matched_rate": c["matched_rate"], "lower_bound": None if lo is None else lo + 0.5}
    verdict = ("90% is supported" if best and best["lower_bound"] is not None and best["lower_bound"] >= 0.9
               and (best["matched_rate"] or 1) < best["lower_bound"] else "90% is not supported by this data")
    return {"best": best, "cells_scanned": scanned, "verdict": verdict}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pin", required=True)
    a = ap.parse_args(argv)
    r = run(a.rd, a.store, a.ledger, a.out, a.pin)
    print(json.dumps({"reproduction": r["reproduction_first"], "ninety": r["ninety"]["verdict"]}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
