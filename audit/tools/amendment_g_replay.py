"""Amendment G impact replay (audit/PREREGISTRATION.md): the old and the new engine on the same market-data store copy.

An impact report: it selects nothing. Amendment G ships as written whatever it shows, unless the replay shows a
malfunction (an error, missing ZN=F data, or look-ahead), which this script reports as FAIL.

    python3 audit/tools/amendment_g_replay.py --old <base checkout> --new <head checkout> --store <market-data clone> --out replay

Steps:
1. fetch   ZN=F hourly bars once from Yahoo with the NEW code and save them into the store copy (`ZN=F_60m`).
2. dump    each engine, in its own process, with every network fetch failing so both read the same stored bars; the
           store is cut to the bars that existed at the replay time. Per bar: macro score, votes, 10Y validity,
           correlation and momentum, the treatment arm's BUY / SELL signals, bias label and trade quality.
3. compare November's bars and every signal; a no-look-ahead check (the new engine at the replay time and two days
           earlier must agree on every bar both have); the 30 Nov 03:16:55 UTC moment the operator compared with
           TradingView. Markdown to <out>/REPLAY.md and stdout; JSON to <out>/replay.json.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

TFS = ("15m", "30m", "1h")
SNAPSHOT = "2026-11-30T03:16:55+00:00"
NOV = "2026-11-02T00:00:00+00:00"
HERE = os.path.abspath(__file__)

_PRELUDE = r'''
import json, os, sys
from datetime import datetime
import numpy as np, pandas as pd
sys.path.insert(0, CODE)
from quantum.data import sources, store, market as mk
from quantum.config import DEFAULT
from quantum.features import compute
from quantum import engine
NOW = pd.Timestamp(NOW_ISO)
def _no_net(*a, **k):
    raise sources.FetchError("offline replay")
sources.twelvedata = sources.yahoo = sources.fred = sources.cftc_gold_cot = _no_net
_load = store.load
def _cut(d, n):
    df = _load(d, n)
    if df is None or not len(df):
        return df
    ix = pd.DatetimeIndex(df.index)
    df = df.copy(); df.index = ix.tz_localize("UTC") if ix.tz is None else ix.tz_convert("UTC")
    return df[df.index <= NOW]
store.load = _cut
store.save = lambda *a, **k: None
os.environ["TWELVEDATA_API_KEY"] = "offline"
'''

_DUMP = _PRELUDE + r'''
dl = mk.download_all(STORE, ("5m", "15m", "30m", "60m"))
out = {"price_source": dl.price_source, "tfs": {}}
for tf in TFS:
    m = mk.build_market(tf, dl, NOW.to_pydatetime())
    F = compute(m, DEFAULT)
    r = engine.run(m, DEFAULT, "treatment", F)
    t = [int((x + pd.Timedelta(seconds=m.tf_sec)).timestamp()) for x in m.base.index]
    g = lambda k: [None if (v is None or (isinstance(v, float) and v != v)) else (float(v) if not isinstance(v, (bool, np.bool_)) else bool(v))
                   for v in np.asarray(F[k]).tolist()] if k in F else None
    rows = r.rows
    out["tfs"][tf] = {
        "t": t, "macro_strength": g("macro_strength"), "macro_bull": g("macro_bull"), "macro_bear": g("macro_bear"),
        "yld_valid": g("yld_valid"), "yld_falling": g("yld_falling"), "yld_rising": g("yld_rising"),
        "yld_momentum": g("yld_momentum"),
        "corr_yld": [None if v != v else float(v) for v in np.asarray(F["avg_corr"]["Yld"], float).tolist()],
        "corr_dxy": [None if v != v else float(v) for v in np.asarray(F["avg_corr"]["DXY"], float).tolist()],
        "yld_open": [None if v != v else float(v) for v in np.asarray(F.get("yld_open", np.full(len(t), np.nan)), float).tolist()],
        "buy": [bool(x) for x in rows["should_buy"]], "sell": [bool(x) for x in rows["should_sell"]],
        "bias": [str(x) for x in rows["bias_label"]], "tq": [None if x is None or x != x else float(x) for x in rows["tq"]],
        "ext_us10y": m.ext_macro.get("us10y") is not None,
    }
json.dump(out, open(OUT, "w"))
'''

_FETCH = r'''
import json, sys
import pandas as pd
sys.path.insert(0, CODE)
from quantum.data import sources, store, market as mk
df = sources.drop_offgrid(sources.yahoo(mk.SYM["us10y"], "60m", "730d"))
old = store.load(STORE, mk.SYM["us10y"] + "_60m")
df = store.merge(old, df)
store.save(STORE, mk.SYM["us10y"] + "_60m", df)
ix = pd.DatetimeIndex(df.index); ix = ix.tz_localize("UTC") if ix.tz is None else ix.tz_convert("UTC")
c = df["close"].astype(float)
r = (c / c.shift(1) - 1.0).abs()
nov = ix >= pd.Timestamp("2026-11-02", tz="UTC")
json.dump({"symbol": mk.SYM["us10y"], "rows": int(len(df)), "first": str(ix[0]), "last": str(ix[-1]),
           "minute_of_hour": {str(k): int(v) for k, v in pd.Series(ix.minute).value_counts().items()},
           "nov_bars_per_utc_hour": {str(k): int(v) for k, v in pd.Series(ix[nov].hour).value_counts().sort_index().items()},
           "nan_closes": int(c.isna().sum()), "max_abs_hourly_return_pct": round(float(r.max()) * 100, 3),
           "largest_hourly_moves": [[str(ix[i]), round(float(r.iloc[i]) * 100, 3)] for i in r.fillna(0).to_numpy().argsort()[-5:][::-1]]},
          open(OUT, "w"))
'''


def _py(code: str, **kw) -> None:
    src = "".join(f"{k} = {v!r}\n" for k, v in kw.items()) + code
    p = subprocess.run([sys.executable, "-c", src], capture_output=True, text=True, timeout=3000, check=False)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-4000:])


def _dump(code_dir: str, store: str, now: str, out: str, tfs=TFS) -> dict:
    _py(_DUMP, CODE=os.path.abspath(code_dir), STORE=os.path.abspath(store), NOW_ISO=now, OUT=out, TFS=tuple(tfs))
    with open(out) as f:
        return json.load(f)


def _label(ms):
    return None if ms is None else ("bull" if ms >= 15 else "bear" if ms <= -15 else "mixed")


def _med(xs):
    xs = sorted(abs(x) for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def compare(old: dict, new: dict, t_from: int) -> dict:
    res = {}
    for tf in TFS:
        a, b = old["tfs"][tf], new["tfs"][tf]
        common = sorted(set(a["t"]) & set(b["t"]))
        ia = {t: k for k, t in enumerate(a["t"])}
        ib = {t: k for k, t in enumerate(b["t"])}
        win = [t for t in common if t >= t_from]
        ms_a = [a["macro_strength"][ia[t]] for t in win]
        ms_b = [b["macro_strength"][ib[t]] for t in win]
        lab_same = sum(_label(x) == _label(y) for x, y in zip(ms_a, ms_b))
        sig_a = {(t, "BUY" if a["buy"][ia[t]] else "SELL") for t in common if a["buy"][ia[t]] or a["sell"][ia[t]]}
        sig_b = {(t, "BUY" if b["buy"][ib[t]] else "SELL") for t in common if b["buy"][ib[t]] or b["sell"][ib[t]]}
        bias_same = sum(a["bias"][ia[t]] == b["bias"][ib[t]] for t in win)
        res[tf] = {
            "bars_compared": len(win), "bars_all": len(common),
            "corr10y_median_abs": {"old": _med(a["corr_yld"][ia[t]] for t in win), "new": _med(b["corr_yld"][ib[t]] for t in win)},
            "corr10y_share_above_025": {k: round(sum(1 for t in win if (d["corr_yld"][ix[t]] or 0) and abs(d["corr_yld"][ix[t]]) > 0.25) / max(len(win), 1), 3)
                                        for k, d, ix in (("old", a, ia), ("new", b, ib))},
            "corr_dxy_median_abs": {"old": _med(a["corr_dxy"][ia[t]] for t in win), "new": _med(b["corr_dxy"][ib[t]] for t in win)},
            "yld_valid_share": {k: round(sum(1 for t in win if d["yld_valid"][ix[t]]) / max(len(win), 1), 3)
                                for k, d, ix in (("old", a, ia), ("new", b, ib))},
            "macro_mean_abs_change": round(sum(abs((x or 0) - (y or 0)) for x, y in zip(ms_a, ms_b)) / max(len(win), 1), 2),
            "macro_label_same_share": round(lab_same / max(len(win), 1), 3),
            "macro_label_matrix": {f"{la}->{lb}": sum(1 for x, y in zip(ms_a, ms_b) if _label(x) == la and _label(y) == lb)
                                   for la in ("bull", "mixed", "bear") for lb in ("bull", "mixed", "bear")},
            "bias_label_same_share": round(bias_same / max(len(win), 1), 3),
            "signals": {"old": len(sig_a), "new": len(sig_b), "kept": len(sig_a & sig_b),
                        "removed": sorted([t, d] for t, d in sig_a - sig_b), "added": sorted([t, d] for t, d in sig_b - sig_a)},
        }
    return res


def lookahead(full: dict, early: dict, cut: int) -> dict:
    out = {}
    for tf in TFS:
        a, b = full["tfs"][tf], early["tfs"][tf]
        ia = {t: k for k, t in enumerate(a["t"])}
        bad = []
        for k, t in enumerate(b["t"]):
            if t > cut - 3600 or t not in ia:
                continue
            for key in ("macro_strength", "yld_momentum", "yld_valid"):
                x, y = a[key][ia[t]], b[key][k]
                if x != y and not (isinstance(x, float) and isinstance(y, float) and abs(x - y) < 1e-9):
                    bad.append([t, key, x, y])
            for key in ("buy", "sell"):
                if a[key][ia[t]] != b[key][k]:
                    bad.append([t, key, a[key][ia[t]], b[key][k]])
        out[tf] = {"bars_checked": sum(1 for t in b["t"] if t <= cut - 3600 and t in ia), "differences": bad[:20], "n_diff": len(bad)}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--out", default="replay")
    ap.add_argument("--now", default=None, help="replay time (default: the store's last 15m bar close)")
    ap.add_argument("--skip-fetch", action="store_true")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rep: dict = {"fail": []}
    if not a.skip_fetch:
        try:
            _py(_FETCH, CODE=os.path.abspath(a.new), STORE=os.path.abspath(a.store), OUT=os.path.join(a.out, "zn.json"))
            with open(os.path.join(a.out, "zn.json")) as f:
                rep["zn"] = json.load(f)
        except Exception as e:  # noqa: BLE001 - reported as a malfunction
            rep["fail"].append(f"ZN=F fetch failed: {str(e)[-400:]}")
    if a.now is None:
        sys.path.insert(0, os.path.abspath(a.new))
        import pandas as pd

        from quantum.data import store as _st
        ix = pd.DatetimeIndex(_st.load(a.store, "XAU_USD_15m").index)
        ix = ix.tz_localize("UTC") if ix.tz is None else ix.tz_convert("UTC")
        a.now = (ix[-1] + pd.Timedelta(minutes=16)).isoformat()
    import pandas as pd
    rep["now"] = a.now
    try:
        old = _dump(a.old, a.store, a.now, os.path.join(a.out, "old.json"))
        new = _dump(a.new, a.store, a.now, os.path.join(a.out, "new.json"))
        rep["impact"] = compare(old, new, int(pd.Timestamp(NOV).timestamp()))
        for tf in TFS:
            if not new["tfs"][tf]["ext_us10y"]:
                rep["fail"].append(f"{tf}: the new engine had no ZN=F series")
        early_now = (pd.Timestamp(a.now) - pd.Timedelta(days=2)).isoformat()
        early = _dump(a.new, a.store, early_now, os.path.join(a.out, "new_early.json"))
        rep["lookahead"] = lookahead(new, early, int(pd.Timestamp(early_now).timestamp()))
        for tf, v in rep["lookahead"].items():
            if v["n_diff"]:
                rep["fail"].append(f"{tf}: {v['n_diff']} bars differ between the replay time and two days earlier (look-ahead?)")
        snap = {}
        so = _dump(a.old, a.store, SNAPSHOT, os.path.join(a.out, "old_snap.json"), ("15m", "30m"))
        sn = _dump(a.new, a.store, SNAPSHOT, os.path.join(a.out, "new_snap.json"), ("15m", "30m"))
        for tf in ("15m", "30m"):
            o, n_ = so["tfs"][tf], sn["tfs"][tf]
            snap[tf] = {"bar_close_utc": pd.Timestamp(o["t"][-1], unit="s", tz="UTC").isoformat(),
                        "macro_old": o["macro_strength"][-1], "macro_new": n_["macro_strength"][-1],
                        "corr10y_old": o["corr_yld"][-1], "corr10y_new": n_["corr_yld"][-1],
                        "y10_vote_new": "rising (against gold)" if n_["yld_rising"][-1] else "falling (for gold)" if n_["yld_falling"][-1] else "none",
                        "y10_momentum_new": n_["yld_momentum"][-1] if n_["yld_momentum"] else None,
                        "signal_old": "BUY" if o["buy"][-1] else "SELL" if o["sell"][-1] else "none",
                        "signal_new": "BUY" if n_["buy"][-1] else "SELL" if n_["sell"][-1] else "none",
                        "bias_old": o["bias"][-1], "bias_new": n_["bias"][-1]}
        rep["snapshot_2026_11_30_0316"] = snap
    except Exception as e:  # noqa: BLE001
        rep["fail"].append(f"replay error: {str(e)[-1500:]}")
    rep["verdict"] = "FAIL (malfunction)" if rep["fail"] else "RAN (impact reported; selects nothing)"
    with open(os.path.join(a.out, "replay.json"), "w") as f:
        json.dump(rep, f, indent=1)
    md = ["# Amendment G impact replay", "", f"Verdict: **{rep['verdict']}**", f"Replay time: {rep.get('now')}", ""]
    for x in rep["fail"]:
        md.append(f"- FAIL: {x}")
    md += ["```json", json.dumps({k: v for k, v in rep.items() if k != "fail"}, indent=1)[:60000], "```"]
    with open(os.path.join(a.out, "REPLAY.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    return 1 if rep["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
