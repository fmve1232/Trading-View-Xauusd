"""BASE-RATES (research/registrations/BASE-RATES.json): the measured chance that gold reaches each confirm-alert target
before a $13 stop, from hourly entries in both directions, 2020-03 .. the run. Descriptive: no rule is selected.

  python -m quantum.research.base_rates --rd <research-data checkout> --store <market-data checkout> --out <json>

Reuses quantum/research/b32.py (build, race) and b33.py (load, partitions) unchanged. Research code: never imported by
production; quantum/confirm_entry.py copies the pooled numbers and a test checks them against the output file.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import b32 as B
from . import b33 as B3
from . import harness as H

REG = "BASE-RATES"
SL = 13.0
TPS = (10.0, 13.0, 15.0, 20.0)
PARTS = ("development", "validation", "oos", "fresh")


def part_of(t: pd.Timestamp) -> str:
    p = B3.part33(t)
    return "oos" if p in ("holdout", "recent") else p


def measure(X: B.Ctx, start_i: int, step: int = 12) -> dict:
    acc = {(p, T): {"entries": 0, "wins": 0, "losses": 0, "timeouts": 0} for p in PARTS for T in TPS}
    for i in range(start_i, len(X.c) - 2, step):
        p = part_of(X.idx[i])
        k, E, s = i + 1, X.o[i + 1], X.s[i]
        for d in (1, -1):
            for T in TPS:
                out, _j, _px = B.race(X, k, k, d, E, SL * s, T * s)
                a = acc[(p, T)]
                a["entries"] += 1
                if out == "WIN":
                    a["wins"] += 1
                elif out == "TIMEOUT":
                    a["timeouts"] += 1
                else:
                    a["losses"] += 1                     # LOSS and AMBIGUOUS (both levels in one bar) count as the stop
    rows = {}
    for T in TPS:
        per = {}
        tot = {"entries": 0, "wins": 0, "losses": 0, "timeouts": 0}
        for p in PARTS:
            a = acc[(p, T)]
            dec = a["wins"] + a["losses"]
            per[p] = {**a, "decided": dec, "rate": a["wins"] / dec if dec else None,
                      "wilson95": list(H.wilson(a["wins"], dec)) if dec else None}
            for k_ in tot:
                tot[k_] += a[k_]
        dec = tot["wins"] + tot["losses"]
        rows[f"{T:g}"] = {"tp": T, "sl": SL, "geometric": SL / (SL + T), "pooled": {**tot, "decided": dec, "rate": tot["wins"] / dec,
                                                                                   "wilson95": list(H.wilson(tot["wins"], dec))},
                          "partitions": per}
    return rows


def run(rd: str, store: str | None, outp: str) -> dict:
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, REG)          # seal check
    df, rep = B3.load(rd, store)
    X = B.build(df)
    start_i = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    res = {"registration": REG, "data_hash": H.data_hash(df), "bars": len(df), "first": str(X.idx[start_i]), "last": str(df.index[-1]),
           "entries_every_bars": 12, "directions": "both", "fill": "next 5m open", "horizon_bars": B.HOR, "sl": SL,
           "targets": measure(X, start_i)}
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(a.rd, a.store, a.out)
    for k, v in r["targets"].items():
        print(k, json.dumps({"pooled": {x: v["pooled"][x] for x in ("decided", "rate", "wilson95", "timeouts")},
                             **{p: round(v["partitions"][p]["rate"] or 0, 4) for p in PARTS}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
