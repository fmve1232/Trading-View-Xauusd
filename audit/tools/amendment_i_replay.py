"""Amendment I impact replay (read-only; reports, selects nothing): the engine before Amendment I (a checkout of the
previous production commit) against the amended engine (this checkout), on one store COPY.

  python3 audit/tools/amendment_i_replay.py <store copy> --before <dir with the previous code> [--now 2026-12-03T19:49Z]

Each engine runs in its own process (its own `quantum` package), with every network call refused, and nothing is
written outside a temporary directory. Per timeframe it reports:
- signal flags gained and lost (should_buy / should_sell, and the arms' exec flags);
- signal bars whose entry, stop or targets change, and how many bars' plan EV changes (the cost inputs);
- macro votes changed, and the share of bars on which each macro series counts, before and after.
Then a look-ahead check of the amended engine: the data cut `--cut-days` before the end, as the store would have held it
then. The price series of the chart's own interval keeps only the bars closed by then (build_market drops the forming
one anyway); every other series keeps the bars OPENED by then, with the forming bar's values blanked (NaN), so anything
read from a value not yet final shows as a difference. Every bar closed by the cut must give the same rows as the full
run. The FRED series (DGS2, DFII10) are not in the store and cannot be fetched offline: the I2 change is covered by its
unit test, and this replay says so."""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

TFS = ("15m", "30m", "1h", "4h")
LEVELS = ("plan_entry", "plan_sl", "plan_tp1", "plan_tp2", "plan_tp3")
FLAGS = ("should_buy", "should_sell", "exec_buy", "exec_sell")
MACRO = ("dxy", "yld", "spx", "eur", "slv")
ROWS = (*FLAGS, *LEVELS, "plan_ev", "tq", "conf", "bull", "bear")
FEATS = ("macro_bull_votes", "macro_bear_votes", "macro_bull", "macro_bear", *(f"{m}_valid" for m in MACRO), "curve_2s10s")


def _offline():
    os.environ["TWELVEDATA_API_KEY"] = "offline-replay"
    import requests
    import urllib.request

    def _off(*a, **k):
        raise requests.ConnectionError("replay: network disabled")
    requests.Session.request = lambda self, *a, **k: _off()
    requests.get = requests.post = _off
    urllib.request.urlopen = _off


def _arr(x):
    a = np.asarray(x)
    if a.dtype == object:
        a = np.array([np.nan if v is None else v for v in a], dtype=float)
    return a.astype(float)


def _blank_forming(df, t):
    """The frame as the store held it at t: bars opened by t; the one still forming at t has its values blanked."""
    if df is None or not len(df):
        return df
    ix = pd.DatetimeIndex(df.index)
    step = pd.Series(ix).diff().median() if len(ix) > 1 else pd.Timedelta(hours=1)
    out = df[ix < t].copy()
    forming = pd.DatetimeIndex(out.index) + step > t
    out.loc[forming, :] = np.nan
    return out


def _closed(df, t):
    if df is None or not len(df):
        return df
    ix = pd.DatetimeIndex(df.index)
    step = pd.Series(ix).diff().median() if len(ix) > 1 else pd.Timedelta(hours=1)
    return df[ix + step <= t]


def _cut(dl, t, yint, mk):
    out = mk.Downloads(**{**dl.__dict__})
    out.prim = {k: (_closed(v, t) if k == yint else _blank_forming(v, t)) for k, v in dl.prim.items()}
    out.gc = {k: _blank_forming(v, t) for k, v in dl.gc.items()}
    out.chart_ext = {k: _blank_forming(v, t) for k, v in dl.chart_ext.items()}
    out.macro = {k: _blank_forming(v, t) for k, v in dl.macro.items()}
    out.daily = {k: _blank_forming(v, t) for k, v in dl.daily.items()}
    return out


def _one(r):
    d = {k: _arr(r.rows[k]) for k in ROWS}
    for k in FEATS:
        d[k] = _arr(r.F[k]) if k in r.F else np.full(len(d["tq"]), np.nan)
    d["epoch"] = np.asarray(pd.DatetimeIndex(r.F["index"]).asi8 // 10**9, dtype=float)
    return d


def dump(code, store, now, out, cut_days, lookahead_tfs):
    """Child process: run the engine of `code` on the store; save its rows (and, with cut_days, the cut runs)."""
    sys.path.insert(0, os.path.abspath(code))
    _offline()
    from quantum import engine
    from quantum.config import DEFAULT, ENGINE_VERSION
    from quantum.data import market as mk
    import quantum
    assert os.path.dirname(os.path.abspath(quantum.__file__)) == os.path.join(os.path.abspath(code), "quantum"), quantum.__file__
    now = pd.Timestamp(now).tz_convert("UTC").to_pydatetime()
    dl = mk.download_all(store, ("5m", "15m", "30m", "60m"))
    res = {"version": ENGINE_VERSION, "cost": [DEFAULT.spread_cost, DEFAULT.slippage_pts, DEFAULT.commission_l],
           "fred": {k: (dl.daily.get(k) is not None) for k in ("DGS2", "DFII10")}}
    arrays = {}
    for tf in TFS:
        for k, v in _one(engine.run(mk.build_market(tf, dl, now=now), DEFAULT)).items():
            arrays[f"{tf}|full|{k}"] = v
    if cut_days:
        t = pd.Timestamp(now) - pd.Timedelta(days=cut_days)
        for tf in lookahead_tfs:
            yint = "60m" if mk.TIMEFRAMES[tf].get("resample_from") == "1h" else mk.TIMEFRAMES[tf]["yahoo"]
            r = engine.run(mk.build_market(tf, _cut(dl, t, yint, mk), now=t.to_pydatetime()), DEFAULT)
            for k, v in _one(r).items():
                arrays[f"{tf}|cut|{k}"] = v
        res["cut_utc"] = t.isoformat()
    np.savez_compressed(out, **arrays)
    with open(out + ".json", "w") as f:
        json.dump(res, f)


def _run_child(code, store, now, cut_days, tfs, tmp):
    out = os.path.join(tmp, f"{abs(hash(code))}.npz")
    cmd = [sys.executable, os.path.abspath(__file__), store, "--dump", out, "--code", code, "--now", now,
           "--cut-days", str(cut_days), "--lookahead-tfs", ",".join(tfs)]
    subprocess.run(cmd, check=True, cwd=tmp)
    with open(out + ".json") as f:
        meta = json.load(f)
    return np.load(out), meta


def _neq(a, b):
    return np.abs(np.nan_to_num(a, nan=-1e18) - np.nan_to_num(b, nan=-1e18)) > 1e-9


def compare(B, A, tf):
    g = lambda D, k: D[f"{tf}|full|{k}"]  # noqa: E731
    assert np.array_equal(g(B, "epoch"), g(A, "epoch")), "bar index differs"
    out = {"tf": tf, "bars": int(len(g(A, "epoch")))}
    for k in FLAGS:
        b, a = g(B, k) > 0, g(A, k) > 0
        out[k] = {"before": int(b.sum()), "after": int(a.sum()), "gained": int((a & ~b).sum()), "lost": int((b & ~a).sum())}
    sig = (g(B, "should_buy") > 0) | (g(B, "should_sell") > 0) | (g(A, "should_buy") > 0) | (g(A, "should_sell") > 0)
    lev = np.zeros(len(sig), bool)
    for k in LEVELS:
        lev |= _neq(g(B, k), g(A, k))
    out["signal_bars"] = int(sig.sum())
    out["signal_bars_levels_changed"] = int((sig & lev).sum())
    out["bars_plan_ev_changed"] = int(_neq(g(B, "plan_ev"), g(A, "plan_ev")).sum())
    out["bars_tq_changed"] = int(_neq(g(B, "tq"), g(A, "tq")).sum())
    out["bars_macro_votes_changed"] = int((_neq(g(B, "macro_bull_votes"), g(A, "macro_bull_votes"))
                                           | _neq(g(B, "macro_bear_votes"), g(A, "macro_bear_votes"))).sum())
    out["bars_macro_side_changed"] = int((_neq(g(B, "macro_bull"), g(A, "macro_bull"))
                                          | _neq(g(B, "macro_bear"), g(A, "macro_bear"))).sum())
    out["macro_counts_pct"] = {m: [round(float(np.mean(g(B, f"{m}_valid") > 0)) * 100, 1),
                                   round(float(np.mean(g(A, f"{m}_valid") > 0)) * 100, 1)] for m in MACRO}
    return out


def lookahead(A, tf):
    full, cut = (lambda k: A[f"{tf}|full|{k}"]), (lambda k: A[f"{tf}|cut|{k}"])
    n = len(cut("epoch"))
    assert np.array_equal(cut("epoch"), full("epoch")[:n]), "cut index is not a prefix of the full index"
    diff = {k: int(_neq(cut(k), full(k)[:n]).sum()) for k in (*ROWS, *FEATS)}
    return {"tf": tf, "bars": n, "row_differences": sum(diff.values()), "by_field": {k: v for k, v in diff.items() if v}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("store")
    ap.add_argument("--before")
    ap.add_argument("--now", default=None)
    ap.add_argument("--cut-days", type=float, default=3.0)
    ap.add_argument("--lookahead-tfs", default="15m,1h")
    ap.add_argument("--dump")
    ap.add_argument("--code")
    a = ap.parse_args(argv)
    tfs = tuple(x for x in a.lookahead_tfs.split(",") if x)
    if a.dump:
        return dump(a.code, a.store, a.now, a.dump, a.cut_days, tfs)
    now = (pd.Timestamp(a.now) if a.now else pd.Timestamp.now(tz="UTC")).tz_convert("UTC").isoformat()
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    store = os.path.abspath(a.store)
    with tempfile.TemporaryDirectory() as tmp:
        B, mb = _run_child(os.path.abspath(a.before), store, now, a.cut_days, tfs, tmp)
        A, ma = _run_child(here, store, now, a.cut_days, tfs, tmp)
        print(json.dumps({"now": now, "before": mb, "after": ma}))
        for tf in TFS:
            print(json.dumps(compare(B, A, tf)))
        for tf in tfs:
            print("look-ahead after ", json.dumps(lookahead(A, tf)))
            print("look-ahead before", json.dumps(lookahead(B, tf)))


if __name__ == "__main__":
    main()
