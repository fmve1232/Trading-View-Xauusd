"""MT5 screenshot reconciliation, step 2 of 2: digitized MT5 candles (audit/tools/mt5_shot_digitize.js) against the stored
Twelve Data spot bars. Read-only; prints market prices only.

  python3 audit/tools/mt5_shot_reconcile.py --candles m15.json --bars XAU_USD_15m.csv --tf-min 15 \
      --last-bar-utc 2026-11-27T19:30 [--day 2026-11-27] [--search 8]

The last MT5 candle is matched to the Twelve Data bar opening at --last-bar-utc, and the alignment is then searched
--search bars either side: the shift with the smallest median |close difference| wins, so the broker's clock is read
from the data rather than assumed. Candles are placed by x position (bar spacing from the screenshot), so a gap in the
broker's bars (a holiday halt) shifts everything before it: restrict to one continuous session with --day.
Bodies (open / close) are compared; wick extremes in a compressed screenshot are not reliable and are not reported.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import sys
from datetime import datetime, timedelta, timezone


def pct(a, q):
    s = sorted(a)
    return round(s[round(q * (len(s) - 1))], 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candles", required=True)
    ap.add_argument("--bars", required=True)
    ap.add_argument("--tf-min", type=int, required=True)
    ap.add_argument("--last-bar-utc", required=True)
    ap.add_argument("--day")
    ap.add_argument("--search", type=int, default=8)
    ap.add_argument("--spacing", type=float, default=14.33)
    a = ap.parse_args(argv)
    with open(a.candles) as fh:
        d = json.load(fh)
    with open(a.bars) as fh:
        bars = {datetime.fromisoformat(r[0]): [float(x) for x in r[1:5]] for r in csv.reader(fh) if r and r[0][:1].isdigit()}
    c = d["candles"]
    lc = (c[-1]["x0"] + c[-1]["x1"]) / 2
    last = datetime.fromisoformat(a.last_bar_utc).replace(tzinfo=timezone.utc)
    step = timedelta(minutes=a.tf_min)
    best = None
    for s in range(-a.search, a.search + 1):
        lt = last + s * step
        pairs = []
        for x in c:
            t = lt + round(((x["x0"] + x["x1"]) / 2 - lc) / a.spacing) * step
            if t in bars and (not a.day or t.date().isoformat() == a.day):
                pairs.append((t, x, bars[t]))
        if len(pairs) >= 10:
            score = st.median(abs(x["c"] - b[3]) for _, x, b in pairs)
            if best is None or score < best[0]:
                best = (score, lt, pairs)
    if best is None:
        print("NOT RUN: fewer than 10 candles matched a stored bar")
        return 1
    _, lt, pairs = best
    dc = [x["c"] - b[3] for _, x, b in pairs]
    out = {"tool": "audit/tools/mt5_shot_reconcile.py", "mt5_last_bar_open_utc": lt.isoformat(), "bars": len(pairs),
           "mt5_minus_td_close_median": round(st.median(dc), 2), "abs_close_p50": pct([abs(v) for v in dc], .5),
           "abs_close_p90": pct([abs(v) for v in dc], .9), "abs_close_p95": pct([abs(v) for v in dc], .95),
           "within_1usd": sum(abs(v) <= 1 for v in dc), "within_2usd": sum(abs(v) <= 2 for v in dc),
           "axis_usd_per_px": d["axis"]["usd_per_px"], "axis_max_resid": d["axis"]["max_resid"],
           "price_lines": [{"colour": ln["col"], "price": ln["price"]} for ln in d["lines"]]}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
