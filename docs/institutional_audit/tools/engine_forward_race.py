"""Recorded engine forward signals (B15, B15b, B15c, B15d): +$10 before the plan's $13 stop, on the store's 5m spot bars,
from the decision price (the signal bar's close) and from the price when the alert was accepted. Read-only."""
import glob, json, math, sys
import numpy as np, pandas as pd
S, ST = sys.argv[1], sys.argv[2]
x = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(ST + "/XAU_USD_5m/*.csv"))])
x.index = pd.to_datetime(x.index, utc=True, format="mixed"); x = x[~x.index.duplicated(keep="last")].sort_index()
sys.path.insert(0, "."); from quantum.data import sources
x = x[~sources.gold_shut(x.index)]
t = (x.index.asi8 // 10**9) if x.index.asi8[0] > 10**15 else x.index.asi8
t = np.array([int(v.timestamp()) for v in x.index]); o, h, l, c = (x[k].to_numpy(float) for k in ("open", "high", "low", "close"))
def race(t0, E, d, tp, sl, horizon=288):
    i = np.searchsorted(t, t0, side="left")            # first 5m bar opening at/after the decision
    for j in range(i, min(i + horizon, len(t))):
        T, L = E + d * tp, E - d * sl
        hit_t = (h[j] >= T) if d > 0 else (l[j] <= T); hit_s = (l[j] <= L) if d > 0 else (h[j] >= L)
        if hit_s and hit_t: return "SL", j               # both inside one bar: the loss (conservative)
        if hit_s: return "SL", j
        if hit_t: return "TP", j
    return "OPEN", None
def wilson(k, n, z=1.959964):
    if n == 0: return (None, None)
    p = k / n; den = 1 + z*z/n; ctr = (p + z*z/(2*n)) / den; hw = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den; return (round(100*(ctr-hw),1), round(100*(ctr+hw),1))
rows = []
for f in sorted(glob.glob(S + "/research_forward/B15*-ENGINE-FWD.json")):
    for tr in json.load(open(f)).get("trades", []):
        if tr.get("status") in (None, "OPEN"): continue
        rows.append({**tr, "test": f.split("/")[-1][:-5]})
out = {"n_recorded": len(rows)}
for label, tp in (("TP+10/SL-13", 10.0), ("TP+13/SL-13", 13.0)):
    res = []
    for r in rows:
        tf = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}[r["tf"]]
        dec = r["t_dec"]                                  # the decision time recorded by the test
        res.append(race(dec, r["entry"], r["dir"], tp, 13.0)[0])
    k = res.count("TP"); n = k + res.count("SL")
    out[label] = {"TP": k, "SL": res.count("SL"), "open_or_uncovered": res.count("OPEN"), "tp_first_pct": round(100*k/n, 1) if n else None, "wilson95": wilson(k, n)}
rec = [r["result"] for r in rows]; out["recorded_results"] = {v: rec.count(v) for v in set(rec)}
out["by_test"] = {tname: sum(1 for r in rows if r["test"] == tname) for tname in sorted({r["test"] for r in rows})}
out["late_flag"] = sum(1 for r in rows if r.get("late")); out["by_tf"] = {k: sum(1 for r in rows if r["tf"] == k) for k in sorted({r["tf"] for r in rows})}
print(json.dumps(out, indent=1))
