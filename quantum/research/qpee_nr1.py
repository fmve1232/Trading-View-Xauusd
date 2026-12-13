"""QPEE-NR1 (research/registrations/QPEE-NR1.json): breakout acceptance (no-retest probability), pullback-band limit
entries and current-day high / low levels on XAUUSD, tick-resolved, on HistData 2010-2019. RESEARCH ONLY: never imported
by production. Fills, races, costs, sizing and matched controls are QPEE-SW1's functions, used unchanged.

  python -m quantum.research.qpee_nr1 develop  --cache <dir> --out research/results/qpee_nr1_development.json --trials research/trials.jsonl
  python -m quantum.research.qpee_nr1 validate --cache <dir> --dev research/results/qpee_nr1_development.json --out ...
  python -m quantum.research.qpee_nr1 sealed   --cache <dir> --dev ... --validation research/results/qpee_nr1_validation.json --out ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

from . import qpee_stats as Q
from . import qpee_sw1 as S

REG = "QPEE-NR1"
PARTS = S.PARTS
REF = S.REF
DELAY = 60
TPS = (15.0, 20.0)
SL_S = 13.0
HORIZONS = (15, 30, 60, 240)
WAITS = (15, 30, 60)
BANDS = (0.10, 0.20, 0.30, 0.40, 0.50, 0.618, 0.786)
LIMIT_LIFE_MIN = 240
CD_MIN_BARS, CD_AGE_BARS = 16, 4
ORIGIN_BARS = 8
RANK = {"PWH": 0, "PDH": 1, "LOH": 2, "ASH": 3, "CDH": 4, "PWL": 0, "PDL": 1, "LOL": 2, "ASL": 3, "CDL": 4}
CD_TYPES = {"CDH", "CDL"}
FAMILIES = {"NR": ["E0"] + [f"W{w}" for w in WAITS],
            "PB": [f"B{int(round(f * 1000)):03d}" for f in BANDS],
            "CD": ["R1", "C1"]}
MIN_DECIDED, MIN_SEALED = 30, 600
SEED = 20261210


class SealedError(RuntimeError):
    pass


def band_name(f: float) -> str:
    return f"B{int(round(f * 1000)):03d}"


# ------------------------------------------------------------------------------------------------ levels and events
def atr15(b: pd.DataFrame, n: int = 14) -> np.ndarray:
    h, l, c = b["h"].to_numpy(), b["l"].to_numpy(), b["c"].to_numpy()
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum.reduce([h - l, np.abs(h - pc), np.abs(l - pc)])
    return pd.Series(tr).rolling(n, min_periods=n).mean().to_numpy()


def detect(b: pd.DataFrame) -> tuple[list, list]:
    """(breakouts, current-day sweeps) on 15-minute mid bars, in time order, from bars up to each bar's close only.
    Levels: PWH/PWL, PDH/PDL, ASH/ASL (live 07-20 UTC), LOH/LOL (live 12-20 UTC), CDH/CDL (the day's running extreme,
    eligible after 16 bars of the day when set at least 4 bars earlier). A level is intact until a bar CLOSES beyond it
    (that bar is its breakout); a CDH / CDL wick through with a close strictly back inside is a current-day sweep."""
    o, h, l, c = (b[x].to_numpy() for x in ("o", "h", "l", "c"))
    td, wk, hr = b["tdate"].to_numpy(), b["week"].to_numpy(), b["hour"].to_numpy()
    excl = S.exclusion(b)
    atr = atr15(b)
    tt = b.index
    n = len(b)
    day_h = pd.Series(h).groupby(td).max()
    day_l = pd.Series(l).groupby(td).min()
    wk_h = pd.Series(h).groupby(wk).max()
    wk_l = pd.Series(l).groupby(wk).min()
    days, weeks = day_h.index.to_numpy(), wk_h.index.to_numpy()
    levels: dict = {}
    breaks, sweeps = [], []
    cur_day = cur_week = None
    asia_h = asia_l = lon_h = lon_l = None
    cd_h = cd_l = None                      # (value, bar index) of the day's running extremes
    bars_in_day = 0
    for i in range(n):
        d, w = td[i], wk[i]
        if d != cur_day:
            cur_day = d
            k = np.searchsorted(days, d) - 1
            for key in [x for x in levels if levels[x]["type"] in ("PDH", "PDL", "ASH", "ASL", "LOH", "LOL", "CDH", "CDL")]:
                del levels[key]
            if k >= 0:
                levels[("PDH", d)] = {"type": "PDH", "side": 1, "value": float(day_h.iloc[k]), "alive": True}
                levels[("PDL", d)] = {"type": "PDL", "side": -1, "value": float(day_l.iloc[k]), "alive": True}
            asia_h = asia_l = lon_h = lon_l = None
            cd_h = cd_l = None
            bars_in_day = 0
        if w != cur_week:
            cur_week = w
            for key in [x for x in levels if levels[x]["type"] in ("PWH", "PWL")]:
                del levels[key]
            k = np.searchsorted(weeks, w) - 1
            if k >= 0:
                levels[("PWH", w)] = {"type": "PWH", "side": 1, "value": float(wk_h.iloc[k]), "alive": True}
                levels[("PWL", w)] = {"type": "PWL", "side": -1, "value": float(wk_l.iloc[k]), "alive": True}
        hr_i = hr[i]
        if 7 <= hr_i < 20 and asia_h is not None and ("ASH", d) not in levels:
            levels[("ASH", d)] = {"type": "ASH", "side": 1, "value": asia_h, "alive": True}
            levels[("ASL", d)] = {"type": "ASL", "side": -1, "value": asia_l, "alive": True}
        if 12 <= hr_i < 20 and lon_h is not None and ("LOH", d) not in levels:
            levels[("LOH", d)] = {"type": "LOH", "side": 1, "value": lon_h, "alive": True}
            levels[("LOL", d)] = {"type": "LOL", "side": -1, "value": lon_l, "alive": True}
        if hr_i >= 20 or hr_i < 7:
            for key in [x for x in levels if levels[x]["type"] in ("ASH", "ASL", "LOH", "LOL")]:
                del levels[key]
        # current-day extremes: eligible after 16 bars of the day, when set at least 4 bars before this bar
        if bars_in_day >= CD_MIN_BARS:
            if cd_h is not None and i - cd_h[1] >= CD_AGE_BARS and ("CDH", d, cd_h[1]) not in levels:
                levels[("CDH", d, cd_h[1])] = {"type": "CDH", "side": 1, "value": float(cd_h[0]), "alive": True}
            if cd_l is not None and i - cd_l[1] >= CD_AGE_BARS and ("CDL", d, cd_l[1]) not in levels:
                levels[("CDL", d, cd_l[1])] = {"type": "CDL", "side": -1, "value": float(cd_l[0]), "alive": True}
        broken, swept = {1: [], -1: []}, {1: [], -1: []}
        for key, lv in list(levels.items()):
            if not lv["alive"]:
                continue
            L, side = lv["value"], lv["side"]
            wick = (h[i] > L) if side == 1 else (l[i] < L)
            if side * (c[i] - L) > 0:                         # closed beyond: the breakout bar
                broken[side].append(lv)
                lv["alive"] = False
            elif wick and side * (c[i] - L) < 0:              # wick through, close strictly back inside
                lv["alive"] = False
                if lv["type"] in CD_TYPES:
                    swept[side].append(lv)
        for side in (1, -1):
            for kind, lst in (("break", broken[side]), ("sweep", swept[side])):
                if not lst:
                    continue
                lv = sorted(lst, key=lambda x: (RANK[x["type"]], -x["value"] * side))[0]
                lo = max(i - ORIGIN_BARS + 1, 0)
                origin = float(l[lo:i + 1].min()) if side == 1 else float(h[lo:i + 1].max())
                rng = h[i] - l[i]
                ev = {"i": i, "t_bar": tt[i], "side": side, "level": lv["value"], "type": lv["type"],
                      "all_types": sorted({x["type"] for x in lst}), "open": float(o[i]), "high": float(h[i]),
                      "low": float(l[i]), "close": float(c[i]), "s": float(c[i] / REF), "tdate": int(d), "week": int(w),
                      "hour": int(hr_i), "excluded": bool(excl[i]), "excl_reason": str(excl[i]), "bar_ms": 900000,
                      "atr": float(atr[i]) if np.isfinite(atr[i]) else np.nan,
                      "dist_atr": float(side * (c[i] - lv["value"]) / atr[i]) if np.isfinite(atr[i]) and atr[i] > 0 else np.nan,
                      "body": float(abs(c[i] - o[i]) / rng) if rng > 0 else np.nan, "origin": origin}
                (breaks if kind == "break" else sweeps).append(ev)
        # after the bar: session ranges and the day's running extremes
        if hr_i >= 22 or hr_i < 7:
            asia_h = h[i] if asia_h is None else max(asia_h, h[i])
            asia_l = l[i] if asia_l is None else min(asia_l, l[i])
        elif 7 <= hr_i < 12:
            lon_h = h[i] if lon_h is None else max(lon_h, h[i])
            lon_l = l[i] if lon_l is None else min(lon_l, l[i])
        if cd_h is None or h[i] > cd_h[0]:
            cd_h = (h[i], i)
        if cd_l is None or l[i] < cd_l[0]:
            cd_l = (l[i], i)
        bars_in_day += 1
    return breaks, sweeps


# ------------------------------------------------------------------------------------------------ Q1: retests
def session_end_ms(t_ms: int) -> int:
    """End of the session containing t (UTC): Asia 22-07, London 07-12, New York 12-20, late 20-22."""
    t = pd.Timestamp(t_ms, unit="ms", tz="UTC")
    day = t.normalize()
    h = t.hour
    if h >= 22:
        end = day + pd.Timedelta(days=1, hours=7)
    elif h < 7:
        end = day + pd.Timedelta(hours=7)
    elif h < 12:
        end = day + pd.Timedelta(hours=12)
    elif h < 20:
        end = day + pd.Timedelta(hours=20)
    else:
        end = day + pd.Timedelta(hours=22)
    return int(end.value // 10**6)


def touched(mk: S.Market, t0: int, L: float, d: int) -> dict:
    """For a level L broken in direction d at t0 (ms): did mid price come back to L within each horizon? Also the
    minutes to the first touch (NaN if none within 24 h)."""
    i0 = int(np.searchsorted(mk.t, t0 // 1000))
    i24 = int(np.searchsorted(mk.t, (t0 + 1440 * 60000) // 1000))
    lo, hi = mk.arr["ml"][i0:i24], mk.arr["mh"][i0:i24]
    hit = (lo <= L) if d == 1 else (hi >= L)
    first = int(np.argmax(hit)) if hit.any() else None
    t_first = int(mk.t[i0 + first]) * 1000 if first is not None else None
    out = {}
    for H in HORIZONS:
        out[H] = t_first is not None and t_first < t0 + H * 60000
    out["session"] = t_first is not None and t_first < session_end_ms(t0)
    out["minutes"] = (t_first - t0) / 60000.0 if t_first is not None else np.nan
    return out


def control_retest(mk: S.Market, cands: list, dist_s: float, d: int) -> dict | None:
    """Matched control: at each candidate bar end, a pseudo-level the same distance (in s) behind the close; the share
    of candidates whose pseudo-level is NOT touched within each horizon (mean over candidates)."""
    if len(cands) < 5:
        return None
    acc = {H: [] for H in list(HORIZONS) + ["session"]}
    for cm in cands:
        k = int(np.searchsorted(mk.t, cm // 1000)) - 1
        if k < 0:
            continue
        close = mk.arr["mc"][k]
        Lp = close - d * dist_s * close / REF
        tr = touched(mk, cm, Lp, d)
        for H in acc:
            acc[H].append(0.0 if tr[H] else 1.0)
    return {H: float(np.mean(v)) if v else None for H, v in acc.items()}


# ------------------------------------------------------------------------------------------------ Q3: band limits
def cancel_ms(mk: S.Market, ev: dict) -> int:
    """The close of the first 15-minute bar after the breakout bar that closes back beyond L (or no cancel)."""
    b, i, d, L = mk.b15, ev["i"], ev["side"], ev["level"]
    c = b["c"].to_numpy()[i + 1:i + 2 + LIMIT_LIFE_MIN // 15]         # only bars inside the order's life matter
    back = np.flatnonzero(d * (c - L) < 0)
    if not len(back):
        return 1 << 62
    j = i + 1 + int(back[0])
    return int(b.index[j].value // 10**6) + 900000


def band_fill(mk: S.Market, ev: dict, f: float, delay: int = DELAY):
    """(fill minute index, fill price) of a limit at depth f of the breakout leg, or None (MISSED). The running extreme
    uses completed minutes only; the limit fills on the ask (buy) / bid (sell) at its price; cancelled at a 15-minute
    close back beyond L; live 4 hours."""
    d, L, O, s = ev["side"], ev["level"], ev["origin"], ev["s"]
    if d * (L - O) <= 0:
        return None
    t0 = S.bar_end_ms(ev)
    start, end = t0 + delay * 1000, min(t0 + LIMIT_LIFE_MIN * 60000, cancel_ms(mk, ev), mk.end_ms)
    i_open = int(np.searchsorted(mk.t, int(ev["t_bar"].value // 10**9)))
    i_s = int(np.searchsorted(mk.t, start // 1000))
    i_e = int(np.searchsorted(mk.t, end // 1000))
    if i_e <= i_s:
        return None
    ext = mk.arr["mh"] if d == 1 else mk.arr["ml"]
    seed = ext[i_open:i_s]
    E0 = (seed.max() if d == 1 else seed.min()) if len(seed) else (ev["high"] if d == 1 else ev["low"])
    prior = np.r_[E0, ext[i_s:i_e - 1]]
    E = np.maximum.accumulate(prior) if d == 1 else np.minimum.accumulate(prior)
    P = E - f * (E - O)
    half = S.spread_today(mk.hour[i_s:i_e]) / 2 * s
    if d == 1:
        hit = (mk.arr["ml"][i_s:i_e] + half) <= P                # the ask reaches the buy limit
    else:
        hit = (mk.arr["mh"][i_s:i_e] - half) >= P                # the bid reaches the sell limit
    if not hit.any():
        return None
    k = int(np.argmax(hit))
    return i_s + k, float(P[k])


def band_race(mk: S.Market, d: int, m: int, px: float, s: float) -> tuple:
    """Race after a limit fill in minute m: a stop touch inside that minute is a loss at the stop (conservative);
    otherwise the QPEE-SW1 tick race from the next minute."""
    sl = px - d * SL_S * s
    tps = tuple(px + d * T * s for T in TPS)
    half = S.spread_today(mk.hour[m:m + 1])[0] / 2 * s
    m_end = (int(mk.t[m]) + 60) * 1000
    closing_extreme = (mk.arr["ml"][m] - half) if d == 1 else (mk.arr["mh"][m] + half)
    if d * (closing_extreme - sl) <= 0:
        return sl, [("LOSS", m_end, float(sl), 0.0, float(SL_S * s)) for _ in TPS], m_end - 1
    t_fill = m_end - 1
    return sl, S.race(mk, d, t_fill, px, sl, tps, "today", s), t_fill


# ------------------------------------------------------------------------------------------------ rows
def _ctrl(mk, b_terc, terc, t_f, d, S_mult):
    j = max(int(np.searchsorted(mk.b_end_ms, t_f, side="right")) - 1, 0)
    wk, tdf = int(mk.b_week[j]), int(mk.b_tdate[j])
    tk = terc.asof(pd.Timestamp(t_f // 1000, unit="s", tz="UTC"))
    t_ref = t_f - DELAY * 1000
    cands = S.control_candidates(mk, b_terc, t_ref, tdf, wk, tk)
    status = "+-60"
    if len(cands) < 5:
        cands = S.control_candidates(mk, b_terc, t_ref, tdf, wk, tk, span=120)
        status = "+-120"
    v = S.control_value(mk, cands, d, S_mult, "today")
    return v, (status if v is not None else "excluded (<5 candidates)")


def _trade_rows(base, mk, d, t_f, px, sl, ex, s, ctrl, status, imm_px=None):
    rows = []
    for T, e in zip(TPS, ex):
        r = S.r_of(mk, d, px, sl, e, t_f, s, "today")
        row = {**base, "T": T, "filled": True, "taken": True, "day": S.tdate_of_ms(t_f), "S": abs(px - sl) / s,
               "outcome": e[0], "win": (1.0 if e[0] == "WIN" else 0.0) if e[0] != "TIMEOUT" else np.nan, "r": r,
               "r2": S.r_of(mk, d, px, sl, e, t_f, s, "today", legs=2), "r_sig": r, "mfe": e[3] / s, "mae": e[4] / s,
               "minutes_held": (e[1] - t_f) / 60000.0, "px": px,
               "improve": (-d * (px - imm_px) / s) if imm_px is not None else np.nan, "ctrl_status": status}
        if ctrl is not None:
            row["ctrl_win"], row["ctrl_r"] = ctrl[T]["tp_first"], ctrl[T]["r"]
        rows.append(row)
    return rows


def _missed(base, day):
    return [{**base, "T": T, "filled": False, "taken": False, "r_sig": 0.0, "day": day} for T in TPS]


def event_rows(mk: S.Market, ev: dict, k: int, terc, b_terc, kind: str) -> tuple[list, dict | None]:
    """All trade rows of one event, and (for breakouts) its retest record."""
    s, d = ev["s"], ev["side"]
    t0 = S.bar_end_ms(ev)
    common = {"ev": k, "type": ev["type"], "side": d, "hour": ev["hour"], "year": ev["t_bar"].year}
    rows, rec = [], None
    if kind == "break":
        tr = touched(mk, t0, ev["level"], d)
        dist_s = d * (ev["close"] - ev["level"]) / s
        j = max(int(np.searchsorted(mk.b_end_ms, t0, side="right")) - 1, 0)
        tk = terc.asof(pd.Timestamp(t0 // 1000, unit="s", tz="UTC"))
        cands = S.control_candidates(mk, b_terc, t0, int(mk.b_tdate[j]), int(mk.b_week[j]), tk)
        if len(cands) < 5:
            cands = S.control_candidates(mk, b_terc, t0, int(mk.b_tdate[j]), int(mk.b_week[j]), tk, span=120)
        rec = {"ev": k, "type": ev["type"], "day": ev["tdate"], "dist_atr": ev["dist_atr"], "body": ev["body"],
               "minutes_to_retest": tr["minutes"], **{f"noretest_{H}": (0.0 if tr[H] else 1.0) for H in tr if H != "minutes"},
               "ctrl": control_retest(mk, cands, dist_s, d)}
        imm = S.first_tick_fill(mk, t0 + DELAY * 1000, d, "today", s)
        imm_px = imm[1] if imm else None
        # NR family: E0 and the waits
        for name, wait in [("E0", 0)] + [(f"W{w}", w) for w in WAITS]:
            base = {**common, "family": "NR", "entry": name}
            if wait and tr[wait]:
                rows += _missed(base, ev["tdate"])
                continue
            f = imm if wait == 0 else S.first_tick_fill(mk, t0 + wait * 60000 + DELAY * 1000, d, "today", s)
            if f is None:
                rows += _missed(base, ev["tdate"])
                continue
            t_f, px = f
            sl = px - d * SL_S * s
            ex = S.race(mk, d, t_f, px, sl, tuple(px + d * T * s for T in TPS), "today", s)
            ctrl, status = _ctrl(mk, b_terc, terc, t_f, d, SL_S)
            rows += _trade_rows(base, mk, d, t_f, px, sl, ex, s, ctrl, status, imm_px)
        # PB family: limits at band depths
        for fb in BANDS:
            base = {**common, "family": "PB", "entry": band_name(fb)}
            bf = band_fill(mk, ev, fb)
            if bf is None:
                rows += _missed(base, ev["tdate"])
                continue
            m, px = bf
            sl, ex, t_f = band_race(mk, d, m, px, s)
            ctrl, status = _ctrl(mk, b_terc, terc, t_f, d, SL_S)
            rows += _trade_rows(base, mk, d, t_f, px, sl, ex, s, ctrl, status, imm_px)
    else:                                           # current-day sweeps: QPEE-SW1 R1 / C1 with its structural stop
        for entry in FAMILIES["CD"]:
            dd = S.direction(ev, entry)
            base = {**common, "family": "CD", "entry": entry}
            f = S.entry_fill(mk, ev, entry, "today", DELAY, mk.b15, s)
            if f is None:
                rows += _missed(base, ev["tdate"])
                continue
            _, _, t_f, px = f
            sl, taken = S.stop_for(ev, entry, dd, px, "struct", s)
            if not taken:
                rows += [{**r_, "filled": True} for r_ in _missed(base, S.tdate_of_ms(t_f))]
                continue
            ex = S.race(mk, dd, t_f, px, sl, tuple(px + dd * T * s for T in TPS), "today", s)
            ctrl, status = _ctrl(mk, b_terc, terc, t_f, dd, abs(px - sl) / s)
            rows += _trade_rows(base, mk, dd, t_f, px, sl, ex, s, ctrl, status)
    return rows, rec


_POOL: dict = {}


def _chunk(idx):
    a = _POOL
    out_rows, out_recs = [], []
    for k in idx:
        ev, kind = a["events"][k]
        r, rec = event_rows(a["mk"], ev, k, a["terc"], a["b_terc"], kind)
        out_rows += [{**x, "_o": (k, n)} for n, x in enumerate(r)]
        if rec is not None:
            out_recs.append(rec)
    return out_rows, out_recs


def simulate(mk: S.Market, events: list, years: tuple, workers: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """events = [(event, kind)]; returns (trade rows, retest records), identical whatever the worker count."""
    terc = S.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    idx = [k for k, (ev, _) in enumerate(events) if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]]
    _POOL.update(mk=mk, events=events, terc=terc, b_terc=b_terc)
    if workers <= 1 or len(idx) < 2 * workers:
        parts = [_chunk(idx)]
    else:
        import multiprocessing as mp
        chunks = [idx[i::workers * 8] for i in range(workers * 8)]
        with mp.get_context("fork").Pool(workers) as pool:
            parts = pool.map(_chunk, chunks)
    _POOL.clear()
    rows = sorted((r for p in parts for r in p[0]), key=lambda r: r["_o"])
    recs = sorted((r for p in parts for r in p[1]), key=lambda r: r["ev"])
    df = pd.DataFrame(rows).drop(columns="_o") if rows else pd.DataFrame()
    for c in ("ctrl_win", "ctrl_r", "win", "r", "r2", "S", "mfe", "mae", "minutes_held", "improve", "outcome"):
        if len(df) and c not in df:
            df[c] = np.nan
    return df, pd.DataFrame(recs)


# ------------------------------------------------------------------------------------------------ statistics
def cell(df: pd.DataFrame, entry: str, T: float) -> dict:
    g = df[(df["entry"] == entry) & (df["T"] == T)]
    taken = g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort")
    out = {"signals": int(len(g)), "filled": int(g["filled"].sum()) if len(g) else 0,
           "fill_rate": float(g["filled"].mean()) if len(g) else None,
           "net_r_per_signal": Q.boot(g["r_sig"].to_numpy(float), g["day"].to_numpy(), seed=SEED) if len(g) else {"n": 0}}
    out.update(S.cell_stats(taken, full=True))
    return out


def identity_vs_e0(df: pd.DataFrame, entry: str, T: float) -> dict:
    x = df[(df["entry"] == entry) & (df["T"] == T)].set_index("ev")
    a = df[(df["entry"] == "E0") & (df["T"] == T)].set_index("ev")
    j = x[["r_sig", "taken", "day"]].join(a[["r_sig"]], rsuffix="_e0", how="inner")
    if not len(j):
        return {"n": 0}
    tk = j["taken"].to_numpy(bool)
    rx, ra, day = j["r_sig"].to_numpy(float), j["r_sig_e0"].to_numpy(float), j["day"].to_numpy()
    fr = float(tk.mean())
    price = fr * float(np.mean((rx - ra)[tk])) if tk.any() else 0.0
    abst = (1 - fr) * float(np.mean(-ra[~tk])) if (~tk).any() else 0.0
    return {"signals": int(len(j)), "fill_rate": fr, "per_signal_diff": Q.boot(rx - ra, day, seed=SEED),
            "price_and_timing_term": price, "abstention_term": abst, "sum_check": price + abst - float(np.mean(rx - ra))}


def retest_tables(recs: pd.DataFrame, cuts: dict | None) -> dict:
    """P(no retest) per horizon (Wilson, day-cluster bootstrap), the matched control and the paired lift; by level
    type and by breakout-bar feature terciles (cut points from development)."""
    if not len(recs):
        return {"events": 0}
    hz = [str(h) for h in HORIZONS] + ["session"]
    if cuts is None:
        cuts = {f: [float(np.nanpercentile(recs[f], 100 / 3)), float(np.nanpercentile(recs[f], 200 / 3))]
                for f in ("dist_atr", "body")}

    def block(g):
        res = {"events": int(len(g))}
        for H in hz:
            y = g[f"noretest_{H}"].to_numpy(float)
            k = int(y.sum())
            ent = {"p_no_retest": float(y.mean()), "wilson95": Q.wilson(k, len(y)),
                   "boot": Q.boot(y, g["day"].to_numpy(), seed=SEED)}
            cv = np.array([(c or {}).get(H if H == "session" else int(H)) if isinstance(c, dict) else None
                           for c in g["ctrl"]], dtype=object)
            ok = np.array([v is not None for v in cv])
            if ok.any():
                diff = y[ok] - cv[ok].astype(float)
                ent["control_p_no_touch"] = float(cv[ok].astype(float).mean())
                ent["lift"] = Q.boot(diff, g["day"].to_numpy()[ok], seed=SEED)
                ent["control_excluded"] = int((~ok).sum())
            res[H] = ent
        res["minutes_to_retest"] = Q.quant(g["minutes_to_retest"].to_numpy(float), (25, 50, 75, 90))
        return res

    out = {"cuts": cuts, "all": block(recs), "by_type": {t: block(g) for t, g in recs.groupby("type")}, "by_feature": {}}
    for f in ("dist_atr", "body"):
        lo, hi = cuts[f]
        x = recs[f].to_numpy(float)
        for lab, m in (("low", x <= lo), ("mid", (x > lo) & (x < hi)), ("high", x >= hi)):
            if m.any():
                out["by_feature"][f"{f}:{lab}"] = block(recs[m])
    return out


def tables(df: pd.DataFrame, recs: pd.DataFrame, cuts: dict | None, events: list, years: tuple) -> dict:
    ev = pd.DataFrame([dict(e, kind=k) for e, k in events if years[0] <= e["t_bar"].year <= years[1]])
    out = {"events": {}, "retest": retest_tables(recs, cuts), "cells": {}, "identity": {}, "by_type": {}}
    if len(ev):
        for kind, g in ev.groupby("kind"):
            kept = g[~g["excluded"]]
            out["events"][kind] = {"events": int(len(g)), "excluded": int(g["excluded"].sum()),
                                   "excluded_by_reason": g.loc[g["excluded"], "excl_reason"].value_counts().to_dict(),
                                   "kept": int(len(kept)), "kept_by_type": kept["type"].value_counts().to_dict(),
                                   "no_leg": int((kept["side"] * (kept["level"] - kept["origin"]) <= 0).sum())}
    if not len(df):
        return out
    for fam, entries in FAMILIES.items():
        for e in entries:
            for T in TPS:
                out["cells"][f"{e}|{T:g}"] = cell(df, e, T)
                if fam != "CD" and e != "E0":
                    out["identity"][f"{e}|{T:g}"] = identity_vs_e0(df, e, T)
    g = df[(df["entry"] == "E0") & (df["T"] == TPS[0]) & (df["taken"] == True)]
    out["by_type"]["E0|15"] = {t: S.cell_stats(x.sort_values(["day", "ev"], kind="mergesort"), full=False)
                               for t, x in g.groupby("type")}
    return out


def verdicts(df: pd.DataFrame, sealed: bool = False, passed: set | None = None) -> dict:
    res = {}
    for fam, entries in FAMILIES.items():
        keys, ps = [], []
        for e in entries:
            for T in TPS:
                key = f"{e}|{T:g}"
                if passed is not None and key not in passed:
                    continue
                g = df[(df["entry"] == e) & (df["T"] == T) & (df["taken"] == True)].sort_values(["day", "ev"],
                                                                                              kind="mergesort")
                st = S.cell_stats(g, full=False)
                res[key] = {"family": fam, **st}
                keys.append(key)
                ps.append((st.get("lift") or {}).get("p_one_sided"))
        for key, p in zip(keys, Q.holm(ps)):
            st = res[key]
            lo = ((st.get("net_r") or {}).get("ci95") or [None])[0]
            ok = (p is not None and p < 0.05 and ((st.get("lift") or {}).get("mean") or 0) > 0 and lo is not None and lo > 0)
            if st.get("decided", 0) < MIN_DECIDED:
                st["verdict"] = "INSUFFICIENT"
            elif sealed and st.get("decided", 0) < MIN_SEALED:
                st["verdict"] = "UNDERPOWERED"
            else:
                st["verdict"] = "PASS" if ok else "FAIL"
            st["holm_p"] = p
    return res


def ninety(tab: dict, sealed: bool) -> dict:
    best, scanned = None, 0
    for k, v in tab.get("cells", {}).items():
        if (v.get("decided") or 0) < 100 or v.get("tp_first") is None:
            continue
        scanned += 1
        if best is None or v["tp_first"] > best["tp_first"]:
            best = {"cell": k, "tp_first": v["tp_first"], "decided": v["decided"], "wilson95": v.get("wilson95"),
                    "control_tp_first": v.get("control_tp_first")}
    sup = bool(sealed and best and best["wilson95"] and best["wilson95"][0] >= 0.90 and
               best.get("control_tp_first") is not None and best["wilson95"][0] > best["control_tp_first"])
    return {"best": best, "cells_scanned": scanned,
            "wording": "90% is supported" if sup else "90% is not supported by this data"}


# ------------------------------------------------------------------------------------------------ runs
def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def _unlock(name: str, validation_path: str | None) -> set | None:
    if name != "sealed":
        return None
    if not validation_path or not os.path.exists(validation_path):
        raise SealedError("the sealed years are locked: no committed validation result")
    v = json.load(open(validation_path))
    passed = {k for k, x in v.get("verdicts", {}).items() if isinstance(x, dict) and x.get("verdict") == "PASS"}
    if not passed:
        raise SealedError("the sealed years are locked: no candidate passed validation")
    return passed


def run(cmd: str, cache: str, dev_path: str | None = None, validation: str | None = None, workers: int = 1) -> dict:
    name = {"develop": "development", "validate": "validation", "sealed": "sealed"}[cmd]
    passed = _unlock(name, validation)
    cuts = None
    if name != "development":
        if not dev_path:
            raise SystemExit("validation and sealed need the committed development file (its tercile cut points)")
        cuts = json.load(open(dev_path))["tables"]["retest"].get("cuts")
    a, b = PARTS[name]
    years = S.load_years(name)
    mk = S.load_market(cache, years)
    br, sw = detect(mk.b15)
    events = [(e, "break") for e in br] + [(e, "sweep") for e in sw]
    events.sort(key=lambda x: (x[0]["i"], x[1]))
    df, recs = simulate(mk, events, (a, b), workers)
    res = {"registration": REG, "partition": name, "years": [a, b], "code_sha256": code_hash(),
           "sw1_code_sha256": S.code_hash(), "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "tables": tables(df, recs, cuts, events, (a, b))}
    res["verdicts"] = verdicts(df, sealed=name == "sealed", passed=passed)
    res["ninety"] = ninety(res["tables"], sealed=name == "sealed")
    if name == "development":
        res["note"] = "development is descriptive under the registration; the verdicts here are reported, not a gate"
    else:
        any_pass = any(v.get("verdict") == "PASS" for v in res["verdicts"].values())
        res["verdict"] = ("NO EDGE FOUND ON UNSEEN DATA" if not any_pass else
                          "CANDIDATE FOR A SILENT FORWARD TEST" if name == "sealed" else "VALIDATION PASS (sealed test next)")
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
    ap.add_argument("cmd", choices=("develop", "validate", "sealed"))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dev")
    ap.add_argument("--validation")
    ap.add_argument("--trials")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    res = run(a.cmd, a.cache, a.dev, a.validation, a.workers)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=S._json)
    if a.trials:
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
