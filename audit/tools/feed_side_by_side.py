"""Do two price feeds give the same sweep and breakout alerts? Detection only: no outcome, win rate or result is read
(docs/PROPOSAL_ALERT_FEED.md).

  python audit/tools/feed_side_by_side.py --store <market-data checkout> [--live <bars.json>] [--from 2026-11-23] [--to <UTC>]

Every feed goes through the phone's own rules: quantum/sweeps.py detect() on 15m bars with 30m / 1h / 4h levels, and quantum/breakouts.py
detect() on 15m, 30m, 1h and 4h bars.
  A  Twelve Data against COMEX futures over the whole period (the store holds both). A constant futures premium does not matter: a wick
     is compared with a level of its own series. Futures have their own wicks, so A overstates the disagreement between spot feeds.
  B  Twelve Data, the live OANDA stream and the cTrader demo feed against each other, for the hours in --live (the relay keeps 12 hours of
     5-minute candles). Only 15m bars that all of them cover completely are counted. The history before those hours stays Twelve Data for
     every feed, as it would on the day of a change. Sweeps and breakouts need levels, so a change of feed shows its full effect only later.
Prints aggregates only. Vendor bars are never written."""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from quantum import breakouts as B, holidays, sweeps as S  # noqa: E402
from quantum.data import sources  # noqa: E402

COLS = ["open", "high", "low", "close"]
BAR = 900
TFS = {"15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
NAMES = {"oanda": "OANDA stream", "ctrader": "cTrader demo"}


def load(store: str, name: str) -> pd.DataFrame:
    d = os.path.join(store, name)
    df = pd.concat([pd.read_csv(os.path.join(d, f), index_col=0, parse_dates=True) for f in sorted(os.listdir(d)) if f.endswith(".csv")])
    df.index = pd.DatetimeIndex(pd.to_datetime(df.index, utc=True))
    return clean(df[~df.index.duplicated(keep="last")].sort_index()[COLS].dropna())


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = sources.trading_week_only(sources.drop_offgrid(df))
    return df[[holidays.shut(t) is None for t in secs(df)]]


def secs(df: pd.DataFrame) -> np.ndarray:
    return df.index.as_unit("s").asi8


def arrays(df: pd.DataFrame) -> dict:
    return {"t": secs(df), **{k[0]: df[k].to_numpy(float) for k in COLS}}


def four_h(h1: pd.DataFrame) -> pd.DataFrame:
    return sources.resample_ny_session(h1.assign(volume=0.0), 4)[COLS].dropna()


def events(d: dict, t0: int, t1: int) -> list[dict]:
    """The sweep alerts of the 15m bars that open in t0 .. t1."""
    hi = {"30m": arrays(d["30m"]), "1h": arrays(d["1h"]), "4h": arrays(four_h(d["1h"]))}
    return [{**e, "sec": BAR} for e in S.detect(arrays(d["15m"]), hi) if t0 <= e["t"] < t1]


def breaks(d: dict, t0: int, t1: int) -> list[dict]:
    """The breakouts found on the bars of each timeframe that close in t0 .. t1."""
    out = []
    for tf, sec in TFS.items():
        x = arrays(four_h(d["1h"]) if tf == "4h" else d[tf])
        out += [{**e, "side": (sec, e["dir"]), "sec": sec} for e in B.detect(x["t"], x["o"], x["h"], x["l"], x["c"], sec)[0] if t0 < e["t_close"] <= t1]
    return out


def margin(e: dict) -> float:
    """How close the call was: the smaller of the wick's reach beyond the level and the close's distance back inside, in $."""
    return min(abs(e.get("wick", e["close"]) - e["ref"]), abs(e["close"] - e["ref"]))


def compare(a: list[dict], b: list[dict]) -> dict:
    """a's events found by b on the same 15m bar and side, on a neighbouring bar, or not at all."""
    kb = {(e["t"], e["side"]) for e in b}
    same = [e for e in a if (e["t"], e["side"]) in kb]
    near = [e for e in a if (e["t"], e["side"]) not in kb and {(e["t"] - e["sec"], e["side"]), (e["t"] + e["sec"], e["side"])} & kb]
    alone = [e for e in a if e not in same and e not in near]
    med = lambda x: round(float(np.median([margin(e) for e in x])), 2) if x else None  # noqa: E731
    return {"events": len(a), "same_bar": len(same), "next_bar": len(near), "not_found": len(alone), "margin_same": med(same), "margin_not_found": med(alone)}


def splice(base: pd.DataFrame, new: pd.DataFrame, rule: str) -> pd.DataFrame:
    """base with the bars that `new` (5-minute candles) covers completely replaced by them."""
    n = int(pd.Timedelta(rule) / pd.Timedelta("5min"))
    g = new.resample(rule)
    agg = g.agg({"open": "first", "high": "max", "low": "min", "close": "last"})[g["close"].count() == n]
    return pd.concat([base[~base.index.isin(agg.index)], agg[agg.index.isin(base.index)]]).sort_index()


def m5_frame(bars: list) -> pd.DataFrame:
    x = pd.DataFrame(bars, columns=["t", "o", "h", "l", "c"]).set_axis(["t", *COLS], axis=1)
    return clean(x.set_index(pd.to_datetime(x.pop("t"), unit="s", utc=True)).astype(float))


def full_bars(m5: pd.DataFrame) -> pd.DatetimeIndex:
    n = m5["close"].resample("15min").count()
    return n.index[n == 3]


def live_part(td: dict, path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        live = {k: m5_frame(v) for k, v in json.load(f).items() if v}
    full = td["15m"].index                                                     # the 15m bars that every feed covers completely
    for m in live.values():
        full = full.intersection(full_bars(m))
    t0, t1 = int(full[0].timestamp()), int(full[-1].timestamp()) + BAR
    F = {"twelve": td, **{k: {n: splice(td[n], m, r) for n, r in (("15m", "15min"), ("30m", "30min"), ("1h", "60min"))} for k, m in live.items()}}
    ev, bk = ({k: fn(d, t0, t1) for k, d in F.items()} for fn in (events, breaks))
    out: dict = {"from": str(full[0]), "to": str(full[-1] + pd.Timedelta(BAR, "s")), "bars": len(full), "feeds": list(F),
                 "sweeps": {k: len(v) for k, v in ev.items()}, "breakouts": {k: len(v) for k, v in bk.items()}, "pairs": {}}
    names = list(F)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = (F[b]["15m"] - F[a]["15m"]).loc[full]
            off = float(d["close"].median())                                   # shown apart; it matters only against levels from before the window
            q = lambda c, p: round(float((d[c] - off).abs().quantile(p)), 2)  # noqa: E731,B023
            out["pairs"][f"{a} / {b}"] = {"offset": round(off, 2), "abs_diff": {c: {"median": q(c, .5), "p95": q(c, .95), "max": q(c, 1)} for c in ("high", "low", "close")},
                                          "sweeps": [compare(ev[a], ev[b]), compare(ev[b], ev[a])], "breakouts": [compare(bk[a], bk[b]), compare(bk[b], bk[a])]}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", required=True)
    ap.add_argument("--live")
    ap.add_argument("--from", dest="a", default="2026-11-23")
    ap.add_argument("--to", dest="b", default=None, help="UTC; the last stored bar when left out")
    x = ap.parse_args(argv)
    t0 = int(pd.Timestamp(x.a, tz="UTC").timestamp())
    start = pd.Timestamp(t0 - 30 * 86400, unit="s", tz="UTC")                 # a month of levels before the first counted bar
    m5 = sources.repair_reopen(load(x.store, "XAU_USD_5m").loc[start:], 300)
    td = {k: sources.repair_reopen(load(x.store, f"XAU_USD_{n}").loc[start:], sec, m5)      # as the pipeline repairs the first bar of a session
          for k, n, sec in (("15m", "15m", 900), ("30m", "30m", 1800), ("1h", "60m", 3600))}
    gc = {k: load(x.store, f"GC_F_{n}").loc[start:] for k, n in (("15m", "15m"), ("30m", "30m"), ("1h", "60m"))}
    t1 = int(pd.Timestamp(x.b, tz="UTC").timestamp()) if x.b else int(secs(td["15m"])[-1]) + BAR
    out = {"period": [x.a, str(pd.Timestamp(t1, unit="s"))], "bars_15m": {"twelve": int((secs(td["15m"]) >= t0).sum()), "futures": int((secs(gc["15m"]) >= t0).sum())}}
    both = set(secs(td["15m"])) & set(secs(gc["15m"]))                        # Yahoo has no bar for some quiet quarters
    ea, eg = ([e for e in events(d, t0, t1) if e["t"] in both] for d in (td, gc))
    out["A"] = {"twelve_in_futures": compare(ea, eg), "futures_in_twelve": compare(eg, ea)}
    if x.live:
        out["B"] = live_part(td, x.live)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
