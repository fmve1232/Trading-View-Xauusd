"""QPEE-SW1 amendment A1: XAUUSD ticks from HistData.com (free, one file per month) into the study's tick cache.
RESEARCH ONLY: never imported by production. Runs on GitHub Actions (operator 2026-12-11: cloud only, no PC).

HistData 'Generic ASCII' tick files: DateTime,Bid,Ask,Volume with DateTime 'YYYYMMDD HHMMSSmmm' in Eastern Standard Time
WITHOUT daylight saving (HistData FAQ), i.e. UTC-5 all year; Volume is always 0 (FAQ: 'we decided to remove the
volume information'). Each month is converted to UTC and written as one file per trading hour in the same cache layout
the downloader uses (qpee_sweep_data: <cache>/raw/YYYY/MM/DD/HHh.bi5, LZMA, prices x 1000), so every study function
reads it unchanged. A trading hour without ticks gets an empty file (the source answered: no quote), as Dukascopy's
404 does; a month that could not be downloaded leaves its hours absent (counted as missing).

Raw data never enters the repository: the cache must be outside it, and only aggregate results are committed.

  python -m quantum.research.qpee_sw1_histdata download --cache <dir> --start 2010-01 --end 2019-12
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import zipfile

import numpy as np
import pandas as pd

from . import qpee_sweep_data as D

BASE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/xauusd"
GET = "https://www.histdata.com/get.php"
EST_OFFSET_MS = 5 * 3600 * 1000            # EST without daylight saving = UTC-5 all year
NY = "America/New_York"
CLOCKS = ("fixed_est", "new_york")         # HistData's stated clock; New York local time (DST-aware): see the clock check
UA = "qpee-sw1-research/1.0"


def parse_csv(text: str, clock: str = "fixed_est") -> dict:
    """HistData tick CSV -> ticks in UTC: t (epoch ms), bid, ask (sorted by time; exact duplicates kept).
    clock 'fixed_est': stamps are UTC-5 all year (HistData's FAQ); 'new_york': stamps are New York wall-clock time
    (DST-aware). Wall times that do not exist or repeat at a DST change fall on Sunday 01:00-03:00 New York, when gold
    is shut; any such tick is dropped and counted ('dropped')."""
    df = pd.read_csv(io.StringIO(text), header=None, names=["dt", "bid", "ask", "vol"], dtype={"dt": str},
                     usecols=[0, 1, 2])
    if not len(df):
        return {"t": np.zeros(0, np.int64), "bid": np.zeros(0), "ask": np.zeros(0)}
    dt = df["dt"].str.strip()
    if not dt.str.fullmatch(r"\d{8} \d{9}").all():
        raise ValueError("unexpected HistData time stamp")
    base = pd.to_datetime(dt.str[:15], format="%Y%m%d %H%M%S")
    ms = dt.str[15:18].astype(np.int64).to_numpy()
    wall = base.to_numpy().astype("datetime64[ms]").astype(np.int64) + ms
    bid, ask = df["bid"].to_numpy(float), df["ask"].to_numpy(float)
    dropped = 0
    if clock == "fixed_est":
        t = wall + EST_OFFSET_MS
    elif clock == "new_york":
        loc = pd.DatetimeIndex(wall.astype("datetime64[ms]")).tz_localize(NY, ambiguous="NaT", nonexistent="NaT")
        ok = ~loc.isna()
        dropped = int((~ok).sum())
        t = loc[ok].tz_convert("UTC").as_unit("ms").asi8.astype(np.int64)
        bid, ask = bid[ok], ask[ok]
    else:
        raise ValueError(f"unknown clock {clock}")
    order = np.argsort(t, kind="mergesort")
    return {"t": t[order], "bid": bid[order], "ask": ask[order], "dropped": dropped}


def read_zip(blob: bytes, clock: str = "fixed_est") -> dict:
    zf = zipfile.ZipFile(io.BytesIO(blob))
    names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    if len(names) != 1:
        raise ValueError(f"expected one CSV in the HistData zip, found {names}")
    return parse_csv(zf.read(names[0]).decode("ascii"), clock)


def month_window(y: int, m: int, clock: str = "fixed_est") -> tuple:
    """The UTC span [start, next) a monthly file covers: the month in the file's clock."""
    a, b = pd.Timestamp(year=y, month=m, day=1), pd.Timestamp(year=y, month=m, day=1) + pd.offsets.MonthBegin(1)
    if clock == "fixed_est":
        off = pd.Timedelta(milliseconds=EST_OFFSET_MS)
        return a.tz_localize("UTC") + off, b.tz_localize("UTC") + off
    return a.tz_localize(NY).tz_convert("UTC"), b.tz_localize(NY).tz_convert("UTC")


def write_month(cache: str, y: int, m: int, tk: dict, clock: str = "fixed_est") -> dict:
    """Write one file per trading hour that HistData's month (y, m) covers. The file runs over the month in its own
    clock, so every UTC hour belongs to exactly one file (month_window)."""
    start, nxt = month_window(y, m, clock)
    hours = D.trading_hours(start.strftime("%Y-%m-%d"), nxt.strftime("%Y-%m-%d"))
    hours = hours[(hours >= start) & (hours < nxt)]
    h_of = tk["t"] // 3600000
    written, with_ticks = 0, 0
    keep = np.zeros(len(tk["t"]), bool)
    for ts in hours:
        h = int(ts.value // 10**9 // 3600)
        a, b = np.searchsorted(h_of, h), np.searchsorted(h_of, h, side="right")
        keep[a:b] = True
        p = D.path_for(cache, ts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if b > a:
            blob = D.encode(tk["t"][a:b] - h * 3600000, tk["ask"][a:b], tk["bid"][a:b], np.zeros(b - a), np.zeros(b - a))
            with_ticks += 1
        else:
            blob = b""
        with open(p + ".part", "wb") as f:
            f.write(blob)
        os.replace(p + ".part", p)
        written += 1
    in_file = (tk["t"] >= start.value // 10**6) & (tk["t"] < nxt.value // 10**6)
    outside = int((~keep & in_file).sum())
    return {"hours": written, "hours_with_ticks": with_ticks, "ticks": int(keep.sum()),
            "ticks_outside_trading_hours": outside, "dropped_at_dst_change": int(tk.get("dropped", 0)), "clock": clock}


def fetch_month(y: int, m: int, session=None, timeout: float = 300.0) -> bytes:
    """The month's zip through HistData's public download form (the page's token, then get.php)."""
    import requests
    s = session or requests.Session()
    s.headers.update({"User-Agent": UA})
    page = f"{BASE}/{y}/{m}"
    r = s.get(page, timeout=60)
    r.raise_for_status()
    fields = dict(re.findall(r'<input[^>]*id="([^"]+)"[^>]*value="([^"]*)"', r.text))
    data = {k: fields.get(k, "") for k in ("tk", "date", "datemonth", "platform", "timeframe", "fxpair")}
    if not data["tk"]:
        raise ValueError(f"no download token on {page}")
    z = s.post(GET, data=data, headers={"Referer": page}, timeout=timeout)
    z.raise_for_status()
    if z.content[:2] != b"PK":
        raise ValueError(f"{y}-{m:02d}: not a zip ({len(z.content)} bytes)")
    return z.content


def months(start: str, end: str) -> list:
    return [(p.year, p.month) for p in pd.period_range(start, end, freq="M")]


def download(cache: str, start: str, end: str, pause: float = 3.0, fetch=fetch_month, sleep=time.sleep,
             log=print, clock: str = "fixed_est") -> dict:
    """Every month not yet converted (resumable: a month is done when its marker file exists). One request at a time."""
    st = {"months": 0, "done_before": 0, "fetched": 0, "failed": [], "counts": {}}
    os.makedirs(cache, exist_ok=True)
    for y, m in months(start, end):
        st["months"] += 1
        marker = os.path.join(cache, "histdata", f"{y}-{m:02d}.json")
        if os.path.exists(marker):
            st["done_before"] += 1
            st["counts"][f"{y}-{m:02d}"] = json.load(open(marker))
            continue
        for attempt in range(3):
            try:
                c = write_month(cache, y, m, read_zip(fetch(y, m), clock), clock)
                os.makedirs(os.path.dirname(marker), exist_ok=True)
                json.dump(c, open(marker, "w"))
                st["fetched"] += 1
                st["counts"][f"{y}-{m:02d}"] = c
                log(f"{y}-{m:02d}: {c['ticks']} ticks, {c['hours_with_ticks']}/{c['hours']} hours with ticks")
                break
            except Exception as e:                                   # network or format: retry twice, then list it
                log(f"{y}-{m:02d}: attempt {attempt + 1} failed: {type(e).__name__}: {str(e)[:200]}")
                sleep(30.0 * (attempt + 1))
        else:
            st["failed"].append(f"{y}-{m:02d}")
        sleep(pause)
    return st


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("download",))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--start", default="2010-01")
    ap.add_argument("--end", default="2019-12")
    ap.add_argument("--pause", type=float, default=3.0)
    ap.add_argument("--clock", choices=CLOCKS, default="fixed_est")
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        print("refusing: the cache must be outside the repository (raw data is never committed)")
        return 2
    st = download(a.cache, a.start, a.end, a.pause, clock=a.clock)
    print(json.dumps({k: v for k, v in st.items() if k != "counts"}))
    return 0 if not st["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
