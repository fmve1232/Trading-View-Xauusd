"""Macro panel (display only): correlation on shared bars, the gold implication, failures reported."""
import json

import numpy as np
import pandas as pd

from quantum import holdout, macro_panel


def _frame(vals, start="2026-10-12 00:00"):
    idx = pd.date_range(start, periods=len(vals), freq="15min", tz="UTC")
    v = np.asarray(vals, float)
    return pd.DataFrame({"open": v, "high": v, "low": v, "close": v, "volume": 0.0}, index=idx)


def test_outside_the_freeze_key():
    assert "macro_panel.py" not in holdout.ENGINE_SOURCES


def test_correlation_uses_shared_bars_only():
    rng = np.random.default_rng(1)
    g = 4000 + np.cumsum(rng.normal(0, 2, 200))
    gold = pd.Series(g, index=_frame(g).index)
    inv = _frame(100 - (g - 4000) * 0.01)["close"]           # moves exactly against gold
    r, n = macro_panel.correlation(inv, gold)
    assert r < -0.99 and n == 96
    shifted = inv.copy(); shifted.index = shifted.index + pd.Timedelta(minutes=7)   # no common bars
    assert macro_panel.correlation(shifted, gold) == (None, 0)


def test_gold_implication_measured_then_textbook():
    assert macro_panel.implication(+0.5, -0.6, -1) == {"gold": -1, "basis": "measured r -0.60"}     # DXY up, r<0 -> red
    assert macro_panel.implication(-0.5, -0.6, -1)["gold"] == 1                                    # DXY down -> green
    assert macro_panel.implication(+0.5, +0.05, -1) == {"gold": -1, "basis": "textbook relation (measured r weak)"}
    assert macro_panel.implication(+1.0, None, +1)["gold"] == 1                                    # oil up -> green
    assert macro_panel.implication(0.0, -0.9, -1)["gold"] == 0
    # Bitcoin: no textbook relation, so only a clear measured r colours it
    assert macro_panel.implication(+500.0, 0.1, 0) == {"gold": 0, "basis": "no established relation (measured r weak)"}
    assert macro_panel.implication(+500.0, 0.4, 0)["gold"] == 1


def test_build_reports_each_instrument_and_never_raises(tmp_path):
    rng = np.random.default_rng(2)
    g = 4000 + np.cumsum(rng.normal(0, 2, 300))
    chart = tmp_path / "15m.json"
    t = [int(x.timestamp()) for x in _frame(g).index]
    chart.write_text(json.dumps({"chart": {"t": t, "c": list(g)}}))

    def fetch(sym, interval, rng_):
        if sym == "CL=F":
            raise OSError("blocked")
        return _frame(100 + np.cumsum(np.random.default_rng(len(sym)).normal(0, 0.1, 300)))
    def fred(sid):
        if sid == "T10YIE":
            raise OSError("fred down")
        idx = pd.date_range("2026-06-01", periods=80, freq="B", tz="UTC")
        return pd.Series(1.8 + np.arange(80) * 0.01, index=idx)                   # steadily rising
    out = macro_panel.build(str(chart), fetch=fetch, fetch_daily=fred)
    keys = {it["key"]: it for it in out["items"]}
    assert set(keys) == {"DXY", "EURUSD", "JPYUSD", "US10Y", "WTI", "BTC", "NAS100", "GC1", "REALYLD", "BREAKEVEN", "US2Y"}
    assert keys["GC1"]["symbol"] == "GC=F" and keys["GC1"]["unit"] == "$"
    assert keys["NAS100"]["symbol"] == "NQ=F" and keys["NAS100"]["textbook"] == 0     # measured r only, as Bitcoin
    assert out["gold"] == {"perf": None, "volume": None, "note": "no store"}             # no --store: the panel says so
    ry = keys["REALYLD"]
    assert ry["ok"] and ry["daily"] and ry["trend"] == 1 and ry["gold"] == -1 and ry["corr"] is None   # real yield rising: gold down
    assert keys["US2Y"]["gold"] == -1 and not keys["BREAKEVEN"]["ok"] and "fred down" in keys["BREAKEVEN"]["note"]
    assert not keys["WTI"]["ok"] and "blocked" in keys["WTI"]["note"]
    d = keys["DXY"]
    assert d["ok"] and len(d["spark"]["v"]) == 192 and len(d["spark"]["gold"]) == 192 and d["gold"] in (-1, 0, 1)
    assert d["prev_close"] is not None and d["prev_close_t"] < d["t"]                       # the last daily close
    assert abs(d["change"] - (d["last"] - d["ref"])) < 1e-3


def test_small_prices_keep_their_precision():
    v = 0.0065 + np.arange(200) * 1e-7                      # JPY/USD-sized values
    it = macro_panel.item("JPYUSD", "JPY / USD", "JPYUSD=X", 1, "", 6, _frame(v), None)
    assert it["last"] == round(v[-1], 8) and it["change"] != 0 and abs(it["change"] - (it["last"] - it["ref"])) < 1e-9
    assert len(set(it["spark"]["v"])) > 100


def test_live_yield_bridge_recovers_the_slope_and_rejects_bad_fits():
    rng = np.random.default_rng(3)
    dp = rng.normal(0, 0.05, 400)
    dp[200] = 2.5                                           # a contract roll: dropped, not fitted
    p = 112 + np.cumsum(dp)
    y = 4.1 + np.cumsum(-0.14 * np.where(np.abs(dp) > 1, 0, dp) + rng.normal(0, 0.001, 400))
    b = macro_panel.bridge(_frame(y)["close"], _frame(p)["close"])
    assert b["ok"] and abs(b["beta"] + 0.14) < 0.01 and b["r2"] > 0.9 and b["n"] == 398
    assert not macro_panel.bridge(_frame(y)["close"], _frame(112 - (p - 112))["close"])["ok"]   # wrong sign
    assert not macro_panel.bridge(_frame(y[:30])["close"], _frame(p[:30])["close"])["ok"]       # too few bars


def test_live_bridge_anchors_on_the_last_completed_bar():
    dp = np.random.default_rng(5).normal(0, 0.05, 100)
    p, y = _frame(112 + np.cumsum(dp)), _frame(4.1 - 0.14 * np.cumsum(dp))
    L = macro_panel.live_bridge(y, "ZN=F", lambda s, i, r: p)
    assert L["ok"] and L["anchor_v"] == round(float(y["close"].iloc[-2]), 5)
    assert L["anchor_t"] == int(y.index[-2].timestamp()) + 900
    assert macro_panel.live_bridge(y, "ZN=F", lambda s, i, r: (_ for _ in ()).throw(OSError("blocked")))["ok"] is False


def _store(tmp_path, name, df):
    d = tmp_path / name.replace("/", "_").replace("=", "_")
    d.mkdir(parents=True, exist_ok=True)
    for (y, m), part in df.groupby([df.index.year, df.index.month]):
        part.to_csv(d / f"{y:04d}-{m:02d}.csv")


def test_gold_block_reference_closes_and_session_volume_by_hand(tmp_path):
    """Operator 2026-12-09: the right panel's performance tiles and volume, as TradingView shows them. Hand-made store:
    daily closes = 1000 + day number (weekend quotes included, as the vendor prints them, and dropped); hourly COMEX
    volume of 10 per bar, so a full session (23 bars) is 230."""
    days = pd.date_range("2024-12-01", "2026-12-09", freq="D", tz="UTC")
    close = pd.Series(1000.0 + np.arange(len(days)), index=days)
    d1 = pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 0.0})
    _store(tmp_path, "XAU/USD_1d", d1)
    # COMEX hourly: every hour except the daily 17:00 New York break and the weekend (Friday 17:00 to Sunday 18:00
    # New York), so every whole session is 23 bars (DST handled by New York time)
    h = pd.date_range("2026-10-01 00:00", "2026-12-09 06:00", freq="h", tz="UTC")
    ny = h.tz_convert("America/New_York")
    live = (ny.hour != 17) & ~((ny.dayofweek == 4) & (ny.hour >= 17)) & (ny.dayofweek != 5) & ~((ny.dayofweek == 6) & (ny.hour < 18))
    h = h[live]
    _store(tmp_path, "GC=F_60m", pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 10.0}, index=h))
    g = macro_panel.gold_block(str(tmp_path))
    by_date = {str(t.date()): 1000.0 + i for i, t in enumerate(days)}
    R = g["perf"]["refs"]
    assert g["perf"]["session"] == "2026-12-09"                       # a Wednesday
    assert R["1W"] == {"date": "2026-12-01", "close": by_date["2026-12-01"]}     # the last session before 2 Dec
    assert R["1M"] == {"date": "2026-11-06", "close": by_date["2026-11-06"]}     # before Mon 9 Nov: Friday (no weekend quote)
    assert R["YTD"] == {"date": "2025-12-31", "close": by_date["2025-12-31"]}
    assert R["1Y"] == {"date": "2025-12-08", "close": by_date["2025-12-08"]}
    assert R["6M"]["date"] == "2026-06-08" and R["3M"]["date"] == "2026-09-08"
    v = g["volume"]
    # 9 Dec's session so far: 18:00 New York on 8 Dec (23:00 UTC) .. 06:00 UTC = 8 bars of 10
    assert v["session"] == "2026-12-09" and v["today"] == 80
    assert v["n"] == 30 and v["avg30"] == 230                         # the 30 sessions before: 23 bars each
    assert "COMEX" in v["source"]


def test_gold_block_without_history_reports_none(tmp_path):
    g = macro_panel.gold_block(str(tmp_path))
    assert g["perf"] is None and g["volume"] is None


def test_prev_close_is_the_last_close_before_the_new_york_rollover_by_hand():
    """TradingView's change "from the last daily close" (operator 2026-12-09). 15-minute bars, value = the bar's number."""
    idx = pd.date_range("2026-12-07 00:00", "2026-12-08 12:00", freq="15min", tz="UTC")   # Mon .. Tue 07:00 New York
    c = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    v, t = macro_panel.prev_close(c)
    k = int(np.flatnonzero(idx == pd.Timestamp("2026-12-07 21:45", tz="UTC"))[0])      # Mon 16:45 New York, the last bar
    assert v == float(k) and t == int(idx[k].timestamp())                              # opening before 17:00 (22:00 UTC)
    # a Sunday-evening reopen (18:00 New York = 23:00 UTC): Friday's 16:45 bar is the last daily close
    wk = pd.date_range("2026-12-04 20:00", "2026-12-04 21:45", freq="15min", tz="UTC").append(
        pd.date_range("2026-12-06 23:00", "2026-12-06 23:30", freq="15min", tz="UTC"))
    v2, t2 = macro_panel.prev_close(pd.Series(np.arange(len(wk), dtype=float), index=wk))
    assert v2 == 7.0 and t2 == int(pd.Timestamp("2026-12-04 21:45", tz="UTC").timestamp())
    assert macro_panel.prev_close(pd.Series(dtype=float)) == (None, None)
