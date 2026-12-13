"""B35 (research/registrations/B35.json): forensic audit, mandate section 11. Do Bayesian, competing-risk, regime (HMM),
change-point (CUSUM), entropy, volatility-clustering, conditional, cross-asset, sweep-event and sequential techniques add
out-of-sample information about +$10 before a $13 stop, beyond the base rate and matched random entries?

  python -m quantum.research.b35 --rd <research-data checkout> --store <market-data checkout> --out <json>

Reuses quantum/research/b32.py (build, race, logit_fit, holm) and b33.py (load) unchanged. Research code: never imported
by production. Every feature at a decision bar uses only bars closed by that bar (tests/test_research_b35.py).
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os

import numpy as np
import pandas as pd

from .. import ta
from . import b32 as B
from . import b33 as B3
from . import harness as H

REG = "B35"
SL, TP = 13.0, 10.0
GEOM_SL, GEOM_TP = (8.0, 13.0, 20.0), (10.0, 15.0, 20.0)
STEP = 12
VAL0 = pd.Timestamp("2023-01-24 02:00", tz="UTC")
OOS0 = pd.Timestamp("2024-07-01", tz="UTC")
FRESH0 = pd.Timestamp("2026-12-02 22:00", tz="UTC")
PARTS = ("development", "validation", "oos", "fresh")
SCORED = ("validation", "oos", "fresh")
STOP_SLIP = 0.07
PRIOR_N = 50.0
BOOT = 2000
SEED = 35
TECH = ("T1_BAYES_SEQ", "T2_COMPETING", "T3_HMM", "T4_CHANGEPOINT", "T5_ENTROPY", "T6_VOLCLUSTER", "T7_CONDITIONAL",
        "T8_CROSSASSET", "T9_SWEEP", "T10_TREND", "T11_COMBINED")


def part35(t: pd.Timestamp) -> str:
    if t < VAL0:
        return "development"
    if t < OOS0:
        return "validation"
    if t < FRESH0:
        return "oos"
    return "fresh"


def broker_cost(idx: pd.DatetimeIndex) -> np.ndarray:
    """Amendment I's broker figures: spread 0.37 in session (0.50 off), slippage 0.20 a side, commission $6 per lot."""
    return H.cost_pts(idx, spread_cost=0.37, slippage=0.20, commission_lot=6.0)


# ---------------------------------------------------------------- techniques' building blocks (all causal)
def ewma_sigma(r: np.ndarray, lam: float = 0.94) -> np.ndarray:
    """sigma_t from returns to t (RiskMetrics); sigma at t forecasts the next step."""
    v = np.empty(len(r))
    acc = np.nanvar(r[: min(len(r), 50)]) if len(r) > 1 else 1e-8
    for t, x in enumerate(r):
        acc = lam * acc + (1 - lam) * (0.0 if np.isnan(x) else x * x)
        v[t] = acc
    return np.sqrt(np.maximum(v, 1e-18))


def hmm_fit(r: np.ndarray, iters: int = 50) -> dict:
    """Two-state Gaussian HMM by Baum-Welch with scaling (Rabiner 1989); fixed start."""
    x = r[~np.isnan(r)]
    var = float(np.var(x))
    mu = np.array([0.0, 0.0])
    sg2 = np.array([0.5 * var, 2.0 * var])
    A = np.array([[0.98, 0.02], [0.02, 0.98]])
    pi = np.array([0.5, 0.5])
    T = len(x)
    for _ in range(iters):
        b = np.exp(-0.5 * (x[:, None] - mu) ** 2 / sg2) / np.sqrt(2 * np.pi * sg2) + 1e-300
        al = np.empty((T, 2))
        cs = np.empty(T)
        a = pi * b[0]
        cs[0] = a.sum()
        al[0] = a / cs[0]
        for t in range(1, T):
            a = (al[t - 1] @ A) * b[t]
            cs[t] = a.sum()
            al[t] = a / cs[t]
        be = np.empty((T, 2))
        be[-1] = 1.0
        for t in range(T - 2, -1, -1):
            be[t] = (A @ (b[t + 1] * be[t + 1])) / cs[t + 1]
        g = al * be
        g /= g.sum(1, keepdims=True)
        xi = (al[:-1, :, None] * A[None] * (b[1:] * be[1:])[:, None, :]) / cs[1:, None, None]
        A = xi.sum(0) / g[:-1].sum(0)[:, None]
        A /= A.sum(1, keepdims=True)
        pi = g[0]
        w = g.sum(0)
        mu = (g * x[:, None]).sum(0) / w
        sg2 = np.maximum((g * (x[:, None] - mu) ** 2).sum(0) / w, 1e-18)
    return {"mu": mu.tolist(), "var": sg2.tolist(), "A": A.tolist(), "pi": pi.tolist(), "hv": int(np.argmax(sg2))}


def hmm_filter(r: np.ndarray, P: dict) -> tuple[np.ndarray, np.ndarray]:
    """Forward filter: P(high-variance state | returns to t) and the predicted next mean; NaN returns are skipped."""
    mu, sg2, A, pi = (np.array(P[k]) for k in ("mu", "var", "A", "pi"))
    a = pi.copy()
    phv = np.empty(len(r))
    mnext = np.empty(len(r))
    for t, x in enumerate(r):
        pred = a @ A
        if np.isnan(x):
            a = pred
        else:
            b = np.exp(-0.5 * (x - mu) ** 2 / sg2) / np.sqrt(2 * np.pi * sg2) + 1e-300
            a = pred * b
            a /= a.sum()
        phv[t] = a[P["hv"]]
        mnext[t] = float((a @ A) @ mu)
    return phv, mnext


def cusum(z: np.ndarray, k: float = 0.5, h: float = 5.0) -> tuple[np.ndarray, np.ndarray]:
    """Page's two-sided CUSUM; returns (sign of the last alarm, index of the last alarm) at every t (0 / -1 before any)."""
    sp = sm = 0.0
    last_s, last_i = 0, -1
    sg = np.zeros(len(z), int)
    li = np.full(len(z), -1)
    for t, x in enumerate(z):
        if not np.isnan(x):
            sp = max(0.0, sp + x - k)
            sm = max(0.0, sm - x - k)
            if sp > h or sm > h:
                last_s, last_i = (1 if sp > h else -1), t
                sp = sm = 0.0
        sg[t], li[t] = last_s, last_i
    return sg, li


def perm_entropy(c: np.ndarray, w: int = 48) -> np.ndarray:
    """Normalised permutation entropy (order 3, delay 1) of the last w values; NaN until w values exist."""
    n = len(c)
    out = np.full(n, np.nan)
    if n < 3:
        return out
    tri = np.stack([c[:-2], c[1:-1], c[2:]], 1)
    ranks = np.argsort(np.argsort(tri, axis=1, kind="stable"), axis=1, kind="stable")
    code = ranks[:, 0] * 9 + ranks[:, 1] * 3 + ranks[:, 2]
    uniq = {v: i for i, v in enumerate(sorted(set(code.tolist()) | {5, 7, 11, 15, 19, 21}))}
    oh = np.zeros((len(code), len(uniq)))
    oh[np.arange(len(code)), [uniq[v] for v in code]] = 1.0
    cum = np.vstack([np.zeros(len(uniq)), np.cumsum(oh, 0)])
    m = w - 2
    for t in range(w - 1, n):
        cnt = cum[t - 1] - cum[t - 1 - m]
        p = cnt[cnt > 0] / m
        out[t] = float(-(p * np.log(p)).sum() / math.log(6))
    return out


def eur_align(grid_close_t: np.ndarray, eur: pd.DataFrame | None) -> tuple[np.ndarray, np.ndarray]:
    """EUR/USD 1-hour and 4-hour change signs from the last 15-minute bar that closed by each decision time (stale > 2 h
    or missing -> 0)."""
    n = len(grid_close_t)
    if eur is None or not len(eur):
        return np.zeros(n), np.zeros(n)
    et = ta.epoch_s(eur.index).astype(np.int64) + 900                     # bar close times
    ec = eur["close"].to_numpy(float)
    k = np.searchsorted(et, grid_close_t, side="right") - 1
    ok = (k >= 16) & (grid_close_t - et[np.clip(k, 0, None)] <= 7200)
    kk = np.clip(k, 16, None)
    e1 = np.where(ok, np.sign(ec[kk] - ec[kk - 4]), 0.0)
    e4 = np.where(ok, np.sign(ec[kk] - ec[kk - 16]), 0.0)
    return e1, e4


# ---------------------------------------------------------------- the grid, features and outcomes
def grid_features(X: B.Ctx, gi: np.ndarray, eur: pd.DataFrame | None, hmm: dict | None) -> dict:
    """Direction-free features per grid point (time order). hmm=None fits the HMM on the development grid returns."""
    c = X.c[gi]
    r = np.r_[np.nan, np.diff(np.log(c))]
    sig = ewma_sigma(r)
    sig_prev = np.r_[np.nan, sig[:-1]]
    gt = X.t[gi].astype(np.int64) + 300                                    # decision bar close times
    G = {"i": gi, "t": gt, "c": c, "r": r, "sigma": sig}
    G["ret24"] = np.sign(c - np.r_[np.full(24, np.nan), c[:-24]])
    G["ret24"] = np.nan_to_num(G["ret24"])
    G["ema_s"] = np.sign(ta.ema(c, 20) - ta.ema(c, 100))
    G["ema_s"] = np.nan_to_num(G["ema_s"])
    G["vratio"] = sig * math.sqrt(24) * c / (SL * X.s[gi])
    dev = np.array([part35(X.idx[i]) == "development" for i in gi])
    G["dev"] = dev
    if hmm is None:
        hmm = hmm_fit(r[dev & ~np.isnan(r)])
    G["hmm"] = hmm
    G["phv"], G["mnext"] = hmm_filter(r, hmm)
    sg, li = cusum(r / sig_prev)
    age = np.where(li >= 0, (np.arange(len(gi)) - li).astype(float), np.inf)
    G["cp_sign"] = np.where(age <= 48, sg, 0)
    G["cp_rec"] = np.where(age <= 48, np.exp(-age / 24.0), 0.0)
    G["pe"] = perm_entropy(c)
    G["eur1"], G["eur4"] = eur_align(gt, eur)
    G["eur_missing"] = int(((G["eur1"] == 0) & (G["eur4"] == 0)).sum())
    hour = X.idx[gi].hour.to_numpy()
    G["sess"] = np.select([hour < 7, hour < 12, hour < 17], [0, 1, 2], 3)
    td = X.f["tdate"]
    days = np.unique(td)
    dh = pd.Series(X.h).groupby(td).max().reindex(days).to_numpy()
    dl = pd.Series(X.l).groupby(td).min().reindex(days).to_numpy()
    pos = np.searchsorted(days, td[gi])
    pdh = np.where(pos > 0, dh[np.clip(pos - 1, 0, None)], np.nan)
    pdl = np.where(pos > 0, dl[np.clip(pos - 1, 0, None)], np.nan)
    hi12 = np.array([X.h[max(i - 11, 0): i + 1].max() for i in gi])
    lo12 = np.array([X.l[max(i - 11, 0): i + 1].min() for i in gi])
    bear = (hi12 > pdh) & (c < pdh)
    bull = (lo12 < pdl) & (c > pdl)
    G["sweep"] = np.where(bear & ~bull, -1, np.where(bull & ~bear, 1, 0))
    G["tdate"] = td[gi]
    return G


def outcome(X: B.Ctx, i: int, d: int, sl: float, tp: float) -> tuple[str, int, float]:
    k = i + 1
    return B.race(X, k, k, d, X.o[k], sl * X.s[i], tp * X.s[i])


def net_r(X: B.Ctx, i: int, d: int, out: str, px: float, sl: float, tp: float, cost: float) -> float:
    s = X.s[i]
    risk = sl * s + cost
    if out == "WIN":
        return (tp * s - cost) / risk
    if out in ("LOSS", "AMBIGUOUS"):
        return -(sl * s + cost + STOP_SLIP) / risk
    return (d * (px - X.o[i + 1]) - cost) / risk


def rows_for(X: B.Ctx, G: dict, cost: np.ndarray) -> dict:
    """Both directions per grid point, the primary race, its net R (1x, 1.5x cost), exit bar and path figures."""
    gi = G["i"]
    n = len(gi)
    R = {k: [] for k in ("g", "d", "out", "y", "dec", "j", "nr1", "nr15", "mae")}
    for g in range(n):
        i = int(gi[g])
        cst = float(cost[i + 1])
        for d in (1, -1):
            out, j, px = outcome(X, i, d, SL, TP)
            R["g"].append(g)
            R["d"].append(d)
            R["out"].append(out)
            R["y"].append(1 if out == "WIN" else 0)
            R["dec"].append(out != "TIMEOUT")
            R["j"].append(j)
            R["nr1"].append(net_r(X, i, d, out, px, SL, TP, cst))
            R["nr15"].append(net_r(X, i, d, out, px, SL, TP, 1.5 * cst))
            if out == "WIN":
                E = X.o[i + 1]
                R["mae"].append((E - X.l[i + 1: j + 1].min()) if d == 1 else (X.h[i + 1: j + 1].max() - E))
            else:
                R["mae"].append(np.nan)
    R = {k: np.asarray(v) for k, v in R.items()}
    R["bars"] = R["j"] - (gi[R["g"]] + 1)
    return R


def design(G: dict, R: dict) -> dict:
    """Per-row feature columns (direction applied)."""
    g, d = R["g"], R["d"]
    F = {"d": d.astype(float), "sess": G["sess"][g], "agree24": G["ret24"][g] * d, "struct": G["ema_s"][g] * d,
         "lv": np.log(np.maximum(G["vratio"][g], 1e-6)), "phv": G["phv"][g], "hmm_dir": np.sign(G["mnext"][g]) * d,
         "cp_dir": G["cp_sign"][g] * d, "cp_rec": G["cp_rec"][g], "pe": np.nan_to_num(G["pe"][g], nan=1.0),
         "eur1": G["eur1"][g] * d, "eur4": G["eur4"][g] * d, "sweep": G["sweep"][g] * d}
    F["sess_oh"] = np.stack([(F["sess"] == k).astype(float) for k in (1, 2, 3)], 1)
    return F


# ---------------------------------------------------------------- the twelve techniques
def _cell_rate(cells: np.ndarray, y: np.ndarray, p0: float, mask: np.ndarray) -> dict:
    out = {}
    for c in np.unique(cells):
        m = mask & (cells == c)
        out[int(c)] = (p0 * PRIOR_N + y[m].sum()) / (PRIOR_N + m.sum())
    return out


def _apply_cells(cells: np.ndarray, table: dict, p0: float) -> np.ndarray:
    return np.array([table.get(int(c), p0) for c in cells])


def matrices(F: dict) -> dict:
    agree = F["agree24"]
    return {
        "T2_COMPETING": np.c_[F["sess_oh"], agree, F["struct"], F["lv"]],
        "T3_HMM": np.c_[F["phv"], F["hmm_dir"], F["phv"] * F["hmm_dir"]],
        "T4_CHANGEPOINT": np.c_[F["cp_dir"], F["cp_dir"] * F["cp_rec"]],
        "T5_ENTROPY": np.c_[F["pe"], agree, F["pe"] * agree],
        "T6_VOLCLUSTER": np.c_[F["lv"], F["lv"] ** 2],
        "T8_CROSSASSET": np.c_[F["eur1"], F["eur4"]],
        "T11_COMBINED": np.c_[F["sess_oh"], agree, F["struct"], F["lv"], F["lv"] ** 2, F["phv"], F["hmm_dir"],
                              F["phv"] * F["hmm_dir"], F["cp_dir"], F["cp_dir"] * F["cp_rec"], F["pe"], F["pe"] * agree,
                              F["eur1"], F["eur4"], F["sweep"]],
    }


def bayes_seq(F: dict, R: dict, G: dict, part: np.ndarray, p0: float) -> np.ndarray:
    """T1: Beta-binomial per cell (sess x agree24); development posterior, then sequential updates in time order with
    outcomes whose exit bar is before the decision bar only."""
    cells = F["sess"] * 3 + (F["agree24"].astype(int) + 1)
    a = {}
    dec, y = R["dec"], R["y"]
    devm = (part == "development") & dec
    for c in np.unique(cells):
        m = devm & (cells == c)
        a[int(c)] = [p0 * PRIOR_N + y[m].sum(), (1 - p0) * PRIOR_N + (1 - y[m]).sum()]
    p = np.empty(len(cells))
    dec_bar = G["i"][R["g"]]
    order = np.argsort(dec_bar, kind="stable")
    sc = np.where((part != "development") & dec)[0]
    pend = sc[np.argsort(R["j"][sc], kind="stable")]
    q = 0
    for r in order:
        if part[r] == "development":
            ab = a.get(int(cells[r]), [p0 * PRIOR_N, (1 - p0) * PRIOR_N])
            p[r] = ab[0] / (ab[0] + ab[1])
            continue
        while q < len(pend) and R["j"][pend[q]] < dec_bar[r]:
            u = pend[q]
            ab = a.setdefault(int(cells[u]), [p0 * PRIOR_N, (1 - p0) * PRIOR_N])
            ab[0] += y[u]
            ab[1] += 1 - y[u]
            q += 1
        ab = a.get(int(cells[r]), [p0 * PRIOR_N, (1 - p0) * PRIOR_N])
        p[r] = ab[0] / (ab[0] + ab[1])
    return p


def predict_all(F: dict, R: dict, G: dict, part: np.ndarray) -> tuple[dict, float]:
    dev = (part == "development") & R["dec"]
    y = R["y"].astype(float)
    p0 = float(y[dev].mean())
    M = matrices(F)
    P = {"T0_BASE": np.full(len(y), p0), "T1_BAYES_SEQ": bayes_seq(F, R, G, part, p0)}
    for name in ("T3_HMM", "T4_CHANGEPOINT", "T5_ENTROPY", "T6_VOLCLUSTER", "T8_CROSSASSET", "T11_COMBINED"):
        w = B.logit_fit(M[name][dev], y[dev], lam=1.0)
        P[name] = B.logit_pred(w, M[name])
    devall = part == "development"
    win = (R["out"] == "WIN").astype(float)
    loss = np.isin(R["out"], ("LOSS", "AMBIGUOUS")).astype(float)
    wW = B.logit_fit(M["T2_COMPETING"][devall], win[devall], lam=1.0)
    wL = B.logit_fit(M["T2_COMPETING"][devall], loss[devall], lam=1.0)
    pW, pL = B.logit_pred(wW, M["T2_COMPETING"]), B.logit_pred(wL, M["T2_COMPETING"])
    P["T2_COMPETING"] = pW / np.maximum(pW + pL, 1e-12)
    P["T7_CONDITIONAL"] = _apply_cells(F["sess"] * 3 + (F["struct"].astype(int) + 1),
                                       _cell_rate(F["sess"] * 3 + (F["struct"].astype(int) + 1), y, p0, dev), p0)
    P["T9_SWEEP"] = _apply_cells(F["sweep"].astype(int), _cell_rate(F["sweep"].astype(int), y, p0, dev), p0)
    P["T10_TREND"] = _apply_cells(F["agree24"].astype(int), _cell_rate(F["agree24"].astype(int), y, p0, dev), p0)
    return P, p0


# ---------------------------------------------------------------- statistics
def _boot_idx(n_days: int, seed: int, B_: int = BOOT) -> np.ndarray:
    return H.seeded_rng(seed).integers(0, n_days, (B_, n_days))


def _day_sums(days: np.ndarray, *cols) -> tuple[np.ndarray, list]:
    ud, inv = np.unique(days, return_inverse=True)
    return ud, [np.bincount(inv, weights=c, minlength=len(ud)) for c in cols]


def auc(p: np.ndarray, y: np.ndarray) -> float | None:
    pos, neg = p[y == 1], p[y == 0]
    if not len(pos) or not len(neg):
        return None
    r = pd.Series(np.r_[pos, neg]).rank().to_numpy()
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def matched_expect(strata: np.ndarray, y: np.ndarray, base: np.ndarray) -> np.ndarray:
    """For each row, the mean of `y` over the `base` rows of its stratum (the matched random expectation)."""
    out = np.full(len(y), np.nan)
    for s in np.unique(strata):
        m = strata == s
        b = m & base
        if b.any():
            out[m] = y[b].mean()
    return out


def score(p: np.ndarray, p0: float, y: np.ndarray, dec: np.ndarray, nr1: np.ndarray, nr15: np.ndarray, strata: np.ndarray,
          days: np.ndarray, thr: float, seed: int) -> dict:
    """One technique on one partition's rows (decided rows for rates; every row for net R)."""
    m = dec
    yy, pp, dd = y[m].astype(float), p[m], days[m]
    if len(yy) < 30:
        return {"n_decided": int(len(yy))}
    ud, (s1, s0, cn) = _day_sums(dd, (pp - yy) ** 2, (p0 - yy) ** 2, np.ones(len(yy)))
    bi = _boot_idx(len(ud), seed)
    bss_b = 1 - s1[bi].sum(1) / s0[bi].sum(1)
    out = {"n_decided": int(len(yy)), "days": int(len(ud)), "rate": float(yy.mean()), "brier": float(s1.sum() / len(yy)),
           "brier_base": float(s0.sum() / len(yy)), "bss": float(1 - s1.sum() / s0.sum()),
           "bss_ci95": [float(np.percentile(bss_b, 2.5)), float(np.percentile(bss_b, 97.5))], "auc": auc(pp, yy)}
    lp = np.log(np.clip(pp, 1e-6, 1 - 1e-6) / (1 - np.clip(pp, 1e-6, 1 - 1e-6)))
    if np.std(lp) > 1e-9:
        w = B.logit_fit(lp[:, None], yy, lam=0.0)
        out["calibration"] = {"intercept": float(w[0]), "slope": float(w[1])}
    else:
        out["calibration"] = {"intercept": float(np.log(yy.mean() / (1 - yy.mean())) - np.log(p0 / (1 - p0))), "slope": None}
    sel = p >= thr
    exp_y = matched_expect(strata, y.astype(float), dec)
    exp_r1 = matched_expect(strata, nr1, np.ones(len(y), bool))
    exp_r15 = matched_expect(strata, nr15, np.ones(len(y), bool))
    sd = sel & dec
    out["selected_rows"], out["selected_decided"] = int(sel.sum()), int(sd.sum())
    if sd.sum() >= 1:
        ud2, (sy, se, sn) = _day_sums(days[sd], y[sd].astype(float), exp_y[sd], np.ones(int(sd.sum())))
        bi2 = _boot_idx(len(ud2), seed + 1)
        lift_b = (sy[bi2].sum(1) - se[bi2].sum(1)) / sn[bi2].sum(1)
        out["selected_rate"] = float(sy.sum() / sn.sum())
        out["matched_rate"] = float(se.sum() / sn.sum())
        out["lift"] = float((sy.sum() - se.sum()) / sn.sum())
        out["lift_ci95"] = [float(np.percentile(lift_b, 2.5)), float(np.percentile(lift_b, 97.5))]
        out["lift_p"] = float(np.mean(lift_b <= 0))
    if sel.sum() >= 1:
        ud3, (r1, r15, e1, e15, sn3) = _day_sums(days[sel], nr1[sel], nr15[sel], exp_r1[sel], exp_r15[sel], np.ones(int(sel.sum())))
        bi3 = _boot_idx(len(ud3), seed + 2)
        mr1 = r1[bi3].sum(1) / sn3[bi3].sum(1)
        ex1 = (r1[bi3].sum(1) - e1[bi3].sum(1)) / sn3[bi3].sum(1)
        out["net_r_1x"] = float(r1.sum() / sn3.sum())
        out["net_r_1x_ci95"] = [float(np.percentile(mr1, 2.5)), float(np.percentile(mr1, 97.5))]
        out["net_r_15x"] = float(r15.sum() / sn3.sum())
        out["matched_net_r_1x"] = float(e1.sum() / sn3.sum())
        out["matched_net_r_15x"] = float(e15.sum() / sn3.sum())
        out["excess_net_r_1x_ci95"] = [float(np.percentile(ex1, 2.5)), float(np.percentile(ex1, 97.5))]
    return out


def verdict(per: dict) -> str:
    v, o = per.get("validation", {}), per.get("oos", {})
    if min(v.get("selected_decided", 0), o.get("selected_decided", 0)) < 300:
        return "INSUFFICIENT"
    ok = all(x.get("bss_ci95", [0])[0] > 0 and x.get("holm_p", 1.0) < 0.05 and x.get("net_r_1x_ci95", [0])[0] > 0
             and x.get("net_r_15x", 0) > 0 for x in (v, o))
    return "SUPPORTED_FOR_FORWARD_TEST" if ok else "NO_DEMONSTRATED_EDGE"


# ---------------------------------------------------------------- descriptive tables
def describe(X: B.Ctx, G: dict, R: dict, part: np.ndarray, cost: np.ndarray, vter: np.ndarray) -> dict:
    gi = G["i"]
    out = {}
    news = X.f["news30"][gi]
    for sl in GEOM_SL:
        for tp in GEOM_TP:
            acc = {}
            for g in range(len(gi)):
                i = int(gi[g])
                cst = float(cost[i + 1])
                for d in (1, -1):
                    o_, _j, px = outcome(X, i, d, sl, tp)
                    keys = [("part", part[2 * g]), ("sess", int(G["sess"][g])), ("vol", int(vter[2 * g])), ("news30", bool(news[g])), ("all", "all")]
                    s = X.s[i]
                    be = (sl * s + cst + STOP_SLIP) / (tp * s + sl * s + STOP_SLIP)
                    n1 = net_r(X, i, d, o_, px, sl, tp, cst)
                    n15 = net_r(X, i, d, o_, px, sl, tp, 1.5 * cst)
                    for kk in keys:
                        a = acc.setdefault(f"{kk[0]}={kk[1]}", [0, 0, 0, 0.0, 0.0, 0.0])
                        a[0] += 1
                        a[1] += o_ == "WIN"
                        a[2] += o_ != "TIMEOUT"
                        a[3] += n1
                        a[4] += n15
                        a[5] += be
            out[f"sl{sl:g}_tp{tp:g}"] = {k: {"entries": a[0], "decided": a[2], "tp_first": a[1] / a[2] if a[2] else None,
                                            "break_even": a[5] / a[0], "net_r_1x": a[3] / a[0], "net_r_15x": a[4] / a[0]}
                                        for k, a in sorted(acc.items())}
    win = R["out"] == "WIN"
    s_ = X.s[gi[R["g"]]]
    out["path"] = {"bars_to_exit_win": [float(np.median(R["bars"][win])), float(np.percentile(R["bars"][win], 90))],
                   "bars_to_exit_loss": [float(np.median(R["bars"][~win & R["dec"]])), float(np.percentile(R["bars"][~win & R["dec"]], 90))],
                   "mae_before_target_usd_scaled": [float(np.nanmedian(R["mae"][win] / s_[win])), float(np.nanpercentile(R["mae"][win] / s_[win], 90))],
                   "timeouts": int((~R["dec"]).sum()), "rows": int(len(R["dec"]))}
    return out


def event_study(X: B.Ctx, G: dict, part: np.ndarray, seed: int) -> dict:
    gi = G["i"]
    c = G["c"]
    s = X.s[gi]
    hour = X.idx[gi].hour.to_numpy()
    res = {}
    gpart = part[::2]
    for p in ("development", "validation", "oos"):
        res[p] = {}
        for k in (1, 4, 12, 24):
            fut = np.r_[c[k:], np.full(k, np.nan)]
            mv = (fut - c) / s
            base = {}
            for hh in range(24):
                m = (hour == hh) & (gpart == p) & ~np.isnan(mv)
                base[hh] = (float(mv[m].mean()) if m.any() else 0.0)
            ev = (G["sweep"] != 0) & (gpart == p) & ~np.isnan(mv)
            if ev.sum() < 10:
                res[p][f"+{k}"] = {"events": int(ev.sum())}
                continue
            dirn = G["sweep"][ev]
            exc = dirn * mv[ev] - dirn * np.array([base[h] for h in hour[ev]])
            ud, (sx, sn) = _day_sums(G["tdate"][ev], exc, np.ones(int(ev.sum())))
            bi = _boot_idx(len(ud), seed + k)
            bs = sx[bi].sum(1) / sn[bi].sum(1)
            res[p][f"+{k}"] = {"events": int(ev.sum()), "mean_excess_usd_scaled": float(sx.sum() / sn.sum()),
                               "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    return res


# ---------------------------------------------------------------- the study
def analyse(df: pd.DataFrame, eur: pd.DataFrame | None, describe_geometry: bool = True) -> dict:
    X = B.build(df)
    start_i = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start_i, len(X.c) - 2, STEP)
    G = grid_features(X, gi, eur, None)
    cost = broker_cost(X.idx)
    R = rows_for(X, G, cost)
    F = design(G, R)
    part = np.array([part35(X.idx[gi[g]]) for g in R["g"]])
    P, p0 = predict_all(F, R, G, part)
    lv_dev = F["lv"][part == "development"]
    q1, q2 = np.percentile(lv_dev, [100 / 3, 200 / 3])
    vter = np.digitize(F["lv"], [q1, q2])
    strata = F["sess"] * 6 + (F["d"] > 0) * 3 + vter
    days = G["tdate"][R["g"]]
    thr = {k: float(np.percentile(v[(part == "development") & R["dec"]], 80)) for k, v in P.items()}
    res = {"p0_development": p0, "no_edge_rate": SL / (SL + TP), "hmm": G["hmm"], "eur_rows_missing": G["eur_missing"],
           "vratio_terciles_log": [float(q1), float(q2)], "rows": {p: int((part == p).sum()) for p in PARTS},
           "decided": {p: int(((part == p) & R["dec"]).sum()) for p in PARTS}, "thresholds": thr, "techniques": {}}
    for name in ("T0_BASE",) + TECH:
        per = {}
        for pi_, p in enumerate(PARTS):
            m = part == p
            if not m.any():
                continue
            per[p] = score(P[name][m], p0, R["y"][m], R["dec"][m], R["nr1"][m], R["nr15"][m], strata[m], days[m], thr[name],
                           SEED + 100 * pi_)
        res["techniques"][name] = per
    for p in SCORED:
        ps = [res["techniques"][t].get(p, {}).get("lift_p") for t in TECH]
        adj = B.holm(ps)
        for t, a in zip(TECH, adj):
            if p in res["techniques"][t]:
                res["techniques"][t][p]["holm_p"] = a
    res["verdicts"] = {t: verdict(res["techniques"][t]) for t in TECH}
    if describe_geometry:
        res["descriptive"] = describe(X, G, R, part, cost, vter)
    res["event_study"] = event_study(X, G, part, SEED)
    return res


def load_eur(rd: str) -> pd.DataFrame | None:
    paths = sorted(glob.glob(os.path.join(rd, "TD_EUR_USD_15min", "*.csv")))
    if not paths:
        return None
    e = B3._raw(paths)
    return e[~e.index.duplicated(keep="first")].sort_index()


def run(rd: str, store: str | None, outp: str) -> dict:
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, REG)          # seal check
    df, rep = B3.load(rd, store)
    eur = load_eur(rd)
    code = open(__file__, "rb").read()
    import hashlib
    res = {"registration": REG, "data_hash": H.data_hash(df), "code_sha256": hashlib.sha256(code).hexdigest()[:16],
           "bars": len(df), "first": str(df.index[0]), "last": str(df.index[-1]), "load_report": rep,
           "eur_last": str(eur.index[-1]) if eur is not None else None, **analyse(df, eur)}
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
    print(json.dumps({"p0": r["p0_development"], "rows": r["rows"], "verdicts": r["verdicts"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
