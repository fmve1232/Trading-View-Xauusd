"""Phase B33 (research/registrations/B33.json; written after the registration was committed).

+$10 before the stop, for the operator's strict execution mandate (2026-12-02):
  A. the no-edge frontier: random hourly entries, TP +$10 against stops of $5 ... $90, after modelled costs;
  B. B32's six setup families (and ANY, ANY with checklist >= 5) with the stop beyond each setup's own invalidation,
     sized to $650 including the modelled round trip, against matched random entries raced with the SAME stop distance;
  plus the data integrity scan and the fresh partition (every 5-minute bar after the research data ends).

Reuses quantum/research/b32.py unchanged (detectors, fill, race, cost model, statistics). Every value used at bar i is
known at bar i's close; outcomes read later bars only through b32.race. Research code: never imported by production.

  python -m quantum.research.b33 --rd <research-data checkout> --store <market-data checkout>
                                 --out research/results/b33_<date>.json [--registry research/trials.jsonl]

Implementation choices fixed here, before the run (not stated in the registration):
- The stop LEVEL is the invalidation X moved 0.5 x s further away; the stop distance is measured from the fill.
- The sizing cost is b32.trade_cost at the fill bar for a stop exit (spread, slippage and the stop slip: the most a
  losing round trip costs under the model), known at the fill.
- ANY_C5 checks b32.checklist at the fill price before taking the trade; a setup that fails it does not occupy the
  single position.
- A frontier entry is the next open after every 12th bar (one per hour) from the warm-up end; its partition is the
  decision bar's.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import zlib

import numpy as np
import pandas as pd

from .. import sessions
from ..data import sources
from . import b32 as B
from . import harness as H

REG = "B33"
SEED = 33
TP = 10.0
STOPS = (5.0, 7.5, 10.0, 13.0, 20.0, 30.0, 50.0, 90.0)
BUF = 0.5
SMIN, SMAX = 3.0, 30.0
RISK = 650.0
FRESH = pd.Timestamp("2026-11-18 21:45", tz="UTC")
PARTS = ("development", "validation", "holdout", "recent", "fresh")
UNITS = tuple((f, (f,), False) for f in B.FAMS) + (("ANY", B.FAMS, False), ("ANY_C5", B.FAMS, True))
FIXED = 13.0                     # amendment 1, Part B2: b32's own stop and structure check


# ---------------------------------------------------------------- data and integrity
def _raw(paths: list[str]) -> pd.DataFrame:
    if not paths:
        return pd.DataFrame(columns=["open", "high", "low", "close"], index=pd.DatetimeIndex([], tz="UTC"))
    df = pd.concat([pd.read_csv(f, index_col=0) for f in paths])
    df.index = pd.to_datetime(df.index, utc=True)
    return df[["open", "high", "low", "close"]].astype(float)


def integrity(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Scan, before any outcome. Drops duplicates (the last kept, as b32.load_5m) and OHLC-inconsistent bars; reports
    the rest without altering it."""
    rep = {"rows": int(len(raw)), "duplicates": int(raw.index.duplicated().sum()),
           "unordered": int(np.sum(np.diff(raw.index.asi8) < 0)) if len(raw) > 1 else 0}
    df = raw[~raw.index.duplicated(keep="last")].sort_index()
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    bad = ~((l <= np.minimum(o, c) + 1e-9) & (h >= np.maximum(o, c) - 1e-9) & (l <= h)) | ~np.isfinite(o + h + l + c)
    rep["ohlc_inconsistent_dropped"] = int(bad.sum())
    df = df[~bad]
    shut = _shut(df.index)
    rep["bars_in_weekly_closure"] = int(shut.sum())
    t = df.index
    gap = (t[1:] - t[:-1]) > pd.Timedelta(minutes=15)
    after = t[1:][gap]
    rep["gaps_over_15min_in_trading_hours"] = int(np.sum(~_shut(after - pd.Timedelta(minutes=5)) & ~_daily_break(after)))
    a = B.ta.atr(df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float), 14)
    rng = (df["high"] - df["low"]).to_numpy(float)
    prev = np.r_[np.nan, a[:-1]]
    rep["bars_range_over_15_atr"] = int(np.sum(rng > 15 * prev))
    rep["first"], rep["last"], rep["kept"] = str(df.index[0]) if len(df) else None, str(df.index[-1]) if len(df) else None, int(len(df))
    return df, rep


def _shut(idx: pd.DatetimeIndex) -> np.ndarray:
    ny = idx.tz_convert("America/New_York")
    wd, hr = ny.dayofweek, ny.hour
    return np.asarray((wd == 5) | ((wd == 4) & (hr >= 17)) | ((wd == 6) & (hr < 18)))


def _daily_break(idx: pd.DatetimeIndex) -> np.ndarray:
    ny = idx.tz_convert("America/New_York")
    return np.asarray((ny.dayofweek <= 4) & (ny.hour == 18) & (ny.minute <= 15))      # the bar after 17:00-18:00 NY


def tradable(df: pd.DataFrame, rep: dict) -> pd.DataFrame:
    """Amendment 1: production's own rule (sources.trading_week_only) - bars printed while spot gold is shut are dropped."""
    n0 = len(df)
    df = sources.trading_week_only(df)
    rep["market_closed_dropped"] = int(n0 - len(df))
    rep["kept_tradable"] = int(len(df))
    return df


def load(rd: str, store: str | None) -> tuple[pd.DataFrame, dict]:
    res_raw = _raw(sorted(glob.glob(os.path.join(rd, "TD_XAU_USD_5min", "*.csv"))))
    res, rep_r = integrity(res_raw)
    res = tradable(res, rep_r)
    out = {"research": rep_r}
    if store:
        st_raw = _raw(sorted(glob.glob(os.path.join(store, "XAU_USD_5m", "*.csv"))))
        st, rep_s = integrity(st_raw)
        st = tradable(st, rep_s)
        common = res.index.intersection(st.index)
        d = (res.loc[common] - st.loc[common]).abs() if len(common) else None
        rep_s["overlap_bars"] = int(len(common))
        rep_s["overlap_max_abs_diff"] = None if d is None else {k: float(d[k].max()) for k in d.columns}
        rep_s["overlap_bars_differing_over_1c"] = None if d is None else int((d.max(axis=1) > 0.01).sum())
        fresh = st[st.index >= FRESH]
        rep_s["fresh_bars"] = int(len(fresh))
        out["store"] = rep_s
        res = pd.concat([res, fresh]).sort_index()
        res = res[~res.index.duplicated(keep="first")]
    return res, out


def part33(t: pd.Timestamp) -> str:
    return "fresh" if t >= FRESH else B.part_of(t)


# ---------------------------------------------------------------- execution with a structural stop
def stop_level(X: B.Ctx, i: int, d: int, X_inv: float) -> float:
    return X_inv - d * BUF * X.s[i]


def size(sl_d: float, cost: float) -> float:
    """Lots so that the loss at the stop, including the modelled round trip, stays within $650."""
    per_lot = (sl_d + cost) * 100.0
    return math.floor(RISK / per_lot / 0.01 + 1e-9) * 0.01 if per_lot > 0 else 0.0


def execute33(X: B.Ctx, i: int, d: int, mode: str, lim: float, V: int, X_inv: float, fixed: bool = False) -> dict | None:
    s = X.s[i]
    if fixed:                                            # Part B2: b32.execute's stop and structure check
        f = B.fill(X, i, d, mode, lim, V, FIXED * s)
        if f is None:
            return {"status": "NOT FILLED"} if mode == "L" else None
        k, E, kt0 = f
        if (E - X_inv) * d > B.CHECK * s:
            return {"status": "STRUCTURE"}
        sl_d = FIXED * s
    else:
        lvl = stop_level(X, i, d, X_inv)
        if mode == "L" and d * (lim - lvl) <= 0:
            return {"status": "STOP RANGE"}
        f = B.fill(X, i, d, mode, lim, V, d * (lim - lvl) if mode == "L" else SMAX * s)
        if f is None:
            return {"status": "NOT FILLED"} if mode == "L" else None
        k, E, kt0 = f
        sl_d = d * (E - lvl)
        if not (SMIN * s <= sl_d <= SMAX * s):
            return {"status": "STOP RANGE", "sl": float(sl_d / s)}
    c_in = B.trade_cost(X, k, k, "LOSS")
    lots = size(sl_d, c_in)
    if lots < 0.01:
        return {"status": "SIZE"}
    out, j, px = B.race(X, k, kt0, d, E, sl_d, TP * s)
    g = d * (px - E)
    cst = B.trade_cost(X, k, j, out)
    return {"status": "FILLED", "k": int(k), "E": float(E), "s": float(s), "sl_d": float(sl_d), "lots": float(lots),
            "out": out, "j": int(j), "g": float(g), "cost": float(cst), "R": float((g - cst) / sl_d),
            "usd": float(lots * 100.0 * (g - cst)), "min": float((X.t[j] + 300 - X.t[k]) / 60.0)}


def run_units(X: B.Ctx, setups: list[dict], fams: tuple, mode: str, label: str, c5: bool, fixed: bool = False) -> list[dict]:
    """b32.run_trades' rules (one position, repeats skipped) with execute33; ANY_C5 tests the checklist at the fill."""
    trades, busy, last = [], -1, {}
    for z in setups:
        if z["fam"] not in fams:
            continue
        key = (z["fam"], z["d"])
        if key in last and z["i"] - last[key] <= B.REPEAT:
            continue
        if z["i"] < busy:
            continue
        ex = execute33(X, z["i"], z["d"], mode, z["lim"], z["V"], z["X"], fixed)
        if ex is not None and ex["status"] == "FILLED" and c5 and B.checklist(B.features(X, z, ex["E"])) < 5:
            continue
        last[key] = z["i"]
        if ex is None or ex["status"] != "FILLED":
            trades.append({**z, "mode": mode, "unit": label, "status": ex["status"] if ex else "NONE"})
            continue
        busy = ex["j"] + 1
        trades.append({**z, **ex, "mode": mode, "unit": label, "part": part33(X.idx[z["i"]])})
    return trades


# ---------------------------------------------------------------- matched random with the trade's own stop
def candidates33(X: B.Ctx, start_i: int) -> dict:
    n = len(X.c)
    ii = np.arange(start_i, n - 2)
    tt = X.idx[ii]
    part = np.where(tt >= FRESH, 4, np.where(tt < H.DEV[1], 0, np.where(tt < H.VAL[1], 1, np.where(tt < H.HOLD[1], 2, 3))))
    q = {}
    terc = np.zeros(len(ii), dtype=np.int64)
    for p in range(len(PARTS)):
        m = part == p
        if m.sum() > 10:
            q[p] = np.nanquantile(X.atr5[ii[m]], [1 / 3, 2 / 3])
            terc[m] = np.where(X.atr5[ii[m]] <= q[p][0], 0, np.where(X.atr5[ii[m]] <= q[p][1], 1, 2))
    return {"i": ii, "part": part, "terc": terc, "nymin": X.f["nymin"][ii], "tdate": X.f["tdate"][ii], "q": q}


def random33(X: B.Ctx, C: dict, tr: dict, key: int) -> dict:
    i, d, mode = tr["i"], tr["d"], tr["mode"]
    p = PARTS.index(tr["part"])
    q1, q2 = C["q"][p]
    a = X.atr5[i]
    terc = 0 if a <= q1 else 1 if a <= q2 else 2
    dm = np.abs(C["nymin"] - X.f["nymin"][i])
    dm = np.minimum(dm, 1440 - dm)
    pool = np.nonzero((C["part"] == p) & (C["terc"] == terc) & (dm <= 60) & (C["tdate"] != X.f["tdate"][i]))[0]
    rng = H.seeded_rng([SEED, key])
    pick = rng.choice(pool, size=min(B.K_RND, len(pool)), replace=False) if len(pool) else []
    off, sl_sc = (tr["lim"] - X.c[i]) / X.s[i], tr["sl_d"] / tr["s"]
    hits, nets = [], []
    for qq in pick:
        j = int(C["i"][qq])
        sj = X.s[j]
        lim = X.c[j] + off * sj
        f = B.fill(X, j, d, mode, lim, tr["V"], sl_sc * sj)
        if f is None:
            continue
        k, E, kt0 = f
        out, jj, px = B.race(X, k, kt0, d, E, sl_sc * sj, TP * sj)
        if out != "TIMEOUT":
            hits.append(1.0 if out == "WIN" else 0.0)
        nets.append((d * (px - E) - B.trade_cost(X, k, jj, out)) / (sl_sc * sj))
    return {"hit": float(np.mean(hits)) if hits else None, "net": float(np.mean(nets)) if nets else None, "n": len(nets)}


# ---------------------------------------------------------------- A: the frontier
def frontier(X: B.Ctx, start_i: int) -> dict:
    acc = {}
    for i in range(start_i, len(X.c) - 2, 12):
        p = part33(X.idx[i])
        k, E = i + 1, X.o[i + 1]
        s = X.s[i]
        for d in (1, -1):
            for S in STOPS:
                out, j, px = B.race(X, k, k, d, E, S * s, TP * s)
                cst = B.trade_cost(X, k, j, out)
                a = acc.setdefault((p, S, d), {"win": 0, "loss": 0, "tmo": 0, "net": 0.0, "gross": 0.0, "cost": 0.0, "mins": []})
                a["gross"] += d * (px - E) / s
                a["net"] += d * (px - E) / s - cst / s
                a["cost"] += cst / s
                if out == "WIN":
                    a["win"] += 1
                    a["mins"].append((X.t[j] + 300 - X.t[k]) / 60.0)
                elif out == "TIMEOUT":
                    a["tmo"] += 1
                else:
                    a["loss"] += 1
    rows = []
    for (p, S, d), a in sorted(acc.items(), key=lambda x: (PARTS.index(x[0][0]), x[0][1], -x[0][2])):
        n_all = a["win"] + a["loss"] + a["tmo"]
        dec = a["win"] + a["loss"]
        c_mean = a["cost"] / n_all if n_all else None
        rows.append({"part": p, "stop": S, "dir": "BUY" if d == 1 else "SELL", "entries": n_all, "decided": dec,
                     "tp_first": a["win"] / dec if dec else None, "wilson95": list(H.wilson(a["win"], dec)) if dec else None,
                     "baseline": S / (TP + S), "timeouts": a["tmo"], "net_usd_oz": a["net"] / n_all if n_all else None,
                     "gross_usd_oz": a["gross"] / n_all if n_all else None, "cost_usd_oz": c_mean,
                     "break_even": (S + c_mean) / (TP + S) if c_mean is not None else None,
                     "median_min_to_tp": float(np.median(a["mins"])) if a["mins"] else None})
    return {"rows": rows}


# ---------------------------------------------------------------- B: statistics per unit and partition
def sess_of(t: pd.Timestamp) -> str:
    return "Asia" if t.hour < 7 else "London" if t.hour < 12 else "New York" if t.hour < 21 else "Late"


def evaluate(X: B.Ctx, trs: list[dict], months: float, seed: int) -> dict:
    out = {"n_filled": len(trs), "per_month": round(len(trs) / months, 2) if months > 0 else None}
    if not trs:
        return out
    dec = [z for z in trs if z["out"] != "TIMEOUT"]
    w = sum(z["out"] == "WIN" for z in dec)
    out.update(decided=len(dec), wins=w, tp_first=w / len(dec) if dec else None, sl_first=(len(dec) - w) / len(dec) if dec else None,
               wilson95=list(H.wilson(w, len(dec))) if dec else None, timeouts=len(trs) - len(dec))
    pr = [z for z in dec if z["rnd"]["hit"] is not None]
    out["random_rate"] = float(np.mean([z["rnd"]["hit"] for z in pr])) if pr else None
    if pr:
        diff = np.array([(1.0 if z["out"] == "WIN" else 0.0) - z["rnd"]["hit"] for z in pr])
        days = np.array([X.f["tdate"][z["i"]] for z in pr])
        out["minus_random"] = B.day_boot(diff, days, seed)
    r = np.array([z["R"] for z in trs])
    days = np.array([X.f["tdate"][z["i"]] for z in trs])
    out["net_r"] = B.day_boot(r, days, seed + 1)
    usd = np.array([z["usd"] for z in trs])
    out["net_usd"] = {"mean": float(usd.mean()), "sum": float(usd.sum()), "max_dd": float(B.max_dd(usd))}
    out["max_dd_r"] = float(B.max_dd(r))
    wins = [z["min"] for z in trs if z["out"] == "WIN"]
    out["median_min_to_tp"] = float(np.median(wins)) if wins else None
    out["median_stop_usd"] = float(np.median([z["sl_d"] / z["s"] for z in trs]))
    out["median_lots"] = float(np.median([z["lots"] for z in trs]))
    ses = {}
    for z in trs:
        ses[sess_of(X.idx[z["i"]])] = ses.get(sess_of(X.idx[z["i"]]), 0) + 1
    out["sessions"] = ses
    return out


def verdict(u: dict) -> str:
    dv, va, oo = u.get("development", {}), u.get("validation", {}), u.get("oos", {})
    if (oo.get("decided") or 0) < 30:
        return "INSUFFICIENT"
    ok_dev = (dv.get("tp_first") or 0) > (dv.get("random_rate") or 1) and ((dv.get("net_r") or {}).get("mean") or -1) > 0
    vm = va.get("minus_random") or {}
    ok_val = (va.get("decided") or 0) >= 30 and (vm.get("mean") or -1) > 0 and (vm.get("p_le_0") if vm.get("p_le_0") is not None else 1) < 0.05
    om = oo.get("minus_random") or {}
    p_oos = oo.get("holm_p") if oo.get("holm_p") is not None else om.get("p_le_0")     # ANY / ANY_C5: outside Holm's family
    ok_oos = (p_oos if p_oos is not None else 1) < 0.05 and ((oo.get("net_r") or {}).get("ci95") or [-1])[0] > 0 \
        and (om.get("mean") or -1) > 0
    return "SUPPORTED" if (ok_dev and ok_val and ok_oos) else "NOT SUPPORTED"


def run(rd: str, store: str | None, outp: str, registry: str | None = None, log=print) -> dict:
    for nm in ("validation", "holdout"):
        H.partition(pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC")), nm, REG)        # seal check (raises if sealed)
    df, rep = load(rd, store)
    dh = H.data_hash(df)
    log(f"[b33] {len(df)} bars {df.index[0]} .. {df.index[-1]} hash {dh}; integrity {json.dumps(rep)}")
    X = B.build(df)
    start_i = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    res = {"registration": REG, "data_hash": dh, "bars": len(df), "first": str(df.index[0]), "last": str(df.index[-1]),
           "seed": SEED, "integrity": rep}
    res["frontier"] = frontier(X, start_i)
    log("[b33] frontier done")
    setups = B.detect(X, start_i)
    C = candidates33(X, start_i)
    bounds = {"development": (X.idx[start_i], H.DEV[1]), "validation": H.VAL, "holdout": H.HOLD, "recent": (H.HOLD[1], FRESH),
              "fresh": (FRESH, X.idx[-1])}
    months = {p: max((b[1] - b[0]).days, 1) / 30.44 for p, b in bounds.items()}
    months["oos"] = months["holdout"] + months["recent"]
    res["units"], res["funnel"] = {}, {}
    key = 0
    for (name, fams, c5), fixed in [(u, False) for u in UNITS] + [((f"{u[0]}_13",) + u[1:], True) for u in UNITS]:
        for mode in B.MODES:
            trs = run_units(X, setups, fams, mode, name, c5, fixed)
            filled = [z for z in trs if z.get("status") == "FILLED"]
            res["funnel"][f"{name}_{mode}"] = {s: sum(z.get("status") == s for z in trs)
                                               for s in ("FILLED", "NOT FILLED", "STOP RANGE", "STRUCTURE", "SIZE")}
            for z in filled:
                key += 1
                z["rnd"] = random33(X, C, z, key)
            u = {}
            for p in ("development", "validation", "oos", "fresh"):
                sel = [z for z in filled if (z["part"] in ("holdout", "recent")) == (p == "oos") and (p == "oos" or z["part"] == p)]
                u[p] = evaluate(X, sel, months[p], SEED + zlib.crc32(f"{name}{mode}{p}".encode()) % 1000)
            res["units"][f"{name}_{mode}"] = u
            log(f"[b33] {name}_{mode}: " + json.dumps({p: (u[p].get("decided"), u[p].get("tp_first"), u[p].get("random_rate")) for p in u}))
    for p in ("development", "validation", "oos", "fresh"):
        for sfx in ("", "_13"):                          # two Holm families: structural stops, b32's fixed stop
            fam = [f"{f}{sfx}_{m}" for f in B.FAMS for m in B.MODES]
            ps = [(res["units"][k][p].get("minus_random") or {}).get("p_le_0") for k in fam]
            adj = B.holm([x if x is not None else 1.0 for x in ps])
            for k, a in zip(fam, adj):
                res["units"][k][p]["holm_p"] = a
    res["verdicts"] = {k: verdict(u) for k, u in res["units"].items()}
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    if registry:
        for k, u in res["units"].items():
            H.log_trial(registry, {"registration": REG, "unit": k, "target": "+$10", "stop": "fixed 13" if "_13_" in k else "structural",
                                   "verdict": res["verdicts"][k], "data_hash": dh,
                                   **{p: {x: u[p].get(x) for x in ("decided", "tp_first", "random_rate")} for p in u}})
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--registry", default=None)
    a = ap.parse_args(argv)
    run(a.rd, a.store, a.out, a.registry)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
