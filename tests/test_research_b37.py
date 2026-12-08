"""B37 (research/registrations/B37.json): Method E investigation and the independent recomputation of B36. Synthetic data:
the independent simulator agrees with b36.Sim row by row; the previous-day sweep has no look-ahead; the decomposition is an
exact identity; the independent statistics agree with B35's; a planted selection effect is found and noise is not; a
driftless walk yields no claim; the verification reproduces a synthetic B36 run item by item."""
import json

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b35, b36, b37
from quantum.research import harness as H


def _walk(days=140, drift=0.0, seed=13):
    rng = H.seeded_rng(seed)
    idx = pd.date_range("2020-03-16", periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    regime = np.where(((np.arange(n) // 288) // 3) % 2 == 0, 1.0, -1.0)
    steps = rng.normal(0, 2.0 / np.sqrt(m), (n, m)) + (drift * regime / m)[:, None]
    path = 3600 + np.cumsum(steps.ravel()).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(path.max(1), o), "low": np.minimum(path.min(1), o), "close": c}, index=idx)


@pytest.fixture
def split(monkeypatch):
    for mod in (b35, b36, b37):
        monkeypatch.setattr(mod, "VAL0", pd.Timestamp("2020-06-15", tz="UTC"))
        monkeypatch.setattr(mod, "OOS0", pd.Timestamp("2020-07-06", tz="UTC"))
        monkeypatch.setattr(mod, "FRESH0", pd.Timestamp("2020-07-30", tz="UTC"))
    for mod in (b35, b36, b37):
        monkeypatch.setattr(mod, "BOOT", 300)


def _grid(df):
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b37.STEP)
    return X, gi


def test_the_independent_simulator_equals_b36_on_every_row(split):
    X, gi = _grid(_walk(70))
    G = b36.features(X, gi, None, None)
    sw = b37.prevday_sweep(X, gi)
    sweep_any = np.where(sw != 0, sw, G["eqsweep"])
    assert np.array_equal(sweep_any, G["sweep_any"])
    for kw, kw36 in (({}, {}), ({"mult": 1.5}, {"mult": 1.5}), ({"spread_mult": 2.0}, {"spread_mult": 2.0}), ({"slip": 0.0}, {"slip_in": 0.0})):
        ind, s36 = b37.Ind(X, **kw), b36.Sim(X, **kw36)
        n_e = 0
        for a in range(len(gi)):
            i = int(gi[a])
            for d in (1, -1):
                s = X.c[i] / 3600.0
                tA, t36 = ind.trade_A(i, d, s), s36.trade(i, d, "A", G, a, b36.SL0, b36.TPS)
                assert [e[0] for e in tA["ex"]] == [e[0] for e in t36["ex"]]
                for k in range(3):
                    assert tA["R"][k] == pytest.approx(b36.per_signal_r(s36, t36, d, k), abs=1e-12)
                tE = ind.trade_E(i, d, s, bool(sweep_any[a] == d))
                e36 = s36.trade(i, d, "E", G, a, b36.SL0, (b36.TP0,))
                assert tE["filled"] == bool(e36.get("filled"))
                if tE["filled"]:
                    n_e += 1
                    assert tE["R"][0] == pytest.approx(b36.per_signal_r(s36, e36, d), abs=1e-12)
        assert n_e > 20


def test_the_previous_day_sweep_matches_b35_and_has_no_look_ahead(split):
    df = _walk(70)
    X, gi = _grid(df)
    G = b35.grid_features(X, gi, None, None)
    sw = b37.prevday_sweep(X, gi)
    assert np.array_equal(sw, G["sweep"]) and (sw != 0).sum() > 20
    cut = int(len(df) * 0.6)
    X2, _ = _grid(df.iloc[:cut])
    gi2 = gi[gi < cut - 2]
    assert np.array_equal(b37.prevday_sweep(X2, gi2), sw[:len(gi2)])


def test_the_decomposition_is_an_exact_identity_and_the_family_is_holm_adjusted(split):
    res = b37.analyse(_walk(140), None, log=lambda *_: None)
    for p in b37.SCORED:
        e = res["E"][p]["E2"]
        assert e["fill_term"]["mean"] + e["abstention_term"]["mean"] == pytest.approx(e["total"]["mean"], abs=1e-12)
        ps = [res["E"][p][k]["p_le_0"] for k in b37.FAMILY]
        assert [res["E"][p][k]["holm_p"] for k in b37.FAMILY] == pytest.approx(B.holm(ps))


def test_the_independent_statistics_agree_with_b35():
    rng = H.seeded_rng(5)
    p = rng.uniform(0.3, 0.8, 4000)
    y = (rng.uniform(0, 1, 4000) < p).astype(float)
    p[::7] = p[3]                                                            # ties
    assert b37.auc_ind(p, y) == pytest.approx(b35.auc(p, y), abs=1e-12)
    strata = rng.integers(0, 12, 4000)
    base = rng.uniform(0, 1, 4000) < 0.8
    assert np.allclose(b37.stratum_mean(strata, y, base), b35.matched_expect(strata, y, base))
    ps = list(rng.uniform(0, 0.2, 6))
    assert b37.holm_ind(ps) == pytest.approx(B.holm(ps))
    days = np.repeat(np.arange(400), 10)
    v = rng.normal(0.0, 1.0, 4000) + np.repeat(rng.normal(0, 0.5, 400), 10)  # day-clustered
    a, b = b37.boot(v, days, 1), b36._days_boot(v, days, 2)
    w = b["ci95"][1] - b["ci95"][0]
    assert abs(a["ci95"][0] - b["ci95"][0]) < 0.2 * w and abs(a["ci95"][1] - b["ci95"][1]) < 0.2 * w


def test_a_planted_selection_effect_is_found_and_noise_is_not():
    rng = H.seeded_rng(9)
    n = 20000
    days = np.repeat(np.arange(n // 20), 20)
    strata = rng.integers(0, 6, n)
    placed = rng.uniform(0, 1, n) < 0.1
    filled = placed & (rng.uniform(0, 1, n) < 0.8)
    dec = np.ones(n, bool)
    mm = np.ones(n, bool)
    for planted in (True, False):
        y = (rng.uniform(0, 1, n) < np.where(placed & planted, 0.75, 0.55)).astype(float)
        RA = np.where(y == 1, 0.75, -1.0) + rng.normal(0, 0.05, n)
        RE = np.where(filled, RA - 0.02, 0.0)
        out = b37.method_e_tests(RA, RE, y, dec, placed, filled, strata, days, mm, 1)
        found = out["E4a"]["holm_p"] < 0.05 and out["E4b"]["holm_p"] < 0.05
        assert found == planted


def test_a_driftless_walk_gives_no_claim(split):
    v = b37.analyse(_walk(140), None, log=lambda *_: None)["verdicts"]
    assert v["A_better_execution"] == "NOT DEMONSTRATED" and v["B_better_selection"] == "NOT DEMONSTRATED"
    assert v["D_positive_expectancy"] == "NO POSITIVE NET EXPECTANCY" and v["selective_framework"] == "NO SELECTIVE EDGE"


def test_the_verification_reproduces_a_synthetic_b36_run_item_by_item(split):
    df = _walk(140)
    J = json.loads(json.dumps(b36.analyse(df, None, log=lambda *_: None), default=float))
    M = b36.analyse(df, None, light=True, log=lambda *_: None, keep_masks=True)["masks"]
    res = b37.analyse(df, None, J, log=lambda *_: None, b36_masks=M)
    bad = [x for x in res["verification"] if x["verdict"] != "REPRODUCED"]
    assert len(res["verification"]) > 100 and not bad, bad[:3]


def test_a_fill_bar_that_also_touches_the_target_is_ambiguous_and_counted_as_the_stop():
    idx = pd.date_range("2024-03-05 08:00", periods=400, freq="5min", tz="UTC")          # London: spread $0.37
    c = np.full(400, 3600.0)
    X = B.build(pd.DataFrame({"open": c, "high": c + 0.1, "low": c - 0.1, "close": c}, index=idx))
    X.o, X.h, X.l, X.c = X.o.copy(), X.h.copy(), X.l.copy(), X.c.copy()
    X.h[11] = 3612.0                                 # the stop-entry fills on bar 11, whose bid also reaches TP 3610
    t = b37.Ind(X).trade_E(10, 1, 1.0, True)
    assert t["filled"] and t["bar"] == 11 and t["ex"][0][0] == "AMBIGUOUS" and t["R"][0] < -0.9
    G = {"atr": np.ones(400), "sweep_any": np.ones(1, int)}
    e36 = b36.Sim(X).trade(10, 1, "E", G, 0, b36.SL0, (b36.TP0,))
    assert e36["ex"][0][0] == "AMBIGUOUS"
