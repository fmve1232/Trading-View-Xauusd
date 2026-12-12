"""Replay on the operator's own MT5 M1 bars (read-only; writes AGGREGATES only; the input files stay outside the public
repository). Part of the execution-data review (docs/multibot/EXECUTION_DATA_REQUIREMENTS.md section 3: "agreement of
R1 / R2 prices with the bars the research used"); it is not strategy research and changes no rule.

  arms      every CLOSED forward trade of the arms (forward-ledger holdout/*_hN.json, all keys) inside the broker span:
            the broker fill at the entry moment (bid bars; ask = bid + the bar's spread), the alert's own stop / targets,
            which comes first on the broker's bars (stop first on a same-minute tie, as backtest.simulate), the
            operator's target (+$10 / +$15 / +$20 before the stop), and net R with commission and swap.
  geometry  random entries every 15 minutes: the share reaching +T before -S at the broker for a grid of S, and the
            net expectancy per trade, to show what a 90% hit rate requires.

  python audit/tools/broker_replay.py arms     --m1 m1.csv --offset offset.json --ledgers <forward-ledger>/holdout --out arms.json
  python audit/tools/broker_replay.py geometry --m1 m1.csv --offset offset.json --out geometry.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import execution_costs as X  # noqa: E402

POINT = 0.01
COMM = X.COMM_OBSERVED            # 0.0016% of the opening value, once per position (OBSERVED)
SWAP = {1: -1.07, -1: -0.47}      # $ per oz per rollover, Wednesday x3 (DOCUMENTED)
TF_MIN = {"5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240}
TARGETS = (10.0, 15.0, 20.0)
HORIZON_MIN = 3 * 1440


def load_m1(path: str, offset) -> pd.DataFrame:
    """Broker M1 bid bars in UTC with the ask derived from the bar's recorded spread. Rows without a measured offset
    are dropped (and counted by the caller)."""
    df = X.read_table(path)
    t_utc, _ = X.to_utc(X.server_times(df), offset)
    m = pd.DataFrame({c: pd.to_numeric(df[c], errors="coerce") for c in ("open", "high", "low", "close", "spread")})
    m.index = pd.DatetimeIndex(t_utc)
    m = m[m.index.notna()].dropna().sort_index()
    sp = m["spread"] * POINT
    m["ask_h"], m["ask_l"], m["ask_c"], m["ask_o"] = m["high"] + sp, m["low"] + sp, m["close"] + sp, m["open"] + sp
    return m


def rollovers(t0: pd.Timestamp, t1: pd.Timestamp) -> int:
    """New York 17:00 rollovers held, the one after a Wednesday counting 3."""
    ny0, ny1 = t0.tz_convert("America/New_York"), t1.tz_convert("America/New_York")
    d0 = (ny0 + pd.Timedelta(hours=7)).normalize()
    d1 = (ny1 + pd.Timedelta(hours=7)).normalize()
    k, d = 0, d0
    while d < d1:
        k += 3 if d.dayofweek == 2 else (0 if d.dayofweek >= 5 else 1)
        d += pd.Timedelta(days=1)
    return k


def arrays(m: pd.DataFrame) -> dict:
    return {"hiB": m["high"].to_numpy(float), "loB": m["low"].to_numpy(float), "clB": m["close"].to_numpy(float),
            "opB": m["open"].to_numpy(float), "hiA": m["ask_h"].to_numpy(float), "loA": m["ask_l"].to_numpy(float),
            "clA": m["ask_c"].to_numpy(float), "opA": m["ask_o"].to_numpy(float)}


def race(A: dict, i0: int, d: int, sl: float, levels: list, horizon: int = HORIZON_MIN):
    """From minute i0 (the fill's minute, filled at its open): for each level, 'T' if it is reached before the stop,
    'S' if the stop comes first (or in the same minute), None if neither within the horizon. A long closes on the bid,
    a short on the ask."""
    hi = (A["hiB"] if d == 1 else A["hiA"])[i0:i0 + horizon]
    lo = (A["loB"] if d == 1 else A["loA"])[i0:i0 + horizon]
    stop = (lo <= sl) if d == 1 else (hi >= sl)
    ks = int(np.argmax(stop)) if stop.any() else None
    out = []
    for lv in levels:
        hit = (hi >= lv) if d == 1 else (lo <= lv)
        kt = int(np.argmax(hit)) if hit.any() else None
        if kt is not None and (ks is None or kt < ks):
            out.append("T")
        elif ks is not None:
            out.append("S")
        else:
            out.append(None)
    return out


def plan_outcome(A: dict, i0: int, d: int, fill: float, sl: float, tp1: float, tp2: float, cap: int | None):
    """The arms' exit plan on broker bars: half at TP1 then the stop moves to the fill (from the next minute), the rest
    at TP2; stop first on a same-minute tie. cap = last minute index allowed (the ledger's own exit for FLIP / OPEN);
    returns (exit reason, list of (qty, price), exit minute index)."""
    hiS, loS, clS = (A["hiB"], A["loB"], A["clB"]) if d == 1 else (A["hiA"], A["loA"], A["clA"])
    n = len(hiS)
    end = min(n - 1, i0 + HORIZON_MIN if cap is None else cap)
    legs, stop, tp1_done = [], sl, False
    k = i0
    while k <= end:
        if (loS[k] <= stop) if d == 1 else (hiS[k] >= stop):
            return ("BE" if tp1_done else "SL"), legs + [(1.0 - 0.5 * tp1_done, stop)], k
        if not tp1_done and ((hiS[k] >= tp1) if d == 1 else (loS[k] <= tp1)):
            legs.append((0.5, tp1))
            tp1_done = True
        if (hiS[k] >= tp2) if d == 1 else (loS[k] <= tp2):
            if not tp1_done:
                legs.append((0.5, tp2))
                tp1_done = True
            return "TP2", legs + [(0.5, tp2)], k
        if tp1_done:
            stop = fill
        k += 1
    if cap is not None:
        return "CAP", legs + [(1.0 - 0.5 * tp1_done, float(clS[min(cap, n - 1)]))], min(cap, n - 1)
    return "UNRESOLVED", legs, None


def ledger_trades(root: str) -> list:
    rows = {}
    for p in glob.glob(os.path.join(root, "**", "*.json"), recursive=True):
        name = os.path.basename(p)
        parts = name.replace(".json", "").split("_")
        if len(parts) != 2 or parts[1] not in ("h2", "h3", "h4", "h5", "h6") or parts[0] not in TF_MIN:
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        d = d.get("trades", []) if isinstance(d, dict) else d
        for t in d:
            if isinstance(t, dict) and not t.get("open"):
                rows[(parts[0], parts[1], t["entry_time"], t["dir"])] = {**t, "tf": parts[0], "arm": parts[1]}
    return list(rows.values())


def replay_arms(m: pd.DataFrame, trades: list) -> dict:
    A = arrays(m)
    t_ms = m.index.as_unit("ms").asi8
    mod = (m.index.hour * 60 + m.index.minute).to_numpy()
    day = m.index.normalize().asi8
    first, last = m.index[0], m.index[-1]
    recs = []
    for t in trades:
        enter = pd.Timestamp(t["entry_time"]) + pd.Timedelta(minutes=TF_MIN[t["tf"]])      # the signal bar's close
        if enter < first or enter > last - pd.Timedelta(hours=1):
            continue
        d = 1 if t["dir"] == "LONG" else -1
        rec = {"arm": t["arm"], "tf": t["tf"], "ledger_reason": t["exit_reason"], "ledger_r": t["r"],
               "ledger_tp1": bool(t["tp1_hit"])}
        i0 = int(np.searchsorted(t_ms, enter.value // 10**6))                               # first minute at / after
        if i0 >= len(m) or (m.index[i0] - enter) > pd.Timedelta(minutes=2):
            recs.append({**rec, "status": "no broker quote within 2 minutes of the entry"})
            continue
        fill = float(A["opA"][i0] if d == 1 else A["opB"][i0])
        sl, tp1, tp2 = float(t["sl"]), float(t["tp1"]), float(t["tp2"])
        rec["fill_minus_ledger_entry"] = d * (fill - float(t["entry"]))                     # + = worse for the trader
        if d * (fill - sl) <= 0:
            recs.append({**rec, "status": "broker price already beyond the alert's stop"})
            continue
        cap = None
        if t["exit_reason"] in ("FLIP", "OPEN"):         # closed at the CLOSE of the exit bar: the last minute ending by then
            flip = pd.Timestamp(t["exit_time"]) + pd.Timedelta(minutes=TF_MIN[t["tf"]])
            cap = int(np.searchsorted(t_ms, flip.value // 10**6)) - 1
        why, legs, k = plan_outcome(A, i0, d, fill, sl, tp1, tp2, cap)
        tg = race(A, i0, d, sl, [fill + d * x for x in TARGETS])
        stop_usd = d * (fill - sl)
        # matched random baseline: the same direction and stop distance, at the same minute of the day on every other
        # day of the broker span (fill at that minute's open); share of decided races reaching each target first
        ctl = {x: [0, 0] for x in TARGETS}
        for j in np.nonzero((mod == mod[i0]) & (day != day[i0]))[0]:
            f2 = A["opA"][j] if d == 1 else A["opB"][j]
            for x, o in zip(TARGETS, race(A, j, d, f2 - d * stop_usd, [f2 + d * x for x in TARGETS])):
                if o is not None:
                    ctl[x][0] += o == "T"
                    ctl[x][1] += 1
        rec["stop_usd"] = stop_usd
        rec["day"] = int(day[i0])
        for x in TARGETS:
            rec[f"ctrl{int(x)}"] = ctl[x][0] / ctl[x][1] if ctl[x][1] >= 5 else None
            rec[f"geo{int(x)}"] = stop_usd / (stop_usd + x)
        rec.update(status="replayed", broker_reason=why, broker_tp1=any(q == 0.5 and abs(p - tp1) < 1e-9 for q, p in legs),
                   **{f"plus{int(x)}_first": o for x, o in zip(TARGETS, tg)})
        if k is not None:
            risk = abs(fill - sl)
            gross = sum(q * d * (p - fill) for q, p in legs)
            swap = SWAP[d] * rollovers(m.index[i0], m.index[k])
            rec["broker_r"] = (gross - COMM * fill + swap) / risk if risk > 0 else None
        recs.append(rec)
    df = pd.DataFrame(recs)
    out = {"broker_span_utc": [str(first), str(last)], "trades_in_span": int(len(df)), "by_arm": {}}
    if not len(df):
        return out
    out["status_counts"] = df["status"].value_counts().to_dict()
    for (arm, tf), g in df.groupby(["arm", "tf"]):
        r = g[g["status"] == "replayed"]
        res = {"in_span": int(len(g)), "replayed": int(len(r)), "status": g["status"].value_counts().to_dict()}
        if len(r):
            dec_l = r[r["ledger_reason"].isin(["SL", "SL_GAP", "TP2", "BE", "BE_GAP"]) | r["ledger_tp1"]]
            res.update({
                "fill_minus_ledger_entry_usd": X._pct(r["fill_minus_ledger_entry"].to_numpy(float), 3),
                "ledger_tp1_rate": float(r["ledger_tp1"].mean()), "broker_tp1_rate": float(r["broker_tp1"].mean()),
                "tp1_same_outcome": float((r["ledger_tp1"] == r["broker_tp1"]).mean()),
                "ledger_mean_r": float(r["ledger_r"].mean()),
                "broker_mean_r": float(r["broker_r"].dropna().mean()) if r["broker_r"].notna().any() else None,
                "broker_reasons": r["broker_reason"].value_counts().to_dict(), "decided_in_ledger": int(len(dec_l))})
            res["stop_usd"] = X._pct(r["stop_usd"].to_numpy(float), 2)
            for x in TARGETS:
                col = r[f"plus{int(x)}_first"]
                dec = col.isin(["T", "S"]).to_numpy()
                ok = dec & r[f"ctrl{int(x)}"].notna().to_numpy()
                win = (col == "T").to_numpy(float)
                res[f"plus{int(x)}_before_stop"] = {
                    "decided": int(dec.sum()), "share": float(win[dec].mean()) if dec.any() else None,
                    "wilson95": X_wilson(int(win[dec].sum()), int(dec.sum())),
                    "matched_random": float(r[f"ctrl{int(x)}"].to_numpy(float)[ok].mean()) if ok.any() else None,
                    "lift": float((win[ok] - r[f"ctrl{int(x)}"].to_numpy(float)[ok]).mean()) if ok.any() else None,
                    "lift_ci95": day_boot(win[ok] - r[f"ctrl{int(x)}"].to_numpy(float)[ok], r["day"].to_numpy()[ok])
                    if ok.sum() >= 5 else None,
                    "no_information_rate": float(r[f"geo{int(x)}"].to_numpy(float)[dec].mean()) if dec.any() else None}
        out["by_arm"][f"{arm}|{tf}"] = res
    return out


def X_wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(float(mid - half), 4), round(float(mid + half), 4)]


def day_boot(y: np.ndarray, day: np.ndarray, b: int = 4000, seed: int = 20261212) -> list:
    """Day-cluster bootstrap 95% interval of a mean (resample trading days)."""
    u, inv = np.unique(day, return_inverse=True)
    s = np.bincount(inv, weights=y, minlength=len(u))
    c = np.bincount(inv, minlength=len(u)).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(u), (b, len(u)))
    bs = s[pick].sum(1) / c[pick].sum(1)
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def geometry(m: pd.DataFrame, stops=(5, 8, 10, 13, 20, 30, 50, 75, 100, 135, 150, 200), step_min: int = 15) -> dict:
    """Random entries (both directions) at every 15th broker minute: the share reaching +T before -S at the broker, and
    the net result per trade in $ / oz and in R over EVERY entry: a race still open at the horizon is closed at the
    closing-side price then (dropping it would bias the hit rate and the result upward). Spread is inside the quotes;
    commission once; swap ignored."""
    A = arrays(m)
    idx = np.arange(0, len(m) - 1, step_min)
    comm = COMM * float(np.mean(A["clB"]))
    days = m.index.normalize().asi8
    out = {"entries_per_direction": int(len(idx)), "commission_usd_per_oz": comm, "horizon_minutes": HORIZON_MIN,
           "trading_days": int(len(np.unique(days))), "cells": [],
           "note": "entries every 15 minutes overlap; the day-cluster interval understates the uncertainty of multi-day races"}
    for T in TARGETS:
        for S in stops:
            wins = losses = 0
            pnl, dd = [], []
            for d in (1, -1):
                for i in idx:
                    j = i + 1
                    dd.append(days[j])
                    fill = A["opA"][j] if d == 1 else A["opB"][j]
                    o = race(A, j, d, fill - d * S, [fill + d * T])[0]
                    if o == "T":
                        wins += 1
                        pnl.append(T)
                    elif o == "S":
                        losses += 1
                        pnl.append(-S)
                    else:
                        k = min(j + HORIZON_MIN, len(A["clB"])) - 1
                        pnl.append(d * ((A["clB"][k] if d == 1 else A["clA"][k]) - fill))
            n = wins + losses
            ev = float(np.mean(pnl)) - comm
            ci = day_boot(np.asarray(pnl, float) - comm, np.asarray(dd))
            out["cells"].append({"target": T, "stop": S, "entries": len(pnl), "decided": n, "open_at_horizon": len(pnl) - n,
                                 "hit_rate": wins / n if n else None, "wilson95": X_wilson(wins, n),
                                 "no_information_rate": S / (S + T), "net_usd_per_oz": ev, "net_usd_ci95": ci,
                                 "net_r": ev / S, "net_r_ci95": [ci[0] / S, ci[1] / S]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("arms", "geometry"):
        p = sub.add_parser(name)
        p.add_argument("--m1", required=True)
        p.add_argument("--offset", required=True, help="hours, or the JSON written by execution_costs.py offset")
        p.add_argument("--out", required=True)
        if name == "arms":
            p.add_argument("--ledgers", required=True)
    a = ap.parse_args(argv)
    off = json.load(open(a.offset)) if a.offset.endswith(".json") else float(a.offset)
    m = load_m1(a.m1, off)
    res = replay_arms(m, ledger_trades(a.ledgers)) if a.cmd == "arms" else geometry(m)
    res["source"] = "broker M1 bid bars, ask = bid + the bar's recorded spread (OBSERVED); aggregates only"
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=float)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
