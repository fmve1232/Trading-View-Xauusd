"""Execution costs from the operator's own MT5 exports. This is the evidence-gap work the operator instructed on 2026-12-08
(docs/DECISION_LOG.md, docs/multibot/EXECUTION_DATA_REQUIREMENTS.md); it is not strategy research.

The tool is read-only. It writes AGGREGATES only: no rows, tickets, account numbers, balances or P/L. Its input files stay
outside the public repository.

  python audit/tools/execution_costs.py ticks  --file ticks.csv --utc-offset 2            --out spreads_ticks.json
  python audit/tools/execution_costs.py bars   --file m1.csv    --utc-offset 2 --point 0.01 --out spreads_m1.json
  python audit/tools/execution_costs.py offset --bars m1.csv --ref <dir of UTC 5-minute CSVs: datetime, close> --out offset.json
  python audit/tools/execution_costs.py deals  --file deals.csv --utc-offset 2 [--ticks ticks.csv] --out deals.json

The broker server's UTC offset is never assumed. --utc-offset takes either:
- a number of hours read from the operator's screenshot, or
- the JSON written by `offset` (one offset per week, measured by matching the broker's bars to our UTC price history).

Sessions are the cost model's: Asia 22-07 UTC, London / New York 07-20, New York close 20-22.
"""
from __future__ import annotations

import argparse
import io
import json
import re

import numpy as np
import pandas as pd

COMM_OBSERVED = 0.000016          # 0.0016% of the opening value (OBSERVED on 5 positions; DOCUMENTED in the spec)
CONTRACT_OZ = 100.0               # DOCUMENTED
PCTS = (10, 50, 90, 99)


# ---------------------------------------------------------------- reading MT5 exports
def read_table(path: str) -> pd.DataFrame:
    """An MT5 export (UTF-8, UTF-8 with BOM or UTF-16; tab, comma or semicolon). Headers lower-cased, '<' '>' removed."""
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    first = text.splitlines()[0] if text else ""
    sep = max(("\t", ";", ","), key=first.count)
    df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False)
    df.columns = [c.strip().strip("<>").strip().lower() for c in df.columns]
    return df


def server_times(df: pd.DataFrame) -> pd.Series:
    if "date" in df.columns and "time" in df.columns:
        s = df["date"].str.strip() + " " + df["time"].str.strip()
    else:
        col = next(c for c in df.columns if c in ("datetime", "time", "open time", "open_time"))
        s = df[col].str.strip()
    s = s.str.replace(r"^(\d{4})\.(\d{2})\.(\d{2})", r"\1-\2-\3", regex=True)
    return pd.to_datetime(s, format="mixed")


def to_utc(t_srv: pd.Series, offset) -> tuple[pd.Series, int]:
    """Server time to UTC. offset: hours (number) or {'weeks': [{'week_start': 'YYYY-MM-DD', 'offset_h': h}, ...]}.
    Rows in a week with no measured offset become NaT and are counted."""
    if isinstance(offset, (int, float)):
        return (t_srv - pd.to_timedelta(float(offset), unit="h")).dt.tz_localize("UTC"), 0
    wk = {w["week_start"]: w["offset_h"] for w in offset["weeks"] if w.get("offset_h") is not None}
    start = (t_srv - pd.to_timedelta(t_srv.dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d")
    h = start.map(wk)
    out = (t_srv - pd.to_timedelta(h.astype(float), unit="h")).dt.tz_localize("UTC")
    return out, int(h.isna().sum())


def session(hours: np.ndarray) -> np.ndarray:
    return np.where((hours >= 22) | (hours < 7), "Asia 22-07", np.where(hours >= 20, "NY close 20-22", "London/NY 07-20"))


def _pct(x: np.ndarray, nd: int = 4) -> dict:
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if not len(x):
        return {"n": 0}
    return {"n": int(len(x)), "mean": round(float(x.mean()), nd), **{f"p{p}": round(float(np.percentile(x, p)), nd) for p in PCTS}}


def _by(values: np.ndarray, t_utc: pd.Series) -> dict:
    h = t_utc.dt.hour.to_numpy()
    sess = session(h)
    return {"all": _pct(values), "by_session": {s: _pct(values[sess == s]) for s in sorted(set(sess))},
            "by_utc_hour": {f"{k:02d}": _pct(values[h == k]) for k in sorted(set(h))}}


# ---------------------------------------------------------------- spreads
def tick_spreads(path: str, offset) -> dict:
    df = read_table(path)
    t_utc, unmatched = to_utc(server_times(df), offset)
    bid = pd.to_numeric(df["bid"].replace("", np.nan), errors="coerce").ffill()     # MT5 leaves an unchanged side empty
    ask = pd.to_numeric(df["ask"].replace("", np.nan), errors="coerce").ffill()
    ok = bid.notna() & ask.notna() & t_utc.notna()
    t, b, a = t_utc[ok].reset_index(drop=True), bid[ok].to_numpy(), ask[ok].to_numpy()
    sp = a - b
    per_min = pd.DataFrame({"t": t.dt.floor("min"), "sp": sp}).groupby("t")["sp"].last()
    gaps = t.diff().dt.total_seconds().to_numpy()[1:] if len(t) > 1 else np.array([])
    wk = (t.dt.dayofweek < 5).to_numpy()[1:] if len(t) > 1 else np.array([], bool)
    return {"source": "broker ticks (OBSERVED)", "ticks": int(len(sp)), "rows_without_offset": unmatched,
            "first_utc": str(t.iloc[0]) if len(t) else None, "last_utc": str(t.iloc[-1]) if len(t) else None,
            "crossed": int((sp < 0).sum()), "zero": int((sp == 0).sum()),
            "longest_weekday_gap_s": float(np.max(gaps[wk])) if wk.any() else None,
            "spread_usd_tick_weighted": _by(sp, t),
            "spread_usd_minute_sampled": _by(per_min.to_numpy(), pd.Series(per_min.index))}


def bar_spreads(path: str, offset, point: float) -> dict:
    df = read_table(path)
    t_utc, unmatched = to_utc(server_times(df), offset)
    sp = pd.to_numeric(df["spread"], errors="coerce").to_numpy() * point
    ok = t_utc.notna().to_numpy() & ~np.isnan(sp)
    t = t_utc[ok].reset_index(drop=True)
    return {"source": "broker M1 bars, the SPREAD field as recorded in the bar, in points x the DOCUMENTED point (OBSERVED; ticks are the "
                      "authoritative source)", "point_usd": point, "bars": int(ok.sum()), "rows_without_offset": unmatched,
            "first_utc": str(t.iloc[0]) if len(t) else None, "last_utc": str(t.iloc[-1]) if len(t) else None,
            "spread_usd": _by(sp[ok], t)}


# ---------------------------------------------------------------- the server's UTC offset, measured
def read_ref(path: str) -> pd.Series:
    """Our UTC 5-minute closes (the market-data store: monthly CSVs with datetime, close)."""
    import glob
    import os
    files = sorted(glob.glob(os.path.join(path, "*.csv"))) if os.path.isdir(path) else [path]
    df = pd.concat([pd.read_csv(f, usecols=["datetime", "close"]) for f in files])
    t = pd.to_datetime(df["datetime"], utc=True)
    return pd.Series(df["close"].to_numpy(float), index=t).sort_index()


def measure_offset(bars_path: str, ref_path: str, hours=range(-12, 13)) -> dict:
    """For each week of broker bars: the whole-hour shift that best aligns the broker's 5-minute returns with our UTC
    5-minute returns (Pearson correlation), with the runner-up for comparison."""
    df = read_table(bars_path)
    t_srv = server_times(df)
    close = pd.Series(pd.to_numeric(df["close"], errors="coerce").to_numpy(), index=t_srv).sort_index()
    b5 = close.groupby(close.index.floor("5min")).last()
    ref = read_ref(ref_path)
    rr = np.log(ref).diff()
    rr = rr[ref.index.to_series().diff() == pd.Timedelta("5min")]
    weeks = []
    for wk_start, chunk in b5.groupby(b5.index.normalize() - pd.to_timedelta(b5.index.dayofweek, unit="D")):   # server-time Monday
        br = np.log(chunk).diff()
        br = br[chunk.index.to_series().diff() == pd.Timedelta("5min")]
        scores = {}
        for h in hours:
            idx = (br.index - pd.Timedelta(hours=h)).tz_localize("UTC")
            j = pd.Series(br.to_numpy(), index=idx).to_frame("b").join(rr.rename("r"), how="inner").dropna()
            if len(j) >= 100 and j["b"].std() > 0 and j["r"].std() > 0:
                scores[h] = float(np.corrcoef(j["b"], j["r"])[0, 1])
        if not scores:
            weeks.append({"week_start": wk_start.strftime("%Y-%m-%d"), "offset_h": None, "reason": "fewer than 100 overlapping returns"})
            continue
        best = sorted(scores.items(), key=lambda kv: -kv[1])
        weeks.append({"week_start": wk_start.strftime("%Y-%m-%d"), "offset_h": best[0][0], "corr": round(best[0][1], 4),
                      "runner_up_h": best[1][0] if len(best) > 1 else None, "runner_up_corr": round(best[1][1], 4) if len(best) > 1 else None})
    found = [w["offset_h"] for w in weeks if w["offset_h"] is not None]
    return {"method": "per-week whole-hour shift maximising the correlation of 5-minute log returns, broker bars (server time) vs "
                      "the research store's UTC bars", "weeks": weeks, "distinct_offsets": sorted(set(found))}


# ---------------------------------------------------------------- deals: commission and slippage
_LEVEL = re.compile(r"\[?\s*(sl|tp)\s*([0-9]+(?:\.[0-9]+)?)", re.I)


def _col(df, *names):
    return next((c for c in names if c in df.columns), None)


def deal_costs(path: str, offset, ticks_path: str | None = None) -> dict:
    df = read_table(path)
    sym = _col(df, "symbol")
    if sym:
        df = df[df[sym].str.upper().str.contains("XAU")].reset_index(drop=True)
    typ, vol, px = _col(df, "type"), _col(df, "volume", "lots", "size"), _col(df, "price")
    com, ent, cmt = _col(df, "commission"), _col(df, "direction", "entry"), _col(df, "comment")
    t_utc, unmatched = to_utc(server_times(df), offset)
    v = pd.to_numeric(df[vol], errors="coerce").to_numpy()
    p = pd.to_numeric(df[px], errors="coerce").to_numpy()
    c = pd.to_numeric(df[com], errors="coerce").to_numpy() if com else np.full(len(df), np.nan)
    side = np.where(df[typ].str.lower().str.startswith("buy"), 1, np.where(df[typ].str.lower().str.startswith("sell"), -1, 0))
    entry = df[ent].str.lower().str.strip().to_numpy() if ent else np.array(["?"] * len(df))
    out = {"source": "the operator's MT5 deal history (OBSERVED)", "deals": int((side != 0).sum()), "rows_without_offset": unmatched}
    charged = (side != 0) & ~np.isnan(c) & (c != 0)
    rate = np.abs(c[charged]) / (v[charged] * CONTRACT_OZ * p[charged])
    out["commission"] = {"deals_charged": int(charged.sum()), "charged_on": sorted(set(entry[charged].tolist())),
                         "percent_of_notional": _pct(rate * 100, 6), "usd_per_lot": _pct(np.abs(c[charged]) / v[charged]),
                         "within_10pct_of_observed_0.0016pct": float(np.mean(np.abs(rate / COMM_OBSERVED - 1) <= 0.10)) if charged.any() else None}
    # exits at a stop or target: the level is in MT5's deal comment, e.g. "[sl 2034.50]"; a positive figure is a cost
    lv = df[cmt].str.extract(_LEVEL) if cmt else pd.DataFrame({0: [None] * len(df), 1: [None] * len(df)})
    kind = lv[0].str.lower().to_numpy()
    level = pd.to_numeric(lv[1], errors="coerce").to_numpy()
    slip_exit = -side * (level - p)                       # an exit SELL (side -1) closes a long: level - fill
    out["exit_slippage_usd_oz"] = {k: _pct(slip_exit[(kind == k) & (side != 0)]) for k in ("sl", "tp")}
    if ticks_path:
        tk = read_table(ticks_path)
        tt, _ = to_utc(server_times(tk), offset)
        order = np.argsort(tt.dt.tz_convert(None).to_numpy(), kind="stable")
        bid = pd.to_numeric(tk["bid"].replace("", np.nan), errors="coerce").ffill().to_numpy()[order]
        ask = pd.to_numeric(tk["ask"].replace("", np.nan), errors="coerce").ffill().to_numpy()[order]
        tv = tt.dt.tz_convert(None).to_numpy()[order]
        td = t_utc.dt.tz_convert(None).to_numpy()
        ins = (side != 0) & np.isin(entry, ("in", "?")) & (pd.isna(pd.Series(kind)).to_numpy())
        k = np.searchsorted(tv, td, side="right") - 1
        valid = ins & (k >= 0) & (k < len(tv))
        quote = np.where(side > 0, ask[np.clip(k, 0, len(ask) - 1)], bid[np.clip(k, 0, len(bid) - 1)])
        slip_in = side * (p - quote)                       # buy: fill - ask; sell: bid - fill; positive = paid worse
        lag = (td - tv[np.clip(k, 0, len(tv) - 1)]) / np.timedelta64(1, "s")
        out["entry_slippage_usd_oz_vs_last_tick"] = {**_pct(slip_in[valid]), "median_quote_age_s": float(np.median(lag[valid])) if valid.any() else None}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("ticks", "bars", "offset", "deals"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        if name == "offset":
            p.add_argument("--bars", required=True)
            p.add_argument("--ref", required=True)
        else:
            p.add_argument("--file", required=True)
            p.add_argument("--utc-offset", required=True, help="hours, or the JSON written by `offset`")
        if name == "bars":
            p.add_argument("--point", type=float, required=True, help="the DOCUMENTED point size in $ (from the specification)")
        if name == "deals":
            p.add_argument("--ticks", default=None)
    a = ap.parse_args(argv)
    off = None
    if a.cmd != "offset":
        try:
            off = float(a.utc_offset)
        except ValueError:
            off = json.load(open(a.utc_offset))
    res = {"ticks": lambda: tick_spreads(a.file, off), "bars": lambda: bar_spreads(a.file, off, a.point),
           "offset": lambda: measure_offset(a.bars, a.ref), "deals": lambda: deal_costs(a.file, off, a.ticks)}[a.cmd]()
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({k: v for k, v in res.items() if not isinstance(v, (dict, list))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
