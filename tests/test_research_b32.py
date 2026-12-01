"""B32 research module: no look-ahead, fills, races, the structure check, matched random reproducibility and the seal.
Synthetic data only (the research history is not in the production checkout)."""
import numpy as np
import pandas as pd
import pytest

from quantum.research import b32
from quantum.research import harness as H


def synth(days=45, seed=3, start="2020-03-16"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n = len(idx)
    step = rng.standard_t(3, n) * 0.9 + np.where(rng.random(n) < 0.004, rng.normal(0, 8, n), 0.0)
    c = 1800 + np.cumsum(step)
    o = np.r_[c[0], c[:-1]] + rng.normal(0, 0.15, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.8, n))
    l = np.minimum(o, c) - np.abs(rng.normal(0, 0.8, n))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)


def key(z):
    return (z["fam"], z["i"], z["d"], round(z["X"], 9), round(z["lim"], 9), z["V"])


ARRAYS = ("ph_last", "pl_last", "pl_prev", "pl15", "ph15", "pl15_id", "ph15_id", "trend", "ema_sign", "atr1h", "rh24",
          "rl24", "PDH", "PDL", "PDC", "PWH", "PWL", "ASH", "ASL", "LOH", "LOL", "smean", "vol", "disp_up", "disp_dn",
          "cost", "kz", "news30", "news60", "tdate")


def test_no_lookahead_every_input_array():
    """Every per-bar input at bar i is identical whether the bars after a cut are missing or different. Cuts every 397
    bars cover every hour of the day (the Asian / London pools, the 15m and 1h completion boundaries)."""
    df = synth()
    full = b32.build(df)
    for cut in range(1200, len(df) - 50, 397):
        alt = df.copy()
        alt.iloc[cut:, :] = alt.iloc[cut:, :] * 1.01 + 5.0
        for other in (df.iloc[:cut].copy(), alt):
            Xo = b32.build(other)
            for nm in ARRAYS:
                a, b = np.asarray(full.f[nm][:cut], float), np.asarray(Xo.f[nm][:cut], float)
                assert np.array_equal(a, b, equal_nan=True), (nm, cut, int(np.nonzero(~((a == b) | (np.isnan(a) & np.isnan(b))))[0][0]))
            assert np.array_equal(full.atr5[:cut], Xo.atr5[:cut], equal_nan=True)


def test_no_lookahead_decisions_and_features():
    df = synth()
    full = b32.build(df)
    s_full = b32.detect(full, 0)
    assert len(s_full) > 20, "the synthetic path must produce setups for the test to mean anything"
    for cut in range(1500, len(df) - 50, 1100):
        tr = df.iloc[:cut].copy()
        alt = df.copy()
        alt.iloc[cut:, :] = alt.iloc[cut:, :] * 1.01 + 5.0          # a different future
        for other in (tr, alt):
            Xo = b32.build(other)
            so = [key(z) for z in b32.detect(Xo, 0) if z["i"] < cut - 1]
            sf = [key(z) for z in s_full if z["i"] < cut - 1]
            assert so == sf
            # features at the decision (E = the next open, inside the common past)
            for z in [z for z in s_full if z["i"] < cut - 2][:40]:
                E = full.o[z["i"] + 1]
                assert b32.features(full, z, E) == b32.features(Xo, z, E)


def mini(o, h, l, c):
    n = len(c)
    idx = pd.date_range("2024-01-02 10:00", periods=n, freq="5min", tz="UTC")
    X = b32.Ctx(idx, b32.ta.epoch_s(idx), np.array(o, float), np.array(h, float), np.array(l, float), np.array(c, float),
                np.full(n, 1.0), np.full(n, 1.0))
    X.f.update(cost=np.full(n, 0.77), news30=np.zeros(n, bool), tdate=np.zeros(n, np.int64))
    return X


def test_race_rules():
    # BUY at 100, stop 87, target 110
    X = mini([100, 101, 105], [100, 103, 111], [100, 99, 104], [100, 102, 110])
    assert b32.race(X, 1, 1, 1, 100.0, 13.0, 10.0)[0] == "WIN"
    X = mini([100, 101, 95], [100, 103, 111], [100, 99, 86], [100, 102, 100])        # both on bar 2
    assert b32.race(X, 1, 1, 1, 100.0, 13.0, 10.0)[0] == "AMBIGUOUS"
    X = mini([100, 101, 80], [100, 103, 90], [100, 99, 79], [100, 102, 85])          # gaps through the stop
    out, _j, px = b32.race(X, 1, 1, 1, 100.0, 13.0, 10.0)
    assert out == "LOSS" and px == 80
    X = mini([100, 101, 112], [100, 103, 114], [100, 99, 111], [100, 102, 113])      # opens beyond the target
    out, _j, px = b32.race(X, 1, 1, 1, 100.0, 13.0, 10.0)
    assert out == "WIN" and px == 112
    # a limit fill bar: its stop counts, its target does not
    X = mini([100, 100, 100], [100, 111, 100.5], [100, 86, 99.5], [100, 100, 100])
    assert b32.race(X, 1, 2, 1, 100.0, 13.0, 10.0)[0] == "LOSS"
    X = mini([100, 100, 100], [100, 111, 100.5], [100, 99, 99.5], [100, 100, 100])
    assert b32.race(X, 1, 2, 1, 100.0, 13.0, 10.0)[0] == "TIMEOUT"


def test_limit_fill_and_structure_check():
    X = mini([100, 100, 99.5, 99.0], [100, 100.5, 100, 99.5], [100, 99.95, 99.85, 98.5], [100, 100, 99.6, 99.2])
    # BUY limit 99.95: bar 1 low 99.95 is a touch, not a trade-through; bar 2 low 99.85 trades through
    k, E, kt0 = b32.fill(X, 0, 1, "L", 99.95, 6, 13.0)
    assert k == 2 and E == 99.5 and kt0 == 3                   # opened below the limit: filled at the open
    assert b32.fill(X, 0, 1, "L", 90.0, 6, 13.0) is None        # never reached
    Xc = mini([100, 80, 80], [100, 81, 81], [100, 79, 79], [100, 80, 80])
    assert b32.fill(Xc, 0, 1, "L", 99.0, 6, 13.0) is None       # opens beyond the stop: cancelled
    Xs = mini([100] * 5, [100.5] * 5, [99.5] * 5, [100] * 5)
    assert b32.execute(Xs, 0, 1, "M", 0.0, 6, 87.9)["status"] == "STRUCTURE"     # 100 - 87.9 > 12
    assert b32.execute(Xs, 0, 1, "M", 0.0, 6, 88.1)["status"] == "FILLED"


def test_random_control_reproducible():
    df = synth(days=60)
    X = b32.build(df)
    C = b32.candidates(X, 500)
    z = {"i": 3000, "d": 1, "mode": "L", "lim": X.c[3000] - 1.0, "V": 6}
    a, b = b32.random_for(X, C, z, 7), b32.random_for(X, C, z, 7)
    assert a == b
    assert b32.random_for(X, C, {**z, "mode": "M"}, 7)["n"] >= 1


def test_seal_and_logit():
    H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), "validation", "B32")
    with pytest.raises(H.SealedPartition):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), "holdout", "B32-NOT-REGISTERED")
    rng = np.random.default_rng(1)
    Xm = rng.normal(size=(2000, 2))
    y = (rng.random(2000) < 1 / (1 + np.exp(-(0.3 + 1.2 * Xm[:, 0])))).astype(float)
    w = b32.logit_fit(Xm, y, lam=1.0)
    assert 0.9 < w[1] < 1.5 and abs(w[2]) < 0.2
