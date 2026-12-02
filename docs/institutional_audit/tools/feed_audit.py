"""Read-only feed audit of a market-data store copy (B34 institutional audit, Report A/E data section)."""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.getcwd())
from quantum.data import sources
ST = sys.argv[1]; AS_OF = pd.Timestamp(sys.argv[2], tz="UTC")
def load(name):
    fs = sorted(glob.glob(f"{ST}/{name}/*.csv"))
    if not fs: return None
    df = pd.concat([pd.read_csv(f, index_col=0) for f in fs])
    df.index = pd.to_datetime(df.index, utc=True, format="mixed")
    return df
out = {}
TF = {"5m": 300, "15m": 900, "30m": 1800, "60m": 3600, "1d": 86400}
for d in sorted(os.listdir(ST)):
    p = f"{ST}/{d}"
    if not os.path.isdir(p) or d in ("holdout", "notifications", "outcomes", "research_forward", "trade_diag"): continue
    df = load(d)
    if df is None: continue
    tf = d.rsplit("_", 1)[1]; sec = TF.get(tf)
    dup = int(df.index.duplicated().sum()); df2 = df[~df.index.duplicated(keep="last")].sort_index()
    bad = int(((df2.low > df2[["open", "close"]].min(axis=1) + 1e-9) | (df2.high < df2[["open", "close"]].max(axis=1) - 1e-9) | (df2.low > df2.high)).sum())
    vol = df2["volume"] if "volume" in df2 else pd.Series(dtype=float)
    r = {"rows": len(df2), "first": str(df2.index[0]), "last": str(df2.index[-1]), "dup": dup, "ohlc_bad": bad,
         "vol_missing_or_zero_pct": round(100 * float((vol.isna() | (vol == 0)).mean()), 1) if len(vol) else None,
         "age_min_at_asof": round((AS_OF - df2.index[-1]).total_seconds() / 60 - (sec or 0) / 60, 1)}
    if sec and sec < 86400:
        # gaps inside gold trading hours (production rule: gold_shut), last 60 days
        w = df2[df2.index >= AS_OF - pd.Timedelta(days=60)]
        full = pd.date_range(w.index[0], w.index[-1], freq=f"{sec}s", tz="UTC")
        full = full[~sources.gold_shut(full)]
        miss = full.difference(w.index)
        r["gold_hours_slots_60d"] = len(full); r["missing_60d"] = len(miss)
        r["missing_pct_60d"] = round(100 * len(miss) / max(1, len(full)), 2)
        if d.startswith("XAU"):
            shut = sources.gold_shut(df2.index); r["bars_in_shut_window_stored"] = int(shut.sum())
    out[d] = r
# timing alignment and basis: spot (Twelve Data) vs COMEX futures (Yahoo GC=F)
al = {}
for tf, a, b in (("5m", "XAU_USD_5m", "GC_F_5m"), ("15m", "XAU_USD_15m", "GC_F_15m"), ("60m", "XAU_USD_60m", "GC_F_60m")):
    x, g = load(a), load(b)
    x = x[~x.index.duplicated(keep="last")]; g = g[~g.index.duplicated(keep="last")]
    j = pd.concat([x.close.rename("x"), g.close.rename("g")], axis=1).dropna()
    j = j[j.index >= AS_OF - pd.Timedelta(days=60)]
    rx, rg = j.x.diff(), j.g.diff()
    al[tf] = {"common_bars_60d": len(j), "ret_corr_by_lag": {k: round(float(rx.corr(rg.shift(k))), 3) for k in (-2, -1, 0, 1, 2)}}
    ny = (j.index + pd.Timedelta(hours=7)).tz_convert("America/New_York").date
    basis = (j.g - j.x).groupby(ny).median()
    al[tf]["basis_by_ny_day_last10"] = {str(k): round(float(v), 2) for k, v in basis.tail(10).items()}
    al[tf]["largest_day_to_day_basis_step"] = {str(basis.diff().abs().idxmax()): round(float(basis.diff().abs().max()), 2)}
out["_alignment_spot_vs_gc"] = al
# synchronization between spot timeframes: 5m aggregated vs the vendor's 15m / 60m bars
x5 = load("XAU_USD_5m"); x5 = x5[~x5.index.duplicated(keep="last")]
for tf, name, rule in (("15m", "XAU_USD_15m", "15min"), ("60m", "XAU_USD_60m", "60min")):
    v = load(name); v = v[~v.index.duplicated(keep="last")]
    agg = x5.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    n5 = x5.close.resample(rule, label="left", closed="left").count()
    full = agg[n5.reindex(agg.index) == (3 if tf == "15m" else 12)]
    j = full.join(v, rsuffix="_v", how="inner"); j = j[j.index >= AS_OF - pd.Timedelta(days=60)]
    d = {c: (j[c] - j[c + "_v"]).abs() for c in ("open", "high", "low", "close")}
    out[f"_sync_5m_vs_{tf}"] = {"bars": len(j), **{c: {"median": round(float(s.median()), 3), "p99": round(float(s.quantile(.99)), 3), "max": round(float(s.max()), 2), "over_0.5usd": int((s > 0.5).sum())} for c, s in d.items()}}
json.dump(out, open(sys.argv[3], "w"), indent=1, default=str)
for k, v in out.items(): print(k, json.dumps(v, default=str)[:400])
