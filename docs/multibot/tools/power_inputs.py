"""B36 planning inputs, DEVELOPMENT data only (2020-03-16 .. 2023-01-24): outcome clustering by trading day and by week,
the per-trade spread of net R, and decision points per day. Read-only; selects nothing.

  python docs/multibot/tools/power_inputs.py <research-data checkout> > docs/multibot/evidence/power_inputs.json"""
import json, sys
import numpy as np
import pandas as pd
from quantum.research import b32 as B, b33 as B3, b35

def icc(y, g):
    """One-way ANOVA intraclass correlation of y within groups g (unbalanced, ANOVA estimator)."""
    df = pd.DataFrame({"y": y, "g": g})
    k = df.groupby("g")["y"].agg(["count", "mean"])
    k = k[k["count"] >= 2]
    df = df[df["g"].isin(k.index)]
    N, a = len(df), len(k)
    grand = df["y"].mean()
    ssb = (k["count"] * (k["mean"] - grand) ** 2).sum()
    ssw = ((df["y"] - df["g"].map(k["mean"])) ** 2).sum()
    msb, msw = ssb / (a - 1), ssw / (N - a)
    n0 = (N - (k["count"] ** 2).sum() / N) / (a - 1)
    return float((msb - msw) / (msb + (n0 - 1) * msw)), float(k["count"].mean())

df, _ = B3.load(sys.argv[1], None)
df = df[df.index < b35.VAL0]
X = B.build(df)
start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
gi = np.arange(start, len(X.c) - 2, b35.STEP)
G = b35.grid_features(X, gi, None, None)
R = b35.rows_for(X, G, b35.broker_cost(X.idx))
day = G["tdate"][R["g"]]
week = day // 7
out = {"rows": int(len(R["y"])), "decided": int(R["dec"].sum()), "grid_points_per_trading_day": float(len(gi) / len(np.unique(G["tdate"])))}
for d in (1, -1):
    m = (R["d"] == d) & R["dec"]
    y = R["y"][m].astype(float)
    out[f"dir{d:+d}"] = {"p": float(y.mean()), "icc_day": icc(y, day[m]), "icc_week": icc(y, week[m])}
    out[f"dir{d:+d}"]["sd_net_r_1x"] = float(np.std(R["nr1"][R["d"] == d]))
out["p_both"] = float(R["y"][R["dec"]].mean())
out["mean_net_r_1x"] = float(R["nr1"].mean())
out["sd_net_r_1x"] = float(np.std(R["nr1"]))
# within-hour pairing: both directions of one grid point are near-complements; selections take one side per hour
print(json.dumps(out, indent=1))
