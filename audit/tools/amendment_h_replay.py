"""Amendment H impact replay (read-only; reports, selects nothing): the engine with Twelve Data's UTC-day daily bars
(before) against the engine with daily bars rebuilt on the New York 17:00 session (D-18, after), on one store COPY.

  python3 audit/tools/amendment_h_replay.py <store copy> [--now 2026-12-02T09:46Z]

Per timeframe: signal flags, the 1D trend score, signal bars whose entry / SL / TP changed, reference-plan TP1. Then a
look-ahead check of the new daily path: the engine run on the data as it stood 3 days before the end must give, bar for
bar, the same rows as the full run for every bar closed by then. Network calls are refused; nothing is written."""
import argparse
import os
import sys

import numpy as np
import pandas as pd

os.environ.setdefault("TWELVEDATA_API_KEY", "offline-replay")
import requests  # noqa: E402


def _off(*a, **k):
    raise requests.ConnectionError("replay: network disabled")


requests.Session.request = lambda self, *a, **k: _off()
requests.get = requests.post = _off
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from quantum import engine  # noqa: E402
from quantum.config import DEFAULT  # noqa: E402
from quantum.data import market as mk  # noqa: E402

ROWS = ("plan_entry", "plan_sl", "plan_tp1", "plan_tp2", "plan_tp3")


def _num(r, k):
    return np.nan_to_num(np.asarray(r.rows[k], float))


def compare(dl, tf, now):
    new = mk.build_market(tf, dl, now=now)
    keep = mk.ny_daily
    mk.ny_daily = lambda d1, h: d1                      # the engine before Amendment H
    try:
        old = mk.build_market(tf, dl, now=now)
    finally:
        mk.ny_daily = keep
    r0, r1 = engine.run(old, DEFAULT), engine.run(new, DEFAULT)
    sig = np.asarray(r0.rows["should_buy"], bool) | np.asarray(r0.rows["should_sell"], bool)
    chg = np.zeros(len(sig), bool)
    for k in ROWS:
        chg |= np.abs(_num(r0, k) - _num(r1, k)) > 1e-9
    return {"tf": tf, "bars": len(sig), "signal_bars": int(sig.sum()),
            "buy_changed": int(np.sum(np.asarray(r0.rows["should_buy"]) != np.asarray(r1.rows["should_buy"]))),
            "sell_changed": int(np.sum(np.asarray(r0.rows["should_sell"]) != np.asarray(r1.rows["should_sell"]))),
            "d_score_changed": int(np.sum(r0.F["htf_scores"]["D"] != r1.F["htf_scores"]["D"])),
            "signal_levels_changed": int(np.sum(sig & chg)),
            "tp1_changed": int(np.sum(np.abs(_num(r0, "plan_tp1") - _num(r1, "plan_tp1")) > 1e-9))}


def _cut(dl, t):
    """The downloads as they stood at t: every bar that had closed by then (bar length from the frame's own step)."""
    def trim(df):
        if df is None or not len(df):
            return df
        ix = pd.DatetimeIndex(df.index)
        step = pd.Series(ix).diff().median() if len(ix) > 1 else pd.Timedelta(hours=1)
        return df[ix + step <= t]
    out = mk.Downloads(**{**dl.__dict__})
    out.prim = {k: trim(v) for k, v in dl.prim.items()}
    out.gc = {k: trim(v) for k, v in dl.gc.items()}
    out.chart_ext = {k: trim(v) for k, v in dl.chart_ext.items()}
    out.macro = {k: trim(v) for k, v in dl.macro.items()}
    return out


def lookahead(dl, tf, now, days=3):
    t = pd.Timestamp(now) - pd.Timedelta(days=days)
    full = engine.run(mk.build_market(tf, dl, now=now), DEFAULT)
    part = engine.run(mk.build_market(tf, _cut(dl, t), now=t.to_pydatetime()), DEFAULT)
    n = len(part.rows["should_buy"])
    bad = 0
    for k in ("should_buy", "should_sell", *ROWS, "tq", "conf", "bull", "bear"):
        a, b = np.asarray(part.rows[k]), np.asarray(full.rows[k])[:n]
        bad += int(np.sum(np.abs(np.nan_to_num(a.astype(float)) - np.nan_to_num(b.astype(float))) > 1e-9))
    d = int(np.sum(part.F["htf_scores"]["D"] != full.F["htf_scores"]["D"][:n]))
    return {"tf": tf, "bars": n, "row_differences": bad, "d_score_differences": d}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("store")
    ap.add_argument("--now", default=None)
    a = ap.parse_args(argv)
    now = (pd.Timestamp(a.now) if a.now else pd.Timestamp.now(tz="UTC")).tz_convert("UTC").to_pydatetime()
    dl = mk.download_all(a.store, ("5m", "15m", "30m", "60m"))
    for tf in ("15m", "30m", "1h", "4h"):
        print(compare(dl, tf, now))
    for tf in ("15m", "1h"):
        print("look-ahead", lookahead(dl, tf, now))


if __name__ == "__main__":
    main()
