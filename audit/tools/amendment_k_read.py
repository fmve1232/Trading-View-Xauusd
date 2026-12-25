"""Amendment K (audit/PREREGISTRATION.md, approved 2026-12-23): the one reading of the live sweep and breakout records. Read-only.

  python audit/tools/amendment_k_read.py [--ledger DIR | --ref origin/forward-ledger] [--json]

Written and committed before the first counted record. Until a group reaches 100 decided records, or the deadline passes, this tool
prints counts only: no win rate, no mean, no interval. At 100 it reads the group's first 100, once and for good.

Nine tests: sweeps, breakout entry E1 and breakout entry E2, each in three groups (15m; 30m; 1h with 4h).
A record counts when
  - its bar closed at or after START (a sweep's 15m bar, a breakout's own bar) and it was first seen within 5 days (W7 A6);
  - its levels are the original ones: records of amendment A5's levels stay descriptive, as on the site;
  - a sweep was seen live (its alert is not LATE); a breakout entry was ready (it passed its own checks) and was filled;
  - gold was trading: a record whose 15m bar opened, or whose race was decided, in an exchange holiday is not counted (correction K6);
  - the +$10 race is decided (an id's first final line in the log, or its latest line while its watch still runs). AMBIGUOUS (target and
    stop in one bar) counts as the stop. A watch that ends with neither reached is undecided: not counted, and its number is shown.
Result of a record: entry = the sweep's close, or the entry's fill; stop = the wick, or the entry's own stop; D = their distance.
  target first: (10 - cost) / D R;  stop first: -(D + cost) / D R;  cost = cost_model.cost("screen_x1", entry time), docs/COSTS.md.
Test: mean R over the first 100 by decision time. The 95% interval resamples whole trading days (New York 17:00), 10,000 times, fixed
seed; the one-sided p is the share of resampled means at or below zero. Holm over the nine tests; a group without 100 records at the
deadline is INSUFFICIENT and counts as p = 1. Shown beside a reading, never deciding it: the mean in dollars an ounce (a very close stop
makes one result very large in R) and the mean R at other costs. SUPPORTED needs the interval above zero AND Holm-adjusted p < 0.05. While other groups
are still collecting, a group that passes its interval and p < 0.05 but not 0.05 / 9 is HOLM PENDING."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cost_model as CM  # noqa: E402
import forward_reachability as FR  # noqa: E402
from quantum import holidays  # noqa: E402
from quantum.notify import trading_day  # noqa: E402

START = 1798066800                              # 2026-12-23 23:00 UTC: the first bar after the daily break in which this was merged
LOOK, TARGET, ALPHA, BOOT, SEED = 100, 10.0, 0.05, 10_000, 20261223
DEADLINE = dt.date(2027, 6, 30)
GROUP = {"15m": "15m", "30m": "30m", "1h": "1h with 4h", "4h": "1h with 4h"}
TESTS = [(s, g) for s in ("sweep", "E1", "E2") for g in ("15m", "30m", "1h with 4h")]
PRIMARY, SENSITIVITY = "screen_x1", ("zero", "m1_x1", "engine_now", "screen_x2")


def net_r(won: bool, d: float, cost: float) -> float:
    return (TARGET - cost) / d if won else -(d + cost) / d


def entries(ledger: str, undecided: dict | None = None) -> list[dict]:
    """Every counted, decided record: {test, id, t_entry, t_decided, won, d}. undecided: gets, per test, the watches that ended with neither."""
    out, open_ended = [], {} if undecided is None else undecided
    for r in FR.firsts(ledger):
        rec, kind = r["record"], r["kind"]
        if kind not in ("sweep", "breakout") or r["t_close"] < START or FR.epoch(r["first_seen_utc"]) - r["t_close"] > FR.MAX_AGE or rec.get("a5") \
                or holidays.shut(r["t_close"] - 900):
            continue
        if kind == "sweep":
            res = (rec.get("res") or {}).get("10")
            if (rec.get("phone") or {}).get("SWEEP") == "LATE":
                continue
            if res:
                out.append({"test": ("sweep", GROUP[r["tf"]]), "id": r["rid"], "t_entry": r["t_close"], "t_decided": res[1], "won": res[0] == "TP", "d": abs(rec["close"] - rec["wick"])})
            elif r["final"]:
                open_ended["sweep", GROUP[r["tf"]]] = open_ended.get(("sweep", GROUP[r["tf"]]), 0) + 1
            continue
        for v in ("E1", "E2"):
            x = (rec.get("shadow") or {}).get(v) or {}
            res = (x.get("res") or {}).get("10")
            if not (x.get("ready") and isinstance(x.get("fill"), dict)):
                continue
            if res:
                out.append({"test": (v, GROUP[r["tf"]]), "id": r["rid"], "t_entry": x["fill"]["t"], "t_decided": res[1], "won": res[0] == "TP", "d": abs(x["fill"]["px"] - x["stop"])})
            elif r["final"]:
                open_ended[v, GROUP[r["tf"]]] = open_ended.get((v, GROUP[r["tf"]]), 0) + 1
    return [e for e in out if e["d"] > 0 and not holidays.shut(e["t_decided"] - 900)]


def evaluate(rows: list[dict], scenario: str = PRIMARY) -> dict:
    """Mean net R of the rows, its day-resampled 95% interval and one-sided p."""
    c = [CM.cost(scenario, e["t_entry"]) for e in rows]
    r = np.array([net_r(e["won"], e["d"], k) for e, k in zip(rows, c)])
    days = [trading_day(e["t_entry"]) for e in rows]
    ds = sorted(set(days))
    n = np.array([days.count(d) for d in ds], float)
    s = np.array([r[[k == d for k in days]].sum() for d in ds])
    i = np.random.default_rng(SEED).integers(0, len(ds), (BOOT, len(ds)))
    b = s[i].sum(1) / n[i].sum(1)
    return {"n": len(rows), "days": len(ds), "won": int(sum(e["won"] for e in rows)), "mean_r": float(r.mean()), "mean_usd": float(np.mean([x * e["d"] for x, e in zip(r, rows)])),
            "lo": float(np.quantile(b, 0.025)), "hi": float(np.quantile(b, 0.975)),
            "p": float((1 + (b <= 0).sum()) / (BOOT + 1))}


def verdicts(read: dict, past: bool) -> dict:
    """read: {test: evaluate(...) or None}. Holm over the nine tests, as registered."""
    ps = {t: (read[t]["p"] if read[t] else 1.0 if past else None) for t in TESTS}
    ok = {}
    if all(p is not None for p in ps.values()):
        stop = False
        for k, (p, t) in enumerate(sorted((p, t) for t, p in ps.items())):
            stop = stop or p >= ALPHA / (len(TESTS) - k)
            ok[t] = not stop
    out = {}
    for t in TESTS:
        x = read[t]
        if x is None:
            out[t] = "INSUFFICIENT" if past else "COLLECTING"
        elif x["lo"] <= 0 or x["p"] >= ALPHA:
            out[t] = "NOT SUPPORTED"
        elif ok:
            out[t] = "SUPPORTED" if ok[t] else "NOT SUPPORTED"
        else:
            out[t] = "SUPPORTED" if x["p"] < ALPHA / len(TESTS) else "HOLM PENDING"
    return out


def report(ledger: str, now: float) -> dict:
    past = dt.datetime.fromtimestamp(now, dt.timezone.utc).date() > DEADLINE
    end = dt.datetime.combine(DEADLINE + dt.timedelta(1), dt.time(), dt.timezone.utc).timestamp()
    by: dict = {t: [] for t in TESTS}
    undecided: dict = {}
    for e in entries(ledger, undecided):
        if e["t_decided"] < end:
            by[e["test"]].append(e)
    first = {t: sorted(v, key=lambda e: (e["t_decided"], e["id"]))[:LOOK] for t, v in by.items()}
    read = {t: evaluate(v) if len(v) == LOOK else None for t, v in first.items()}
    v = verdicts(read, past)
    return {"start": START, "now": now, "tests": [{"stream": t[0], "group": t[1], "decided": min(len(by[t]), LOOK), "undecided": undecided.get(t, 0), "verdict": v[t], "result": read[t],
                                                  "sensitivity": {s: evaluate(first[t], s)["mean_r"] for s in SENSITIVITY} if read[t] else None} for t in TESTS]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger")
    ap.add_argument("--ref", default="origin/forward-ledger")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d, src = FR.ledger_dir(a)
    r = report(d, FR.as_of(d))
    if a.json:
        print(json.dumps(r, indent=1))
        return 0
    print(f"{src}\nAmendment K, records from 2026-12-23 23:00 UTC on; each test is read once, at {LOOK} decided or on {DEADLINE}")
    for t in r["tests"]:
        line = f"{t['stream']:<7}{t['group']:<12}{t['decided']:>4} of {LOOK}  {t['verdict']}" + (f"  ({t['undecided']} ended undecided)" if t["undecided"] else "")
        x = t["result"]
        if x:
            line += f"  mean {x['mean_r']:+.3f} R [{x['lo']:+.3f}, {x['hi']:+.3f}], p {x['p']:.4f}, {x['mean_usd']:+.2f} $/oz, +$10 first {x['won']} of {x['n']}, {x['days']} days"
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
