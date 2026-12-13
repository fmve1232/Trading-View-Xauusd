"""QPEE-SW1: which clock do HistData's time stamps really use? A data check (no event, feature or outcome), run on
GitHub Actions after the data gate failed its UTC / DST check (research/results/qpee_sw1_gate.json, 2026-12-11).

The cache holds HistData times converted as fixed EST (UTC = stamp + 5 h, HistData's FAQ). Two anchors decide:
(1) US data released at 08:30 New York time (DST-aware: 12:30 UTC in summer, 13:30 UTC in winter) moves gold; the
    minute of the largest one-minute move between 11:00 and 15:59 UTC on weekdays clusters on the release minute;
(2) GC futures daily closes (Yahoo, daily bars requested by date) line up with the right clock at lag 0.
For each candidate clock -- 'fixed_est' (as cached) and 'new_york' (stamps are New York local time: in New York summer
time UTC = stamp + 4 h, i.e. one hour earlier than cached) -- it reports where the release minute lands by season and
the daily-close agreement. Pre-stated rule: the right clock puts the summer peak at 12:30 UTC and the winter peak at
13:30 UTC, and its daily returns line up best at lag 0. Counts and correlations only.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from . import qpee_sw1 as M
from . import qpee_sweep_data as D


def gc_daily(start: str = "2009-12-01", end: str = "2020-01-01") -> pd.Series:
    import requests
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(pd.Timestamp(end, tz="UTC").timestamp())
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F",
                     params={"period1": p1, "period2": p2, "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0 (research)"}, timeout=60)
    j = r.json()["chart"]["result"][0]
    ts = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(M.NY)
    s = pd.Series(j["indicators"]["quote"][0]["close"], index=ts).dropna().astype(float)
    gc_daily.stamp_hours_ny = {int(k): int(v) for k, v in pd.Series(ts.hour).value_counts().items()}
    # a daily futures bar is labelled by the New York date of its timestamp (Yahoo stamps the session's date)
    d = s.index.tz_localize(None).normalize()
    return pd.Series(s.to_numpy(), index=((d - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).to_numpy())


def shifted(idx: pd.DatetimeIndex, clock: str) -> pd.DatetimeIndex:
    """UTC under a clock: as cached (fixed EST), or one hour earlier in New York summer time (New York local)."""
    if clock == "fixed_est":
        return idx
    summer = M._ny_summer(idx - pd.Timedelta(hours=1))
    return idx - pd.to_timedelta(np.where(summer, 3600, 0), unit="s")


def release_minutes(m: pd.DataFrame, idx: pd.DatetimeIndex) -> dict:
    t = idx
    mc = m["mc"].to_numpy()
    step = np.r_[0, np.diff(t.as_unit("s").asi8)]
    r = np.abs(np.r_[0, np.diff(np.log(mc))])
    r[step != 60] = 0.0
    tod = t.hour * 60 + t.minute
    win = (tod >= 11 * 60) & (tod < 16 * 60) & (t.dayofweek < 5)
    summer = M._ny_summer(t)
    day = t.normalize()
    df = pd.DataFrame({"r": r, "tod": tod, "summer": summer, "day": day})[win]
    top = df.loc[df.groupby("day")["r"].idxmax()]
    out = {}
    for lab, s_ in (("ny_summer", True), ("ny_winter", False)):
        g = top[top["summer"] == s_]
        vc = g["tod"].value_counts().head(5)
        mean_r = df[df["summer"] == s_].groupby("tod")["r"].mean().sort_values(ascending=False).head(5)
        hm = lambda x: f"{int(x) // 60:02d}:{int(x) % 60:02d}"  # noqa: E731
        out[lab] = {"days": int(len(g)),
                    "top_minute_counts": {hm(k): int(v) for k, v in vc.items()},
                    "highest_mean_abs_move_minutes": [hm(k) for k in mean_r.index]}
    return out


def daily_check(m: pd.DataFrame, idx: pd.DatetimeIndex, gc: pd.Series) -> dict:
    td = M.trading_date(idx)
    dk = pd.Series(m["mc"].to_numpy(), index=td).groupby(level=0).last()
    j = pd.concat([dk.rename("hd"), gc.rename("gc")], axis=1, join="inner").dropna()
    rr = np.log(j).diff().dropna()
    lag = {L: round(float(rr["hd"].corr(rr["gc"].shift(L))), 4) for L in (-1, 0, 1)}
    return {"days": int(len(j)), "median_abs_pct_diff": round(float((j["hd"] / j["gc"] - 1).abs().median() * 100), 3),
            "return_corr_by_lag_days": lag, "best_lag_days": max(lag, key=lag.get)}


def run(cache: str) -> dict:
    m = D.load_minutes(cache, list(range(2010, 2020)))
    try:
        gc = gc_daily()
        gc_note = f"{len(gc)} daily bars; New York hour of Yahoo's stamps: {gc_daily.stamp_hours_ny}"
    except Exception as e:                                     # reported, never silent
        gc, gc_note = None, f"GC daily download failed: {type(e).__name__}: {e}"
    res = {"registration": "QPEE-SW1", "kind": "clock check (data only)", "code_sha256": M.code_hash(),
           "minutes": int(len(m)), "gc": gc_note, "clocks": {}}
    for clock in ("fixed_est", "new_york"):
        idx = shifted(m.index, clock)
        c = {"release_minute": release_minutes(m, idx)}
        if gc is not None:
            c["gc_daily"] = daily_check(m, idx, gc)
        s, w = c["release_minute"]["ny_summer"], c["release_minute"]["ny_winter"]
        top_s = next(iter(s["top_minute_counts"]), None)
        top_w = next(iter(w["top_minute_counts"]), None)
        c["matches_rule"] = bool(top_s == "12:30" and top_w == "13:30" and
                                 (gc is None or c["gc_daily"]["best_lag_days"] == 0))
        res["clocks"][clock] = c
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = run(a.cache)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
