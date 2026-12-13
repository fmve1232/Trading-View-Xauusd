"""B35 (research/registrations/B35.json): the section-11 techniques. Synthetic data only: no look-ahead, the HMM, CUSUM
and entropy building blocks, the sequential Bayesian update, no false discovery on a driftless walk, a planted signal
found, and the matched expectation and Holm worked by hand."""
import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b35
from quantum.research import harness as H


def _walk(days=120, drift_blocks=0.0, seed=13):
    rng = H.seeded_rng(seed)
    idx = pd.date_range("2020-03-16", periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    day = (np.arange(n) // 288)
    regime = np.where((day // 3) % 2 == 0, 1.0, -1.0)                 # 3-day up / down blocks
    steps = rng.normal(0, 2.0 / np.sqrt(m), (n, m)) + (drift_blocks * regime / m)[:, None]
    path = 3600 + np.cumsum(steps.ravel()).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(path.max(1), o), "low": np.minimum(path.min(1), o), "close": c}, index=idx)


@pytest.fixture
def split(monkeypatch):
    monkeypatch.setattr(b35, "VAL0", pd.Timestamp("2020-06-15", tz="UTC"))
    monkeypatch.setattr(b35, "OOS0", pd.Timestamp("2020-07-06", tz="UTC"))
    monkeypatch.setattr(b35, "FRESH0", pd.Timestamp("2020-07-20", tz="UTC"))
    monkeypatch.setattr(b35, "BOOT", 400)


def test_no_look_ahead_every_feature_before_the_cut_is_unchanged(split):
    df = _walk(60)
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b35.STEP)
    G = b35.grid_features(X, gi, None, None)
    cut = int(len(df) * 0.75)
    X2 = B.build(df.iloc[:cut])
    gi2 = gi[gi < cut - 2]
    G2 = b35.grid_features(X2, gi2, None, G["hmm"])
    for k in ("ret24", "ema_s", "vratio", "phv", "mnext", "cp_sign", "cp_rec", "pe", "sweep", "sess"):
        a, b = np.asarray(G[k][: len(gi2)], float), np.asarray(G2[k], float)
        assert np.allclose(np.nan_to_num(a, nan=-9), np.nan_to_num(b, nan=-9)), k


def test_hmm_separates_two_variances_and_the_filter_is_causal():
    rng = H.seeded_rng(5)
    r = np.concatenate([rng.normal(0, s, 400) for s in (1, 3, 1, 3, 1)])
    P = b35.hmm_fit(r, iters=40)
    v = sorted(P["var"])
    assert 4 < v[1] / v[0] < 20
    phv, _ = b35.hmm_filter(r, P)
    assert phv[500:780].mean() > 0.8 and phv[100:380].mean() < 0.2
    r2 = r.copy()
    r2[1500:] = 50.0                                                   # change the future
    phv2, _ = b35.hmm_filter(r2, P)
    assert np.array_equal(phv[:1500], phv2[:1500])


def test_cusum_finds_a_shift_and_resets():
    rng = H.seeded_rng(9)
    z = np.r_[rng.normal(0, 1, 300), rng.normal(2.0, 1, 100)]
    sg, li = b35.cusum(z)
    first = int(np.argmax((li >= 300) & (sg == 1)))
    assert 300 <= li[first] <= 310 and sg[first] == 1
    alarms = np.unique(li[li >= 300])
    assert len(alarms) > 3 and np.diff(alarms).min() >= 2               # resets: each alarm re-accumulates from 0


def test_permutation_entropy_bounds():
    assert np.nanmax(b35.perm_entropy(np.arange(100.0))) == pytest.approx(0.0)
    pe = b35.perm_entropy(H.seeded_rng(3).normal(size=2000))
    assert np.nanmean(pe) > 0.95


def test_sequential_bayes_uses_only_outcomes_resolved_before_the_decision():
    n = 6
    F = {"sess": np.zeros(n, int), "agree24": np.zeros(n)}
    G = {"i": np.array([10, 20, 30, 40, 50, 60])}
    R = {"g": np.arange(n), "dec": np.ones(n, bool), "y": np.array([1, 1, 0, 1, 0, 1]),
         "j": np.array([15, 45, 35, 55, 65, 70])}
    part = np.array(["development", "validation", "validation", "validation", "validation", "validation"])
    p = b35.bayes_seq(F, R, G, part, 0.5)
    R2 = dict(R, y=np.array([1, 0, 0, 1, 0, 1]))                        # row 1 exits at bar 45: after the decision at 40
    p2 = b35.bayes_seq(F, R2, G, part, 0.5)
    assert p[3] == p2[3]                                                # row 3 (bar 40) cannot see row 1's outcome
    assert p[4] != p2[4]                                                # row 4 (bar 50) can
    assert p[2] == pytest.approx((0.5 * 50 + 1) / 51)                  # dev row 0 only (its exit 15 < 30)


def test_driftless_walk_gives_no_supported_technique(split):
    res = b35.analyse(_walk(120), None, describe_geometry=False)
    assert abs(res["p0_development"] - 13 / 23) < 0.05
    for t in b35.TECH:
        v = res["techniques"][t]["validation"]
        assert not (v.get("bss_ci95", [0])[0] > 0 and v.get("lift_ci95", [0])[0] > 0), t
        assert res["verdicts"][t] != "SUPPORTED_FOR_FORWARD_TEST"


def test_a_planted_trend_is_found(split):
    res = b35.analyse(_walk(120, drift_blocks=0.6), None, describe_geometry=False)
    v = res["techniques"]["T10_TREND"]["validation"]
    assert v["bss"] > 0 and v["lift"] > 0 and v["lift_ci95"][0] > 0


def test_matched_expectation_and_holm_by_hand():
    strata = np.array([0, 0, 0, 1, 1])
    y = np.array([1.0, 0.0, 1.0, 0.0, 0.0])
    base = np.array([True, True, True, True, False])
    assert b35.matched_expect(strata, y, base).tolist() == pytest.approx([2 / 3, 2 / 3, 2 / 3, 0.0, 0.0])
    assert B.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert b35.part35(pd.Timestamp("2023-01-24 01:55", tz="UTC")) == "development"
    assert b35.part35(pd.Timestamp("2026-12-02 22:00", tz="UTC")) == "fresh"
