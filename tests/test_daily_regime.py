"""report.daily_regime: the developed Pine line's DAILY REGIME tile (Visuals v86 rgTxt), display only. Hand-made daily
bars in the engine's layout (each session opens at New York 17:00 the evening before and lasts 24 h)."""
import numpy as np
import pandas as pd

from quantum import report


def _daily(closes, last_trade_day="2026-11-26"):
    """One bar per weekday trading date ending at last_trade_day, indexed like market.build_market's daily bars."""
    days = pd.bdate_range(end=last_trade_day, periods=len(closes))
    idx = pd.DatetimeIndex([(pd.Timestamp(d) - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize("America/New_York")
                            for d in days]).tz_convert("UTC")
    c = np.asarray(closes, float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 0.0}, index=idx)


# 27 Nov 2026 11:30 UTC: the 26 Nov session closed at 17:00 New York (22:00 UTC) on the 26th
ASOF = pd.Timestamp("2026-11-27T11:30:00Z")


def test_long_when_the_year_is_up_and_price_is_above_its_200_day_average():
    r = report.daily_regime(_daily(np.linspace(2000, 4000, 400)), ASOF)
    assert r["label"] == "LONG" and r["ret12"] > 0 and r["close"] > r["sma200"]
    assert r["asof_day"] == "2026-11-26"


def test_short_when_both_are_down_and_flat_when_they_disagree():
    assert report.daily_regime(_daily(np.linspace(4000, 2000, 400)), ASOF)["label"] == "SHORT"
    # up over the year, but the last 60 days fell below the 200-day average
    c = np.r_[np.linspace(2000, 4000, 340), np.linspace(4000, 2500, 60)]
    r = report.daily_regime(_daily(c), ASOF)
    assert r["ret12"] > 0 and r["close"] < r["sma200"] and r["label"] == "FLAT"


def test_no_label_without_thirteen_completed_months_or_200_days():
    r = report.daily_regime(_daily(np.linspace(2000, 4000, 150)), ASOF)
    assert r["label"] is None and r["sma200"] is None and r["ret12"] is None
    assert report.daily_regime(None, ASOF)["label"] is None


def test_completed_bars_only_the_forming_session_and_month_are_ignored():
    """The 27 Nov session (open 26 Nov 17:00 New York) has not closed at ASOF: a crash in it changes nothing; the
    November month-end is not complete either, so the 12-month return runs October to October."""
    base = _daily(np.linspace(2000, 4000, 400))
    forming = _daily(np.r_[np.linspace(2000, 4000, 400), 10.0], last_trade_day="2026-11-27")
    a, b = report.daily_regime(base, ASOF), report.daily_regime(forming, ASOF)
    assert a == b and a["label"] == "LONG"
    m = pd.Series(base["close"].values, index=pd.bdate_range(end="2026-11-26", periods=400))
    oct26, oct25 = m[:"2026-10-31"].iloc[-1], m[:"2025-10-31"].iloc[-1]
    assert a["m1"] == round(oct26, 2) and a["m13"] == round(oct25, 2)
    assert a["sma200"] == round(m.iloc[-200:].mean(), 2)


def test_twenty_day_macro_context_from_the_real_yield_and_the_dollar():
    d1 = _daily(np.linspace(2000, 4000, 400))
    ry = pd.DataFrame({"close": np.linspace(2.0, 1.5, 60)}, index=pd.date_range("2026-09-01", periods=60, freq="D", tz="UTC"))
    hrs = pd.date_range("2026-10-01", "2026-11-27 10:00", freq="h", tz="UTC")
    dxy = pd.DataFrame({"close": np.linspace(106, 103, len(hrs))}, index=hrs)
    r = report.daily_regime(d1, ASOF, ry, dxy)
    assert r["ry20"] < 0 and r["dxy20"] < 0 and r["macro"] == 1          # both falling: supports gold
    r2 = report.daily_regime(d1, ASOF, ry.assign(close=ry["close"][::-1].values), dxy)
    assert r2["ry20"] > 0 and r2["macro"] == 0                            # mixed


def test_twelve_data_daily_bars_become_new_york_sessions_where_the_hourly_store_covers_them():
    # D-18 (audit 2026-12-02): TradingView's OANDA daily bar is the New York 17:00 session; Twelve Data's is the UTC day
    import numpy as np
    from quantum.data import market as mk
    utc = pd.date_range("2026-11-02", "2026-11-13", freq="B", tz="UTC")
    d1 = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": np.arange(len(utc), dtype=float) + 100, "volume": 0.0}, index=utc)
    h = pd.date_range("2026-11-08 23:00", "2026-11-13 20:00", freq="h", tz="UTC")       # Sunday's open onward
    p = 3000 + np.arange(len(h), dtype=float)
    h1 = pd.DataFrame({"open": p, "high": p + 1, "low": p - 1, "close": p + 0.5, "volume": 1.0}, index=h)
    out = mk.ny_daily(d1, h1)
    ny = out[out.index >= pd.Timestamp("2026-11-09 22:00", tz="UTC")]
    # Tuesday 10 Nov's session runs Mon 22:00 UTC -> Tue 22:00 UTC (17:00 New York, EST); the first (Monday's) is dropped
    assert list(ny.index[:2]) == [pd.Timestamp("2026-11-09 22:00", tz="UTC"), pd.Timestamp("2026-11-10 22:00", tz="UTC")]
    s = h1[(h1.index >= "2026-11-09 22:00") & (h1.index < "2026-11-10 22:00")]
    assert ny.iloc[0]["high"] == s["high"].max() and ny.iloc[0]["low"] == s["low"].min() and ny.iloc[0]["close"] == s["close"].iloc[-1]
    assert ny.iloc[-1].name == pd.Timestamp("2026-11-12 22:00", tz="UTC")              # the session in progress stays
    before = out[out.index < pd.Timestamp("2026-11-09 22:00", tz="UTC")]
    assert list(before["close"]) == list(d1[d1.index < pd.Timestamp("2026-11-09 22:00", tz="UTC")]["close"])   # UTC days kept
    assert mk.ny_daily(d1, None) is d1 and out.index.is_monotonic_increasing and not out.index.duplicated().any()


def test_build_market_uses_new_york_sessions_for_the_twelve_data_feed():
    # the wiring, not only the helper: a Twelve Data market's htf["D"] is ny_daily(d1, the hourly store)
    import numpy as np
    from quantum.data import market as mk
    idx15 = pd.date_range("2026-11-08 23:00", "2026-11-13 20:45", freq="15min", tz="UTC")
    p = 3000 + np.arange(len(idx15), dtype=float) * 0.1
    f15 = pd.DataFrame({"open": p, "high": p + 1, "low": p - 1, "close": p + 0.5, "volume": 1.0}, index=idx15)
    h1 = f15.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    utc = pd.date_range("2026-01-01", "2026-11-13", freq="B", tz="UTC")
    d1 = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 0.0}, index=utc)
    dl = mk.Downloads(prim={"15m": f15, "60m": h1, "1d": d1}, price_source="twelvedata:XAU/USD", gc={}, chart_ext={},
                      macro={}, daily={}, cot=None, status={})
    m = mk.build_market("15m", dl, now=pd.Timestamp("2026-11-13 21:00", tz="UTC").to_pydatetime())
    D = m.htf["D"]
    want = mk.ny_daily(d1, h1)
    assert list(D.index) == list(want.index) and np.allclose(D["close"].to_numpy(), want["close"].to_numpy())
    assert pd.Timestamp("2026-11-10 22:00", tz="UTC") in D.index              # a New York session open (17:00 EST)
    assert D.loc[pd.Timestamp("2026-11-10 22:00", tz="UTC"), "close"] > 3000           # built from the hourly bars
    dl.price_source = "yahoo:GC=F"                                             # other feeds keep their vendor's daily bars
    Dy = mk.build_market("15m", dl, now=pd.Timestamp("2026-11-13 21:00", tz="UTC").to_pydatetime()).htf["D"]
    assert (Dy["close"] == 1.5).all()
