#!/usr/bin/env python3
"""Four reference trades of 11 Dec 2026: forensic reconstruction and winner-versus-loser comparison. READ-ONLY.

DIAGNOSIS ONLY: no rule, signal, threshold or parameter is chosen here, and nothing in production imports this file.
It reads the website's recorded data at pinned commits (the market-data branch: Twelve Data XAU/USD 5m / 15m; Yahoo
GC=F, SI=F, EURUSD=X, ^GSPC 5m; DX-Y.NYB and ^TNX 60m; the live sweep / breakout outcome logs and the phone delivery
log; the forward-ledger branch: the H2-H6 arms' closed trades), re-runs the registered QPEE-LB1 and QPEE-NR1 event
detectors unchanged, and measures every event the same way:

  entry  = the open of the first 5-minute bar at or after the signal bar's close (within 10 minutes);
  race   = -$13 stop against +$10 / +$15 / +$20 on 5-minute highs and lows for 288 bars (24 market hours);
           a stop and a target inside the same 5-minute bar count as the stop (the conservative tie);
  state  = features computed only from bars that had CLOSED by the signal bar's close (tests/test_four_trades.py
           checks this by truncating the data at that instant and recomputing).

Statistics: AUC of each feature for winners against losers, a day-cluster bootstrap for its interval, Holm over all
features of a table; a chronological half split (features picked on the first 32 trading days by a rule fixed in this
file, then measured on the last 32). Costs: FundedNext as measured / modelled in docs/multibot (commission OBSERVED,
spread MODEL, entry slippage ASSUMED, stop slippage OBSERVED, swap DOCUMENTED) and a FundingPips scenario from its
published, UNVERIFIED commission. Output: aggregates only, no bars.

  python audit/tools/four_trades_forensic.py run --out docs/four_trades/evidence/forensic.json
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
from quantum import news_calendar as NC  # noqa: E402
from quantum.research import qpee_formulas as F  # noqa: E402
from quantum.research import qpee_lb1 as L  # noqa: E402
from quantum.research import qpee_nr1 as N  # noqa: E402
from quantum.research import qpee_sw1 as S  # noqa: E402
import broker_replay as BR  # noqa: E402

MARKET = "cf7d583bdd4f915ade3504aa87f83c9716b3f9eb"     # market-data branch, 12 Dec 2026 02:49 UTC
LEDGER = "6a2521f399eb6ad6d0c9158c377f41b43324e7b8"     # forward-ledger branch, 12 Dec 2026 02:49 UTC
END = pd.Timestamp("2026-12-11 22:00", tz="UTC")       # Friday's close; later bars are stale weekend quotes
STOP = 13.0
TPS = (10.0, 15.0, 20.0)
HORIZON = 288                                           # 5-minute bars = 24 market hours
SEED = 20261212
BOOT = 2000
REF = S.REF
# the four reference trades as reported on 12 Dec: (signal 15m bar start, UTC), kind, level, direction
REFERENCE = (("2026-12-10 23:30", "break", "PDL", -1), ("2026-12-11 04:00", "sweep", "CDL", 1),
             ("2026-12-11 07:45", "break", "ASH", 1), ("2026-12-11 11:00", "sweep", "CDH", -1))
COSTS = {   # $ per oz unless stated
    "fundednext": {"commission_rate": BR.COMM, "commission_status": "OBSERVED (0.0016% of the opening value, once)",
                   "spread": "MODEL by UTC hour: 0.37 (07-20), 0.50 (Asia), 0.80 (20-22), scaled by price / 3600",
                   "entry_slip": BR.ENTRY_SLIP, "entry_slip_status": "ASSUMED",
                   "stop_slip": BR.STOP_SLIP, "stop_slip_status": "OBSERVED (maximum of 4 stop fills)",
                   "swap": BR.SWAP, "swap_status": "DOCUMENTED (symbol specification), Wednesday x3"},
    "fundingpips": {"commission_per_lot_side": 5.0, "commission_status": "UNVERIFIED: published $5 per lot, per side "
                    "or round turn not stated; the higher reading (charged twice) is used",
                    "spread": "NOT MEASURED for FundingPips: the FundedNext model is used (ASSUMED)",
                    "entry_slip": BR.ENTRY_SLIP, "stop_slip": BR.STOP_SLIP, "swap": BR.SWAP,
                    "status": "SCENARIO ONLY: no FundingPips execution record exists in the project"},
}


# ------------------------------------------------------------------------------------------------ data
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", ROOT, *args], check=True, capture_output=True, text=True).stdout


def series(folder: str, commit: str = MARKET) -> pd.DataFrame:
    names = [n for n in _git("ls-tree", "--name-only", commit, folder + "/").split() if n.endswith(".csv")]
    frames = []
    for n in names:
        d = pd.read_csv(io.StringIO(_git("show", f"{commit}:{n}")))
        d = d.rename(columns={d.columns[0]: "t"})
        d["t"] = pd.to_datetime(d["t"], utc=True)
        frames.append(d)
    return pd.concat(frames).drop_duplicates("t", keep="last").set_index("t").sort_index()


def frame15(x: pd.DataFrame) -> pd.DataFrame:
    """15-minute bars with the fields the registered detectors read (as in the 12 Dec day replay)."""
    b = x.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c"})[["o", "h", "l", "c"]].astype(float)
    b = b[b.index < END].copy()
    b["tdate"] = S.trading_date(b.index)
    b = b[(b["tdate"].to_numpy() + 3) % 7 < 5].copy()
    iso = pd.to_datetime(b["tdate"], unit="D").dt.isocalendar()
    b["week"] = (iso["year"] * 100 + iso["week"]).to_numpy()
    b["hour"] = b.index.hour
    ny = pd.to_datetime(b["tdate"], unit="D") - pd.Timedelta(hours=7)
    st = ny.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    b["min_into_day"] = ((b.index - pd.DatetimeIndex(st)) / pd.Timedelta(minutes=1)).to_numpy()
    b["trail_min"] = 60.0
    b["first_of_week"] = np.r_[True, b["week"].to_numpy()[1:] != b["week"].to_numpy()[:-1]]
    return b


def load(commit: str = MARKET) -> dict:
    x15 = series("XAU_USD_15m", commit)
    m5 = series("XAU_USD_5m", commit).astype(float)
    m5 = m5[m5.index < END]
    D = {"b": frame15(x15), "m5": m5}
    for key, folder, mins in (("gc", "GC_F_5m", 5), ("si", "SI_F_5m", 5), ("eur", "EURUSD_X_5m", 5),
                              ("spx", "_GSPC_5m", 5), ("dxy", "DX-Y.NYB_60m", 60), ("tnx", "_TNX_60m", 60)):
        s = series(folder, commit)
        s = s[(s.index >= m5.index[0] - pd.Timedelta(days=40)) & (s.index < END)]
        D[key] = (s.astype(float), mins)
    return D


# ------------------------------------------------------------------------------------------------ events and races
def detect_events(b: pd.DataFrame, start: pd.Timestamp) -> list:
    """LB1 (PD / PW / PM / 1-hour swing) and NR1 (Asia, London, current day) events, unchanged detectors."""
    ev = []
    for e, kind in L.detect(b):
        if e["t_bar"] >= start and not e["excluded"]:
            ev.append({"src": "LB1", "kind": kind, "type": e["type"], "all": "+".join(e["all_types"]), "i": e["i"],
                       "t_bar": e["t_bar"], "level": e["level"], "side": e["side"], "tdate": e["tdate"],
                       "d": -e["side"] if kind == "sweep" else e["side"]})
    br, sw = N.detect(b)
    for lst, kind in ((br, "break"), (sw, "sweep")):
        for e in lst:
            if e["t_bar"] >= start and not e["excluded"] and e["type"] not in ("PDH", "PDL", "PWH", "PWL"):
                ev.append({"src": "NR1", "kind": kind, "type": e["type"], "all": "+".join(e["all_types"]), "i": e["i"],
                           "t_bar": e["t_bar"], "level": e["level"], "side": e["side"], "tdate": e["tdate"],
                           "d": -e["side"] if kind == "sweep" else e["side"]})
    ev.sort(key=lambda r: (r["t_bar"], r["src"] != "LB1", r["kind"]))
    return ev


def unique_entries(ev: list) -> list:
    """One trade per (signal bar, direction): two labels on one bar are one entry (the first label kept, all listed)."""
    seen, out = {}, []
    for r in ev:
        k = (r["t_bar"], r["d"])
        if k in seen:
            seen[k]["labels"].append(f"{r['kind']} {r['type']}")
            continue
        r = {**r, "labels": [f"{r['kind']} {r['type']}"]}
        seen[k] = r
        out.append(r)
    return out


class Bars5:
    def __init__(self, m5: pd.DataFrame):
        self.t = m5.index
        self.o, self.h, self.l, self.c = (m5[x].to_numpy(float) for x in ("open", "high", "low", "close"))


def race(A: Bars5, t0: pd.Timestamp, d: int, delay: int = 0, stop: float = STOP, tps=TPS, horizon: int = HORIZON):
    """The uniform race from the open of the first 5m bar at / after t0 (+ delay bars). None if no bar within 10 min."""
    i = int(A.t.searchsorted(t0))
    if i >= len(A.t) or (A.t[i] - t0) > pd.Timedelta(minutes=10):
        return None
    i += delay
    if i >= len(A.t):
        return None
    e = float(A.o[i])
    hi, lo, cl = A.h[i:i + horizon], A.l[i:i + horizon], A.c[i:i + horizon]
    sl = e - d * stop
    st = (lo <= sl) if d == 1 else (hi >= sl)
    ks = int(np.argmax(st)) if st.any() else None
    fav = (hi - e) if d == 1 else (e - lo)
    adv = (e - lo) if d == 1 else (hi - e)
    out = {"entry": e, "t_entry": A.t[i], "stop_bar": ks, "res": {}, "min": {}, "tie": {}}
    for T in tps:
        hit = fav >= T
        kt = int(np.argmax(hit)) if hit.any() else None
        if kt is not None and (ks is None or kt < ks):
            out["res"][T], out["min"][T] = "W", 5 * (kt + 1)
        elif ks is not None:
            out["res"][T], out["min"][T] = "L", 5 * (ks + 1)
        else:
            out["res"][T], out["min"][T] = None, None
        out["tie"][T] = kt is not None and ks is not None and kt == ks
    end = ks if ks is not None else len(hi)
    out["mfe_before_stop"] = float(fav[:end].max()) if end > 0 else 0.0
    k20 = out["min"][TPS[-1]] // 5 - 1 if out["res"][TPS[-1]] == "W" else None
    out["mae_before_t20"] = float(adv[:k20 + 1].max()) if k20 is not None else None
    out["mae_24h"] = float(adv[:end + 1].max()) if len(adv) else None
    out["mtm_end"] = float(d * (cl[-1] - e)) if len(cl) else None
    out["t_last"] = A.t[min(i + len(hi) - 1, len(A.t) - 1)]
    out["t_stop"] = A.t[i + ks] if ks is not None else None
    return out


# ------------------------------------------------------------------------------------------------ state at entry
def _ema(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def _rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
    dlt = np.diff(c, prepend=c[0])
    up = pd.Series(np.clip(dlt, 0, None)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.clip(-dlt, 0, None)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()


def _higher(b: pd.DataFrame, rule: str, mins: int):
    g = b.groupby(b.index.floor(rule))
    hb = pd.DataFrame({"h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last()})
    end = (hb.index + pd.Timedelta(minutes=mins)).as_unit("ns").asi8
    return hb, end, _ema(hb["c"].to_numpy(), 20), _ema(hb["c"].to_numpy(), 50)


def state_arrays(D: dict) -> dict:
    """Causal arrays on the 15m index (each value uses bars up to and including that bar only)."""
    b = D["b"]
    o, h, l, c = (b[x].to_numpy(float) for x in ("o", "h", "l", "c"))
    n = len(b)
    td = b["tdate"].to_numpy()
    A = {"t_ns": b.index.as_unit("ns").asi8, "o": o, "h": h, "l": l, "c": c, "td": td, "hour": b["hour"].to_numpy()}
    A["atr"] = N.atr15(b)
    A["atr_med"] = pd.Series(A["atr"]).rolling(1920, min_periods=400).median().to_numpy()
    A["e20"], A["e100"], A["e200"] = _ema(c, 20), _ema(c, 100), _ema(c, 200)
    A["sma20"] = pd.Series(c).rolling(20).mean().to_numpy()
    A["sd20"] = pd.Series(c).rolling(20).std(ddof=0).to_numpy()
    A["rsi"] = _rsi(c)
    # day so far (bars of this trading date BEFORE this bar) and the previous 20 days' average range
    s = pd.DataFrame({"td": td, "h": h, "l": l})
    A["dhi_prev"] = s.groupby("td")["h"].transform(lambda x: x.cummax().shift(1)).to_numpy()
    A["dlo_prev"] = s.groupby("td")["l"].transform(lambda x: x.cummin().shift(1)).to_numpy()
    A["dhi_now"] = s.groupby("td")["h"].cummax().to_numpy()
    A["dlo_now"] = s.groupby("td")["l"].cummin().to_numpy()
    rng = s.groupby("td").agg(h=("h", "max"), l=("l", "min"))
    adr = (rng["h"] - rng["l"]).rolling(20, min_periods=10).mean().shift(1)
    A["adr"] = pd.Series(td).map(adr).to_numpy(float)
    pdh = rng["h"].shift(1)
    pdl = rng["l"].shift(1)
    A["pdh"], A["pdl"] = pd.Series(td).map(pdh).to_numpy(float), pd.Series(td).map(pdl).to_numpy(float)
    wk = b["week"].to_numpy()
    wr = s.assign(wk=wk).groupby("wk").agg(h=("h", "max"), l=("l", "min"))
    A["pwh"] = pd.Series(wk).map(wr["h"].shift(1)).to_numpy(float)
    A["pwl"] = pd.Series(wk).map(wr["l"].shift(1)).to_numpy(float)
    # Asia (22-07 UTC) and London (07-12 UTC) ranges of this trading date, usable once the session has ended
    hr = A["hour"]
    asia = (hr >= 22) | (hr < 7)
    lon = (hr >= 7) & (hr < 12)
    for key, m in (("asia", asia), ("lon", lon)):
        hh = pd.Series(np.where(m, h, np.nan)).groupby(td).cummax().to_numpy()
        ll = pd.Series(np.where(m, l, np.nan)).groupby(td).cummin().to_numpy()
        A[key + "_h"], A[key + "_l"] = hh, ll
    A["asia_done"] = (hr >= 7) & (hr < 22)
    A["lon_done"] = (hr >= 12) & (hr < 22)
    # higher timeframes, complete bars only
    for key, rule, mins in (("h1", "1h", 60), ("h4", "4h", 240)):
        hb, end, e20, e50 = _higher(b, rule, mins)
        A[key] = {"end": end, "e20": e20, "e50": e50, "c": hb["c"].to_numpy()}
    A["sw1h"] = L.swing_levels(L.hour_bars(b))                  # (confirm ms, side, value)
    # 15-minute structure (fractals, 2 bars each side)
    ph, pl = S.pivots(h, l, 2)
    last_dir, bos, prev_dir = np.zeros(n, int), np.zeros(n, int), np.zeros(n, int)
    sh = sl = None
    state = 0
    piv_h, piv_l = [], []                                       # (confirm index, value)
    for i in range(n):
        j = i - 3                                               # a pivot at j is confirmed at j + 2, used from j + 3
        if j >= 0:
            if ph[j]:
                sh = h[j]
                piv_h.append((j + 2, h[j]))
            if pl[j]:
                sl = l[j]
                piv_l.append((j + 2, l[j]))
        prev_dir[i] = state
        if sh is not None and c[i] > sh:
            state, bos[i], sh = 1, 1, None
        elif sl is not None and c[i] < sl:
            state, bos[i], sl = -1, -1, None
        last_dir[i] = state
    A["struct"], A["bos"], A["struct_prev"] = last_dir, bos, prev_dir
    A["piv_h"], A["piv_l"] = piv_h, piv_l
    # gold-futures volume (the only real volume in the store) and its VWAP
    gc, _ = D["gc"]
    v15 = gc["volume"].groupby(gc.index.floor("15min")).sum()
    tod = v15.index.hour * 60 + v15.index.minute
    day = v15.index.normalize()
    piv = pd.DataFrame({"v": v15.to_numpy(), "tod": tod, "day": day}).pivot_table(index="day", columns="tod", values="v")
    med = piv.rolling(20, min_periods=10).median().shift(1)
    A["gc_v15"], A["gc_med"] = v15, med
    gtd = S.trading_date(gc.index)
    tp = (gc["high"] + gc["low"] + gc["close"]) / 3
    pv = (tp * gc["volume"]).groupby(gtd).cumsum()
    vv = gc["volume"].groupby(gtd).cumsum()
    A["gc_vwap"] = pd.Series((pv / vv.replace(0, np.nan)).to_numpy(), index=gc.index + pd.Timedelta(minutes=5))
    A["gc_close"] = pd.Series(gc["close"].to_numpy(), index=gc.index + pd.Timedelta(minutes=5))
    A["news"] = np.array([e["t"] for e in NC.events()], dtype=np.int64)
    return A


def macro_change(D: dict, key: str, t_dec: pd.Timestamp, window_min: int) -> float:
    """Change over the window ending at t_dec, from bars CLOSED by then; NaN when stale (5m: 20 min, 60m: 120 min)."""
    s, mins = D[key]
    close_t = s.index + pd.Timedelta(minutes=mins)
    max_age = pd.Timedelta(minutes=20 if mins == 5 else 120)
    k = int(close_t.searchsorted(t_dec, side="right")) - 1
    k0 = int(close_t.searchsorted(t_dec - pd.Timedelta(minutes=window_min), side="right")) - 1
    if k < 0 or k0 < 0 or k0 >= k or t_dec - close_t[k] > max_age \
            or (t_dec - pd.Timedelta(minutes=window_min)) - close_t[k0] > max_age:
        return float("nan")
    a, z = float(s["close"].iat[k0]), float(s["close"].iat[k])
    return z - a if key == "tnx" else 100.0 * (z - a) / a


def _asof(s: pd.Series, t: pd.Timestamp, max_age: pd.Timedelta) -> float:
    k = int(s.index.searchsorted(t, side="right")) - 1
    if k < 0 or t - s.index[k] > max_age:
        return float("nan")
    return float(s.iat[k])


def features(A: dict, D: dict, i: int, d: int, level: float | None = None, side: int | None = None,
             kind: str | None = None) -> dict:
    """The market state at the close of 15m bar i for a trade in direction d. Bars after i are never read."""
    o, h, l, c = A["o"][i], A["h"][i], A["l"][i], A["c"][i]
    t_bar = pd.Timestamp(A["t_ns"][i], tz="UTC")
    t_dec = t_bar + pd.Timedelta(minutes=15)
    atr = A["atr"][i]
    rng = h - l
    f = {}
    f["hour_utc"] = int(A["hour"][i])
    hr = f["hour_utc"]
    f["session"] = "ASIA" if (hr >= 22 or hr < 7) else "LONDON" if hr < 12 else "NY" if hr < 20 else "LATE"
    f["atr"] = atr
    f["atr_rel"] = atr / A["atr_med"][i] if A["atr_med"][i] > 0 else np.nan
    f["body_atr"] = abs(c - o) / atr if atr > 0 else np.nan
    f["body_frac"] = abs(c - o) / rng if rng > 0 else np.nan
    f["close_loc"] = ((c - l) / rng if d == 1 else (h - c) / rng) if rng > 0 else np.nan
    f["bar_dir"] = float(np.sign(c - o) * d)
    if level is not None:
        if kind == "break":
            f["beyond_level"] = d * (c - level)
        else:
            f["beyond_level"] = (h - level) if side == 1 else (level - l)
    f["bb_z"] = d * (c - A["sma20"][i]) / A["sd20"][i] if A["sd20"][i] > 0 else np.nan
    f["rsi"] = d * (A["rsi"][i] - 50)
    f["ret_1h"] = d * (c - A["c"][i - 4]) if i >= 4 else np.nan
    f["ret_4h"] = d * (c - A["c"][i - 16]) if i >= 16 else np.nan
    f["ema20_100_15m"] = float(np.sign(A["e20"][i] - A["e100"][i]) * d)
    f["ema200_15m"] = float(np.sign(c - A["e200"][i]) * d)
    for key in ("h1", "h4"):
        H = A[key]
        k = int(np.searchsorted(H["end"], t_dec.value, side="right")) - 1
        f[f"trend_{key}"] = float(np.sign(H["e20"][k] - H["e50"][k]) * d) if k >= 50 else np.nan
        f[f"slope_{key}"] = d * (H["e20"][k] - H["e20"][k - 4]) if k >= 54 else np.nan
    lo, hi = A["dlo_now"][i], A["dhi_now"][i]
    f["pd_pos"] = ((c - lo) / (hi - lo) if d == 1 else (hi - c) / (hi - lo)) if hi > lo else np.nan
    f["range_used"] = (hi - lo) / A["adr"][i] if A["adr"][i] > 0 else np.nan
    # room: the nearest known opposing liquidity in the trade's direction
    cands = [A["pdh"][i], A["pdl"][i], A["pwh"][i], A["pwl"][i], A["dhi_prev"][i], A["dlo_prev"][i]]
    if A["asia_done"][i]:
        cands += [A["asia_h"][i], A["asia_l"][i]]
    if A["lon_done"][i]:
        cands += [A["lon_h"][i], A["lon_l"][i]]
    t_ms = t_dec.value // 10**6
    cands += [v for (cm, _, v) in A["sw1h"] if t_ms - 7 * 86400000 <= cm <= t_ms]
    cands = np.array([x for x in cands if x is not None and np.isfinite(x)])
    ahead = cands[cands > c] - c if d == 1 else c - cands[cands < c]
    f["room"] = float(ahead.min()) if len(ahead) else np.nan
    f["room_ge_20"] = float(f["room"] >= 20) if np.isfinite(f["room"]) else 1.0
    # equal highs / lows: earlier 15m pivots within $1.50 of the event level in the last 24 h
    if level is not None:
        piv = A["piv_h"] if side == 1 else A["piv_l"]
        f["equal_levels"] = float(sum(1 for (ci, v) in piv if i - 96 <= ci < i and abs(v - level) <= 1.5))
    f["fvg"] = float(any(((A["l"][j] > A["h"][j - 2]) if d == 1 else (A["h"][j] < A["l"][j - 2]))
                         for j in (i, i - 1) if j >= 2))
    f["struct"] = float(A["struct"][i] * d)
    f["bos_now"] = float(A["bos"][i] == d)
    f["choch_now"] = float(A["bos"][i] == d and A["struct_prev"][i] == -d)
    dt = (t_dec.value // 10**9 - A["news"]) / 60.0
    f["news_min_abs"] = float(np.abs(dt).min())
    f["news_within_2h"] = float(f["news_min_abs"] <= 120)
    # gold-futures volume and VWAP
    v = A["gc_v15"].get(t_bar, np.nan)
    tod = t_bar.hour * 60 + t_bar.minute
    dayk = t_bar.normalize()
    med = A["gc_med"].at[dayk, tod] if (dayk in A["gc_med"].index and tod in A["gc_med"].columns) else np.nan
    f["gc_rel_volume"] = float(v / med) if (np.isfinite(v) and np.isfinite(med) and med > 0) else np.nan
    gcc = _asof(A["gc_close"], t_dec, pd.Timedelta(minutes=20))
    gvw = _asof(A["gc_vwap"], t_dec, pd.Timedelta(minutes=20))
    f["gc_vwap_dev"] = d * (gcc - gvw) / atr if (atr > 0 and np.isfinite(gcc) and np.isfinite(gvw)) else np.nan
    # macro, signed so that + means "the conventional relationship supports the trade" (measured separately)
    f["dxy_1h"] = -d * macro_change(D, "dxy", t_dec, 60)
    f["dxy_4h"] = -d * macro_change(D, "dxy", t_dec, 240)
    f["tnx_1h"] = -d * macro_change(D, "tnx", t_dec, 60)
    f["eur_1h"] = d * macro_change(D, "eur", t_dec, 60)
    f["silver_1h"] = d * macro_change(D, "si", t_dec, 60)
    f["spx_1h"] = d * macro_change(D, "spx", t_dec, 60)
    f["gc_1h"] = d * macro_change(D, "gc", t_dec, 60)
    return f


CONT = ("atr", "atr_rel", "body_atr", "body_frac", "close_loc", "beyond_level", "bb_z", "rsi", "ret_1h", "ret_4h",
        "slope_h1", "slope_h4", "pd_pos", "range_used", "room", "equal_levels", "news_min_abs", "gc_rel_volume",
        "gc_vwap_dev", "dxy_1h", "dxy_4h", "tnx_1h", "eur_1h", "silver_1h", "spx_1h", "gc_1h", "hour_utc")
BIN = ("bar_dir", "ema20_100_15m", "ema200_15m", "trend_h1", "trend_h4", "room_ge_20", "fvg", "struct", "bos_now",
       "choch_now", "news_within_2h")
SESS = ("ASIA", "LONDON", "NY", "LATE")


# ------------------------------------------------------------------------------------------------ statistics
def auc(x: np.ndarray, y: np.ndarray) -> float:
    """P(x_win > x_loss) + 0.5 P(tie); NaN if a class is empty."""
    xw, xl = x[y == 1], x[y == 0]
    if len(xw) == 0 or len(xl) == 0:
        return float("nan")
    allv = np.r_[xw, xl]
    r = pd.Series(allv).rank().to_numpy()
    return float((r[:len(xw)].sum() - len(xw) * (len(xw) + 1) / 2) / (len(xw) * len(xl)))


def cluster_boot(x: np.ndarray, y: np.ndarray, day: np.ndarray, stat, b: int = BOOT, seed: int = SEED):
    days = np.unique(day)
    idx = {k: np.nonzero(day == k)[0] for k in days}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(b):
        pick = rng.choice(days, len(days), replace=True)
        ii = np.concatenate([idx[k] for k in pick])
        v = stat(x[ii], y[ii])
        if np.isfinite(v):
            out.append(v)
    return np.array(out)


def holm(p: list) -> list:
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for r, k in enumerate(order):
        run = max(run, min(1.0, (m - r) * p[k]))
        adj[k] = run
    return adj.tolist()


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(100 * (mid - half), 1), round(100 * (mid + half), 1)]


def feature_table(F_: pd.DataFrame, y: np.ndarray, day: np.ndarray, names: tuple, seed: int = SEED) -> list:
    rows, ps = [], []
    for nm in names:
        if nm not in F_:
            continue
        x = F_[nm].to_numpy(float)
        ok = np.isfinite(x)
        if ok.sum() < 20 or len(np.unique(y[ok])) < 2:
            continue
        a = auc(x[ok], y[ok])
        bs = cluster_boot(x[ok], y[ok], day[ok], auc, seed=seed)
        p = float(min(1.0, 2 * min((bs <= 0.5).mean(), (bs >= 0.5).mean()))) if len(bs) else 1.0
        row = {"feature": nm, "n": int(ok.sum()), "auc": round(a, 3),
               "ci95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
               "p_boot": round(p, 4), "median_win": _r(np.median(x[ok][y[ok] == 1])),
               "median_loss": _r(np.median(x[ok][y[ok] == 0]))}
        if nm in BIN:
            xs = x[ok]
            for lab, m in (("yes", xs > 0), ("no", xs <= 0)):
                yy = y[ok][m]
                row[f"win_{lab}"] = [int(yy.sum()), int(len(yy))]
        rows.append(row)
        ps.append(p)
    for row, ph in zip(rows, holm(ps) if ps else []):
        row["p_holm"] = round(ph, 4)
    return sorted(rows, key=lambda r: r["p_boot"])


def _r(v, k: int = 3):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return round(v, k) if np.isfinite(v) else None


# ------------------------------------------------------------------------------------------------ costs
def spread_usd(hour: int, price: float) -> float:
    return float(S.spread_today(np.array([hour]))[0]) * price / REF


def net_per_oz(r: dict, d: int, T: float, hour: int, firm: str = "fundednext", spread_mult: float = 1.0) -> float:
    """Net $ / oz of one trade at target T: race result, spread, commission, slippage and swap (rollovers held)."""
    e = r["entry"]
    res = r["res"][T]
    if res == "W":
        gross, t_exit = T, r["t_entry"] + pd.Timedelta(minutes=r["min"][T])
    elif res == "L":
        gross, t_exit = -STOP, r["t_stop"] + pd.Timedelta(minutes=5)
    else:
        gross, t_exit = r["mtm_end"], r["t_last"] + pd.Timedelta(minutes=5)
    sp = spread_usd(hour, e) * spread_mult
    if firm == "fundednext":
        comm = BR.COMM * e
    else:
        comm = 2 * COSTS["fundingpips"]["commission_per_lot_side"] / 100.0
    slip = BR.ENTRY_SLIP + (BR.STOP_SLIP if res == "L" else 0.0)
    nights = BR.rollovers(r["t_entry"], t_exit)
    swap = BR.SWAP[d] * nights
    return gross - sp - comm - slip + swap


def lots_for(price: float, firm: str = "fundednext") -> float:
    comm = BR.COMM * price if firm == "fundednext" else 2 * COSTS["fundingpips"]["commission_per_lot_side"] / 100.0
    return F.lots(STOP, BR.STOP_SLIP, comm)


def money_stats(rows: list, T: float, firm: str = "fundednext", spread_mult: float = 1.0) -> dict:
    """Per-trade $ at the registered $650 sizing, in time order: expectancy, streaks, drawdown (one position per
    event, overlaps counted as separate trades)."""
    usd, gross, day = [], [], []
    for r in rows:
        rc = r["race"]
        if rc is None:
            continue
        day.append(r["tdate"])
        lots = lots_for(rc["entry"], firm)
        g = {"W": T, "L": -STOP}.get(rc["res"][T], rc["mtm_end"])
        gross.append(100 * lots * g)
        usd.append(100 * lots * net_per_oz(rc, r["d"], T, r["hour"], firm, spread_mult))
    usd = np.array(usd)
    if not len(usd):
        return {}
    eq = np.cumsum(usd)
    dd = float((np.maximum.accumulate(np.r_[0.0, eq])[1:] - eq).max())
    streak = cur = 0
    for v in usd:
        cur = cur + 1 if v < 0 else 0
        streak = max(streak, cur)
    day = np.array(day)
    ci_d = BR.day_boot(usd / 650, day)
    ci_b = BR.block_boot(usd / 650, day)
    return {"n": int(len(usd)), "gross_usd_per_trade": round(float(np.mean(gross)), 1),
            "net_usd_per_trade": round(float(usd.mean()), 1), "net_r_per_trade": round(float(usd.mean() / 650), 3),
            "net_r_ci95_day": [round(x, 3) for x in ci_d], "net_r_ci95_3day_blocks": [round(x, 3) for x in ci_b],
            "net_total_usd": round(float(usd.sum()), 0), "max_drawdown_usd": round(dd, 0),
            "longest_losing_streak": int(streak), "win_share_net_positive": round(float((usd > 0).mean()), 3)}


# ------------------------------------------------------------------------------------------------ the study
def rates(rows: list, T: float) -> dict:
    dec = [r for r in rows if r["race"] is not None and r["race"]["res"][T] in ("W", "L")]
    k = sum(r["race"]["res"][T] == "W" for r in dec)
    return {"wins": int(k), "decided": len(dec), "rate": round(100 * k / len(dec), 1) if dec else None,
            "wilson95": wilson(k, len(dec)),
            "unresolved": int(sum(1 for r in rows if r["race"] is not None and r["race"]["res"][T] is None)),
            "ties_counted_as_stop": int(sum(1 for r in dec if r["race"]["tie"][T]))}


def class_of(r: dict) -> str:
    t = r["type"]
    fam = {"PDH": "PD", "PDL": "PD", "PWH": "PW", "PWL": "PW", "PMH": "PM", "PML": "PM", "SWH": "SW1H", "SWL": "SW1H",
           "ASH": "ASIA", "ASL": "ASIA", "LOH": "LONDON", "LOL": "LONDON", "CDH": "CD", "CDL": "CD"}[t]
    return f"{r['kind']} {fam}"


def build(D: dict) -> dict:
    b, m5 = D["b"], D["m5"]
    A5 = Bars5(m5)
    start = m5.index[0] + pd.Timedelta(days=5)
    raw = detect_events(b, start)
    ev = unique_entries(raw)
    A = state_arrays(D)
    for r in ev:
        r["hour"] = int(b["hour"].iat[r["i"]])
        r["race"] = race(A5, r["t_bar"] + pd.Timedelta(minutes=15), r["d"])
        r["race_delay5"] = race(A5, r["t_bar"] + pd.Timedelta(minutes=15), r["d"], delay=1)
        r["race_delay15"] = race(A5, r["t_bar"] + pd.Timedelta(minutes=15), r["d"], delay=3)
        r["f"] = features(A, D, r["i"], r["d"], r["level"], r["side"], r["kind"])
        r["cls"] = class_of(r)
    # random entries: every 15m close in the span, both directions (the no-information benchmark of the same period)
    rnd = []
    for i in np.nonzero(b.index >= start)[0]:
        t0 = b.index[i] + pd.Timedelta(minutes=15)
        for d in (1, -1):
            rc = race(A5, t0, d)
            if rc is not None:
                rnd.append({"i": int(i), "d": d, "tdate": int(b["tdate"].iat[i]), "hour": int(b["hour"].iat[i]),
                            "race": rc})
    return {"A": A, "A5": A5, "D": D, "raw": raw, "ev": ev, "rnd": rnd, "start": start}


def ref_trades(B: dict, D: dict) -> list:
    """The four reference trades: re-found in the detector output, verified, with their full state at entry."""
    out = []
    gcA = Bars5(D["gc"][0].rename(columns=str.lower))
    for tb, kind, typ, d in REFERENCE:
        t_bar = pd.Timestamp(tb, tz="UTC")
        hits = [r for r in B["ev"] if r["t_bar"] == t_bar and r["d"] == d]
        raw = [r for r in B["raw"] if r["t_bar"] == t_bar and r["d"] == d]
        rec = {"signal_bar_utc": tb, "signal_close_pkt": (t_bar + pd.Timedelta(minutes=15, hours=5)).strftime("%d %b %H:%M"),
               "reported": {"kind": kind, "type": typ, "dir": "BUY" if d == 1 else "SELL"},
               "found_by_detector": bool(hits), "labels_on_bar": sorted({f"{r['src']} {r['kind']} {r['type']}" for r in raw})}
        if hits:
            r = hits[0]
            rc = r["race"]
            i = r["i"]
            Bb = D["b"]
            rec["level"] = round(r["level"], 2)
            rec["signal_bar"] = {k: round(float(Bb[k].iat[i]), 2) for k in ("o", "h", "l", "c")}
            rec["entry"] = round(rc["entry"], 2)
            rec["entry_utc"] = rc["t_entry"].strftime("%Y-%m-%d %H:%M")
            rec["result"] = {f"+{int(T)}": rc["res"][T] for T in TPS}
            rec["minutes_to"] = {f"+{int(T)}": rc["min"][T] for T in TPS}
            rec["mae_before_+20"] = _r(rc["mae_before_t20"], 2)
            rec["mfe_before_stop_24h"] = _r(rc["mfe_before_stop"], 2)
            rec["delay_5min"] = {f"+{int(T)}": r["race_delay5"]["res"][T] for T in TPS} if r["race_delay5"] else None
            rec["delay_15min"] = {f"+{int(T)}": r["race_delay15"]["res"][T] for T in TPS} if r["race_delay15"] else None
            rec["state"] = {k: (_r(v) if not isinstance(v, str) else v) for k, v in r["f"].items()}
            gr = race(gcA, rc["t_entry"], d)
            rec["gold_futures_same_race"] = {f"+{int(T)}": gr["res"][T] for T in TPS} if gr else None
            rec["net_usd_fundednext_at_+20"] = round(100 * lots_for(rc["entry"]) * net_per_oz(rc, d, 20.0, r["hour"]), 0)
            rec["lots_650"] = lots_for(rc["entry"])
            rec["class"] = r["cls"]
        out.append(rec)
    return out


def nearest_losers(B: dict, k: int = 3) -> list:
    """For each reference trade, the k most similar same-class events that hit the stop before +$20."""
    keys = ("hour_utc", "atr_rel", "ret_1h", "ret_4h", "body_atr", "pd_pos", "room", "trend_h1", "struct")
    ev = [r for r in B["ev"] if r["race"] is not None]
    Fm = pd.DataFrame([{kk: r["f"].get(kk, np.nan) for kk in keys} for r in ev]).astype(float)
    mu, sd = Fm.mean(), Fm.std().replace(0, 1)
    Z = ((Fm - mu) / sd).fillna(0.0).to_numpy()
    out = []
    for tb, kind, typ, d in REFERENCE:
        t_bar = pd.Timestamp(tb, tz="UTC")
        w = [j for j, r in enumerate(ev) if r["t_bar"] == t_bar and r["d"] == d]
        if not w:
            continue
        j0 = w[0]
        cls = ev[j0]["cls"]
        pool = [j for j, r in enumerate(ev) if r["cls"] == cls and r["race"]["res"][20.0] == "L"]
        wins = [j for j, r in enumerate(ev) if r["cls"] == cls and r["race"]["res"][20.0] == "W"]
        dist = sorted(pool, key=lambda j: float(np.sqrt(((Z[j] - Z[j0]) ** 2).sum())))[:k]
        same = [r for r in ev if r["cls"] == cls]
        rec = {"reference": tb, "class": cls, "class_events": len(same),
               "class_at_+20": rates(same, 20.0), "class_at_+10": rates(same, 10.0),
               "winners_in_class": len(wins), "losers_in_class": len(pool), "nearest_losers": []}
        for j in dist:
            r = ev[j]
            rec["nearest_losers"].append({
                "signal_bar_utc": r["t_bar"].strftime("%Y-%m-%d %H:%M"), "dir": "BUY" if r["d"] == 1 else "SELL",
                "type": r["type"], "distance": round(float(np.sqrt(((Z[j] - Z[j0]) ** 2).sum())), 2),
                "result": {f"+{int(T)}": r["race"]["res"][T] for T in TPS},
                "mfe_before_stop": _r(r["race"]["mfe_before_stop"], 2),
                "state": {kk: _r(r["f"].get(kk)) for kk in keys + ("session",) if kk != "session"} |
                         {"session": r["f"]["session"]}})
        # where the reference sits among its class's losers and winners, feature by feature
        pct = {}
        for kk in CONT + BIN:
            xs_l = np.array([ev[j]["f"].get(kk, np.nan) for j in pool], float)
            xs_w = np.array([ev[j]["f"].get(kk, np.nan) for j in wins], float)
            v = ev[j0]["f"].get(kk, np.nan)
            if np.isfinite(v) and np.isfinite(xs_l).sum() >= 5:
                pct[kk] = {"value": _r(v), "pct_among_losers": round(100 * float(np.mean(xs_l[np.isfinite(xs_l)] < v)), 0),
                           "median_losers": _r(np.nanmedian(xs_l)),
                           "median_winners": _r(np.nanmedian(xs_w)) if np.isfinite(xs_w).any() else None}
        rec["reference_vs_class"] = pct
        out.append(rec)
    return out


def comparison(B: dict) -> dict:
    ev = [r for r in B["ev"] if r["race"] is not None]
    out = {}
    for T in (20.0, 10.0):
        dec = [r for r in ev if r["race"]["res"][T] in ("W", "L")]
        Fm = pd.DataFrame([r["f"] for r in dec])
        for s in SESS:
            Fm[f"sess_{s}"] = (Fm["session"] == s).astype(float)
        y = np.array([r["race"]["res"][T] == "W" for r in dec], int)
        day = np.array([r["tdate"] for r in dec])
        names = CONT + BIN + tuple(f"sess_{s}" for s in SESS)
        tab = {"all": feature_table(Fm, y, day, names)}
        for kind in ("sweep", "break"):
            m = np.array([r["kind"] == kind for r in dec])
            tab[kind] = feature_table(Fm[m].reset_index(drop=True), y[m], day[m], names)
        out[f"+{int(T)}"] = tab
    return out


def half_split(B: dict) -> dict:
    """Chronological check fixed before the run: on the first 32 trading days pick the features with Holm p < 0.05 at
    +$20 (all events); if none, the three with the largest |AUC - 0.5|. Measure only those on the last 32 days."""
    ev = [r for r in B["ev"] if r["race"] is not None and r["race"]["res"][20.0] in ("W", "L")]
    days = sorted({r["tdate"] for r in B["ev"]})
    cut = days[len(days) // 2]
    out = {"first_half_days": [str(pd.Timestamp(days[0], unit="D").date()), str(pd.Timestamp(cut - 1, unit="D").date())],
           "second_half_days": [str(pd.Timestamp(cut, unit="D").date()), str(pd.Timestamp(days[-1], unit="D").date())]}
    names = CONT + BIN
    parts = {}
    for nm, m in (("first", lambda r: r["tdate"] < cut), ("second", lambda r: r["tdate"] >= cut)):
        rr = [r for r in ev if m(r)]
        Fm = pd.DataFrame([r["f"] for r in rr])
        y = np.array([r["race"]["res"][20.0] == "W" for r in rr], int)
        day = np.array([r["tdate"] for r in rr])
        parts[nm] = (Fm, y, day, feature_table(Fm, y, day, names))
    first = parts["first"][3]
    picked = [r["feature"] for r in first if r.get("p_holm", 1) < 0.05]
    rule = "Holm p < 0.05 on the first half"
    if not picked:
        picked = [r["feature"] for r in sorted(first, key=lambda r: -abs(r["auc"] - 0.5))[:3]]
        rule = "none passed Holm on the first half: the three largest |AUC - 0.5| taken instead"
    Fm2, y2, d2, _ = parts["second"]
    out["selection_rule"] = rule
    out["picked"] = [next(r for r in first if r["feature"] == p) for p in picked]
    out["second_half"] = feature_table(Fm2, y2, d2, tuple(picked))
    out["n_first"], out["n_second"] = int(len(parts["first"][1])), int(len(y2))
    out["rate_first"] = round(100 * float(parts["first"][1].mean()), 1)
    out["rate_second"] = round(100 * float(y2.mean()), 1)
    return out


def random_benchmark(B: dict) -> dict:
    rnd = B["rnd"]
    out = {f"+{int(T)}": rates(rnd, T) for T in TPS}
    A = B["A"]
    by = {}
    for T in (10.0, 20.0):
        for key in ("trend_h1", "session"):
            g = {}
            for r in rnd:
                if r["race"]["res"][T] not in ("W", "L"):
                    continue
                if key == "trend_h1":
                    H = A["h1"]
                    t_dec = pd.Timestamp(A["t_ns"][r["i"]], tz="UTC") + pd.Timedelta(minutes=15)
                    k = int(np.searchsorted(H["end"], t_dec.value, side="right")) - 1
                    if k < 50:
                        continue
                    lab = "aligned" if np.sign(H["e20"][k] - H["e50"][k]) * r["d"] > 0 else "against"
                else:
                    hr = r["hour"]
                    lab = "ASIA" if (hr >= 22 or hr < 7) else "LONDON" if hr < 12 else "NY" if hr < 20 else "LATE"
                g.setdefault(lab, [0, 0])
                g[lab][0] += r["race"]["res"][T] == "W"
                g[lab][1] += 1
            by[f"+{int(T)} by {key}"] = {k: {"wins": v[0], "decided": v[1], "rate": round(100 * v[0] / v[1], 1),
                                             "wilson95": wilson(v[0], v[1])} for k, v in sorted(g.items())}
        # buy vs sell: the period's drift
        g = {}
        for r in rnd:
            if r["race"]["res"][T] in ("W", "L"):
                lab = "BUY" if r["d"] == 1 else "SELL"
                g.setdefault(lab, [0, 0])
                g[lab][0] += r["race"]["res"][T] == "W"
                g[lab][1] += 1
        by[f"+{int(T)} by direction"] = {k: {"wins": v[0], "decided": v[1], "rate": round(100 * v[0] / v[1], 1),
                                             "wilson95": wilson(v[0], v[1])} for k, v in sorted(g.items())}
    out["conditional"] = by
    return out


def _month(t: pd.Timestamp) -> int:
    return t.year * 100 + t.month


def events_vs_random(B: dict) -> dict:
    """Event rate minus the random rate, matched on calendar month and direction, with a day-cluster bootstrap.
    Corrected 2026-12-13: matching on the event's own trading day conditions on that day's path (on a driftless random
    walk it moved breakouts by about -13 points and sweep reversals by about +12; research/registrations/F4-WF.json
    amendment 1). The same-day figures are kept under "same_day_biased" for the record only."""
    t15 = B["A"]["t_ns"]
    rnd, rnd_day = {}, {}
    for r in B["rnd"]:
        m = _month(pd.Timestamp(t15[r["i"]], tz="UTC"))
        rnd.setdefault((m, r["d"]), []).append(r)
        rnd_day.setdefault((r["tdate"], r["d"]), []).append(r)
    out = {"matching": "calendar month and direction"}
    for T in TPS:
        dayrows = []
        for r in B["ev"]:
            if r["race"] is None or r["race"]["res"][T] not in ("W", "L"):
                continue
            pool = [x for x in rnd_day.get((r["tdate"], r["d"]), []) if x["race"]["res"][T] in ("W", "L")]
            if pool:
                dayrows.append((r["tdate"], float(r["race"]["res"][T] == "W") - np.mean([x["race"]["res"][T] == "W" for x in pool]), r["cls"]))
        out[f"+{int(T)} same_day_biased"] = _lift(dayrows)
        rows = []
        for r in B["ev"]:
            if r["race"] is None or r["race"]["res"][T] not in ("W", "L"):
                continue
            pool = [x for x in rnd.get((_month(r["t_bar"]), r["d"]), []) if x["race"]["res"][T] in ("W", "L")]
            if not pool:
                continue
            base = np.mean([x["race"]["res"][T] == "W" for x in pool])
            rows.append((r["tdate"], float(r["race"]["res"][T] == "W") - base, r["cls"]))
        out[f"+{int(T)}"] = _lift(rows)
        # per class, Holm over the classes with at least 15 decided entries
        cls = {}
        for c in sorted({x[2] for x in rows}):
            sub = [x for x in rows if x[2] == c]
            if len(sub) >= 15:
                cls[c] = _lift(sub)
        for c, ph in zip(cls, holm([v["p_boot"] for v in cls.values()])):
            cls[c]["p_holm"] = round(ph, 4)
        out[f"+{int(T)} by class"] = cls
    return out


def _lift(rows: list) -> dict:
    day = np.array([x[0] for x in rows])
    lift = np.array([x[1] for x in rows])
    bs = cluster_boot(lift, np.zeros(len(lift)), day, lambda x, y: float(np.mean(x)))
    p = float(min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean()))) if len(bs) else 1.0
    return {"n": len(rows), "lift_pts": round(100 * float(lift.mean()), 1),
            "ci95": [round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)],
            "p_boot": round(p, 4)}


def by_class(B: dict) -> dict:
    out = {}
    for cls in sorted({r["cls"] for r in B["ev"]}):
        rows = [r for r in B["ev"] if r["cls"] == cls]
        rec = {"events": len(rows), **{f"+{int(T)}": rates(rows, T) for T in TPS}}
        for dd, lab in ((1, "BUY"), (-1, "SELL")):
            sub = [r for r in rows if r["d"] == dd]
            rec[lab + " +20"] = rates(sub, 20.0)
        wins = [r["race"]["min"][20.0] for r in rows if r["race"] and r["race"]["res"][20.0] == "W"]
        rec["median_minutes_to_+20"] = float(np.median(wins)) if wins else None
        maes = [r["race"]["mae_before_t20"] for r in rows if r["race"] and r["race"]["mae_before_t20"] is not None]
        rec["median_mae_before_+20"] = round(float(np.median(maes)), 2) if maes else None
        mfes = [r["race"]["mfe_before_stop"] for r in rows if r["race"] and r["race"]["res"][20.0] == "L"]
        rec["median_mfe_of_losers"] = round(float(np.median(mfes)), 2) if mfes else None
        out[cls] = rec
    return out


def costs(B: dict) -> dict:
    ev = [r for r in B["ev"] if r["race"] is not None]
    out = {}
    for T in TPS:
        out[f"+{int(T)}"] = {"fundednext": money_stats(ev, T), "fundingpips_scenario": money_stats(ev, T, "fundingpips"),
                             "fundednext_spread_x2": money_stats(ev, T, spread_mult=2.0)}
    # execution delay: the same events entered 5 and 15 minutes later
    for lab, key in (("delay_5min", "race_delay5"), ("delay_15min", "race_delay15")):
        rows = [{**r, "race": r[key]} for r in ev if r[key] is not None]
        out[lab] = {f"+{int(T)}": rates(rows, T) for T in TPS}
        out[lab]["fundednext_+20"] = money_stats(rows, 20.0)
    out["random_+20_fundednext"] = money_stats(B["rnd"], 20.0)
    out["random_+10_fundednext"] = money_stats(B["rnd"], 10.0)
    p = 3700.0
    out["sizing_example"] = {"price": p, "lots": lots_for(p), "loss_at_stop_usd": round(100 * lots_for(p) * (STOP + BR.COMM * p + BR.STOP_SLIP + 0.37 * p / REF), 0),
                             "win_at_+20_usd": round(100 * lots_for(p) * (20 - BR.COMM * p - 0.37 * p / REF - BR.ENTRY_SLIP), 0),
                             "note": "the stop leg sizing rule is registered (S + commission + stop slippage); spread and entry slippage are paid on top, so the worst loss at the stop reaches slightly more than $650"}
    return out


def macro_measured(D: dict, B: dict) -> dict:
    """The relationships as they actually were in the span: correlation of gold's hourly % change with each series'
    same-hour change, and with its PREVIOUS hour (a lead would be usable; same-hour is not)."""
    b = D["b"]
    xh = b["c"].groupby(b.index.floor("1h")).last()
    xh = xh[xh.index >= B["start"]]
    rx = xh.pct_change()
    out = {}
    for key in ("dxy", "tnx", "eur", "si", "spx", "gc"):
        s, mins = D[key]
        sh = s["close"].groupby((s.index + pd.Timedelta(minutes=mins) - pd.Timedelta(seconds=1)).floor("1h")).last()
        sh.index = sh.index                                   # labelled by the hour in which the bar closed
        rs = sh.diff() if key == "tnx" else sh.pct_change()
        j = pd.concat([rx.rename("x"), rs.rename("m")], axis=1, sort=True).dropna()
        jl = pd.concat([rx.rename("x"), rs.shift(1).rename("m")], axis=1, sort=True).dropna()
        out[key] = {"hours": int(len(j)), "same_hour_corr": _r(j["x"].corr(j["m"])),
                    "previous_hour_corr": _r(jl["x"].corr(jl["m"])), "hours_lag": int(len(jl))}
    return out


def ledger_sample(D: dict, B: dict, ledger_root: str) -> dict:
    """The website's own forward-test entries (H2-H6), measured with the same race and the same state features."""
    A, A5, b = B["A"], B["A5"], D["b"]
    rows = []
    for t in BR.ledger_trades(ledger_root):
        t_sig = pd.Timestamp(t["entry_time"]) + pd.Timedelta(minutes=BR.TF_MIN[t["tf"]])
        if t_sig < B["start"] or t_sig >= END:
            continue
        d = 1 if t["dir"] == "LONG" else -1
        i = int(b.index.searchsorted(t_sig - pd.Timedelta(minutes=15), side="right")) - 1   # last 15m bar closed
        if i < 20:
            continue
        rc = race(A5, t_sig, d)
        if rc is None:
            continue
        rows.append({"arm": t["arm"], "tf": t["tf"], "d": d, "tdate": int(S.trading_date(pd.DatetimeIndex([t_sig]))[0]),
                     "hour": int(t_sig.hour), "race": rc, "f": features(A, D, i, d)})
    out = {"trades": len(rows), "by_arm": {}}
    for arm in sorted({r["arm"] for r in rows}):
        sub = [r for r in rows if r["arm"] == arm]
        out["by_arm"][arm] = {"n": len(sub), **{f"+{int(T)}": rates(sub, T) for T in TPS}}
    out["all"] = {f"+{int(T)}": rates(rows, T) for T in TPS}
    dec = [r for r in rows if r["race"]["res"][20.0] in ("W", "L")]
    Fm = pd.DataFrame([r["f"] for r in dec])
    y = np.array([r["race"]["res"][20.0] == "W" for r in dec], int)
    day = np.array([r["tdate"] for r in dec])
    out["features_+20"] = feature_table(Fm, y, day, tuple(x for x in CONT + BIN if x not in ("beyond_level", "equal_levels")))
    return out


def live_alerts(D: dict, B: dict, commit: str = MARKET) -> dict:
    """The website's live sweep / breakout alerts (outcome logs) and the phone delivery log, read-only."""
    recs = {}
    for n in [x for x in _git("ls-tree", "--name-only", commit, "outcomes/").split() if x.endswith(".jsonl")]:
        for line in _git("show", f"{commit}:{n}").splitlines():
            if line.strip():
                r = json.loads(line)
                recs[r["id"]] = r
    A5 = B["A5"]
    out = {"records": len(recs), "first": min(r["first_seen_utc"] for r in recs.values()),
           "last": max(r["logged_utc"] for r in recs.values())}
    groups = {}
    for r in recs.values():
        rec = r["record"]
        if r["kind"] == "sweep":
            g, t0 = "sweep 15m", rec.get("t_close")
        else:
            st = rec.get("stages", {})
            if "CONFIRMED" not in st:
                continue
            g, t0 = f"breakout {r['id'].split(':')[1]} confirmed", st["CONFIRMED"]["t"]
        if t0 is None:
            continue
        t0 = pd.Timestamp(int(t0), unit="s", tz="UTC")
        if t0 >= END:
            continue
        rc = race(A5, t0, int(rec["dir"]))
        if rc is None:
            continue
        own = rec.get("res") or (rec.get("shadow", {}).get("E1", {}).get("res"))
        groups.setdefault(g, []).append({"race": rc, "own_res": own})
    out["uniform_race"] = {g: {"n": len(v), **{f"+{int(T)}": rates(v, T) for T in TPS}} for g, v in sorted(groups.items())}
    # the four reference trades in the live logs: a live record on the same 15m bar close and direction
    found = []
    for tb, kind, typ, d in REFERENCE:
        tc = pd.Timestamp(tb, tz="UTC") + pd.Timedelta(minutes=15)
        hit = []
        for r in recs.values():
            rec = r["record"]
            st = rec.get("stages", {})
            times = [rec.get("t_close")] + [v.get("t") for v in st.values() if isinstance(v, dict)]
            times = [pd.Timestamp(int(x), unit="s", tz="UTC") for x in times if x]
            if int(rec.get("dir", 0)) == d and any(abs((x - tc).total_seconds()) <= 900 for x in times):
                t_id = pd.Timestamp(int(r["id"].split(":")[1] if r["kind"] == "sweep" else r["id"].split(":")[2]),
                                    unit="s", tz="UTC")
                hit.append({"id": r["id"], "kind": r["kind"], "bar_utc": t_id.strftime("%d %H:%M"),
                            "ref_kind": rec.get("ref_kind") or rec.get("primary"), "ref": rec.get("ref"),
                            "stages": sorted(st.keys()), "own_res": rec.get("res") or rec.get("shadow", {}).get("E1", {}).get("res")})
        found.append({"reference": tb, "live_records_within_15min": hit})
    out["reference_in_live_logs"] = found
    # delivery: states and latency from the stage's bar close to the send
    deliv = json.loads(_git("show", f"{commit}:alerts_delivery.json"))
    items = deliv if isinstance(deliv, list) else deliv.get("log", deliv.get("items", []))
    states, lat, keys = {}, [], {}
    for it in items if isinstance(items, list) else []:
        stt = it.get("final_state", "?")
        states[stt] = states.get(stt, 0) + 1
        for ek in it.get("event_keys", []) or []:
            keys[ek] = keys.get(ek, 0) + 1
            parts = ek.split(":")
            rid = ":".join(parts[:-1])
            stage = parts[-1]
            r = recs.get(rid)
            if r and stage in r["record"].get("stages", {}) and it.get("t"):
                ts = r["record"]["stages"][stage].get("t")
                if ts:
                    lat.append(float(it["t"]) - float(ts))
    lat = np.array(lat)
    out["delivery"] = {"messages": sum(states.values()), "final_states": states,
                       "event_keys": len(keys), "event_keys_sent_more_than_once": int(sum(1 for v in keys.values() if v > 1)),
                       "latency_s_from_stage_bar_close": {"n": int(len(lat)), "median": _r(np.median(lat), 0) if len(lat) else None,
                                                          "p90": _r(np.percentile(lat, 90), 0) if len(lat) else None,
                                                          "max": _r(lat.max(), 0) if len(lat) else None}}
    return out


def posthoc(B: dict) -> dict:
    """POST-HOC (chosen after reading the comparison tables, so hypothesis-generating only): the two strongest
    in-sample patterns, split by chronological half and by direction. Nothing here is a validated rule."""
    days = sorted({r["tdate"] for r in B["ev"]})
    cut = days[len(days) // 2]
    out = {}
    checks = (("sweeps: 15m structure against the trade (struct < 0) vs with it, at +20", "sweep", "struct", 20.0),
              ("sweeps: same, at +10", "sweep", "struct", 10.0),
              ("all events: room to the next opposing level >= $20 vs < $20, at +10", None, "room_ge_20", 10.0),
              ("all events: same, at +20", None, "room_ge_20", 20.0))
    for lab, kind, feat, T in checks:
        rows = [r for r in B["ev"] if r["race"] is not None and r["race"]["res"][T] in ("W", "L")
                and (kind is None or r["kind"] == kind)]
        rec = {}
        for part, m in (("all", lambda r: True), ("first half", lambda r: r["tdate"] < cut),
                        ("second half", lambda r: r["tdate"] >= cut), ("BUY", lambda r: r["d"] == 1),
                        ("SELL", lambda r: r["d"] == -1)):
            sub = [r for r in rows if m(r)]
            cell = {}
            for g, gm in (("yes", lambda r: r["f"][feat] > 0), ("no", lambda r: r["f"][feat] <= 0)):
                ss = [r for r in sub if gm(r)]
                k = sum(r["race"]["res"][T] == "W" for r in ss)
                cell[g] = {"wins": k, "decided": len(ss), "rate": round(100 * k / len(ss), 1) if ss else None,
                           "wilson95": wilson(k, len(ss))}
            rec[part] = cell
        out[lab] = rec
    # the same room split on the random entries: does room help any entry, or these events in particular?
    A, D = B["A"], B["D"]
    cnt = {}
    for r in B["rnd"]:
        room = features(A, D, r["i"], r["d"])["room"]
        g = "yes" if (not np.isfinite(room) or room >= 20) else "no"
        for T in (10.0, 20.0):
            if r["race"]["res"][T] in ("W", "L"):
                for part in ("all", "BUY" if r["d"] == 1 else "SELL"):
                    c = cnt.setdefault((T, part, g), [0, 0])
                    c[0] += r["race"]["res"][T] == "W"
                    c[1] += 1
    out["random entries: room >= $20 vs < $20"] = {
        f"+{int(T)} {part}": {g: {"wins": cnt[(T, part, g)][0], "decided": cnt[(T, part, g)][1],
                                  "rate": round(100 * cnt[(T, part, g)][0] / cnt[(T, part, g)][1], 1),
                                  "wilson95": wilson(*cnt[(T, part, g)])} for g in ("yes", "no")}
        for T in (10.0, 20.0) for part in ("all", "BUY", "SELL")}
    return out


def prior_research() -> dict:
    """The ten-year tick results already on record for the same event classes (read from the committed result files)."""
    out = {}
    for name in ("qpee_lb1_test", "qpee_lb1_development", "qpee_nr1_validation", "qpee_nr1_development"):
        p = os.path.join(ROOT, "research", "results", name + ".json")
        if os.path.exists(p):
            out[name] = {"sha256_16": hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]}
    return out


def run(ledger_root: str | None = None, commit: str = MARKET) -> dict:
    D = load(commit)
    B = build(D)
    days = sorted({r["tdate"] for r in B["ev"]})
    res = {
        "inputs": {"market_data_commit": commit, "forward_ledger_commit": LEDGER, "end": str(END),
                   "span_days": [str(pd.Timestamp(days[0], unit="D").date()), str(pd.Timestamp(days[-1], unit="D").date())],
                   "trading_days": len(days), "detector_events_raw": len(B["raw"]), "unique_entries": len(B["ev"]),
                   "entries_with_race": sum(1 for r in B["ev"] if r["race"] is not None),
                   "geometry": {"stop": STOP, "targets": TPS, "horizon_5m_bars": HORIZON, "tie": "stop first"},
                   "code_sha256_16": hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]},
        "reference_trades": ref_trades(B, D),
        "events_all": {f"+{int(T)}": rates(B["ev"], T) for T in TPS},
        "random": random_benchmark(B),
        "events_vs_random_same_day_direction": events_vs_random(B),
        "by_class": by_class(B),
        "nearest_losers": nearest_losers(B),
        "comparison": comparison(B),
        "half_split": half_split(B),
        "costs": costs(B),
        "macro_measured": macro_measured(D, B),
        "live_alerts": live_alerts(D, B, commit),
        "posthoc_hypotheses": posthoc(B),
        "prior_research_files": prior_research(),
        "costs_basis": COSTS,
    }
    days_perfect = {}
    for r in B["ev"]:
        if r["race"] is not None and r["race"]["res"][20.0] in ("W", "L"):
            days_perfect.setdefault(r["tdate"], []).append(r["race"]["res"][20.0] == "W")
    res["days_at_+20"] = {"days": len(days_perfect), "all_won": sum(all(v) for v in days_perfect.values()),
                          "all_lost": sum(not any(v) for v in days_perfect.values()),
                          "day_11_dec": [int(x) for x in days_perfect.get(int((pd.Timestamp("2026-12-11") - pd.Timestamp("1970-01-01")).days), [])]}
    if ledger_root:
        res["forward_ledger"] = ledger_sample(D, B, ledger_root)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--out", required=True)
    p.add_argument("--ledgers", help="a checkout of the forward-ledger branch at the pinned commit")
    a = ap.parse_args(argv)
    res = run(a.ledgers)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
        fh.write("\n")
    print(json.dumps({"out": a.out, "unique_entries": res["inputs"]["unique_entries"],
                      "events_+20": res["events_all"]["+20"], "random_+20": res["random"]["+20"]}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
