"""audit/tools/execution_costs.py (the evidence-gap work, operator 2026-12-08): MT5 exports read as written (UTF-16, tabs,
empty unchanged sides), server time converted with a given or measured offset, aggregates only (nothing identifying)."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import execution_costs as EC  # noqa: E402


def _ticks(tmp_path, utf16=True):
    rows = ["<DATE>\t<TIME>\t<BID>\t<ASK>\t<LAST>\t<VOLUME>\t<FLAGS>",
            "2026.12.01\t01:00:00.100\t3600.00\t3600.50\t\t\t6",       # server 01:00 at +2 = 23:00 UTC: Asia
            "2026.12.01\t01:00:01.200\t\t3600.60\t\t\t4",              # bid unchanged (empty): spread 0.60
            "2026.12.01\t12:00:00.000\t3601.00\t3601.37\t\t\t6",       # 10:00 UTC: London / NY
            "2026.12.01\t23:30:00.000\t3602.00\t3602.80\t\t\t6"]       # 21:30 UTC: NY close
    p = tmp_path / "ticks.csv"
    text = "\r\n".join(rows) + "\r\n"
    p.write_bytes(text.encode("utf-16") if utf16 else text.encode("utf-8"))
    return str(p)


def test_ticks_utf16_empty_sides_server_offset_and_sessions(tmp_path):
    r = EC.tick_spreads(_ticks(tmp_path), 2)
    s = r["spread_usd_tick_weighted"]["by_session"]
    assert r["ticks"] == 4 and r["first_utc"].startswith("2026-11-30 23:00")
    assert s["Asia 22-07"]["n"] == 2 and s["Asia 22-07"]["p50"] == pytest.approx(0.55)
    assert s["London/NY 07-20"]["p50"] == pytest.approx(0.37) and s["NY close 20-22"]["p50"] == pytest.approx(0.80)


def test_m1_bar_spreads_use_the_documented_point(tmp_path):
    p = tmp_path / "m1.csv"
    p.write_text("<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n"
                 "2026.12.01\t12:00:00\t3600\t3601\t3599\t3600.5\t50\t0\t37\n"
                 "2026.12.01\t12:01:00\t3600.5\t3601\t3600\t3600.7\t40\t0\t39\n")
    r = EC.bar_spreads(str(p), 2, 0.01)
    assert r["spread_usd"]["all"]["p50"] == pytest.approx(0.38) and r["bars"] == 2


def _walk(n, seed=1):
    rng = np.random.default_rng(seed)
    return 3600 + np.cumsum(rng.normal(0, 1.0, n))


def test_the_server_offset_is_measured_per_week_including_a_clock_change(tmp_path):
    t = pd.date_range("2026-03-02", periods=14 * 24 * 60, freq="1min", tz="UTC")          # two weeks of minutes
    t = t[t.dayofweek < 5]
    px = _walk(len(t))
    ref = pd.DataFrame({"datetime": t, "close": px}).set_index("datetime")["close"].groupby(lambda x: x.floor("5min")).last()
    rd = tmp_path / "ref"
    rd.mkdir()
    ref.rename_axis("datetime").reset_index().to_csv(rd / "2026-03.csv", index=False)
    off = np.where(t < pd.Timestamp("2026-03-09", tz="UTC"), 2, 3)                          # the server clock moves an hour
    srv = (t.tz_convert(None) + pd.to_timedelta(off, unit="h"))
    m1 = pd.DataFrame({"<DATE>": srv.strftime("%Y.%m.%d"), "<TIME>": srv.strftime("%H:%M:%S"), "<OPEN>": px, "<HIGH>": px,
                       "<LOW>": px, "<CLOSE>": px - 0.25, "<TICKVOL>": 1, "<VOL>": 0, "<SPREAD>": 37})
    p = tmp_path / "m1.csv"
    m1.to_csv(p, sep="\t", index=False)
    r = EC.measure_offset(str(p), str(rd))
    found = {w["week_start"]: w["offset_h"] for w in r["weeks"] if w["offset_h"] is not None}
    assert found["2026-03-02"] == 2 and found["2026-03-09"] == 3 and r["distinct_offsets"] == [2, 3]


def test_deals_commission_rate_exit_and_entry_slippage_and_nothing_identifying(tmp_path):
    tk = _ticks(tmp_path, utf16=False)
    p = tmp_path / "deals.csv"
    p.write_text("Time,Deal,Symbol,Type,Direction,Volume,Price,Order,Commission,Swap,Profit,Balance,Comment\n"
                 "2026.12.01 12:00:05,987654321,XAUUSD,buy,in,0.50,3601.57,555,-2.88,0,0,123456.78,\n"
                 "2026.12.01 13:10:00,987654322,XAUUSD,sell,out,0.50,3589.93,556,0,0,-582.00,122874.78,[sl 3590.00]\n"
                 "2026.12.01 14:00:00,987654323,EURUSD,buy,in,1.00,1.1000,557,-3.00,0,0,122871.78,\n")
    r = EC.deal_costs(str(p), 2, tk)
    c = r["commission"]
    assert c["deals_charged"] == 1 and c["charged_on"] == ["in"]
    assert c["percent_of_notional"]["p50"] == pytest.approx(0.0016, abs=1e-5) and c["within_10pct_of_observed_0.0016pct"] == 1.0
    assert r["exit_slippage_usd_oz"]["sl"]["p50"] == pytest.approx(0.07)                    # stopped $0.07 beyond 3590.00
    assert r["entry_slippage_usd_oz_vs_last_tick"]["p50"] == pytest.approx(0.20)            # 3601.57 vs ask 3601.37
    text = json.dumps(r)
    for secret in ("987654321", "123456.78", "-582", "555"):
        assert secret not in text
