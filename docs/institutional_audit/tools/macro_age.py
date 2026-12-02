"""How old is each macro value the engine treats as valid (MACRO_STALE_DAYS = 5) on 15m gold bars? Read-only."""
import glob, sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.getcwd())
from quantum.data.market import align
from quantum.data import sources
ST = sys.argv[1]
def load(n):
    df = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(f"{ST}/{n}/*.csv"))])
    df.index = pd.to_datetime(df.index, utc=True, format="mixed"); return df[~df.index.duplicated(keep="last")].sort_index()
g = load("XAU_USD_15m"); g = g[~sources.gold_shut(g.index)]
g = g[g.index >= g.index[-1] - pd.Timedelta(days=60)]
close_t = g.index + pd.Timedelta(minutes=15); from quantum import ta; ce = ta.epoch_s(close_t).astype(float)
for name, n, sec in (("dxy", "DX-Y.NYB_60m", 3600), ("us10y ZN=F", "ZN_F_60m", 3600), ("eurusd 15m", "EURUSD_X_15m", 900),
                     ("silver 15m", "SI_F_15m", 900), ("spx 15m", "_GSPC_15m", 900), ("gc 15m", "GC_F_15m", 900), ("vix 1d", "_VIX_1d", 86400)):
    df = load(n); a = align(close_t, df, ["close"])
    # the value used is close[1]: the bar BEFORE the aligned one, which ended at the aligned bar's open
    age_h = (ce - a["_open"]) / 3600.0                     # hours since that close[1] value was final
    ok = age_h <= 5 * 24
    print(f"{name:12s} valid {ok.mean()*100:5.1f}% | age of the value used (h): median {np.nanmedian(age_h[ok]):5.2f}  p90 {np.nanpercentile(age_h[ok],90):6.2f}  max {np.nanmax(age_h[ok]):6.1f} | share older than 2h {np.mean(age_h[ok] > 2)*100:5.1f}%  older than 8h {np.mean(age_h[ok] > 8)*100:5.1f}%")
