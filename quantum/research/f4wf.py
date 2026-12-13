"""F4-WF (research/registrations/F4-WF.json, committed before this code): the four winning trades of 11 Dec 2026 as
entry qualification rules, walk-forward on Twelve Data 5m 2020-03 .. 2026-09, matched random entries, FundedNext costs.

RESEARCH ONLY: never imported by production. Every condition uses bars closed by the trigger; outcomes are read only by
`race`, from the entry bar on. Nothing is tuned after the run.
  python -m quantum.research.f4wf --rd <research-data checkout> --store <market-data checkout>
                                  --out research/results/f4wf_2026-12-13.json [--trials research/trials.jsonl]

Setups (registration "setups"):
  S1 breakout continuation   LB1 / NR1 breakout event, trigger = the 15m close (reference trades 1 and 3)
  S2 sweep reversal          LB1 / NR1 sweep event, reversal direction, trigger = the 15m close (trades 2 and 4)
  S3 breakout and retest     after S1: 5m retest within $1 of the level, then a 5m close beyond level +/- $1
  S4 sweep + structure shift after S2: the first 5m close beyond the latest confirmed 5m fractal, before a new extreme
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math

import numpy as np
import pandas as pd

from .. import news_calendar as NC
from . import b33
from . import qpee_formulas as F
from . import qpee_lb1 as L
from . import qpee_nr1 as N
from . import qpee_sw1 as S
from .b8_news import DATES as B8_DATES
from .b8_news import release_utc
from .harness import seeded_rng

REG = "F4-WF"
SEED = 20261213
END = pd.Timestamp("2026-12-11 22:00", tz="UTC")
WF_START = pd.Timestamp("2022-03-16", tz="UTC")
WF_END = pd.Timestamp("2026-09-15", tz="UTC")
FINAL_TRAIN = (pd.Timestamp("2024-09-15", tz="UTC"), WF_END)
FORENSIC = (WF_END, END)
STOP = 13.0
TPS = (10.0, 15.0, 20.0)
HORIZON = 288
WAIT5 = 24                      # 5m bars (2 h) for the S3 / S4 trigger
DELAY = 5                       # primary entry: the first 5m open at least 5 minutes after the trigger
COMM = 0.000016
ENTRY_SLIP, STOP_SLIP = 0.20, 0.07
SWAP = {1: -1.07, -1: -0.47}
RISK = 650.0
WARMUP_DAYS = 30
MIN_TRAIN = 30
BOOT_SEL, BOOT = 1000, 10000
FP_COMM_OZ = 2 * 5.0 / 100.0    # FundingPips $5 per lot per side (UNVERIFIED), per oz round trip
THR = {"room": 20.0, "disp": 1.0, "ext": 1.5, "pd": 0.20}
COND = {"break": ("h1", "h4", "room", "disp", "struct", "session"),
        "sweep": ("h1", "h4", "room", "ext", "struct_against", "pd")}
SETUPS = {"S1": "break", "S2": "sweep", "S3": "break", "S4": "sweep"}
NS_MIN = 60 * 10**9
REFERENCE = (("2026-12-10 23:30", -1, "S1"), ("2026-12-11 04:00", 1, "S2"),
             ("2026-12-11 07:45", 1, "S1"), ("2026-12-11 11:00", -1, "S2"))


# ------------------------------------------------------------------------------------------------ bars
def bars15(m5: pd.DataFrame) -> pd.DataFrame:
    """15m bars from the 5m bars, with the fields the registered detectors read (as the forensic tool's frame15)."""
    g = m5.resample("15min", label="left", closed="left")
    b = pd.DataFrame({"o": g["open"].first(), "h": g["high"].max(), "l": g["low"].min(),
                      "c": g["close"].last()}).dropna(subset=["c"])
    slots = m5["close"].resample("5min").count()
    roll = slots.rolling(12, min_periods=1).sum()
    b["trail_min"] = 5.0 * roll.reindex(b.index + pd.Timedelta(minutes=10)).fillna(0).to_numpy()
    b["tdate"] = S.trading_date(b.index)
    b = b[(b["tdate"].to_numpy() + 3) % 7 < 5].copy()
    iso = pd.to_datetime(b["tdate"], unit="D").dt.isocalendar()
    b["week"] = (iso["year"] * 100 + iso["week"]).to_numpy()
    b["hour"] = b.index.hour
    ny = pd.to_datetime(b["tdate"], unit="D") - pd.Timedelta(hours=7)
    st = ny.dt.tz_localize("America/New_York", nonexistent="shift_forward", ambiguous=False).dt.tz_convert("UTC")
    b["min_into_day"] = ((b.index - pd.DatetimeIndex(st)) / pd.Timedelta(minutes=1)).to_numpy()
    b["first_of_week"] = np.r_[True, b["week"].to_numpy()[1:] != b["week"].to_numpy()[:-1]]
    return b


class M5:
    def __init__(self, m5: pd.DataFrame):
        self.t = m5.index
        self.tn = m5.index.as_unit("ns").asi8
        self.o, self.h, self.l, self.c = (m5[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        n = len(m5)
        ph, pl = S.pivots(self.h, self.l, 2)
        jh, jl = np.nonzero(ph)[0], np.nonzero(pl)[0]
        jh, jl = jh[jh + 2 < n], jl[jl + 2 < n]
        self.ph_conf, self.ph_val = self.tn[jh + 2] + 5 * NS_MIN, self.h[jh]       # known at the close of bar j + 2
        self.pl_conf, self.pl_val = self.tn[jl + 2] + 5 * NS_MIN, self.l[jl]


def _ema(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def arrays(b: pd.DataFrame) -> dict:
    """Causal arrays on the 15m index: each value uses bars up to and including that bar."""
    o, h, l, c = (b[k].to_numpy(float) for k in ("o", "h", "l", "c"))
    n = len(b)
    td = b["tdate"].to_numpy()
    hr = b["hour"].to_numpy()
    A = {"tn": b.index.as_unit("ns").asi8, "o": o, "h": h, "l": l, "c": c, "td": td, "hour": hr}
    A["atr"] = N.atr15(b)
    A["atr_med"] = pd.Series(A["atr"]).rolling(1920, min_periods=400).median().to_numpy()
    s = pd.DataFrame({"td": td, "h": h, "l": l})
    A["dhi_prev"] = s.groupby("td")["h"].transform(lambda x: x.cummax().shift(1)).to_numpy()
    A["dlo_prev"] = s.groupby("td")["l"].transform(lambda x: x.cummin().shift(1)).to_numpy()
    A["dhi_now"] = s.groupby("td")["h"].cummax().to_numpy()
    A["dlo_now"] = s.groupby("td")["l"].cummin().to_numpy()
    rng = s.groupby("td").agg(h=("h", "max"), l=("l", "min"))
    A["pdh"] = pd.Series(td).map(rng["h"].shift(1)).to_numpy(float)
    A["pdl"] = pd.Series(td).map(rng["l"].shift(1)).to_numpy(float)
    wk = b["week"].to_numpy()
    wr = s.assign(wk=wk).groupby("wk").agg(h=("h", "max"), l=("l", "min"))
    A["pwh"] = pd.Series(wk).map(wr["h"].shift(1)).to_numpy(float)
    A["pwl"] = pd.Series(wk).map(wr["l"].shift(1)).to_numpy(float)
    asia = (hr >= 22) | (hr < 7)
    lon = (hr >= 7) & (hr < 12)
    for key, m in (("asia", asia), ("lon", lon)):
        A[key + "_h"] = pd.Series(np.where(m, h, np.nan)).groupby(td).cummax().to_numpy()
        A[key + "_l"] = pd.Series(np.where(m, l, np.nan)).groupby(td).cummin().to_numpy()
    A["asia_done"] = (hr >= 7) & (hr < 22)
    A["lon_done"] = (hr >= 12) & (hr < 22)
    for key, rule, mins in (("h1", "1h", 60), ("h4", "4h", 240)):
        cl = b["c"].groupby(b.index.floor(rule)).last()
        A[key + "_end"] = (cl.index + pd.Timedelta(minutes=mins)).as_unit("ns").asi8
        A[key + "_e20"], A[key + "_e50"] = _ema(cl.to_numpy(), 20), _ema(cl.to_numpy(), 50)
    sw = L.swing_levels(L.hour_bars(b))
    A["sw_ms"] = np.array([x[0] for x in sw], dtype=np.int64)
    A["sw_val"] = np.array([x[2] for x in sw], dtype=float)
    ph, pl = S.pivots(h, l, 2)
    state, sh, sl = 0, None, None
    struct = np.zeros(n, int)
    for i in range(n):
        j = i - 3                                      # a 15m pivot at j is confirmed at j + 2, used from j + 3
        if j >= 0:
            if ph[j]:
                sh = h[j]
            if pl[j]:
                sl = l[j]
        if sh is not None and c[i] > sh:
            state, sh = 1, None
        elif sl is not None and c[i] < sl:
            state, sl = -1, None
        struct[i] = state
    A["struct"] = struct
    return A


def last_closed(A: dict, t_ns: int) -> int:
    """Index of the latest 15m bar that has closed by t_ns."""
    return int(np.searchsorted(A["tn"], t_ns - 15 * NS_MIN, side="right")) - 1


def raw_state(A: dict, i: int, e: int, d: int, p: float, t_ns: int) -> dict:
    """Condition inputs at a trigger at time t_ns, price p; i = last closed 15m bar, e = the event's 15m bar."""
    out = {}
    for key in ("h1", "h4"):
        k = int(np.searchsorted(A[key + "_end"], t_ns, side="right")) - 1
        out[key] = float(np.sign(A[key + "_e20"][k] - A[key + "_e50"][k]) * d) if k >= 50 else 0.0
        out[key + "_gap"] = float((A[key + "_e20"][k] - A[key + "_e50"][k]) * d) if k >= 0 else float("nan")
    cands = [A["pdh"][i], A["pdl"][i], A["pwh"][i], A["pwl"][i], A["dhi_prev"][i], A["dlo_prev"][i]]
    if A["asia_done"][i]:
        cands += [A["asia_h"][i], A["asia_l"][i]]
    if A["lon_done"][i]:
        cands += [A["lon_h"][i], A["lon_l"][i]]
    ms = t_ns // 10**6
    a, z = np.searchsorted(A["sw_ms"], ms - 7 * 86400000, side="left"), np.searchsorted(A["sw_ms"], ms, side="right")
    cv = np.r_[np.array(cands, float), A["sw_val"][a:z]]
    cv = cv[np.isfinite(cv)]
    out["n_levels"] = int(len(cv))
    ahead = cv[cv > p] - p if d == 1 else p - cv[cv < p]
    out["room"] = float(ahead.min()) if len(ahead) else float("inf")
    atr_e = A["atr"][e]
    out["disp"] = float(abs(A["c"][e] - A["o"][e]) / atr_e) if atr_e > 0 else float("nan")
    out["ext"] = float(-d * (A["c"][e] - A["c"][e - 16]) / atr_e) if (e >= 16 and atr_e > 0) else float("nan")
    out["struct"] = float(A["struct"][i] * d)
    lo, hi = A["dlo_now"][i], A["dhi_now"][i]
    out["pd"] = float(((p - lo) if d == 1 else (hi - p)) / (hi - lo)) if hi > lo else float("nan")
    out["hour"] = int(pd.Timestamp(t_ns, tz="UTC").hour)
    out["atr_rel"] = float(A["atr"][i] / A["atr_med"][i]) if A["atr_med"][i] > 0 else float("nan")
    return out


def flags(st: dict, kind: str, thr: dict = THR) -> dict:
    f = {"h1": st["h1"] > 0, "h4": st["h4"] > 0, "room": st["room"] >= thr["room"]}
    if kind == "break":
        f["disp"] = bool(st["disp"] >= thr["disp"])
        f["struct"] = st["struct"] > 0
        f["session"] = 7 <= st["hour"] < 20
    else:
        f["ext"] = bool(st["ext"] >= thr["ext"])
        f["struct_against"] = st["struct"] < 0
        f["pd"] = bool(st["pd"] <= thr["pd"])
    return f


# ------------------------------------------------------------------------------------------------ events and triggers
def events(b: pd.DataFrame, start: pd.Timestamp) -> list:
    ev = []
    for e, kind in L.detect(b):
        if e["t_bar"] >= start and not e["excluded"]:
            ev.append({"kind": kind, "type": e["type"], "i": e["i"], "t_bar": e["t_bar"], "level": e["level"],
                       "side": e["side"], "d": -e["side"] if kind == "sweep" else e["side"]})
    br, sw = N.detect(b)
    for lst, kind in ((br, "break"), (sw, "sweep")):
        for e in lst:
            if e["t_bar"] >= start and not e["excluded"] and e["type"] not in ("PDH", "PDL", "PWH", "PWL"):
                ev.append({"kind": kind, "type": e["type"], "i": e["i"], "t_bar": e["t_bar"], "level": e["level"],
                           "side": e["side"], "d": -e["side"] if kind == "sweep" else e["side"]})
    ev.sort(key=lambda r: (r["t_bar"], r["kind"]))
    seen, out = set(), []
    for r in ev:                                        # one entry per bar and direction (the forensic tool's rule)
        k = (r["t_bar"], r["d"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def trigger_retest(M: M5, t0_ns: int, L_: float, d: int):
    """S3: (trigger time ns, trigger price) or None."""
    j0 = int(np.searchsorted(M.tn, t0_ns))
    retest = False
    for j in range(j0, min(j0 + WAIT5, len(M.tn))):
        if M.tn[j] >= t0_ns + 120 * NS_MIN:
            break
        if not retest:
            retest = (M.l[j] <= L_ + 1.0) if d == 1 else (M.h[j] >= L_ - 1.0)
        if retest:
            if (M.c[j] < L_ - 2.0) if d == 1 else (M.c[j] > L_ + 2.0):
                return None
            if (M.c[j] >= L_ + 1.0) if d == 1 else (M.c[j] <= L_ - 1.0):
                return int(M.tn[j] + 5 * NS_MIN), float(M.c[j])
    return None


def trigger_mss(M: M5, t0_ns: int, extreme: float, d: int):
    """S4: (trigger time ns, trigger price) or None."""
    conf, val = (M.ph_conf, M.ph_val) if d == 1 else (M.pl_conf, M.pl_val)
    k = int(np.searchsorted(conf, t0_ns, side="right")) - 1
    if k < 0:
        return None
    ref = val[k]
    j0 = int(np.searchsorted(M.tn, t0_ns))
    for j in range(j0, min(j0 + WAIT5, len(M.tn))):
        if M.tn[j] >= t0_ns + 120 * NS_MIN:
            break
        if (M.l[j] < extreme) if d == 1 else (M.h[j] > extreme):
            return None
        if (M.c[j] > ref) if d == 1 else (M.c[j] < ref):
            return int(M.tn[j] + 5 * NS_MIN), float(M.c[j])
    return None


# ------------------------------------------------------------------------------------------------ race and costs
def race(M: M5, t_ns: int, d: int, delay: int = DELAY):
    """From the open of the first 5m bar at / after t + delay (within 10 min): per target code 1 win / 0 stop / -1 open,
    the bar index of the decision, MAE before each win, MFE before the stop, mark-to-market at the horizon."""
    want = t_ns + delay * NS_MIN
    i0 = int(np.searchsorted(M.tn, want))
    if i0 >= len(M.tn) or M.tn[i0] - want > 10 * NS_MIN:
        return None
    e = M.o[i0]
    hi, lo, cl = M.h[i0:i0 + HORIZON], M.l[i0:i0 + HORIZON], M.c[i0:i0 + HORIZON]
    fav = hi - e if d == 1 else e - lo
    adv = e - lo if d == 1 else hi - e
    st = adv >= STOP
    ks = int(np.argmax(st)) if st.any() else -1
    code, kk, mae = [], [], []
    for T in TPS:
        hit = fav >= T
        kt = int(np.argmax(hit)) if hit.any() else -1
        if kt >= 0 and (ks < 0 or kt < ks):
            code.append(1), kk.append(kt), mae.append(float(adv[:kt + 1].max()))
        elif ks >= 0:
            code.append(0), kk.append(ks), mae.append(float("nan"))
        else:
            code.append(-1), kk.append(len(hi) - 1), mae.append(float("nan"))
    mfe = float(fav[:ks].max()) if ks > 0 else (0.0 if ks == 0 else float(fav.max()))
    return {"i0": i0, "e": float(e), "code": code, "k": kk, "mae": mae, "mfe": mfe, "mtm": float(d * (cl[-1] - e))}


def _day_weights():
    """Cumulative rollover weights by trading-date integer (Wednesday x 3, weekend 0)."""
    days = np.arange(18000, 21500)
    dow = (days + 3) % 7
    w = np.where(dow == 2, 3, np.where(dow >= 5, 0, 1))
    return days[0], np.r_[0, np.cumsum(w)]


D0, CUMW = _day_weights()


def net_r(M: M5, rows: pd.DataFrame, ti: int, spread_mult: float = 1.0, entry_slip: float = ENTRY_SLIP,
          comm_oz: float | None = None) -> np.ndarray:
    """Net R per trade at target TPS[ti] after costs, at the $650 sizing."""
    e = rows["e"].to_numpy(float)
    d = rows["d"].to_numpy(int)
    code = rows[f"c{ti}"].to_numpy(int)
    T = TPS[ti]
    gross = np.where(code == 1, T, np.where(code == 0, -STOP, rows["mtm"].to_numpy(float)))
    hour = M.t[rows["i0"].to_numpy(int)].hour.to_numpy()
    spread = S.spread_today(hour) * e / S.REF * spread_mult
    comm = COMM * e if comm_oz is None else np.full(len(e), comm_oz)
    slip = entry_slip + np.where(code == 0, STOP_SLIP, 0.0)
    i_exit = np.minimum(rows["i0"].to_numpy(int) + rows[f"k{ti}"].to_numpy(int), len(M.tn) - 1)
    d0 = S.trading_date(M.t[rows["i0"].to_numpy(int)]) - D0
    d1 = S.trading_date(M.t[i_exit] + pd.Timedelta(minutes=5)) - D0
    nights = CUMW[np.clip(d1, 0, len(CUMW) - 1)] - CUMW[np.clip(d0, 0, len(CUMW) - 1)]
    swap = np.where(d == 1, SWAP[1], SWAP[-1]) * nights
    net = gross - spread - comm - slip + swap
    lots = np.array([F.lots(STOP, STOP_SLIP, c_) for c_ in comm])
    return 100.0 * lots * net / RISK


# ------------------------------------------------------------------------------------------------ build the trade tables
def build(m5: pd.DataFrame) -> dict:
    b = bars15(m5)
    M = M5(m5)
    A = arrays(b)
    days = np.unique(b["tdate"].to_numpy())
    start = pd.Timestamp(int(days[min(WARMUP_DAYS, len(days) - 1)]), unit="D", tz="UTC")
    ev = events(b, start)
    rows = []
    for r in ev:
        t0 = int(A["tn"][r["i"]] + 15 * NS_MIN)
        setups = [("S1", t0, float(A["c"][r["i"]]))] if r["kind"] == "break" else [("S2", t0, float(A["c"][r["i"]]))]
        if r["kind"] == "break":
            tr = trigger_retest(M, t0, r["level"], r["d"])
            if tr:
                setups.append(("S3",) + tr)
        else:
            ext = A["l"][r["i"]] if r["d"] == 1 else A["h"][r["i"]]
            tr = trigger_mss(M, t0, float(ext), r["d"])
            if tr:
                setups.append(("S4",) + tr)
        for s, t_ns, p in setups:
            i = last_closed(A, t_ns)
            st = raw_state(A, i, r["i"], r["d"], p, t_ns)
            rec = {"setup": s, "t_ns": t_ns, "t_bar": r["t_bar"], "d": r["d"], "type": r["type"],
                   "tdate": int(S.trading_date(pd.DatetimeIndex([pd.Timestamp(t_ns, tz="UTC")]))[0]), **st}
            for dl, tag in ((DELAY, ""), (0, "_d0"), (15, "_d15")):
                rc = race(M, t_ns, r["d"], dl)
                if rc is None:
                    if tag == "":
                        rec = None
                        break
                    continue
                rec.update({f"i0{tag}": rc["i0"], f"e{tag}": rc["e"], f"mtm{tag}": rc["mtm"]})
                for ti in range(3):
                    rec[f"c{ti}{tag}"], rec[f"k{ti}{tag}"] = rc["code"][ti], rc["k"][ti]
                if tag == "":
                    rec["mfe"] = rc["mfe"]
                    for ti in range(3):
                        rec[f"mae{ti}"] = rc["mae"][ti]
            if rec is not None:
                rows.append(rec)
    Tr = pd.DataFrame(rows)
    # random entries: every 15m close after warm-up, not excluded, both directions
    excl = S.exclusion(b)
    rnd = []
    for i in np.nonzero((b.index >= start) & (excl == ""))[0]:
        t_ns = int(A["tn"][i] + 15 * NS_MIN)
        for d in (1, -1):
            rc = race(M, t_ns, d)
            if rc is not None:
                rnd.append((t_ns, d, int(A["td"][i]), rc["i0"], rc["e"], rc["mtm"], *rc["code"], *rc["k"]))
    R = pd.DataFrame(rnd, columns=["t_ns", "d", "tdate", "i0", "e", "mtm", "c0", "c1", "c2", "k0", "k1", "k2"])
    for frame in (Tr, R):
        for ti in range(3):
            frame[f"r{ti}"] = net_r(M, frame, ti)
    for frame in (Tr, R):
        frame["t"] = pd.to_datetime(frame["t_ns"], utc=True)
        frame["month"] = (frame["t"].dt.year * 100 + frame["t"].dt.month).to_numpy()
    return {"b": b, "M": M, "A": A, "start": start, "events": len(ev), "T": Tr, "R": R}


# ------------------------------------------------------------------------------------------------ statistics
def day_boot(y: np.ndarray, day: np.ndarray, b: int, seed: int = SEED) -> np.ndarray:
    u, inv = np.unique(day, return_inverse=True)
    s = np.bincount(inv, weights=y, minlength=len(u))
    c = np.bincount(inv, minlength=len(u)).astype(float)
    pick = seeded_rng(seed).integers(0, len(u), (b, len(u)))
    return s[pick].sum(1) / c[pick].sum(1)


def block_ci(y: np.ndarray, day: np.ndarray, block: int = 3, b: int = BOOT, seed: int = SEED) -> list:
    u, inv = np.unique(day, return_inverse=True)
    blk = np.arange(len(u)) // block
    g = blk[inv]
    nb = int(blk.max()) + 1
    s = np.bincount(g, weights=y, minlength=nb)
    c = np.bincount(g, minlength=nb).astype(float)
    pick = seeded_rng(seed).integers(0, nb, (b, nb))
    bs = s[pick].sum(1) / c[pick].sum(1)
    return [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(100 * (mid - half), 1), round(100 * (mid + half), 1)]


def holm(p: list) -> list:
    m = len(p)
    adj, run = np.empty(m), 0.0
    for r, k in enumerate(np.argsort(p)):
        run = max(run, min(1.0, (m - r) * p[k]))
        adj[k] = run
    return adj.tolist()


def matched(Tr: pd.DataFrame, R: pd.DataFrame, ti: int) -> pd.DataFrame:
    """Each trade with the mean outcome of the random entries of its calendar month and direction (amendment 1: same-day
    matching conditions on the event's own day path and biases breakouts down and sweeps up on a random walk)."""
    dec = R[R[f"c{ti}"] >= 0]
    hit = dec.groupby(["month", "d"])[f"c{ti}"].mean().rename("rnd_hit")
    nr = R.groupby(["month", "d"])[f"r{ti}"].mean().rename("rnd_r")
    return Tr.join(hit, on=["month", "d"]).join(nr, on=["month", "d"])


def unit_stats(Tr: pd.DataFrame, R: pd.DataFrame, ti: int, seed: int = SEED) -> dict:
    if not len(Tr):
        return {"n": 0, "decided": 0}
    X = matched(Tr, R, ti)
    dec = X[X[f"c{ti}"] >= 0]
    k, n = int((dec[f"c{ti}"] == 1).sum()), int(len(dec))
    out = {"n": int(len(X)), "decided": n, "wins": k, "rate": round(100 * k / n, 1) if n else None,
           "wilson95": wilson(k, n), "days": int(X["tdate"].nunique())}
    r = X[f"r{ti}"].to_numpy(float)
    day = X["tdate"].to_numpy()
    if len(r) >= 2:
        bs = day_boot(r, day, BOOT, seed)
        out["net_r"] = round(float(r.mean()), 4)
        out["net_r_ci95_day"] = [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
        out["net_r_ci95_3day"] = block_ci(r, day, seed=seed)
        out["net_usd_per_trade"] = round(float(r.mean() * RISK), 1)
    m = dec.dropna(subset=["rnd_hit"])
    if len(m) >= 2:
        lift = (m[f"c{ti}"] - m["rnd_hit"]).to_numpy(float)
        bs = day_boot(lift, m["tdate"].to_numpy(), BOOT, seed)
        out["lift_pts"] = round(100 * float(lift.mean()), 1)
        out["lift_ci95"] = [round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]
        out["lift_p"] = round(float(min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))), 4)
        out["random_rate_matched"] = round(100 * float(m["rnd_hit"].mean()), 1)
    mr = X.dropna(subset=["rnd_r"])
    if len(mr) >= 2:
        lr = (mr[f"r{ti}"] - mr["rnd_r"]).to_numpy(float)
        bs = day_boot(lr, mr["tdate"].to_numpy(), BOOT, seed)
        out["net_r_lift"] = round(float(lr.mean()), 4)
        out["net_r_lift_ci95"] = [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
    # path, streak and drawdown (one position per trade, in time order)
    Xs = X.sort_values("t_ns")
    rs = Xs[f"r{ti}"].to_numpy(float)
    eq = np.cumsum(rs)
    out["max_drawdown_r"] = round(float((np.maximum.accumulate(np.r_[0.0, eq])[1:] - eq).max()), 2)
    cur = worst = 0
    for v in rs:
        cur = cur + 1 if v < 0 else 0
        worst = max(worst, cur)
    out["longest_losing_run"] = int(worst)
    wins = dec[dec[f"c{ti}"] == 1]
    if len(wins):
        out["median_minutes_to_target"] = float(np.median(5 * (wins[f"k{ti}"].to_numpy() + 1)))
        if f"mae{ti}" in wins:
            out["median_mae_before_target"] = round(float(np.nanmedian(wins[f"mae{ti}"])), 2)
    if "mfe" in X:
        losers = dec[dec[f"c{ti}"] == 0]
        if len(losers):
            out["median_mfe_of_losers"] = round(float(np.median(losers["mfe"])), 2)
    out["average_realised_r"] = round(float(rs.mean()), 4)
    return out


# ------------------------------------------------------------------------------------------------ walk-forward
def combos(kind: str) -> list:
    c = COND[kind]
    return [()] + [x for k in (1, 2, 3) for x in itertools.combinations(c, k)]


def flag_frame(Tr: pd.DataFrame, kind: str, thr: dict = THR) -> pd.DataFrame:
    return pd.DataFrame([flags(r, kind, thr) for r in Tr.to_dict("records")], index=Tr.index)


def mask_of(Fl: pd.DataFrame, combo: tuple) -> np.ndarray:
    m = np.ones(len(Fl), bool)
    for c in combo:
        m &= Fl[c].to_numpy(bool)
    return m


def select(Tr: pd.DataFrame, Fl: pd.DataFrame, kind: str, ti: int, seed: int = SEED):
    """The combination with the highest lower 95% bound of mean net R among those with >= MIN_TRAIN decided trades."""
    best = None
    for cb in combos(kind):
        m = mask_of(Fl, cb)
        sub = Tr[m]
        if int((sub[f"c{ti}"] >= 0).sum()) < MIN_TRAIN:
            continue
        lb = float(np.percentile(day_boot(sub[f"r{ti}"].to_numpy(float), sub["tdate"].to_numpy(), BOOT_SEL, seed), 2.5))
        if best is None or lb > best[1]:
            best = (cb, lb, int((sub[f"c{ti}"] >= 0).sum()), round(float(sub[f"r{ti}"].mean()), 4))
    return best


def folds() -> list:
    out = []
    for k in range(9):
        a = WF_START + pd.DateOffset(months=6 * k)
        z = min(WF_START + pd.DateOffset(months=6 * (k + 1)), WF_END)
        out.append({"k": k, "train": (a - pd.DateOffset(months=24), a), "test": (a, z)})
    return out


def walk_forward(B: dict) -> dict:
    Tr, R = B["T"], B["R"]
    out, oos = {}, {}
    for s, kind in SETUPS.items():
        Ts = Tr[Tr["setup"] == s]
        Fl = flag_frame(Ts, kind)
        for ti, T in enumerate(TPS):
            unit = f"{s}|+{int(T)}"
            log, strict, best = [], [], []
            for f in folds():
                tr = (Ts["t"] >= f["train"][0]) & (Ts["t"] < f["train"][1])
                te = (Ts["t"] >= f["test"][0]) & (Ts["t"] < f["test"][1])
                sel = select(Ts[tr.to_numpy()], Fl[tr.to_numpy()], kind, ti)
                rec = {"fold": f["k"], "train": [str(f["train"][0].date()), str(f["train"][1].date())],
                       "test": [str(f["test"][0].date()), str(f["test"][1].date())]}
                if sel is None:
                    rec.update({"selected": None, "reason": "no combination with 30 decided training trades"})
                else:
                    cb, lb, nd, mean = sel
                    m = te.to_numpy() & mask_of(Fl, cb)
                    rec.update({"selected": list(cb) or ["(none: raw setup)"], "train_lb95_net_r": round(lb, 4),
                                "train_decided": nd, "train_net_r": mean, "trades_strict": bool(lb > 0),
                                "test_trades": int(m.sum())})
                    best.append(Ts.index[m])
                    if lb > 0:
                        strict.append(Ts.index[m])
                log.append(rec)
            idx_s = np.concatenate(strict) if strict else np.array([], dtype=int)
            idx_b = np.concatenate(best) if best else np.array([], dtype=int)
            oos[unit] = {"strict": idx_s, "best": idx_b}
            out[unit] = {"folds": log, "strict": unit_stats(Tr.loc[idx_s], R, ti), "best_effort": unit_stats(Tr.loc[idx_b], R, ti)}
    ps = [out[u]["strict"].get("lift_p", 1.0) for u in out]
    for u, ph in zip(out, holm(ps)):
        st = out[u]["strict"]
        st["holm_p"] = round(ph, 4)
        if st.get("decided", 0) < 100:
            st["verdict"] = "INSUFFICIENT" if st.get("decided", 0) else "INSUFFICIENT (NO TRADE: no fold qualified)"
        elif st.get("lift_pts", 0) > 0 and ph < 0.05 and st.get("net_r_ci95_3day", [-1])[0] > 0:
            st["verdict"] = "PASS"
        else:
            st["verdict"] = "FAIL"
        st["ninety_supported"] = bool(st.get("wilson95") and st["wilson95"][0] >= 90.0)
    psb = [out[u]["best_effort"].get("lift_p", 1.0) for u in out]
    for u, ph in zip(out, holm(psb)):
        out[u]["best_effort"]["holm_p"] = round(ph, 4)
    return {"units": out, "oos_index": oos}


# ------------------------------------------------------------------------------------------------ reported, decides nothing
def final_framework(B: dict) -> dict:
    Tr, R = B["T"], B["R"]
    out = {}
    for s, kind in SETUPS.items():
        Ts = Tr[Tr["setup"] == s]
        Fl = flag_frame(Ts, kind)
        trn = ((Ts["t"] >= FINAL_TRAIN[0]) & (Ts["t"] < FINAL_TRAIN[1])).to_numpy()
        fw = ((Ts["t"] >= FORENSIC[0]) & (Ts["t"] < FORENSIC[1])).to_numpy()
        span = ((Ts["t"] >= WF_START) & (Ts["t"] < WF_END)).to_numpy()
        for ti, T in enumerate(TPS):
            unit = f"{s}|+{int(T)}"
            sel = select(Ts[trn], Fl[trn], kind, ti)
            if sel is None:
                out[unit] = {"selected": None}
                continue
            cb = sel[0]
            m = mask_of(Fl, cb)
            rec = {"selected": list(cb) or ["(none: raw setup)"], "train_lb95_net_r": round(sel[1], 4),
                   "train_decided": sel[2], "train_net_r": sel[3], "qualifies_for_trading": bool(sel[1] > 0),
                   "forensic_window_read": unit_stats(Ts[fw & m], R, ti),
                   "forensic_window_rejected_by_rule": int((fw & ~m).sum())}
            sens = {}
            for key, vals in (("room", (15.0, 25.0)), ("disp", (0.75, 1.25)), ("ext", (1.0, 2.0)), ("pd", (0.10, 0.30))):
                if key not in cb:
                    continue
                for v in vals:
                    Fl2 = flag_frame(Ts, kind, {**THR, key: v})
                    sens[f"{key}={v}"] = unit_stats(Ts[span & mask_of(Fl2, cb)], R, ti)
            rec["sensitivity_on_wf_span_partly_in_sample"] = {"base": unit_stats(Ts[span & m], R, ti), **sens}
            out[unit] = rec
    return out


def regimes_and_stress(B: dict, WF: dict) -> dict:
    Tr, R, M = B["T"], B["R"], B["M"]
    daily = B["b"]["c"].groupby(B["b"]["tdate"]).last()
    sma50 = daily.rolling(50, min_periods=30).mean().shift(1)
    above = (daily.shift(1) > sma50).astype(float).where(sma50.notna())
    news = []
    for kind, days in B8_DATES.items():
        news += [release_utc(kind, x).value for x in days]
    news += [e["t"] * 10**9 for e in NC.events()]
    news = np.sort(np.array(news, dtype=np.int64))
    covered = lambda t: (pd.Timestamp("2020-02-01", tz="UTC") <= t < pd.Timestamp("2023-01-25", tz="UTC")) or \
        t >= pd.Timestamp("2026-10-01", tz="UTC")
    out = {}
    for unit, idx in WF["oos_index"].items():
        ti = TPS.index(float(unit.split("+")[1]))
        X = Tr.loc[idx["best"]]
        if not len(X):
            continue
        rec = {}
        rec["by_year"] = {str(y): unit_stats(g, R, ti) for y, g in X.groupby(X["t"].dt.year)}
        terc = pd.qcut(X["atr_rel"], 3, labels=["low", "mid", "high"]) if X["atr_rel"].notna().sum() >= 30 else None
        if terc is not None:
            rec["by_volatility_tercile"] = {str(k): unit_stats(g, R, ti) for k, g in X.groupby(terc, observed=True)}
        tr_sign = X["tdate"].map(above) * 2 - 1
        lab = np.where(tr_sign.isna(), "n/a", np.where(tr_sign * X["d"] > 0, "with daily trend", "against daily trend"))
        rec["by_daily_trend"] = {k: unit_stats(g, R, ti) for k, g in X.groupby(lab)}
        sess = np.where((X["hour"] >= 22) | (X["hour"] < 7), "ASIA", np.where(X["hour"] < 12, "LONDON",
                        np.where(X["hour"] < 20, "NY", "LATE")))
        rec["by_session"] = {k: unit_stats(g, R, ti) for k, g in X.groupby(sess)}
        nw = []
        for t in X["t"]:
            if not covered(t):
                nw.append("no calendar")
                continue
            k = np.searchsorted(news, t.value)
            near = min(abs(t.value - news[k]) if k < len(news) else 10**18, abs(t.value - news[k - 1]) if k > 0 else 10**18)
            nw.append("within 2 h of NFP / CPI / FOMC" if near <= 120 * NS_MIN else "not within 2 h")
        rec["by_news"] = {k: unit_stats(g, R, ti) for k, g in X.groupby(np.array(nw))}
        st = {}
        for lab_, kw in (("spread_x2", {"spread_mult": 2.0}), ("entry_slip_0.50", {"entry_slip": 0.50}),
                         ("fundingpips_5_per_side", {"comm_oz": FP_COMM_OZ})):
            r = net_r(M, X, ti, **kw)
            st[lab_] = {"net_r": round(float(r.mean()), 4),
                        "net_r_ci95_day": [round(float(np.percentile(day_boot(r, X["tdate"].to_numpy(), BOOT), q)), 4)
                                           for q in (2.5, 97.5)]}
        for tag in ("_d0", "_d15"):
            Y = X.dropna(subset=[f"i0{tag}"]).drop(columns=["mfe", "mae0", "mae1", "mae2"]).copy()
            Y["i0"], Y["e"], Y["mtm"] = Y[f"i0{tag}"].astype(int), Y[f"e{tag}"], Y[f"mtm{tag}"]
            for t2 in range(3):
                Y[f"c{t2}"], Y[f"k{t2}"] = Y[f"c{t2}{tag}"].astype(int), Y[f"k{t2}{tag}"].astype(int)
                Y[f"r{t2}"] = net_r(M, Y, t2)
            st["entry_+0min" if tag == "_d0" else "entry_+15min"] = unit_stats(Y, R, ti)
        rec["stress"] = st
        out[unit] = rec
    return out


def trigger_timeframe(B: dict) -> dict:
    """Raw setups (no condition) over the walk-forward span: 15m close (S1, S2) vs 5m confirmation (S3, S4)."""
    Tr, R = B["T"], B["R"]
    span = (Tr["t"] >= WF_START) & (Tr["t"] < WF_END)
    return {f"{s}|+{int(T)}": unit_stats(Tr[span & (Tr["setup"] == s)], R, ti)
            for s in SETUPS for ti, T in enumerate(TPS)}


def reference(B: dict, FW: dict) -> list:
    Tr = B["T"]
    out = []
    for tb, d, s in REFERENCE:
        t_bar = pd.Timestamp(tb, tz="UTC")
        rec = {"signal_bar_utc": tb, "dir": "BUY" if d == 1 else "SELL", "setup": s}
        for s2 in (s, "S3" if s == "S1" else "S4"):
            X = Tr[(Tr["t_bar"] == t_bar) & (Tr["d"] == d) & (Tr["setup"] == s2)]
            if not len(X):
                rec[s2] = "no trigger" if s2 != s else "not found"
                continue
            x = X.iloc[0]
            kind = SETUPS[s2]
            fl = flags(x.to_dict(), kind)
            r = {"trigger_utc": str(pd.Timestamp(int(x["t_ns"]), tz="UTC")), "entry_+5min": round(float(x["e"]), 2),
                 "result_+5min": {f"+{int(T)}": {1: "won", 0: "stopped", -1: "open"}[int(x[f"c{ti}"])] for ti, T in enumerate(TPS)},
                 "result_+0min": {f"+{int(T)}": {1: "won", 0: "stopped", -1: "open"}[int(x[f"c{ti}_d0"])] for ti, T in enumerate(TPS)}
                 if pd.notna(x.get("c0_d0")) else None,
                 "conditions": {k: bool(v) for k, v in fl.items()},
                 "values": {k: (round(float(x[k]), 3) if np.isfinite(x[k]) else None) for k in ("room", "disp", "ext", "pd", "struct", "h1", "h4")},
                 "taken_by_final_framework": {}}
            for ti, T in enumerate(TPS):
                sel = FW.get(f"{s2}|+{int(T)}", {}).get("selected")
                if sel is None:
                    continue
                cb = [c for c in sel if not c.startswith("(")]
                r["taken_by_final_framework"][f"+{int(T)}"] = all(fl[c] for c in cb) and \
                    FW[f"{s2}|+{int(T)}"]["qualifies_for_trading"]
            rec[s2] = r
        out.append(rec)
    return out


def power(B: dict, WF: dict, FW: dict) -> dict:
    """Decided trades and trading days the unseen-data evaluation needs to detect a 10-point lift (80% power, one-sided
    5%, design effect 1.3), at each unit's final-framework frequency on the walk-forward span."""
    Tr = B["T"]
    out = {}
    span_days = Tr[(Tr["t"] >= WF_START) & (Tr["t"] < WF_END)]["tdate"].nunique()
    for unit, rec in FW.items():
        sb = rec.get("sensitivity_on_wf_span_partly_in_sample", {}).get("base")
        if not sb or not sb.get("decided"):
            continue
        p0 = (sb.get("random_rate_matched") or 50.0) / 100
        p1 = min(p0 + 0.10, 0.99)
        n = ((1.645 * math.sqrt(p0 * (1 - p0)) + 0.8416 * math.sqrt(p1 * (1 - p1))) / 0.10) ** 2 * 1.3
        per_day = sb["decided"] / span_days
        out[unit] = {"decided_needed": int(math.ceil(n)), "per_trading_day": round(per_day, 2),
                     "trading_days_needed": int(math.ceil(n / per_day)) if per_day > 0 else None}
    return out


def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


def run(rd: str, store: str) -> tuple[dict, dict]:
    m5, rep = b33.load(rd, store)
    m5 = m5[m5.index < END]
    B = build(m5)
    WF = walk_forward(B)
    FW = final_framework(B)
    res = {
        "registration": REG, "code_sha256": code_hash(),
        "input": {"rows_5m": int(len(m5)), "first": str(m5.index[0]), "last": str(m5.index[-1]),
                  "integrity": rep, "sha256_close": hashlib.sha256(m5["close"].to_numpy().tobytes()).hexdigest()[:16]},
        "warmup_end": str(B["start"].date()), "events": B["events"],
        "trades_by_setup": B["T"]["setup"].value_counts().to_dict(), "random_entries": int(len(B["R"])),
        "random_rates_wf_span": {f"+{int(T)}": round(100 * float((B["R"][(B["R"]["t"] >= WF_START) & (B["R"]["t"] < WF_END) & (B["R"][f"c{ti}"] >= 0)][f"c{ti}"] == 1).mean()), 1)
                                 for ti, T in enumerate(TPS)},
        "walk_forward": WF["units"],
        "final_framework": FW,
        "regimes_and_stress_best_effort_oos": regimes_and_stress(B, WF),
        "trigger_timeframe_raw_wf_span": trigger_timeframe(B),
        "reference_trades": reference(B, FW),
        "unseen_data_power": power(B, WF, FW),
    }
    return res, B


def trial_lines(res: dict, path: str) -> int:
    from datetime import datetime, timezone
    k = 0
    with open(path, "a") as fh:
        for unit, rec in res["walk_forward"].items():
            for var in ("strict", "best_effort"):
                st = rec[var]
                fh.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(), "registration": REG, "run": "r1",
                                     "partition": "walk-forward-oos", "kind": var, "code_sha256": res["code_sha256"],
                                     "input_sha256": res["input"]["sha256_close"], "unit": unit,
                                     "n": st.get("n", 0), "decided": st.get("decided", 0),
                                     "tp_first": (st["rate"] / 100) if st.get("rate") is not None else None,
                                     "net_r_mean": st.get("net_r"), "net_r_ci95": st.get("net_r_ci95_3day"),
                                     "lift_mean": (st["lift_pts"] / 100) if st.get("lift_pts") is not None else None,
                                     "holm_p": st.get("holm_p"), "verdict": st.get("verdict", "REPORTED")}) + "\n")
                k += 1
    return k


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials")
    a = ap.parse_args(argv)
    res, _ = run(a.rd, a.store)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
        fh.write("\n")
    if a.trials:
        print("trial lines", trial_lines(res, a.trials))
    print(json.dumps({u: res["walk_forward"][u]["strict"].get("verdict") for u in res["walk_forward"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
