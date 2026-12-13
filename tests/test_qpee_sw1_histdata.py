"""QPEE-SW1 amendment A1 loader (quantum/research/qpee_sw1_histdata.py) on synthetic HistData files: EST (no daylight
saving) to UTC, every UTC hour belongs to exactly one monthly file, empty trading hours get empty files, the cache
round trip into the study's minute bars, resumable download, and the cache kept outside the repository."""
import io
import os
import zipfile

import pandas as pd
import pytest

from quantum.research import qpee_sw1_histdata as HD
from quantum.research import qpee_sweep_data as D


def csv_lines(rows):
    return "\n".join(f"{dt},{b:.3f},{a:.3f},0" for dt, b, a in rows) + "\n"


def zipped(text, name="DAT_ASCII_XAUUSD_T_201507.csv"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, text)
        z.writestr("DAT_ASCII_XAUUSD_T_201507.txt", "status")
    return buf.getvalue()


def test_est_without_dst_to_utc_in_summer_and_winter():
    tk = HD.parse_csv(csv_lines([("20150706 093015250", 1160.1, 1160.45), ("20150106 093015250", 1210.0, 1210.35)]))
    t = pd.to_datetime(tk["t"], unit="ms", utc=True)
    assert list(t.strftime("%Y-%m-%d %H:%M:%S.%f")) == ["2015-01-06 14:30:15.250000", "2015-07-06 14:30:15.250000"]
    assert tk["bid"][0] == 1210.0 and tk["ask"][1] == 1160.45                # sorted by time
    with pytest.raises(ValueError):
        HD.parse_csv("2015-07-06 09:30:15,1,2,0\n")


def test_month_covers_its_utc_hours_exactly(tmp_path):
    cache = str(tmp_path / "c")
    rows = [("20150601 000001000", 1170.0, 1170.35),                       # = Mon 1 Jun 05:00 UTC (first hour of the file)
            ("20150608 120000000", 1160.0, 1160.35),                       # Monday 17:00 UTC
            ("20150630 235959000", 1095.0, 1095.35),                       # = Wed 1 Jul 04:59 UTC (last hour of the file)
            ("20150605 235959000", 1180.0, 1180.35)]                       # = Sat 6 Jun 04:59 UTC: market shut, dropped
    c = HD.write_month(cache, 2015, 6, HD.read_zip(zipped(csv_lines(rows))))
    assert c["ticks"] == 3 and c["hours_with_ticks"] == 3 and c["ticks_outside_trading_hours"] == 1
    assert os.path.getsize(D.path_for(cache, pd.Timestamp("2015-07-01 04:00", tz="UTC"))) > 0
    assert not os.path.exists(D.path_for(cache, pd.Timestamp("2015-07-01 05:00", tz="UTC")))   # July's file
    assert not os.path.exists(D.path_for(cache, pd.Timestamp("2015-06-01 04:00", tz="UTC")))   # May's file
    empty = D.path_for(cache, pd.Timestamp("2015-06-08 10:00", tz="UTC"))
    assert os.path.exists(empty) and os.path.getsize(empty) == 0          # a trading hour without ticks
    assert not os.path.exists(D.path_for(cache, pd.Timestamp("2015-06-06 12:00", tz="UTC")))   # Saturday
    D.hour_ticks.cache_clear()
    tk = D.hour_ticks(cache, pd.Timestamp("2015-06-08 17:00", tz="UTC").isoformat())
    assert len(tk["t"]) == 1 and tk["bid"][0] == pytest.approx(1160.0) and tk["ask"][0] == pytest.approx(1160.35)
    D.build_minutes(cache, 2015)
    m = D.load_minutes(cache, [2015])
    assert len(m) == 3 and m["mc"].iloc[1] == pytest.approx(1160.175)


def test_download_is_resumable_and_lists_failures(tmp_path):
    cache = str(tmp_path / "c")
    calls = []

    def fetch(y, m):
        calls.append((y, m))
        if (y, m) == (2015, 8):
            raise OSError("network")
        return zipped(csv_lines([(f"{y}{m:02d}06 120000000", 1160.0, 1160.35)]))

    st = HD.download(cache, "2015-07", "2015-08", pause=0, fetch=fetch, sleep=lambda s: None, log=lambda *a: None)
    assert st["fetched"] == 1 and st["failed"] == ["2015-08"] and calls.count((2015, 8)) == 3
    calls.clear()
    st2 = HD.download(cache, "2015-07", "2015-08", pause=0, fetch=fetch, sleep=lambda s: None, log=lambda *a: None)
    assert st2["done_before"] == 1 and (2015, 7) not in calls


def test_cache_inside_the_repository_is_refused():
    repo = os.path.abspath(os.path.join(os.path.dirname(HD.__file__), "..", ".."))
    assert HD.main(["download", "--cache", os.path.join(repo, "hd")]) == 2


def test_f4_uses_unit_sizes_under_amendment_a1():
    from quantum.research import qpee_sw1 as M
    assert M.F4_UNIT_SIZES is True


def test_new_york_clock_follows_daylight_saving():
    tk = HD.parse_csv(csv_lines([("20150706 093015250", 1160.1, 1160.45), ("20150106 093015250", 1210.0, 1210.35),
                                 ("20150308 023000000", 1200.0, 1200.35)]), clock="new_york")   # 02:30 does not exist
    t = pd.to_datetime(tk["t"], unit="ms", utc=True)
    assert list(t.strftime("%Y-%m-%d %H:%M:%S.%f")) == ["2015-01-06 14:30:15.250000", "2015-07-06 13:30:15.250000"]
    assert tk["dropped"] == 1
    a, b = HD.month_window(2015, 7, "new_york")
    assert str(a) == "2015-07-01 04:00:00+00:00" and str(b) == "2015-08-01 04:00:00+00:00"
    a, b = HD.month_window(2015, 1, "new_york")
    assert str(a) == "2015-01-01 05:00:00+00:00" and str(b) == "2015-02-01 05:00:00+00:00"
