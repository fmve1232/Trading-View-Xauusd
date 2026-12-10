"""QPEE Study A (research/registrations/QPEE-A.json): the cost-and-geometry map of the operator's FundedNext Stellar
2-Step XAUUSD trade. DESCRIPTIVE: no rule, stop, target or session is selected. RESEARCH ONLY (never imported by
production). Reuses b32, b33, b36 (Sim), base_rates and quantum.trade_diag unchanged.

  python -m quantum.research.qpee_a --rd <research-data> --store <market-data> --ledger <forward-ledger> --out <json>
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import b32 as B
from . import b33 as B3
from . import b36
from . import base_rates as BR
from . import harness as H
from . import qpee_formulas as F
from . import qpee_stats as Q

REG = "QPEE-A"
SLS = (8.0, 10.0, 13.0, 15.0, 20.0, 30.0, 90.0, 135.0)
TPS = (15.0, 20.0)
COLS = ("C0", "C1x1", "C1x2", "C2x1", "C2x2", "C3x1", "C3x2")
SCEN = ("C0", "C1", "C2", "C3")
SESSIONS = ("asia", "london", "overlap", "newyork", "late")
OUT_CODE = {"WIN": 1, "LOSS": -1, "AMBIGUOUS": -1, "TIMEOUT": 0}
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def session_of(hour: int) -> str:
    return "asia" if (hour >= 22 or hour < 7) else "london" if hour < 12 else "overlap" if hour < 16 else \
        "newyork" if hour < 20 else "late"


def make_sim(X: B.Ctx, name: str, **over) -> b36.Sim:
    """The four registered scenarios; `over` applies a sensitivity's one-input change around C2."""
    if name == "C0":
        return b36.Sim(X, 0.0, swap_mult=0.0)
    if name == "C1":
        return b36.Sim(X, 1.0, slip_in=0.0)
    if name == "C3":
        s = b36.Sim(X, 1.0, slip_in=0.40, spread_mult=2.0)
        s.stop_slip = 0.19
        return s
    s = b36.Sim(X, 1.0, slip_in=over.get("slip_in"), spread_mult=over.get("spread_mult"),
                swap_mult=over.get("swap_mult", 1.0))
    if "stop_slip" in over:
        s.stop_slip = over["stop_slip"]
    if "comm" in over:
        s.comm = over["comm"]
    return s


def race_all(X: B.Ctx, gi: np.ndarray, sim: b36.Sim, sls=SLS, tps=TPS) -> dict:
    """Every grid entry, both directions, every S x T, market fill at the next open, levels from the fill.
    Arrays indexed [S, T, row]; row = 2 x grid index + (0 buy, 1 sell)."""
    n = 2 * len(gi)
    shp = (len(sls), len(tps), n)
    A = {k: np.full(shp, np.nan, np.float64) for k in ("r1", "pnl", "gross", "px", "mfe", "mae", "hours", "lots")}
    A["out"] = np.zeros(shp, np.int8)
    A["bars"] = np.zeros(shp, np.int32)
    fill_px = np.full(n, np.nan)
    spread_in = np.full(n, np.nan)
    for a, i in enumerate(gi):
        for b, d in enumerate((1, -1)):
            r = 2 * a + b
            f = sim.market(int(i) + 1, d)
            if f is None:
                continue
            k, fill, _ = f
            fill_px[r], spread_in[r] = fill, sim.sp[k]
            for si_, S in enumerate(sls):
                sl = fill - d * S
                ex = sim.exits(k, d, sl, tuple(fill + d * T for T in tps), False)
                for ti, e in enumerate(ex):
                    oc, j, px = e
                    R, oz = sim.r_of(fill, d, sl, e, k)
                    A["out"][si_, ti, r] = OUT_CODE[oc]
                    A["r1"][si_, ti, r] = R
                    A["lots"][si_, ti, r] = oz / 100.0
                    A["pnl"][si_, ti, r] = R * b36.RISK / oz
                    A["gross"][si_, ti, r] = d * (px - fill)
                    A["px"][si_, ti, r] = px
                    A["mfe"][si_, ti, r], A["mae"][si_, ti, r] = sim.excursion(k, j, d, fill)
                    A["bars"][si_, ti, r] = j - k + 1
                    A["hours"][si_, ti, r] = (X.t[j] - X.t[k]) / 3600.0 + 5 / 60
    A["fill"], A["spread_in"] = fill_px, spread_in
    A["slip_in"], A["stop_slip"], A["comm"] = sim.slip_in, sim.stop_slip, sim.comm
    return A


def with_legs(A: dict, legs: int) -> dict:
    """legs = 2: a second commission on the closing price (PUBLISHED 'per side'), sizing unchanged."""
    if legs == 1 or A["comm"] == 0:
        return {"r": A["r1"], "pnl": A["pnl"]}
    extra = A["comm"] * A["px"]
    pnl = A["pnl"] - extra
    return {"r": A["r1"] - A["lots"] * 100.0 * extra / b36.RISK, "pnl": pnl}


def summarise(A: dict, legs: int, A0: dict, si_: int, ti: int, S: float, T: float, m: np.ndarray, day: np.ndarray) -> dict:
    out = A["out"][si_, ti][m]
    n = int(m.sum())
    if n == 0:
        return {"entries": 0}
    L = with_legs(A, legs)
    r, pnl = L["r"][si_, ti][m], L["pnl"][si_, ti][m]
    dy = day[m]
    dec = out != 0
    win, loss = out == 1, out == -1
    k, nd = int(win.sum()), int(dec.sum())
    s_bar = float(np.nanmean(A["spread_in"][m])) if A["comm"] or A["slip_in"] else 0.0
    c_bar = float(A["comm"] * np.nanmean(A["fill"][m]))
    gross = A["gross"][si_, ti][m]
    swap = A["pnl"][si_, ti][m] - gross + A["comm"] * A["fill"][m]       # Sim: pnl = d (px - fill) - comm fill + swap
    w_bar = float(np.nanmean(swap))
    cost0 = A0["pnl"][si_, ti][m] - pnl                                    # C0 pnl minus this scenario's, same entries
    neg, pos = r[r < 0].sum(), r[r > 0].sum()
    res = {
        "entries": n, "decided": nd, "wins": k, "timeouts": int((~dec).sum()),
        "tp_first": k / nd if nd else None, "tp_first_wilson95": Q.wilson(k, nd),
        "tp_first_cr1": Q.cr1(win[dec].astype(float), dy[dec]) if nd else None,
        "icc_tp_first": Q.icc(win[dec].astype(float), dy[dec]) if nd > 2 else None,
        "share_tp": k / n, "share_sl": int(loss.sum()) / n, "share_neither": int((~dec).sum()) / n,
        "share_neither_cr1": Q.cr1((~dec).astype(float), dy),
        "p0_mid": F.mid_null(S, T),
        "p0_exec": F.exec_null(S, T, s_bar, A["slip_in"]),
        "mean_spread_in": s_bar, "mean_comm_oz": c_bar, "mean_swap_oz": w_bar,
        "mfe": Q.quant(A["mfe"][si_, ti][m]), "mae": Q.quant(A["mae"][si_, ti][m]),
        "bars_to_tp": Q.quant(A["bars"][si_, ti][m][win], (25, 50, 75)),
        "hours_to_tp": Q.quant(A["hours"][si_, ti][m][win], (25, 50, 75)),
        "bars_to_sl": Q.quant(A["bars"][si_, ti][m][loss], (25, 50, 75)),
        "hours_to_sl": Q.quant(A["hours"][si_, ti][m][loss], (25, 50, 75)),
        "horizon_clock_hours": Q.quant(A["hours"][si_, ti][m][~dec], (50, 90, 100)),
        "mean_lots": float(np.nanmean(A["lots"][si_, ti][m])),
        "usd_per_win": float(np.nanmean(r[win]) * b36.RISK) if k else None,
        "usd_per_loss": float(np.nanmean(r[loss]) * b36.RISK) if loss.any() else None,
        "net_r": Q.cr1(r, dy), "net_usd_per_trade": float(np.nanmean(r) * b36.RISK),
        "profit_factor": float(pos / -neg) if neg < 0 else None,
        "cost_oz_measured": Q.cr1(cost0, dy),
        "cost_r_measured": float(np.nanmean(cost0 / F.r_unit_oz(S, A["stop_slip"], c_bar))),
        "breakeven": F.breakeven(S, T, A["stop_slip"], c_bar, legs),
    }
    res["required_lift_closed"] = res["breakeven"] - res["p0_exec"]
    res["delta_star_closed_oz"] = F.entry_improvement_needed(S, T, s_bar, A["slip_in"], A["stop_slip"], c_bar, legs, w_bar)
    res["delta_star_closed_r"] = res["delta_star_closed_oz"] / F.r_unit_oz(S, A["stop_slip"], c_bar)
    res["closed_ev_oz"] = F.null_ev_oz(S, T, s_bar, A["slip_in"], A["stop_slip"], c_bar, legs, w_bar)
    return res


def strata(X: B.Ctx, gi: np.ndarray) -> dict:
    n = 2 * len(gi)
    k = np.repeat(gi + 1, 2)
    k = np.minimum(k, len(X.t) - 1)
    t = X.idx[k]
    part = np.array([b36.part36(X.idx[i]) for i in np.repeat(gi, 2)])
    hrs = np.asarray(t.hour)
    S = {"pooled": np.ones(n, bool)}
    for p in ("development", "validation", "oos", "fresh"):
        S[f"part:{p}"] = part == p
    for y in range(2020, 2027):
        S[f"year:{y}"] = np.asarray(t.year) == y
    sess = np.array([session_of(h) for h in hrs])
    for s in SESSIONS:
        S[f"session:{s}"] = sess == s
    dirs = np.tile([1, -1], len(gi))
    S["dir:buy"], S["dir:sell"] = dirs == 1, dirs == -1
    return {"masks": S, "day": X.f["tdate"][k], "dir": dirs}


def reproduce_base_rates(df: pd.DataFrame) -> dict:
    rec = json.load(open(os.path.join(ROOT, "research", "results", "base_rates_2026-12-03.json")))
    last = pd.Timestamp(rec["last"])
    cut = df[df.index <= last]
    X = B.build(cut)
    start_i = int(np.searchsorted(X.t, int((cut.index[0] + B.WARMUP).timestamp())))
    got = BR.measure(X, start_i)
    rows = {}
    ok = H.data_hash(cut) == rec["data_hash"] and len(cut) == rec["bars"]
    for T, v in got.items():
        a, b_ = v["pooled"], rec["targets"][T]["pooled"]
        same = all(a[x] == b_[x] for x in ("entries", "wins", "losses", "timeouts"))
        ok = ok and same
        rows[T] = {"recorded": {x: b_[x] for x in ("entries", "wins", "losses", "timeouts", "decided", "rate")},
                   "reproduced": {x: a[x] for x in ("entries", "wins", "losses", "timeouts", "decided", "rate")}, "equal": same}
    return {"data_hash_recorded": rec["data_hash"], "data_hash_now": H.data_hash(cut), "bars_recorded": rec["bars"],
            "bars_now": len(cut), "targets": rows, "verdict": "REPRODUCED" if ok else "NOT REPRODUCIBLE FROM RECORDS"}


def b34_k30m() -> dict:
    d = json.load(open(os.path.join(ROOT, "research", "results", "b34_2026-12-02.json")))
    u = d["units"]["K_30m"]
    return {"verdict": d["verdicts"]["K_30m"],
            "per_partition": {p: {x: u[p].get(x) for x in ("decided", "tp_first", "random_rate", "minus_random", "net_r")}
                              for p in u if isinstance(u[p], dict) and "tp_first" in u[p]}}


# ------------------------------------------------------------------------------------------------ A-3 engine setups
LEDGER_RE = re.compile(r"^(5m|15m|30m|1h|4h)_([a-z0-9]+)\.json$")


def ledger_trades(ledger: str, pin_utc: str) -> list[dict]:
    out = []
    for sub in ("holdout", os.path.join("holdout", "archive")):
        for p in sorted(glob.glob(os.path.join(ledger, sub, "*.json"))):
            m = LEDGER_RE.match(os.path.basename(p))
            if not m:
                continue
            for t in json.load(open(p)):
                if not t.get("exit_time") or t.get("exit") is None or t["exit_time"] > pin_utc:
                    continue
                out.append({**t, "tf": m.group(1), "arm": m.group(2), "src": sub})
    return out


def g4_map(ledger: str) -> dict:
    M = {}
    for p in sorted(glob.glob(os.path.join(ledger, "trade_diag", "*.jsonl"))):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                M[(r["key"], r.get("freeze_key"))] = r
    return M


def engine_setups(X: B.Ctx, ledger: str, store: str, pin_utc: str) -> dict:
    from quantum import trade_diag as TD
    trades = ledger_trades(ledger, pin_utc)
    G4 = g4_map(ledger)
    B5 = TD.bars5(store)
    sims = {nm: make_sim(X, nm) for nm in ("C1", "C2", "C3")}
    rows, recomputed, missing = [], 0, 0
    for t in trades:
        key = f"{t['tf']}|{t['arm']}|{t['entry_time']}|{t['dir']}"
        rec = G4.get((key, t.get("freeze_key")))
        was_recomputed = rec is None
        if rec is None:
            rec = TD.diagnose(t["tf"], t["arm"], t, B5)
            recomputed += rec is not None
        if rec is None:
            missing += 1
            continue
        d = 1 if t["dir"] == "LONG" else -1
        e, sl = float(t["entry"]), float(t["sl"])
        S = abs(e - sl)
        t_fill = pd.Timestamp(t["entry_time"]) + pd.Timedelta(seconds=TD.TF_SEC[t["tf"]])
        k = int(np.searchsorted(X.t, int(t_fill.timestamp())))
        j = int(np.searchsorted(X.t, int(pd.Timestamp(t["exit_time"]).timestamp())))
        k, j = min(k, len(X.t) - 1), min(max(j, k), len(X.t) - 1)
        stop_exit = str(t.get("exit_reason", "")).startswith("SL")
        row = {"tf": t["tf"], "arm": t["arm"], "key": t.get("freeze_key") or "", "day": int(X.f["tdate"][k]),   # QPEE-A-A1
               "S": S, "T1": abs(float(t["tp1"]) - e), "T2": abs(float(t["tp2"]) - e),
               "u15": rec["race"]["usd15"]["result"], "u20": rec["race"]["usd20"]["result"],
               "h15": rec["race"]["usd15"].get("hours"), "h20": rec["race"]["usd20"].get("hours"),
               "mfe": rec["in_trade"].get("mfe_usd"), "mae": rec["in_trade"].get("mae_usd"),
               "gross_pts": float(t["gross_pts"]), "exit_reason": t.get("exit_reason"), "recomputed": was_recomputed}
        for nm, sim in sims.items():
            c = sim.comm * e
            sw = sim.swap_oz(k, j, d)
            for legs in (1, 2):
                cost = sim.sp[k] + sim.slip_in + legs * c + (sim.stop_slip if stop_exit else 0.0) - sw
                ru = F.r_unit_oz(S, sim.stop_slip, c)
                row[f"{nm}x{legs}_cost_oz"] = cost
                row[f"{nm}x{legs}_cost_r"] = cost / ru
                row[f"{nm}x{legs}_net_r"] = (row["gross_pts"] - cost) / ru
                row[f"{nm}x{legs}_lots"] = F.lots(S, sim.stop_slip, c)
        rows.append(row)
    groups = {}
    df = pd.DataFrame(rows)
    for (arm, tf), g in df.groupby(["arm", "tf"]):
        groups[f"{arm}|{tf}|all-keys"] = _a3_summary(g)
        for key, gk in g.groupby("key"):
            if len(gk) >= 30:
                groups[f"{arm}|{tf}|{key}"] = _a3_summary(gk)
    return {"trades": len(trades), "rows": len(rows), "recomputed": int(df["recomputed"].sum()) if len(df) else 0,
            "missing": missing, "groups": groups}


def _a3_summary(g: pd.DataFrame) -> dict:
    out = {"n": int(len(g)), "days": int(g["day"].nunique())}
    if len(g) < 30:
        return {**out, "status": "INSUFFICIENT (n < 30): n only"}
    out.update(S=Q.quant(g["S"], (25, 50, 75)), T1=Q.quant(g["T1"], (25, 50, 75)), T2=Q.quant(g["T2"], (25, 50, 75)),
               rr1=Q.quant(g["T1"] / g["S"], (25, 50, 75)), mfe=Q.quant(g["mfe"]), mae=Q.quant(g["mae"]))
    for T, col in ((15, "u15"), (20, "u20")):
        dec = g[col].isin(["TARGET", "STOP_FIRST"])
        win = (g[col] == "TARGET")[dec].astype(float).to_numpy()
        out[f"usd{T}"] = {"decided": int(dec.sum()), "undecided": int((~dec).sum()),
                          "tp_first": float(win.mean()) if len(win) else None,
                          "wilson95": Q.wilson(int(win.sum()), int(dec.sum())),
                          "cr1": Q.cr1(win, g["day"].to_numpy()[dec.to_numpy()]) if len(win) else None,
                          "p0_mean": float((g["S"] / (g["S"] + T))[dec].mean()) if dec.any() else None,
                          "hours_to_target": Q.quant(g[f"h{T}"][g[col] == "TARGET"].astype(float), (25, 50, 75))}
    out["gross_r_own_stop"] = Q.cr1((g["gross_pts"] / g["S"]).to_numpy(), g["day"].to_numpy())
    for nm in ("C1", "C2", "C3"):
        for legs in (1, 2):
            p = f"{nm}x{legs}"
            out[p] = {"cost_oz": float(g[f"{p}_cost_oz"].mean()), "cost_r": float(g[f"{p}_cost_r"].mean()),
                      "cost_usd_per_trade": float((g[f"{p}_cost_oz"] * g[f"{p}_lots"] * 100).mean()),
                      "net_r": Q.cr1(g[f"{p}_net_r"].to_numpy(), g["day"].to_numpy())}
    return out


# ------------------------------------------------------------------------------------------------ the whole study
def sha_file(p: str) -> str:
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def git_head(d: str) -> str | None:
    try:
        return subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def run(rd: str, store: str, ledger: str, outp: str, pin_utc: str | None = None) -> dict:
    pin_utc = pin_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    df, rep = B3.load(rd, store)
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b36.STEP)
    ST = strata(X, gi)
    res = {"registration": REG, "pin_utc": pin_utc, "data_hash": H.data_hash(df), "bars": len(df), "first": str(df.index[0]),
           "last": str(df.index[-1]), "entries": int(2 * len(gi)),
           "inputs": {"research_data": git_head(rd), "market_data": git_head(store), "forward_ledger": git_head(ledger),
                      "code_sha256": {f: sha_file(os.path.join(HERE, f))[:16] for f in
                                      ("qpee_a.py", "qpee_formulas.py", "qpee_stats.py", "b36.py", "b32.py", "b33.py")}},
           "integrity": rep}
    res["A1_base_rates"] = reproduce_base_rates(df)
    res["A1b_b34_k30m"] = b34_k30m()
    races = {nm: race_all(X, gi, make_sim(X, nm)) for nm in SCEN}
    A0 = with_legs(races["C0"], 1)
    A0 = {"pnl": A0["pnl"]}
    cells = {}
    for col in COLS:
        nm, legs = (col, 1) if col == "C0" else (col[:2], int(col[-1]))
        A = races[nm]
        for si_, S in enumerate(SLS):
            for ti, T in enumerate(TPS):
                for sname, m in ST["masks"].items():
                    cells[f"{col}|S{S:g}|T{T:g}|{sname}"] = summarise(A, legs, A0, si_, ti, S, T, m, ST["day"])
    res["A2_cells"] = cells
    # sensitivity around C2 at S = 13
    sens = {"spread_x0.5": {"spread_mult": 0.5}, "spread_x1.5": {"spread_mult": 1.5}, "spread_x2": {"spread_mult": 2.0},
            "slip_in_0": {"slip_in": 0.0}, "slip_in_0.10": {"slip_in": 0.10}, "slip_in_0.40": {"slip_in": 0.40},
            "stop_slip_0": {"stop_slip": 0.0}, "stop_slip_0.19": {"stop_slip": 0.19}, "commission_0": {"comm": 0.0},
            "swap_off": {"swap_mult": 0.0}}
    S13 = SLS.index(13.0)
    sres = {"C2_reference": {f"T{T:g}|legs{lg}": _sens_row(races["C2"], lg, A0, S13, ti, T, ST) for ti, T in enumerate(TPS)
                             for lg in (1, 2)}}
    for name, ov in sens.items():
        A = race_all(X, gi, make_sim(X, "C2", **ov), sls=(13.0,), tps=TPS)
        A0s = {"pnl": A0["pnl"][S13:S13 + 1]}
        sres[name] = {f"T{T:g}|legs1": _sens_row(A, 1, A0s, 0, ti, T, ST) for ti, T in enumerate(TPS)}
    res["A2_sensitivity"] = sres
    res["closed_form_by_price"] = {
        f"P{P}|T{T:g}|legs{lg}": {"c_oz": 0.000016 * P, "p0_exec": F.exec_null(13, T, 0.37, 0.20),
                                  "breakeven": F.breakeven(13, T, 0.07, 0.000016 * P, lg),
                                  "required_lift": F.required_lift(13, T, 0.37, 0.20, 0.07, 0.000016 * P, lg),
                                  "delta_star_oz": F.entry_improvement_needed(13, T, 0.37, 0.20, 0.07, 0.000016 * P, lg),
                                  "lots": F.lots(13, 0.07, 0.000016 * P)}
        for P in (2000, 3000, 3814, 4000) for T in TPS for lg in (1, 2)}
    res["ninety"] = ninety(cells)
    res["A3_engine_setups"] = engine_setups(X, ledger, store, pin_utc)
    res["A4_actual_executions"] = A4
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1, default=float)
    return res


def _sens_row(A, legs, A0, si_, ti, T, ST) -> dict:
    s = summarise(A, legs, A0, si_, ti, 13.0, T, ST["masks"]["pooled"], ST["day"])
    return {x: s[x] for x in ("decided", "tp_first", "tp_first_cr1", "p0_exec", "breakeven", "required_lift_closed",
                               "delta_star_closed_oz", "net_r", "cost_oz_measured", "mean_spread_in")}


def ninety(cells: dict) -> dict:
    out = {"stop_for_90": {f"T{T:g}|{nm}": F.stop_for_rate(0.9, T, s, si) for T in TPS
                           for nm, s, si in (("C0", 0, 0), ("C2_london", 0.37, 0.20), ("C3_asia", 1.0, 0.40))}}
    best = None
    scanned = 0
    for key, c in cells.items():
        col, S, T, st = key.split("|")
        if float(S[1:]) > 30 or not c.get("decided") or c["decided"] < 30:
            continue
        scanned += 1
        lo = (c["tp_first_cr1"] or {}).get("ci95", [None])[0]
        if best is None or c["tp_first"] > best["tp_first"]:
            best = {"cell": key, "tp_first": c["tp_first"], "cr1_ci95": (c["tp_first_cr1"] or {}).get("ci95"),
                    "p0_exec": c["p0_exec"], "excess_over_p0_exec": c["tp_first"] - c["p0_exec"], "decided": c["decided"],
                    "lower_bound": lo}
    out["best_cell_S_le_30"] = best
    out["cells_scanned"] = scanned
    out["verdict"] = ("90% at S <= $30 is supported" if best and best["lower_bound"] is not None and best["lower_bound"] >= 0.9
                      else "90% at S <= $30 is not supported by this data")
    out["at_wide_stops"] = {k: {x: v.get(x) for x in ("tp_first", "share_neither", "net_r", "mean_lots")}
                            for k, v in cells.items() if k.endswith("|pooled") and ("|S90|" in k or "|S135|" in k)}
    return out


A4 = {"source": "docs/multibot/EXECUTION_DATA_REQUIREMENTS.md sections 1 and 7 (aggregates of the operator's MT5 screens)",
      "positions": 7, "fills": 12,
      "commission": "each of 7 commissions = 0.0016% of the opening value to the cent; none on a closing deal (OBSERVED)",
      "stop_slippage_usd": [0.00, 0.02, 0.02, 0.07, 0.19],
      "target_fills": "1, at the level",
      "broker_vs_vendor": "11 of 12 fills within $0.60 of the vendor's 5-minute bar at UTC+2; one stop fill $1.94 beyond the bar's high",
      "spread_readings": {"london_newyork": [0.37, 0.38, 0.38], "asia_median": 0.50, "asia_n": 6, "newyork_close": [0.80] * 4},
      "missing": ["entry slippage (no requested prices)", "a spread distribution (ticks / M1 with spread)",
                  "rejections, requotes, latency (Journal)", "swap never charged (all intraday)", "funded-stage conditions"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rd", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pin", default=None)
    a = ap.parse_args(argv)
    r = run(a.rd, a.store, a.ledger, a.out, a.pin)
    print(json.dumps({"A1": r["A1_base_rates"]["verdict"], "ninety": r["ninety"]["verdict"], "entries": r["entries"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
