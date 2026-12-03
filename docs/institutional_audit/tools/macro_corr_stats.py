"""Macro validity and correlation availability on a store COPY for one code tree (Amendment I replay evidence). Read-only.

  python3 macro_corr_stats.py <code dir> <store copy> <now ISO>"""
import os, sys, json
code, store, now = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, code)
os.environ["TWELVEDATA_API_KEY"] = "offline"
import requests
def _off(*a, **k): raise requests.ConnectionError("off")
requests.Session.request = lambda self, *a, **k: _off(); requests.get = requests.post = _off
import numpy as np, pandas as pd
from quantum import features
from quantum.config import DEFAULT
from quantum.data import market as mk
now = pd.Timestamp(now).to_pydatetime()
dl = mk.download_all(store, ("5m", "15m", "30m", "60m"))
for tf in ("15m", "1h"):
    m = mk.build_market(tf, dl, now=now)
    F = features.compute(m, DEFAULT)
    tail = slice(-2000, None)
    out = {"tf": tf}
    for key, v in (("DXY", "dxy"), ("Yld", "yld"), ("SPX", "spx"), ("EUR", "eur"), ("Slv", "slv")):
        cs = F["corr"][key]
        out[key] = {"valid%": round(100 * float(np.mean(F[f"{v}_valid"][tail])), 1),
                    "corr_avail%": [round(100 * float(np.mean(~np.isnan(c[tail]))), 1) for c in cs],
                    "med|avg_corr|": round(float(np.median(np.abs(F["avg_corr"][key][tail]))), 3)}
    for k in ("macro_strength", "macro_bull_votes", "macro_bear_votes", "num_valid"):
        a = np.asarray(F[k], float)[tail]
        out[k] = round(float(np.nanmean(a)), 3)
    print(json.dumps(out))
