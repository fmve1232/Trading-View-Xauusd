"""QPEE-SW1 downloader (quantum/research/qpee_sweep_data.py). Synthetic files only, no network: .bi5 round trip and the
price divisor, the 0-based month in the URL, closed hours skipped, minute bars by hand, the polite fetch loop (back-off,
stop after repeated refusals, resume without refetching), and the cache kept outside the repository."""
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_sweep_data as D


def test_bi5_round_trip_and_divisor():
    ms = np.array([217, 436, 3599724])
    ask, bid = np.array([1183.439, 1183.452, 1183.489]), np.array([1183.139, 1183.139, 1183.190])
    blob = D.encode(ms, ask, bid, [0.37, 0.75, 0.75], [1.2, 1.2, 0.22])
    h0 = int(pd.Timestamp("2015-05-04 10:00", tz="UTC").timestamp() * 1000)
    tk = D.decode(blob, h0)
    np.testing.assert_allclose(tk["ask"], ask)
    np.testing.assert_allclose(tk["bid"], bid)
    assert list(tk["t"] - h0) == list(ms)
    assert D.decode(b"", h0)["t"].size == 0
    with pytest.raises(ValueError):
        import lzma
        D.decode(lzma.compress(b"x" * 21, format=lzma.FORMAT_ALONE), h0)


def test_url_month_is_zero_based_and_closed_hours_are_skipped():
    assert D.url_for(pd.Timestamp("2015-05-04 10:00", tz="UTC")).endswith("/XAUUSD/2015/04/04/10h_ticks.bi5")
    assert D.url_for(pd.Timestamp("2010-01-05 14:00", tz="UTC")).endswith("/XAUUSD/2010/00/05/14h_ticks.bi5")
    hrs = D.trading_hours("2015-05-01", "2015-05-04")                         # Fri .. Mon
    assert pd.Timestamp("2015-05-01 21:00", tz="UTC") in hrs and pd.Timestamp("2015-05-01 22:00", tz="UTC") not in hrs
    assert not any(h.dayofweek == 5 for h in hrs)
    assert pd.Timestamp("2015-05-03 20:00", tz="UTC") not in hrs and pd.Timestamp("2015-05-03 21:00", tz="UTC") in hrs


def test_minute_bars_by_hand():
    t0 = int(pd.Timestamp("2015-05-04 10:00", tz="UTC").timestamp() * 1000)
    tk = {"t": np.array([t0 + 1000, t0 + 30000, t0 + 59000, t0 + 61000]), "bid": np.array([10.0, 12.0, 9.0, 11.0]),
          "ask": np.array([10.4, 12.2, 9.4, 11.6]), "bvol": np.array([1.0, 2.0, 3.0, 4.0]), "avol": np.array([1.0, 1.0, 1.0, 1.0])}
    m = D.minutes_from_ticks(tk)
    assert list(m["t"]) == [t0 // 1000, t0 // 1000 + 60]
    assert (m["bo"][0], m["bh"][0], m["bl"][0], m["bc"][0]) == (10.0, 12.0, 9.0, 9.0)
    assert (m["mo"][0], m["mh"][0], m["ml"][0], m["mc"][0]) == pytest.approx((10.2, 12.1, 9.2, 9.2))
    assert m["n"][0] == 3 and m["bvol"][0] == 6.0 and m["n"][1] == 1


def test_polite_fetch_backs_off_stops_and_resumes(tmp_path):
    cache = str(tmp_path / "c")
    blob = D.encode([5], [1200.0], [1199.7], [1.0], [1.0])
    replies = iter([(429, b""), (200, blob), (404, b""), (200, blob)])
    sleeps = []
    st = D.download(cache, "2015-05-04", "2015-05-04", max_hours=3, get=lambda u: next(replies),
                    sleep=sleeps.append, log=lambda *a: None)
    assert st["fetched"] == 2 and st["empty"] == 1 and st["refused"] == 1 and st["stopped"] is None
    assert 60.0 in sleeps                                                   # the back-off after the refusal
    first = {D.url_for(ts) for ts in D.trading_hours("2015-05-04", "2015-05-04")[:3]}
    calls = []
    st2 = D.download(cache, "2015-05-04", "2015-05-04", max_hours=3, get=lambda u: calls.append(u) or (200, blob),
                     sleep=lambda s: None, log=lambda *a: None)
    assert st2["todo"] == 3 and len(calls) == 3 and not first & set(calls)   # resumes: nothing fetched twice
    st3 = D.download(str(tmp_path / "d"), "2015-05-04", "2015-05-04", max_hours=2, max_refusals=3,
                     get=lambda u: (429, b""), sleep=lambda s: None, log=lambda *a: None)
    assert st3["stopped"] and st3["done"] == 0                              # stops; never gets round a refusal


def test_cache_must_be_outside_the_repository(tmp_path):
    repo = os.path.abspath(os.path.join(os.path.dirname(D.__file__), "..", ".."))
    assert D.main(["status", "--cache", os.path.join(repo, "duka")]) == 2
    assert D.main(["status", "--cache", str(tmp_path / "ok"), "--start", "2015-05-04", "--end", "2015-05-04"]) == 0
