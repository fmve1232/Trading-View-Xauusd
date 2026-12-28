"""audit/tools/feed_side_by_side.py on synthetic bars: a feed equals itself, a constant offset changes nothing, a lone wick is found."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import feed_side_by_side as F  # noqa: E402
from quantum.data import sources  # noqa: E402


@pytest.fixture(scope="module")
def m5():
    rng = np.random.default_rng(5)
    idx = pd.date_range("2026-11-29 23:00", "2026-12-09 12:00", freq="5min", tz="UTC", inclusive="left")
    idx = idx[~sources.gold_shut(idx)]
    w = 3600 + np.cumsum(rng.normal(0, 1.2, (len(idx), 6)).ravel()).reshape(len(idx), 6)
    return pd.DataFrame({"open": w[:, 0], "high": w.max(1), "low": w.min(1), "close": w[:, -1]}, index=idx)


def _td(m5):
    return {k: F.clean(m5.resample(r).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna())
            for k, r in (("15m", "15min"), ("30m", "30min"), ("1h", "60min"))}


def _live(tmp_path, **feeds):
    rows = lambda d: [{"t": int(t.timestamp()), "o": r.open, "h": r.high, "l": r.low, "c": r.close} for t, r in d.iterrows()]  # noqa: E731
    p = tmp_path / "live.json"
    p.write_text(json.dumps({k: rows(v) for k, v in feeds.items()}))
    return str(p)


def test_a_feed_against_itself_and_a_constant_offset(m5, tmp_path):
    w = m5.iloc[-144:]
    r = F.live_part(_td(m5), _live(tmp_path, oanda=w, ctrader=w))
    assert r["bars"] == 48 and r["sweeps"]["twelve"] > 0 and r["breakouts"]["twelve"] > 0
    for p in r["pairs"].values():
        assert p["offset"] == 0 and p["abs_diff"]["high"]["max"] == 0
        for k in ("sweeps", "breakouts"):
            assert all(x["same_bar"] == x["events"] and x["not_found"] == x["next_bar"] == 0 for x in p[k])


def test_a_wick_that_one_feed_alone_prints_is_an_alert_the_others_do_not_have(m5, tmp_path):
    w = m5.iloc[-144:].copy()
    r0 = F.live_part(_td(m5), _live(tmp_path, oanda=w, ctrader=w))
    k = 100
    w2 = w.copy()
    w2.iloc[k, w2.columns.get_loc("high")] = m5["high"].iloc[-600:].max() + 3                    # above every level, closing back below
    r = F.live_part(_td(m5), _live(tmp_path, oanda=w2, ctrader=w))
    assert r["pairs"]["twelve / ctrader"] == r0["pairs"]["twelve / ctrader"]
    assert r["pairs"]["oanda / ctrader"]["sweeps"][0]["not_found"] >= 1 and r["pairs"]["oanda / ctrader"]["abs_diff"]["high"]["max"] > 2


def test_only_bars_that_every_feed_covers_count(m5, tmp_path):
    w = m5.iloc[-144:]
    r = F.live_part(_td(m5), _live(tmp_path, oanda=w, ctrader=w.iloc[1:-1]))                      # its first and last 15m bars are incomplete
    assert r["bars"] == 46 and r["from"].startswith(str(w.index[3])[:16])
    assert F.live_part(_td(m5), _live(tmp_path, oanda=w, ctrader=w.iloc[0:0]))["feeds"] == ["twelve", "oanda"]


def test_it_reads_no_outcome():
    with open(F.__file__, encoding="utf-8") as f:
        src = f.read()
    for word in ("race(", "follow(", "stage_list", "shadow_entries", "forward-ledger", "S.scan", "B.scan", "to_csv"):
        assert word not in src
