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
  python audit/tools/broker_replay.py corrections --m1 m1.csv --offset offset.json --ledgers <forward-ledger>/holdout --out corrections.json
            (the 12 Dec correction report: the same entries and races with every cost line, block intervals, the
            ledger's own gross / cost split, the $650 sizing, and the missing-data inventory)
  python audit/tools/broker_replay.py armstats --m1 m1.csv --offset offset.json --ledgers <forward-ledger>/holdout --out arm_stats.json
            (per-trade statistics: win rate, average win / loss, mean, sum, maximum drawdown in R and $, for the broker
            replay with every cost line and for the website's own forward record under the current freeze key)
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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from quantum.research import qpee_formulas as F  # noqa: E402  (the registered $650 sizing rule)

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


def arm_records(m: pd.DataFrame, trades: list):
    """One record per closed forward-test trade inside the broker span (the replay; aggregated by replay_arms)."""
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
            rec.update(gross_oz=gross, comm_oz=-COMM * fill, swap_oz=swap, risk_oz=risk, fill_px=fill,
                       stop_exit=why in ("SL", "BE"), entry_ms=int(t_ms[i0]), exit_ms=int(t_ms[k]))
        recs.append(rec)
    return pd.DataFrame(recs), first, last


def replay_arms(m: pd.DataFrame, trades: list) -> dict:
    df, first, last = arm_records(m, trades)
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


ENTRY_SLIP = 0.20     # $ / oz per market entry: ASSUMED in the cost model (EXECUTION_DATA_REQUIREMENTS section 2)
STOP_SLIP = 0.07      # $ / oz per stop exit: the cost model's OBSERVED value (maximum of 4 fills)
SPREAD_SCREEN = {"07-20": 0.37, "asia": 0.50}   # December screen readings (section 7), for the spread sensitivity


def block_boot(y: np.ndarray, day: np.ndarray, block: int = 3, b: int = 4000, seed: int = 20261212) -> list:
    """Bootstrap 95% interval of a mean, resampling blocks of `block` consecutive trading days (with replacement):
    races up to 3 days long that start on neighbouring days stay in one block."""
    u, inv = np.unique(day, return_inverse=True)
    blk = np.arange(len(u)) // block
    g = blk[inv]
    nb = int(blk.max()) + 1
    s = np.bincount(g, weights=y, minlength=nb)
    c = np.bincount(g, minlength=nb).astype(float)
    pick = np.random.default_rng(seed).integers(0, nb, (b, nb))
    bs = s[pick].sum(1) / c[pick].sum(1)
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def race_at(hi, lo, i0: int, d: int, sl: float, tp: float, horizon: int = HORIZON_MIN):
    """As race() for one target, on given high / low arrays, also returning the deciding minute (None if open)."""
    h, l_ = hi[i0:i0 + horizon], lo[i0:i0 + horizon]
    stop = (l_ <= sl) if d == 1 else (h >= sl)
    hit = (h >= tp) if d == 1 else (l_ <= tp)
    ks = int(np.argmax(stop)) if stop.any() else None
    kt = int(np.argmax(hit)) if hit.any() else None
    if kt is not None and (ks is None or kt < ks):
        return "T", i0 + kt
    if ks is not None:
        return "S", i0 + ks
    return None, None


def swap_nights(m: pd.DataFrame) -> np.ndarray:
    """Cumulative rollover weight at each minute over the FULL calendar (New York 17:00 trading dates; a Wednesday
    date counts 3, weekend dates 0, every other date 1, with or without quotes), so nights(i, k) = W[k] - W[i]: the
    same count as rollovers() (tested)."""
    ny = m.index.tz_convert("America/New_York")
    td = ((ny + pd.Timedelta(hours=7)).tz_localize(None).normalize())
    cal = pd.date_range(td.min(), td.max(), freq="D")
    w = np.where(cal.dayofweek == 2, 3, np.where(cal.dayofweek >= 5, 0, 1))
    cum = np.r_[0, np.cumsum(w)[:-1]]
    return cum[cal.get_indexer(td)]


def geometry_costs(m: pd.DataFrame, stops=(5, 8, 10, 13, 20, 30, 50, 75, 100, 135, 150, 200), step_min: int = 15) -> dict:
    """The SAME random entries and races as geometry(), with every cost line separated, per entry:
    gross at mid (the race on mid prices), the spread effect (the race on the broker's bid / ask minus the mid race),
    commission (once), slippage (entry ASSUMED, stop exits), swap (rollovers held to the exit or the horizon).
    Unresolved races are closed at the horizon (mark to market). Intervals: day clusters and 3-trading-day blocks."""
    A = arrays(m)
    sp = (m["spread"] * POINT).to_numpy(float)
    mid = {"hi": A["hiB"] + sp / 2, "lo": A["loB"] + sp / 2, "op": A["opB"] + sp / 2, "cl": A["clB"] + sp / 2}
    W = swap_nights(m)
    days = m.index.normalize().asi8
    hrs = m.index.hour.to_numpy()
    idx = np.arange(0, len(m) - 1, step_min)
    n = len(A["clB"])
    out = {"entries_per_direction": int(len(idx)), "horizon_minutes": HORIZON_MIN, "utc_days": int(len(np.unique(days))),
           "cost_inputs": {"commission_rate": COMM, "entry_slippage_usd_assumed": ENTRY_SLIP, "stop_slippage_usd": STOP_SLIP,
                           "swap_usd_per_oz_night": SWAP, "spread": "inside the broker quotes (ask = bid + the M1 spread field)"},
           "cells": []}
    for T in TARGETS:
        for S in stops:
            rows = []
            for d in (1, -1):
                for i in idx:
                    j = i + 1
                    fq = A["opA"][j] if d == 1 else A["opB"][j]
                    oq, kq = race_at(A["hiB"] if d == 1 else A["hiA"], A["loB"] if d == 1 else A["loA"], j, d, fq - d * S, fq + d * T)
                    k_end = min(j + HORIZON_MIN, n) - 1
                    pq = T if oq == "T" else -S if oq == "S" else d * ((A["clB"][k_end] if d == 1 else A["clA"][k_end]) - fq)
                    fm = mid["op"][j]
                    om, _ = race_at(mid["hi"], mid["lo"], j, d, fm - d * S, fm + d * T)
                    pm = T if om == "T" else -S if om == "S" else d * (mid["cl"][k_end] - fm)
                    kx = kq if kq is not None else k_end
                    comm = -COMM * fq
                    slip = -ENTRY_SLIP - (STOP_SLIP if oq == "S" else 0.0)
                    swap = SWAP[d] * float(W[kx] - W[j])
                    extra_sp = -(SPREAD_SCREEN["asia"] if (hrs[j] >= 22 or hrs[j] < 7) else SPREAD_SCREEN["07-20"]) + sp[j]
                    rows.append((days[j], oq, om, pq, pm, comm, slip, swap, extra_sp, (kx - j) / 60.0))
            day = np.array([r[0] for r in rows])
            oq = np.array([r[1] for r in rows], dtype=object)
            om = np.array([r[2] for r in rows], dtype=object)
            pq, pm, comm, slip, swap, extra, held = (np.array([r[k] for r in rows], float) for k in range(3, 10))
            net = pq + comm + slip + swap
            dec_q = (oq == "T") | (oq == "S")
            dec_m = (om == "T") | (om == "S")
            ci_d, ci_b = day_boot(net, day), block_boot(net, day)
            P = float(np.mean(A["clB"]))
            lots = F.lots(S, STOP_SLIP, COMM * P)
            # the stop and target are set from the ACTUAL fill, so entry slippage moves the fill, not the distances:
            # it is in the expected result (slippage line), not in the win / loss amounts of a single trade
            loss_usd = -lots * 100 * (S + STOP_SLIP + COMM * P)
            win_usd = lots * 100 * (T - COMM * P)
            out["cells"].append({
                "target": T, "stop": S, "entries": int(len(net)), "decided": int(dec_q.sum()), "open_at_horizon": int((~dec_q).sum()),
                "hit_rate_quotes": float((oq[dec_q] == "T").mean()) if dec_q.any() else None,
                "hit_rate_mid": float((om[dec_m] == "T").mean()) if dec_m.any() else None,
                "no_information_rate": S / (S + T), "mean_hours_held": float(held.mean()),
                "usd_per_oz": {"gross_mid": float(pm.mean()), "spread_effect": float((pq - pm).mean()),
                               "commission": float(comm.mean()), "slippage": float(slip.mean()), "swap": float(swap.mean()),
                               "net": float(net.mean()), "net_ci95_day_clusters": ci_d, "net_ci95_3day_blocks": ci_b,
                               "net_if_spread_were_screen_readings_approx": float((net + extra).mean())},
                "net_r": float(net.mean()) / S, "net_r_ci95_3day_blocks": [ci_b[0] / S, ci_b[1] / S],
                "per_position_650": {"mean_price": P, "lots": lots, "win_usd_net": win_usd, "loss_usd_net": loss_usd,
                                     "expectancy_usd": lots * 100 * float(net.mean()),
                                     "break_even_hit_rate": -loss_usd / (win_usd - loss_usd)}})
    return out


def ledger_costs(trades: list, first: pd.Timestamp, last: pd.Timestamp) -> dict:
    """From the forward ledger's own fields only: per arm and timeframe, trades entered inside the broker span, mean R,
    mean gross R (gross_pts / risk) and mean modelled cost R (cost_pts / risk), and the median modelled cost per trade."""
    out = {}
    df = pd.DataFrame([t for t in trades if first <= pd.Timestamp(t["entry_time"]) + pd.Timedelta(minutes=TF_MIN[t["tf"]]) <= last])
    if not len(df):
        return out
    df["risk"] = (df["entry"] - df["sl"]).abs()
    for (arm, tf), g in df.groupby(["arm", "tf"]):
        g = g[g["risk"] > 0]
        out[f"{arm}|{tf}"] = {"n": int(len(g)), "mean_r": float(g["r"].mean()), "mean_gross_r": float((g["gross_pts"] / g["risk"]).mean()),
                              "mean_cost_r": float((g["cost_pts"] / g["risk"]).mean()), "median_cost_usd": float(g["cost_pts"].median()),
                              "median_risk_usd": float(g["risk"].median())}
    return out


def corrections(m: pd.DataFrame, trades: list, n_raw_rows: int) -> dict:
    """Everything the 12 Dec correction report rests on, from the same inputs as arms / geometry."""
    recs, first, last = arm_records(m, trades)
    r = recs[recs["status"] == "replayed"]
    arms_block = {}
    for (arm, tf), g in r.groupby(["arm", "tf"]):
        res = {}
        for x in (10, 15):
            col = g[f"plus{x}_first"]
            ok = col.isin(["T", "S"]).to_numpy() & g[f"ctrl{x}"].notna().to_numpy()
            if ok.sum() >= 5:
                y = (col == "T").to_numpy(float)[ok] - g[f"ctrl{x}"].to_numpy(float)[ok]
                res[f"plus{x}"] = {"n": int(ok.sum()), "lift": float(y.mean()), "ci95_day_clusters": day_boot(y, g["day"].to_numpy()[ok]),
                                   "ci95_3day_blocks": block_boot(y, g["day"].to_numpy()[ok]),
                                   "mean_stop_usd": float(g["stop_usd"].to_numpy(float)[ok].mean()),
                                   "no_information_rate": float(g[f"geo{x}"].to_numpy(float)[ok].mean())}
        arms_block[f"{arm}|{tf}"] = res
    all_by = pd.DataFrame(trades).groupby(["arm", "tf"]).size().to_dict()
    in_span = recs.groupby(["arm", "tf"]).size().to_dict()
    hours = m.index.hour.to_numpy()
    return {"broker_span_utc": [str(first), str(last)], "raw_m1_rows": n_raw_rows, "rows_with_measured_offset": int(len(m)),
            "utc_hours_without_bars": sorted(set(range(24)) - set(np.unique(hours).tolist())),
            "ledger_trades_by_arm_all_keys": {f"{a}|{t}": int(v) for (a, t), v in all_by.items()},
            "ledger_trades_by_arm_in_span": {f"{a}|{t}": int(v) for (a, t), v in in_span.items()},
            "replay_status": recs["status"].value_counts().to_dict(),
            "arms_lift_intervals": arms_block, "ledger_costs": ledger_costs(trades, first, last),
            "geometry_costs": geometry_costs(m)}


def trade_stats(r: np.ndarray, usd: np.ndarray, day: np.ndarray, order: np.ndarray) -> dict:
    """Per-trade statistics of a sequential record: win rate (net R > 0), average win / loss, mean with a day-cluster
    interval, sum, and the maximum drawdown of the cumulative result in trade order (peak to trough)."""
    o = np.argsort(order, kind="mergesort")
    r, usd, day = r[o], usd[o], day[o]
    win = r > 0
    cum_r, cum_u = np.cumsum(r), np.cumsum(usd)
    dd_r = float(np.max(np.maximum.accumulate(np.r_[0.0, cum_r])[1:] - cum_r)) if len(r) else None
    dd_u = float(np.max(np.maximum.accumulate(np.r_[0.0, cum_u])[1:] - cum_u)) if len(r) else None
    return {"n": int(len(r)), "win_rate": float(win.mean()) if len(r) else None,
            "wilson95": X_wilson(int(win.sum()), int(len(r))), "breakeven_or_flat": int((r == 0).sum()),
            "avg_win_r": float(r[win].mean()) if win.any() else None, "avg_loss_r": float(r[~win].mean()) if (~win).any() else None,
            "avg_win_usd": float(usd[win].mean()) if win.any() else None, "avg_loss_usd": float(usd[~win].mean()) if (~win).any() else None,
            "mean_r": float(r.mean()) if len(r) else None, "mean_r_ci95_day_clusters": day_boot(r, day) if len(r) >= 5 else None,
            "mean_usd": float(usd.mean()) if len(r) else None, "sum_r": float(r.sum()), "sum_usd": float(usd.sum()),
            "max_drawdown_r": dd_r, "max_drawdown_usd": dd_u}


def arm_stats(m: pd.DataFrame, trades: list, ledger_root: str) -> dict:
    """(a) The broker replay of the arms' own exit plan with every cost line (spread inside the fills; commission;
    entry slippage ASSUMED $0.20 and stop-exit slippage $0.07; swap), in R and in $ at the registered $650 sizing.
    (b) The website's own forward record under the current freeze key (holdout/<tf>_<arm>.json, archives excluded), from
    the ledger's recorded R, with $ = R x $650 (lot rounding ignored)."""
    recs, first, last = arm_records(m, trades)
    r = recs[(recs["status"] == "replayed") & recs["broker_r"].notna()].copy()
    out = {"broker_span_utc": [str(first), str(last)], "broker_replay": {}, "website_ledger_current_key": {}}
    P = float(np.mean(m["close"]))
    for (arm, tf), g in r.groupby(["arm", "tf"]):
        slip = -ENTRY_SLIP - STOP_SLIP * g["stop_exit"].astype(float)
        net_oz = g["gross_oz"] + g["comm_oz"] + slip + g["swap_oz"]
        lots = np.array([F.lots(x, STOP_SLIP, COMM * P) for x in g["risk_oz"]])
        usd = lots * 100 * net_oz.to_numpy(float)
        rr = (net_oz / g["risk_oz"]).to_numpy(float)
        st = trade_stats(rr, usd, g["day"].to_numpy(), g["entry_ms"].to_numpy())
        st.update(period_utc=[str(pd.Timestamp(g["entry_ms"].min(), unit="ms", tz="UTC")), str(pd.Timestamp(g["entry_ms"].max(), unit="ms", tz="UTC"))],
                  cost_lines_usd_per_oz={"gross": float(g["gross_oz"].mean()), "commission": float(g["comm_oz"].mean()),
                                         "slippage_assumed_entry_plus_stop": float(slip.mean()), "swap": float(g["swap_oz"].mean()),
                                         "spread": "inside the fills (ask for buys, bid for sells; M1 spread field)"},
                  median_stop_usd=float(g["risk_oz"].median()), median_lots=float(np.median(lots)))
        out["broker_replay"][f"{arm}|{tf}"] = st
    for path in sorted(glob.glob(os.path.join(ledger_root, "*.json"))):
        name = os.path.basename(path).replace(".json", "")
        parts = name.split("_", 1)
        if len(parts) != 2 or parts[0] not in TF_MIN:
            continue
        try:
            d = json.load(open(path))
        except Exception:
            continue
        d = [t for t in (d.get("trades", []) if isinstance(d, dict) else d) if isinstance(t, dict) and not t.get("open")]
        if not d:
            continue
        df = pd.DataFrame(d)
        risk = (df["entry"] - df["sl"]).abs()
        df = df[risk > 0]
        rr = df["r"].to_numpy(float)
        ex = pd.to_datetime(df["exit_time"], utc=True)
        st = trade_stats(rr, rr * 650.0, ex.dt.normalize().astype("int64").to_numpy(), ex.astype("int64").to_numpy())
        st.update(freeze_keys=sorted(df["freeze_key"].dropna().unique().tolist()) if "freeze_key" in df else None,
                  period_utc=[str(pd.to_datetime(df["entry_time"], utc=True).min()), str(ex.max())],
                  mean_cost_r=float((df["cost_pts"] / (df["entry"] - df["sl"]).abs()).mean()),
                  mean_gross_r=float((df["gross_pts"] / (df["entry"] - df["sl"]).abs()).mean()))
        out["website_ledger_current_key"][f"{parts[1]}|{parts[0]}"] = st
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("arms", "geometry", "corrections", "armstats"):
        p = sub.add_parser(name)
        p.add_argument("--m1", required=True)
        p.add_argument("--offset", required=True, help="hours, or the JSON written by execution_costs.py offset")
        p.add_argument("--out", required=True)
        if name in ("arms", "corrections", "armstats"):
            p.add_argument("--ledgers", required=True)
    a = ap.parse_args(argv)
    off = json.load(open(a.offset)) if a.offset.endswith(".json") else float(a.offset)
    m = load_m1(a.m1, off)
    if a.cmd == "arms":
        res = replay_arms(m, ledger_trades(a.ledgers))
    elif a.cmd == "geometry":
        res = geometry(m)
    elif a.cmd == "corrections":
        res = corrections(m, ledger_trades(a.ledgers), int(len(X.read_table(a.m1))))
    else:
        res = arm_stats(m, ledger_trades(a.ledgers), a.ledgers)
    res["source"] = "broker M1 bid bars, ask = bid + the bar's recorded spread (OBSERVED); aggregates only"
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1, default=float)
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
