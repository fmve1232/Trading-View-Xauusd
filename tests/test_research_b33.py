"""B33 research module (research/registrations/B33.json): no look-ahead in the structural stop, the fill and the size;
the stop rule and its range gate; $650 sizing including the modelled cost; the frontier reproduces S / (T + S) on a
driftless walk; the matched random is seeded; the integrity scan finds planted faults. Synthetic data only."""
import math

import numpy as np
import pandas as pd

from quantum.research import b32, b33
from quantum.research import harness as H
from tests.test_research_b32 import mini, synth


def test_sizing_keeps_the_loss_with_cost_within_650():
    # $13 stop + $0.97 modelled round trip: 650 / 1397 = 0.465 -> 0.46 lot, loss 46 x 13.97 = $642.62
    assert b33.size(13.0, 0.97) == 0.46 and 46 * 13.97 <= 650.0 < 48 * 13.97
    for sl in (3.0, 5.5, 9.79, 13.0, 21.4, 30.0):
        for c in (0.26, 0.77, 0.97, 2.4):
            lots = b33.size(sl, c)
            assert lots * 100 * (sl + c) <= 650.0 + 1e-9 < (lots + 0.01) * 100 * (sl + c)
    assert b33.size(0.0, 0.0) == 0.0


def test_the_stop_sits_beyond_the_invalidation_and_the_range_gate_applies():
    n = 60
    c = np.full(n, 100.0)
    X = mini(c, c + 0.2, c - 0.2, c)
    X.s[:] = 1.0
    # BUY, invalidation 96: stop level 95.5; next open 100 -> stop distance 4.5 (inside 3 .. 30)
    ex = b33.execute33(X, 10, 1, "M", 0.0, 0, 96.0)
    assert ex["status"] == "FILLED" and math.isclose(ex["sl_d"], 4.5) and math.isclose(ex["E"], 100.0)
    assert ex["lots"] == b33.size(4.5, b32.trade_cost(X, ex["k"], ex["k"], "LOSS"))
    assert b33.execute33(X, 10, 1, "M", 0.0, 0, 98.0)["status"] == "STOP RANGE"       # 2.5 < 3
    assert b33.execute33(X, 10, 1, "M", 0.0, 0, 60.0)["status"] == "STOP RANGE"       # 40.5 > 30
    ex = b33.execute33(X, 10, -1, "M", 0.0, 0, 104.0)                                   # SELL: level 104.5
    assert ex["status"] == "FILLED" and math.isclose(ex["sl_d"], 4.5)


def test_a_target_is_counted_only_when_price_reaches_it_and_a_shared_bar_is_a_loss():
    c = np.array([100.0] * 12 + [100.0, 104.0, 108.0, 108.0])
    o = np.r_[c[0], c[:-1]]                                       # each bar opens at the previous close
    h, lo = np.maximum(o, c) + 0.2, np.minimum(o, c) - 0.2
    h[14] = 110.5                                                 # the target (110) is traded through inside bar 14
    X = mini(o, h, lo, c)
    ex = b33.execute33(X, 10, 1, "M", 0.0, 0, 95.0)            # stop 94.5, target 110
    assert ex["out"] == "WIN" and ex["j"] == 14 and math.isclose(ex["g"], 10.0) and ex["R"] < (10 / 5.5)   # net of costs
    lo2 = lo.copy()
    lo2[14] = 90.0                                               # the target bar also touches the stop
    ex = b33.execute33(mini(o, h, lo2, c), 10, 1, "M", 0.0, 0, 95.0)
    assert ex["out"] in ("AMBIGUOUS", "LOSS") and ex["usd"] < 0


def test_no_lookahead_stop_fill_and_size():
    df = synth(days=30)
    full = b32.build(df)
    setups = [z for z in b32.detect(full, 0)][:60]
    assert len(setups) > 10
    for z in setups:
        cut = z["i"] + 2                                          # the market fill is bar i + 1
        if cut >= len(df) - 5:
            continue
        alt = df.copy()
        alt.iloc[cut:, :] = alt.iloc[cut:, :] * 1.02 + 7.0       # a different future
        Xo = b32.build(alt)
        a = b33.execute33(full, z["i"], z["d"], "M", z["lim"], z["V"], z["X"])
        b = b33.execute33(Xo, z["i"], z["d"], "M", z["lim"], z["V"], z["X"])
        if a is None or a["status"] != "FILLED":
            assert (b is None) == (a is None) and (b is None or b["status"] == a["status"])
            continue
        assert (a["k"], a["E"], a["sl_d"], a["lots"]) == (b["k"], b["E"], b["sl_d"], b["lots"])


def test_frontier_reproduces_the_geometric_baseline_on_a_driftless_walk():
    rng = np.random.default_rng(7)
    idx = pd.date_range("2020-03-16", periods=120 * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 20                                          # 20 sub-steps per bar: the bar's true high / low
    path = 3600 + np.cumsum(rng.normal(0, 3.0 / np.sqrt(m), n * m)).reshape(n, m)   # volatile: 24 h timeouts are rare
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(path.max(axis=1), o), "low": np.minimum(path.min(axis=1), o), "close": c},
                      index=idx)
    X = b32.build(df)
    rows = b33.frontier(X, 2000)["rows"]
    for S in (5.0, 13.0, 30.0):
        r = [x for x in rows if x["stop"] == S]
        dec = sum(x["decided"] for x in r)
        win = sum(x["tp_first"] * x["decided"] for x in r)
        assert sum(x["timeouts"] for x in r) < 0.02 * sum(x["entries"] for x in r)
        assert abs(win / dec - S / (10 + S)) < 0.03, (S, win / dec)
        assert all(x["break_even"] > x["baseline"] for x in r)        # costs move break-even above the baseline
        assert all(abs(x["net_usd_oz"] - (x["gross_usd_oz"] - x["cost_usd_oz"])) < 1e-9 and x["cost_usd_oz"] > 0.5 for x in r)


def test_matched_random_is_seeded_and_uses_the_trades_own_stop():
    df = synth(days=40)
    X = b32.build(df)
    C = b33.candidates33(X, 2000)
    z = [s for s in b32.detect(X, 2000)][0]
    ex = b33.execute33(X, z["i"], z["d"], "M", z["lim"], z["V"], z["X"])
    if ex is None or ex["status"] != "FILLED":
        ex = {"sl_d": 8.0 * X.s[z["i"]], "s": float(X.s[z["i"]])}
    tr = {**z, "mode": "M", "part": b33.part33(X.idx[z["i"]]), **{k: ex[k] for k in ("sl_d", "s")}}
    a, b = b33.random33(X, C, tr, 5), b33.random33(X, C, tr, 5)
    assert a == b and a["n"] > 0
    wide = b33.random33(X, C, {**tr, "sl_d": tr["sl_d"] * 3}, 5)
    assert wide["hit"] > a["hit"]                                 # the stop distance is the trade's own: a wider one wins more often


def test_integrity_scan_finds_planted_faults():
    idx = pd.date_range("2024-01-02 10:00", periods=400, freq="5min", tz="UTC")
    c = 2000 + np.cumsum(np.full(400, 0.1))
    df = pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c}, index=idx)
    df = pd.concat([df, df.iloc[[5]]])                            # a duplicate
    df.iloc[10, df.columns.get_loc("low")] = df.iloc[10]["high"] + 1    # low above high
    df = df.drop(df.index[200:210])                               # a 55-minute hole in trading hours
    df.iloc[300, df.columns.get_loc("high")] += 60.0              # a spike
    clean, rep = b33.integrity(df)
    assert rep["duplicates"] == 1 and rep["ohlc_inconsistent_dropped"] == 1
    assert rep["gaps_over_15min_in_trading_hours"] == 1 and rep["bars_range_over_15_atr"] >= 1
    assert len(clean) == 400 - 10 - 1 and clean.index.is_monotonic_increasing


def test_partitions_and_the_seal():
    assert b33.part33(pd.Timestamp("2026-11-20", tz="UTC")) == "fresh"
    assert b33.part33(pd.Timestamp("2025-03-01", tz="UTC")) == "holdout"
    assert b33.part33(pd.Timestamp("2026-03-01", tz="UTC")) == "recent"
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, "B33")      # approved: no raise


def test_market_closed_bars_are_dropped_by_productions_rule():
    # amendment 1: the weekly closure, Sunday 17:00-18:00 and the daily 17:00-18:00 New York break are not executable
    idx = pd.date_range("2024-01-05 20:00", "2024-01-08 01:00", freq="5min", tz="UTC")       # Fri 15:00 NY .. Sun 20:00 NY
    c = np.full(len(idx), 2000.0)
    df = pd.DataFrame({"open": c, "high": c + 0.1, "low": c - 0.1, "close": c}, index=idx)
    rep = {}
    kept = b33.tradable(df, rep)
    ny = kept.index.tz_convert("America/New_York")
    assert rep["market_closed_dropped"] > 0 and rep["kept_tradable"] == len(kept)
    assert not ((ny.dayofweek == 5) | ((ny.dayofweek == 4) & (ny.hour >= 17)) | ((ny.dayofweek == 6) & (ny.hour < 18))).any()
    assert ((ny.dayofweek == 4) & (ny.hour < 17)).any() and ((ny.dayofweek == 6) & (ny.hour >= 18)).any()


def test_the_fixed_stop_variant_is_b32s_geometry_with_its_structure_check():
    n = 60
    c = np.full(n, 100.0)
    X = mini(c, c + 0.2, c - 0.2, c)
    ex = b33.execute33(X, 10, 1, "M", 0.0, 0, 95.0, fixed=True)                 # invalidation 5 below: inside 12
    assert ex["status"] == "FILLED" and math.isclose(ex["sl_d"], 13.0)
    assert ex["lots"] == b33.size(13.0, b32.trade_cost(X, ex["k"], ex["k"], "LOSS"))
    assert b33.execute33(X, 10, 1, "M", 0.0, 0, 87.0, fixed=True)["status"] == "STRUCTURE"   # 13 > 12
