"""QPEE-CF1 (research/registrations/QPEE-CF1.json, approved 2026-12-21): confirmation of the two leads, rules unchanged.
  S2-BR = QPEE-SQ1's S2 breakout (qpee_sq1.sequence / event_rows), +10 s decides;
  LEAD  = QPEE-LB1's previous-week-high breakout (qpee_lb1.detect / event_rows, E0, has PWH), +15 s decides.
Part A replicates them once on HistData ticks 2020-01 .. 2026-11 (2019 = warm-up), behind a per-year data gate. Part B
reads them once, later, on the website's stored Twelve Data bars from 2026-12-22 (5-minute race, half-spread on the
closing side, matched random entries of the same ISO week). RESEARCH ONLY: never imported by production.

  python -m quantum.research.qpee_cf1 gate-a  --cache <dir> --out research/results/qpee_cf1_gate_a.json
  python -m quantum.research.qpee_cf1 part-a  --cache <dir> --gate research/results/qpee_cf1_gate_a.json \
      --out research/results/qpee_cf1_part_a.json --trials research/trials.jsonl
  python -m quantum.research.qpee_cf1 count-b --store <market-data dir>
  python -m quantum.research.qpee_cf1 part-b  --store <market-data dir> --out research/results/qpee_cf1_part_b.json --trials research/trials.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import qpee_lb1 as L
from . import qpee_nr1 as N
from . import qpee_sq1 as Q1
from . import qpee_stats as Q
from . import qpee_sw1 as S
from . import qpee_sweep_data as D

REG = "QPEE-CF1"
YEARS_A, WARM, LAST_MONTH = (2020, 2026), 2019, 202611
RULES = {"S2-BR": 10.0, "LEAD": 15.0}         # the deciding target of each rule (s)
MIN_DECIDED, MIN_YEARS = 30, 4
B_START, B_LEVELS_FROM, B_DEADLINE = "2026-12-22", "2026-12-01", "2028-12-31"
DELAY_MS, HORIZON_MS, SL_S = 60_000, 24 * 3_600_000, L.SL_S
SEED = 20261221


class LockedError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ the two rules
def rule_events(b15: pd.DataFrame) -> list:
    """[(event, kind, rule)] of both rules on 15-minute mid bars, each from the original module's detector unchanged:
    S2-BR = qpee_sq1.sequence's conditioned S2 breakouts; LEAD = qpee_lb1.detect's breakouts whose broken levels include
    PWH."""
    out = [(e, k, "S2-BR") for e, k in Q1.sequence(b15)[0] if e["step"] == "S2" and k == "break" and e["cond"]]
    out += [(e, k, "LEAD") for e, k in L.detect(b15) if k == "break" and "PWH" in e["all_types"]]
    out.sort(key=lambda x: (x[0]["i"], x[2]))
    return out


# ------------------------------------------------------------------------------------------------ Part A: gate
def gate_year(cache: str, y: int, last_month: int | None = None) -> dict:
    """QPEE-SQ1's 2009 gate for one year: hour coverage per month, crossed minute quotes, the daylight-saving check."""
    end = f"{y}-12-31" if last_month is None or last_month // 100 != y else \
        (pd.Timestamp(year=y, month=last_month % 100, day=1) + pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
    hrs = D.trading_hours(f"{y}-01-01", end)
    have = pd.Series([os.path.exists(D.path_for(cache, ts)) for ts in hrs], index=hrs)
    by_m = have.groupby(hrs.strftime("%Y-%m")).agg(["sum", "count"])
    cov = {m: round(float(r["sum"] / r["count"]), 4) for m, r in by_m.iterrows()}
    out = {"coverage_by_month": cov, "months_kept": sorted(m for m, v in cov.items() if v >= 0.99), "checks": {}}
    p = os.path.join(cache, "min", f"{y}.npz")
    if not os.path.exists(p):
        out["checks"]["minutes"] = {"ok": False, "status": "NOT RUN: minute file not built"}
        out["kept"] = False
        return out
    z = np.load(p)
    t = pd.to_datetime(z["t"], unit="s", utc=True)
    crossed = int((z["ac"] < z["bc"]).sum()) if len(t) else 0
    out["checks"]["crossed_quotes"] = {"ok": len(t) > 0 and crossed == 0, "crossed_minutes": crossed, "minutes": int(len(t))}
    hr = t.hour.to_numpy()
    summer = S._ny_summer(t) if len(t) else np.zeros(0, bool)
    dst = {}
    for lab, msk, want in (("ny_summer", summer, 21), ("ny_winter", ~summer, 22)):
        if not msk.any():
            dst[lab] = None
            continue
        cnt = np.bincount(hr[msk], minlength=24).astype(float)
        dst[lab] = int(np.argmin(cnt[[20, 21, 22, 23]]) + 20)
    seen = [(lab, want) for lab, want in (("ny_summer", 21), ("ny_winter", 22)) if dst[lab] is not None]
    out["checks"]["utc_dst"] = {"ok": bool(seen) and all(dst[lab] == want for lab, want in seen), **dst}
    out["checks"]["coverage"] = {"ok": len(out["months_kept"]) > 0, "months_kept": len(out["months_kept"])}
    out["kept"] = all(v["ok"] for v in out["checks"].values())
    return out


def gate_a(cache: str) -> dict:
    years = {y: gate_year(cache, y, LAST_MONTH) for y in range(YEARS_A[0], YEARS_A[1] + 1)}
    kept = [y for y, g in years.items() if g["kept"]]
    months = sorted(m for y in kept for m in years[y]["months_kept"])
    return {"registration": REG, "code_sha256": code_hash(), "years": years, "years_kept": kept, "months_kept": months,
            "pass": len(kept) >= MIN_YEARS}


# ------------------------------------------------------------------------------------------------ Part A: trades
_POOL: dict = {}


def _rows_one(mk, ev, k, kind, rule, a) -> list:
    if rule == "S2-BR":
        rows = Q1.event_rows(mk, ev, k, kind, a["terc"], a["b_terc"])
    else:
        rows = L.event_rows(mk, ev, k, kind, a["terc"], a["b_terc"], a["atr"], a["h1_end"], a["tr"])
    return [{**r, "rule": rule} for r in rows]


def _chunk(idx):
    a = _POOL
    out = []
    for k in idx:
        ev, kind, rule = a["events"][k]
        out += [{**x, "_o": (k, n)} for n, x in enumerate(_rows_one(a["mk"], ev, k, kind, rule, a))]
    return out


def simulate_a(mk: S.Market, events: list, workers: int = 1) -> pd.DataFrame:
    terc = S.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    h1 = L.hour_bars(mk.b15)
    idx = [k for k, (ev, _, _) in enumerate(events) if not ev["excluded"]]
    _POOL.update(mk=mk, events=events, terc=terc, b_terc=b_terc, atr=N.atr15(mk.b15), h1_end=h1["end_ms"].to_numpy(),
                 tr=L.trend_1h(h1))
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
    for col in ("ctrl_win", "ctrl_r", "win", "r", "r2", "S", "mfe", "mae", "minutes_held", "improve", "outcome", "ctrl_status"):
        if len(df) and col not in df:
            df[col] = np.nan
    return df


def mark_out_of_scope(events: list, months: set) -> None:
    """Events outside the kept months (or after 2026-11) are excluded, with their reason."""
    for e, _, _ in events:
        if e["excluded"]:
            continue
        ym = int(e["month"])                                   # the trading date's month (both detectors set it)
        if not YEARS_A[0] * 100 + 1 <= ym <= LAST_MONTH:
            e["excluded"], e["excl_reason"] = True, "out_of_period"
        elif f"{ym // 100}-{ym % 100:02d}" not in months:
            e["excluded"], e["excl_reason"] = True, "month_not_covered"


# ------------------------------------------------------------------------------------------------ statistics (both parts)
def rule_rows(df: pd.DataFrame, rule: str, T: float) -> pd.DataFrame:
    if not len(df):
        return df
    return df[(df["rule"] == rule) & (df["T"] == T)]


def taken(g: pd.DataFrame) -> pd.DataFrame:
    return g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort") if len(g) else g


def verdicts(df: pd.DataFrame) -> dict:
    """Each rule at its own deciding target; Holm over the two; PASS needs lift > 0 with Holm p < 0.05, the lower 95%
    bound of net R > 0 and at least MIN_DECIDED decided trades."""
    res, ps = {}, []
    for rule, T in RULES.items():
        g = rule_rows(df, rule, T)
        s_ = S.cell_stats(taken(g), full=False)
        s_["mde_lift"] = L.mde(s_.get("lift"))
        s_["no_info_tp_first"] = Q1.no_info(g, T) if len(g) else None
        s_["target_s"] = T
        res[rule] = s_
        ps.append((s_.get("lift") or {}).get("p_one_sided"))
    for rule, p in zip(RULES, Q.holm(ps)):
        s_ = res[rule]
        lo = ((s_.get("net_r") or {}).get("ci95") or [None])[0]
        ok = p is not None and p < 0.05 and ((s_.get("lift") or {}).get("mean") or 0) > 0 and lo is not None and lo > 0
        s_["holm_p"] = p
        s_["verdict"] = "INSUFFICIENT" if s_.get("decided", 0) < MIN_DECIDED else ("PASS" if ok else "FAIL")
    return res


def tables(df: pd.DataFrame, events: list) -> dict:
    out = {"events": {}, "cells": {}, "by_year": {}}
    for rule in RULES:
        ev = [e for e, _, r in events if r == rule]
        out["events"][rule] = {"events": len(ev), "excluded": sum(e["excluded"] for e in ev),
                               "excluded_by_reason": pd.Series([e["excl_reason"] for e in ev if e["excluded"]]).value_counts().to_dict()}
        for T in (10.0, 15.0, 20.0):
            g = rule_rows(df, rule, T)
            c = S.cell_stats(taken(g), full=True) if len(g) else {"n": 0, "decided": 0}
            c["no_info_tp_first"] = Q1.no_info(g, T) if len(g) else None
            out["cells"][f"{rule}|{T:g}"] = c
        g = taken(rule_rows(df, rule, RULES[rule]))
        if len(g):
            for y, gy in g.groupby(g["year"]):
                w = gy["win"].dropna()
                out["by_year"][f"{rule}|{int(y)}"] = {"decided": int(len(w)), "tp_first": float(w.mean()) if len(w) else None,
                                                      "control": float(gy["ctrl_win"].mean()) if gy["ctrl_win"].notna().any() else None}
    return out


# ------------------------------------------------------------------------------------------------ Part B: stored bars
def calendar15(df: pd.DataFrame) -> pd.DataFrame:
    """The calendar fields of qpee_sw1.bars15 for stored 15-minute bars (open, high, low, close columns): trading date,
    ISO week, hour, minutes into the trading day, first bar of the week; trail_min = 60 (no tick counts in the store, so
    'missing_ticks' never applies)."""
    b = pd.DataFrame({"o": df["open"].astype(float), "h": df["high"].astype(float), "l": df["low"].astype(float),
                      "c": df["close"].astype(float)}, index=df.index)
    b["n"], b["minutes"] = 0.0, 15
    b["tdate"] = S.trading_date(b.index)
    b = b[(b["tdate"].to_numpy() + 3) % 7 < 5].copy()
    iso = pd.to_datetime(b["tdate"], unit="D").dt.isocalendar()
    b["week"] = (iso["year"] * 100 + iso["week"]).to_numpy()
    b["hour"] = b.index.hour
    ny_start = pd.to_datetime(b["tdate"], unit="D") - pd.Timedelta(hours=7)
    start_utc = ny_start.dt.tz_localize(S.NY, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    b["min_into_day"] = ((b.index - pd.DatetimeIndex(start_utc)) / pd.Timedelta(minutes=1)).to_numpy()
    b["trail_min"] = 60.0
    b["first_of_week"] = np.r_[True, b["week"].to_numpy()[1:] != b["week"].to_numpy()[:-1]]
    return b


def bars5(df: pd.DataFrame) -> dict:
    """5-minute bars as arrays; bars of weekend trading dates are dropped (as qpee_sw1.bars15 / calendar15 do)."""
    df = df[(S.trading_date(df.index) + 3) % 7 < 5]
    t = (df.index.as_unit("ms").asi8).astype(np.int64)
    td = S.trading_date(df.index)
    iso = pd.to_datetime(pd.Series(td), unit="D").dt.isocalendar()
    return {"t": t, **{k: df[c].to_numpy(float) for k, c in (("o", "open"), ("h", "high"), ("l", "low"), ("c", "close"))},
            "hour": df.index.hour.to_numpy(), "tdate": td, "week": (iso["year"] * 100 + iso["week"]).to_numpy()}


def half_spread(hour, s: float) -> float:
    return float(S.spread_today(hour)) * s / 2.0


def fill_b(b5: dict, t_from_ms: int, d: int, s: float):
    """(index, fill ms, fill price): the open of the first 5-minute bar starting at or after t_from_ms, plus half the
    spread for a buy (minus for a sell); None when no bar follows."""
    j = int(np.searchsorted(b5["t"], t_from_ms, side="left"))
    if j >= len(b5["t"]):
        return None
    return j, int(b5["t"][j]), float(b5["o"][j] + d * half_spread(b5["hour"][j], s))


def race_b(b5: dict, j: int, d: int, fill: float, sl: float, tps: tuple, s: float) -> list:
    """For each target: (outcome WIN / LOSS / AMBIGUOUS / TIMEOUT, exit ms, exit price), on the closing side (a long
    reads mid - half spread). The fill bar is raced; a bar touching both = AMBIGUOUS (the stop); a later bar opening
    beyond the stop = LOSS at that open; 24 h from the fill = TIMEOUT at the last close."""
    t, o, h, l, c, hr = (b5[k] for k in ("t", "o", "h", "l", "c", "hour"))
    t0 = int(t[j])
    out = []
    for tp in tps:
        res = None
        k = j
        last = j
        while k < len(t) and t[k] < t0 + HORIZON_MS:
            hs = -d * half_spread(hr[k], s)                  # closing side: bid for a long, ask for a short
            oo, hh, ll = o[k] + hs, h[k] + hs, l[k] + hs
            if k > j and d * (oo - sl) <= 0:
                res = ("LOSS", int(t[k]), float(oo))
                break
            hit_s = (ll <= sl) if d == 1 else (hh >= sl)
            hit_t = (hh >= tp) if d == 1 else (ll <= tp)
            if hit_s and hit_t:
                res = ("AMBIGUOUS", int(t[k]), float(sl))
                break
            if hit_s:
                res = ("LOSS", int(t[k]), float(sl))
                break
            if hit_t:
                res = ("WIN", int(t[k]), float(tp))
                break
            last = k
            k += 1
        if res is None:
            res = ("TIMEOUT", int(t[last]), float(c[last] - d * half_spread(hr[last], s)))
        out.append(res)
    return out


def trade_b(b5: dict, t_from_ms: int, d: int, s: float) -> dict | None:
    f = fill_b(b5, t_from_ms, d, s)
    if f is None:
        return None
    j, t_f, px = f
    sl = px - d * SL_S * s
    ex = race_b(b5, j, d, px, sl, tuple(px + d * T * s for T in (10.0, 15.0, 20.0)), s)
    res = {}
    for T, e in zip((10.0, 15.0, 20.0), ex):
        win = np.nan if e[0] == "TIMEOUT" else (1.0 if e[0] == "WIN" else 0.0)
        res[T] = {"outcome": e[0], "win": win, "r": S.r_of(None, d, px, sl, e, t_f, s, "today")}
    return {"t_fill": t_f, "fill": px, "sl": sl, "res": res}


def control_candidates(b5: dict, t_f: int, tdate: int, week: int) -> tuple:
    """(indexes, status): 5-minute opens on the other trading days of the same ISO week within +-60 min of the fill's
    clock time (+-120 if fewer than 5); fewer than 5 = (None, excluded)."""
    tod = (t_f // 60000) % 1440
    mins = (b5["t"] // 60000) % 1440
    dt = np.abs(((mins - tod) + 720) % 1440 - 720)
    for span, status in ((60, "+-60"), (120, "+-120")):
        cand = np.nonzero((b5["week"] == week) & (b5["tdate"] != tdate) & (dt <= span))[0]
        if len(cand) >= 5:
            return cand, status
    return None, "excluded (<5 candidates)"


def control_b(b5: dict, t_f: int, tdate: int, week: int, d: int, s: float) -> tuple:
    """Matched random entries (control_candidates), each with the same direction, stop, targets and cost rules."""
    cand, status = control_candidates(b5, t_f, tdate, week)
    if cand is None:
        return None, status
    v = {T: {"w": [], "r": []} for T in (10.0, 15.0, 20.0)}
    for j in cand:
        tr = trade_b(b5, int(b5["t"][j]), d, s)
        if tr is None:
            continue
        for T, x in tr["res"].items():
            if not np.isnan(x["win"]):
                v[T]["w"].append(x["win"])
            v[T]["r"].append(x["r"])
    return {T: {"tp_first": float(np.mean(x["w"])) if x["w"] else None, "r": float(np.mean(x["r"])) if x["r"] else None}
            for T, x in v.items()}, status


def store_frames(store: str, now_ms: int | None = None):
    from ..data import sources as R
    from ..data import store as St
    lo = pd.Timestamp(B_LEVELS_FROM, tz="UTC")
    f15 = R.trading_week_only(St.load(store, "XAU_USD_15m"))
    f5 = R.trading_week_only(St.load(store, "XAU_USD_5m"))
    f15, f5 = f15[f15.index >= lo], f5[f5.index >= lo]
    if now_ms is not None:
        cut = pd.Timestamp(now_ms, unit="ms", tz="UTC")
        f15, f5 = f15[f15.index + pd.Timedelta(minutes=15) <= cut], f5[f5.index + pd.Timedelta(minutes=5) <= cut]
    return calendar15(f15), bars5(f5)


def forward_events(b15: pd.DataFrame) -> list:
    start = pd.Timestamp(B_START, tz="UTC")
    return [x for x in rule_events(b15) if x[0]["t_bar"] >= start]


def count_b(store: str) -> dict:
    """Events only (no outcome): per rule, the events whose fill is at least 24 h before the store's last bar."""
    b15, b5 = store_frames(store)
    last = int(b5["t"][-1]) if len(b5["t"]) else 0
    ev = forward_events(b15)
    cnt = {r: sum(1 for e, _, rr in ev if rr == r and not e["excluded"] and S.bar_end_ms(e) + DELAY_MS + HORIZON_MS <= last)
           for r in RULES}
    return {"registration": REG, "events_matured": cnt, "last_bar_utc": pd.Timestamp(last, unit="ms", tz="UTC").isoformat()
            if last else None}


def read_allowed(counts: dict, today: str) -> bool:
    return all(counts.get(r, 0) >= MIN_DECIDED for r in RULES) or today >= B_DEADLINE


def rows_b(b15: pd.DataFrame, b5: dict, events: list) -> pd.DataFrame:
    rows = []
    for k, (ev, kind, rule) in enumerate(events):
        if ev["excluded"]:
            continue
        d, s = ev["side"], ev["s"]
        tr = trade_b(b5, S.bar_end_ms(ev) + DELAY_MS, d, s)
        if tr is None:
            continue
        ctrl, status = control_b(b5, tr["t_fill"], int(ev["tdate"]), int(ev["week"]), d, s)
        for T, x in tr["res"].items():
            rows.append({"ev": k, "rule": rule, "T": T, "day": S.tdate_of_ms(tr["t_fill"]), "year": ev["t_bar"].year,
                         "taken": True, "filled": True, "S": SL_S, "outcome": x["outcome"], "win": x["win"], "r": x["r"],
                         "r_sig": x["r"], "ctrl_win": ctrl[T]["tp_first"] if ctrl else np.nan,
                         "ctrl_r": ctrl[T]["r"] if ctrl else np.nan, "ctrl_status": status, "r2": x["r"],
                         "mfe": np.nan, "mae": np.nan, "minutes_held": np.nan, "improve": np.nan})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ runs
def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def _hashes() -> dict:
    return {"qpee_cf1": code_hash(), "qpee_sq1": Q1.code_hash(), "qpee_lb1": L.code_hash(), "qpee_sw1": S.code_hash()}


def _verdict(v: dict) -> str:
    return ("PASS: " + ", ".join(k for k, x in v.items() if x["verdict"] == "PASS")) if any(
        x["verdict"] == "PASS" for x in v.values()) else "NO RULE PASSED"


def part_a(cache: str, gate_path: str, workers: int = 1) -> dict:
    with open(gate_path) as f:
        g = json.load(f)
    if not g.get("pass"):
        raise LockedError("the Part A data gate did not pass: PART A NOT RUN")
    years = [WARM] + list(range(YEARS_A[0], YEARS_A[1] + 1))
    mk = S.load_market(cache, years)
    events = rule_events(mk.b15)
    mark_out_of_scope(events, set(g["months_kept"]))
    df = simulate_a(mk, events, workers)
    res = {"registration": REG, "part": "A", "years": list(YEARS_A), "last_month": LAST_MONTH, "loaded_years": years,
           "years_kept": g["years_kept"], "code_sha256": _hashes(), "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "tables": tables(df, events), "verdicts": verdicts(df)}
    res["verdict"] = _verdict(res["verdicts"])
    return res


def part_b(store: str, today: str | None = None) -> dict:
    today = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cnt = count_b(store)
    if not read_allowed(cnt["events_matured"], today):
        raise LockedError(f"Part B is read once, at {MIN_DECIDED} events of each rule or on {B_DEADLINE}: {cnt}")
    b15, b5 = store_frames(store)
    events = forward_events(b15)
    df = rows_b(b15, b5, events)
    res = {"registration": REG, "part": "B", "start": B_START, "read_on": today, "counts": cnt, "code_sha256": _hashes(),
           "tables": tables(df, events), "verdicts": verdicts(df)}
    res["verdict"] = _verdict(res["verdicts"])
    return res


def trial_lines(res: dict, path: str) -> int:
    from . import harness as H
    n = 0
    for rule, st in res["verdicts"].items():
        nr = st.get("net_r") or {}
        H.log_trial(path, {"registration": REG, "run": "r1", "partition": f"part_{res['part'].lower()}", "kind": "candidate",
                           "code_sha256": res["code_sha256"]["qpee_cf1"], "input_sha256": res.get("input_sha256", "store"),
                           "unit": rule, "n": st.get("n"), "decided": st.get("decided"), "tp_first": st.get("tp_first"),
                           "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                           "lift_mean": (st.get("lift") or {}).get("mean"), "holm_p": st.get("holm_p"),
                           "verdict": st.get("verdict")})
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("gate-a", "part-a", "count-b", "part-b"))
    ap.add_argument("--cache")
    ap.add_argument("--store")
    ap.add_argument("--gate")
    ap.add_argument("--out")
    ap.add_argument("--trials")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if a.cache and os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    if a.cmd in ("part-a", "part-b") and a.out and os.path.exists(a.out):
        raise LockedError(f"each part is read once: {a.out} exists")
    if a.cmd == "gate-a":
        res = gate_a(a.cache)
    elif a.cmd == "part-a":
        res = part_a(a.cache, a.gate, a.workers)
    elif a.cmd == "count-b":
        res = count_b(a.store)
    else:
        res = part_b(a.store)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w") as f:
            json.dump(res, f, indent=1, default=S._json)
    else:
        print(json.dumps(res, indent=1, default=S._json))
    if a.trials and a.cmd in ("part-a", "part-b"):
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    return 0 if a.cmd != "gate-a" or res.get("pass") else 3


if __name__ == "__main__":
    sys.exit(main())
