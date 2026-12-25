"""Do two price feeds give the same sweep alerts? Detection only: no outcome, win rate or result is read (docs/PROPOSAL_ALERT_FEED.md).

  python audit/tools/feed_side_by_side.py --store <market-data checkout> [--oanda <bars.json>] [--from 2026-11-23] [--to 2026-12-24T18:45]

Both feeds go through quantum/sweeps.py detect(), the rule behind the phone's sweep alerts, on 15m bars with 30m / 1h / 4h levels.
  A  Twelve Data against COMEX futures over the whole period (the store holds both). A constant futures premium does not matter: a wick
     is compared with a level of its own series. Futures have their own wicks, so A overstates the disagreement between spot feeds.
  B  Twelve Data against the live OANDA stream, for the hours in --oanda (the relay keeps 12 hours of 5-minute candles). The history
     before those hours stays Twelve Data for both, as it would on the day of a change.
Prints aggregates only. Vendor bars are never written."""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from quantum import holidays, sweeps as S  # noqa: E402
from quantum.data import sources  # noqa: E402

COLS = ["open", "high", "low", "close"]
BAR = 900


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


def events(b15: pd.DataFrame, b30: pd.DataFrame, h1: pd.DataFrame, t0: int, t1: int) -> list[dict]:
    hi = {"30m": arrays(b30), "1h": arrays(h1), "4h": arrays(sources.resample_ny_session(h1.assign(volume=0.0), 4)[COLS].dropna())}
    return [e for e in S.detect(arrays(b15), hi) if t0 <= e["t"] < t1]


def margin(e: dict) -> float:
    """How close the call was: the smaller of the wick's reach beyond the level and the close's distance back inside, in $."""
    return min(abs(e["wick"] - e["ref"]), abs(e["close"] - e["ref"]))


def compare(a: list[dict], b: list[dict]) -> dict:
    """a's events found by b on the same 15m bar and side, on a neighbouring bar, or not at all."""
    kb = {(e["t"], e["side"]) for e in b}
    same = [e for e in a if (e["t"], e["side"]) in kb]
    near = [e for e in a if (e["t"], e["side"]) not in kb and {(e["t"] - BAR, e["side"]), (e["t"] + BAR, e["side"])} & kb]
    alone = [e for e in a if e not in same and e not in near]
    med = lambda x: round(float(np.median([margin(e) for e in x])), 2) if x else None  # noqa: E731
    return {"events": len(a), "same_bar": len(same), "next_bar": len(near), "not_found": len(alone), "margin_same": med(same), "margin_not_found": med(alone)}


def splice(base: pd.DataFrame, new: pd.DataFrame, rule: str) -> pd.DataFrame:
    """base with the bars that `new` (5-minute candles) covers completely replaced by them."""
    n = int(pd.Timedelta(rule) / pd.Timedelta("5min"))
    g = new.resample(rule)
    agg = g.agg({"open": "first", "high": "max", "low": "min", "close": "last"})[g["close"].count() == n]
    return pd.concat([base[~base.index.isin(agg.index)], agg[agg.index.isin(base.index)]]).sort_index()


def oanda_part(td: dict, path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        bars = json.load(f)
    m5 = pd.DataFrame(bars, columns=["t", "o", "h", "l", "c"]).set_axis(["t", *COLS], axis=1)
    m5 = clean(m5.set_index(pd.to_datetime(m5.pop("t"), unit="s", utc=True)).astype(float))
    oa = {k: splice(td[k], m5, r) for k, r in (("15m", "15min"), ("30m", "30min"), ("1h", "60min"))}
    n = m5["close"].resample("15min").count()
    full = n.index[(n == 3) & n.index.isin(td["15m"].index)]                  # the 15m bars the stream covers completely
    t0, t1 = int(full[0].timestamp()), int(full[-1].timestamp()) + BAR
    d = (oa["15m"] - td["15m"]).loc[full]
    ea, eb = events(td["15m"], td["30m"], td["1h"], t0, t1), events(oa["15m"], oa["30m"], oa["1h"], t0, t1)
    q = lambda c, p: round(float(d[c].abs().quantile(p)), 2)  # noqa: E731
    return {"from": str(full[0]), "to": str(full[-1] + pd.Timedelta(BAR, "s")), "bars": len(d),
            "abs_diff": {c: {"median": q(c, .5), "p95": q(c, .95), "max": q(c, 1)} for c in ("high", "low", "close")},
            "twelve_in_oanda": compare(ea, eb), "oanda_in_twelve": compare(eb, ea)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", required=True)
    ap.add_argument("--oanda")
    ap.add_argument("--from", dest="a", default="2026-11-23")
    ap.add_argument("--to", dest="b", default="2026-12-24T18:45")
    x = ap.parse_args(argv)
    t0, t1 = (int(pd.Timestamp(v, tz="UTC").timestamp()) for v in (x.a, x.b))
    start = pd.Timestamp(t0 - 30 * 86400, unit="s", tz="UTC")                 # a month of levels before the first counted bar
    m5 = sources.repair_reopen(load(x.store, "XAU_USD_5m").loc[start:], 300)
    td = {k: sources.repair_reopen(load(x.store, f"XAU_USD_{n}").loc[start:], sec, m5)      # as the pipeline repairs the first bar of a session
          for k, n, sec in (("15m", "15m", 900), ("30m", "30m", 1800), ("1h", "60m", 3600))}
    gc = {k: load(x.store, f"GC_F_{n}").loc[start:] for k, n in (("15m", "15m"), ("30m", "30m"), ("1h", "60m"))}
    out = {"period": [x.a, x.b], "bars_15m": {"twelve": int((secs(td["15m"]) >= t0).sum()), "futures": int((secs(gc["15m"]) >= t0).sum())}}
    both = set(secs(td["15m"])) & set(secs(gc["15m"]))                        # Yahoo has no bar for some quiet quarters
    ea, eg = ([e for e in events(d["15m"], d["30m"], d["1h"], t0, t1) if e["t"] in both] for d in (td, gc))
    out["A"] = {"twelve_in_futures": compare(ea, eg), "futures_in_twelve": compare(eg, ea)}
    if x.oanda:
        out["B"] = oanda_part(td, x.oanda)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
