"""QPEE-CF1 Part A data diagnosis after r1 (research/registrations/QPEE-CF1.json 'finding_after_part_a_r1').

COUNTS ONLY: no outcome is computed or read. The events are formed exactly as qpee_cf1.part_a forms them
(qpee_cf1.rule_events on the same years, qpee_cf1.mark_out_of_scope with the committed gate); simulate_a is never
called, so no race, fill, control or R is computed. Per UTC month it counts the trading-calendar hours, the hours with at
least one tick (a non-empty hour file) and the hours without ticks by UTC hour of day; per rule and month, the events,
the events Part A simulated ('included') and the exclusions by reason; per included event, the trading-calendar hours
without ticks in the 24 hours after its bar's close (the race horizon). It checks that its events are Part A's (the
included counts per rule and the input / minute hashes against the committed Part A result).
RESEARCH ONLY: never imported by production.

  python -m quantum.research.qpee_cf1_gaps --cache <dir> --gate research/results/qpee_cf1_gate_a.json \
      --part-a research/results/qpee_cf1_part_a.json --out research/results/qpee_cf1_gap_diag.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter

import numpy as np
import pandas as pd

from . import qpee_cf1 as C
from . import qpee_sw1 as S
from . import qpee_sweep_data as D

KIND = "data diagnosis after Part A r1 (counts only; no outcome)"
HORIZON_H = 24
BUCKETS = ("0", "1", "2", "3-5", "6+")


def code_hash() -> str:
    with open(__file__, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def bucket(n: int) -> str:
    return str(n) if n <= 2 else ("3-5" if n <= 5 else "6+")


# ------------------------------------------------------------------------------------------------ hours
def hour_table(cache: str, first: str, last: str) -> pd.DataFrame:
    """One row per trading-calendar hour (qpee_sweep_data.trading_hours) with 'ticks' = its hour file exists and is
    not empty (the HistData loader writes an empty file for an hour without ticks)."""
    hrs = D.trading_hours(first, last)
    ticks = [os.path.exists(p) and os.path.getsize(p) > 0 for p in (D.path_for(cache, ts) for ts in hrs)]
    return pd.DataFrame({"ticks": np.array(ticks, bool)}, index=hrs)


def month_hours(ht: pd.DataFrame, months: list[str]) -> dict:
    out = {}
    key = ht.index.strftime("%Y-%m")
    for m in months:
        g = ht[key == m]
        no = g.index[~g["ticks"].to_numpy()]
        out[m] = {"calendar_hours": int(len(g)), "hours_with_ticks": int(g["ticks"].sum()),
                  "share": round(float(g["ticks"].mean()), 4) if len(g) else None,
                  "no_tick_hours_by_utc_hour": np.bincount(no.hour, minlength=24).astype(int).tolist()}
    return out


def gap_hours_after(ht: pd.DataFrame, t_close: pd.Timestamp, hours: int = HORIZON_H) -> int:
    """Trading-calendar hours without ticks among the hours that overlap (t_close, t_close + hours]."""
    lo = t_close.floor("h")
    g = ht.loc[(ht.index >= lo) & (ht.index < t_close + pd.Timedelta(hours=hours))]
    return int((~g["ticks"].to_numpy()).sum())


# ------------------------------------------------------------------------------------------------ events
def ym(e: dict) -> str:
    v = int(e["month"])
    return f"{v // 100}-{v % 100:02d}"


def event_counts(events: list, ht: pd.DataFrame) -> dict:
    """Per rule: per month the events, the included ones and the exclusions by reason; per included event the gap
    hours after its bar's close, as buckets overall and per month. Event times only; no price after the bar is read."""
    out = {}
    for rule in C.RULES:
        by_m: dict = {}
        hist, hist_m = Counter(), {}
        for e, _, r in events:
            if r != rule:
                continue
            m = by_m.setdefault(ym(e), {"events": 0, "included": 0, "excluded_by_reason": {}})
            m["events"] += 1
            if e["excluded"]:
                m["excluded_by_reason"][e["excl_reason"]] = m["excluded_by_reason"].get(e["excl_reason"], 0) + 1
                continue
            m["included"] += 1
            b = bucket(gap_hours_after(ht, pd.Timestamp(e["t_bar"]) + pd.Timedelta(minutes=15)))
            hist[b] += 1
            hist_m.setdefault(ym(e), Counter())[b] += 1
        out[rule] = {"by_month": dict(sorted(by_m.items())),
                     "included": sum(m["included"] for m in by_m.values()),
                     "gap_hours_24h": {k: int(hist.get(k, 0)) for k in BUCKETS},
                     "gap_hours_24h_by_month": {m: {k: int(c.get(k, 0)) for k in BUCKETS} for m, c in sorted(hist_m.items())}}
    return out


# ------------------------------------------------------------------------------------------------ run
def diag(cache: str, gate_path: str, part_a_path: str | None = None) -> dict:
    with open(gate_path) as f:
        g = json.load(f)
    years = [C.WARM] + list(range(C.YEARS_A[0], C.YEARS_A[1] + 1))
    mk = S.load_market(cache, years)
    events = C.rule_events(mk.b15)
    C.mark_out_of_scope(events, set(g["months_kept"]))
    last = (pd.Timestamp(year=C.LAST_MONTH // 100, month=C.LAST_MONTH % 100, day=1) + pd.offsets.MonthEnd(1))
    ht = hour_table(cache, f"{C.WARM}-12-01", (last + pd.Timedelta(days=2)).strftime("%Y-%m-%d"))
    months = [p.strftime("%Y-%m") for p in pd.period_range(f"{C.YEARS_A[0]}-01", last.strftime("%Y-%m"), freq="M")]
    res = {"registration": C.REG, "kind": KIND, "code_sha256": {"qpee_cf1_gaps": code_hash(), "qpee_cf1": C.code_hash()},
           "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "horizon_hours": HORIZON_H, "months": month_hours(ht, months), "events": event_counts(events, ht)}
    if part_a_path:
        with open(part_a_path) as f:
            pa = json.load(f)
        ev = pa["tables"]["events"]
        inc = {r: [res["events"][r]["included"], ev[r]["events"] - ev[r]["excluded"]] for r in C.RULES}
        res["matches_part_a"] = {"input_sha256": res["input_sha256"] == pa.get("input_sha256"),
                                 "minutes_content_sha256": res["minutes_content_sha256"] == pa.get("minutes_content_sha256"),
                                 "included_by_rule": {r: {"diag": a, "part_a": b, "equal": a == b} for r, (a, b) in inc.items()}}
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--gate", required=True)
    ap.add_argument("--part-a")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    res = diag(a.cache, a.gate, a.part_a)
    txt = json.dumps(res, indent=1, default=S._json)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w") as f:
            f.write(txt)
    else:
        print(txt)
    m = res.get("matches_part_a")
    if m and not (m["input_sha256"] and m["minutes_content_sha256"] and all(x["equal"] for x in m["included_by_rule"].values())):
        print("WARNING: the diagnosis does not reproduce Part A's inputs or events; see matches_part_a")
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
