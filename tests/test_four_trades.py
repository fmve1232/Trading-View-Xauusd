"""audit/tools/four_trades_forensic.py: no look-ahead in the state at entry, the race conventions, entry de-duplication.

Synthetic data only (no network, no repository data): the forensic tool's features at a 15-minute close must be the
same whether the later bars exist or not.
"""
import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import four_trades_forensic as FT  # noqa: E402


def _walk(idx, start, scale, seed):
    rng = np.random.default_rng(seed)
    c = start + np.cumsum(rng.normal(0, scale, len(idx)))
    o = np.r_[c[0], c[:-1]] + rng.normal(0, scale / 5, len(idx))
    h = np.maximum(o, c) + np.abs(rng.normal(0, scale / 2, len(idx)))
    lo = np.minimum(o, c) - np.abs(rng.normal(0, scale / 2, len(idx)))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c,
                         "volume": rng.integers(50, 500, len(idx)).astype(float)}, index=idx)


def _market(cut=None):
    """Five weeks of weekday 5m bars; the macro series as the store has them. With cut: only bars CLOSED by then."""
    idx = pd.date_range("2026-10-05 00:00", "2026-11-06 20:55", freq="5min", tz="UTC")
    idx = idx[(idx.dayofweek < 5) & ~((idx.hour == 21))]
    m5 = _walk(idx, 3700.0, 1.2, 1)
    gc = _walk(idx, 3725.0, 1.2, 2)
    si = _walk(idx, 44.0, 0.02, 3)
    eur = _walk(idx, 1.08, 0.0003, 4)
    spx = _walk(idx[(idx.hour >= 14) & (idx.hour < 21)], 7000.0, 2.0, 5)
    h60 = pd.date_range("2026-10-05 00:00", "2026-11-06 20:00", freq="60min", tz="UTC")
    h60 = h60[h60.dayofweek < 5]
    dxy = _walk(h60, 104.0, 0.05, 6)
    tnx = _walk(h60[(h60.hour >= 13) & (h60.hour < 20)] + pd.Timedelta(minutes=20), 4.9, 0.01, 7)

    def closed(df, mins):
        return df if cut is None else df[df.index + pd.Timedelta(minutes=mins) <= cut]

    x15 = m5.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    m5c = closed(m5, 5)
    D = {"b": FT.frame15(closed(x15, 15)), "m5": m5c[["open", "high", "low", "close"]]}
    for key, df, mins in (("gc", gc, 5), ("si", si, 5), ("eur", eur, 5), ("spx", spx, 5), ("dxy", dxy, 60),
                          ("tnx", tnx, 60)):
        D[key] = (closed(df, mins), mins)
    return D


def _same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    if a is None or b is None:
        return a is None and b is None
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))


@pytest.mark.parametrize("t_dec", ["2026-10-29 08:00", "2026-11-02 13:30", "2026-11-04 23:45", "2026-10-21 15:15"])
def test_state_at_entry_reads_no_later_bar(t_dec):
    full = _market()
    A_full = FT.state_arrays(full)
    t_dec = pd.Timestamp(t_dec, tz="UTC")
    i_full = int(full["b"].index.get_loc(t_dec - pd.Timedelta(minutes=15)))
    cut = _market(cut=t_dec)
    A_cut = FT.state_arrays(cut)
    i_cut = len(cut["b"]) - 1
    assert cut["b"].index[i_cut] == full["b"].index[i_full]
    for d in (1, -1):
        lvl = float(full["b"]["h"].iat[i_full - 3])
        for kw in ({}, {"level": lvl, "side": 1, "kind": "sweep"}, {"level": lvl, "side": 1, "kind": "break"}):
            fa = FT.features(A_full, full, i_full, d, **kw)
            fc = FT.features(A_cut, cut, i_cut, d, **kw)
            assert fa.keys() == fc.keys()
            bad = {k: (fa[k], fc[k]) for k in fa if not _same(fa[k], fc[k])}
            assert not bad, bad


def _bars(rows, t0="2026-10-05 08:00"):
    idx = pd.date_range(t0, periods=len(rows), freq="5min", tz="UTC")
    return FT.Bars5(pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx))


def test_race_entry_targets_and_tie_counts_as_stop():
    A = _bars([(100, 101, 99, 100), (100, 111, 99, 110), (110, 121, 100, 120)])
    r = FT.race(A, A.t[0], 1)
    assert r["entry"] == 100 and r["res"][10.0] == "W" and r["min"][10.0] == 10 and r["res"][20.0] == "W"
    # +$10 and the stop inside the same bar: the stop
    A = _bars([(100, 101, 99, 100), (100, 111, 86, 100)])
    r = FT.race(A, A.t[0], 1)
    assert r["res"][10.0] == "L" and r["tie"][10.0]
    # SELL mirror, and a signal with no bar within 10 minutes is not raced
    A = _bars([(100, 101, 99, 100), (100, 101, 89, 90)])
    assert FT.race(A, A.t[0], -1)["res"][10.0] == "W"
    assert FT.race(A, A.t[0] - pd.Timedelta(minutes=30), 1) is None


def test_two_labels_on_one_bar_are_one_entry():
    t = pd.Timestamp("2026-10-05 08:00", tz="UTC")
    ev = [{"t_bar": t, "d": 1, "kind": "break", "type": "PDH"}, {"t_bar": t, "d": 1, "kind": "break", "type": "ASH"},
          {"t_bar": t, "d": -1, "kind": "sweep", "type": "CDH"}]
    u = FT.unique_entries(ev)
    assert len(u) == 2 and u[0]["labels"] == ["break PDH", "break ASH"]


def test_net_cost_signs_and_sizing():
    A = _bars([(3700, 3701, 3699, 3700), (3700, 3721, 3699, 3720)])
    r = FT.race(A, A.t[0], 1)
    win = FT.net_per_oz(r, 1, 20.0, 9)
    assert 19.0 < win < 20.0                       # +20 less spread, commission and entry slippage
    A = _bars([(3700, 3701, 3699, 3700), (3700, 3701, 3680, 3690)])
    r = FT.race(A, A.t[0], 1)
    loss = FT.net_per_oz(r, 1, 20.0, 9)
    assert -14.5 < loss < -13.0
    lots = FT.lots_for(3700.0)
    assert 100 * lots * (13.0 + FT.BR.COMM * 3700 + FT.BR.STOP_SLIP) <= 650.0
