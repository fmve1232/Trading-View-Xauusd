"""F4-FP (research/registrations/F4-FP.json, committed before this code): same-type alert criteria from the four
winning trades of Friday 11 Dec 2026. Each criterion requires every registered F4-WF condition its reference trade met
at entry; ALL (any of the four) is the alert rule. Measured on Twelve Data 5m 2020-2026 against month-matched random
entries after FundedNext costs.

RESEARCH ONLY: never imported by production. Events, conditions, triggers, race, costs, sizing, the random control and
the statistics are F4-WF's functions, used unchanged; this file adds only the four fixed criteria. Nothing is tuned.
  python -m quantum.research.f4fp --rd <research-data checkout> --store <market-data checkout>
                                  --out research/results/f4fp_2026-12-13.json [--trials research/trials.jsonl]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math

import numpy as np
import pandas as pd

from . import b33
from . import f4wf as W

REG = "F4-FP"
TPS = W.TPS
TEST_END = W.WF_END                       # 2026-09-15: the forensic period (the four trades) starts here
FORENSIC = W.FORENSIC
CRITERIA = {                              # registration "reference_states": every condition the trade MET
    "C1": ("S1", ("h1", "room", "disp", "struct")),
    "C2": ("S2", ("h4", "room", "ext", "struct_against", "pd")),
    "C3": ("S1", ("h4", "room", "disp", "struct", "session")),
    "C4": ("S2", ("h1", "ext", "struct_against", "pd")),
}
UNITS = ("C1", "C2", "C3", "C4", "ALL")
MIN_DECIDED = 100


def criteria_masks(Tr: pd.DataFrame) -> dict:
    """Boolean masks over Tr's index: each criterion on its own setup's rows only; ALL = any (one trade per row).
    Reads only the entry-time state columns that f4wf.flags reads, never an outcome."""
    out = {}
    fl = {}
    for s, kind in (("S1", "break"), ("S2", "sweep")):
        rows = Tr["setup"] == s
        fl[s] = (rows, W.flag_frame(Tr[rows], kind) if rows.any() else None)
    for c, (s, req) in CRITERIA.items():
        rows, F_ = fl[s]
        m = pd.Series(False, index=Tr.index)
        if F_ is not None:
            ok = np.ones(len(F_), bool)
            for k in req:
                ok &= F_[k].to_numpy(bool)
            m.loc[F_.index] = ok
        out[c] = m.to_numpy(bool)
    out["ALL"] = out["C1"] | out["C2"] | out["C3"] | out["C4"]
    return out


def verdict(st: dict, holm_p: float | None) -> str:
    """Registration pass_rule, on read data."""
    if st.get("decided", 0) < MIN_DECIDED:
        return "INSUFFICIENT"
    lb = (st.get("net_r_ci95_3day") or [None])[0]
    if st.get("lift_pts") is not None and st["lift_pts"] > 0 and holm_p is not None and holm_p < 0.05 \
            and lb is not None and lb > 0:
        return "PASS ON READ DATA"
    return "FAIL"


def _shifted(X: pd.DataFrame, M, tag: str) -> pd.DataFrame:
    """The same trades entered at another delay (columns written by f4wf.build)."""
    Y = X.dropna(subset=[f"i0{tag}"]).copy()
    Y["i0"], Y["e"], Y["mtm"] = Y[f"i0{tag}"].astype(int), Y[f"e{tag}"], Y[f"mtm{tag}"]
    for t2 in range(3):
        Y[f"c{t2}"], Y[f"k{t2}"] = Y[f"c{t2}{tag}"].astype(int), Y[f"k{t2}{tag}"].astype(int)
        Y[f"r{t2}"] = W.net_r(M, Y, t2)
    return Y.drop(columns=[c for c in ("mfe", "mae0", "mae1", "mae2") if c in Y])


def evaluate(B: dict) -> dict:
    Tr, R, M = B["T"], B["R"], B["M"]
    masks = criteria_masks(Tr)
    test = ((Tr["t"] >= B["start"]) & (Tr["t"] < TEST_END)).to_numpy()
    fore = ((Tr["t"] >= FORENSIC[0]) & (Tr["t"] < FORENSIC[1])).to_numpy()
    test_days = int(Tr[test]["tdate"].nunique())
    units, ps = {}, []
    for c in UNITS:
        for ti, T in enumerate(TPS):
            X = Tr[masks[c] & test]
            st = W.unit_stats(X, R, ti)
            st["per_trading_day"] = round(len(X) / test_days, 3) if test_days else None
            units[f"{c}|+{int(T)}"] = st
            ps.append(st.get("lift_p", 1.0))
    for (u, st), hp in zip(units.items(), W.holm(ps)):
        st["holm_p"] = round(hp, 4)
        st["verdict"] = verdict(st, hp)
    # the raw setups over the same span, for context (no criterion)
    raw = {}
    for s in ("S1", "S2"):
        for ti, T in enumerate(TPS):
            raw[f"{s}|+{int(T)}"] = W.unit_stats(Tr[(Tr["setup"] == s).to_numpy() & test], R, ti)
    # reported, decides nothing
    extra = {}
    for c in UNITS:
        X = Tr[masks[c] & test]
        rec = {}
        for ti, T in enumerate(TPS):
            u = {}
            u["by_year"] = {str(y): W.unit_stats(g, R, ti) for y, g in X.groupby(X["t"].dt.year)}
            u["by_direction"] = {("BUY" if d == 1 else "SELL"): W.unit_stats(g, R, ti) for d, g in X.groupby("d")}
            u["forensic_period_read"] = W.unit_stats(Tr[masks[c] & fore], R, ti)
            u["entry_+0min"] = W.unit_stats(_shifted(X, M, "_d0"), R, ti) if len(X) else {"n": 0}
            st = {}
            for lab, kw in (("spread_x2", {"spread_mult": 2.0}), ("entry_slip_0.50", {"entry_slip": 0.50}),
                            ("fundingpips_5_per_side", {"comm_oz": W.FP_COMM_OZ})):
                if len(X):
                    r = W.net_r(M, X, ti, **kw)
                    st[lab] = {"net_r": round(float(r.mean()), 4), "net_r_ci95_3day": W.block_ci(r, X["tdate"].to_numpy())}
            u["stress"] = st
            rec[f"+{int(T)}"] = u
        extra[c] = rec
    return {"units": units, "raw_setups": raw, "test_trading_days": test_days, "reported": extra,
            "power": power(units, Tr, test_days), "reference_trades": reference(B, masks)}


def power(units: dict, Tr: pd.DataFrame, test_days: int) -> dict:
    """Decided trades and trading days the unseen-data evaluation needs (80% power, 10-point lift, one-sided 5%,
    design effect 1.3), at each unit's frequency on the test span."""
    out = {}
    for u, st in units.items():
        if not st.get("decided"):
            continue
        p0 = (st.get("random_rate_matched") or 50.0) / 100
        p1 = min(p0 + 0.10, 0.99)
        n = ((1.645 * math.sqrt(p0 * (1 - p0)) + 0.8416 * math.sqrt(p1 * (1 - p1))) / 0.10) ** 2 * 1.3
        per_day = st["decided"] / test_days
        out[u] = {"decided_needed": int(math.ceil(n)), "decided_per_trading_day": round(per_day, 3),
                  "trading_days_needed": int(math.ceil(n / per_day)) if per_day > 0 else None}
    return out


def reference(B: dict, masks: dict) -> list:
    Tr = B["T"]
    out = []
    for k, (tb, d, s) in enumerate(W.REFERENCE, start=1):
        t_bar = pd.Timestamp(tb, tz="UTC")
        sel = ((Tr["t_bar"] == t_bar) & (Tr["d"] == d) & (Tr["setup"] == s)).to_numpy()
        rec = {"trade": k, "signal_bar_utc": tb, "dir": "BUY" if d == 1 else "SELL", "setup": s}
        if not sel.any():
            rec["in_event_set"] = False
            rec["note"] = "not an event under the registered rules (its bar is excluded: the first hour after the daily break)"
            out.append(rec)
            continue
        j = int(np.nonzero(sel)[0][0])
        x = Tr.iloc[j]
        rec["in_event_set"] = True
        rec["meets"] = {c: bool(masks[c][j]) for c in UNITS}
        rec["entry_+5min"] = round(float(x["e"]), 2)
        rec["result_+5min"] = {f"+{int(T)}": {1: "won", 0: "stopped", -1: "open"}[int(x[f"c{ti}"])] for ti, T in enumerate(TPS)}
        out.append(rec)
    return out


def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def run(rd: str, store: str) -> dict:
    m5, rep = b33.load(rd, store)
    m5 = m5[m5.index < W.END]
    B = W.build(m5)
    ev = evaluate(B)
    return {"registration": REG, "code_sha256": code_hash(), "f4wf_code_sha256": W.code_hash(),
            "input": {"rows_5m": int(len(m5)), "first": str(m5.index[0]), "last": str(m5.index[-1]),
                      "sha256_close": hashlib.sha256(m5["close"].to_numpy().tobytes()).hexdigest()[:16]},
            "warmup_end": str(B["start"].date()), "test_span": [str(B["start"].date()), str(TEST_END.date())],
            "events": B["events"], "random_entries": int(len(B["R"])),
            "criteria": {c: {"setup": s, "requires": list(req)} for c, (s, req) in CRITERIA.items()}, **ev}


def trial_lines(res: dict, path: str) -> int:
    from datetime import datetime, timezone
    k = 0
    with open(path, "a") as fh:
        for unit, st in res["units"].items():
            fh.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(), "registration": REG, "run": "r1",
                                 "partition": "read-2020-2026", "kind": "fixed-criterion", "code_sha256": res["code_sha256"],
                                 "input_sha256": res["input"]["sha256_close"], "unit": unit,
                                 "n": st.get("n", 0), "decided": st.get("decided", 0),
                                 "tp_first": (st["rate"] / 100) if st.get("rate") is not None else None,
                                 "net_r_mean": st.get("net_r"), "net_r_ci95": st.get("net_r_ci95_3day"),
                                 "lift_mean": (st["lift_pts"] / 100) if st.get("lift_pts") is not None else None,
                                 "holm_p": st.get("holm_p"), "verdict": st.get("verdict")}) + "\n")
            k += 1
    return k


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials")
    a = ap.parse_args(argv)
    res = run(a.rd, a.store)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
        fh.write("\n")
    if a.trials:
        print("trial lines", trial_lines(res, a.trials))
    print(json.dumps({u: res["units"][u]["verdict"] for u in res["units"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
