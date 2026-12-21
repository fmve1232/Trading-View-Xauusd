"""QPEE-SQ1 (research/registrations/QPEE-SQ1.json, approved 2026-12-21): the day's sequence on XAUUSD. On trading days
that open in the middle half of the previous day's range (C1): S1 = the day's first sweep or breakout of the previous
day's high / low; S2 = London's first sweep or breakout of the Asia high / low after an S1 in Asia; S3 = New York's
first sweep or breakout of the London high / low after an S2. Sweeps are entered with QPEE-LB1's R1 (reversal, the
structural stop), breakouts with its E0 (continuation, 13 s stop), +10 s decides; fills, races, costs, sizing and the
matched controls are QPEE-LB1's / QPEE-SW1's functions, used unchanged. Development 2010-2019 is descriptive; 2009 (never
read) is opened once, only for candidates that pass on development. RESEARCH ONLY: never imported by production.

  python -m quantum.research.qpee_sq1 develop  --cache <dir> --out research/results/qpee_sq1_development.json --trials research/trials.jsonl
  python -m quantum.research.qpee_sq1 gate2009 --cache <dir> --out research/results/qpee_sq1_gate2009.json
  python -m quantum.research.qpee_sq1 test     --cache <dir> --dev research/results/qpee_sq1_development.json \
      --gate research/results/qpee_sq1_gate2009.json --out research/results/qpee_sq1_test.json --trials research/trials.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

from . import qpee_lb1 as L
from . import qpee_nr1 as N
from . import qpee_stats as Q
from . import qpee_sw1 as S
from . import qpee_sweep_data as D

REG = "QPEE-SQ1"
PARTS = {"development": (2010, 2019), "test": (2009, 2009)}
REF = S.REF
DELAY = L.DELAY
TPS = L.TPS                              # (10, 15, 20): +10 s decides, +15 / +20 reported
DECIDE_T = 10.0
MIN_DECIDED = {"development": 100, "test": 30}
MID = (0.25, 0.75)                       # C1: the open inside the middle half of the previous day's range
ASIA_END_H, LON, NY = 7, (7, 12), (12, 20)
STEPS = ("S1", "S2", "S3")
ENTRY = {"sweep": "R1", "break": "E0"}
CANDS = tuple(f"{st}-{'SW' if k == 'sweep' else 'BR'}" for st in STEPS for k in ("sweep", "break"))
SEED = 20261220


class LockedError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ the sequence
def c1_of(o: float, pdh: float, pdl: float) -> tuple[bool, float]:
    """C1: the open's position in the previous day's range, and whether it is inside the middle half (bounds included)."""
    p = float((o - pdl) / (pdh - pdl))
    return MID[0] <= p <= MID[1], p


def first_touch(h, l, c, idx, hi: float, lo: float):
    """The first bar in idx trading above hi or below lo: (status, i, side). status: 'sweep' (closed strictly back
    inside), 'break' (closed beyond), 'both' (beyond both levels: excluded), 'at' (closed exactly at the level:
    excluded); None when no bar touches."""
    for i in idx:
        up, dn = h[i] > hi, l[i] < lo
        if up and dn:
            return "both", int(i), 0
        if up or dn:
            side = 1 if up else -1
            L_ = hi if up else lo
            x = side * (c[i] - L_)
            return ("break" if x > 0 else "sweep" if x < 0 else "at"), int(i), side
    return None


def sequence(b: pd.DataFrame) -> tuple[list, dict]:
    """The S1u / S2u / S3u touches of every trading day on 15-minute mid bars, each from bars up to its own close, with
    the day's C1 and chain flags. Returns ([(event, kind)], counts). event['cond'] = the step belongs to the sequence
    (S1: C1; S2: C1 and a typed S1 closed by 07:00 UTC; S3: a conditioned S2)."""
    o, h, l, c = (b[x].to_numpy(float) for x in ("o", "h", "l", "c"))
    td, wk, hr = b["tdate"].to_numpy(), b["week"].to_numpy(), b["hour"].to_numpy()
    excl = S.exclusion(b)
    tt = b.index
    end_ms = ((b.index + pd.Timedelta(minutes=15)).as_unit("ms").asi8).astype(np.int64)
    days, starts = np.unique(td, return_index=True)             # bars are in time order, so trading dates are too
    ends = np.r_[starts[1:], len(td)]
    out = []
    cnt = {"days": 0, "c1_days": 0, "flat_previous_day": 0, **{f"{s}_{k}": 0 for s in STEPS
                                                               for k in ("touch", "both", "at", "none", "cond")}}

    def event(i, side, kind, level, typ, step, cond, c1, p):
        d = int(td[i])
        return ({"i": int(i), "t_bar": tt[i], "side": int(side), "level": float(level), "type": typ, "group": step,
                 "all_types": [typ], "open": float(o[i]), "high": float(h[i]), "low": float(l[i]), "close": float(c[i]),
                 "s": float(c[i] / REF), "tdate": d, "week": int(wk[i]), "month": int(pd.Timestamp(d, unit="D").year * 100
                                                                                     + pd.Timestamp(d, unit="D").month),
                 "hour": int(hr[i]), "excluded": bool(excl[i]), "excl_reason": str(excl[i]), "bar_ms": 900000,
                 "atr": np.nan, "step": step, "cond": bool(cond), "c1": bool(c1), "open_pos": p}, kind)

    for k in range(1, len(days)):
        d = days[k]
        idx, pidx = np.arange(starts[k], ends[k]), np.arange(starts[k - 1], ends[k - 1])
        cnt["days"] += 1
        pdh, pdl = float(h[pidx].max()), float(l[pidx].min())
        rng = pdh - pdl
        if not rng > 0:
            cnt["flat_previous_day"] += 1
            continue
        c1, p = c1_of(o[idx[0]], pdh, pdl)
        cnt["c1_days"] += int(c1)
        day_07 = (int(d) * 86400 + ASIA_END_H * 3600) * 1000           # 07:00 UTC on the trading date's calendar day
        # S1u: the day's first touch of the previous day's high / low
        s1 = first_touch(h, l, c, idx, pdh, pdl)
        s1_typed = s1 is not None and s1[0] in ("sweep", "break")
        _tally(cnt, "S1", s1)
        if s1_typed:
            st, i, side = s1
            out.append(event(i, side, st, pdh if side == 1 else pdl, "PDH" if side == 1 else "PDL", "S1", c1, c1, p))
            cnt["S1_cond"] += int(c1)
        s1_asia = s1_typed and end_ms[s1[1]] <= day_07
        # S2u: London's first touch of the day's Asia high / low (known at 07:00 UTC)
        asia = idx[(hr[idx] >= 22) | (hr[idx] < ASIA_END_H)]
        lon = idx[(hr[idx] >= LON[0]) & (hr[idx] < LON[1])]
        s2 = None
        if len(asia) and len(lon):
            s2 = first_touch(h, l, c, lon, float(h[asia].max()), float(l[asia].min()))
        _tally(cnt, "S2", s2 if len(asia) and len(lon) else None)
        s2_typed = s2 is not None and s2[0] in ("sweep", "break")
        s2_cond = s2_typed and c1 and s1_asia
        if s2_typed:
            st, i, side = s2
            lvl = float(h[asia].max()) if side == 1 else float(l[asia].min())
            out.append(event(i, side, st, lvl, "ASH" if side == 1 else "ASL", "S2", s2_cond, c1, p))
            cnt["S2_cond"] += int(s2_cond)
        # S3u: New York's first touch of the London high / low (known at 12:00 UTC)
        ny = idx[(hr[idx] >= NY[0]) & (hr[idx] < NY[1])]
        s3 = None
        if len(lon) and len(ny):
            s3 = first_touch(h, l, c, ny, float(h[lon].max()), float(l[lon].min()))
        _tally(cnt, "S3", s3 if len(lon) and len(ny) else None)
        if s3 is not None and s3[0] in ("sweep", "break"):
            st, i, side = s3
            lvl = float(h[lon].max()) if side == 1 else float(l[lon].min())
            out.append(event(i, side, st, lvl, "LOH" if side == 1 else "LOL", "S3", s2_cond, c1, p))
            cnt["S3_cond"] += int(s2_cond)
    out.sort(key=lambda x: (x[0]["i"], x[0]["step"]))
    return out, cnt


def _tally(cnt: dict, step: str, r) -> None:
    if r is None:
        cnt[f"{step}_none"] += 1
    elif r[0] in ("both", "at"):
        cnt[f"{step}_{r[0]}"] += 1
    else:
        cnt[f"{step}_touch"] += 1


# ------------------------------------------------------------------------------------------------ trades
def event_rows(mk: S.Market, ev: dict, k: int, kind: str, terc, b_terc) -> list:
    """QPEE-LB1's R1 (sweeps) or E0 (breakouts) rows for one event: the same calls in the same order as
    qpee_lb1.event_rows (tests/test_qpee_sq1.py checks the rows are equal), without H2C."""
    s = ev["s"]
    t0 = S.bar_end_ms(ev)
    common = {"ev": k, "kind": kind, "type": ev["type"], "group": ev["group"], "side": ev["side"], "hour": ev["hour"],
              "session": S.session(ev["hour"]), "year": ev["t_bar"].year, "has_pwh": False,
              "step": ev["step"], "cond": ev["cond"], "c1": ev["c1"]}
    if kind == "break":
        d = ev["side"]
        base = {**common, "entry": "E0", "d": d, "aligned": None}
        f = S.first_tick_fill(mk, t0 + DELAY * 1000, d, "today", s)
        if f is None:
            return L._missed(base, ev["tdate"])
        t_f, px = f
        sl = px - d * L.SL_S * s
        ctrl, status = L.control3(mk, b_terc, terc, t_f, d, L.SL_S)
        return L._rows(base, mk, d, t_f, px, sl, s, ctrl, status)
    d = -ev["side"]
    base = {**common, "entry": "R1", "d": d, "aligned": None}
    f = S.entry_fill(mk, ev, "R1", "today", DELAY, mk.b15, s)
    if f is None:
        return L._missed(base, ev["tdate"])
    _, _, t_f, px = f
    sl, taken = S.stop_for(ev, "R1", d, px, "struct", s)
    if not taken:
        return L._missed(base, S.tdate_of_ms(t_f), filled=True)
    ctrl, status = L.control3(mk, b_terc, terc, t_f, d, abs(px - sl) / s)
    return L._rows(base, mk, d, t_f, px, sl, s, ctrl, status)


_POOL: dict = {}


def _chunk(idx):
    a = _POOL
    out = []
    for k in idx:
        ev, kind = a["events"][k]
        out += [{**x, "_o": (k, n)} for n, x in enumerate(event_rows(a["mk"], ev, k, kind, a["terc"], a["b_terc"]))]
    return out


def simulate(mk: S.Market, events: list, years: tuple, workers: int = 1, keep=None) -> pd.DataFrame:
    """Trade rows of every kept event in `years` (keep(ev) -> bool narrows them further); identical whatever the worker
    count."""
    terc = S.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    idx = [k for k, (ev, _) in enumerate(events) if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]
           and (keep is None or keep(ev))]
    _POOL.update(mk=mk, events=events, terc=terc, b_terc=b_terc)
    if workers <= 1 or len(idx) < 2 * workers:
        parts = [_chunk(idx)]
    else:
        import multiprocessing as mp
        chunks = [idx[i::workers * 8] for i in range(workers * 8)]
        with mp.get_context("fork").Pool(workers) as pool:
            parts = pool.map(_chunk, chunks)
    _POOL.clear()
    rows = sorted((r for p in parts for r in p), key=lambda r: r["_o"])
    df = pd.DataFrame(rows).drop(columns="_o") if rows else pd.DataFrame()
    for col in ("ctrl_win", "ctrl_r", "win", "r", "r2", "S", "mfe", "mae", "minutes_held", "improve", "outcome",
                "ctrl_status"):
        if len(df) and col not in df:
            df[col] = np.nan
    return df


# ------------------------------------------------------------------------------------------------ statistics
def rows_of(df: pd.DataFrame, step: str, kind: str, T: float, which: str = "cond") -> pd.DataFrame:
    """One cell's rows: which = 'cond' (the sequence), 'all' (unconditioned: every day) or 'not' (days outside it)."""
    if not len(df):
        return df
    m = (df["step"] == step) & (df["entry"] == ENTRY[kind]) & (df["T"] == T)
    if which == "cond":
        m &= df["cond"] == True
    elif which == "not":
        m &= df["cond"] == False
    return df[m]


def _taken(g: pd.DataFrame) -> pd.DataFrame:
    return g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort") if len(g) else g


def no_info(g: pd.DataFrame, T: float) -> float | None:
    """The stop / target geometry's own target-first rate, mean of S / (S + T) over the decided trades."""
    t = _taken(g)
    if not len(t):
        return None
    dec = t["win"].notna().to_numpy()
    sv = t["S"].to_numpy(float)[dec]
    return float(np.mean(sv / (sv + T))) if len(sv) else None


def cell(g: pd.DataFrame, T: float, full: bool = True) -> dict:
    t = _taken(g)
    out = {"signals": int(len(g)), "filled": int(g["filled"].sum()) if len(g) else 0, "taken_n": int(len(t)),
           "net_r_per_signal": Q.boot(g["r_sig"].to_numpy(float), g["day"].to_numpy(), seed=SEED) if len(g) else {"n": 0}}
    out.update(S.cell_stats(t, full=full))
    out["mde_lift"] = L.mde(out.get("lift"))
    out["no_info_tp_first"] = no_info(g, T)
    return out


def seq_effect(df: pd.DataFrame, step: str, kind: str, T: float) -> dict:
    """The sequence's own effect: target-first and net R of the conditioned trades minus the not-conditioned ones of the
    same step and entry (days resampled jointly)."""
    a, b = _taken(rows_of(df, step, kind, T, "cond")), _taken(rows_of(df, step, kind, T, "not"))
    out = {}
    for name, col in (("tp_first", "win"), ("net_r", "r")):
        if not len(a) or not len(b):
            out[name] = {"n1": int(len(a)), "n2": int(len(b))}
            continue
        ya, yb = a[col].to_numpy(float), b[col].to_numpy(float)
        ma, mb = ~np.isnan(ya), ~np.isnan(yb)
        out[name] = Q.boot_diff(ya[ma], a["day"].to_numpy()[ma], yb[mb], b["day"].to_numpy()[mb], seed=SEED)
    return out


def tables(df: pd.DataFrame, events: list, cnt: dict, years: tuple) -> dict:
    ev = [(e, k) for e, k in events if years[0] <= e["t_bar"].year <= years[1]]
    out = {"counts": cnt, "events": {}, "cells": {}, "sequence_effect": {}}
    for st in STEPS:
        for kind in ("sweep", "break"):
            sel = [e for e, k in ev if e["step"] == st and k == kind]
            out["events"][f"{st}-{kind}"] = {
                "all_days": len(sel), "sequence": sum(1 for e in sel if e["cond"]),
                "excluded_sequence": sum(1 for e in sel if e["cond"] and e["excluded"]),
                "excluded_by_reason": pd.Series([e["excl_reason"] for e in sel if e["excluded"]]).value_counts().to_dict()}
    if not len(df):
        return out
    for st in STEPS:
        for kind in ("sweep", "break"):
            for T in TPS:
                for which in ("cond", "all", "not"):
                    g = rows_of(df, st, kind, T, which)
                    out["cells"][f"{st}-{kind}|{T:g}|{which}"] = cell(g, T, full=which == "cond")
            out["sequence_effect"][f"{st}-{kind}|10"] = seq_effect(df, st, kind, DECIDE_T)
    return out


def _kind_of(e: dict) -> str:
    x = e["side"] * (e["close"] - e["level"])
    return "break" if x > 0 else "sweep"


def verdicts(df: pd.DataFrame, partition: str, only: set | None = None) -> dict:
    """The six candidates at +10 s (or the subset `only`): Holm over those listed; PASS needs lift > 0 with Holm p <
    0.05, the lower 95% bound of net R per trade > 0 and the partition's minimum decided."""
    res, keys, ps = {}, [], []
    for key in CANDS:
        if only is not None and key not in only:
            continue
        st, k = key.split("-")
        kind = "sweep" if k == "SW" else "break"
        t = _taken(rows_of(df, st, kind, DECIDE_T, "cond"))
        s_ = S.cell_stats(t, full=False)
        s_["mde_lift"] = L.mde(s_.get("lift"))
        s_["no_info_tp_first"] = no_info(rows_of(df, st, kind, DECIDE_T, "cond"), DECIDE_T)
        res[key] = s_
        keys.append(key)
        ps.append((s_.get("lift") or {}).get("p_one_sided"))
    for key, p in zip(keys, Q.holm(ps)):
        s_ = res[key]
        lo = ((s_.get("net_r") or {}).get("ci95") or [None])[0]
        ok = p is not None and p < 0.05 and ((s_.get("lift") or {}).get("mean") or 0) > 0 and lo is not None and lo > 0
        s_["holm_p"] = p
        s_["verdict"] = "INSUFFICIENT" if s_.get("decided", 0) < MIN_DECIDED[partition] else ("PASS" if ok else "FAIL")
    return res


def ninety(tab: dict) -> dict:
    best, scanned = None, 0
    for k, v in tab.get("cells", {}).items():
        if not k.endswith("|cond") or (v.get("decided") or 0) < 100 or v.get("tp_first") is None:
            continue
        scanned += 1
        if best is None or v["tp_first"] > best["tp_first"]:
            best = {"cell": k, "tp_first": v["tp_first"], "decided": v["decided"], "wilson95": v.get("wilson95"),
                    "control_tp_first": v.get("control_tp_first"), "no_info_tp_first": v.get("no_info_tp_first")}
    return {"best": best, "cells_scanned": scanned, "wording": "90% is not supported by this data"
            if not (best and best["wilson95"] and best["wilson95"][0] >= 0.90) else "90% is supported"}


# ------------------------------------------------------------------------------------------------ 2009 data gate
def gate2009(cache: str) -> dict:
    """Before any 2009 event is formed: hour coverage per month, crossed minute quotes and the daylight-saving clock
    check (counts only, no outcome)."""
    hrs = D.trading_hours("2009-01-01", "2009-12-31")
    have = pd.Series([os.path.exists(D.path_for(cache, ts)) for ts in hrs], index=hrs)
    by_m = have.groupby(hrs.strftime("%Y-%m")).agg(["sum", "count"])
    cov = {m: round(float(r["sum"] / r["count"]), 4) for m, r in by_m.iterrows()}
    months = sorted(m for m, v in cov.items() if v >= 0.99)
    res = {"registration": REG, "code_sha256": code_hash(), "coverage_by_month": cov, "months_kept": months,
           "months_left_out": sorted(m for m, v in cov.items() if v < 0.99), "checks": {}}
    p = os.path.join(cache, "min", "2009.npz")
    if not os.path.exists(p):
        res["checks"]["minutes"] = {"ok": False, "status": "NOT RUN: 2009 minute file not built"}
        res["pass"] = False
        return res
    z = np.load(p)
    t = pd.to_datetime(z["t"], unit="s", utc=True)
    crossed = int((z["ac"] < z["bc"]).sum()) if len(t) else 0
    res["checks"]["crossed_quotes"] = {"ok": len(t) > 0 and crossed == 0, "crossed_minutes": crossed, "minutes": int(len(t))}
    hr = t.hour.to_numpy()
    summer = S._ny_summer(t) if len(t) else np.zeros(0, bool)
    dst = {}
    for lab, msk in (("ny_summer", summer), ("ny_winter", ~summer)):
        cnt = np.bincount(hr[msk], minlength=24).astype(float)
        dst[lab] = int(np.argmin(cnt[[20, 21, 22, 23]]) + 20) if msk.any() else None
    res["checks"]["utc_dst"] = {"ok": dst.get("ny_summer") == 21 and dst.get("ny_winter") == 22, **dst,
                                "expected": "21 in New York summer time, 22 in winter (17:00 New York)"}
    res["checks"]["coverage"] = {"ok": len(months) > 0, "months_kept": len(months)}
    res["pass"] = all(v["ok"] for v in res["checks"].values())
    return res


# ------------------------------------------------------------------------------------------------ runs
def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def _hashes() -> dict:
    def h(mod):
        return hashlib.sha256(open(mod.__file__, "rb").read()).hexdigest()[:16]
    return {"qpee_sq1": code_hash(), "qpee_lb1": L.code_hash(), "qpee_sw1": S.code_hash(), "qpee_nr1": N.code_hash(),
            "qpee_stats": h(Q), "qpee_sweep_data": h(D)}


def _passed(dev_path: str) -> set:
    with open(dev_path) as f:
        dev = json.load(f)
    if dev.get("registration") != REG or dev.get("partition") != "development":
        raise LockedError(f"{dev_path} is not this study's development result")
    return {k for k, v in dev["verdicts"].items() if v.get("verdict") == "PASS"}


def run(cmd: str, cache: str, workers: int = 1, dev_path: str | None = None, gate_path: str | None = None) -> dict:
    name = {"develop": "development", "test": "test"}[cmd]
    a, b = PARTS[name]
    only, months = None, None
    if name == "test":
        only = _passed(dev_path)
        if not only:
            raise LockedError("no candidate passed on development: 2009 stays sealed")
        with open(gate_path) as f:
            g = json.load(f)
        if not g.get("pass"):
            raise LockedError("the 2009 data gate did not pass: TEST NOT RUN")
        months = {int(m.replace("-", "")) for m in g["months_kept"]}
    years = list(range(a, b + 1))
    mk = S.load_market(cache, years)
    events, cnt = sequence(mk.b15)
    if months is not None:                                  # 2009: months under the coverage line are left out
        for e, _ in events:
            if e["month"] not in months and not e["excluded"]:
                e["excluded"], e["excl_reason"] = True, "month_not_covered"
    keep = None if only is None else (lambda e: f"{e['step']}-{'SW' if _kind_of(e) == 'sweep' else 'BR'}" in only and e["cond"])
    df = simulate(mk, events, (a, b), workers, keep)
    res = {"registration": REG, "partition": name, "years": [a, b], "loaded_years": years, "code_sha256": _hashes(),
           "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "tables": tables(df, events, cnt, (a, b))}
    res["verdicts"] = verdicts(df, name, only)
    res["ninety"] = ninety(res["tables"])
    if name == "development":
        passed = [k for k, v in res["verdicts"].items() if v.get("verdict") == "PASS"]
        res["verdict"] = "PROMISING ON READ DATA (2009 is opened for: " + ", ".join(passed) + ")" if passed else \
            "NO EDGE (no development pass: 2009 stays sealed)"
    else:
        res["verdict"] = ("PASSED ON 2009" if any(v.get("verdict") == "PASS" for v in res["verdicts"].values())
                          else "PROMISING ON READ DATA; NOT CONFIRMED ON 2009")
        res["months_kept"] = sorted(months)
    return res


def trial_lines(res: dict, path: str) -> int:
    from . import harness as H
    n = 0
    for key, st in res["verdicts"].items():
        nr = st.get("net_r") or {}
        H.log_trial(path, {"registration": REG, "run": "r1", "partition": res["partition"], "kind": "candidate",
                           "code_sha256": res["code_sha256"]["qpee_sq1"], "input_sha256": res["input_sha256"], "unit": key,
                           "n": st.get("n"), "decided": st.get("decided"), "tp_first": st.get("tp_first"),
                           "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                           "lift_mean": (st.get("lift") or {}).get("mean"), "holm_p": st.get("holm_p"),
                           "verdict": st.get("verdict")})
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("develop", "gate2009", "test"))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials")
    ap.add_argument("--dev")
    ap.add_argument("--gate")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    if a.cmd in ("develop", "test") and os.path.exists(a.out):
        raise LockedError(f"each partition is read once: {a.out} exists")
    if a.cmd == "gate2009":
        res = gate2009(a.cache)
    else:
        if a.cmd == "test" and not (a.dev and a.gate):
            raise SystemExit("test needs --dev and --gate")
        res = run(a.cmd, a.cache, a.workers, a.dev, a.gate)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=S._json)
    if a.trials and a.cmd != "gate2009":
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    print(a.out)
    return 0 if a.cmd != "gate2009" or res.get("pass") else 3


if __name__ == "__main__":
    sys.exit(main())
