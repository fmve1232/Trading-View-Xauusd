"""B37 (research/registrations/B37.json): Method E investigation and an independent recomputation of B36.

  python -m quantum.research.b37 --rd <research-data> --store <market-data> --b36 research/results/b36_2026-12-07.json \
      --out research/results/b37_2026-12-08.json

Separately written from quantum/research/b36.py:
- the execution simulator (market entry, stop-entry, exits, sizing, commission, swap) in `Ind`;
- the previous-day sweep;
- every statistic (Brier skill, AUC, matched expectation, lift, day-clustered bootstrap, Holm);
- the development block edges;
- O2's weights and threshold.

B36's own code is used only where the registration says so: bot features and probabilities, and the other entry methods'
aggregate cross-check. Research code: never imported by production.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from statistics import NormalDist

import numpy as np
import pandas as pd

from . import b32 as B
from . import b33 as B3
from . import b35 as B35
from . import b36
from . import harness as H

REG = "B37"
B36_DATA_HASH = "ddf82fb7151572f8"
SEED, BOOT = 37, 2000
VAL0 = pd.Timestamp("2023-01-24 02:00", tz="UTC")
OOS0 = pd.Timestamp("2024-07-01", tz="UTC")
FRESH0 = pd.Timestamp("2026-12-02 22:00", tz="UTC")
PARTS = ("development", "validation", "oos", "fresh")
SCORED = ("validation", "oos")
STEP, HOR, WAIT = 12, 288, 12
SL0, TPS = 13.0, (10.0, 15.0, 20.0)
SLIP, SSLIP, COMM = 0.20, 0.07, 0.000016
SWAP = {1: -1.07, -1: -0.47}
RISK, OZ, MAXLOT = 650.0, 100.0, 50.0
PURGE = pd.Timedelta(hours=24)
FAMILY = ("E1", "E3a", "E3b", "E4a", "E4b", "E5")
COSTS = {"gross": {"mult": 0.0, "swap_mult": 0.0}, "1x": {}, "1.5x": {"mult": 1.5}, "spread_x1.5": {"spread_mult": 1.5},
         "spread_x2": {"spread_mult": 2.0}, "slip_0": {"slip": 0.0}, "slip_0.40": {"slip": 0.40}}
DEC = ("WIN", "LOSS", "AMBIGUOUS")


def part37(t: pd.Timestamp) -> str:
    if t < VAL0:
        return "development"
    if t < OOS0:
        return "validation"
    return "oos" if t < FRESH0 else "fresh"


# ------------------------------------------------------------------ independent execution simulator
class Ind:
    """The registered fill model, written separately from b36.Sim. mult scales spread, slippages and commission."""

    def __init__(self, X: B.Ctx, mult: float = 1.0, spread_mult: float | None = None, slip: float | None = None,
                 swap_mult: float = 1.0):
        hr = X.idx.hour.to_numpy()
        sp = np.full(len(hr), 0.37)
        sp[(hr >= 22) | (hr < 7)] = 0.50
        sp[(hr >= 20) & (hr < 22)] = 0.80
        self.half = sp * (mult if spread_mult is None else spread_mult) / 2.0
        self.slip = SLIP * mult if slip is None else slip
        self.sslip, self.comm, self.swm = SSLIP * mult, COMM * mult, swap_mult
        self.o, self.h, self.l, self.c, self.n = X.o, X.h, X.l, X.c, len(X.c)
        self.td = X.f["tdate"]
        ud = np.unique(self.td)
        self.wd = dict(zip(ud.tolist(), pd.to_datetime(ud, unit="D").dayofweek.tolist()))

    def market(self, k: int, d: int):
        return None if k >= self.n else (k, self.o[k] + d * (self.half[k] + self.slip), False)

    def stop(self, i: int, d: int, lvl: float):
        for j in range(i + 1, min(i + 1 + WAIT, self.n)):
            if d == 1 and self.h[j] + self.half[j] >= lvl:
                return j, max(lvl, self.o[j] + self.half[j]) + self.slip, True
            if d == -1 and self.l[j] - self.half[j] <= lvl:
                return j, min(lvl, self.o[j] - self.half[j]) - self.slip, True
        return None

    def exit(self, f: int, d: int, sl: float, tps: tuple, amb: bool) -> list:
        end = min(f + HOR, self.n)
        hf = self.half[f:end]
        side = -d                                                     # a long exits on the bid (mid - half)
        ob, hb, lb = self.o[f:end] + side * hf, self.h[f:end] + side * hf, self.l[f:end] + side * hf
        s_hit = (lb <= sl) if d == 1 else (hb >= sl)
        js_ = np.flatnonzero(s_hit)
        js = int(js_[0]) if len(js_) else None
        res = []
        for tp in tps:
            t_hit = (hb >= tp) if d == 1 else (lb <= tp)
            jt_ = np.flatnonzero(t_hit)
            jt = int(jt_[0]) if len(jt_) else None
            if js is None and jt is None:
                last = end - 1
                res.append(("TIMEOUT", last, self.c[last] - d * self.half[last]))
                continue
            j = min(x for x in (js, jt) if x is not None)
            op = ob[j]
            if js == j and jt == j:
                if d * (op - tp) >= 0:
                    res.append(("WIN", f + j, op))
                elif d * (op - sl) <= 0:
                    res.append(("LOSS", f + j, op - d * self.sslip))
                else:
                    res.append(("AMBIGUOUS", f + j, sl - d * self.sslip))
            elif j == 0 and amb:
                res.append(("AMBIGUOUS", f, sl - d * self.sslip))
            elif jt == j:
                res.append(("WIN", f + j, max(tp, op) if d == 1 else min(tp, op)))
            else:
                res.append(("LOSS", f + j, (min(sl, op) if d == 1 else max(sl, op)) - d * self.sslip))
        return res

    def swap(self, f: int, j: int, d: int) -> float:
        if self.td[j] <= self.td[f]:
            return 0.0
        ds = np.unique(self.td[f:j + 1])
        ds = ds[ds < self.td[j]]
        return SWAP[d] * sum(3 if self.wd[int(x)] == 2 else 1 for x in ds) * self.swm

    def r(self, fill: float, d: int, sl: float, ex: tuple, f: int) -> float:
        _, j, px = ex
        cm = self.comm * fill
        dist = abs(fill - sl) + cm + self.sslip
        lot = min(max(math.floor(RISK / (dist * OZ) / 0.01 + 1e-9) * 0.01, 0.01), MAXLOT)
        return lot * OZ * (d * (px - fill) - cm + self.swap(f, j, d)) / RISK

    def levels(self, i: int, d: int, s: float, tps=TPS):
        ref = self.o[i + 1] if i + 1 < self.n else self.c[i]
        return ref - d * SL0 * s, tuple(ref + d * t * s for t in tps)

    def trade_A(self, i: int, d: int, s: float, tps=TPS) -> dict:
        sl, tp = self.levels(i, d, s, tps)
        f = self.market(i + 1, d)
        if f is None:
            return {"filled": False}
        ex = self.exit(f[0], d, sl, tp, False)
        return {"filled": True, "fill": f[1], "bar": f[0], "sl": sl, "ex": ex, "R": [self.r(f[1], d, sl, e, f[0]) for e in ex]}

    def trade_E(self, i: int, d: int, s: float, placed: bool, tps=(TPS[0],)) -> dict:
        if not placed:
            return {"placed": False, "filled": False}
        sl, tp = self.levels(i, d, s, tps)
        lvl = self.h[i] + 0.05 if d == 1 else self.l[i] - 0.05
        f = self.stop(i, d, lvl)
        if f is None:
            return {"placed": True, "filled": False}
        if d * (f[1] - sl) <= 0:
            raise AssertionError("E filled beyond its stop")                # impossible for a stop-entry above ref
        ex = self.exit(f[0], d, sl, tp, True)
        return {"placed": True, "filled": True, "fill": f[1], "bar": f[0], "sl": sl, "ex": ex,
                "R": [self.r(f[1], d, sl, e, f[0]) for e in ex]}


def prevday_sweep(X: B.Ctx, gi: np.ndarray) -> np.ndarray:
    """Independent B35 sweep: the last 12 bars traded beyond the previous trading day's high (low) and the decision
    close is back inside: -1 (reversal down) / +1 (up); both or neither: 0."""
    td = X.f["tdate"]
    days, first = np.unique(td, return_index=True)
    dh = np.maximum.reduceat(X.h, first)
    dl = np.minimum.reduceat(X.l, first)
    out = np.zeros(len(gi), int)
    for k, i in enumerate(gi):
        p = int(np.searchsorted(days, td[i])) - 1
        if p < 0:
            continue
        hi, lo = X.h[max(i - 11, 0):i + 1].max(), X.l[max(i - 11, 0):i + 1].min()
        bear = hi > dh[p] and X.c[i] < dh[p]
        bull = lo < dl[p] and X.c[i] > dl[p]
        out[k] = -1 if (bear and not bull) else 1 if (bull and not bear) else 0
    return out


# ------------------------------------------------------------------ independent statistics
def boot(vals: np.ndarray, days: np.ndarray, seed: int) -> dict:
    """Day-clustered bootstrap of a mean (resample trading days; ratio of resampled sums)."""
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"n": 0}
    ser = pd.DataFrame({"d": days, "v": vals}).groupby("d")["v"].agg(["sum", "count"])
    s, c = ser["sum"].to_numpy(), ser["count"].to_numpy(float)
    pick = H.seeded_rng(seed + 100003).integers(0, len(s), (BOOT, len(s)))
    bs = s[pick].sum(1) / c[pick].sum(1)
    return {"n": int(len(vals)), "days": int(len(s)), "mean": float(vals.mean()),
            "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p_le_0": float(np.mean(bs <= 0))}


def brier_skill(p: np.ndarray, y: np.ndarray, p0: float) -> float:
    return float(1.0 - np.sum((p - y) ** 2) / np.sum((p0 - y) ** 2))


def auc_ind(p: np.ndarray, y: np.ndarray) -> float | None:
    pos, neg = np.sort(p[y == 1]), np.sort(p[y == 0])
    if not len(pos) or not len(neg):
        return None
    lt = np.searchsorted(neg, pos, side="left")
    le = np.searchsorted(neg, pos, side="right")
    return float((lt.sum() + 0.5 * (le - lt).sum()) / (len(pos) * len(neg)))


def stratum_mean(strata: np.ndarray, v: np.ndarray, base: np.ndarray) -> np.ndarray:
    m = pd.Series(v[base]).groupby(strata[base]).mean()
    return pd.Series(strata).map(m).to_numpy(float)


def holm_ind(ps: list) -> list:
    m = len(ps)
    order = np.argsort(ps, kind="stable")
    adj, best = np.empty(m), 0.0
    for r, k in enumerate(order):
        best = max(best, min(1.0, (m - r) * ps[k]))
        adj[k] = best
    return adj.tolist()


# ------------------------------------------------------------------ the study
def method_e_tests(RA: np.ndarray, RE: np.ndarray, y: np.ndarray, dec: np.ndarray, placed: np.ndarray, filled: np.ndarray,
                   strata: np.ndarray, days: np.ndarray, mm: np.ndarray, seed: int) -> dict:
    """E1, E2, E3a, E3b, E4a, E4b, E5 on one partition's rows (mask mm)."""
    ey = stratum_mean(strata[mm], y[mm], dec[mm])
    er = stratum_mean(strata[mm], RA[mm], np.ones(int(mm.sum()), bool))
    Y, RA_, RE_, P, F, D, DY = y[mm], RA[mm], RE[mm], placed[mm], filled[mm], days[mm], dec[mm]
    out = {"signals": int(mm.sum()), "placed": int(P.sum()), "filled": int(F.sum())}
    out["E1"] = boot((RE_ - RA_)[F], D[F], seed + 1)
    out["E2"] = {"total": boot(RE_ - RA_, D, seed + 2), "fill_term": boot(np.where(F, RE_ - RA_, 0.0), D, seed + 3),
                 "abstention_term": boot(np.where(F, 0.0, -RA_), D, seed + 4)}
    out["E3a"] = boot(RE_, D, seed + 5)
    out["E3b"] = boot(RE_[F], D[F], seed + 6)
    pd_ = P & DY
    out["E4a"] = {**boot((Y - ey)[pd_], D[pd_], seed + 7), "rate": float(Y[pd_].mean()) if pd_.any() else None,
                  "matched_rate": float(ey[pd_].mean()) if pd_.any() else None}
    out["E4b"] = {**boot((RA_ - er)[P], D[P], seed + 8), "net_r": float(RA_[P].mean()) if P.any() else None,
                  "matched_net_r": float(er[P].mean()) if P.any() else None}
    out["E5"] = {**boot((RE_ - er)[F], D[F], seed + 9), "matched_net_r": float(er[F].mean()) if F.any() else None}
    ps = [out[k].get("p_le_0", 1.0) for k in FAMILY]
    for k, a in zip(FAMILY, holm_ind(ps)):
        out[k]["holm_p"] = a
    return out


def characteristics(G: dict, g: np.ndarray, d: np.ndarray, X: B.Ctx, i_: np.ndarray, src: np.ndarray, placed, filled, RA, RE,
                    bars_to_trigger, terc, part) -> dict:
    sess = np.array(["Asia", "London", "NY-AM", "NY-PM"])[G["sess"][g]]
    rng_s = (X.h[i_] - X.l[i_]) / X.s[i_]
    keys = {"session": sess, "direction": np.where(d > 0, "long", "short"), "vol_tercile": np.array(["low", "mid", "high"])[terc],
            "sweep_source": src, "year": X.idx[i_].year.astype(str).to_numpy(),
            "decision_bar_range_s": pd.cut(rng_s, [-np.inf, 0.5, 1, 2, np.inf], labels=["<0.5", "0.5-1", "1-2", ">=2"]).astype(str),
            "bars_to_trigger": pd.cut(bars_to_trigger, [0, 3, 6, 9, 12], labels=["1-3", "4-6", "7-9", "10-12"]).astype(str)}
    out = {}
    for p in ("development",) + SCORED:
        mm = part == p
        out[p] = {}
        for name, k in keys.items():
            rows = {}
            for v in sorted(set(k[mm & (filled if name == "bars_to_trigger" else np.ones(len(k), bool))])):
                m = mm & (k == v)
                rows[v] = {"rows": int(m.sum()), "placed_share": float(placed[m].mean()), "filled_share": float(filled[m].mean()),
                           "A_net_r_placed": float(RA[m & placed].mean()) if (m & placed).any() else None,
                           "E_net_r_per_fill": float(RE[m & filled].mean()) if (m & filled).any() else None,
                           "E_fills": int((m & filled).sum())}
            out[p][name] = rows
    return out


def power(RE: np.ndarray, filled: np.ndarray, days: np.ndarray, dev: np.ndarray, grid_days: int) -> dict:
    m_ = dev & filled
    r, dd = RE[m_], days[m_]
    per_day = len(r) / max(grid_days, 1)
    grp = pd.Series(r).groupby(dd)
    k = grp.size().to_numpy(float)
    mu = r.mean()
    ssb = float(np.sum(k * (grp.mean().to_numpy() - mu) ** 2))
    ssw = float(np.sum((r - grp.transform("mean").to_numpy()) ** 2))
    a, n = len(k), len(r)
    msb, msw = ssb / max(a - 1, 1), ssw / max(n - a, 1)
    k0 = (n - np.sum(k ** 2) / n) / max(a - 1, 1)
    icc = max(0.0, (msb - msw) / (msb + (k0 - 1) * msw)) if (msb + (k0 - 1) * msw) > 0 else 0.0
    z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
    m_day = per_day
    deff = 1 + (m_day - 1) * icc if m_day > 1 else 1.0
    res = {"dev_fills": int(len(r)), "dev_trading_days": int(grid_days), "fills_per_trading_day": per_day, "sd_r_per_fill": float(r.std()),
           "icc_day": icc, "deff": deff, "mean_r_per_fill_dev": float(mu)}
    for eff in (0.05, 0.10):
        ne = z ** 2 * r.var() / eff ** 2
        res[f"effect_{eff:.2f}R"] = {"n_eff": ne, "raw_fills": ne * deff, "trading_days": ne * deff / max(per_day, 1e-9)}
    return res


def analyse(df: pd.DataFrame, eur: pd.DataFrame | None, J: dict | None = None, log=print, b36_masks: dict | None = None) -> dict:
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, STEP)
    n = len(gi)
    g, d = np.repeat(np.arange(n), 2), np.tile([1, -1], n)
    i_ = gi[g]
    ti = X.idx[i_]
    part = np.array([part37(t) for t in ti])
    days = X.f["tdate"][i_]
    s_ = X.c[i_] / 3600.0
    log(f"rows {len(g)}; B36 bot features (shared)")
    G = b36.features(X, gi, eur, None)
    swp = prevday_sweep(X, gi)
    sweep_any = np.where(swp != 0, swp, G["eqsweep"])
    placed = sweep_any[g] == d
    src = np.where(swp[g] == d, np.where(G["eqsweep"][g] == d, "both", "previous-day"), np.where(placed, "equal-level", "none"))
    lv = np.log(np.maximum(G["vratio"][g], 1e-6))
    dev = part == "development"
    q1, q2 = np.percentile(lv[dev], [100 / 3, 200 / 3])
    terc = np.digitize(lv, [q1, q2])
    strata = G["sess"][g] * 6 + (d > 0) * 3 + terc
    log("independent simulation: market entry A (all rows) and method E")
    sims = {k: Ind(X, **kw) for k, kw in COSTS.items()}
    sim = sims["1x"]
    trA = [sim.trade_A(int(i), int(dd), float(ss)) for i, dd, ss in zip(i_, d, s_)]
    outA = np.array([t["ex"][0][0] if t["filled"] else "MISSED" for t in trA])
    RAk = np.array([t["R"] if t["filled"] else [0.0] * len(TPS) for t in trA])
    RA = RAk[:, 0]
    y, dec = (outA == "WIN").astype(float), np.isin(outA, DEC)
    trE = [sim.trade_E(int(i), int(dd), float(ss), bool(pl)) for i, dd, ss, pl in zip(i_, d, s_, placed)]
    filled = np.array([t["filled"] for t in trE])
    RE = np.array([t["R"][0] if t["filled"] else 0.0 for t in trE])
    fillA = np.array([t.get("fill", np.nan) for t in trA])
    fillE = np.array([t.get("fill", np.nan) for t in trE])
    btt = np.array([(t["bar"] - i) if t["filled"] else 0 for t, i in zip(trE, i_)], float)
    res = {"registration": REG, "rows": {p: int((part == p).sum()) for p in PARTS}, "placed": {p: int((placed & (part == p)).sum()) for p in PARTS},
           "filled": {p: int((filled & (part == p)).sum()) for p in PARTS}}
    log("method E tests")
    res["E"] = {p: method_e_tests(RA, RE, y, dec, placed, filled, strata, days, part == p, SEED + 10 * k) for k, p in enumerate(PARTS)
                if (part == p).sum() > 0}
    for p in res["E"]:
        mm = (part == p) & filled
        res["E"][p]["entry_price_gain_usd_oz"] = boot((d * (fillA - fillE))[mm], days[mm], SEED + 500) if mm.any() else {"n": 0}
    log("costs")
    costs = {}
    for k, sm in sims.items():
        if k == "1x":
            rE, rAp = RE, RA
        else:
            tE = [sm.trade_E(int(i), int(dd), float(ss), bool(pl)) for i, dd, ss, pl in zip(i_, d, s_, placed)]
            rE = np.array([t["R"][0] if t["filled"] else 0.0 for t in tE])
            rAp = np.zeros(len(g))
            for r_ in np.flatnonzero(placed):
                t = sm.trade_A(int(i_[r_]), int(d[r_]), float(s_[r_]), (TPS[0],))
                rAp[r_] = t["R"][0] if t["filled"] else 0.0
        costs[k] = {p: {"E_per_signal": float(rE[part == p].mean()), "E_per_fill": float(rE[(part == p) & filled].mean()) if ((part == p) & filled).any() else None,
                        "A_on_placed": float(rAp[(part == p) & placed].mean()) if ((part == p) & placed).any() else None,
                        "A_on_filled": float(rAp[(part == p) & filled].mean()) if ((part == p) & filled).any() else None}
                    for p in PARTS if (part == p).any()}
    res["costs"] = costs
    res["characteristics"] = characteristics(G, g, d, X, i_, src, placed, filled, RA, RE, btt, terc, part)
    res["power"] = power(RE, filled, days, dev, int(len(np.unique(days[dev]))))
    res["verdicts"] = verdicts(res)
    if J is not None:
        log("verification of B36")
        outAk = np.array([[e[0] for e in t["ex"]] if t["filled"] else ["MISSED"] * len(TPS) for t in trA])
        res["verification"] = verify(J, X, gi, g, d, i_, part, days, s_, y, dec, outA, outAk, RA, RAk, RE, filled, G, b36_masks, log)
    return res


def verdicts(res: dict) -> dict:
    E, both = res["E"], all(p in res["E"] for p in SCORED)

    def ok(k, p):
        x = E[p][k]
        return x.get("holm_p", 1.0) < 0.05 and (x.get("ci95") or [0])[0] > 0
    v = {"A_better_execution": "DEMONSTRATED (CONTAMINATED)" if both and all(ok("E1", p) for p in SCORED) else "NOT DEMONSTRATED",
         "B_better_selection": "DEMONSTRATED (CONTAMINATED)" if both and all(ok("E4a", p) and ok("E4b", p) for p in SCORED) else "NOT DEMONSTRATED"}
    v["C_reduced_frequency"] = {p: {"abstention_term": E[p]["E2"]["abstention_term"].get("mean"), "fill_term": E[p]["E2"]["fill_term"].get("mean"),
                                    "total": E[p]["E2"]["total"].get("mean")} for p in SCORED if p in E}
    d_ok = both and all(ok("E3a", p) and ok("E3b", p) and (res["costs"]["1.5x"][p]["E_per_signal"] > 0)
                        and ((res["costs"]["1.5x"][p]["E_per_fill"] or -1) > 0) for p in SCORED)
    v["D_positive_expectancy"] = "POSITIVE (CONTAMINATED)" if d_ok else "NO POSITIVE NET EXPECTANCY"
    cand = v["B_better_selection"].startswith("DEMONSTRATED") and d_ok
    v["selective_framework"] = "CANDIDATE FOR A SEPARATELY REGISTERED FORWARD TEST" if cand else "NO SELECTIVE EDGE"
    v["forward_shadow_recorder"] = "JUSTIFIED FOR THIS CANDIDATE ONLY" if cand else "NOT JUSTIFIED ON THIS EVIDENCE"
    return v


# ------------------------------------------------------------------ verification of B36
def _item(name, ok, **kw):
    return {"item": name, "verdict": "REPRODUCED" if ok else "NOT REPRODUCED", **kw}


def _ci_ok(mine, theirs):
    if not mine or not theirs:
        return mine == theirs
    w = abs(theirs[1] - theirs[0])
    return abs(mine[0] - theirs[0]) <= 0.2 * w and abs(mine[1] - theirs[1]) <= 0.2 * w


def verify(J, X, gi, g, d, i_, part, days, s_, y, dec, outA, outAk, RA, RAk, RE, filled, G, M, log) -> list:
    items = []
    tol = 1e-9
    # 1 counts
    for p in PARTS:
        mm = part == p
        if not mm.any():
            continue
        items.append(_item(f"rows {p}", int(mm.sum()) == J["rows"][p], mine=int(mm.sum()), b36=J["rows"][p]))
        items.append(_item(f"decided {p}", int((mm & dec).sum()) == J["decided"][p], mine=int((mm & dec).sum()), b36=J["decided"][p]))
        amb = float(np.mean(outA[mm] == "AMBIGUOUS"))
        items.append(_item(f"ambiguous share {p}", abs(amb - J["ambiguous_share_market"][p]) <= tol, mine=amb, b36=J["ambiguous_share_market"][p]))
    # 2 per-row agreement of the independent simulator with b36.Sim (A on every row, E on every row)
    s36 = b36.Sim(X)
    t36 = [s36.trade(int(gi[a]), int(b), "A", G, int(a), b36.SL0, b36.TPS) for a, b in zip(g, d)]
    r36 = np.array([b36.per_signal_r(s36, t, int(b)) for t, b in zip(t36, d)])
    o36 = np.array([t["ex"][0][0] if t.get("filled") else "MISSED" for t in t36])
    agreeA = float(np.mean((np.abs(r36 - RA) <= 1e-9) & (o36 == outA)))
    items.append(_item("A per-row outcome and R vs b36.Sim", agreeA >= 0.999, share_equal=agreeA, max_abs_dR=float(np.max(np.abs(r36 - RA)))))
    e36 = [s36.trade(int(gi[a]), int(b), "E", G, int(a), b36.SL0, (b36.TP0,)) for a, b in zip(g, d)]
    re36 = np.array([b36.per_signal_r(s36, t, int(b)) for t, b in zip(e36, d)])
    f36 = np.array([bool(t.get("filled")) for t in e36])
    agreeE = float(np.mean((np.abs(re36 - RE) <= 1e-9) & (f36 == filled)))
    items.append(_item("E per-row fill and R vs b36.Sim", agreeE >= 0.999, share_equal=agreeE, max_abs_dR=float(np.max(np.abs(re36 - RE)))))
    # 3 market entry on every row: TP-first and net R; the target test at the $13 stop
    for p in PARTS:
        mm = part == p
        if not mm.any() or p not in J["arms"]["random_all"]:
            continue
        a = J["arms"]["random_all"][p]
        items.append(_item(f"random_all TP-first {p}", abs(float(y[mm & dec].mean()) - a["rate"]) <= 0.0005, mine=float(y[mm & dec].mean()), b36=a["rate"]))
        items.append(_item(f"random_all net R {p}", abs(float(RA[mm].mean()) - a["net_r_1x"]) <= 0.0005, mine=float(RA[mm].mean()), b36=a["net_r_1x"]))
        bt = boot(RA[mm], days[mm], SEED + 900)
        items.append(_item(f"random_all net R 95% CI {p}", _ci_ok(bt.get("ci95"), a.get("net_r_1x_ci95")), mine=bt.get("ci95"), b36=a.get("net_r_1x_ci95")))
        for k, tp in enumerate(TPS):
            tt = J["target_test"]["random_all"].get(f"sl13_tp{tp:g}", {}).get(p)
            if not tt:
                continue
            oc = outAk[mm, k]
            dk = np.isin(oc, DEC)
            items.append(_item(f"target sl13/tp{tp:g} TP-first {p}", abs(float(np.mean(oc[dk] == "WIN")) - tt["tp_first"]) <= 0.0005,
                               mine=float(np.mean(oc[dk] == "WIN")), b36=tt["tp_first"]))
            items.append(_item(f"target sl13/tp{tp:g} net R {p}", abs(float(RAk[mm, k].mean()) - tt["net_r"]["mean"]) <= 0.0005,
                               mine=float(RAk[mm, k].mean()), b36=tt["net_r"]["mean"]))
    # 4 entry methods on S2: A and E independent; the others from b36.Sim (aggregate cross-check); no-trade comparisons
    per = {"A": RA, "E": RE, "H": np.zeros(len(g))}
    fills = {"A": np.ones(len(g), bool), "E": filled, "H": np.zeros(len(g), bool)}
    for m in ("A5", "A15", "B", "C", "D", "F", "G"):
        tr = [s36.trade(int(gi[a]), int(b), m, G, int(a), b36.SL0, (b36.TP0,)) for a, b in zip(g, d)]
        per[m] = np.array([b36.per_signal_r(s36, t, int(b)) for t, b in zip(tr, d)])
        fills[m] = np.array([bool(t.get("filled")) for t in tr])
    for m in b36.METHODS:
        for p in SCORED + ("development",):
            mm = part == p
            e = J["entry"]["S2"][m].get(p)
            if e is None:
                continue
            tolm = 0.0005 if m in ("A", "E") else tol
            items.append(_item(f"entry {m} net R per signal {p}", abs(float(per[m][mm].mean()) - e["net_r_per_signal"]["mean"]) <= tolm,
                               mine=float(per[m][mm].mean()), b36=e["net_r_per_signal"]["mean"]))
            items.append(_item(f"entry {m} fill rate {p}", abs(float(fills[m][mm].mean()) - e["fill_rate"]) <= tolm,
                               mine=float(fills[m][mm].mean()), b36=e["fill_rate"]))
            if p in SCORED and m != "H":
                bt = boot(per[m][mm], days[mm], SEED + 910)
                items.append(_item(f"no-trade: entry {m} per signal vs 0, {p}", _ci_ok(bt.get("ci95"), e["net_r_per_signal"].get("ci95")),
                                   mine=bt.get("ci95"), b36=e["net_r_per_signal"].get("ci95"), mine_p_gt_0=1 - bt["p_le_0"],
                                   below_no_trade=bool(bt["ci95"][1] < 0)))
    # 5 P2
    for p in SCORED:
        mm = part == p
        bt = boot((RE - RA)[mm], days[mm], SEED + 920)
        x = J["P2"][p]
        items.append(_item(f"P2 E - A mean {p}", abs(bt["mean"] - x["mean"]) <= 0.0005, mine=bt["mean"], b36=x["mean"]))
        items.append(_item(f"P2 E - A 95% CI {p}", _ci_ok(bt["ci95"], x["ci95"]), mine=bt["ci95"], b36=x["ci95"]))
        prim = J["primary"][p]
        adj = holm_ind([prim["P1a_lift_p"], prim["P1b_net_r_p"], prim["P2_p"]])
        items.append(_item(f"primary Holm {p}", max(abs(a - b) for a, b in zip(adj, [prim["holm"][k] for k in ("P1a", "P1b", "P2")])) <= tol,
                           mine=adj, b36=[prim["holm"][k] for k in ("P1a", "P1b", "P2")]))
        adjb = holm_ind([J["arms"][f"bot_{b}"][p].get("lift_p", 1.0) for b in b36.BOTS])
        items.append(_item(f"bot-family Holm {p}", max(abs(a - J["arms"][f"bot_{b}"][p]["holm_p_family"]) for a, b in zip(adjb, b36.BOTS)) <= tol,
                           mine=adjb, b36=[J["arms"][f"bot_{b}"][p]["holm_p_family"] for b in b36.BOTS]))
    # 6 probabilities: Brier skill, AUC, selection counts, O2, P1
    if M is not None:
        P = M["probs"]
        p0 = J["p0_development"]
        ti = X.idx[i_]
        devfit = (part == "development") & (ti < VAL0 - PURGE) & dec
        items.append(_item("p0 (development base rate)", abs(float(y[devfit].mean()) - p0) <= tol, mine=float(y[devfit].mean()), b36=p0))
        for name, pr in P.items():
            key = name[4:] if name.startswith("bot_") else name
            thr = J["thresholds"].get(key, J["thresholds"].get(name))
            for p in PARTS:
                mm = part == p
                a = J["arms"].get(name, {}).get(p)
                if not a or not mm.any():
                    continue
                md = mm & dec
                bss = brier_skill(pr[md], y[md], p0)
                items.append(_item(f"Brier skill {name} {p}", abs(bss - a["bss"]) <= tol, mine=bss, b36=a["bss"]))
                au = auc_ind(pr[md], y[md])
                items.append(_item(f"AUC {name} {p}", au is not None and a.get("auc") is not None and abs(au - a["auc"]) <= tol, mine=au, b36=a.get("auc")))
                if thr is not None:
                    cnt = int((pr[mm] >= thr).sum())
                    items.append(_item(f"selected rows {name} {p}", cnt == a.get("selected_rows"), mine=cnt, b36=a.get("selected_rows")))
        items += verify_o2(J, part, ti, dec, y, P, p0)
        for p in SCORED:
            mm = part == p
            n4 = int((M["ensemble_veto"] & mm).sum())
            items.append(_item(f"P1: arm 4 selected rows {p}", n4 == J["arms"]["ensemble_veto"][p].get("selected_rows"), mine=n4,
                               b36=J["arms"]["ensemble_veto"][p].get("selected_rows")))
    return items


def verify_o2(J, part, ti, dec, y, P, p0) -> list:
    """O2 recomputed: development blocks, out-of-fold weights on blocks 2-3, the 80th-percentile threshold, final weights."""
    items = []
    devm = part == "development"
    t = np.asarray((pd.DatetimeIndex(ti) - pd.Timestamp("1970-01-01", tz="UTC")) / pd.Timedelta(seconds=1), float)
    lo, hi = t[devm].min(), t[devm].max()
    edges = [lo + (hi - lo) * k / 4 for k in range(5)]
    block = np.full(len(t), -1)
    for k in range(4):                                         # a row on an edge belongs to the later block
        block[devm & (t >= edges[k])] = k
    purge = PURGE / pd.Timedelta(seconds=1)
    L = np.c_[[np.log(np.clip(P[f"bot_{b}"], 1e-6, 1 - 1e-6) / (1 - np.clip(P[f"bot_{b}"], 1e-6, 1 - 1e-6))) for b in b36.BOTS]].T
    lp0 = math.log(p0 / (1 - p0))

    def weights(m):
        pr = 1 / (1 + np.exp(-L[m]))
        base = np.sum((p0 - y[m]) ** 2)
        return np.maximum([1 - np.sum((pr[:, k] - y[m]) ** 2) / base for k in range(L.shape[1])], 0.0)

    def pred(w, m):
        if w.sum() <= 0:
            return np.full(int(m.sum()), p0)
        z = lp0 + ((L[m] - lp0) * w).sum(1) / w.sum()
        return 1 / (1 + np.exp(-z))
    oof = np.full(len(y), np.nan)
    wk = {}
    for k in (2, 3):
        fit = dec & (block >= 1) & (block < k) & (t < edges[k] - purge)
        w = weights(fit)
        wk[k] = w.tolist()
        sc = block == k
        oof[sc] = pred(w, sc)
    l2 = (block >= 2) & dec
    thr = float(np.percentile(oof[l2], 80))
    items.append(_item("O2 threshold (80th percentile of out-of-fold p)", abs(thr - J["thresholds"]["ensemble"]) <= 1e-9, mine=thr,
                       b36=J["thresholds"]["ensemble"], oof_weights_block3=wk[2], oof_weights_block4=wk[3]))
    wf = weights(dec & (block >= 1))
    items.append(_item("O2 final weights all zero (p = p0 on validation and oos)", bool(np.all(wf == 0.0)), mine=wf.tolist(), b36="p constant = p0 (B36 diagnostics)"))
    for p in SCORED:
        mm = part == p
        const = bool(np.allclose(P["ensemble"][mm], p0, atol=1e-12))
        items.append(_item(f"ensemble p equals p0 on every {p} row", const, mine=const, b36=True))
    return items


def run(rd: str, store: str | None, b36_json: str, outp: str) -> dict:
    df, _ = B3.load(rd, store)
    dh = H.data_hash(df)
    if dh != B36_DATA_HASH:
        raise SystemExit(f"data hash {dh} is not B36's {B36_DATA_HASH}: stop (registered)")
    eur = B35.load_eur(rd)
    J = json.load(open(b36_json))
    masks = b36.analyse(df, eur, light=True, log=lambda *_: None, keep_masks=True)["masks"]
    res = {"data_hash": dh, "code_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16],
           "b36_results_sha256": hashlib.sha256(open(b36_json, "rb").read()).hexdigest(), **analyse(df, eur, J, b36_masks=masks)}
    res["verification_summary"] = {"items": len(res["verification"]),
                                   "not_reproduced": [x["item"] for x in res["verification"] if x["verdict"] != "REPRODUCED"]}
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--b36", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(a.rd, a.store, a.b36, a.out)
    print(json.dumps({"verdicts": r["verdicts"], "verification": r["verification_summary"]}, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
