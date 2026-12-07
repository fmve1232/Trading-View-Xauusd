"""B36 descriptive diagnostics (not a registered unit; no verdict; nothing tuned):

1. the price scale of each partition (median price and s = price / 3600), so the $10 / $15 / $20 x s targets can be stated
   in dollars;
2. the distribution of each probability arm's p by partition against its registered selection threshold (why an arm
   selected no rows).

  python docs/multibot/tools/b36_diag.py --rd <research-data> --store <market-data> --out docs/multibot/evidence/

It re-runs only the registered pipeline's light path (features, market label, development fits) with the same code.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from quantum.research import b33 as B3  # noqa: E402
from quantum.research import b35 as B35  # noqa: E402
from quantum.research import b36  # noqa: E402
from quantum.research import harness as H  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    df, _ = B3.load(a.rd, a.store)
    eur = B35.load_eur(a.rd)
    part = np.array([b36.part36(t) for t in df.index])
    scale = {p: {"median_price": float(np.median(df["close"].to_numpy()[part == p])),
                 "median_s": float(np.median(df["close"].to_numpy()[part == p])) / 3600.0,
                 "min_price": float(df["close"].to_numpy()[part == p].min()), "max_price": float(df["close"].to_numpy()[part == p].max())}
             for p in b36.PARTS if (part == p).any()}
    scale["data_hash"] = H.data_hash(df)
    with open(os.path.join(a.out, "b36_price_scale.json"), "w") as f:
        json.dump(scale, f, indent=1)
    res = b36.analyse(df, eur, light=True, log=lambda *_: None, keep_masks=True)
    M = res["masks"]
    thr = res["thresholds"]
    out = {"data_hash": scale["data_hash"], "thresholds": thr, "arms": {}}
    for name, p_ in M["probs"].items():
        key = name[4:] if name.startswith("bot_") else name
        t = thr.get(key, thr.get(name))
        out["arms"][name] = {"threshold": t, "by_partition": {}}
        for p in b36.PARTS:
            m = M["part"] == p
            if not m.any():
                continue
            x = p_[m]
            out["arms"][name]["by_partition"][p] = {
                "n": int(m.sum()), "min": float(np.min(x)), "q50": float(np.quantile(x, 0.5)), "q80": float(np.quantile(x, 0.8)),
                "q99": float(np.quantile(x, 0.99)), "max": float(np.max(x)), "sd": float(np.std(x)),
                "share_at_or_above_threshold": float(np.mean(x >= t)) if t is not None else None}
    with open(os.path.join(a.out, "b36_selection_diag.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: {p: (v["by_partition"][p]["max"], v["threshold"]) for p in v["by_partition"]} for k, v in out["arms"].items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
