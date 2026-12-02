"""B34 research module (research/registrations/B34.json): no look-ahead in the mechanisms, the outcome table equals
b32.race, the matched random pool holds only same-timeframe decision bars of the same partition and tercile on other
days within +-60 New York minutes, one position at a time, sizing within $650 with cost, the 15m confirmation enters only
after its 15m bar has closed, the Time Machine pool holds only earlier trading days and reproduces S / (T + S) on a
driftless walk, the filters, the verdict rule and the Brier / reliability arithmetic. Synthetic data only."""
import math

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32, b34
from tests.test_research_b32 import synth


def _ctx(days=40, seed=3):
    return b32.build(synth(days=days, seed=seed))


def test_mechanisms_have_no_lookahead():
    df = synth(days=40)
    X = b32.build(df)
    cut = int(len(df) * 0.6)
    alt = df.copy()
    alt.iloc[cut:, :] = alt.iloc[cut:, :] * 1.02 + 7.0           # a different future
    Xa = b32.build(alt)
    total = 0
    for tf, sec in b34.TFS:
        S, Sa = b34.detect34(X, b34.tf_bars(X, sec), sec), b34.detect34(Xa, b34.tf_bars(Xa, sec), sec)
        for mech in b34.MECHS:
            a = [(i, d) for i, d in zip(*S[mech]) if i < cut]        # a decision at bar cut-1 reads bars <= cut-1 only
            b = [(i, d) for i, d in zip(*Sa[mech]) if i < cut]
            assert a == b, (tf, mech)
            total += len(a)
    assert total > 200
    TR, TRa = b34.trends(X), b34.trends(Xa)
    for k in TR:
        assert np.array_equal(TR[k][: cut - 1], TRa[k][: cut - 1]), k


def test_outcome_table_equals_b32_race_and_sizing_keeps_650():
    X = _ctx(days=12)
    start = 300
    OT = b34.outcome_table(X, start)
    n = len(X.c)
    for i in range(start, n - 2, 97):
        for d in (1, -1):
            k = i + 1
            out, j, px = b32.race(X, k, k, d, X.o[k], 13 * X.s[i], 10 * X.s[i])
            code = {"WIN": b34.WIN, "TIMEOUT": b34.TMO}.get(out, b34.LOSS)
            assert OT[d]["out"][i] == code and OT[d]["exit"][i] == j
            cst = b32.trade_cost(X, k, j, out)
            assert math.isclose(OT[d]["R"][i], (d * (px - X.o[k]) - cst) / (13 * X.s[i]))
            lots = OT[d]["lots"][i]
            worst = (13 * X.s[i] + b32.trade_cost(X, k, k, "LOSS")) * 100
            assert lots * worst <= 650.0 + 1e-9 < (lots + 0.01) * worst
            assert OT[d]["mfe"][i] >= 0 and OT[d]["mae"][i] >= 0
    assert (OT[1]["out"][:start] == -1).all()


def test_matched_random_pool_is_same_timeframe_partition_tercile_other_day():
    X = _ctx(days=30)
    OT = b34.outcome_table(X, 300)
    for sec in (300, 900, 3600):
        P = b34.Pool(X, OT, 300, sec)
        for i in range(400, len(X.c) - 300, 211):
            pick = P.draw(i, i)
            assert len(pick) > 0
            p, tc = P.terc(i)
            for j in pick:
                assert sec == 300 or (X.t[j] + 300) % sec == 0
                assert P.terc(int(j)) == (p, tc)
                dm = abs(int(X.f["nymin"][j]) - int(X.f["nymin"][i]))
                assert min(dm, 1440 - dm) <= 60
                assert X.f["tdate"][j] != X.f["tdate"][i]
            assert np.array_equal(pick, P.draw(i, i))              # seeded
        r = P.rate(500, 1, 7)
        assert r["n"] > 0 and (r["hit"] is None or 0.0 <= r["hit"] <= 1.0)


def test_one_position_at_a_time():
    X = _ctx(days=12)
    OT = b34.outcome_table(X, 300)
    ii = np.arange(300, len(X.c) - 2)
    dd = np.where(ii % 2 == 0, 1, -1)
    pairs = b34.take(ii, dd, OT, 300, len(X.c))
    assert len(pairs) > 5
    for (i0, d0), (i1, _) in zip(pairs, pairs[1:]):
        assert i1 > OT[d0]["exit"][i0]


def test_15m_confirmation_waits_for_the_15m_close():
    X = _ctx(days=10)
    m15 = b32.htf(X.t, X.o, X.h, X.l, X.c, 900)
    seen = 0
    for i in range(50, len(X.c) - 5):
        for d in (1, -1):
            j = b34.confirm15(X, m15, i, d)
            if j is None:
                continue
            seen += 1
            assert j >= i and j - i <= 2 and (X.t[j] + 300) % 900 == 0
            g = int(np.searchsorted(m15["end"], X.t[i] + 300))
            assert d * (m15["c"][g] - m15["o"][g]) > 0 and m15["last5"][g] == j
    assert seen > 100


def test_filters_m_and_o():
    X = _ctx(days=40)
    TR = b34.trends(X)
    n = len(X.c)
    ii = np.arange(1000, n - 2)
    for d in (1, -1):
        dd = np.full(len(ii), d)
        km = b34.keep(ii, dd, "M", TR, X)
        assert np.array_equal(km, (TR["1h"][ii] == d) & (TR["4h"][ii] == d) & (TR["D"][ii] == d))
        ko = b34.keep(ii, dd, "O", TR, X)
        assert np.array_equal(ko, ~X.f["news30"][ii + 1])
        assert np.array_equal(b34.keep(ii, dd, "MO", TR, X), km & ko)


def test_time_machine_pool_uses_only_earlier_trading_days():
    df = synth(days=110)
    X = b32.build(df)
    TMX = b34.tm_matrix(X)
    days = TMX["days"]
    i = int(np.nonzero(TMX["di"] == 70)[0][10])
    p0 = b34.tm_prob(TMX, i, 1, X.o[i + 1], X.s[i], 5)
    alt = df.copy()
    first_of_day = int(np.nonzero(TMX["di"] == 70)[0][0])
    alt.iloc[first_of_day:, :] = alt.iloc[first_of_day:, :] * 1.03 + 9.0      # the entry's day and after are changed
    Xa = b32.build(alt)
    TMa = b34.tm_matrix(Xa)
    assert np.array_equal(TMa["days"], days)
    pa = b34.tm_prob(TMa, i, 1, X.o[i + 1], X.s[i], 5)
    assert p0 is not None and p0 == pa
    assert b34.tm_prob(TMX, int(np.nonzero(TMX["di"] == 10)[0][0]), 1, 100.0, 1.0, 1) is None   # fewer than 60 days


def test_time_machine_reproduces_the_geometric_rate_on_a_driftless_walk():
    rng = np.random.default_rng(11)
    idx = pd.date_range("2021-01-04", periods=95 * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    path = 3600 + np.cumsum(rng.normal(0, 2.5 / np.sqrt(m), n * m)).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(path.max(axis=1), o), "low": np.minimum(path.min(axis=1), o), "close": c}, index=idx)
    X = b32.build(df)
    TMX = b34.tm_matrix(X)
    ps = []
    for k, i in enumerate(range(int(np.nonzero(TMX["di"] == 62)[0][0]), len(X.c) - 300, 997)):
        for d in (1, -1):
            p = b34.tm_prob(TMX, i, d, X.o[i + 1], X.s[i], k * 2 + (d > 0))
            if p is not None:
                ps.append(p)
    assert len(ps) >= 10
    assert abs(float(np.mean(ps)) - b34.GEOM) < 0.05, np.mean(ps)


def test_verdict_separates_statistical_from_economic():
    good = {"development": {"tp_first": 0.6, "random_rate": 0.55, "net_r": {"mean": 0.05}},
            "validation": {"decided": 100, "minus_random": {"mean": 0.05, "p_le_0": 0.01}},
            "oos": {"decided": 200, "holm_p": 0.01, "minus_random": {"mean": 0.05}, "net_r": {"ci95": [0.01, 0.2]}}}
    assert b34.verdict(good) == "SUPPORTED"
    poor = {**good, "oos": {**good["oos"], "net_r": {"ci95": [-0.05, 0.1]}}}
    assert b34.verdict(poor) == "NOT ECONOMICALLY MEANINGFUL"
    few = {**good, "oos": {**good["oos"], "decided": 20}}
    assert b34.verdict(few) == "INSUFFICIENT"
    assert b34.verdict({**good, "oos": {**good["oos"], "holm_p": 0.2}}) == "NOT SUPPORTED"


def test_brier_skill_and_reliability_arithmetic():
    y = np.array([1, 0, 1, 1, 0, 1, 0, 0, 1, 1] * 20, float)
    days = np.repeat(np.arange(20), 10)
    perfect = b34.brier_block(y, y.copy(), np.full(len(y), b34.GEOM), days, 1)
    assert perfect["brier"] == 0.0 and perfect["skill"] == 1.0
    same = b34.brier_block(y, np.full(len(y), b34.GEOM), np.full(len(y), b34.GEOM), days, 1)
    assert abs(same["skill"]) < 1e-12
    rel = b34.reliability(y, np.full(len(y), 0.55))
    assert len(rel["rows"]) == 1 and rel["rows"][0]["n"] == len(y)
    assert math.isclose(rel["ece"], abs(0.55 - y.mean()))


def test_calibration_slope_needs_sklearn():
    pytest.importorskip("sklearn")
    rng = np.random.default_rng(2)
    p = rng.uniform(0.2, 0.8, 4000)
    y = (rng.uniform(0, 1, 4000) < p).astype(float)
    cs = b34.calib_slope(y, p)
    assert 0.8 < cs["slope"] < 1.2 and abs(cs["intercept"]) < 0.15


def test_signals_equal_on_truncated_history_at_many_cuts():
    """Signals before a cut are the same whether or not later bars exist (pivots only once confirmed)."""
    df = synth(days=30, seed=5)
    X = b32.build(df)
    full = {tf: b34.detect34(X, b34.tf_bars(X, sec), sec) for tf, sec in b34.TFS[:3]}
    checked = 0
    for cut in range(2500, len(df) - 50, 211):
        Xc = b32.build(df.iloc[:cut])
        for tf, sec in b34.TFS[:3]:
            Sc = b34.detect34(Xc, b34.tf_bars(Xc, sec), sec)
            for mech in ("A", "B", "C", "D", "E", "F"):
                # up to the last bar of the truncated history; a higher-timeframe bar only once it is complete there
                ok = lambda i: cut - 60 <= i < cut and (sec == 300 or (X.t[i] + 300) % sec == 0)
                a = [(i, d) for i, d in zip(*full[tf][mech]) if ok(i)]
                b = [(i, d) for i, d in zip(*Sc[mech]) if ok(i)]
                assert a == b, (cut, tf, mech)
                checked += len(a)
    assert checked > 20


def test_daily_trend_uses_only_previous_trading_days():
    X = _ctx(days=330)                                         # > 200 trading days: EMA200 of daily closes exists
    TR = b34.trends(X)
    td = X.f["tdate"]
    days = np.unique(td)
    dc = np.array([X.c[td == d][-1] for d in days])
    sg = np.sign(b32.ta.ema(dc, 50) - b32.ta.ema(dc, 200))
    for i in range(0, len(X.c), 173):
        k = int(np.searchsorted(days, td[i]))
        exp = 0.0 if k == 0 or np.isnan(sg[k - 1]) else sg[k - 1]
        assert TR["D"][i] == exp
    assert (TR["D"] != 0).mean() > 0.2


def test_time_machine_counts_a_bar_touching_both_levels_as_the_stop():
    M = np.zeros((70, b34.TM_SLOTS, 4))
    M[..., 0], M[..., 1], M[..., 2], M[..., 3] = 1.0, 1.01, 0.99, 1.0     # every bar spans +-$36 at 3600
    TMX = {"M": M, "di": np.array([65]), "slot": np.array([3])}
    assert b34.tm_prob(TMX, 0, 1, 3600.0, 1.0, 1) == 0.0
    assert b34.tm_prob(TMX, 0, -1, 3600.0, 1.0, 2) == 0.0
    M2 = M.copy()
    M2[..., 1], M2[..., 2] = 1.004, 0.9995                               # +$14.4 / -$1.8: the target only
    assert b34.tm_prob({**TMX, "M": M2}, 0, 1, 3600.0, 1.0, 3) == 1.0


def test_swing_levels_and_indicators_use_only_bars_up_to_each_bar():
    df = synth(days=30, seed=6)
    X = b32.build(df)
    checked = 0
    for tf, sec in b34.TFS[:4]:
        mf = b34.tf_bars(X, sec)
        for cut in range(3000, len(df) - 50, 977):
            Xc = b32.build(df.iloc[:cut])
            mc = b34.tf_bars(Xc, sec)
            done = int(np.searchsorted(mc["end"], Xc.t[cut - 1] + 300, side="right"))    # tf bars complete at the cut
            for k in ("sh1", "sh0", "sl1", "sl0", "e20", "e200", "atr", "atr100"):
                a, b = mf[k][:done], mc[k][:done]
                assert np.array_equal(np.isnan(a), np.isnan(b)) and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)]), (tf, cut, k)
            for k in ("up", "dn"):
                assert np.array_equal(mf[k][:done], mc[k][:done]), (tf, cut, k)
            checked += done
    assert checked > 1000
