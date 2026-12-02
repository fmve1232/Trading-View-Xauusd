"""Recorded outcomes of the B9 grab test and the B16 setup shadow (SETUP-LIVE) from a forward-ledger checkout. Read-only.
  python3 docs/institutional_audit/tools/forward_streams.py <forward-ledger checkout>"""
import json, math, statistics as st, sys
B = sys.argv[1] + "/research_forward/"
def wil(k, n, z=1.959964):
    p = k / n; den = 1 + z*z/n; c = (p + z*z/(2*n)) / den; hw = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den; return [round(100*(c-hw), 1), round(100*(c+hw), 1)]
out = {}
d = json.load(open(B + "B9-GRAB-FWD.json"))["trades"]
k, n = sum(x["status"] == "TP" for x in d), sum(x["status"] in ("TP", "SL") for x in d)
tp, sl = st.median(abs(x["tp"] - x["entry"]) for x in d), st.median(abs(x["sl"] - x["entry"]) for x in d)
out["B9-GRAB-FWD"] = {"decided": n, "tp_first": k, "pct": round(100*k/n, 1), "wilson95": wil(k, n), "median_tp_usd": tp, "median_sl_usd": sl, "geometric_pct": round(100*sl/(sl+tp), 1)}
S = json.load(open(B + "SETUP-LIVE.json"))["setups"]
k, n = sum(x["result"] == "TP" for x in S), sum(x["result"] in ("TP", "SL") for x in S)
tp = st.median(abs((x["tp"][0] if isinstance(x["tp"], list) else x["tp"]) - x["entry"]) for x in S); sl = st.median(abs(x["sl"] - x["entry"]) for x in S)
out["SETUP-LIVE (B16 shadow, never phoned)"] = {"decided": n, "tp_first": k, "pct": round(100*k/n, 1), "wilson95": wil(k, n), "median_tp_usd": tp, "median_sl_usd": sl, "geometric_pct": round(100*sl/(sl+tp), 1)}
print(json.dumps(out, indent=1))
