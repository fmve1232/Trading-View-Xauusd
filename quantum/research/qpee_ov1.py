"""QPEE-OV1 (research/registrations/QPEE-OV1.json): on a day when macro and micro agree on a direction d, a level is liquidated
against d. Does entering $10-$20 beyond the alert price reach +$10 before the stop more often than matched random entries, and
earn money after costs? RESEARCH ONLY: never imported by production. Dollars are scaled by s = price / 3600.

  python -m quantum.research.qpee_ov1 calibrate --sims 40 --out <json>            simulated prices with no edge; reads no market data
  python -m quantum.research.qpee_ov1 gate  --rd <research-data> --out <json>     data only, no outcome; keeps DXY and DFII10 in --macro
  python -m quantum.research.qpee_ov1 study --rd <research-data> --macro <dir> --out research/results/qpee_ov1.json

Reuses b32 (bars, race, cost, Holm), b33 (load, size), b34 (trends), b35 (EUR/USD), shadow.build_pools and cost_model unchanged.
Every value used at a decision is known at that bar's close (tests/test_qpee_ov1.py).

Choices the registration left open, fixed here before any real outcome:
- A 15m bar without its last 5m bar still consumes a level (it traded there) but gives no event ("complete 15-minute bars").
- One position: an event at bar i is skipped when the earlier order or position ended after bar i's close.
- "At least 2 business days before D": the observation date is at least 2 weekdays before D, counted from the next weekday when D is
  a weekend day.
- The control's volatility is the ATR of the bar before the entry, for the trade and for its matches; the clock is the entry bar's.
- The map: "came back" needs a later bar than the one that first reached -10 s; the depth includes the bar of the return, because the
  order inside a bar is unknown. Random times are weighted per event.
- p = (1 + resamples at or below zero) / (resamples + 1).
- Amendment A1 (research/registrations/QPEE-OV1-A1.json): a second control from the 7 days AFTER the trade, because days before the event
  helped to make the trend that chose the direction. A candidate has to beat both controls.
- Amendment A2 (QPEE-OV1-A2.json): the data gate asks for the gold file's real last bar, 2026-11-18 21:40 UTC, not 2026-11-25.
- Net R is over every filled trade, timeouts included; rates and lift are over decided trades.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .. import sessions, shadow
from ..data import sources
from . import b32 as B
from . import b33 as B3
from . import b34 as B4
from . import b35 as B5
from . import harness as H

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import cost_model as CM  # noqa: E402

REG = "QPEE-OV1"
SEED, BOOT = 20261226, 10_000
OFFS = {"OV-L10": 10.0, "OV-L15": 15.0, "OV-L20": 20.0}
CANDS = ("OV-L10", "OV-L15", "OV-L20", "OV-RC")
UNITS = CANDS + ("BASE",)
SL, TP, TPS = 13.0, 10.0, (10.0, 15.0, 20.0)
RC_BUF, RC_MIN = 0.5, 5.0
WINDOW = 8 * 3600
K_RND, K_MAP, MIN_MATCH = 50, 20, 5
AFTER_DAYS = 7                                                                  # amendment A1: the second control's days after the trade
MIN_DECIDED, ALPHA = 300, 0.05
CUT = pd.Timestamp("2026-11-26", tz="UTC")
GOLD_LAST = pd.Timestamp("2026-11-18 21:40", tz="UTC")                          # amendment A2: the last bar of the registered gold file
LOWS = ("PDL", "PWL", "PML", "ASL", "LOL", "NYL")
HIGHS = ("PDH", "PWH", "PMH", "ASH", "LOH", "NYH")
CLASSES = ("WITH", "OVER_10_15", "OVER_15_20", "OVER_20", "NEVER", "QUIET")
DAY = 86400
REUSED = ("quantum/research/b32.py", "quantum/research/b33.py", "quantum/research/b34.py", "quantum/research/b35.py", "quantum/shadow.py",
          "quantum/sessions.py", "quantum/ta.py", "audit/tools/cost_model.py")


# ---------------------------------------------------------------- bias
def daily_sign(s: pd.Series | None, D: np.ndarray, k: int, business_lag: int) -> np.ndarray:
    """-sign of the change over k observations, per UTC date D (days since 1970); NaN = missing. business_lag 0: the last value dated
    before D; else the last value dated at least that many business days before D. A value older than 7 days is missing."""
    out = np.full(len(D), np.nan)
    if s is None or not len(s):
        return out
    s = s.dropna().sort_index()
    obs = (s.index.tz_convert("UTC").normalize().as_unit("s").asi8 // DAY).astype(np.int64)
    v = s.to_numpy(float)
    dd = D.astype("datetime64[D]")
    cut = np.busday_offset(dd, -business_lag, roll="forward").astype("int64") if business_lag else D - 1
    pos = np.searchsorted(obs, cut, side="right") - 1
    ok = (pos >= k) & (D - obs[np.clip(pos, 0, None)] <= 7)
    p = np.clip(pos, k, None)
    p = np.minimum(p, len(v) - 1)
    out[ok] = -np.sign(v[p] - v[p - k])[ok] if len(v) > k else np.nan
    return out


def bias(X: B.Ctx, eur: pd.DataFrame | None, dxy: pd.Series | None, real: pd.Series | None) -> dict:
    """d at every 5m bar's close: macro = the majority of three signs, none missing or zero; micro = 1h and 4h trends equal, not zero."""
    t0 = X.t + 300
    D, inv = np.unique(t0 // DAY, return_inverse=True)
    m1, m2 = daily_sign(dxy, D, 5, 0)[inv], daily_sign(real, D, 1, 2)[inv]
    m3 = B5.eur_align(t0, eur)[1]
    sig = np.stack([np.nan_to_num(m1), np.nan_to_num(m2), m3])
    macro = np.where((sig != 0).all(0), np.sign(sig.sum(0)), 0.0)
    tr = B4.trends(X)
    micro = np.where(tr["1h"] == tr["4h"], tr["1h"], 0.0)
    return {"d": np.where(macro == micro, macro, 0.0).astype(int), "macro": macro, "micro": micro}


# ---------------------------------------------------------------- levels and events
def levels(m: dict) -> dict:
    idx = pd.DatetimeIndex(pd.to_datetime(m["end"] - 900, unit="s", utc=True))
    cal = sessions.calendar(idx)
    nan = np.full(len(idx), np.nan)
    pools, _ = shadow.build_pools(m["h"], m["l"], cal, nan, nan)
    td = pd.DatetimeIndex(cal["trading_date"])
    mk = (td.year * 100 + td.month).to_numpy()
    keys = list(dict.fromkeys(mk.tolist()))
    first = np.isin(mk, keys[:2])                                               # the previous month is the first in the data (or none)
    pools["PMH"] = np.where(first, np.nan, shadow.prev_group(mk, m["h"], "max"))
    pools["PML"] = np.where(first, np.nan, shadow.prev_group(mk, m["l"], "min"))
    return {k: np.asarray(pools[k], float) for k in LOWS + HIGHS}


def taken(v: np.ndarray, side: int, m: dict) -> list[int]:
    """15m bars that liquidate an intact instance of the level v (side +1 = a low, -1 = a high). An instance is a run of one value; its
    first bar beyond consumes it, without an event when the close before was already beyond."""
    ext, c, n = (m["l"] if side == 1 else m["h"]), m["c"], len(v)
    out, a = [], 0
    chg = np.r_[np.flatnonzero(~(v[1:] == v[:-1])) + 1, n]
    for b in chg:
        if np.isfinite(v[a]):
            hit = np.flatnonzero(side * (v[a] - ext[a:b]) > 0)
            if len(hit):
                j = a + int(hit[0])
                if j > 0 and side * (v[a] - c[j - 1]) <= 0:
                    out.append(j)
        a = b
    return out


def events(X: B.Ctx, d_at: np.ndarray, start_i: int) -> tuple[list[dict], dict]:
    m = B.htf(X.t, X.o, X.h, X.l, X.c, 900)
    lv = levels(m)
    hit: dict = {}
    for side, names in ((1, LOWS), (-1, HIGHS)):
        for nm in names:
            for j in taken(lv[nm], side, m):
                hit.setdefault((j, side), []).append(nm)
    cnt = {"liquidations": len(hit), "incomplete_bar": 0, "warmup": 0, "against_bias": 0, "no_bias": 0, "with_bias": 0, "end_of_data": 0}
    out, n = [], len(X.c)
    for (j, side), names in sorted(hit.items()):
        i = int(m["last5"][j])
        if not m["full"][j]:
            cnt["incomplete_bar"] += 1
            continue
        if i < start_i:
            cnt["warmup"] += 1
            continue
        d = int(d_at[i])
        cnt["no_bias" if d == 0 else "against_bias" if d == side else "with_bias"] += 1
        if d != side:                                                           # a low counts when d is up, a high when d is down
            continue
        t0 = int(X.t[i]) + 300
        kmax = int(np.searchsorted(X.t, t0 + WINDOW, side="left")) - 1
        if kmax + B.HOR >= n:
            cnt["end_of_data"] += 1
            continue
        beyond = side * (np.array([lv[k][j] for k in names]) - X.c[i]) > 0
        out.append({"i": i, "d": d, "A0": float(X.c[i]), "s": float(X.s[i]), "t0": t0, "kmax": kmax, "levels": names,
                    "kind": "breakout" if beyond.any() else "sweep"})
    return out, cnt


# ---------------------------------------------------------------- orders
def half_spread(X: B.Ctx) -> np.ndarray:
    return (X.f["cost"] - 0.47) / 2.0                                           # b32's cost: spread + 2 x 0.20 slippage + 0.07 commission


def limit_order(X: B.Ctx, ev: dict, off: float, hs: np.ndarray) -> dict:
    """{state, end, k, kt0, E, sl}: end = the last bar on which the order was alive."""
    d, s, A0 = ev["d"], ev["s"], ev["A0"]
    lim, up = A0 - d * off * s, A0 + d * TP * s
    fav, adv = (X.h, X.l) if d == 1 else (X.l, X.h)
    for k in range(ev["i"] + 1, ev["kmax"] + 1):
        if d * (fav[k] - up) >= 0:
            return {"state": "CANCELLED", "end": k}
        if d * (X.o[k] - (lim - d * SL * s)) <= 0:
            return {"state": "GAP", "end": k}
        if d * (adv[k] - (lim - d * hs[k])) <= 0:
            return {"state": "FILLED", "end": k, "k": k, "kt0": k + 1, "E": float(min(lim, X.o[k]) if d == 1 else max(lim, X.o[k])), "sl": SL * s}
    return {"state": "EXPIRED", "end": ev["kmax"]}


def rc_order(X: B.Ctx, ev: dict) -> dict:
    d, s, A0, km = ev["d"], ev["s"], ev["A0"], ev["kmax"]
    up, dn = A0 + d * TP * s, A0 - d * TP * s
    fav, adv = (X.h, X.l) if d == 1 else (X.l, X.h)
    ext = None
    for k in range(ev["i"] + 1, km + 1):
        ext = adv[k] if ext is None else d * min(d * ext, d * adv[k])
        if d * (fav[k] - up) >= 0:
            return {"state": "CANCELLED", "end": k}
        if d * (ext - dn) <= 0 and d * (X.c[k] - fav[k - 1]) > 0:
            if k + 1 > km:
                return {"state": "EXPIRED", "end": km}
            E = float(X.o[k + 1])
            dist = d * (E - ext)
            sl = max(dist + RC_BUF * s, RC_MIN * s)
            if dist < 0 or sl > SL * s:
                return {"state": "NOT_TAKEN", "end": k}
            return {"state": "FILLED", "end": k + 1, "k": k + 1, "kt0": k + 1, "E": E, "sl": float(sl)}
    return {"state": "EXPIRED", "end": km}


def order(X: B.Ctx, ev: dict, unit: str, hs: np.ndarray) -> dict:
    if unit == "BASE":
        k = ev["i"] + 1
        return {"state": "FILLED", "end": k, "k": k, "kt0": k, "E": float(X.o[k]), "sl": SL * ev["s"]}
    return rc_order(X, ev) if unit == "OV-RC" else limit_order(X, ev, OFFS[unit], hs)


def trades(X: B.Ctx, evs: list[dict], unit: str) -> tuple[list[dict], dict]:
    hs, busy, out = half_spread(X), -1, []
    cnt = {"events": len(evs), "SKIPPED": 0, "FILLED": 0, "CANCELLED": 0, "GAP": 0, "EXPIRED": 0, "NOT_TAKEN": 0}
    for ev in evs:
        if ev["i"] < busy:
            cnt["SKIPPED"] += 1
            continue
        q = order(X, ev, unit, hs)
        cnt[q["state"]] += 1
        busy = q["end"]
        if q["state"] != "FILLED":
            continue
        d, s, k, E, sl = ev["d"], ev["s"], q["k"], q["E"], q["sl"]
        z = {"i": ev["i"], "k": k, "d": d, "s": s, "sl_s": sl / s, "day": int(X.f["tdate"][ev["i"]]), "year": int(X.idx[ev["i"]].year), "T": {}}
        for T in TPS:
            oc, j, px = B.race(X, k, q["kt0"], d, E, sl, T * s)
            gross, cost = d * (px - E), B.trade_cost(X, k, j, oc)
            z["T"][T] = {"out": oc, "j": int(j), "R": (gross - cost) / sl, "R0": gross / sl, "Rs": (gross - CM.cost("screen_x1", float(X.t[k]))) / sl,
                         "usd": 100.0 * B3.size(sl, B.trade_cost(X, k, k, "LOSS")) * (gross - cost)}
        busy = z["T"][TP]["j"]
        out.append(z)
    return out, cnt


# ---------------------------------------------------------------- matched random entries
class Pool:
    """Market entries at bar k's open (decision k - 1) by ISO week and volatility tercile."""

    def __init__(self, X: B.Ctx, start_i: int):
        n = len(X.c)
        self.X = X
        iso = pd.DatetimeIndex(pd.to_datetime(X.f["tdate"], unit="D")).isocalendar()
        self.week = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
        vol, year = X.atr5 / X.s, X.idx.year.to_numpy()
        terc = np.zeros(n, dtype=np.int64)
        for y in np.unique(year):
            a = year == y
            q = np.nanquantile(vol[a], [1 / 3, 2 / 3])
            terc[a] = np.where(vol[a] <= q[0], 0, np.where(vol[a] <= q[1], 1, 2))
        self.terc = np.r_[0, terc[:-1]]                                         # of the bar before the entry
        kk = np.arange(max(start_i, 0) + 1, n - B.HOR)
        key = self.week[kk] * 10 + self.terc[kk]
        o = np.argsort(key, kind="stable")
        u, a = np.unique(key[o], return_index=True)
        ko = kk[o]
        self.kk = kk
        self.g = {int(w): ko[x:y] for w, x, y in zip(u, a, np.r_[a[1:], len(kk)])}
        self.memo: dict = {}

    def draw(self, k: int, unit: int, size: int, after: bool = False) -> np.ndarray:
        """Registered: the same ISO week, another trading date. after (amendment A1): the 7 calendar days after the trade's date."""
        X, td = self.X, self.X.f["tdate"]
        if after:
            c = self.kk[np.searchsorted(td[self.kk], td[k], side="right"): np.searchsorted(td[self.kk], td[k] + AFTER_DAYS, side="right")]
            c = c[self.terc[c] == self.terc[k]]
        else:
            c = self.g.get(int(self.week[k] * 10 + self.terc[k]), np.zeros(0, np.int64))
            c = c[td[c] != td[k]]
        gap = np.abs(X.f["nymin"][c] - X.f["nymin"][k])
        gap = np.minimum(gap, 1440 - gap)
        pick = c[gap <= 60]
        if len(pick) < MIN_MATCH:
            pick = c[gap <= 120]
        if len(pick) < MIN_MATCH:
            return pick[:0]
        return H.seeded_rng([SEED, unit + 1000 * after, int(k)]).choice(pick, size=min(size, len(pick)), replace=False)

    def rate(self, z: dict, unit: int, after: bool = False) -> dict:
        """Share of the matches that reach each target first, among those decided."""
        X, pick = self.X, self.draw(z["k"], unit, K_RND, after)
        out: dict = {"n": int(len(pick))}
        for T in TPS:
            w = n = 0
            for k in pick:
                key = (int(k), z["d"], round(z["sl_s"], 6), T)
                oc = self.memo.get(key)
                if oc is None:
                    s = X.s[k - 1]
                    oc = self.memo[key] = B.race(X, int(k), int(k), z["d"], X.o[k], z["sl_s"] * s, T * s)[0]
                n += oc != "TIMEOUT"
                w += oc == "WIN"
            out[T] = w / n if n else None
        return out


# ---------------------------------------------------------------- the map
def classify(X: B.Ctx, i: int, d: int) -> str:
    a, b = i + 1, i + 1 + B.HOR
    A0, s = X.c[i], X.s[i]
    fav = d * ((X.h if d == 1 else X.l)[a:b] - A0) / s
    adv = d * (A0 - (X.l if d == 1 else X.h)[a:b]) / s
    kf = int(np.argmax(fav >= TP)) if (fav >= TP).any() else None
    ka = int(np.argmax(adv >= TP)) if (adv >= TP).any() else None
    if ka is None:
        return "QUIET" if kf is None else "WITH"
    if kf is not None and kf < ka:
        return "WITH"
    back = np.flatnonzero(fav[ka + 1:] >= 0)
    if not len(back):
        return "NEVER"
    deep = adv[ka: ka + 2 + int(back[0])].max()
    return "OVER_10_15" if deep < 15 else "OVER_15_20" if deep < 20 else "OVER_20"


def the_map(X: B.Ctx, evs: list[dict], pool: Pool) -> dict:
    ev = {k: 0 for k in CLASSES}
    for e in evs:
        ev[classify(X, e["i"], e["d"])] += 1
    n = len(evs)
    out = {"events": n, "event_share": {k: v / n if n else None for k, v in ev.items()}, "event_count": ev}
    for name, after in (("random", False), ("random_after", True)):
        rnd, m = {k: 0.0 for k in CLASSES}, 0
        for e in evs:
            pick = pool.draw(e["i"] + 1, 99, K_MAP, after)
            m += len(pick) > 0
            for k in pick:
                rnd[classify(X, int(k) - 1, e["d"])] += 1.0 / len(pick)
        out[f"events_with_{name}"], out[f"{name}_share"] = m, {k: v / m if m else None for k, v in rnd.items()}
    return out


# ---------------------------------------------------------------- statistics
def boot(v: np.ndarray, days: np.ndarray, seed: int) -> dict:
    if not len(v):
        return {"n": 0, "mean": None, "ci95": None, "p": 1.0}
    u, inv = np.unique(days, return_inverse=True)
    S, C = np.bincount(inv, v), np.bincount(inv).astype(float)
    rng, bs = H.seeded_rng([SEED, seed]), []
    for _ in range(BOOT // 500):
        pk = rng.integers(0, len(u), (500, len(u)))
        bs.append(S[pk].sum(1) / C[pk].sum(1))
    b = np.concatenate(bs)
    return {"n": int(len(v)), "days": int(len(u)), "mean": float(v.mean()), "ci95": [float(np.quantile(b, .025)), float(np.quantile(b, .975))],
            "p": float((1 + (b <= 0).sum()) / (len(b) + 1))}


def cell(trs: list[dict], T: float, seed: int) -> dict:
    dec = [z for z in trs if z["T"][T]["out"] != "TIMEOUT"]
    w = sum(z["T"][T]["out"] == "WIN" for z in dec)
    out = {"filled": len(trs), "decided": len(dec), "wins": w, "ambiguous": sum(z["T"][T]["out"] == "AMBIGUOUS" for z in dec),
           "rate": w / len(dec) if dec else None, "wilson95": list(H.wilson(w, len(dec))) if dec else None}
    for key, tail in (("rnd", ""), ("rnd_after", "_after")):                    # the registered control, and amendment A1's
        ctl = [z for z in dec if z[key].get(T) is not None]
        out["with_control" + tail] = len(ctl)
        out["random_rate" + tail] = float(np.mean([z[key][T] for z in ctl])) if ctl else None
        out["lift" + tail] = boot(np.array([(z["T"][T]["out"] == "WIN") - z[key][T] for z in ctl], float), np.array([z["day"] for z in ctl]), seed + (tail != "") * 5)
    days = np.array([z["day"] for z in trs])
    for name, key in (("net_r", "R"), ("net_r_zero_cost", "R0"), ("net_r_screen_cost", "Rs")):
        out[name] = boot(np.array([z["T"][T][key] for z in trs], float), days, seed + 1)
    out["net_usd_mean"] = float(np.mean([z["T"][T]["usd"] for z in trs])) if trs else None
    out["median_stop_s"] = float(np.median([z["sl_s"] for z in trs])) if trs else None
    return out


def verdicts(res: dict) -> None:
    pos = lambda b: b["mean"] is not None and b["mean"] > 0  # noqa: E731
    ps = B.holm([max(res[c]["+10"]["lift"]["p"], res[c]["+10"]["lift_after"]["p"]) for c in CANDS])      # amendment A1: both controls
    for c, hp in zip(CANDS, ps):
        a, r = res[c]["+10"], res[c]
        per = [r["2020-2023"], r["2024-2026"]]
        checks = {"lift_holm": bool(pos(a["lift"]) and pos(a["lift_after"]) and hp < ALPHA),
                  "net_r_lower_above_zero": bool(a["net_r"]["ci95"] and a["net_r"]["ci95"][0] > 0),
                  "decided_300": a["decided"] >= MIN_DECIDED,
                  "both_periods": all(pos(p["lift"]) and pos(p["lift_after"]) and pos(p["net_r"]) for p in per)}
        r["holm_p"], r["checks"] = hp, checks
        r["verdict"] = "INSUFFICIENT" if not checks["decided_300"] else "PROMISING ON READ DATA" if all(checks.values()) else "FAIL"
        r["target_90_met"] = bool(a["wilson95"] and a["wilson95"][0] >= 0.90)


def analyse(X: B.Ctx, d_at: np.ndarray, with_map: bool = True) -> dict:
    start_i = int(np.searchsorted(X.t, X.t[0] + int(B.WARMUP.total_seconds())))
    evs, cnt = events(X, d_at, start_i)
    pool = Pool(X, start_i)
    out: dict = {"events": {**cnt, "used": len(evs), "up": sum(e["d"] == 1 for e in evs), "sweep": sum(e["kind"] == "sweep" for e in evs),
                            "by_level": {k: sum(k in e["levels"] for e in evs) for k in LOWS + HIGHS}}}
    if with_map:
        out["map"] = the_map(X, evs, pool)
    res = {}
    for u, unit in enumerate(UNITS):
        trs, oc = trades(X, evs, unit)
        for z in trs:
            z["rnd"], z["rnd_after"] = pool.rate(z, u), pool.rate(z, u, after=True)
        r = {"orders": oc}
        for q, T in enumerate(TPS):
            r[f"+{T:g}"] = cell(trs, T, 100 * u + 10 * q)
        for q, (nm, lo, hi) in enumerate((("2020-2023", 2020, 2023), ("2024-2026", 2024, 2026))):
            r[nm] = cell([z for z in trs if lo <= z["year"] <= hi], TP, 100 * u + 50 + 10 * q)
        res[unit] = r
    verdicts(res)
    out["units"] = res
    out["verdict"] = "PROMISING ON READ DATA" if any(res[c]["verdict"] == "PROMISING ON READ DATA" for c in CANDS) else "NO OVERSHOOT EDGE"
    out["target_90"] = "MET" if any(res[c]["target_90_met"] for c in CANDS) else "NOT MET"
    return out


# ---------------------------------------------------------------- simulated prices with no edge
def simulate(seed: int, start: str = "2020-03-01", end: str = "2026-11-26", sigma: float = 6e-4, sub: int = 12) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """A driftless random walk (continuous inside each bar) on gold's trading calendar, with a daily volatility cycle and slowly changing volatility, and unrelated
    random walks for EUR/USD, DXY and the real yield. No market price is read."""
    rng = H.seeded_rng([SEED, 7, seed])
    idx = pd.date_range(start, end, freq="5min", tz="UTC", inclusive="left")
    idx = idx[~sources.gold_shut(idx)]
    n = len(idx)
    hour = idx.hour.to_numpy() + idx.minute.to_numpy() / 60
    tod = 0.55 + 0.9 * np.exp(-((hour - 14.5) / 3.0) ** 2) + 0.35 * np.exp(-((hour - 8.0) / 2.0) ** 2)
    day = (idx.as_unit("s").asi8 // DAY).astype(np.int64)
    u, inv = np.unique(day, return_inverse=True)
    e, lv = rng.normal(0, 0.18, len(u)), np.zeros(len(u))
    for k in range(1, len(u)):
        lv[k] = 0.93 * lv[k - 1] + e[k]
    sg = sigma * tod * np.exp(lv[inv] - lv.var() / 2)
    z = rng.normal(0, 1, (n, sub)) * (sg / math.sqrt(sub))[:, None]
    gap = np.r_[False, np.diff(idx.as_unit("s").asi8) > 300]
    jump = np.where(gap, rng.normal(0, 1, n) * sg * 3, 0.0)
    step = z.sum(1) - sg ** 2 / 2
    lo_ = np.cumsum(jump + np.r_[0.0, step[:-1]]) + math.log(2400.0)
    path = lo_[:, None] + np.cumsum(z - (sg ** 2 / 2 / sub)[:, None], axis=1)
    # the high and low of the continuous path: inside each step the extreme of a Brownian bridge between its two ends
    a, b, v = np.c_[lo_, path[:, :-1]], path, (sg ** 2 / sub)[:, None]
    hi = (a + b + np.sqrt((b - a) ** 2 - 2 * v * np.log(rng.uniform(1e-300, 1, a.shape)))) / 2
    lo = (a + b - np.sqrt((b - a) ** 2 - 2 * v * np.log(rng.uniform(1e-300, 1, a.shape)))) / 2
    df = pd.DataFrame({"open": np.exp(lo_), "high": np.exp(hi.max(1)), "low": np.exp(lo.min(1)), "close": np.exp(path[:, -1])}, index=idx)
    ei = pd.date_range(start, end, freq="15min", tz="UTC", inclusive="left")
    ei = ei[~sources.gold_shut(ei)]
    eur = pd.DataFrame({"close": 1.1 * np.exp(np.cumsum(rng.normal(0, 3e-4, len(ei))))}, index=ei)
    bd = pd.bdate_range(pd.Timestamp(start) - pd.Timedelta(days=40), end, tz="UTC")
    return df, eur, pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 4e-3, len(bd)))), index=bd), pd.Series(np.round(np.cumsum(rng.normal(0, 0.05, len(bd))), 2), index=bd)


def one_sim(seed: int) -> dict:
    df, eur, dxy, real = simulate(seed)
    X = B.build(df)
    r = analyse(X, bias(X, eur, dxy, real)["d"], with_map=True)
    row = {"seed": seed, "events": r["events"]["used"], "map": r["map"]}
    for u in UNITS:
        a = r["units"][u]["+10"]
        row[u] = {"decided": a["decided"], "rate": a["rate"], "random": a["random_rate"], "lift": a["lift"]["mean"], "random_after": a["random_rate_after"], "lift_after": a["lift_after"]["mean"],
                  "p": a["lift"]["p"], "p_after": a["lift_after"]["p"], "p_both": max(a["lift"]["p"], a["lift_after"]["p"]),
                  "r0": a["net_r_zero_cost"]["mean"], "median_stop_s": a["median_stop_s"]}
    return row


def calibrate(sims: int, workers: int, first: int = 0) -> dict:
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(workers) as ex:
        rows = list(ex.map(one_sim, range(first, first + sims)))
    out: dict = {"registration": REG, "what": "simulated prices with no edge; no market data", "sims": sims, "first_seed": first, "code_sha256": code_hash(), "units": {}}
    ms = lambda x: {"mean": float(np.mean(x)), "se": float(np.std(x, ddof=1) / math.sqrt(len(x)))}  # noqa: E731
    for u in UNITS:
        a = [r[u] for r in rows]
        out["units"][u] = {"decided_per_sim": float(np.mean([x["decided"] for x in a])), "share_of_sims_with_300": float(np.mean([x["decided"] >= MIN_DECIDED for x in a])),
                           **{k: ms([x[k] for x in a]) for k in ("rate", "random", "lift", "random_after", "lift_after")}, "net_r_zero_cost": ms([x["r0"] for x in a]),
                           "share_p_below_05": {k: float(np.mean([x[k] < 0.05 for x in a])) for k in ("p", "p_after", "p_both")},
                           "median_stop_s": float(np.mean([x["median_stop_s"] for x in a]))}
    out["events_per_sim"] = float(np.mean([r["events"] for r in rows]))
    for nm in ("event", "random", "random_after"):
        out[f"map_{nm}"] = {k: float(np.mean([r["map"][f"{nm}_share"][k] for r in rows])) for k in CLASSES}
    return out


# ---------------------------------------------------------------- the run
def code_hash(rel: str = "quantum/research/qpee_ov1.py") -> str:
    with open(os.path.join(ROOT, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def registration() -> dict:
    with open(os.path.join(ROOT, "research", "registrations", REG + ".json"), encoding="utf-8") as f:
        return json.load(f)


def check_reused() -> None:
    want = registration()["reused_code_sha256_16"]
    bad = [p for p in REUSED if code_hash(p) != want[p]]
    if bad:
        raise SystemExit(f"reused code differs from the registration: {bad}")


def load_gold(rd: str) -> tuple[pd.DataFrame, dict]:
    df, rep = B3.load(rd, None)
    return df[df.index < CUT], rep


def save_series(s: pd.Series, path: str) -> None:
    s.rename("v").to_frame().to_csv(path)


def read_series(path: str) -> pd.Series:
    d = pd.read_csv(path, index_col=0)
    return pd.Series(d["v"].to_numpy(float), index=pd.DatetimeIndex(pd.to_datetime(d.index, utc=True)))


def gate(rd: str, macro: str) -> dict:
    """Before any outcome: the gold file reaches its last bar, 2026-11-18 21:40 (amendment A2); DXY and DFII10 each give a sign input on at least 95% of the trading dates."""
    check_reused()
    df, rep = load_gold(rd)
    dxy, real = sources.yahoo("DX-Y.NYB", "1d", "10y")["close"], sources.fred("DFII10")
    os.makedirs(macro, exist_ok=True)
    save_series(dxy, os.path.join(macro, "dxy.csv"))
    save_series(real, os.path.join(macro, "dfii10.csv"))
    cal = sessions.calendar(df.index)
    D = np.unique(((pd.DatetimeIndex(cal["trading_date"]) - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).to_numpy(np.int64))
    cov = {"dxy": float(np.mean(~np.isnan(daily_sign(dxy, D, 5, 0)))), "dfii10": float(np.mean(~np.isnan(daily_sign(real, D, 1, 2))))}
    eur = B5.load_eur(rd)
    checks = {"gold_reaches_2026_11_18_2140": bool(len(df) and df.index[-1] >= GOLD_LAST), "dxy_95": cov["dxy"] >= 0.95, "dfii10_95": cov["dfii10"] >= 0.95}
    return {"registration": REG, "utc": datetime.now(timezone.utc).isoformat(), "gold": rep["research"], "gold_last_used": str(df.index[-1]), "gold_bars": len(df),
            "trading_dates": int(len(D)), "coverage": cov, "dxy_rows": int(len(dxy)), "dfii10_rows": int(len(real)), "eur_rows": 0 if eur is None else int(len(eur)),
            "checks": checks, "passed": all(checks.values()), "input_sha256": H.data_hash(df), "code_sha256": code_hash()}


def study(rd: str, macro: str) -> dict:
    check_reused()
    df, _ = load_gold(rd)
    X = B.build(df)
    b = bias(X, B5.load_eur(rd), read_series(os.path.join(macro, "dxy.csv")), read_series(os.path.join(macro, "dfii10.csv")))
    out = {"registration": REG, "utc": datetime.now(timezone.utc).isoformat(), "code_sha256": code_hash(), "input_sha256": H.data_hash(df),
           "data": {"first": str(df.index[0]), "last": str(df.index[-1]), "bars": len(df)},
           "bias_share_of_bars": {"up": float(np.mean(b["d"] == 1)), "down": float(np.mean(b["d"] == -1)), "none": float(np.mean(b["d"] == 0))},
           "no_edge_rate_13_10": SL / (SL + TP)}
    return {**out, **analyse(X, b["d"])}


def write(path: str, obj: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
        f.write("\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("calibrate")
    c.add_argument("--sims", type=int, default=40)
    c.add_argument("--first", type=int, default=0)
    c.add_argument("--workers", type=int, default=4)
    c.add_argument("--out", required=True)
    for nm in ("gate", "study"):
        q = sp.add_parser(nm)
        q.add_argument("--rd", required=True)
        q.add_argument("--macro", required=True)
        q.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "calibrate":
        write(a.out, calibrate(a.sims, a.workers, a.first))
        return 0
    if a.cmd == "gate":
        g = gate(a.rd, a.macro)
        write(a.out, g)
        print(json.dumps(g["checks"]), "PASSED" if g["passed"] else "FAILED")
        return 0 if g["passed"] else 1
    if os.path.exists(a.out):
        print(f"{a.out} exists: the study runs once")
        return 2
    write(a.out, study(a.rd, a.macro))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
