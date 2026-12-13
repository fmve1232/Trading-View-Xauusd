"""QPEE-LB1 (research/registrations/QPEE-LB1.json): liquidity sweeps and price breakouts of the major levels
(PDH/PDL, PWH/PWL, PMH/PML) and the latest 1-hour swing highs / lows on XAUUSD, with H2's confirmation bar and trend
rule, tick-resolved on HistData. Development 2010-2017 is descriptive; the test is 2018-2019, run once. RESEARCH ONLY:
never imported by production. Fills, races, costs, sizing, stops and matched controls are QPEE-SW1's functions, used
unchanged; the breakout entry is QPEE-NR1's E0.

  python -m quantum.research.qpee_lb1 develop --cache <dir> --out research/results/qpee_lb1_development.json --trials research/trials.jsonl
  python -m quantum.research.qpee_lb1 test    --cache <dir> --out research/results/qpee_lb1_test.json --trials research/trials.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

from . import qpee_nr1 as N
from . import qpee_stats as Q
from . import qpee_sw1 as S

REG = "QPEE-LB1"
PARTS = {"development": (2010, 2017), "test": (2018, 2019)}
REF = S.REF
DELAY = 60
TPS = (10.0, 15.0, 20.0)                 # +10 s is reported only; +15 / +20 decide
TEST_TPS = (15.0, 20.0)
SL_S = 13.0                              # breakout stop (QPEE-NR1)
SWING_W = 5                              # the engine's swing_pivot_len, on 1-hour bars
CONFIRM = 3                              # H2: the sweep bar and the next 3 bars may confirm
STOP_ATR = 0.1                           # H2: stop 0.1 ATR beyond the extreme of bars j..i
WARMUP_1H = 200                          # 1-hour bars before the trend rule is defined
RANK = {"PMH": 0, "PWH": 1, "PDH": 2, "SWH": 3, "PML": 0, "PWL": 1, "PDL": 2, "SWL": 3}
GROUP = {"PMH": "MAJOR", "PML": "MAJOR", "PWH": "MAJOR", "PWL": "MAJOR", "PDH": "MAJOR", "PDL": "MAJOR",
         "SWH": "SWING", "SWL": "SWING"}
BASE = {"sweep": ("R1", "H2C"), "break": ("E0",)}
FAMILIES = {"MS": ("MAJOR", ("R1", "R1T", "H2C", "H2CT")), "MB": ("MAJOR", ("E0", "E0T")),
            "SS": ("SWING", ("R1", "R1T", "H2C", "H2CT")), "SB": ("SWING", ("E0", "E0T"))}
LEAD = "LEAD:PWH-E0|15"
MIN_DECIDED = 30
SEED = 20261210
Z95, Z80 = 1.644854, 0.841621


class LockedError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ 1-hour bars
def hour_bars(b: pd.DataFrame) -> pd.DataFrame:
    """1-hour mid bars from the 15-minute bars (UTC clock hours); 'end_ms' = when the bar is known (its hour's end)."""
    g = b.resample("1h", label="left", closed="left")
    h1 = pd.DataFrame({"h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last()}).dropna(subset=["c"])
    h1["end_ms"] = ((h1.index + pd.Timedelta(hours=1)).as_unit("ms").asi8).astype(np.int64)
    return h1


def trend_1h(h1: pd.DataFrame) -> np.ndarray:
    """H2's trend rule per 1-hour bar: +1 when close > EMA200 and EMA20 > EMA100, -1 for the mirror, else 0; the first
    WARMUP_1H bars are 0."""
    c = h1["c"]
    e20, e100, e200 = (c.ewm(span=n, adjust=False).mean() for n in (20, 100, 200))
    up = (c > e200) & (e20 > e100)
    dn = (c < e200) & (e20 < e100)
    tr = np.where(up, 1, np.where(dn, -1, 0)).astype(int)
    tr[:WARMUP_1H] = 0
    return tr


def trend_at(h1_end: np.ndarray, tr: np.ndarray, t_ms: int) -> int:
    """The trend of the latest 1-hour bar that has CLOSED by t_ms (0 if none)."""
    k = int(np.searchsorted(h1_end, t_ms, side="right")) - 1
    return int(tr[k]) if k >= 0 else 0


def swing_levels(h1: pd.DataFrame, w: int = SWING_W) -> list:
    """(live from ms, side, value) of each strict 1-hour pivot, live from the END of the w-th 1-hour bar after it."""
    ph, pl = S.pivots(h1["h"].to_numpy(), h1["l"].to_numpy(), w)
    end, hh, ll = h1["end_ms"].to_numpy(), h1["h"].to_numpy(), h1["l"].to_numpy()
    out = []
    for j in np.nonzero(ph | pl)[0]:
        if j + w >= len(h1):
            continue
        if ph[j]:
            out.append((int(end[j + w]), 1, float(hh[j])))
        if pl[j]:
            out.append((int(end[j + w]), -1, float(ll[j])))
    out.sort(key=lambda x: (x[0], -x[1]))
    return out


# ------------------------------------------------------------------------------------------------ levels and events
def detect(b: pd.DataFrame) -> list:
    """Sweeps and breakouts on 15-minute mid bars, in time order, from bars up to each bar's close only.
    Levels: PMH/PML (previous calendar month of trading dates), PWH/PWL, PDH/PDL, SWH/SWL (the latest confirmed 1-hour
    swing). A level is live until its first sweep (wick through, close strictly back) or breakout (close beyond); one
    event per kind, side and bar, keyed PMH > PWH > PDH > SWH. Returns [(event, kind)]."""
    o, h, l, c = (b[x].to_numpy() for x in ("o", "h", "l", "c"))
    td, wk, hr = b["tdate"].to_numpy(), b["week"].to_numpy(), b["hour"].to_numpy()
    ym = (pd.to_datetime(td, unit="D").year * 100 + pd.to_datetime(td, unit="D").month).to_numpy()
    excl = S.exclusion(b)
    atr = N.atr15(b)
    tt = b.index
    start_ms = (b.index.as_unit("ms").asi8).astype(np.int64)
    n = len(b)
    day_h, day_l = pd.Series(h).groupby(td).max(), pd.Series(l).groupby(td).min()
    wk_h, wk_l = pd.Series(h).groupby(wk).max(), pd.Series(l).groupby(wk).min()
    mo_h, mo_l = pd.Series(h).groupby(ym).max(), pd.Series(l).groupby(ym).min()
    days, weeks, months = day_h.index.to_numpy(), wk_h.index.to_numpy(), mo_h.index.to_numpy()
    sw = swing_levels(hour_bars(b))
    p = 0
    levels: dict = {}
    out = []
    cur_day = cur_week = cur_month = None
    for i in range(n):
        d, w, m = td[i], wk[i], ym[i]
        for key_cur, val, kinds, ser_h, ser_l, idx in (("day", d, ("PDH", "PDL"), day_h, day_l, days),
                                                       ("week", w, ("PWH", "PWL"), wk_h, wk_l, weeks),
                                                       ("month", m, ("PMH", "PML"), mo_h, mo_l, months)):
            cur = {"day": cur_day, "week": cur_week, "month": cur_month}[key_cur]
            if val == cur:
                continue
            for key in [x for x in levels if levels[x]["type"] in kinds]:
                del levels[key]
            k = int(np.searchsorted(idx, val)) - 1
            if k >= 0:
                levels[(kinds[0], val)] = {"type": kinds[0], "side": 1, "value": float(ser_h.iloc[k]), "alive": True}
                levels[(kinds[1], val)] = {"type": kinds[1], "side": -1, "value": float(ser_l.iloc[k]), "alive": True}
            if key_cur == "day":
                cur_day = val
            elif key_cur == "week":
                cur_week = val
            else:
                cur_month = val
        # 1-hour swings known before this bar starts; a newer swing replaces the previous one on its side
        while p < len(sw) and sw[p][0] <= start_ms[i]:
            _, side, val = sw[p]
            typ = "SWH" if side == 1 else "SWL"
            for key in [x for x in levels if levels[x]["type"] == typ]:
                del levels[key]
            levels[(typ, sw[p][0], val)] = {"type": typ, "side": side, "value": val, "alive": True}
            p += 1
        hit = {("break", 1): [], ("break", -1): [], ("sweep", 1): [], ("sweep", -1): []}
        for lv in levels.values():
            if not lv["alive"]:
                continue
            L, side = lv["value"], lv["side"]
            wick = (h[i] > L) if side == 1 else (l[i] < L)
            if side * (c[i] - L) > 0:
                hit[("break", side)].append(lv)
                lv["alive"] = False
            elif wick and side * (c[i] - L) < 0:
                hit[("sweep", side)].append(lv)
                lv["alive"] = False
        for (kind, side), lst in hit.items():
            if not lst:
                continue
            lv = sorted(lst, key=lambda x: (RANK[x["type"]], -x["value"] * side))[0]
            ev = {"i": i, "t_bar": tt[i], "side": side, "level": lv["value"], "type": lv["type"], "group": GROUP[lv["type"]],
                  "all_types": sorted({x["type"] for x in lst}), "open": float(o[i]), "high": float(h[i]),
                  "low": float(l[i]), "close": float(c[i]), "s": float(c[i] / REF), "tdate": int(d), "week": int(w),
                  "month": int(m), "hour": int(hr[i]), "excluded": bool(excl[i]), "excl_reason": str(excl[i]),
                  "bar_ms": 900000, "atr": float(atr[i]) if np.isfinite(atr[i]) else np.nan}
            out.append((ev, kind))
    out.sort(key=lambda x: (x[0]["i"], x[1], -x[0]["side"]))
    return out


# ------------------------------------------------------------------------------------------------ entries
def h2c_trigger(b: pd.DataFrame, atr: np.ndarray, ev: dict):
    """H2's confirmation after sweep bar j: the first bar i in j..j+CONFIRM whose close is beyond the previous bar's
    extreme in the trade direction. Returns (i, stop reference) or None (MISSED)."""
    h, l, c = b["h"].to_numpy(), b["l"].to_numpy(), b["c"].to_numpy()
    j, d = ev["i"], -ev["side"]
    for i in range(j, j + CONFIRM + 1):
        if i >= len(b) or i < 1:
            return None
        if (d == 1 and c[i] > h[i - 1]) or (d == -1 and c[i] < l[i - 1]):
            if not np.isfinite(atr[i]):
                return None
            ref = (l[j:i + 1].min() - STOP_ATR * atr[i]) if d == 1 else (h[j:i + 1].max() + STOP_ATR * atr[i])
            return i, float(ref)
    return None


def bounded_stop(ref: float, d: int, fill: float, s: float) -> tuple:
    """QPEE-SW1's bounds: distance at least SMIN s; above SMAX s or a fill already beyond the stop = NOT TAKEN."""
    dist = d * (fill - ref)
    if dist <= 0 or dist > S.SMAX * s:
        return ref, False
    if dist < S.SMIN * s:
        return fill - d * S.SMIN * s, True
    return ref, True


def control3(mk: S.Market, b_terc, terc, t_f: int, d: int, S_mult: float):
    """QPEE-SW1's matched control (same candidates and rules as control_value), for the three targets."""
    j = max(int(np.searchsorted(mk.b_end_ms, t_f, side="right")) - 1, 0)
    wk, tdf = int(mk.b_week[j]), int(mk.b_tdate[j])
    tk = terc.asof(pd.Timestamp(t_f // 1000, unit="s", tz="UTC"))
    t_ref = t_f - DELAY * 1000
    cands = S.control_candidates(mk, b_terc, t_ref, tdf, wk, tk)
    status = "+-60"
    if len(cands) < 5:
        cands = S.control_candidates(mk, b_terc, t_ref, tdf, wk, tk, span=120)
        status = "+-120"
    if len(cands) < 5:
        return None, "excluded (<5 candidates)"
    wins, rs = {T: [] for T in TPS}, {T: [] for T in TPS}
    for cm in cands:
        b_i = int(np.searchsorted(mk.t, cm // 1000)) - 1
        s = mk.arr["mc"][max(b_i, 0)] / REF
        f = S.first_tick_fill(mk, cm + DELAY * 1000, d, "today", s)
        if f is None:
            continue
        tf, px = f
        sl = px - d * S_mult * s
        ex = S.race(mk, d, tf, px, sl, tuple(px + d * T * s for T in TPS), "today", s)
        for T, e in zip(TPS, ex):
            if e[0] != "TIMEOUT":
                wins[T].append(1.0 if e[0] == "WIN" else 0.0)
            rs[T].append(S.r_of(mk, d, px, sl, e, tf, s, "today"))
    v = {T: {"tp_first": float(np.mean(wins[T])) if wins[T] else None, "r": float(np.mean(rs[T])) if rs[T] else None}
         for T in TPS}
    return v, status


def _rows(base, mk, d, t_f, px, sl, s, ctrl, status):
    ex = S.race(mk, d, t_f, px, sl, tuple(px + d * T * s for T in TPS), "today", s)
    rows = []
    for T, e in zip(TPS, ex):
        r = S.r_of(mk, d, px, sl, e, t_f, s, "today")
        row = {**base, "T": T, "filled": True, "taken": True, "day": S.tdate_of_ms(t_f), "S": abs(px - sl) / s,
               "outcome": e[0], "win": (1.0 if e[0] == "WIN" else 0.0) if e[0] != "TIMEOUT" else np.nan, "r": r,
               "r2": S.r_of(mk, d, px, sl, e, t_f, s, "today", legs=2), "r_sig": r, "mfe": e[3] / s, "mae": e[4] / s,
               "minutes_held": (e[1] - t_f) / 60000.0, "px": px, "improve": np.nan, "ctrl_status": status}
        if ctrl is not None:
            row["ctrl_win"], row["ctrl_r"] = ctrl[T]["tp_first"], ctrl[T]["r"]
        rows.append(row)
    return rows


def _missed(base, day, filled=False):
    return [{**base, "T": T, "filled": filled, "taken": False, "r_sig": 0.0, "day": day} for T in TPS]


def event_rows(mk: S.Market, ev: dict, k: int, kind: str, terc, b_terc, atr, h1_end, tr) -> list:
    s = ev["s"]
    t0 = S.bar_end_ms(ev)
    common = {"ev": k, "kind": kind, "type": ev["type"], "group": ev["group"], "side": ev["side"], "hour": ev["hour"],
              "session": S.session(ev["hour"]), "year": ev["t_bar"].year, "has_pwh": "PWH" in ev["all_types"]}
    rows = []
    if kind == "break":
        d = ev["side"]
        base = {**common, "entry": "E0", "d": d, "aligned": trend_at(h1_end, tr, t0) == d}
        f = S.first_tick_fill(mk, t0 + DELAY * 1000, d, "today", s)
        if f is None:
            return _missed(base, ev["tdate"])
        t_f, px = f
        sl = px - d * SL_S * s
        ctrl, status = control3(mk, b_terc, terc, t_f, d, SL_S)
        return _rows(base, mk, d, t_f, px, sl, s, ctrl, status)
    d = -ev["side"]
    # R1: QPEE-SW1's reversal entry and structural stop
    base = {**common, "entry": "R1", "d": d, "aligned": trend_at(h1_end, tr, t0) == d}
    f = S.entry_fill(mk, ev, "R1", "today", DELAY, mk.b15, s)
    if f is None:
        rows += _missed(base, ev["tdate"])
    else:
        _, _, t_f, px = f
        sl, taken = S.stop_for(ev, "R1", d, px, "struct", s)
        if not taken:
            rows += _missed(base, S.tdate_of_ms(t_f), filled=True)
        else:
            ctrl, status = control3(mk, b_terc, terc, t_f, d, abs(px - sl) / s)
            rows += _rows(base, mk, d, t_f, px, sl, s, ctrl, status)
    # H2C: H2's confirmation bar, H2's stop with QPEE-SW1's bounds
    trig = h2c_trigger(mk.b15, atr, ev)
    if trig is None:
        rows += _missed({**common, "entry": "H2C", "d": d, "aligned": trend_at(h1_end, tr, t0) == d}, ev["tdate"])
        return rows
    i, ref = trig
    t_trig = int(mk.b15.index[i].timestamp() * 1000) + 900000
    base = {**common, "entry": "H2C", "d": d, "aligned": trend_at(h1_end, tr, t_trig) == d, "confirm_bars": i - ev["i"]}
    f = S.first_tick_fill(mk, t_trig + DELAY * 1000, d, "today", s)
    if f is None:
        return rows + _missed(base, ev["tdate"])
    t_f, px = f
    sl, taken = bounded_stop(ref, d, px, s)
    if not taken:
        return rows + _missed(base, S.tdate_of_ms(t_f), filled=True)
    ctrl, status = control3(mk, b_terc, terc, t_f, d, abs(px - sl) / s)
    return rows + _rows(base, mk, d, t_f, px, sl, s, ctrl, status)


_POOL: dict = {}


def _chunk(idx):
    a = _POOL
    out = []
    for k in idx:
        ev, kind = a["events"][k]
        out += [{**x, "_o": (k, n)} for n, x in enumerate(event_rows(a["mk"], ev, k, kind, a["terc"], a["b_terc"],
                                                                       a["atr"], a["h1_end"], a["tr"]))]
    return out


def simulate(mk: S.Market, events: list, years: tuple, workers: int = 1) -> pd.DataFrame:
    """Trade rows of every kept event in `years`; identical whatever the worker count."""
    terc = S.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    h1 = hour_bars(mk.b15)
    idx = [k for k, (ev, _) in enumerate(events) if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]]
    _POOL.update(mk=mk, events=events, terc=terc, b_terc=b_terc, atr=N.atr15(mk.b15), h1_end=h1["end_ms"].to_numpy(),
                 tr=trend_1h(h1))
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
                "ctrl_status", "confirm_bars"):
        if len(df) and col not in df:
            df[col] = np.nan
    return df


# ------------------------------------------------------------------------------------------------ statistics
def signal_rows(df: pd.DataFrame, group: str | None, entry: str, T: float, typ: str | None = None) -> pd.DataFrame:
    """Rows of one cell: the base entry's rows; a T variant keeps those whose trend agreed at the decision time.
    typ 'has:PWH' = every event whose broken / swept levels include PWH (QPEE-NR1's PWH group, where PWH ranked first)."""
    base = entry[:-1] if entry.endswith("T") else entry
    m = (df["entry"] == base) & (df["T"] == T)
    if group is not None:
        m &= df["group"] == group
    if typ == "has:PWH":
        m &= df["has_pwh"] == True
    elif typ is not None:
        m &= df["type"] == typ
    if entry.endswith("T"):
        m &= df["aligned"] == True
    return df[m]


def mde(lift: dict | None) -> float | None:
    if not lift or not lift.get("ci95"):
        return None
    se = (lift["ci95"][1] - lift["ci95"][0]) / (2 * Q.Z)
    return float((Z95 + Z80) * se)


def cell(g: pd.DataFrame, full: bool = True) -> dict:
    taken = g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort")
    out = {"signals": int(len(g)), "filled": int(g["filled"].sum()) if len(g) else 0,
           "taken_n": int(len(taken)), "net_r_per_signal": Q.boot(g["r_sig"].to_numpy(float), g["day"].to_numpy(), seed=SEED)
           if len(g) else {"n": 0}}
    out.update(S.cell_stats(taken, full=full))
    out["mde_lift"] = mde(out.get("lift"))
    return out


def tables(df: pd.DataFrame, events: list, years: tuple, ndays: int) -> dict:
    """ndays = trading days of the partition (15-minute bars' trading dates)."""
    ev = pd.DataFrame([dict(e, kind=k) for e, k in events if years[0] <= e["t_bar"].year <= years[1]])
    out = {"events": {}, "cells": {}, "by_type": {}, "by_session": {}, "trading_days": int(ndays)}
    if len(ev):
        for (kind, grp), g in ev.groupby(["kind", "group"]):
            kept = g[~g["excluded"]]
            out["events"][f"{kind}:{grp}"] = {
                "events": int(len(g)), "excluded": int(g["excluded"].sum()),
                "excluded_by_reason": g.loc[g["excluded"], "excl_reason"].value_counts().to_dict(),
                "kept": int(len(kept)), "kept_by_type": kept["type"].value_counts().to_dict(),
                "per_trading_day": float(len(kept) / ndays) if ndays else None}
    if not len(df):
        return out
    for fam, (grp, entries) in FAMILIES.items():
        for e in entries:
            for T in TPS:
                out["cells"][f"{grp}-{e}|{T:g}"] = cell(signal_rows(df, grp, e, T))
    out["cells"][LEAD] = cell(signal_rows(df, "MAJOR", "E0", 15.0, "has:PWH"))
    for e in ("R1", "R1T", "H2C", "H2CT", "E0", "E0T"):
        for typ in sorted(RANK):
            g = signal_rows(df, None, e, 15.0, typ)
            if len(g):
                out["by_type"][f"{e}|15|{typ}"] = cell(g, full=False)
        for ses in ("asia", "london", "new_york", "late"):
            g = signal_rows(df, None, e, 15.0)
            g = g[g["session"] == ses]
            if len(g):
                out["by_session"][f"{e}|15|{ses}"] = cell(g, full=False)
    return out


def verdicts(df: pd.DataFrame) -> dict:
    res = {}
    fams = {f: [(f"{grp}-{e}|{T:g}", grp, e, T, None) for e in entries for T in TEST_TPS]
            for f, (grp, entries) in FAMILIES.items()}
    fams["LEAD"] = [(LEAD, "MAJOR", "E0", 15.0, "has:PWH")]
    for fam, cands in fams.items():
        keys, ps = [], []
        for key, grp, e, T, typ in cands:
            g = signal_rows(df, grp, e, T, typ) if len(df) else pd.DataFrame()
            taken = g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort") if len(g) else g
            st = S.cell_stats(taken, full=False)
            st["mde_lift"] = mde(st.get("lift"))
            res[key] = {"family": fam, **st}
            keys.append(key)
            ps.append((st.get("lift") or {}).get("p_one_sided"))
        for key, p in zip(keys, Q.holm(ps)):
            st = res[key]
            lo = ((st.get("net_r") or {}).get("ci95") or [None])[0]
            ok = p is not None and p < 0.05 and ((st.get("lift") or {}).get("mean") or 0) > 0 and lo is not None and lo > 0
            st["verdict"] = "INSUFFICIENT" if st.get("decided", 0) < MIN_DECIDED else ("PASS" if ok else "FAIL")
            st["holm_p"] = p
    return res


def ninety(tab: dict) -> dict:
    best, scanned = None, 0
    for k, v in tab.get("cells", {}).items():
        if k.endswith("|10") or (v.get("decided") or 0) < 100 or v.get("tp_first") is None:
            continue
        scanned += 1
        if best is None or v["tp_first"] > best["tp_first"]:
            best = {"cell": k, "tp_first": v["tp_first"], "decided": v["decided"], "wilson95": v.get("wilson95"),
                    "control_tp_first": v.get("control_tp_first")}
    return {"best": best, "cells_scanned": scanned, "wording": "90% is not supported by this data"
            if not (best and best["wilson95"] and best["wilson95"][0] >= 0.90) else "90% is supported"}


# ------------------------------------------------------------------------------------------------ runs
def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def load_years(name: str) -> list:
    a, b = PARTS[name]
    return list(range(a - 1, b + 1)) if a > 2010 else list(range(a, b + 1))       # one warm-up year for levels


def _trading_days(b: pd.DataFrame, years: tuple) -> int:
    y = pd.to_datetime(b["tdate"], unit="D").dt.year.to_numpy()
    return int(pd.unique(b["tdate"].to_numpy()[(y >= years[0]) & (y <= years[1])]).size)


def run(cmd: str, cache: str, workers: int = 1) -> dict:
    name = {"develop": "development", "test": "test"}[cmd]
    a, b = PARTS[name]
    years = load_years(name)
    mk = S.load_market(cache, years)
    events = detect(mk.b15)
    df = simulate(mk, events, (a, b), workers)
    res = {"registration": REG, "partition": name, "years": [a, b], "loaded_years": years, "code_sha256": code_hash(),
           "sw1_code_sha256": S.code_hash(), "nr1_code_sha256": N.code_hash(), "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "tables": tables(df, events, (a, b), _trading_days(mk.b15, (a, b)))}
    res["verdicts"] = verdicts(df)
    res["ninety"] = ninety(res["tables"])
    if name == "development":
        res["note"] = "development is descriptive under the registration; its verdicts are reported and decide nothing"
    else:
        res["verdict"] = ("CANDIDATE FOR A SILENT FORWARD TEST" if any(v.get("verdict") == "PASS" for v in res["verdicts"].values())
                          else "NO EDGE FOUND ON UNSEEN DATA")
    return res


def trial_lines(res: dict, path: str) -> int:
    from . import harness as H
    n = 0
    for key, st in res["verdicts"].items():
        nr = st.get("net_r") or {}
        H.log_trial(path, {"registration": REG, "run": "r1", "partition": res["partition"], "kind": "candidate",
                           "code_sha256": res["code_sha256"], "input_sha256": res["input_sha256"], "unit": key,
                           "family": st.get("family"), "n": st.get("n"), "decided": st.get("decided"),
                           "tp_first": st.get("tp_first"), "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                           "lift_mean": (st.get("lift") or {}).get("mean"), "holm_p": st.get("holm_p"),
                           "verdict": st.get("verdict")})
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("develop", "test"))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    if a.cmd == "test" and os.path.exists(a.out):
        raise LockedError(f"the test years are read once: {a.out} exists")
    res = run(a.cmd, a.cache, a.workers)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=S._json)
    if a.trials:
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
