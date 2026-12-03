"""BASE-RATES research module (research/registrations/BASE-RATES.json): on a driftless walk the measured race to each
target before the $13 stop reproduces the no-edge rate S / (T + S); partitions add up to the pooled row; a bar touching
both levels counts as the stop. Synthetic data only."""
import numpy as np
import pandas as pd

from quantum.research import b32, base_rates
from tests.test_research_b32 import mini


def test_driftless_walk_reproduces_the_geometric_rate_and_partitions_add_up():
    rng = np.random.default_rng(13)
    idx = pd.date_range("2020-03-16", periods=110 * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 20
    path = 3600 + np.cumsum(rng.normal(0, 3.0 / np.sqrt(m), n * m)).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(path.max(axis=1), o), "low": np.minimum(path.min(axis=1), o), "close": c}, index=idx)
    X = b32.build(df)
    rows = base_rates.measure(X, 2000)
    assert set(rows) == {"10", "13", "15", "20"}
    for k, r in rows.items():
        T = float(k)
        pooled = r["pooled"]
        assert abs(pooled["rate"] - 13.0 / (13.0 + T)) < 0.04, (k, pooled["rate"])
        assert pooled["decided"] == pooled["wins"] + pooled["losses"] and pooled["entries"] == pooled["decided"] + pooled["timeouts"]
        assert sum(p["decided"] for p in r["partitions"].values()) == pooled["decided"]
        assert r["geometric"] == 13.0 / (13.0 + T)


def test_a_bar_touching_both_levels_counts_as_the_stop():
    c = np.array([100.0] * 10)
    h, lo = c + 0.1, c - 0.1
    h[6], lo[6] = 120.0, 80.0                                  # bar 6 spans the stop (87) and every target
    X = mini(c, h, lo, c)
    out, _j, _px = b32.race(X, 5, 5, 1, 100.0, 13.0, 10.0)
    assert out in ("LOSS", "AMBIGUOUS")
