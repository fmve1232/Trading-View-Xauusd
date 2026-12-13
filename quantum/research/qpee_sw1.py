"""QPEE-SW1 (research/registrations/QPEE-SW1.json): liquidity sweeps of major XAUUSD levels, at tick level, on Dukascopy
ticks 2010-2019 (data this project has never read). RESEARCH ONLY: never imported by production.

Every definition below is the registration's; a constant here that differs from it is a bug.

  python -m quantum.research.qpee_sw1 integrity --cache <dir> --out research/results/qpee_sw1_integrity.json
  python -m quantum.research.qpee_sw1 develop   --cache <dir> --out research/results/qpee_sw1_selection.json
  python -m quantum.research.qpee_sw1 validate  --cache <dir> --selection <json> --out research/results/qpee_sw1_validation.json
  python -m quantum.research.qpee_sw1 sealed    --cache <dir> --selection <json> --validation <json> --out <json>

The sealed years (2018-2019) are LOCKED: no event, feature or outcome is computed on them unless the committed validation
file says PASS for at least one candidate (SealedError). Counting them in `integrity` reads file presence and quote
sanity only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import qpee_formulas as F
from . import qpee_stats as Q
from . import qpee_sweep_data as D

REG = "QPEE-SW1"
PARTS = {"development": (2010, 2015), "validation": (2016, 2017), "sealed": (2018, 2019)}
REF = 3600.0
DELAY = 60                     # seconds from trigger to fill (manual entry from a phone alert)
DELAYS_SENS = (0, 180)
TPS = (15.0, 20.0)
FIXED_SL = 13.0
SMIN, SMAX, BUF = 5.0, 30.0, 0.5
HORIZON_MIN = 1440             # 24 hours of trading minutes
LIMIT_MIN = 60                 # R2 limit lifetime
CONFIRM_BARS = 4               # R3 / C1: the next four 15-minute bars
ENTRIES = ("R1", "R2", "R3", "C1")
RANK = {"PWH": 0, "PDH": 1, "LOH": 2, "ASH": 3, "EQH": 4, "PWL": 0, "PDL": 1, "LOL": 2, "ASL": 3, "EQL": 4}
MAJOR = {"PWH", "PWL", "PDH", "PDL"}
COMM = 0.000016
SWAP = {1: -1.07, -1: -0.47}
NY = "America/New_York"
MIN_DEV_TRADES, MIN_SEALED, MIN_DECIDED = 300, 600, 30
F4_UNIT_SIZES = True           # amendment QPEE-SW1-A1: CKS order-flow imbalance with unit sizes (no sizes in the data)
MIN_TRAIL = 50                 # 'missing ticks': fewer than 50 of the 60 minutes ending at the sweep bar's close have ticks
SEED = 20261210


class SealedError(RuntimeError):
    pass


def spread_today(hour) -> np.ndarray:
    """Today's FundedNext spread profile by UTC hour (B36 / QPEE-A): Asia 0.50, 07-20 0.37, 20-22 0.80 ($ at REF)."""
    h = np.asarray(hour)
    return np.where((h >= 22) | (h < 7), 0.50, np.where(h >= 20, 0.80, 0.37))


def part_of_year(y: int) -> str:
    for p, (a, b) in PARTS.items():
        if a <= y <= b:
            return p
    return "never_used"


# ------------------------------------------------------------------------------------------------ market frame
@dataclass
class Market:
    cache: str
    m: pd.DataFrame                    # 1-minute bars (UTC index)
    b15: pd.DataFrame                  # 15-minute mid bars
    t: np.ndarray = field(init=False)  # minute open, epoch s
    arr: dict = field(init=False)

    def __post_init__(self):
        self.t = (self.m.index.as_unit("s").asi8).astype(np.int64)
        self.arr = {c: self.m[c].to_numpy(float) for c in ("mo", "mh", "ml", "mc", "bh", "bl", "bc", "ah", "al", "ac")}
        self.hour = self.m.index.hour.to_numpy()
        self.tdate = trading_date(self.m.index)
        self.end_ms = (int(self.t[-1]) + 60) * 1000 if len(self.t) else 0      # nothing after the loaded years is read
        c4 = self.b15["c"].resample("4h", label="left", closed="left").last().dropna()
        e20, e100 = c4.ewm(span=20, adjust=False).mean(), c4.ewm(span=100, adjust=False).mean()
        tr = np.sign(e20 - e100)
        tr[np.arange(len(tr)) < 100] = 0                                        # warm-up
        self.trend4h = pd.Series(tr.to_numpy(), index=c4.index + pd.Timedelta(hours=4))   # known at the 4h bar's END
        b = self.b15
        self.b_end_ms = ((b.index + pd.Timedelta(minutes=15)).as_unit("ms").asi8).astype(np.int64)
        self.b_week, self.b_tdate = b["week"].to_numpy(), b["tdate"].to_numpy()
        ends = b.index + pd.Timedelta(minutes=15)
        self.b_tod = (ends.hour * 60 + ends.minute).to_numpy()


def trading_date(idx: pd.DatetimeIndex) -> np.ndarray:
    """New York 17:00 rollover: a minute belongs to the NEXT day's trading date from 17:00 New York (DST-aware).
    Returned as days since 1970-01-01 (int)."""
    ny = idx.tz_convert(NY)
    d = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    return ((d - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).to_numpy().astype(np.int64)


def bars15(m: pd.DataFrame, freq: str = "15min") -> pd.DataFrame:
    """Mid bars of `freq` (15-minute primary; 5-minute for the descriptive table) with the calendar fields and the
    data-quality fields the exclusions use. Every field of a bar is known at the bar's close."""
    g = m.resample(freq, label="left", closed="left")
    b = pd.DataFrame({"o": g["mo"].first(), "h": g["mh"].max(), "l": g["ml"].min(), "c": g["mc"].last(),
                      "n": g["n"].sum(), "minutes": g["mc"].count()}).dropna(subset=["c"])
    b["tdate"] = trading_date(b.index)
    b = b[(b["tdate"].to_numpy() + 3) % 7 < 5].copy()          # a stray quote after the Friday close is not a trading day
    iso = pd.to_datetime(b["tdate"], unit="D").dt.isocalendar()
    b["week"] = (iso["year"] * 100 + iso["week"]).to_numpy()
    b["hour"] = b.index.hour
    ny_start = pd.to_datetime(b["tdate"], unit="D") - pd.Timedelta(hours=7)                 # 17:00 New York of the eve
    start_utc = ny_start.dt.tz_localize(NY, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    b["min_into_day"] = ((b.index - pd.DatetimeIndex(start_utc)) / pd.Timedelta(minutes=1)).to_numpy()
    # minutes WITH ticks in the 60 minutes that end at the bar's close (the event's hour, no later minute is read)
    per_min = pd.Series(1.0, index=m.index)
    full = per_min.resample("1min").sum()
    trail = full.rolling(60, min_periods=1).sum()
    ends = b.index + pd.Timedelta(freq) - pd.Timedelta(minutes=1)
    b["trail_min"] = trail.reindex(ends).fillna(0.0).to_numpy()
    b["first_of_week"] = np.r_[True, b["week"].to_numpy()[1:] != b["week"].to_numpy()[:-1]]
    return b


def exclusion(b: pd.DataFrame) -> np.ndarray:
    """The registration's exclusions as codes ('' = kept): 'daily_break' = a bar in the 17:00-18:00 New York hour (the
    metals daily break); 'weekly_open' = the first bar after the weekly open; 'missing_ticks' = fewer than MIN_TRAIL of
    the 60 minutes ending at the bar's close have ticks (a feed gap or a missing hour file)."""
    out = np.full(len(b), "", dtype=object)
    out[b["trail_min"].to_numpy() < MIN_TRAIL] = "missing_ticks"
    out[b["first_of_week"].to_numpy()] = "weekly_open"
    out[b["min_into_day"].to_numpy() < 60] = "daily_break"
    return out


def load_market(cache: str, years) -> Market:
    m = D.load_minutes(cache, years)
    return Market(cache, m, bars15(m))


# ------------------------------------------------------------------------------------------------ levels and events
def pivots(h: np.ndarray, l: np.ndarray, w: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """ph[j] / pl[j]: bar j is a strict pivot high / low with w bars on each side (known at bar j + w)."""
    n = len(h)
    ph, pl = np.zeros(n, bool), np.zeros(n, bool)
    for j in range(w, n - w):
        win_h, win_l = h[j - w:j + w + 1], l[j - w:j + w + 1]
        ph[j] = h[j] == win_h.max() and (win_h == h[j]).sum() == 1
        pl[j] = l[j] == win_l.min() and (win_l == l[j]).sum() == 1
    return ph, pl


def detect_events(b: pd.DataFrame, bar_min: int = 15) -> list[dict]:
    """Sweeps of intact major levels on mid bars (15-minute primary), in time order, using only bars up to each bar's
    close. Levels: PWH/PWL, PDH/PDL, ASH/ASL (live 07-20 UTC), LOH/LOL (live 12-20 UTC), EQH/EQL (two or more pivots of
    the last 5 trading days within 0.5 s). A level is intact until a bar CLOSES beyond it; its first sweep (high above,
    close below; mirror for lows) is its only event."""
    h, l, c = b["h"].to_numpy(), b["l"].to_numpy(), b["c"].to_numpy()
    td, wk, hr = b["tdate"].to_numpy(), b["week"].to_numpy(), b["hour"].to_numpy()
    excl = exclusion(b)
    tt = b.index
    n = len(b)
    day_h = pd.Series(h).groupby(td).max()
    day_l = pd.Series(l).groupby(td).min()
    wk_h = pd.Series(h).groupby(wk).max()
    wk_l = pd.Series(l).groupby(wk).min()
    days, weeks = day_h.index.to_numpy(), wk_h.index.to_numpy()
    ph, pl = pivots(h, l)
    rank = {int(x): k for k, x in enumerate(days)}                     # trading-day ordinal
    levels: dict = {}                  # key -> dict(type, side, value, alive, consumed)
    events = []
    eq_pivots_h, eq_pivots_l = [], []  # (confirm index, value, tdate)
    cur_day, cur_week = None, None
    asia_h = asia_l = lon_h = lon_l = None
    for i in range(n):
        d, w = td[i], wk[i]
        s = c[i - 1] / REF if i else c[i] / REF
        if d != cur_day:                                   # a new trading day: yesterday's levels, a new session record
            cur_day = d
            k = np.searchsorted(days, d) - 1
            for key in [x for x in levels if levels[x]["type"] in ("PDH", "PDL", "ASH", "ASL", "LOH", "LOL")]:
                del levels[key]
            if k >= 0:
                levels[("PDH", d)] = {"type": "PDH", "side": 1, "value": float(day_h.iloc[k]), "alive": True}
                levels[("PDL", d)] = {"type": "PDL", "side": -1, "value": float(day_l.iloc[k]), "alive": True}
            asia_h = asia_l = lon_h = lon_l = None
        if w != cur_week:
            cur_week = w
            for key in [x for x in levels if levels[x]["type"] in ("PWH", "PWL")]:
                del levels[key]
            k = np.searchsorted(weeks, w) - 1
            if k >= 0:
                levels[("PWH", w)] = {"type": "PWH", "side": 1, "value": float(wk_h.iloc[k]), "alive": True}
                levels[("PWL", w)] = {"type": "PWL", "side": -1, "value": float(wk_l.iloc[k]), "alive": True}
        hr_i = hr[i]
        # sessions of the current trading day become levels when they complete (bars are known at their close)
        if 7 <= hr_i < 20 and asia_h is not None and ("ASH", d) not in levels:
            levels[("ASH", d)] = {"type": "ASH", "side": 1, "value": asia_h, "alive": True}
            levels[("ASL", d)] = {"type": "ASL", "side": -1, "value": asia_l, "alive": True}
        if 12 <= hr_i < 20 and lon_h is not None and ("LOH", d) not in levels:
            levels[("LOH", d)] = {"type": "LOH", "side": 1, "value": lon_h, "alive": True}
            levels[("LOL", d)] = {"type": "LOL", "side": -1, "value": lon_l, "alive": True}
        if hr_i >= 20 or hr_i < 7:                         # session levels live only inside London / New York
            for key in [x for x in levels if levels[x]["type"] in ("ASH", "ASL", "LOH", "LOL")]:
                del levels[key]
        # equal highs / lows from pivots confirmed by the previous bar (pivot j is known after bar j + 5 closes)
        j = i - 6
        if j >= 0 and (ph[j] or pl[j]):
            for flag, store, side, typ, val in ((ph[j], eq_pivots_h, 1, "EQH", h[j]), (pl[j], eq_pivots_l, -1, "EQL", l[j])):
                if not flag:
                    continue
                recent = [p for p in store if rank[int(d)] - rank[int(p[2])] <= 5]
                match = [p for p in recent if abs(p[1] - val) <= BUF * s]
                if match:
                    lvl = max([val] + [p[1] for p in match]) if side == 1 else min([val] + [p[1] for p in match])
                    levels[(typ, i, round(lvl, 3))] = {"type": typ, "side": side, "value": float(lvl), "alive": True,
                                                       "expires_rank": rank[int(d)] + 5}
                store.append((j, val, td[j]))
                store[:] = [p for p in store if rank[int(d)] - rank[int(p[2])] <= 5]
        for key in [x for x in levels if levels[x].get("expires_rank") is not None and rank[int(d)] > levels[x]["expires_rank"]]:
            del levels[key]
        # the bar itself: sweeps (wick through, close back inside) and breaks (close beyond)
        swept = {1: [], -1: []}
        for key, lv in list(levels.items()):
            if not lv["alive"]:
                continue
            L = lv["value"]
            if lv["side"] == 1:
                if c[i] > L:                                   # closed beyond: broken, no longer intact
                    lv["alive"] = False
                elif h[i] > L and c[i] < L:                    # wick through, close back inside: the sweep
                    swept[1].append(lv)
                    lv["alive"] = False
            else:
                if c[i] < L:
                    lv["alive"] = False
                elif l[i] < L and c[i] > L:
                    swept[-1].append(lv)
                    lv["alive"] = False
        for side, lst in swept.items():
            if not lst:
                continue
            key = sorted(lst, key=lambda x: (RANK[x["type"]], -x["value"] * side))[0]
            events.append({"i": i, "t_bar": tt[i], "side": side, "level": key["value"], "type": key["type"],
                           "all_types": sorted({x["type"] for x in lst}), "high": float(h[i]), "low": float(l[i]),
                           "close": float(c[i]), "s": float(c[i] / REF), "tdate": int(d), "week": int(w),
                           "hour": int(hr_i), "excluded": bool(excl[i]), "excl_reason": str(excl[i]),
                           "bar_ms": bar_min * 60000})
        # update the running session ranges with this bar (after the bar is used)
        if hr_i >= 22 or hr_i < 7:
            asia_h = h[i] if asia_h is None else max(asia_h, h[i])
            asia_l = l[i] if asia_l is None else min(asia_l, l[i])
        elif 7 <= hr_i < 12:
            lon_h = h[i] if lon_h is None else max(lon_h, h[i])
            lon_l = l[i] if lon_l is None else min(lon_l, l[i])
    return events


# ------------------------------------------------------------------------------------------------ quotes and fills
def _ticks(mk: Market, t_ms: int) -> dict | None:
    hour = pd.Timestamp(t_ms // 3600000 * 3600, unit="s", tz="UTC")
    return D.hour_ticks(mk.cache, hour.isoformat())


def tick_quotes(tk: dict, mode: str, s: float) -> tuple[np.ndarray, np.ndarray]:
    """(bid, ask) of ticks in a quote mode: era = Dukascopy's; today = mid -+ today's half spread x s; zero = mid."""
    if mode == "era":
        return tk["bid"], tk["ask"]
    mid = (tk["bid"] + tk["ask"]) / 2
    if mode == "zero":
        return mid, mid
    half = spread_today(pd.to_datetime(tk["t"], unit="ms").hour) / 2 * s
    return mid - half, mid + half


def first_tick_fill(mk: Market, t_ms: int, d: int, mode: str, s: float, max_hours: int = 72):
    """Market order at t_ms: the first tick at or after t_ms; a buy fills at the ask, a sell at the bid."""
    h = t_ms // 3600000
    for k in range(max_hours):
        if (h + k) * 3600000 >= mk.end_ms:
            return None
        tk = _ticks(mk, (h + k) * 3600000)
        if tk is None or not len(tk["t"]):
            continue
        j = int(np.searchsorted(tk["t"], t_ms)) if k == 0 else 0
        if j < len(tk["t"]) and tk["t"][j] < mk.end_ms:
            bid, ask = tick_quotes(tk, mode, s)
            return int(tk["t"][j]), float(ask[j] if d == 1 else bid[j])
    return None


def minute_side(mk: Market, lo: int, hi: int, d_close: int, mode: str, s: float):
    """Closing-side high, low, close per minute in [lo, hi): a long closes on the bid, a short on the ask."""
    a = mk.arr
    if mode == "era":
        if d_close == 1:
            return a["bh"][lo:hi], a["bl"][lo:hi], a["bc"][lo:hi]
        return a["ah"][lo:hi], a["al"][lo:hi], a["ac"][lo:hi]
    if mode == "zero":
        return a["mh"][lo:hi], a["ml"][lo:hi], a["mc"][lo:hi]
    half = spread_today(mk.hour[lo:hi]) / 2 * s
    sgn = -1.0 if d_close == 1 else 1.0
    return a["mh"][lo:hi] + sgn * half, a["ml"][lo:hi] + sgn * half, a["mc"][lo:hi] + sgn * half


def _minute_ticks(mk: Market, m_ms: int, lo_ms: int, d: int, mode: str, s: float):
    """Closing-side quotes (time ms, price) of the ticks in the minute that starts at m_ms, from lo_ms on."""
    tk = _ticks(mk, m_ms)
    if tk is None or not len(tk["t"]):
        return np.zeros(0, np.int64), np.zeros(0)
    a = int(np.searchsorted(tk["t"], max(m_ms, lo_ms)))
    b = int(np.searchsorted(tk["t"], m_ms + 60000))
    bid, ask = tick_quotes(tk, mode, s)
    return tk["t"][a:b], (bid if d == 1 else ask)[a:b]


def _scan(ts_, q, d: int, sl: float, tp: float):
    """First tick that reaches the stop (fills at that tick's price) or the target (fills at its level); with the
    index of that tick, or None."""
    for k, (tt, px) in enumerate(zip(ts_, q)):
        if (d == 1 and px <= sl) or (d == -1 and px >= sl):
            return ("LOSS", int(tt), float(px)), k
        if (d == 1 and px >= tp) or (d == -1 and px <= tp):
            return ("WIN", int(tt), float(tp)), k
    return None, None


def race(mk: Market, d: int, t_fill: int, fill: float, sl: float, tps: tuple, mode: str, s: float) -> list:
    """For each target: (outcome WIN / LOSS / TIMEOUT / AMBIGUOUS, exit time ms, exit price, MFE, MAE). Stop and target
    are checked on the closing side (a long closes on the bid). The fill's own minute after the fill tick and the minute
    that decides are read tick by tick: a stop fills at that tick's price (slippage included), a target at its level.
    A deciding minute without ticks (not expected: minutes are built from the ticks) counts the stop first (AMBIGUOUS).
    Horizon: HORIZON_MIN minutes with quotes after the fill's minute; TIMEOUT is marked at the closing-side close.
    MFE / MAE: the most favourable / adverse closing-side excursion from the fill up to the exit (price units, >= 0)."""
    i0 = int(np.searchsorted(mk.t, t_fill // 1000, side="right"))          # the minute after the fill's minute
    i1 = min(i0 + HORIZON_MIN, len(mk.t))
    m0 = t_fill // 60000 * 60000
    ft, fq = _minute_ticks(mk, m0, t_fill + 1, d, mode, s)                  # the rest of the fill's own minute
    hh, ll, cc = minute_side(mk, i0, i1, d, mode, s)
    fav_m = (hh - fill) if d == 1 else (fill - ll)                          # per minute, signed in the trade's favour
    adv_m = (ll - fill) if d == 1 else (fill - hh)
    out = []
    for tp in tps:
        res, k_tick = _scan(ft, fq, d, sl, tp)
        if res is not None:
            seen = d * (fq[:k_tick + 1] - fill)
            out.append(res + (float(max(seen.max(), 0.0)), float(max(-seen.min(), 0.0))))
            continue
        pre = d * (fq - fill) if len(fq) else np.zeros(0)
        st, tg = ((ll <= sl), (hh >= tp)) if d == 1 else ((hh >= sl), (ll <= tp))
        ks = int(np.argmax(st)) if st.any() else None
        kt = int(np.argmax(tg)) if tg.any() else None
        if ks is None and kt is None:
            k_end = len(cc)
            ex_ms = int(mk.t[i1 - 1]) * 1000 + 59999 if i1 > i0 else t_fill
            res = ("TIMEOUT", ex_ms, float(cc[-1]) if len(cc) else fill)
            inner = np.zeros(0)
        else:
            k_end = min(x for x in (ks, kt) if x is not None)
            m_ms = int(mk.t[i0 + k_end]) * 1000
            mt, mq = _minute_ticks(mk, m_ms, m_ms, d, mode, s)
            res, k_tick = _scan(mt, mq, d, sl, tp)
            inner = d * (mq[:k_tick + 1] - fill) if res is not None else np.zeros(0)
            if res is None:
                if kt is not None and (ks is None or kt < ks):
                    res = ("WIN", m_ms, float(tp))
                else:
                    res = ("LOSS" if (kt is None or ks < kt) else "AMBIGUOUS", m_ms, float(sl))
        fav = np.concatenate([pre, fav_m[:k_end], inner, [0.0]])
        adv = np.concatenate([pre, adv_m[:k_end], inner, [0.0]])
        out.append(res + (float(max(fav.max(), 0.0)), float(max(-adv.min(), 0.0))))
    return out


def nights(mk: Market, t_fill: int, t_exit: int) -> int:
    """Rollovers held (New York 17:00), the one after a Wednesday counting 3 (as b36.Sim.swap_oz)."""
    a = int(trading_date(pd.DatetimeIndex([pd.Timestamp(t_fill, unit="ms", tz="UTC")]))[0])
    b = int(trading_date(pd.DatetimeIndex([pd.Timestamp(t_exit, unit="ms", tz="UTC")]))[0])
    k = 0
    for day in range(a, b):
        if (day + 3) % 7 in (5, 6):                                         # no weekend trading dates
            continue
        k += 3 if (day + 3) % 7 == 2 else 1
    return k


def r_of(mk: Market, d: int, fill: float, sl: float, ex: tuple, t_fill: int, s: float, mode: str, legs: int = 1) -> float:
    """Net R at the $650-including-cost rule, in today's dollars (distances / s). Spread is inside the quotes; commission
    0.0016% of the opening value per side charged `legs` times; swap per rollover (Wednesday x3); zero mode: none."""
    oc, t_exit, px = ex[:3]
    comm = 0.0 if mode == "zero" else COMM * fill
    swap = 0.0 if mode == "zero" else SWAP[d] * s * nights(mk, t_fill, t_exit)
    pnl = d * (px - fill) - comm * legs + swap
    S = abs(fill - sl)
    lots = F.lots(S / s, 0.0, comm / s)
    return lots * 100.0 * (pnl / s) / F.RISK


def tdate_of_ms(t_ms: int) -> int:
    return int(trading_date(pd.DatetimeIndex([pd.Timestamp(t_ms, unit="ms", tz="UTC")]))[0])


# ------------------------------------------------------------------------------------------------ entries
def bar_end_ms(ev: dict) -> int:
    """The decision time: the sweep bar's close."""
    return int(ev["t_bar"].timestamp() * 1000) + ev.get("bar_ms", 900000)


def direction(ev: dict, entry: str) -> int:
    return ev["side"] if entry == "C1" else -ev["side"]


def entry_fill(mk: Market, ev: dict, entry: str, mode: str, delay: int = DELAY, b: pd.DataFrame | None = None,
               s: float | None = None):
    """(direction, trigger ms, fill ms, fill price) for one entry of one event, or None when MISSED. Nothing after the
    trigger is read to decide the fill."""
    b = mk.b15 if b is None else b
    s = ev["s"] if s is None else s
    side, L = ev["side"], ev["level"]
    d = direction(ev, entry)
    t0 = bar_end_ms(ev)
    if entry == "R1":
        f = first_tick_fill(mk, t0 + delay * 1000, d, mode, s)
        return None if f is None else (d, t0, f[0], f[1])
    if entry == "R2":
        start, end = t0 + delay * 1000, min(t0 + delay * 1000 + LIMIT_MIN * 60000, mk.end_ms)
        h = start // 3600000
        while h * 3600000 < end:
            tk = _ticks(mk, h * 3600000)
            if tk is not None and len(tk["t"]):
                a = int(np.searchsorted(tk["t"], start))
                z = int(np.searchsorted(tk["t"], end))
                bid, ask = tick_quotes(tk, mode, s)
                for j in range(a, z):
                    if d == -1 and bid[j] >= L:                              # a sell limit fills on the bid, at L
                        return (d, start, int(tk["t"][j]), float(L))
                    if d == 1 and ask[j] <= L:                               # a buy limit fills on the ask, at L
                        return (d, start, int(tk["t"][j]), float(L))
            h += 1
        return None
    i, bar_ms = ev["i"], ev.get("bar_ms", 900000)
    for k in range(1, CONFIRM_BARS + 1):
        if i + k >= len(b):
            return None
        cl = b["c"].iat[i + k]
        if entry == "R3":
            hit = cl < ev["low"] if side == 1 else cl > ev["high"]
        else:
            hit = cl > L if side == 1 else cl < L
        if hit:
            trig = int(b.index[i + k].timestamp() * 1000) + bar_ms
            f = first_tick_fill(mk, trig + delay * 1000, d, mode, s)
            return None if f is None else (d, trig, f[0], f[1])
    return None


def stop_for(ev: dict, entry: str, d: int, fill: float, rule: str, s: float | None = None):
    """(stop price, taken). Structural: beyond the wick (R) / the bar's other end (C1) by 0.5 s, distance clamped to
    at least 5 s; more than 30 s, or a fill already beyond the stop = NOT TAKEN. Fixed: 13 s from the fill.
    s = the price scale (the event's; 1.0 for the fixed-dollar table)."""
    s = ev["s"] if s is None else s
    if rule == "fixed":
        return fill - d * FIXED_SL * s, True
    if entry == "C1":
        ref = ev["low"] - BUF * s if ev["side"] == 1 else ev["high"] + BUF * s
    else:
        ref = ev["high"] + BUF * s if ev["side"] == 1 else ev["low"] - BUF * s
    dist = d * (fill - ref)
    if dist <= 0 or dist > SMAX * s:
        return ref, False
    if dist < SMIN * s:
        return fill - d * SMIN * s, True
    return ref, True


# ------------------------------------------------------------------------------------------------ features
def features(mk: Market, ev: dict, b: pd.DataFrame | None = None) -> dict:
    """F1-F4, the 4-hour trend, F6, F7 of one event: only ticks inside the sweep bar and bars up to its close."""
    b = mk.b15 if b is None else b
    i, side, L, s = ev["i"], ev["side"], ev["level"], ev["s"]
    t_a = int(ev["t_bar"].timestamp() * 1000)
    t_b = t_a + ev.get("bar_ms", 900000)
    ticks = []
    for h in range(t_a // 3600000, (t_b - 1) // 3600000 + 1):
        tk = _ticks(mk, h * 3600000)
        if tk is not None and len(tk["t"]):
            m = (tk["t"] >= t_a) & (tk["t"] < t_b)
            ticks.append({k: v[m] for k, v in tk.items()})
    out = {"F1": np.nan, "F2": (ev["high"] - L) / s if side == 1 else (L - ev["low"]) / s, "F3": np.nan, "F4": np.nan}
    if ticks:
        tk = {k: np.concatenate([x[k] for x in ticks]) for k in ticks[0]}
        mid = (tk["bid"] + tk["ask"]) / 2
        beyond = (mid > L) if side == 1 else (mid < L)
        if beyond.any():
            j1 = int(np.argmax(beyond))
            back = ~beyond[j1:]
            if back.any():
                out["F1"] = (tk["t"][j1 + int(np.argmax(back))] - tk["t"][j1]) / 1000.0
        if len(tk["t"]) > 1:
            bid, ask = tk["bid"], tk["ask"]
            if F4_UNIT_SIZES:                                    # amendment A1: HistData publishes no sizes
                bv, av = np.ones(len(bid)), np.ones(len(ask))
            else:
                bv, av = tk["bvol"], tk["avol"]
            e = ((bid[1:] >= bid[:-1]) * bv[1:] - (bid[1:] <= bid[:-1]) * bv[:-1]
                 - (ask[1:] <= ask[:-1]) * av[1:] + (ask[1:] >= ask[:-1]) * av[:-1])
            depth = np.mean((bv + av) / 2)
            out["F4"] = float(e.sum() / depth) * (-side) if depth > 0 else np.nan      # + = pressure toward reversal
    prev = b["n"].iloc[max(i - 16, 0):i]
    out["F3"] = float(b["n"].iat[i] / prev.mean()) if len(prev) and prev.mean() > 0 else np.nan
    t_end = ev["t_bar"] + pd.Timedelta(minutes=15)
    tr = mk.trend4h.asof(t_end) if len(mk.trend4h) else np.nan               # the last 4h bar completed by then
    out["trend"] = 0 if pd.isna(tr) else int(tr)
    out["F6"] = int(7 <= ev["hour"] < 20)
    out["F7"] = int(ev["type"] in MAJOR)
    return out


# ------------------------------------------------------------------------------------------------ controls
def vol_terciles(b: pd.DataFrame) -> pd.Series:
    """As-of tercile (0, 1, 2) of the 1-hour ATR(14) of mid, ranked against the previous 480 hourly values (20 trading
    days); shifted so the value at hour H is the one known at H (the last COMPLETED hour)."""
    hb = b.resample("1h").agg({"h": "max", "l": "min", "c": "last"}).dropna()
    pc = hb["c"].shift(1)
    tr = np.maximum.reduce([hb["h"] - hb["l"], (hb["h"] - pc).abs(), (hb["l"] - pc).abs()])
    atr = pd.Series(tr, index=hb.index).rolling(14, min_periods=14).mean()
    pct = atr.rolling(481, min_periods=481).apply(lambda x: np.mean(x[:-1] < x[-1]), raw=True)
    terc = np.minimum(np.floor(3 * pct), 2)
    return terc.shift(1)


def control_candidates(mk: Market, b_terc: np.ndarray, t_ref_ms: int, tdate: int, week: int, tk: float,
                       span: int = 60) -> list[int]:
    """Control trigger times: 15-minute bar ends in the same ISO week, on other trading days, clock time within
    +-span minutes of the trade's trigger-equivalent time (fill - delay), in the same volatility tercile."""
    t_ref = pd.Timestamp(t_ref_ms, unit="ms", tz="UTC")
    tod = t_ref.hour * 60 + t_ref.minute
    dm = np.abs(mk.b_tod - tod)
    dm = np.minimum(dm, 1440 - dm)
    m = (mk.b_week == week) & (mk.b_tdate != tdate) & (dm <= span)
    if not pd.isna(tk):
        m &= (b_terc == tk)
    return [int(x) for x in mk.b_end_ms[m]]


def control_value(mk: Market, cands: list, d: int, S_mult: float, mode: str, delay: int = DELAY) -> dict | None:
    """Mean over every candidate (deterministic): same direction, stop distance, targets, delay and executable fills."""
    if len(cands) < 5:
        return None
    wins, rs = {T: [] for T in TPS}, {T: [] for T in TPS}
    for c in cands:
        b_i = int(np.searchsorted(mk.t, c // 1000)) - 1
        s = (mk.arr["mc"][max(b_i, 0)]) / REF
        f = first_tick_fill(mk, c + delay * 1000, d, mode, s)
        if f is None:
            continue
        t_f, px = f
        sl = px - d * S_mult * s
        ex = race(mk, d, t_f, px, sl, tuple(px + d * T * s for T in TPS), mode, s)
        for T, e in zip(TPS, ex):
            if e[0] != "TIMEOUT":
                wins[T].append(1.0 if e[0] == "WIN" else 0.0)
            rs[T].append(r_of(mk, d, px, sl, e, t_f, s, mode))
    return {T: {"tp_first": float(np.mean(wins[T])) if wins[T] else None, "r": float(np.mean(rs[T])) if rs[T] else None,
                "n": len(rs[T])} for T in TPS}


# ------------------------------------------------------------------------------------------------ trades of one partition
# (quote mode, delay s, stop rule): the primary cell first; 'usd' = the fixed-dollar descriptive table (s = 1)
COMBOS = (("today", DELAY, "struct"), ("today", DELAY, "fixed"), ("today", DELAY, "usd"), ("era", DELAY, "struct"),
          ("zero", DELAY, "struct"), ("today", 0, "struct"), ("today", 180, "struct"))


_POOL: dict = {}


def _trades_chunk(idx: list) -> list:
    a = _POOL
    return _trade_rows(a["mk"], a["events"], a["years"], a["with_controls"], a["combos"], a["entries"], a["b"], idx)


def trades(mk: Market, events: list, years: tuple, with_controls: bool = True, combos=COMBOS, entries=ENTRIES,
           b: pd.DataFrame | None = None, workers: int = 1) -> pd.DataFrame:
    """One row per (event, entry, quote mode, delay, stop rule, target). Missed and not-taken signals are rows too
    (r_sig = 0). Clusters: 'day' = the New York trading day of the fill (of the event when there is no fill).
    workers > 1 splits the events over processes (fork); the rows are identical and in the same order either way."""
    idx = [k for k, ev in enumerate(events) if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]]
    if workers <= 1 or len(idx) < 2 * workers:
        rows = _trade_rows(mk, events, years, with_controls, combos, entries, b, idx)
    else:
        import multiprocessing as mp
        _POOL.update(mk=mk, events=events, years=years, with_controls=with_controls, combos=combos, entries=entries, b=b)
        chunks = [idx[i::workers * 8] for i in range(workers * 8)]
        with mp.get_context("fork").Pool(workers) as pool:
            parts = pool.map(_trades_chunk, chunks)
        _POOL.clear()
        rows = sorted((r for p in parts for r in p), key=lambda r: r["_order"])
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop(columns="_order")
    for c in ("ctrl_win", "ctrl_r", "ctrl_n", "outcome", "win", "r", "r2", "mfe", "mae", "minutes_held", "improve", "S"):
        if len(df) and c not in df:
            df[c] = np.nan
    return df


def _trade_rows(mk: Market, events: list, years: tuple, with_controls: bool, combos, entries, b, idx: list) -> list:
    b = mk.b15 if b is None else b
    terc = vol_terciles(mk.b15) if with_controls else None
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy() if with_controls else None
    rows = []
    for k in idx:
        ev = events[k]
        fe = features(mk, ev, b)
        t0 = bar_end_ms(ev)
        imm = {}
        for entry in entries:
            d = direction(ev, entry)
            fills = {}
            for mode, delay, rule in combos:
                sc = 1.0 if rule == "usd" else ev["s"]
                if (mode, delay, sc) not in fills:
                    fills[(mode, delay, sc)] = entry_fill(mk, ev, entry, mode, delay, b, sc)
                if (d, mode, delay, sc) not in imm:
                    imm[(d, mode, delay, sc)] = first_tick_fill(mk, t0 + delay * 1000, d, mode, sc)
                f, im = fills[(mode, delay, sc)], imm[(d, mode, delay, sc)]
                base = {"ev": k, "entry": entry, "mode": mode, "delay": delay, "rule": rule, "type": ev["type"],
                        "side": ev["side"], "d": d, "hour": ev["hour"], "year": ev["t_bar"].year, "s": ev["s"],
                        "F1": fe["F1"], "F2": fe["F2"], "F3": fe["F3"], "F4": fe["F4"], "trend": fe["trend"],
                        "F5": int(fe["trend"] == d), "F6": fe["F6"], "F7": fe["F7"]}
                if f is None:
                    for T in TPS:
                        rows.append({**base, "T": T, "filled": False, "taken": False, "r_sig": 0.0, "day": ev["tdate"],
                                     "_order": (k, len(rows))})
                    continue
                _, trig, t_f, px = f
                day = tdate_of_ms(t_f)
                sl, taken = stop_for(ev, entry, d, px, rule, sc)
                if not taken:
                    for T in TPS:
                        rows.append({**base, "T": T, "filled": True, "taken": False, "r_sig": 0.0, "day": day,
                                     "S": d * (px - sl) / sc, "_order": (k, len(rows))})
                    continue
                ex = race(mk, d, t_f, px, sl, tuple(px + d * T * sc for T in TPS), mode, sc)
                S_mult = abs(px - sl) / sc
                ctrl, ctrl_status = None, "not computed"
                if with_controls and (mode, delay, rule) == COMBOS[0]:
                    j = max(int(np.searchsorted(mk.b_end_ms, t_f, side="right")) - 1, 0)
                    wk, tdf = int(mk.b_week[j]), int(mk.b_tdate[j])
                    tk = terc.asof(pd.Timestamp(t_f // 1000, unit="s", tz="UTC"))     # ticks carry milliseconds
                    t_ref = t_f - delay * 1000
                    cands = control_candidates(mk, b_terc, t_ref, tdf, wk, tk)
                    ctrl_status = "+-60"
                    if len(cands) < 5:
                        cands = control_candidates(mk, b_terc, t_ref, tdf, wk, tk, span=120)
                        ctrl_status = "+-120"
                    ctrl = control_value(mk, cands, d, S_mult, mode)
                    if ctrl is None:
                        ctrl_status = "excluded (<5 candidates)"
                for T, e in zip(TPS, ex):
                    r = r_of(mk, d, px, sl, e, t_f, sc, mode)
                    row = {**base, "T": T, "filled": True, "taken": True, "day": day, "S": S_mult, "outcome": e[0],
                           "win": (1.0 if e[0] == "WIN" else 0.0) if e[0] != "TIMEOUT" else np.nan,
                           "r": r, "r2": r_of(mk, d, px, sl, e, t_f, sc, mode, legs=2), "r_sig": r,
                           "mfe": e[3] / sc, "mae": e[4] / sc, "minutes_held": (e[1] - t_f) / 60000.0,
                           "wait_s": (t_f - t0) / 1000.0,
                           "improve": (-d * (px - im[1]) / sc) if im is not None else np.nan,
                           "ctrl_status": ctrl_status, "_order": (k, len(rows))}
                    if ctrl is not None:
                        row["ctrl_win"], row["ctrl_r"], row["ctrl_n"] = ctrl[T]["tp_first"], ctrl[T]["r"], ctrl[T]["n"]
                    rows.append(row)
    return rows


# ------------------------------------------------------------------------------------------------ statistics
RULES = [("none", None)] + [(f, q) for f in ("F1", "F2", "F3", "F4") for q in ("top", "bottom")] + \
        [("F5", 1), ("F5", 0), ("F6", 1), ("F6", 0), ("F7", 1), ("F7", 0)]


def rule_mask(df: pd.DataFrame, rule: tuple, cuts: dict) -> np.ndarray:
    f, q = rule
    if f == "none":
        return np.ones(len(df), bool)
    if f in ("F5", "F6", "F7"):
        return (df[f].to_numpy() == q)
    lo, hi = cuts[f]
    x = df[f].to_numpy(float)
    return (x >= hi) if q == "top" else (x <= lo)


def signals(df: pd.DataFrame, entry: str, T: float, combo: tuple = COMBOS[0]) -> pd.DataFrame:
    mode, delay, rule = combo
    if not len(df):
        return pd.DataFrame(columns=["entry", "T", "mode", "delay", "rule", "taken", "day", "ev", "r_sig"])
    return df[(df["entry"] == entry) & (df["T"] == T) & (df["mode"] == mode) & (df["delay"] == delay)
              & (df["rule"] == rule)]


def primary(df: pd.DataFrame, entry: str, T: float) -> pd.DataFrame:
    """Taken trades of the primary cell: today's cost, 60 s delay, structural stop; in a fixed order (day, event) so
    every statistic is identical whatever order the rows arrived in."""
    g = signals(df, entry, T)
    return g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort")


def _boot_draws(y, cl, seed: int = SEED):
    """The day-cluster bootstrap distribution of a mean (the same resampling as qpee_stats.boot)."""
    u, inv = np.unique(cl, return_inverse=True)
    G = len(u)
    s_ = np.bincount(inv, weights=y, minlength=G)
    c_ = np.bincount(inv, minlength=G).astype(float)
    bi = Q.H.seeded_rng(seed).integers(0, G, (Q.BOOT, G))
    return s_[bi].sum(1) / np.maximum(c_[bi].sum(1), 1)


def cell_stats(g: pd.DataFrame, full: bool = True) -> dict:
    """Statistics of the taken trades of one cell. Fewer than 30 decided = INSUFFICIENT."""
    if not len(g):
        return {"n": 0, "decided": 0, "status": "INSUFFICIENT"}
    w = g["win"].to_numpy(float)
    dec = ~np.isnan(w)
    day = g["day"].to_numpy()
    nd, k = int(dec.sum()), int(np.nansum(w))
    out = {"n": int(len(g)), "decided": nd, "timeouts": int((~dec).sum()), "days": int(g["day"].nunique()),
           "status": "INSUFFICIENT" if nd < MIN_DECIDED else "OK",
           "tp_first": k / nd if nd else None, "wilson95": Q.wilson(k, nd) if nd else None,
           "net_r": Q.boot(g["r"].to_numpy(float), day, seed=SEED)}
    def col(c):
        return g[c].to_numpy(float) if c in g else np.full(len(g), np.nan)

    if full:
        out.update({"tp_first_boot": Q.boot(w[dec], day[dec], seed=SEED) if nd else None,
                    "icc_win": Q.icc(w[dec], day[dec]) if nd > 1 else None,
                    "net_r_two_sides_mean": float(g["r2"].mean()),
                    "ambiguous": int((g["outcome"] == "AMBIGUOUS").sum()) if "outcome" in g else None,
                    "stop_s": Q.quant(col("S")), "mfe_s": Q.quant(col("mfe")), "mae_s": Q.quant(col("mae")),
                    "minutes_to_target": Q.quant(col("minutes_held")[w == 1]),
                    "minutes_to_stop": Q.quant(col("minutes_held")[w == 0]),
                    "entry_vs_immediate_s": Q.quant(col("improve"), (10, 25, 50, 75, 90))})
    if "ctrl_win" in g:
        ok = dec & g["ctrl_win"].notna().to_numpy()
        out["control_excluded"] = int((g["ctrl_status"] == "excluded (<5 candidates)").sum()) if "ctrl_status" in g else None
        if ok.any():
            lift = w[ok] - g["ctrl_win"].to_numpy(float)[ok]
            bt = Q.boot(lift, day[ok], seed=SEED)
            bt["p_one_sided"] = float(max(np.mean(_boot_draws(lift, day[ok]) <= 0), 1 / Q.BOOT))
            out["lift"] = bt
            out["control_tp_first"] = float(g["ctrl_win"].to_numpy(float)[ok].mean())
            out["control_net_r_mean"] = float(np.nanmean(g["ctrl_r"].to_numpy(float)[ok]))
    return out


def identity(df: pd.DataFrame, entry: str, T: float) -> dict:
    """B37 identity against R1 on the same events (primary cell, per signal, missed / not taken = 0):
    mean(RX - R1) = fill_rate x mean(RX - R1 | X taken) + (1 - fill_rate) x mean(-R1 | X not taken)."""
    x = signals(df, entry, T).set_index("ev")
    a = signals(df, "R1", T).set_index("ev")
    j = x[["r_sig", "taken", "day"]].join(a[["r_sig"]], rsuffix="_r1", how="inner")
    if not len(j):
        return {"n": 0}
    tk = j["taken"].to_numpy(bool)
    rx, ra, day = j["r_sig"].to_numpy(float), j["r_sig_r1"].to_numpy(float), j["day"].to_numpy()
    fr = float(tk.mean())
    price = fr * float(np.mean((rx - ra)[tk])) if tk.any() else 0.0
    abst = (1 - fr) * float(np.mean(-ra[~tk])) if (~tk).any() else 0.0
    return {"signals": int(len(j)), "fill_rate": fr, "per_signal_diff": Q.boot(rx - ra, day, seed=SEED),
            "price_and_timing_term": price, "abstention_term": abst,
            "price_and_timing_boot": Q.boot(np.where(tk, rx - ra, 0.0), day, seed=SEED),
            "abstention_boot": Q.boot(np.where(tk, 0.0, -ra), day, seed=SEED),
            "sum_check": price + abst - float(np.mean(rx - ra))}


def session(hour: int) -> str:
    return "asia" if (hour >= 22 or hour < 7) else "london" if hour < 12 else "new_york" if hour < 20 else "late"


def events_table(events: list, years: tuple) -> dict:
    e = pd.DataFrame([x for x in events if years[0] <= x["t_bar"].year <= years[1]])
    if not len(e):
        return {"events": 0}
    e["session"] = [session(h) for h in e["hour"]]
    kept = e[~e["excluded"]]
    return {"events": int(len(e)), "excluded": int(e["excluded"].sum()),
            "excluded_by_reason": e.loc[e["excluded"], "excl_reason"].value_counts().to_dict(),
            "kept": int(len(kept)), "kept_by_type": kept["type"].value_counts().to_dict(),
            "kept_by_session": kept["session"].value_counts().to_dict(),
            "kept_by_side": {("buy_side" if k == 1 else "sell_side"): int(v) for k, v in kept["side"].value_counts().items()},
            "kept_by_year": kept["t_bar"].dt.year.value_counts().sort_index().to_dict(),
            "multi_level_events": int((kept["all_types"].map(len) > 1).sum())}


def summary_tables(df: pd.DataFrame, events: list, years: tuple, by: bool = True) -> dict:
    out = {"events": events_table(events, years), "cells": {}, "by": {}, "identity": {}}
    if not len(df):
        return out
    for (entry, T, mode, delay, rule), g in df.groupby(["entry", "T", "mode", "delay", "rule"]):
        taken = g[g["taken"] == True]
        out["cells"][f"{entry}|{T:g}|{mode}|{delay}|{rule}"] = {
            "signals": int(len(g)), "filled": int(g["filled"].sum()), "missed": int((~g["filled"].astype(bool)).sum()),
            "not_taken_stop_over_30s": int((g["filled"].astype(bool) & ~g["taken"].astype(bool)).sum()),
            "taken": int(len(taken)), "fill_rate": float(g["filled"].mean()),
            "net_r_per_signal": Q.boot(g["r_sig"].to_numpy(float), g["day"].to_numpy(), seed=SEED),
            **cell_stats(taken, full=(mode, delay, rule) == COMBOS[0] or rule == "usd")}
    if by:
        for entry in ENTRIES:
            for T in TPS:
                g = primary(df, entry, T)
                if not len(g):
                    continue
                g = g.assign(session=[session(h) for h in g["hour"]])
                for col in ("type", "session", "side"):
                    out["by"][f"{entry}|{T:g}|{col}"] = {str(k): cell_stats(x, full=False) for k, x in g.groupby(col)}
        for entry in ("R2", "R3"):
            for T in TPS:
                out["identity"][f"{entry}|{T:g}"] = identity(df, entry, T)
    return out


# ------------------------------------------------------------------------------------------------ the search and verdicts
def select(dev: pd.DataFrame) -> dict:
    """The only search (development): 15 rules per (entry, target); the highest development lower 95% bound of net R
    per trade among rules with >= 300 trades; ties go to the earlier (simpler) rule. Cuts frozen from development."""
    out = {"rules": {}, "chosen": {}, "cuts": {}}
    for entry in ENTRIES:
        base = primary(dev, entry, TPS[0])
        cuts = {f: [float(np.nanpercentile(base[f], 100 / 3)), float(np.nanpercentile(base[f], 200 / 3))]
                for f in ("F1", "F2", "F3", "F4")} if len(base) else {}
        out["cuts"][entry] = cuts
        for T in TPS:
            g = primary(dev, entry, T)
            best = None
            for rule in RULES:
                key = f"{entry}|{T:g}|{rule[0]}:{rule[1]}"
                if not cuts and rule[0] != "none":
                    out["rules"][key] = {"n": 0, "decided": 0, "status": "INSUFFICIENT"}
                    continue
                sub = g[rule_mask(g, rule, cuts)] if len(g) else g
                st = cell_stats(sub, full=False)
                out["rules"][key] = st
                lo = ((st.get("net_r") or {}).get("ci95") or [None])[0]
                if st.get("n", 0) >= MIN_DEV_TRADES and lo is not None and (best is None or lo > best[1]):
                    best = (rule, lo)
            out["chosen"][f"{entry}|{T:g}"] = None if best is None else {"rule": list(best[0]), "dev_lower_net_r": best[1]}
    return out


def verdicts(df: pd.DataFrame, sel: dict, sealed: bool = False, passed: set | None = None) -> dict:
    """Validation: every carried candidate; sealed: only those that passed validation (`passed`). PASS = lift > 0 with
    Holm one-sided p < 0.05 over the family AND the day-cluster lower 95% bound of net R per trade > 0. Fewer than 30
    decided = INSUFFICIENT; sealed with fewer than 600 decided = UNDERPOWERED (not a pass)."""
    res, ps, keys = {}, [], []
    for key, ch in sel["chosen"].items():
        if ch is None or (passed is not None and key not in passed):
            continue
        entry, T = key.split("|")
        g = primary(df, entry, float(T))
        g = g[rule_mask(g, tuple(ch["rule"]), sel["cuts"][entry])] if len(g) else g
        st = cell_stats(g)
        res[key] = {"rule": ch["rule"], **st}
        ps.append((st.get("lift") or {}).get("p_one_sided"))
        keys.append(key)
    adj = Q.holm(ps)
    for key, p in zip(keys, adj):
        st = res[key]
        lo = ((st.get("net_r") or {}).get("ci95") or [None])[0]
        ok = (p is not None and p < 0.05 and ((st.get("lift") or {}).get("mean") or 0) > 0
              and lo is not None and lo > 0)
        if st.get("decided", 0) < MIN_DECIDED:
            st["verdict"] = "INSUFFICIENT"
        elif sealed and st.get("decided", 0) < MIN_SEALED:
            st["verdict"] = "UNDERPOWERED"
        else:
            st["verdict"] = "PASS" if ok else "FAIL"
        st["holm_p"] = p
    return res


def ninety(tables: dict, rules: dict | None, sealed: bool) -> dict:
    """The highest TP-first rate among the registered cells with >= 100 decided, with the number of cells scanned and
    the registration's fixed wording."""
    best, scanned = None, 0
    pool = [(k, v) for k, v in tables.get("cells", {}).items()] + [(k, v) for k, v in (rules or {}).items()]
    for k, v in pool:
        if (v.get("decided") or 0) < 100 or v.get("tp_first") is None:
            continue
        scanned += 1
        if best is None or v["tp_first"] > best["tp_first"]:
            best = {"cell": k, "tp_first": v["tp_first"], "decided": v["decided"], "wilson95": v.get("wilson95"),
                    "control_tp_first": v.get("control_tp_first"),
                    "stop_over_target": ((v.get("stop_s") or {}).get("p50") / float(k.split("|")[1]))
                    if v.get("stop_s") else None}
    sup = bool(sealed and best and best["wilson95"] and best["wilson95"][0] >= 0.90 and
               best.get("control_tp_first") is not None and best["wilson95"][0] > best["control_tp_first"])
    return {"best": best, "cells_scanned": scanned,
            "wording": "90% is supported" if sup else "90% is not supported by this data"}


# ------------------------------------------------------------------------------------------------ runs
def _years(name: str) -> tuple:
    return PARTS[name]


def _check_unlocked(name: str, validation_path: str | None) -> set | None:
    """The sealed lock. Returns the candidates that passed validation (the only ones the sealed run may test)."""
    if name != "sealed":
        return None
    if not validation_path or not os.path.exists(validation_path):
        raise SealedError("the sealed years are locked: no committed validation result")
    v = json.load(open(validation_path))
    passed = {k for k, x in v.get("verdicts", {}).items() if isinstance(x, dict) and x.get("verdict") == "PASS"}
    if not passed:
        raise SealedError("the sealed years are locked: no candidate passed validation")
    return passed


def load_years(name: str) -> list:
    a, b = _years(name)
    return list(range(max(a - 1, 2010), b + 1)) if a > 2010 else list(range(a, b + 1))   # one warm-up year for levels


def run_partition(cache: str, name: str, validation_path: str | None = None, with_controls: bool = True,
                  five_minute: bool = True, workers: int = 1) -> dict:
    passed = _check_unlocked(name, validation_path)
    a, b = _years(name)
    mk = load_market(cache, load_years(name))
    ev = detect_events(mk.b15)
    df = trades(mk, ev, (a, b), with_controls=with_controls, workers=workers)
    out = {"mk": mk, "events": ev, "df": df, "passed": passed}
    if five_minute:
        b5 = bars15(mk.m, "5min")
        ev5 = detect_events(b5, bar_min=5)
        out.update(events5=ev5, df5=trades(mk, ev5, (a, b), with_controls=False, combos=(COMBOS[0],), b=b5,
                                           workers=workers))
    return out


def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def input_hash(cache: str, years) -> str:
    h = hashlib.sha256()
    for y in years:
        with open(os.path.join(cache, "min", f"{y}.npz"), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def trial_lines(res: dict, path: str) -> int:
    """Append the registered trial lines: development = one per rule (120); validation / sealed = one per candidate."""
    from . import harness as H
    base = {"registration": REG, "run": "r1", "partition": res["partition"], "code_sha256": res["code_sha256"],
            "input_sha256": res["input_sha256"]}
    n = 0
    if res["partition"] == "development":
        chosen = {k: f"{v['rule'][0]}:{v['rule'][1]}" for k, v in res["selection"]["chosen"].items() if v}
        for key, st in res["selection"]["rules"].items():
            entry, T, rule = key.split("|")
            nr = st.get("net_r") or {}
            H.log_trial(path, {**base, "kind": "development rule", "unit": key, "n": st.get("n"),
                               "decided": st.get("decided"), "tp_first": st.get("tp_first"),
                               "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                               "lift_mean": (st.get("lift") or {}).get("mean"),
                               "lift_p_one_sided": (st.get("lift") or {}).get("p_one_sided"),
                               "chosen": chosen.get(f"{entry}|{T}") == rule})
            n += 1
    else:
        for key, st in res["verdicts"].items():
            nr = st.get("net_r") or {}
            H.log_trial(path, {**base, "kind": "candidate", "unit": key, "rule": st.get("rule"), "n": st.get("n"),
                               "decided": st.get("decided"), "tp_first": st.get("tp_first"),
                               "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                               "lift_mean": (st.get("lift") or {}).get("mean"), "holm_p": st.get("holm_p"),
                               "verdict": st.get("verdict")})
            n += 1
    return n


def run(cmd: str, cache: str, selection: str | None = None, validation: str | None = None, workers: int = 1) -> dict:
    name = {"develop": "development", "validate": "validation", "sealed": "sealed"}[cmd]
    if name == "validation" and not selection:
        raise SystemExit("validation needs the committed selection file")
    sel = json.load(open(selection))["selection"] if name != "development" else None
    r = run_partition(cache, name, validation, workers=workers)
    years = _years(name)
    res = {"registration": REG, "partition": name, "years": list(years), "code_sha256": code_hash(),
           "input_sha256": input_hash(cache, load_years(name)), "selection_file": selection,
           "tables": summary_tables(r["df"], r["events"], years),
           "tables_5m": summary_tables(r.get("df5", pd.DataFrame()), r.get("events5", []), years, by=False)}
    if name == "development":
        res["selection"] = select(r["df"])
        res["ninety"] = ninety(res["tables"], res["selection"]["rules"], sealed=False)
    else:
        res["verdicts"] = verdicts(r["df"], sel, sealed=name == "sealed", passed=r["passed"])
        res["ninety"] = ninety(res["tables"], None, sealed=name == "sealed")
        if not any(v.get("verdict") == "PASS" for v in res["verdicts"].values()):
            res["verdict"] = "NO SWEEP EDGE FOUND ON UNSEEN DATA"
        else:
            res["verdict"] = "CANDIDATE" if name == "sealed" else "VALIDATION PASS (sealed test next)"
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("integrity", "gate", "develop", "validate", "sealed"))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--selection")
    ap.add_argument("--validation")
    ap.add_argument("--trials", help="append the registered trial lines to this file (research/trials.jsonl)")
    ap.add_argument("--reference", help="integrity only: an independent daily close file (date, close) for the check")
    ap.add_argument("--workers", type=int, default=1, help="processes for the trade simulation (same rows either way)")
    a = ap.parse_args(argv)
    if a.cmd == "gate":                                    # --cache = the integrity file, --out = the gate file
        g = gate(json.load(open(a.cache)))
        with open(a.out, "w") as f:
            json.dump(g, f, indent=1, default=_json)
        print(json.dumps(g, default=_json))
        return 0 if g["pass"] else 3
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository (Dukascopy's terms: no redistribution)")
    res = integrity(a.cache, a.reference) if a.cmd == "integrity" else run(a.cmd, a.cache, a.selection, a.validation,
                                                                           a.workers)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=_json)
    if a.trials and a.cmd != "integrity":
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    print(a.out)
    return 0


def _json(o):
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)


# ------------------------------------------------------------------------------------------------ integrity (no outcome)
def _ny_summer(ts: pd.DatetimeIndex) -> np.ndarray:
    off = ts.tz_convert(NY).tz_localize(None) - ts.tz_localize(None)
    return np.asarray(off == pd.Timedelta(hours=-4), bool)


def integrity(cache: str, reference: str | None = None) -> dict:
    """Coverage, quote sanity, gaps and the daily break for every year; the DST / UTC check; optionally a comparison of
    daily closes with an independent reference file (date, close); event COUNTS for development and validation (no
    outcome). The sealed years: coverage and quote sanity only (their events are not formed until they are unlocked)."""
    st = D.status(cache)
    res = {"registration": REG, "code_sha256": code_hash(), "coverage": st, "months_over_5pct_missing": [],
           "quotes": {}, "spread_by_utc_hour": {}, "gaps": {}, "activity_by_utc_hour": {}, "dst_check": {},
           "reference_check": None, "event_counts": {}}
    hrs = D.trading_hours(D.START, D.END)
    have = pd.Series([os.path.exists(D.path_for(cache, ts)) for ts in hrs], index=hrs)
    by_m = have.groupby(hrs.strftime("%Y-%m")).agg(["sum", "count"])
    res["months_over_5pct_missing"] = [{"month": m, "missing_share": round(1 - r["sum"] / r["count"], 4)}
                                       for m, r in by_m.iterrows() if 1 - r["sum"] / r["count"] > 0.05]
    daily = []
    for y in range(2010, 2020):
        p = os.path.join(cache, "min", f"{y}.npz")
        if not os.path.exists(p):
            res["quotes"][y] = "minute file not built"
            continue
        z = np.load(p)
        if not len(z["t"]):
            res["quotes"][y] = "no minutes"
            continue
        t = pd.to_datetime(z["t"], unit="s", utc=True)
        sp, mc = z["ac"] - z["bc"], z["mc"]
        s_unit = mc / REF
        step = np.diff(z["t"])
        r = np.diff(np.log(mc))[step == 60]                                  # consecutive minutes only
        sd = float(r.std()) if len(r) else 0.0
        res["quotes"][y] = {"minutes": int(len(t)), "crossed": int((sp < 0).sum()), "zero_spread": int((sp == 0).sum()),
                            "spread_usd_p50": float(np.median(sp)), "spread_usd_p90": float(np.percentile(sp, 90)),
                            "spread_s_p50": float(np.median(sp / s_unit)), "spread_s_p90": float(np.percentile(sp / s_unit, 90)),
                            "moves_over_8sd": int((np.abs(r) > 8 * sd).sum()) if sd else 0,
                            "hours_never_fetched": int(len(z["missing"])),
                            "price_min": float(mc.min()), "price_max": float(mc.max())}
        hr = t.hour.to_numpy()
        res["spread_by_utc_hour"][y] = {int(h): [float(np.percentile(sp[hr == h], 50)), float(np.percentile(sp[hr == h], 90))]
                                        for h in range(24) if (hr == h).any()}
        big = np.where(step > 3600)[0]
        wk = [(t[i], int(step[i] // 60)) for i in big]
        weekend = [g for g in wk if g[0].dayofweek >= 4 and g[1] >= 24 * 60]
        other = sorted([g for g in wk if g not in weekend], key=lambda g: -g[1])
        res["gaps"][y] = {"over_60min": int(len(wk)), "weekend": int(len(weekend)), "other": int(len(other)),
                          "longest_other": [[g[0].isoformat(), g[1]] for g in other[:10]]}
        summer = _ny_summer(t)
        act = {}
        for lab, msk in (("ny_summer", summer), ("ny_winter", ~summer)):
            cnt = np.bincount(hr[msk], minlength=24).astype(float)
            ndays = max(len(np.unique(t[msk].normalize())), 1)
            act[lab] = [round(c / ndays, 1) for c in cnt]
            res["dst_check"].setdefault(lab, {})[str(y)] = int(np.argmin(cnt[[20, 21, 22, 23]]) + 20)
        res["activity_by_utc_hour"][y] = act
        td = trading_date(t)
        daily.append(pd.Series(mc, index=td).groupby(level=0).last())
    res["dst_check"]["expected"] = "least-active UTC hour of 20-23: 21 in New York summer time, 22 in winter (17:00 New York)"
    if reference and daily:
        ref = pd.read_csv(reference, parse_dates=[0]).iloc[:, :2]
        ref.columns = ["date", "close"]
        dates = pd.to_datetime(ref["date"], utc=True).dt.tz_localize(None).dt.normalize()
        ref_s = pd.Series(ref["close"].to_numpy(float),
                          index=((dates - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).to_numpy())
        dk = pd.concat(daily)
        j = pd.concat([dk.rename("duka"), ref_s.rename("ref")], axis=1, join="inner").dropna()
        rr = np.log(j).diff().dropna()
        lag = {L: float(rr["duka"].corr(rr["ref"].shift(L))) for L in (-1, 0, 1)}
        res["reference_check"] = {"days": int(len(j)), "median_abs_pct_diff": float((j["duka"] / j["ref"] - 1).abs().median() * 100),
                                  "p95_abs_pct_diff": float((j["duka"] / j["ref"] - 1).abs().quantile(.95) * 100),
                                  "return_corr_by_lag_days": lag, "best_lag_days": max(lag, key=lag.get)}
    for name in ("development", "validation"):
        a, b = PARTS[name]
        try:
            mk = load_market(cache, load_years(name))
        except FileNotFoundError:
            res["event_counts"][name] = "minute files not built"
            continue
        res["event_counts"][name] = events_table(detect_events(mk.b15), (a, b))
        res["event_counts"][name + "_5m"] = events_table(detect_events(bars15(mk.m, "5min"), bar_min=5), (a, b))
    return res


def gate(res: dict, years=range(2010, 2018)) -> dict:
    """The data gate between the integrity scan and the development run, fixed before any data is read:
    (1) coverage: at least 99% of the trading hours of each year cached (an empty hour file counts: the feed answered);
    (2) UTC / DST: the least-active hour of 20-23 UTC is 21 in New York summer time and 22 in winter in at least 7 of
        the 8 development / validation years (the 17:00 New York daily break);
    (3) independent daily closes (GC futures, Yahoo): daily returns line up best at lag 0 and the median absolute
        level difference is below 2% (futures carry a premium and settle at a different time).
    A check that could not run is NOT RUN and fails the gate."""
    out = {"checks": {}}
    by = (res.get("coverage") or {}).get("by_year") or {}
    cov = {int(y): (v["cached"] / v["of"] if v.get("of") else 0.0) for y, v in by.items()}
    out["checks"]["coverage"] = {"ok": all(cov.get(y, 0.0) >= 0.99 for y in years),
                                 "share_by_year": {y: round(cov.get(y, 0.0), 4) for y in years}}
    dst = res.get("dst_check") or {}
    su, wi = dst.get("ny_summer") or {}, dst.get("ny_winter") or {}
    yrs = [str(y) for y in years]
    hits = sum(1 for y in yrs if su.get(y) == 21 and wi.get(y) == 22)
    out["checks"]["utc_dst"] = {"ok": hits >= len(yrs) - 1, "years_matching": hits, "years": len(yrs)}
    ref = res.get("reference_check")
    out["checks"]["reference"] = ({"ok": False, "status": "NOT RUN"} if not ref else
                                  {"ok": ref["best_lag_days"] == 0 and ref["median_abs_pct_diff"] < 2.0, **ref})
    out["pass"] = all(v["ok"] for v in out["checks"].values())
    return out


if __name__ == "__main__":
    sys.exit(main())
