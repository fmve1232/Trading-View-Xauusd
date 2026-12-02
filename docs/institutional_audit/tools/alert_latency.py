"""Alert latency and duplicates from the notification ledger (read-only)."""
import json, glob, sys, collections, statistics as st
TF = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
rs = [json.loads(l) for f in sorted(glob.glob(sys.argv[1] + "/*.jsonl")) for l in open(f)]
first, sends = {}, collections.Counter()
for r in rs:
    if not r.get("ok"): continue
    for k in r.get("event_keys") or []:
        sends[k] += 1
        if k not in first or r["t"] < first[k]["t"]: first[k] = r
lat = collections.defaultdict(list)
for k, r in first.items():
    p = k.split(":")
    if len(p) >= 3 and p[1] in TF and p[2].isdigit():
        lat[(p[0], p[1], r["stream"])].append(r["t"] - (int(p[2]) + TF[p[1]]))
print("event key kinds (first sends):", collections.Counter(k.split(":")[0] for k in first).most_common(12))
for key, v in sorted(lat.items(), key=lambda kv: -len(kv[1]))[:14]:
    v = sorted(v); print(f"{key}: n {len(v)}  latency from bar close (min): median {st.median(v)/60:6.1f}  p90 {v[int(.9*(len(v)-1))]/60:6.1f}  max {v[-1]/60:7.1f}")
dup = {k: n for k, n in sends.items() if n > 1}
print("event keys accepted more than once:", len(dup), "of", len(sends), list(dup.items())[:6])
# breakouts and sweeps: BRK:M15:<bar open>:DIR:STAGE, SWP:<15m bar open>:SIDE:STAGE
import pandas as pd
M = {"M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400}
lat2 = collections.defaultdict(list)
for k, r in first.items():
    p = k.split(":")
    if p[0] == "BRK" and p[1] in M: lat2[("BRK", p[1], p[4])].append(r["t"] - (int(p[2]) + M[p[1]]))
    if p[0] == "SWP" and p[3] == "SWEEP": lat2[("SWP", "M15", "SWEEP")].append(r["t"] - (int(p[1]) + 900))
for key, v in sorted(lat2.items(), key=lambda kv: -len(kv[1]))[:8]:
    v = sorted(v); print(f"{key}: n {len(v)}  latency from bar close (min): median {st.median(v)/60:6.1f}  p90 {v[int(.9*(len(v)-1))]/60:6.1f}  max {v[-1]/60:7.1f}")
# OPEN alerts: the signal bar's close (entry reference) vs spot at the moment the alert was accepted
x5 = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(sys.argv[2] + "/XAU_USD_5m/*.csv"))])
x5.index = pd.to_datetime(x5.index, utc=True, format="mixed"); x5 = x5[~x5.index.duplicated(keep="last")].sort_index()
x15 = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(sys.argv[2] + "/XAU_USD_15m/*.csv"))])
x15.index = pd.to_datetime(x15.index, utc=True, format="mixed"); x15 = x15[~x15.index.duplicated(keep="last")].sort_index()
rows = []
for k, r in first.items():
    p = k.split(":")
    if p[0] != "OPEN": continue
    b = pd.Timestamp(int(p[2]), unit="s", tz="UTC"); d = 1 if p[3] in ("BUY", "LONG") else -1
    ref = float(x15.loc[b, "close"]); t = pd.Timestamp(r["t"], unit="s", tz="UTC")
    bar = x5[x5.index <= t].iloc[-1]                     # the 5m bar in progress when the alert was accepted
    rows.append((str(b)[:16], p[3], round((r["t"] - int(p[2]) - 900) / 60, 1), ref, round(float(bar.close), 2),
                 round(d * (float(bar.close) - ref), 2), round(d * (float(bar.high if d > 0 else bar.low) - ref), 2)))
print("OPEN alerts: signal bar, dir, minutes after close, signal close, spot at send (that 5m bar's close), adverse(-)/favourable(+) move by then, best extreme in that bar")
for x in sorted(rows): print("  ", x)
mv = [x[5] for x in rows]; print("  median move by send time:", st.median(mv), "range", min(mv), max(mv))
