"""QPEE-TF1 (research/registrations/QPEE-TF1.json): does the tick flow inside the alert bar raise the share of QPEE-LB1's
sweep and breakout events that reach +10 s before the stop? HistData ticks 2010-2019, one partition read once, nothing
fitted. RESEARCH ONLY: never imported by production.

Reused unchanged: QPEE-LB1's events (`qpee_lb1.detect`), its trade rows (`qpee_lb1.simulate`: R1 for sweeps, E0 for
breakouts; the H2C rows it also makes are dropped, H2C is not part of this study), and its exits, costs, sizing, matched
random control and statistics (`qpee_sw1`, `qpee_stats`). New here: the tick-flow features and the four filters.

  python -m quantum.research.qpee_tf1 run --cache <dir> --out research/results/qpee_tf1.json --trials research/trials.jsonl --workers 4

Readings of the registration fixed here, before any run:
- mid = (bid + ask) / 2, rounded to 4 decimals (HistData prices carry 3), so two equal mids are equal numbers and the
  tick rule never classes binary rounding noise as a move. The level L of a sweep is rounded the same way.
- The tick rule runs through each New York 17:00 trading day from its first tick: the first tick is not classed, and
  an unchanged mid keeps the last direction, so ticks before the day's first change are not classed either (as
  quantum/mt5.py footprint(), which skips a zero direction).
- N's baseline: the previous 20 trading days (the trading dates of the 15-minute bars before the event's day); of
  those, the days that have ticks in the same 15-minute New York clock slot; MISSING when fewer than 10 such days, or
  when their median of classed ticks is 0 (no ratio).
- Fw is defined for sweeps only, as registered; a breakout's Fw is MISSING and no breakout filter reads it.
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
from . import qpee_stats as Q
from . import qpee_sw1 as S
from . import qpee_sweep_data as D

REG = "QPEE-TF1"
YEARS = (2010, 2019)
TPS = L.TPS                               # (10, 15, 20); +10 decides, +15 / +20 are reported
T_DECIDE = 10.0
BAR_MS = 900000
LAST_MS = 300000
MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 5, 5  # classed ticks below which a feature is MISSING
N_WINDOW, N_MIN_DAYS = 20, 10
MIN_DECIDED_PASS = 300
ENTRY = {"sweep": "R1", "break": "E0"}
FILTERS = {"TF-S1": ("sweep", "Fw > 0"), "TF-S2": ("sweep", "Fl > 0"), "TF-B1": ("break", "Fd > 0"),
           "TF-B2": ("break", "Fd > 0 and N > 1")}
FEATS = ("Fd", "Fw", "Fl", "N")
SEED = L.SEED


class LockedError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ ticks and the tick rule
def mid_of(bid, ask) -> np.ndarray:
    return np.round((np.asarray(bid, float) + np.asarray(ask, float)) / 2, 4)


def tick_dirs(mid: np.ndarray) -> np.ndarray:
    """The tick rule over one run of mids: +1 above the previous mid, -1 below, an unchanged mid keeps the last
    direction; 0 = not classed (the first tick, and unchanged ticks before the first change)."""
    mid = np.asarray(mid, float)
    n = len(mid)
    s = np.zeros(n, np.int8)
    if n > 1:
        s[1:] = np.sign(np.diff(mid)).astype(np.int8)
    pos = np.where(s != 0, np.arange(n), -1)
    last = np.maximum.accumulate(pos) if n else pos
    return np.where(last >= 0, s[np.maximum(last, 0)], 0).astype(np.int8)


def day_bounds_ms(tdate: int) -> tuple[int, int]:
    """[17:00 New York of the eve, 17:00 New York of the trading date), in epoch ms (S.trading_date's rollover)."""
    d = pd.Timestamp("1970-01-01") + pd.Timedelta(days=int(tdate))
    s = (d - pd.Timedelta(hours=7)).tz_localize(S.NY).tz_convert("UTC")
    e = (d + pd.Timedelta(hours=17)).tz_localize(S.NY).tz_convert("UTC")
    return int(s.value // 10**6), int(e.value // 10**6)


def ny_offset_ms(t_ms: int) -> int:
    return int(pd.Timestamp(int(t_ms), unit="ms", tz="UTC").tz_convert(S.NY).utcoffset().total_seconds() * 1000)


def slot_of(t_ms, off_ms: int):
    """The 15-minute New York clock slot (0 .. 95) of epoch-ms times, given the day's New York offset."""
    return ((np.asarray(t_ms, np.int64) + off_ms) // BAR_MS) % 96


def day_ticks(cache: str, tdate: int, end_ms: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(t ms, mid) of every cached tick of one trading day in time order (stable: file order within a millisecond).
    end_ms cuts the day earlier (exclusive); nothing at or after it is read into the result."""
    s, e = day_bounds_ms(tdate)
    if end_ms is not None:
        e = min(e, int(end_ms))
    ts, ms = [], []
    read = D.hour_ticks.__wrapped__                                    # uncached: one pass, no memory build-up
    for h in range(s // 3600000, (e - 1) // 3600000 + 1):
        tk = read(cache, pd.Timestamp(h * 3600, unit="s", tz="UTC").isoformat())
        if tk is None or not len(tk["t"]):
            continue
        k = (tk["t"] >= s) & (tk["t"] < e)
        ts.append(tk["t"][k])
        ms.append(mid_of(tk["bid"][k], tk["ask"][k]))
    if not ts:
        return np.zeros(0, np.int64), np.zeros(0)
    t, m = np.concatenate(ts), np.concatenate(ms)
    o = np.argsort(t, kind="stable")
    return t[o], m[o]


# ------------------------------------------------------------------------------------------------ features
def _flow(dirs: np.ndarray, mask: np.ndarray) -> tuple[int, int]:
    return int(((dirs > 0) & mask).sum()), int(((dirs < 0) & mask).sum())


def bar_features(t: np.ndarray, mid: np.ndarray, dirs: np.ndarray, t0: int, d: int, side: int, level: float,
                 kind: str) -> dict:
    """Fd, Fw, Fl of one event from its trading day's ticks STRICTLY BEFORE t0 (the event bar's close); None = MISSING.
    d = trade direction, side = the level's side (+1 high, -1 low)."""
    lo, hi = int(np.searchsorted(t, t0 - BAR_MS, "left")), int(np.searchsorted(t, t0, "left"))
    tb, mb, db = t[lo:hi], mid[lo:hi], dirs[lo:hi]
    every = np.ones(len(db), bool)
    up, dn = _flow(db, every)
    out = {"bar_ticks": int(len(db)), "bar_classed": up + dn, "Fd": d * (up - dn) / (up + dn) if up + dn >= MIN_BAR else None}
    if kind == "sweep":
        ub, nb = _flow(db, side * (mb - round(float(level), 4)) > 0)
        out.update(beyond_classed=ub + nb, Fw=-d * (ub - nb) / (ub + nb) if ub + nb >= MIN_BEYOND else None)
    else:
        out.update(beyond_classed=None, Fw=None)
    ul, nl = _flow(db, tb >= t0 - LAST_MS)
    out.update(last_classed=ul + nl, Fl=d * (ul - nl) / (ul + nl) if ul + nl >= MIN_LAST else None)
    return out


def day_pass(cache: str, tdate: int, evs: list) -> tuple[np.ndarray, np.ndarray, list]:
    """One trading day: classed ticks and ticks per New York clock slot (96 each), and the bar features of the day's
    events [(k, ev, kind)]. The tick rule runs from the day's first tick."""
    t, mid = day_ticks(cache, tdate)
    dirs = tick_dirs(mid)
    s, _ = day_bounds_ms(tdate)
    off = ny_offset_ms(s)
    sl = slot_of(t, off)
    classed = np.bincount(sl[dirs != 0], minlength=96)[:96].astype(np.int64)
    ticks = np.bincount(sl, minlength=96)[:96].astype(np.int64)
    feats = []
    for k, ev, kind in evs:
        t0 = S.bar_end_ms(ev)
        d = ev["side"] if kind == "break" else -ev["side"]
        f = bar_features(t, mid, dirs, t0, d, ev["side"], ev["level"], kind)
        f.update(ev=k, tdate=int(tdate), slot=int(slot_of([t0 - BAR_MS], off)[0]), kind=kind, d=d)
        feats.append(f)
    return classed, ticks, feats


_POOL: dict = {}


def _days_chunk(days):
    out = []
    for td in days:
        c, n, f = day_pass(_POOL["cache"], td, _POOL["by_day"].get(td, []))
        out.append((td, c, n, f))
    return out


def activity(feats: list, days: list, classed: dict, ticks: dict) -> None:
    """N for each event in place: the bar's classed ticks / the median classed ticks of its slot over the previous
    N_WINDOW trading days that have ticks in that slot; MISSING (None) below N_MIN_DAYS such days or a zero median."""
    pos = {td: i for i, td in enumerate(days)}
    for f in feats:
        i = pos[f["tdate"]]
        prev = days[max(0, i - N_WINDOW):i]
        v = [classed[td][f["slot"]] for td in prev if ticks[td][f["slot"]] > 0]
        med = float(np.median(v)) if len(v) >= N_MIN_DAYS else None
        f["n_days"] = len(v)
        f["N"] = f["bar_classed"] / med if med else None


def features(mk: S.Market, events: list, years: tuple, workers: int = 1) -> pd.DataFrame:
    """The features of every kept (not excluded) event in `years`, one row per event index k; identical whatever the
    worker count. Every trading day of the loaded data is read once (the N baseline needs days without events)."""
    days = sorted(int(x) for x in pd.unique(mk.b15["tdate"].to_numpy()))
    by_day: dict = {}
    for k, (ev, kind) in enumerate(events):
        if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]:
            by_day.setdefault(int(ev["tdate"]), []).append((k, ev, kind))
    _POOL.update(cache=mk.cache, by_day=by_day)
    if workers <= 1 or len(days) < 2 * workers:
        parts = [_days_chunk(days)]
    else:
        import multiprocessing as mp
        n = max(1, len(days) // (workers * 8))
        chunks = [days[i:i + n] for i in range(0, len(days), n)]
        with mp.get_context("fork").Pool(workers) as pool:
            parts = pool.map(_days_chunk, chunks)
    _POOL.clear()
    classed, ticks, feats = {}, {}, []
    for p in parts:
        for td, c, n, f in p:
            classed[td], ticks[td] = c, n
            feats += f
    activity(feats, days, classed, ticks)
    df = pd.DataFrame(feats)
    if not len(df):
        return pd.DataFrame(columns=["kind", "bar_classed", *FEATS]).rename_axis("ev")
    return df.sort_values("ev", kind="mergesort").set_index("ev")


# ------------------------------------------------------------------------------------------------ filters and statistics
def keep(f: pd.DataFrame, name: str) -> pd.Series:
    """The filter's YES per event (a MISSING feature says NO), on the events of its kind."""
    kind, _ = FILTERS[name]
    g = f[f["kind"] == kind]
    fd, fw, fl, nn = (pd.to_numeric(g[c], errors="coerce") for c in FEATS)
    rule = {"TF-S1": fw > 0, "TF-S2": fl > 0, "TF-B1": fd > 0, "TF-B2": (fd > 0) & (nn > 1)}[name]
    return rule.fillna(False).astype(bool)


def rows_of(df: pd.DataFrame, kind: str, T: float, evs=None) -> pd.DataFrame:
    m = (df["kind"] == kind) & (df["entry"] == ENTRY[kind]) & (df["T"] == T)
    if evs is not None:
        m &= df["ev"].isin(set(evs))
    return df[m]


def _taken(g: pd.DataFrame) -> pd.DataFrame:
    return g[g["taken"] == True].sort_values(["day", "ev"], kind="mergesort")


def kept_vs_dropped(g_keep: pd.DataFrame, g_drop: pd.DataFrame) -> dict:
    """Target-first of the kept events minus the dropped ones (decided trades, day clusters resampled jointly)."""
    a, b = _taken(g_keep), _taken(g_drop)
    a, b = a[a["win"].notna()], b[b["win"].notna()]
    return Q.boot_diff(a["win"].to_numpy(float), a["day"].to_numpy(), b["win"].to_numpy(float), b["day"].to_numpy(),
                       seed=SEED)


def verdicts(df: pd.DataFrame, f: pd.DataFrame) -> dict:
    """The registered family: the four filters at +10 s, Holm over four. PASS = Holm one-sided p < 0.05 with a positive
    lift over matched random AND the day-cluster 95% lower bound of net R > 0 AND at least 300 decided."""
    res, ps = {}, []
    for name in FILTERS:
        kind = FILTERS[name][0]
        kept = keep(f, name)
        g = rows_of(df, kind, T_DECIDE, kept.index[kept]) if len(df) else pd.DataFrame()
        st = S.cell_stats(_taken(g), full=False) if len(g) else {"n": 0, "decided": 0}
        st["mde_lift"] = L.mde(st.get("lift"))
        res[name] = {"filter": FILTERS[name][1], "kind": kind, "entry": ENTRY[kind], "T": T_DECIDE, **st}
        ps.append((st.get("lift") or {}).get("p_one_sided"))
    for name, p in zip(FILTERS, Q.holm(ps)):
        st = res[name]
        lo = ((st.get("net_r") or {}).get("ci95") or [None])[0]
        ok = p is not None and p < 0.05 and ((st.get("lift") or {}).get("mean") or 0) > 0 and lo is not None and lo > 0
        st["holm_p"] = p
        st["verdict"] = "INSUFFICIENT" if st.get("decided", 0) < MIN_DECIDED_PASS else ("PASS" if ok else "FAIL")
    return res


def feature_table(f: pd.DataFrame) -> dict:
    out = {}
    for kind in ("sweep", "break"):
        g = f[f["kind"] == kind]
        row = {"events": int(len(g))}
        for c in FEATS:
            if kind == "break" and c == "Fw":
                continue
            v = pd.to_numeric(g[c], errors="coerce") if c in g else pd.Series(dtype=float)
            row[c] = {"missing": int(v.isna().sum()), "positive": int((v > (1 if c == "N" else 0)).sum()),
                      "quantiles": Q.quant(v.to_numpy(float), (10, 25, 50, 75, 90))}
        row["bar_classed"] = Q.quant(g["bar_classed"].to_numpy(float), (10, 25, 50, 75, 90)) if len(g) else None
        out[kind] = row
    return out


def tables(df: pd.DataFrame, f: pd.DataFrame, events: list) -> dict:
    ev = pd.DataFrame([dict(e, kind=k) for e, k in events if YEARS[0] <= e["t_bar"].year <= YEARS[1]])
    out = {"events": {}, "features": feature_table(f) if len(f) else {}, "unfiltered": {}, "filters": {}}
    if len(ev):
        for (kind, grp), g in ev.groupby(["kind", "group"]):
            out["events"][f"{kind}:{grp}"] = {"events": int(len(g)), "excluded": int(g["excluded"].sum()),
                                              "kept": int((~g["excluded"]).sum())}
    if not len(df):
        return out
    for kind in ("sweep", "break"):
        for T in TPS:
            out["unfiltered"][f"{ENTRY[kind]}|{T:g}"] = L.cell(rows_of(df, kind, T))
    for name in FILTERS:
        kind = FILTERS[name][0]
        kept = keep(f, name)
        yes, no = kept.index[kept], kept.index[~kept]
        t = {"filter": FILTERS[name][1], "kind": kind, "entry": ENTRY[kind], "events": int(len(kept)),
             "kept_events": int(kept.sum()), "cells": {}, "dropped": {}, "kept_minus_dropped": {}}
        for T in TPS:
            gk, gd = rows_of(df, kind, T, yes), rows_of(df, kind, T, no)
            t["cells"][f"{T:g}"] = L.cell(gk)
            t["dropped"][f"{T:g}"] = L.cell(gd, full=False)
            t["kept_minus_dropped"][f"{T:g}"] = kept_vs_dropped(gk, gd)
        out["filters"][name] = t
    return out


# ------------------------------------------------------------------------------------------------ run
def code_hash() -> str:
    return hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]


REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
REUSED = ("quantum/research/qpee_lb1.py", "quantum/research/qpee_sw1.py", "quantum/research/qpee_stats.py",
          "quantum/research/qpee_formulas.py", "quantum/mt5.py")


def reused_hashes() -> dict:
    """The reused files' sha256 (16) now, and whether each equals the registration's (code_sha256_16_at_registration)."""
    reg = json.load(open(os.path.join(REPO, "research", "registrations", "QPEE-TF1.json")))
    pinned = reg["reused_unchanged"]["code_sha256_16_at_registration"]
    now = {p: hashlib.sha256(open(os.path.join(REPO, p), "rb").read()).hexdigest()[:16] for p in REUSED}
    return {"now": now, "unchanged_since_registration": all(now[p] == pinned.get(p) for p in REUSED)}


def run(cache: str, workers: int = 1) -> dict:
    years = list(range(YEARS[0], YEARS[1] + 1))
    mk = S.load_market(cache, years)
    events = L.detect(mk.b15)
    df = L.simulate(mk, events, YEARS, workers)
    if len(df):
        df = df[df["entry"].isin(list(ENTRY.values()))].reset_index(drop=True)
    f = features(mk, events, YEARS, workers)
    res = {"registration": REG, "years": list(YEARS), "loaded_years": years,
           "read_status": "read data: every year's prices and the base events' outcomes were read by QPEE-SW1 / -NR1 / "
                          "-LB1; a pass reads PROMISING ON READ DATA, never a validated edge",
           "code_sha256": code_hash(),
           "reused_code_sha256": reused_hashes(),
           "input_sha256": S.input_hash(cache, years),
           "minutes_content_sha256": hashlib.sha256(mk.t.tobytes() + mk.arr["mc"].tobytes()).hexdigest()[:16],
           "tables": tables(df, f, events)}
    res["verdicts"] = verdicts(df, f)
    passed = [k for k, v in res["verdicts"].items() if v.get("verdict") == "PASS"]
    res["verdict"] = ("PROMISING ON READ DATA: a forward test (Phase 2) is needed, separately proposed and approved"
                      f" ({', '.join(passed)})" if passed else "NO TICK-FLOW EDGE")
    return res


def trial_lines(res: dict, path: str) -> int:
    from . import harness as H
    n = 0
    for key, st in res["verdicts"].items():
        nr = st.get("net_r") or {}
        H.log_trial(path, {"registration": REG, "run": "r1", "partition": "2010-2019 (read data)", "kind": "candidate",
                           "code_sha256": res["code_sha256"], "input_sha256": res["input_sha256"], "unit": f"{key}|10",
                           "family": "TF", "n": st.get("n"), "decided": st.get("decided"), "tp_first": st.get("tp_first"),
                           "net_r_mean": nr.get("mean"), "net_r_ci95": nr.get("ci95"),
                           "lift_mean": (st.get("lift") or {}).get("mean"), "holm_p": st.get("holm_p"),
                           "verdict": st.get("verdict")})
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run",))
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    repo = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.commonpath([repo, os.path.abspath(a.cache)]) == repo:
        raise SystemExit("the tick cache must stay OUTSIDE the repository")
    if os.path.exists(a.out):
        raise LockedError(f"the partition is read once: {a.out} exists")
    res = run(a.cache, a.workers)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1, default=S._json)
    if a.trials:
        print(f"{trial_lines(res, a.trials)} trial lines appended")
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
