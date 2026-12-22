"""Weekly net R of every B31b-W3 .. W12 rule, for the search-bias statistics (audit gap GA-02; development data only).

The W-series logged one line per study and kept its code on branches. This rebuilds each rule's counted trades with that
code, unchanged, and writes aggregates only (no price, no trade): research/lineage/w_series_weekly.csv, one row per week and
rule with the number of trades and the summed net R at +$10, at the study's cost and at the measured cost scenarios.

  git worktree add ../w13 origin/claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-w13-entry-precision
  git worktree add ../rd origin/research-data
  python audit/tools/w_series_weekly.py --w13 ../w13 --rd ../rd

It stops unless all 50 of W13's recorded results (trades and mean net R) are reproduced first.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "research", "lineage", "w_series_weekly.csv")
RES = "research/results/b31b_w13_development_2026-11-25.json"
WEEK, EPOCH = 7 * 86400, 1583712000                    # Monday 9 Mar 2020 00:00 UTC, the studies' first week


def name(k: tuple) -> str:
    return " ".join(x for x in k if x)


def reproduces(src: dict, want: dict) -> list[str]:
    bad = []
    for fam in want["families"].values():
        for k, v in fam.items():
            rows = src.get(k)
            mean = sum(r["tp10_r"] for r in rows) / len(rows) if rows else math.nan
            if not rows or len(rows) != v["trades"] or abs(mean - v["net_r"]) > 2e-6:
                bad.append(f"{k}: recorded {v['trades']} trades {v['net_r']}, rebuilt {len(rows or [])} trades {mean:.6f}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--w13", required=True)
    ap.add_argument("--rd", required=True)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
    import cost_model as CM
    sys.path.insert(0, os.path.abspath(a.w13))
    from quantum.research import w13precision as Z
    f = lambda x: os.path.join(a.w13, "research", x)  # noqa: E731
    L = Z.load_all(a.rd, f("results/b31b_w4_trades_development_2026-11-19.csv"), f("results/b31b_w5_trades_development_2026-11-19.csv.gz"),
                   f("registrations/B31b-W8-cost.json"), log=lambda *x: None)
    src = {name(k): v for k, v in L["src"].items()}
    with open(os.path.join(a.w13, RES), encoding="utf-8") as fh:
        bad = reproduces(src, json.load(fh))
    if bad:
        print("\n".join(bad[:10] + [f"NOT REPRODUCED: {len(bad)} of 50"]))
        return 1
    cols = ["study"] + list(CM.SCENARIOS)
    with open(a.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["week", "rule", "trades"] + cols)
        for k in sorted(src):
            wk = {}
            for r in src[k]:
                x = wk.setdefault((r["t"] - EPOCH) // WEEK, [0] + [0.0] * len(cols))
                x[0] += 1
                x[1] += r["tp10_r"]
                for i, s in enumerate(CM.SCENARIOS, 2):
                    x[i] += Z.recost(r["tp10_r"], r["D"], r["cost"], CM.cost(s, r["t"], r["d"]))
            for n, x in sorted(wk.items()):
                w.writerow([n, k, x[0]] + [round(v, 6) for v in x[1:]])
    print(f"50 of 50 recorded results reproduced; {len(src)} rules written to {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
