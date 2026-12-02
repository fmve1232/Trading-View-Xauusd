"""C1 confirmed setups (CONFIRM-EVENTS, event CONFIRMED): +$10 before -$13 from the recorded entry (the confirming close),
on the store's 5m spot bars from the next bar. Plus the recorded T15 outcomes. Read-only."""
import glob, json, math, sys
import numpy as np, pandas as pd
sys.path.insert(0, "."); from quantum.data import sources
S, ST = sys.argv[1], sys.argv[2]
x = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(ST + "/XAU_USD_5m/*.csv"))])
x.index = pd.to_datetime(x.index, utc=True, format="mixed"); x = x[~x.index.duplicated(keep="last")].sort_index(); x = x[~sources.gold_shut(x.index)]
t = np.array([int(v.timestamp()) for v in x.index]); h, l = x["high"].to_numpy(float), x["low"].to_numpy(float)
ev = [json.loads(s) for s in open(S + "/research_forward/CONFIRM-EVENTS.jsonl")]
conf = [e for e in ev if e.get("event") == "CONFIRMED"]
def wil(k, n, z=1.959964):
    p = k / n; den = 1 + z*z/n; c = (p + z*z/(2*n)) / den; hw = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den; return [round(100*(c-hw), 1), round(100*(c+hw), 1)]
res = []
for e in conf:
    E, d, t0 = e["entry"], (1 if e["direction"] == "BUY" else -1), e["confirmation_utc"]
    j0 = int(np.searchsorted(t, t0))                     # first 5m bar opening at/after the confirming close
    out = "OPEN"
    for j in range(j0, min(j0 + 288, len(t))):
        hs = (l[j] <= E - 13 * d) if d > 0 else (h[j] >= E - 13 * d); ht = (h[j] >= E + 10 * d) if d > 0 else (l[j] <= E + 10 * d)
        if hs: out = "SL"; break
        if ht: out = "TP"; break
    res.append(out)
k, n = res.count("TP"), res.count("TP") + res.count("SL")
t15 = [e.get("outcome") for e in ev if e.get("event") == "EXIT_T15"]
k15, n15 = t15.count("TP"), sum(1 for o in t15 if o in ("TP", "SL", "AMBIGUOUS"))
print(json.dumps({"confirmed": len(conf), "plus10_before_minus13": {"TP": k, "SL": res.count("SL"), "open_or_uncovered": res.count("OPEN"), "pct": round(100*k/n, 1), "wilson95": wil(k, n), "geometric": 56.5},
                  "recorded_T15_before_minus13": {"TP": k15, "n": n15, "pct": round(100*k15/n15, 1), "wilson95": wil(k15, n15), "geometric": round(100*13/28, 1)}}))
