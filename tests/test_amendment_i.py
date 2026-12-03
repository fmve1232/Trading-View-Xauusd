"""Amendment I (audit/PREREGISTRATION.md, 2026-12-03).

I1 (D-19) an intraday macro series counts only while the bar whose close it reads ended within two of the series' own
   bars before the chart bar closes; a daily series keeps the 5-day limit;
I2 the FRED 2-year yield is read as close[1], as every other series: no look-ahead in the 2s10s display;
I3 (D-20) the engine's cost inputs are the operator's broker figures: spread 0.37, commission $6 per lot, slippage 0.20.

Synthetic data only; the expected values are worked out from the timestamps by hand, not with the module's helpers."""
import dataclasses

import numpy as np
import pandas as pd
import pytest

from quantum import features, ta
from quantum.config import DEFAULT, ENGINE_VERSION
from quantum.data.market import align, load_synthetic

M15 = pd.Timedelta(minutes=15)


def test_i3_the_registered_cost_inputs_and_version():
    assert ENGINE_VERSION == "Q7.2-web.11"
    assert (DEFAULT.spread_cost, DEFAULT.commission_l, DEFAULT.slippage_pts, DEFAULT.point_value) == (0.37, 6.0, 0.2, 100.0)
    assert 100 * 3750.0 * 0.0016 / 100 == pytest.approx(DEFAULT.commission_l)   # 0.0016% of 100 oz at $3,750, once


def test_i3_the_session_spread_is_the_broker_quote_in_session_and_the_floor_outside():
    F = features.compute(load_synthetic("15m", bars=1500, seed=3), DEFAULT)
    sp = np.round(F["sess_spread"], 6)
    assert set(np.unique(sp)) == {0.37, 0.5}                # every in-session floor (0.18 / 0.22 / 0.30) is below 0.37


def _ok(df, closes):
    """macro_current for chart bars closing at `closes`, fed the aligned bar's open and the open of the bar read."""
    ce = ta.epoch_s(closes).astype(float)
    al = align(closes, df, ["close"])
    rd = align(closes, pd.DataFrame({"t": ta.shift(ta.epoch_s(df.index).astype(float), 1)}, index=df.index), ["t"])["t"]
    return features.macro_current(df, al["_open"], rd, ce)


def _bars(times):
    idx = pd.DatetimeIndex(pd.to_datetime(times, utc=True))
    return pd.DataFrame({"close": np.arange(len(idx), dtype=float)}, index=idx)


def test_i1_a_15m_series_counts_for_two_of_its_bars_after_the_bar_it_reads():
    s = _bars(pd.date_range("2026-12-01 10:00", "2026-12-01 11:45", freq="15min"))      # last bar 11:45-12:00
    closes = pd.DatetimeIndex(pd.to_datetime(["2026-12-01 12:00", "2026-12-01 12:15", "2026-12-01 12:30"], utc=True))
    # 12:00 reads 11:30-11:45 (15 min old); 12:15 still reads it (30 min = two bars); 12:30 (45 min) does not count
    assert _ok(s, closes).tolist() == [True, True, False]


def test_i1_the_first_bar_of_a_session_reads_the_previous_session_and_does_not_count():
    s = _bars(list(pd.date_range("2026-12-01 10:00", "2026-12-01 11:45", freq="15min")) +
              list(pd.date_range("2026-12-01 14:00", "2026-12-01 14:15", freq="15min")))
    closes = pd.DatetimeIndex(pd.to_datetime(["2026-12-01 14:15", "2026-12-01 14:30"], utc=True))
    # 14:15: the bar aligned opened 14:00, but the close read is 11:45-12:00's, 2 h 15 min old; 14:30 reads 14:00-14:15
    assert _ok(s, closes).tolist() == [False, True]
    al = align(closes, s, ["close"])
    assert ((ta.epoch_s(closes) - al["_open"]) <= 5 * 86400).all()                     # the old rule counted both


def test_i1_an_hourly_series_on_a_15m_chart():
    s = _bars(pd.date_range("2026-12-01 09:00", "2026-12-01 11:00", freq="60min"))
    closes = pd.DatetimeIndex(pd.to_datetime(["2026-12-01 11:15", "2026-12-01 13:00", "2026-12-01 13:15"], utc=True))
    # all read 10:00-11:00: 15 min, 2 h (two bars) and 2 h 15 min old
    assert _ok(s, closes).tolist() == [True, True, False]


def test_i1_a_daily_series_keeps_the_five_day_limit():
    s = _bars(pd.date_range("2026-11-20", "2026-11-24", freq="D"))                       # last bar opens 24 Nov 00:00
    closes = pd.DatetimeIndex(pd.to_datetime(["2026-11-28 23:45", "2026-11-29 00:15"], utc=True))
    assert _ok(s, closes).tolist() == [True, False]                                       # 4 d 23:45 / 5 d 00:15 old


def test_i1_the_bar_length_is_the_median_spacing_despite_gaps():
    t = list(pd.date_range("2026-12-01 10:00", periods=20, freq="15min")) + \
        list(pd.date_range("2026-12-02 10:00", periods=20, freq="15min"))
    assert features._bar_sec(_bars(t)) == 900.0
    assert features._bar_sec(_bars(pd.date_range("2026-11-02", periods=30, freq="B"))) == 86400.0
    assert features._bar_sec(None) is None and features._bar_sec(_bars(t[:2])) is None


def test_i1_the_engine_wiring_an_spx_gap_stops_its_vote():
    m = load_synthetic("15m", bars=2000, seed=5)
    b, spx = m.base.index, m.ext_chart["spx"]
    assert spx.index.equals(b)                              # the synthetic S&P 500 shares the chart's 15m bars
    F = features.compute(m, DEFAULT)
    # contiguous: bar i reads bar i-1's close, ended at b[i]; it counts while b[i] - b[i-1] <= two bars (30 min)
    want = np.r_[False, np.diff(ta.epoch_s(b)) <= 1800]
    assert np.array_equal(F["spx_ok"], want)
    assert not want.all()                                   # the weekend reopenings are among them
    gap = dataclasses.replace(m, ext_chart={**m.ext_chart, "spx": spx.drop(b[-400:-300])})
    G = features.compute(gap, DEFAULT)
    assert not G["spx_ok"][-399:-299].any()                # the gap, and the first bar after it (reads the old close)
    assert not (G["spx_bull"][-399:-299].any() or G["spx_bear"][-399:-299].any())
    assert G["spx_ok"][-299:].tolist() == want[-299:].tolist()   # current again from the second bar after it
    assert (F["spx_bull"][-399:-299] | F["spx_bear"][-399:-299]).any()   # without the gap it voted there


def _dgs2(m):
    d = m.ext_daily["DGS2"].copy()
    d["close"] = 1.0 + 0.01 * np.arange(len(d))           # a different value every day
    return d


def test_i2_a_bar_reads_the_previous_rows_2_year_yield():
    m = load_synthetic("15m", bars=2000, seed=5)
    d = _dgs2(m)
    F = features.compute(dataclasses.replace(m, ext_daily={**m.ext_daily, "DGS2": d}), DEFAULT)
    ok = np.flatnonzero(F["y2_valid"])
    assert len(ok) > 1000
    y2v = F["y10_level"] - F["curve_2s10s"]
    di = ta.epoch_s(d.index)
    for i in ok[::97]:
        close = m.base.index[i].value // 10**9 + m.tf_sec
        row = int(np.searchsorted(di, close, side="left")) - 1   # the row whose day the bar is on
        assert y2v[i] == pytest.approx(d["close"].iloc[row - 1])  # ... reads the row before it


def test_i2_no_look_ahead_the_row_of_the_bars_own_day_never_changes_its_curve():
    m = load_synthetic("15m", bars=2000, seed=5)
    d = _dgs2(m)
    base = features.compute(dataclasses.replace(m, ext_daily={**m.ext_daily, "DGS2": d}), DEFAULT)
    i = len(m.base) - 300
    close = m.base.index[i] + pd.Timedelta(seconds=m.tf_sec)
    row = d.index[d.index < close][-1]                     # the row of the bar's own day: not final until it ends
    d2 = d.copy()
    d2.loc[row, "close"] = 99.0
    mut = features.compute(dataclasses.replace(m, ext_daily={**m.ext_daily, "DGS2": d2}), DEFAULT)
    same_day = (m.base.index + pd.Timedelta(seconds=m.tf_sec) > row) & (m.base.index < row + pd.Timedelta(days=1))
    assert same_day[i] and base["y2_valid"][i]
    assert np.array_equal(np.nan_to_num(base["curve_2s10s"][same_day]), np.nan_to_num(mut["curve_2s10s"][same_day]))
    later = m.base.index >= row + pd.Timedelta(days=1)
    assert not np.array_equal(np.nan_to_num(base["curve_2s10s"][later]), np.nan_to_num(mut["curve_2s10s"][later]))


def test_i1_revision_1_a_non_current_bar_does_not_blank_the_correlations_around_it():
    """Revision 1: the correlation history keeps every value not older than 5 days. The hourly DXY reads Friday's close
    for the hour after each weekend reopening, so it does not count there (no vote, no health), but the 120-hour
    correlation window that spans that hour is still computed. Under I1 as written it was blank on every bar."""
    m = load_synthetic("15m", bars=3000, seed=11)
    F = features.compute(m, DEFAULT)
    tail = slice(-500, None)                                # about five trading days: a weekend reopening is inside
    off = ~F["dxy_valid"][tail]
    assert 0 < off.sum() <= 8
    assert (F["dxy_has"][tail]).all()                       # the value is in the history on every bar
    for key in ("DXY", "Yld"):
        long_w = F["corr"][key][2][tail]                    # 120 x 4 chart bars
        assert np.isfinite(long_w).all(), key
    assert (F["corr_health"]["DXY"][tail][off] == 0.0).all()
    assert not (F["dxy_bull"][tail][off].any() or F["dxy_bear"][tail][off].any())
