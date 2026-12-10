"""QPEE Phase 2 statistics (research/registrations/QPEE-A.json, QPEE-B.json): day-clustered intervals, effective sample
sizes, the within-day intraclass correlation, a day-cluster bootstrap and Holm. RESEARCH ONLY."""
from __future__ import annotations

import math

import numpy as np

from . import harness as H

Z = 1.959964
SEED, BOOT = 20261210, 10_000


def wilson(k: int, n: int, z: float = Z) -> list | None:
    if n <= 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [mid - half, mid + half]


def _groups(cl: np.ndarray) -> tuple[np.ndarray, int]:
    _u, inv = np.unique(np.asarray(cl), return_inverse=True)
    return inv, int(inv.max()) + 1 if len(inv) else 0


def cr1(y, cl) -> dict:
    """Mean with a CR1 cluster-robust standard error (clusters = days), the iid standard error, the design effect
    deff = var_CR1 / var_iid and n_eff = n / deff."""
    y = np.asarray(y, float)
    n = len(y)
    if n == 0:
        return {"n": 0}
    inv, G = _groups(cl)
    m = float(y.mean())
    out = {"n": n, "days": G, "mean": m}
    if n < 2 or G < 2:
        return out
    s = np.bincount(inv, weights=y - m, minlength=G)
    var = G / (G - 1) * float((s ** 2).sum()) / n ** 2
    var_iid = float(y.var(ddof=1)) / n
    se = math.sqrt(var)
    out.update(se=se, ci95=[m - Z * se, m + Z * se], se_iid=math.sqrt(var_iid))
    if var_iid > 0:
        out.update(deff=var / var_iid, n_eff=n * var_iid / var if var > 0 else None)
    return out


def icc(y, cl) -> float | None:
    """One-way ANOVA estimator of the intraclass correlation of y within clusters (days)."""
    y = np.asarray(y, float)
    n = len(y)
    inv, G = _groups(cl)
    if G < 2 or n <= G:
        return None
    cnt = np.bincount(inv, minlength=G).astype(float)
    gm = np.bincount(inv, weights=y, minlength=G) / cnt
    m = y.mean()
    msb = float((cnt * (gm - m) ** 2).sum()) / (G - 1)
    msw = float(((y - gm[inv]) ** 2).sum()) / (n - G)
    n0 = (n - float((cnt ** 2).sum()) / n) / (G - 1)
    den = msb + (n0 - 1) * msw
    return float((msb - msw) / den) if den > 0 else None


def boot(y, cl, seed: int = SEED, b: int = BOOT) -> dict:
    """Day-cluster bootstrap of a mean (percentile 95%); two-sided p for 'mean = 0' from the bootstrap distribution,
    floored at 1 / b; deff = bootstrap variance / iid variance."""
    y = np.asarray(y, float)
    n = len(y)
    if n == 0:
        return {"n": 0}
    inv, G = _groups(cl)
    s = np.bincount(inv, weights=y, minlength=G)
    c = np.bincount(inv, minlength=G).astype(float)
    bi = H.seeded_rng(seed).integers(0, G, (b, G))
    bs = s[bi].sum(1) / np.maximum(c[bi].sum(1), 1)
    m = float(y.mean())
    out = {"n": n, "days": G, "mean": m, "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
           "p": float(max(min(1.0, 2 * min(np.mean(bs <= 0), np.mean(bs >= 0))), 1 / b))}
    if n > 1 and y.var(ddof=1) > 0:
        deff = float(bs.var(ddof=1)) / (float(y.var(ddof=1)) / n)
        out.update(deff=deff, n_eff=n / deff if deff > 0 else None)
    return out


def boot_diff(y1, cl1, y2, cl2, seed: int = SEED, b: int = BOOT) -> dict:
    """Day-cluster bootstrap of mean(y1) - mean(y2) for two groups on the same calendar (days resampled jointly)."""
    y1, y2 = np.asarray(y1, float), np.asarray(y2, float)
    if len(y1) == 0 or len(y2) == 0:
        return {"n1": len(y1), "n2": len(y2)}
    u = np.unique(np.r_[np.asarray(cl1), np.asarray(cl2)])
    i1, i2 = np.searchsorted(u, cl1), np.searchsorted(u, cl2)
    G = len(u)
    s1, c1 = np.bincount(i1, weights=y1, minlength=G), np.bincount(i1, minlength=G).astype(float)
    s2, c2 = np.bincount(i2, weights=y2, minlength=G), np.bincount(i2, minlength=G).astype(float)
    bi = H.seeded_rng(seed).integers(0, G, (b, G))
    d1 = s1[bi].sum(1) / np.maximum(c1[bi].sum(1), 1)
    d2 = s2[bi].sum(1) / np.maximum(c2[bi].sum(1), 1)
    bs = d1 - d2
    return {"n1": int(len(y1)), "n2": int(len(y2)), "days": G, "diff": float(y1.mean() - y2.mean()),
            "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "p": float(max(min(1.0, 2 * min(np.mean(bs <= 0), np.mean(bs >= 0))), 1 / b))}


def holm(ps: list) -> list:
    """Holm-adjusted p-values (step-down), in the input order; None stays None."""
    idx = [i for i, p in enumerate(ps) if p is not None]
    order = sorted(idx, key=lambda i: ps[i])
    m = len(order)
    adj = [None] * len(ps)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


def quant(v, qs=(25, 50, 75, 90)) -> dict | None:
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    if not len(v):
        return None
    return {f"p{q}": float(np.percentile(v, q)) for q in qs}
