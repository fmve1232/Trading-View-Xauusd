"""QPEE-SW1 data (research/registrations/QPEE-SW1.json): Dukascopy XAUUSD ticks, 2010-2019, into a LOCAL cache.

RESEARCH ONLY: never imported by production. The raw hour files and the minute bars stay in a cache directory OUTSIDE
the repository and are never committed or published: Dukascopy's terms restrict redistribution; only aggregate study
results are committed.

Polite by design: one request at a time, an adaptive pause between requests, a growing back-off when the server refuses
(HTTP 429 / 202 / 403 / 503), and a stop after repeated refusals. It never tries to get round a refusal (no other host,
no disguised client, no parallel requests). It resumes where it stopped: files already in the cache are not fetched again.

  python -m quantum.research.qpee_sweep_data download --cache <dir> [--start 2010-01-03] [--end 2019-12-31] [--max-hours N]
  python -m quantum.research.qpee_sweep_data minutes  --cache <dir> --year 2010
  python -m quantum.research.qpee_sweep_data status   --cache <dir>

File format (Dukascopy .bi5): LZMA-compressed records of 20 bytes, big-endian: milliseconds from the hour's start (uint32),
ask and bid (uint32, price x 1000 for XAUUSD), ask and bid volume (float32). An hour with no quotes is an empty file.
"""
from __future__ import annotations

import argparse
import json
import lzma
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from functools import lru_cache

import numpy as np
import pandas as pd

URL = "https://datafeed.dukascopy.com/datafeed/XAUUSD/{y:04d}/{m0:02d}/{d:02d}/{h:02d}h_ticks.bi5"
DIVISOR = 1000.0                       # verified on a 2015-05-04 10:00 UTC file: ask 1183.439, bid 1183.139
REC = np.dtype([("ms", ">u4"), ("ask", ">u4"), ("bid", ">u4"), ("avol", ">f4"), ("bvol", ">f4")])
UA = "qpee-sw1-research/1.0"
REFUSED = (202, 403, 429, 503)
START, END = "2010-01-03", "2019-12-31"


# ------------------------------------------------------------------------------------------------ hours and paths
def trading_hours(start: str = START, end: str = END) -> pd.DatetimeIndex:
    """Every UTC hour from start to end (inclusive days) except when spot gold is shut: Friday from 22:00, all Saturday,
    Sunday before 21:00 (generous on both sides: an hour with no quotes is simply an empty file)."""
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC") + pd.Timedelta(hours=23), freq="h")
    dow, hr = idx.dayofweek, idx.hour
    shut = ((dow == 4) & (hr >= 22)) | (dow == 5) | ((dow == 6) & (hr < 21))
    return idx[~shut]


def url_for(ts: pd.Timestamp) -> str:
    return URL.format(y=ts.year, m0=ts.month - 1, d=ts.day, h=ts.hour)        # Dukascopy months are 0-based


def path_for(cache: str, ts: pd.Timestamp) -> str:
    return os.path.join(cache, "raw", f"{ts.year:04d}", f"{ts.month:02d}", f"{ts.day:02d}", f"{ts.hour:02d}h.bi5")


# ------------------------------------------------------------------------------------------------ decoding
def decode(blob: bytes, hour_start_ms: int) -> dict:
    """Ticks of one hour file: t (epoch ms), bid, ask (USD), bvol, avol. An empty blob gives empty arrays."""
    if not blob:
        raw = b""
    else:
        raw = lzma.decompress(blob)
    if len(raw) % REC.itemsize:
        raise ValueError(f"truncated .bi5 payload: {len(raw)} bytes")
    r = np.frombuffer(raw, dtype=REC)
    return {"t": hour_start_ms + r["ms"].astype(np.int64), "ask": r["ask"].astype(np.float64) / DIVISOR,
            "bid": r["bid"].astype(np.float64) / DIVISOR, "avol": r["avol"].astype(np.float64),
            "bvol": r["bvol"].astype(np.float64)}


def encode(t_ms_from_hour, ask, bid, avol, bvol) -> bytes:
    """The inverse of decode (tests and synthetic data only)."""
    r = np.zeros(len(ask), dtype=REC)
    r["ms"], r["ask"], r["bid"] = t_ms_from_hour, np.round(np.asarray(ask) * DIVISOR), np.round(np.asarray(bid) * DIVISOR)
    r["avol"], r["bvol"] = avol, bvol
    return lzma.compress(r.tobytes(), format=lzma.FORMAT_ALONE) if len(r) else b""


@lru_cache(maxsize=1024)
def hour_ticks(cache: str, ts_iso: str) -> dict | None:
    """Ticks of one cached hour (None if the hour was never fetched)."""
    ts = pd.Timestamp(ts_iso)
    p = path_for(cache, ts)
    if not os.path.exists(p):
        return None
    with open(p, "rb") as f:
        return decode(f.read(), int(ts.timestamp() * 1000))


# ------------------------------------------------------------------------------------------------ fetching
def _context():
    ca = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    return ssl.create_default_context(cafile=ca) if ca and os.path.exists(ca) else ssl.create_default_context()


def http_get(url: str, timeout: float = 60.0) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_context()) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, TimeoutError, OSError):
        return -1, b""


def download(cache: str, start: str = START, end: str = END, pause: float = 1.0, pause_min: float = 0.5,
             pause_max: float = 10.0, max_refusals: int = 8, max_hours: int | None = None, get=http_get,
             sleep=time.sleep, log=print) -> dict:
    """Fetch every trading hour not yet in the cache. Returns counts; also writes <cache>/_progress.json."""
    todo = [ts for ts in trading_hours(start, end) if not os.path.exists(path_for(cache, ts))]
    if max_hours is not None:
        todo = todo[:max_hours]
    st = {"todo": len(todo), "fetched": 0, "empty": 0, "refused": 0, "errors": 0, "stopped": None}
    in_row, backoff = 0, 60.0
    t0 = time.time()
    for n, ts in enumerate(todo):
        while True:
            code, body = get(url_for(ts))
            if code == 200 or code == 404:
                p = path_for(cache, ts)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                tmp = p + ".part"
                with open(tmp, "wb") as f:
                    f.write(body if code == 200 else b"")
                os.replace(tmp, p)
                st["fetched" if body else "empty"] += 1
                in_row, backoff = 0, 60.0
                pause = max(pause_min, pause * 0.95)
                break
            if code in REFUSED:
                st["refused"] += 1
                in_row += 1
                pause = min(pause_max, pause * 2.0)
                if in_row > max_refusals:
                    st["stopped"] = f"{in_row} refusals in a row (last HTTP {code}) at {ts.isoformat()}"
                    break
                log(f"refused (HTTP {code}) at {ts.isoformat()}: waiting {backoff:.0f} s")
                sleep(backoff)
                backoff = min(backoff * 2.0, 1800.0)
                continue
            st["errors"] += 1                       # network error or other status: retry after a pause, counted
            if st["errors"] > 50 + n // 20:
                st["stopped"] = f"too many network errors (last {code}) at {ts.isoformat()}"
                break
            sleep(min(pause_max, 5.0))
        if st["stopped"]:
            break
        if n % 200 == 0 or n == len(todo) - 1:
            done = st["fetched"] + st["empty"]
            rate = done / max(time.time() - t0, 1e-9)
            st.update(done=done, per_hour=round(rate * 3600), last=ts.isoformat(), pause=round(pause, 2))
            os.makedirs(cache, exist_ok=True)
            with open(os.path.join(cache, "_progress.json"), "w") as f:
                json.dump(st, f)
            log(f"{done}/{len(todo)} hours  ({st['per_hour']}/h, refused {st['refused']}, last {ts.isoformat()})")
        sleep(pause)
    st["done"] = st["fetched"] + st["empty"]
    os.makedirs(cache, exist_ok=True)
    with open(os.path.join(cache, "_progress.json"), "w") as f:
        json.dump(st, f)
    return st


# ------------------------------------------------------------------------------------------------ minute bars
COLS = ("mo", "mh", "ml", "mc", "bo", "bh", "bl", "bc", "ao", "ah", "al", "ac", "n", "bvol", "avol")


def minutes_from_ticks(tk: dict) -> dict:
    """1-minute bars of mid, bid and ask (open, high, low, close), tick count and volume sums, from one hour's ticks."""
    if not len(tk["t"]):
        return {"t": np.zeros(0, np.int64), **{c: np.zeros(0) for c in COLS}}
    m = tk["t"] // 60000
    u, start = np.unique(m, return_index=True)
    end = np.r_[start[1:], len(m)]
    mid = (tk["bid"] + tk["ask"]) / 2
    out = {"t": u * 60}
    for pre, x in (("m", mid), ("b", tk["bid"]), ("a", tk["ask"])):
        out[pre + "o"], out[pre + "c"] = x[start], x[end - 1]
        out[pre + "h"], out[pre + "l"] = np.maximum.reduceat(x, start), np.minimum.reduceat(x, start)
    out["n"] = (end - start).astype(float)
    out["bvol"], out["avol"] = np.add.reduceat(tk["bvol"], start), np.add.reduceat(tk["avol"], start)
    return out


def build_minutes(cache: str, year: int) -> str:
    """<cache>/min/<year>.npz from the cached hours of that year (hours never fetched are listed, not invented)."""
    parts, missing = [], []
    for ts in trading_hours(f"{year}-01-01", f"{year}-12-31"):
        tk = hour_ticks(cache, ts.isoformat())
        if tk is None:
            missing.append(ts.isoformat())
            continue
        parts.append(minutes_from_ticks(tk))
    out = {k: np.concatenate([p[k] for p in parts]) if parts else np.zeros(0) for k in ("t",) + COLS}
    os.makedirs(os.path.join(cache, "min"), exist_ok=True)
    p = os.path.join(cache, "min", f"{year}.npz")
    np.savez_compressed(p, missing=np.array(missing), **out)
    return p


def load_minutes(cache: str, years) -> pd.DataFrame:
    frames = []
    for y in years:
        z = np.load(os.path.join(cache, "min", f"{y}.npz"))
        frames.append(pd.DataFrame({c: z[c] for c in COLS}, index=pd.to_datetime(z["t"], unit="s", utc=True)))
    return pd.concat(frames).sort_index() if frames else pd.DataFrame(columns=COLS)


def status(cache: str, start: str = START, end: str = END) -> dict:
    hrs = trading_hours(start, end)
    have = np.array([os.path.exists(path_for(cache, ts)) for ts in hrs])
    years = pd.Series(have, index=hrs.year).groupby(level=0).agg(["sum", "count"])
    return {"hours": int(len(hrs)), "cached": int(have.sum()),
            "by_year": {int(y): {"cached": int(r["sum"]), "of": int(r["count"])} for y, r in years.iterrows()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("download", "minutes", "status"))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--start", default=START)
    ap.add_argument("--end", default=END)
    ap.add_argument("--year", type=int)
    ap.add_argument("--max-hours", type=int, default=None)
    ap.add_argument("--pause", type=float, default=1.0)
    a = ap.parse_args(argv)
    if os.path.abspath(a.cache).startswith(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))):
        print("refusing: the cache must be outside the repository (Dukascopy data is never committed)")
        return 2
    if a.cmd == "download":
        print(json.dumps(download(a.cache, a.start, a.end, pause=a.pause, max_hours=a.max_hours)))
    elif a.cmd == "minutes":
        print(build_minutes(a.cache, a.year))
    else:
        print(json.dumps(status(a.cache, a.start, a.end), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
