"""Report B evidence: every B34 unit (mechanism x timeframe, standalone) in each partition, read from the committed
results file research/results/b34_2026-12-02.json (RECORDED; B34's own run). Read-only.

  python3 docs/forensic_audit/tools/b34_matrix.py > docs/forensic_audit/evidence/b34_matrix.md"""
import json
d = json.load(open("research/results/b34_2026-12-02.json"))
print("| Unit | Verdict | Dev n / TP-first / random | Val n / TP-first / random / lift CI | OOS n / TP-first / random / lift CI | OOS net R [95%] |")
print("|---|---|---|---|---|---|")
for k in sorted(d["units"], key=lambda x: (x.split("_")[0], x)):
    if "+" in k:
        continue
    u = d["units"][k]
    def cell(p, lift=True):
        x = u.get(p) or {}
        if not x.get("decided"):
            return "—"
        s = f"{x['decided']} / {100*x['tp_first']:.1f}% / {100*x['random_rate']:.1f}%"
        mr = x.get("minus_random") or {}
        if lift and mr.get("ci95"):
            s += f" / [{100*mr['ci95'][0]:+.1f}, {100*mr['ci95'][1]:+.1f}]"
        return s
    nr = (u.get("oos") or {}).get("net_r") or {}
    nrs = f"{nr['mean']:+.3f} [{nr['ci95'][0]:+.3f}, {nr['ci95'][1]:+.3f}]" if nr.get("ci95") else "—"
    print(f"| {k} | {d['verdicts'][k]} | {cell('development', False)} | {cell('validation')} | {cell('oos')} | {nrs} |")
print()
print("Engine signals (B34 `engine_signals`, OOS + fresh as recorded):")
print()
print("| TF | n decided | TP-first | matched random | minus random CI | net R [95%] |")
print("|---|---|---|---|---|---|")
for tf, x in d["engine_signals"].items():
    if not isinstance(x, dict) or not x.get("decided"):
        print(f"| {tf} | — | | | | |"); continue
    mr, nr = x["minus_random"], x["net_r"]
    print(f"| {tf} | {x['decided']} | {100*x['tp_first']:.1f}% | {100*x['random_rate']:.1f}% | [{100*mr['ci95'][0]:+.1f}, {100*mr['ci95'][1]:+.1f}] | {nr['mean']:+.3f} [{nr['ci95'][0]:+.3f}, {nr['ci95'][1]:+.3f}] |")
