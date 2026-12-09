"""Turn engine results into the JSON the website renders. Pure presentation: no decision is
made here that the engine did not already make."""
from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime, timezone

import numpy as np

import pandas as pd

from . import arm_h2, arm_h3, arm_h4, arm_h5, backtest, confirm, cost_profiles, holdout, news_calendar, ta, trade_race
from .config import ENGINE_VERSION, SCHEMA_BUILD
from .data.market import SYM

CHART_BARS = 1500


def _f(x, nd=2):
    if x is None:
        return None
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return x
    if math.isnan(xf) or math.isinf(xf):
        return None
    return round(xf, nd)


def _arr(a, nd=2, start=0):
    return [_f(x, nd) for x in np.asarray(a, dtype=float)[start:]]


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return _f(o, 4)
    return o


def kelly(last: dict, cfg, N: int, reg_mult: float = 1.0, cost_pts: float = 0.0) -> dict:
    """Dashboard Kelly sizing (v16 form: binary Kelly on P conditional on resolution, Wilson
    95% lower bound at effective N, half-Kelly, tail and drawdown haircuts), then the regime size
    haircut `regSizeMult` (0.5 abnormal, 0.75 at ATR percentile >= 80; Pine v32 L5500 on the risk %,
    and since the Pine line's v46 F-A52 on the $ and lots too). The website had left it out."""
    a = last["analog"]
    k = cfg.risk_percent
    detail = "risk % (no ROLL history yet)"
    if cfg.show_stats_engine and last["oos_neff"] >= 10 and a.get("oos_wr") is not None and a.get("avg_l", 0) > 0:
        br = (last["oos_bear_wr"] if not _isnan(last["oos_bear_wr"]) else 100.0 - a["oos_wr"]) / 100.0
        p_win = a["oos_wr"] / 100.0 if last["plan"]["long"] else br
        p_res = a["oos_wr"] / 100.0 + br
        n_eff = max(a["oos_n"] * p_res / N, 1.0)
        p_hat = p_win / p_res if p_res > 0 else 0.5
        z = 1.96
        den = 1.0 + z * z / n_eff
        ctr = (p_hat + z * z / (2 * n_eff)) / den
        hw = z * math.sqrt(p_hat * (1 - p_hat) / n_eff + z * z / (4 * n_eff * n_eff)) / den
        p = max(ctr - hw, 0.01)
        aw = a["avg_w_oos"] if a["avg_w_oos"] > 0 else a["avg_w"]
        al = a["avg_l_oos"] if a["avg_l_oos"] > 0 else a["avg_l"]
        b = aw / max(abs(al), 0.01)
        raw = (p * b - (1 - p)) / b * 100.0
        k = min(cfg.risk_percent, max(0.0, raw * 0.5))
        detail = f"p_lb={p:.2f} b={b:.2f} raw={raw:.2f}%"
        sk, ku = last.get("ret_skew"), last.get("ret_kurt")
        if sk is not None and sk < -0.5:
            k *= 0.85
        if ku is not None and ku > 1.0:
            k *= 0.75
        md = a.get("max_dd") or 0.0
        if md >= 30:
            k = 0.0
        elif md >= 20:
            k *= 0.5
        elif md >= 10:
            k *= 0.75
    if not _isnan(reg_mult) and reg_mult != 1.0:
        k *= reg_mult
        detail += f" × regime {reg_mult:g}"
    risk_usd = cfg.account_size * max(k, 0.0) / 100.0
    dist = last["plan"]["dist"]
    # D-13 (audit 2026-10-31, R-01): the loss at the stop is the stop distance PLUS the round-trip cost (session
    # spread + 2 x slippage + commission per oz, the engine's own cost model). Sizing on the distance alone lost
    # more than the chosen risk % (median cost / stop 0.14 on 5m). Pine sizes on the distance only.
    cost = cost_pts if cost_pts == cost_pts and cost_pts > 0 else 0.0
    per_lot = (dist + cost) * cfg.point_value if dist > 0 else 0.0
    raw_lots = risk_usd / per_lot if per_lot > 0 and cfg.point_value > 0 else 0.0
    floored = math.floor(raw_lots / 0.01 + 1e-9) * 0.01
    return {"kelly_pct": k, "detail": detail, "reg_size_mult": reg_mult, "risk_usd": risk_usd, "lots": min(max(floored, 0.0), 100.0),
            "below_min": raw_lots > 0 and floored < 0.01, "raw_lots": raw_lots, "cost_pts": cost, "risk_per_lot": per_lot}


CHURN_BARS, CHURN_FLIPS = 20, 2          # Pine Visuals v86: 2+ structure flips in 20 bars = churn


def session_counts(cal) -> np.ndarray:
    """Per bar: how many sessions of the bar's own kind (0 Asia, 1 London, 2 New York) had CLOSED by that bar.
    This is the engine's `sess_cnt`, rebuilt from its outputs (a session closes when the session id changes and the old
    one was 0-2), as Pine Visuals does (`ckSessN`). The engine divides its manipulation / continuation counts by it."""
    a, lo, ny = (cal[k].to_numpy(bool) for k in ("in_asian", "in_london", "in_ny"))
    sid = np.where(a, 0, np.where(lo, 1, np.where(ny, 2, 3)))
    cnt = [0, 0, 0]
    out = np.zeros(len(sid), dtype=int)
    for i in range(len(sid)):
        if i > 0 and sid[i] != sid[i - 1] and sid[i - 1] <= 2:
            cnt[sid[i - 1]] += 1
        out[i] = cnt[sid[i]] if sid[i] <= 2 else 0
    return out


def struct_label_states(F: dict) -> dict:
    """Per-bar copy of the engine's structure LABEL states (engine.run, blocks "pivots / BOS" and "CHoCH / MSS"):
    bos = the close crosses the active pivot level (internal or swing scale) that was not the last one broken;
    choch / mss = the HH / HL / LH / LL sequence states. The engine computes them on every bar but publishes them for
    the last bar only (dashboard.struct); its BOS EVENT also needs a strong body, volume, the ADX gate and a buffer.
    TradingView's Visuals (v95 SX block) labels the chart from these states, so the website draws them too (operator
    2026-12-09). Display only: no engine input, vote or gate reads this. tests/test_struct_labels.py compares every
    state with the engine's own last-bar flags on truncated runs."""
    c, v, vs, aa = (F[k].tolist() for k in ("c", "v", "vol_sma20", "aatr"))
    phs, pls, sphs, spls = (F[k].tolist() for k in ("piv_hi", "piv_lo", "swing_piv_hi", "swing_piv_lo"))
    n = len(c)
    out = {k: np.zeros(n, dtype=bool) for k in ("bos_b", "bos_s", "choch_b", "choch_s", "mss_b", "mss_s")}
    isn = lambda x: x is None or x != x                                          # noqa: E731
    ne = lambda a, b: (not isn(a)) and (not isn(b)) and a != b                  # noqa: E731 (Pine a != b)
    nan = float("nan")
    ar = asu = lbr = lbs = sar = sas = slbr = slbs = nan
    pbr = pbs = psbr = psbs = par = pas = psar = psas = nan
    sh1 = sh2 = sh3 = sl1 = sl2 = sl3 = nan
    seq_last = -999
    for i in range(n):
        ci, vi, a = c[i], v[i], aa[i]
        c1 = c[i - 1] if i > 0 else nan
        ph, pl = phs[i], pls[i]
        brs, bss = ar, asu
        if not isn(ph):
            if not isn(ar):
                lbr = ar
            ar = ph
        if not isn(pl):
            if not isn(asu):
                lbs = asu
            asu = pl
        sph, spl = sphs[i], spls[i]
        sbrs, sbss = sar, sas
        if not isn(sph):
            if not isn(sar):
                slbr = sar
            sar = sph
        if not isn(spl):
            if not isn(sas):
                slbs = sas
            sas = spl

        def up(snap, prev, lb):
            return (not isn(snap)) and ci > snap and c1 <= prev and ne(snap, lb)

        def dn(snap, prev, lb):
            return (not isn(snap)) and ci < snap and c1 >= prev and ne(snap, lb)
        out["bos_b"][i] = up(brs, pbr, lbr) or up(sbrs, psbr, slbr)
        out["bos_s"][i] = dn(bss, pbs, lbs) or dn(sbss, psbs, slbs)
        pbr, pbs, psbr, psbs = brs, bss, sbrs, sbss
        vol_ok = vi > vs[i]
        if not isn(ar) and ci > ar and c1 <= par and vol_ok:
            lbr, ar = ar, nan
        if not isn(asu) and ci < asu and c1 >= pas and vol_ok:
            lbs, asu = asu, nan
        if not isn(sar) and ci > sar and c1 <= psar and vol_ok:
            slbr, sar = sar, nan
        if not isn(sas) and ci < sas and c1 >= psas and vol_ok:
            slbs, sas = sas, nan
        par, pas, psar, psas = ar, asu, sar, sas
        if not isn(ph) or not isn(pl):
            if not isn(ph):
                sh3, sh2, sh1 = sh2, sh1, ph
            if not isn(pl):
                sl3, sl2, sl1 = sl2, sl1, pl
            seq_last = i
        valid = not any(isn(x) for x in (sh1, sh2, sh3, sl1, sl2, sl3))
        hl_, lh_ = valid and sl1 > sl2, valid and sh1 < sh2
        space, pad = (i - seq_last) >= 3, a * 0.5
        ok_b, ok_s = hl_ and abs(sl1 - sl2) >= pad, lh_ and abs(sh1 - sh2) >= pad
        prior_bull, prior_bear = valid and sh2 > sh3 and sl2 > sl3, valid and sh2 < sh3 and sl2 < sl3
        cb = prior_bear and hl_ and space and ok_b
        cs = prior_bull and lh_ and space and ok_s
        out["choch_b"][i], out["choch_s"][i] = cb, cs
        out["mss_b"][i] = cb and (valid and sh1 > sh2) and space and ok_b
        out["mss_s"][i] = cs and (valid and sl1 < sl2) and space and ok_s
    return out


def tv_struct_labels(st: dict, s: int = 0) -> list:
    """The labels TradingView's Visuals draws (v95 f_v101Struct): on a bar with a BOS state, or the first bar of a CHoCH /
    MSS state, one label per side: MSS, else CHoCH, else BOS. [bar index - s, dir, kind] from bar s on."""
    out = []
    for i in range(max(s, 0), len(st["bos_b"])):
        for d, b, ch, ms in ((1, "bos_b", "choch_b", "mss_b"), (-1, "bos_s", "choch_s", "mss_s")):
            ev_ch = bool(st[ch][i]) and not (i > 0 and st[ch][i - 1])
            ev_ms = bool(st[ms][i]) and not (i > 0 and st[ms][i - 1])
            if st[b][i] or ev_ch or ev_ms:
                out.append([i - s, d, "MSS" if ev_ms else "CHoCH" if ev_ch else "BOS"])
    return out


def churn(events: list[dict], c: np.ndarray, n_bars: int = CHURN_BARS) -> dict:
    """Pine Visuals v86 CHURN: direction changes between consecutive structure breaks (the engine's BOS / CHoCH / MSS,
    one direction per bar, bearish first as in Pine) on the last `n_bars` bars, and Kaufman's efficiency ratio."""
    n = len(c)
    by_bar = {}
    for e in events:
        if e["type"] in ("BOS", "CHoCH", "MSS") and e.get("dir") in (1, -1):
            by_bar[e["i"]] = -1 if (e["dir"] == -1 or by_bar.get(e["i"]) == -1) else 1
    d, flips = 0, 0
    for i in sorted(by_bar):
        if d != 0 and by_bar[i] != d and i >= n - n_bars:
            flips += 1
        d = by_bar[i]
    er = None
    if n > n_bars:
        path = float(np.nansum(np.abs(np.diff(c[n - n_bars - 1:]))))
        er = abs(float(c[-1] - c[n - n_bars - 1])) / path if path > 0 else None
    return {"flips": flips, "bars": n_bars, "churn": flips >= CHURN_FLIPS, "efficiency": er}


def swept_levels(R: dict, F: dict, i: int, d: int) -> list[dict]:
    """The pools a SWEEP event at bar i took (the engine's own test: wick through, close back), named for the alert."""
    lo, hi, c = F["l"][i], F["h"][i], F["c"][i]
    pools = (("PDL", R["pdl"][i]), ("PWL", R["pwl"][i]), ("PML", F["pm_low"][i])) if d == 1 else \
            (("PDH", R["pdh"][i]), ("PWH", R["pwh"][i]), ("PMH", F["pm_high"][i]))
    out = []
    for nm, p in pools:
        if p is None or _isnan(p):
            continue
        if (d == 1 and lo <= p and c > p) or (d == -1 and hi >= p and c < p):
            out.append({"name": nm, "px": _f(p)})
    return out


GATE_ORDER = ("Trend", "HTF", "Recent", "Sess", "News", "DD", "Trig")


def gate_sides(L: dict, F: dict, i: int) -> dict | None:
    """Both sides' entry gates on the last bar (display only), rebuilt from what the engine published.
    The engine logs one side, chosen by its bias step, while its WAIT reason follows the final scores, so the
    two can describe different sides. Returned only when the rebuild equals the engine's own log for the
    side it wrote; otherwise None and the site shows the log alone."""
    m = re.match(r"^([\u25b2\u25bc])\d/7(?: \[\u2717([^\]]*)\])?", str(L.get("decision_log") or ""))
    if not m:
        return None
    logged = sorted({"HTF" if x.startswith("HTF") else x for x in (m.group(2) or "").split()}, key=GATE_ORDER.index)
    common = [k for k in ("Recent", "News", "DD") if k in logged]            # the same for both sides
    s, sq = L.get("struct") or {}, float(F["session_quality"][i])
    sides = {}
    for side, trend, opp_htf, trig in (("long", F["bull_trend"][i], F["htf_bear_gate"][i], s.get("bull_act") or s.get("disp_up")),
                                       ("short", F["bear_trend"][i], F["htf_bull_gate"][i], s.get("bear_act") or s.get("disp_dn"))):
        fails = [k for k, ok in (("Trend", bool(trend)), ("HTF", not bool(opp_htf)), ("Sess", sq >= 30), ("Trig", bool(trig))) if not ok]
        sides[side] = sorted(fails + common, key=GATE_ORDER.index)
    side = "long" if m.group(1) == "\u25b2" else "short"
    return {**sides, "logged": side} if sides[side] == logged else None


HTF_SEC = {"5": 300, "15": 900, "60": 3600, "240": 14400, "D": 86400}


def _done_daily(df, asof, ny_session: bool) -> pd.Series | None:
    """Closes of the daily bars that had CLOSED by `asof` (a bar is 24 h from its open), so nothing repaints."""
    if df is None or not len(df) or "close" not in df:
        return None
    c = pd.to_numeric(df["close"], errors="coerce").dropna()
    if not len(c):
        return None
    ix = pd.DatetimeIndex(c.index)
    ix = ix.tz_localize("UTC") if ix.tz is None else ix.tz_convert("UTC")
    c = pd.Series(c.values, index=ix).sort_index()
    if ny_session:                                  # engine daily bars open at New York 17:00 and last 24 h
        return c[c.index + pd.Timedelta(days=1) <= asof]
    return c[c.index <= asof]                       # already lagged series (FRED values usable from the next day)


def daily_regime(d1, asof, real_yield=None, dxy_1h=None) -> dict:
    """The developed Pine line's DAILY REGIME tile (Visuals v86 `rgTxt`; display only, an UNTESTED hypothesis and
    never a signal): LONG when the 12-month return (last completed month-end against the one 12 months earlier) is
    positive AND the last completed day closed above its 200-day average; SHORT when both are negative / below;
    FLAT otherwise. The 20-day change of the real yield and of the dollar is context for the tooltip only
    (Pine `rgMacTxt`). Completed bars only: Pine reads close[1] / sma(200)[1] / monthly close[1] and close[13]."""
    asof = pd.Timestamp(asof)
    asof = asof.tz_localize("UTC") if asof.tzinfo is None else asof.tz_convert("UTC")
    out = {"label": None, "ret12": None, "close": None, "sma200": None, "m1": None, "m13": None,
           "ry20": None, "dxy20": None, "macro": None, "asof_day": None}
    c = _done_daily(d1, asof, ny_session=True)
    if c is not None and len(c):
        # the New York trading date of each session (open 17:00 New York the evening before)
        td = (c.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)).normalize().tz_localize(None)
        cur = (asof.tz_convert("America/New_York") + pd.Timedelta(hours=7)).tz_localize(None).to_period("M")
        months = pd.Series(c.values, index=td.to_period("M")).groupby(level=0).last()
        months = months[months.index < cur]                         # completed months only
        out["close"] = _f(c.iloc[-1], 2)
        out["asof_day"] = str(td[-1].date())
        if len(c) >= 200:
            out["sma200"] = _f(c.iloc[-200:].mean(), 2)
        if len(months) >= 13 and months.iloc[-13] > 0:
            out["m1"], out["m13"] = _f(months.iloc[-1], 2), _f(months.iloc[-13], 2)
            out["ret12"] = _f((months.iloc[-1] / months.iloc[-13] - 1.0) * 100.0, 2)
        if out["ret12"] is not None and out["sma200"] is not None:
            up = out["ret12"] > 0 and out["close"] > out["sma200"]
            dn = out["ret12"] < 0 and out["close"] < out["sma200"]
            out["label"] = "LONG" if up else "SHORT" if dn else "FLAT"
    ry = _done_daily(real_yield, asof, ny_session=False)
    if ry is not None and len(ry) >= 21:
        out["ry20"] = _f(ry.iloc[-1] - ry.iloc[-21], 3)
    if dxy_1h is not None and len(dxy_1h) and "close" in dxy_1h:
        h = pd.to_numeric(dxy_1h["close"], errors="coerce").dropna()
        ix = pd.DatetimeIndex(h.index)
        ix = ix.tz_localize("UTC") if ix.tz is None else ix.tz_convert("UTC")
        h = pd.Series(h.values, index=ix).sort_index()
        h = h[h.index + pd.Timedelta(hours=1) <= asof]
        day = (h.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)).normalize()
        dd = h.groupby(day).last()
        cur_day = (asof.tz_convert("America/New_York") + pd.Timedelta(hours=7)).normalize()
        dd = dd[dd.index < cur_day]                                 # completed New York days only
        if len(dd) >= 21:
            out["dxy20"] = _f(dd.iloc[-1] - dd.iloc[-21], 3)
    if out["ry20"] is not None and out["dxy20"] is not None:
        out["macro"] = 1 if out["ry20"] < 0 and out["dxy20"] < 0 else -1 if out["ry20"] > 0 and out["dxy20"] > 0 else 0
    return out


def gold_arrows(L: dict, F: dict, i: int, tf_sec: int) -> list[dict]:
    """The Pine v53-v73 GOLD ARROWS grid (Brief `f_brGrid`), display only: each indicator's state as what it means FOR
    GOLD. d > 0 supports gold up (2 = strong), d < 0 down, 0 neutral, None no data. Macro cells are the impact on gold,
    scaled by |avg corr| (> 0.5 strong, > 0.25 moderate, else neutral), as the Master's arrows (F-A54)."""
    def s(up, dn):
        return 1 if up else -1 if dn else 0

    def mag(valid, up, dn, r):
        if not valid:
            return None
        r = abs(float(r)) if r is not None and math.isfinite(float(r)) else 0.0
        return s(up, dn) * (2 if r > 0.5 else 1 if r > 0.25 else 0)

    def mv(valid, rise, fall):
        return "no data" if not valid else "rising" if rise else "falling" if fall else "flat"

    ev, st, fl, mt = L.get("evidence") or {}, L.get("struct") or {}, L.get("flow") or {}, L.get("mtf") or {}
    c = float(F["c"][i]); b, br = float(L["bull_score"]), float(L["bear_score"])
    e200, vw = float(F["ema200"][i]), float(F["vwap"][i])
    vah, val = fl.get("vah"), fl.get("val")
    g = lambda k: bool(F[k][i])                                                       # noqa: E731
    ac = lambda k: F["avg_corr"][k][i]                                                 # noqa: E731
    STRUCT = {"BOS": "break of structure", "CHoCH": "change of character", "MSS": "structure shift"}
    stype = st.get("bull_type") if st.get("bull_act") else st.get("bear_type") if st.get("bear_act") else None
    lb, ls_ = ev.get("liq_bull", 0), ev.get("liq_bear", 0)
    cells = [
        ("TREND", s(ev.get("bull_trend"), ev.get("bear_trend")),
         "uptrend" if ev.get("bull_trend") else "downtrend" if ev.get("bear_trend") else "no clear trend"),
        ("STRUCT", s(st.get("bull_act"), st.get("bear_act")),
         f"{'bullish' if st.get('bull_act') else 'bearish'} {STRUCT.get(stype, stype)} ({stype})" if stype else "no active break"),
        ("BIAS", 0 if abs(b - br) < 5 else s(b > br, br > b), f"long {b:.0f} vs short {br:.0f}"),
        ("LIQ", s(lb > ls_ + 3, ls_ > lb + 3), "pull toward the highs" if lb > ls_ + 3 else "pull toward the lows" if ls_ > lb + 3 else "balanced"),
        ("EMA200", s(c > e200, c < e200), "price above it" if c > e200 else "price below it"),
        ("VWAP", s(c > vw, c < vw), "price above it" if c > vw else "price below it"),
        ("VALUE", s(vah is not None and c > vah, val is not None and c < val),
         "above the value area" if vah is not None and c > vah else "below the value area" if val is not None and c < val else "inside the value area"),
        ("MTF", s(mt.get("conf_score", 0) > 20, mt.get("conf_score", 0) < -20), f"agreement {mt.get('conf_score', 0):+d}"),
    ]
    for k, nm in (("5", "5M"), ("15", "15M"), ("60", "1H"), ("240", "4H"), ("D", "1D")):
        live = tf_sec < HTF_SEC[k]                                                      # F-A63: a layer votes only above the chart
        sc_ = F["htf_scores"][k][i]
        cells.append((nm, s(bool(F["htf_bull"][k][i]), bool(F["htf_bear"][k][i])) if live else None,
                      (f"{'uptrend' if sc_ >= 60 else 'downtrend' if sc_ <= 40 else 'mixed'} ({sc_:.0f}/100)") if live else "no data on this TF"))
    cells += [
        ("CVD", s(fl.get("cvd_bull"), ev.get("cvd_bear")),
         "buyers stronger" if fl.get("cvd_bull") else "sellers stronger" if ev.get("cvd_bear") else "balanced"),
        ("DISPL", s(st.get("disp_up"), st.get("disp_dn")),
         "strong up candle" if st.get("disp_up") else "strong down candle" if st.get("disp_dn") else "none"),
        # the engine sets both flags True when its RSI-divergence filter is off (the default): that is no divergence
        ("RSI DIV", s(ev.get("rsi_div_bull"), ev.get("rsi_div_bear")) if ev.get("rsi_div_filter") else None,
         "divergence" if ev.get("rsi_div_filter") else "filter off (engine default)"),
        ("DXY", mag(g("dxy_valid"), g("dxy_bear"), g("dxy_bull"), ac("DXY")), "dollar " + mv(g("dxy_valid"), g("dxy_bull"), g("dxy_bear"))),
        ("10Y", mag(g("yld_valid"), g("yld_falling"), g("yld_rising"), ac("Yld")), "yields " + mv(g("yld_valid"), g("yld_rising"), g("yld_falling"))),
        ("TIPS", mag(g("tips_valid"), g("tips_falling"), g("tips_rising"), ac("TIPS")),
         ("real yield " + mv(g("tips_valid"), g("tips_rising"), g("tips_falling"))) if F.get("tips_on", True) else "off: same feed as 10Y"),
        ("EUR", mag(g("eur_valid"), g("eur_bull"), g("eur_bear"), ac("EUR")),
         "EURUSD " + mv(g("eur_valid"), g("eur_bull"), g("eur_bear")) + (" · confirms DXY" if g("dxy_valid") else " · USD vote")),
        ("XAG", mag(g("slv_valid"), g("slv_bull"), g("slv_bear"), ac("Slv")), "silver " + mv(g("slv_valid"), g("slv_bull"), g("slv_bear"))),
        ("SPX", s(g("spx_bull"), g("spx_bear")) if g("spx_valid") else None, "stocks " + mv(g("spx_valid"), g("spx_bull"), g("spx_bear"))),
        ("MACRO", s(F["macro_strength"][i] >= 15, F["macro_strength"][i] <= -15), f"score {F['macro_strength'][i]:+.0f} (±15 = a side)"),
    ]
    out = [{"name": n_, "d": d, "text": t} for n_, d, t in cells]
    cu, cd = bool(fl.get("climax_up")), bool(fl.get("climax_dn"))   # exhaustion either way: amber, not a side
    out.append({"name": "CLIMAX", "d": None, "amber": cu or cd, "glyph": "▲" if cu else "▼" if cd else "·",
                "text": ("buying" if cu else "selling") + " climax" if cu or cd else "none"})
    return out


def _isnan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def sr_scanner(F, scan_len=100, max_sr=6):
    """Visuals `scanSRLevels`: fractal highs/lows clustered within max(0.4 ATR, 0.03%)."""
    h, l, atr = F["h"], F["l"], F["atr"]
    n = len(h)
    if n < scan_len + 3:
        return {"res": [], "sup": []}
    a = atr[-1]
    res, sup = [], []
    for side, src in (("res", h), ("sup", l)):
        levels, strength = [], []
        for k in range(1, scan_len + 1):
            j = n - 1 - k
            if j - 1 < 0:
                break
            x, xn, xp = src[j], src[j - 1], src[j + 1]
            is_f = (x > xn and x >= xp) if side == "res" else (x < xn and x <= xp)
            if not is_f:
                continue
            thr = max(a * 0.4, x * 0.0003) / max(x, 1.0)
            hit = False
            for q, lev in enumerate(levels):
                if abs(lev - x) / lev < thr:
                    strength[q] += 1
                    hit = True
                    break
            if not hit and len(levels) < max_sr:
                levels.append(float(x))
                strength.append(1)
        (res if side == "res" else sup).extend({"price": _f(p), "touches": s} for p, s in zip(levels, strength))
    return {"res": res, "sup": sup}


H2_RULES = [   # [key, long wording, short wording] -- display text for the rules in arm_h2.py
    ["trend", "Trend: close above EMA200 and EMA20 above EMA100", "Trend: close below EMA200 and EMA20 below EMA100"],
    ["sweep", "Liquidity sweep in the last 3 bars: wick below PDL/PWL/PML or the swing low, close back above it",
              "Liquidity sweep in the last 3 bars: wick above PDH/PWH/PMH or the swing high, close back below it"],
    ["value", "The sweep reached the value-area low (VAL) or lower", "The sweep reached the value-area high (VAH) or higher"],
    ["confirmation", "Confirmation: close above the previous bar's high", "Confirmation: close below the previous bar's low"],
    ["session", "Active session (London / New York)", "Active session (London / New York)"],
]


H3_RULES = [   # [key, long wording, short wording] -- display text for the rules in arm_h3.py (Amendment 7)
    ["trend", "Trend: at least 2 of 1H / 4H / 1D up (score >= 60 on the last completed bar)",
              "Trend: at least 2 of 1H / 4H / 1D down (score <= 40 on the last completed bar)"],
    ["swing", "An untouched 5-bar swing low is waiting below", "An untouched 5-bar swing high is waiting above"],
    ["sweep", "This bar wicked below that swing low and closed back above it", "This bar wicked above that swing high and closed back below it"],
    ["value", "Close at or below the volume POC (discount)", "Close at or above the volume POC (premium)"],
    ["risk", "Stop 0.15 ATR beyond the wick is 0.5 to 5 ATR away", "Stop 0.15 ATR beyond the wick is 0.5 to 5 ATR away"],
]


def _arm_record(arm, key, market, trades, cfg, now, store_dir):
    """Freeze manifest + append-only ledger for a separately registered arm; returns (manifest, pre, post)."""
    if market.synthetic:
        man2 = {"arm": arm, "freeze_key": key, "freeze_utc": now.isoformat(), "status": "SYNTHETIC"}
        post = holdout.split(trades, man2["freeze_utc"])[1]
    else:
        man2 = holdout.load_or_freeze_arm(store_dir, arm, key, now)
        post = holdout.update_ledger(store_dir, market.tf, arm, trades, man2["freeze_utc"], key, market.price_source)
    pre, _ = holdout.split(trades, man2["freeze_utc"])
    return man2, pre, post


STALE_BARS = 24   # Pine v76 "Mark the last H2 signal stale after (bars)" default; display only


def signal_status(F: dict, i0: int, plan: dict, trend_ok: bool, stale_bars: int = STALE_BARS) -> dict:
    """The last signal's age, outcome and LIVE / STALE (Pine v76, display only; the arm's rule is untouched).
    Each confirmed bar after the signal is checked against the signal's own stop, TP1 and TP2; a bar that touches the
    stop and a target counts the stop first (the order inside a bar is unknown, so this is the conservative reading).
    STALE = the trade is over (stopped, TP2, or TP1 then stop), older than `stale_bars`, or the arm's trend vote no
    longer agrees with the signal's direction."""
    n = len(F["c"])
    long_ = plan["dir"] == "LONG"
    sl, t1, t2 = plan.get("sl"), plan.get("tp1"), plan.get("tp2")
    out, tp1_hit = "open", False
    if None not in (sl, t1, t2):
        for j in range(i0 + 1, n):
            hi, lo = float(F["h"][j]), float(F["l"][j])
            stop = lo <= sl if long_ else hi >= sl
            r1 = hi >= t1 if long_ else lo <= t1
            r2 = hi >= t2 if long_ else lo <= t2
            if stop:
                out = "TP1 hit, then stop" if tp1_hit else "stopped"
                break
            if r2:
                out = "TP2 hit"
                break
            if r1 and not tp1_hit:
                tp1_hit, out = True, "TP1 hit"
    closed = out in ("stopped", "TP2 hit", "TP1 hit, then stop")
    bars = n - 1 - i0
    why = [x for x, on in (("trade over", closed), (f"older than {stale_bars} bars", bars > stale_bars),
                          ("trend no longer agrees", not trend_ok)) if on]
    return {"bars": bars, "outcome": out, "closed": closed, "trend_ok": bool(trend_ok), "stale": bool(why), "why": why,
            "stale_bars": stale_bars}


def _with_status(F, i0, p, checklist):
    side = "long" if p["dir"] == "LONG" else "short"
    return {**p, "status": signal_status(F, i0, p, bool((checklist.get(side) or {}).get("trend")))}


def h3_section(market, res, cfg, man, now, store_dir, idx) -> dict:
    trades, ev = arm_h3.simulate(res, market, cfg)
    key = arm_h3.freeze_key(man.get("freeze_key") or holdout.freeze_key(cfg))
    man3, pre, post = _arm_record("h3", key, market, trades, cfg, now, store_dir)
    n = len(idx)
    sig = [i for i in range(n) if ev["exec_buy"][i] or ev["exec_sell"][i]]

    def plan(i):
        return {"t": int(pd.Timestamp(idx[i]).timestamp()), "iso": idx[i].isoformat(), "dir": "LONG" if ev["exec_buy"][i] else "SHORT",
                "entry": _f(res.F["c"][i]), "sl": _f(ev["plan_sl"][i]), "tp1": _f(ev["plan_tp1"][i]), "tp2": _f(ev["plan_tp2"][i]),
                "swept": _f(ev["swept"][i])}
    return {"rules": H3_RULES, "freeze": man3, "checklist": ev["checklist"],
            "signal_now": plan(n - 1) if sig and sig[-1] == n - 1 else None,
            "last_signal": _with_status(res.F, sig[-1], plan(sig[-1]), ev["checklist"]) if sig else None, "signals": [plan(i) for i in sig[-200:]],
            "open": [t for t in trades if t.get("open")],
            "next_move_in_sample": arm_h2.next_move_stats(pre),
            "in_sample": backtest.metrics(pre, cfg.risk_percent), "forward": backtest.metrics(post, cfg.risk_percent),
            "forward_trades": post[-100:], "signals_per_bar": len(sig) / n if n else None}


def previous_record(store_dir, tf: str, arm: str, man_arm: dict, man_main: dict, cfg) -> dict | None:
    """The arm's forward record under the PREVIOUS freeze key, read from holdout/archive (display only; research/03 §7).
    Shown beside the current record after a restart, never pooled with it."""
    hist = (man_arm or {}).get("history") or []
    if not store_dir or not hist or not hist[-1].get("freeze_key"):
        return None
    prev = hist[-1]
    path = os.path.join(store_dir, "holdout", "archive", f"{tf}_{arm}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        led = [t for t in json.load(f) if isinstance(t, dict) and t.get("freeze_key") == prev["freeze_key"] and not t.get("open")]
    eng = prev["freeze_key"].rsplit(":", 1)[0]
    ver = next((h.get("engine_version") for h in (man_main or {}).get("history") or [] if h.get("freeze_key") == eng), None)
    m = backtest.metrics(led, cfg.risk_percent)
    return {"freeze_key": prev["freeze_key"], "engine_version": ver, "from": prev.get("freeze_utc"), "to": prev.get("ended_utc"), **m}


def h4_section(market, res, cfg, man, now, store_dir, idx) -> dict:
    """Arm H4 "Playbook" (Amendment 8): the site's playbook for the next bar, and its measured record."""
    trades, ev = arm_h4.simulate(res, cfg)
    key = arm_h4.freeze_key(man.get("freeze_key") or holdout.freeze_key(cfg))
    man4, pre, post = _arm_record("h4", key, market, trades, cfg, now, store_dir)
    n = len(idx)
    sig = [i for i in range(n) if ev["exec_buy"][i] or ev["exec_sell"][i]]

    def plan(i):
        return {"t": int(pd.Timestamp(idx[i]).timestamp()), "dir": "LONG" if ev["exec_buy"][i] else "SHORT", "entry": _f(res.F["c"][i]),
                "sl": _f(ev["plan_sl"][i]), "tp1": _f(ev["plan_tp1"][i]), "tp2": _f(ev["plan_tp2"][i]),
                "trigger": _f(ev["trigger"][i]), "tname": ev["tname"][i]}
    c = res.F["c"]
    ov = [abs(c[i] - ev["trigger"][i]) / abs(ev["trigger"][i] - ev["plan_sl"][i]) for i in sig
          if math.isfinite(ev["trigger"][i]) and math.isfinite(ev["plan_sl"][i]) and ev["trigger"][i] != ev["plan_sl"][i]]
    return {"playbook": arm_h4.playbook(res, n - 1), "freeze": man4,
            "signal_now": plan(n - 1) if sig and sig[-1] == n - 1 else None, "last_signal": plan(sig[-1]) if sig else None,
            "signals": [plan(i) for i in sig[-200:]], "open": [t for t in trades if t.get("open")],
            "in_sample": backtest.metrics(pre, cfg.risk_percent), "forward": backtest.metrics(post, cfg.risk_percent),
            "forward_trades": post[-100:], "signals_per_bar": len(sig) / n if n else None,
            # display (research/03 §7): how far past the trigger the entry close lands, in stop distances, on this
            # chart's own past triggers; the site turns the trigger-based reward:risk into an entry-based one
            "entry_overshoot": {"median": float(np.median(ov)) if ov else None, "n": len(ov)},
            "previous": previous_record(store_dir, market.tf, "h4", man4, man, cfg)}


def h5_section(market, res, cfg, man, now, store_dir, idx) -> dict:
    """Arm H5 "High confidence" (Amendment 10): the engine's own signal only when every layer agrees."""
    trades, ev = arm_h5.simulate(res, cfg, market.tf_sec)
    key = arm_h5.freeze_key(man.get("freeze_key") or holdout.freeze_key(cfg))
    man5, pre, post = _arm_record("h5", key, market, trades, cfg, now, store_dir)
    n = len(idx)
    sig = [i for i in range(n) if ev["exec_buy"][i] or ev["exec_sell"][i]]

    def plan(i):
        return {"t": int(pd.Timestamp(idx[i]).timestamp()), "dir": "LONG" if ev["exec_buy"][i] else "SHORT", "entry": _f(res.F["c"][i]),
                "sl": _f(ev["plan_sl"][i]), "tp1": _f(ev["plan_tp1"][i]), "tp2": _f(ev["plan_tp2"][i])}
    ck = ev["checklist"]
    last = plan(sig[-1]) if sig else None
    if last:
        side = "long" if last["dir"] == "LONG" else "short"
        last = {**last, "status": signal_status(res.F, sig[-1], last, bool(ck[side]["htf"]))}
    return {"freeze": man5, "checklist": ck, "signal_now": plan(n - 1) if sig and sig[-1] == n - 1 else None,
            "last_signal": last, "signals": [plan(i) for i in sig[-200:]], "open": [t for t in trades if t.get("open")],
            "in_sample": backtest.metrics(pre, cfg.risk_percent), "forward": backtest.metrics(post, cfg.risk_percent),
            "forward_trades": post[-100:], "in_sample_trades": pre[-30:], "signals_per_bar": len(sig) / n if n else None}


H6_CLOSED = ("Closed by Amendment F (audit/PREREGISTRATION.md, 2026-11-15): the engine no longer applies the score veto, so H6 "
             "equals the treatment arm on every bar and its question cannot be asked. Its live record up to the engine change "
             "is final; it closed before its 50-trade decision point, so it has no verdict.")


def h6_final(store_dir: str | None, tf: str) -> tuple[dict | None, list[dict]]:
    """H6's manifest and ledger as they stood when Amendment F closed it. Read only: nothing is written, so the record is
    neither restarted under a new key nor moved to the archive."""
    def read(rel):
        path = os.path.join(store_dir, "holdout", rel) if store_dir else None
        if not path or not os.path.exists(path):
            return None
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None
    led = read(f"{tf}_h6.json")
    return read("manifest_h6.json"), [t for t in led if isinstance(t, dict)] if isinstance(led, list) else []


def h6_section(market, res, cfg, man, now, store_dir, idx) -> dict:
    """Arm H6 "No score veto" (Amendment 12), closed by Amendment F: its final live record, read only. No signals are
    published, because H6's signals are now the engine's own."""
    fr, led = h6_final(None if market.synthetic else store_dir, market.tf)
    return {"closed": H6_CLOSED, "freeze": fr, "forward": backtest.metrics(led, cfg.risk_percent), "forward_trades": led[-100:]}


def h2_section(market, res, cfg, man, now, store_dir, idx) -> dict:
    trades, ev = arm_h2.simulate(res, cfg)
    key = arm_h2.freeze_key(man.get("freeze_key") or holdout.freeze_key(cfg))
    if market.synthetic:
        man2 = {"arm": "h2", "freeze_key": key, "freeze_utc": now.isoformat(), "status": "SYNTHETIC"}
        post = holdout.split(trades, man2["freeze_utc"])[1]
    else:
        man2 = holdout.load_or_freeze_arm(store_dir, "h2", key, now)
        post = holdout.update_ledger(store_dir, market.tf, "h2", trades, man2["freeze_utc"], key, market.price_source)
    pre, _ = holdout.split(trades, man2["freeze_utc"])
    n = len(idx)
    sig = [i for i in range(n) if ev["exec_buy"][i] or ev["exec_sell"][i]]
    def plan(i):
        return {"t": int(pd.Timestamp(idx[i]).timestamp()), "iso": idx[i].isoformat(), "dir": "LONG" if ev["exec_buy"][i] else "SHORT",
                "entry": _f(res.F["c"][i]), "sl": _f(ev["plan_sl"][i]), "tp1": _f(ev["plan_tp1"][i]), "tp2": _f(ev["plan_tp2"][i]),
                "sweep_t": int(pd.Timestamp(idx[ev["sweep_bar"][i]]).timestamp())}
    return {"rules": H2_RULES, "freeze": man2, "checklist": ev["checklist"],
            "signal_now": plan(n - 1) if sig and sig[-1] == n - 1 else None,
            "last_signal": _with_status(res.F, sig[-1], plan(sig[-1]), ev["checklist"]) if sig else None, "signals": [plan(i) for i in sig[-200:]],
            "open": [t for t in trades if t.get("open")],
            "next_move_in_sample": arm_h2.next_move_stats(pre),
            "in_sample": backtest.metrics(pre, cfg.risk_percent), "forward": backtest.metrics(post, cfg.risk_percent),
            "forward_trades": post[-100:], "signals_per_bar": len(sig) / n if n else None}


def _level_asof(market, i: int) -> int | None:
    """When the shown 10-year yield level (^TNX close[1], display only) was last updated: the open of the last ^TNX bar
    that opened before the chart bar's close, i.e. the moment the close it shows became final. ^TNX trades only in US
    hours, so outside them the level is hours old; the site shows this time beside it (Amendment G, display)."""
    lev = (market.ext_macro or {}).get("us10y_level")
    if lev is None or not len(lev):
        return None
    close_t = int(ta.epoch_s(market.base.index[i:i + 1])[0]) + int(market.tf_sec)
    opens = ta.epoch_s(lev.index)
    k = int(np.searchsorted(opens, close_t, side="left")) - 1
    return int(opens[k]) if k >= 1 else None


def build(market, res, res_ctrl, cfg, man: dict, now: datetime | None = None, store_dir: str | None = None,
          res_chal=None) -> dict:
    now = now or datetime.now(timezone.utc)
    F, R, L = res.F, res.rows, res.last
    n = F["n"]
    idx = F["index"]
    s = max(0, n - CHART_BARS)
    ep = ta.epoch_s(idx)
    t = ep[s:].tolist()
    N = res.outcome_n
    L["ret_skew"] = float(F["ret_skew"][-1])
    L["ret_kurt"] = float(F["ret_kurt"][-1])
    rt_cost = float(F["sess_spread"][-1]) + 2.0 * cfg.slippage_pts + cfg.commission_l / max(cfg.point_value, 1.0)
    ks = kelly(L, cfg, N, float(F["reg_size_mult"][-1]), rt_cost)
    ks["spread_pts"] = float(F["sess_spread"][-1])     # the engine's session spread, for the per-account profiles
    atr14 = float(F["atr"][-1])
    sn = session_counts(F["cal"])
    checks = {   # Pine Visuals v86 / v92 CHECKS (display only; thresholds are Pine's stated conventions, not fitted)
        "cost_pts": rt_cost, "atr": atr14, "cost_pct_atr": rt_cost / atr14 * 100.0 if atr14 > 0 else None,
        "cost_amber_pct": 15.0, "cost_red_pct": 25.0, "churn": churn(res.events, np.asarray(F["c"], float)),
        "sess_n": int(sn[-1]), "daily_cap_r": -2.0}
    i = n - 1

    chart = {
        "t": t, "o": _arr(F["o"], 2, s), "h": _arr(F["h"], 2, s), "l": _arr(F["l"], 2, s), "c": _arr(F["c"], 2, s),
        "v": _arr(F["v"], 0, s), "ema20": _arr(F["ema20"], 2, s), "ema100": _arr(F["ema100"], 2, s),
        "ema200": _arr(F["ema200"], 2, s), "vwap": _arr(F["vwap"], 2, s), "wvwap": _arr(F["wvwap"], 2, s),
        "mvwap": _arr(F["mvwap"], 2, s), "bb_up": _arr(F["bb_basis"] + F["bb_dev"], 2, s),
        "bb_lo": _arr(F["bb_basis"] - F["bb_dev"], 2, s), "bb_mid": _arr(F["bb_basis"], 2, s),
        "bull": _arr(R["bull"], 1, s), "bear": _arr(R["bear"], 1, s), "range": _arr(R["range"], 1, s),
        "tq": _arr(R["tq"], 0, s), "conf": _arr(R["conf"], 0, s), "pdh": _arr(R["pdh"], 2, s), "pdl": _arr(R["pdl"], 2, s),
        "pwh": _arr(R["pwh"], 2, s), "pwl": _arr(R["pwl"], 2, s), "vpoc": _arr(R["vpoc"], 2, s),
        "vah": _arr(R["vah"], 2, s), "val": _arr(R["val"], 2, s), "adx": _arr(F["adx"], 1, s), "rsi": _arr(F["rsi"], 1, s),
        "ob_bull_lo": _arr(R["ob_bull_lo"], 2, s), "ob_bull_hi": _arr(R["ob_bull_hi"], 2, s),     # SETUP alerts (B16)
        "ob_bear_lo": _arr(R["ob_bear_lo"], 2, s), "ob_bear_hi": _arr(R["ob_bear_hi"], 2, s),
        "session": [str(x) for x in F["session_label"][s:]],
        # TradingView's BOS / CHoCH / MSS labels (Visuals v95), [bar offset, dir, kind]: display only (struct_label_states)
        "tv_struct": tv_struct_labels(struct_label_states(F), s),
    }
    if market.tf == "15m":   # B31b-SHADOW-FWD (quantum/shadow.py) reads these engine rows; display path, outside the freeze key
        chart.update({"atr": _arr(F["atr"], 3, s), "aatr": _arr(F["aatr"], 3, s), "vwap_lo2": _arr(F["vwap_lo2"], 2, s),
                      "vwap_up2": _arr(F["vwap_up2"], 2, s), "eqh": _arr(R["eqh"], 2, s), "eql": _arr(R["eql"], 2, s),
                      "regime": [str(x) for x in list(R["regime_label"])[s:]]})
    cal = F["cal"]
    brk = {"vwap": cal["crossed_day"].to_numpy(), "wvwap": cal["crossed_week"].to_numpy(), "mvwap": cal["crossed_month"].to_numpy()}
    chart["anchor"] = {k: [int(j - s) for j in np.flatnonzero(v) if j >= s] for k, v in brk.items()}
    chart["anchor"].update({k: chart["anchor"]["vwap"] for k in ("pdh", "pdl")})
    chart["anchor"].update({k: chart["anchor"]["wvwap"] for k in ("pwh", "pwl")})
    ev_types = {"BOS", "CHoCH", "MSS", "SWEEP", "SIGNAL", "VETO", "TRACK_EXIT", "RISK_LOCK"}
    markers = []
    for e in res.events:
        if e["i"] < s or e["type"] not in ev_types:
            continue
        m = {"t": int(ep[e["i"]]), "type": e["type"], "dir": e.get("dir", 0), "px": _f(e.get("px"))}
        if e["type"] == "SIGNAL":
            m.update(tq=e["tq"], sl=_f(e["sl"]), tp1=_f(e["tp1"]), tp2=_f(e["tp2"]), tp3=_f(e["tp3"]))
        if e["type"] == "VETO":
            m["why"] = e["why"]
        if e["type"] == "TRACK_EXIT":
            m["r"] = _f(e["r"])
        if e["type"] == "SWEEP":
            m["lvl"] = swept_levels(R, F, e["i"], e.get("dir", 0))     # display: which pool was swept (Pine v84)
        markers.append(m)
    zones = []
    open_z = {}
    for e in res.events:
        if e["type"] in ("OB", "FVG"):
            key = (e["type"], e["dir"])
            z = {"type": e["type"], "dir": e["dir"], "hi": _f(e["hi"]), "lo": _f(e["lo"]),
                 "t0": int(ep[max(e["start"], 0)]), "t1": None, "failed": e.get("failed", False)}
            if key in open_z:
                open_z[key]["t1"] = z["t0"]
            open_z[key] = z
            zones.append(z)
        elif e["type"] in ("OB_END", "FVG_END"):
            key = (e["type"][:-4], e["dir"])
            if key in open_z and open_z[key]["t1"] is None:
                open_z[key]["t1"] = int(ep[e["i"]])
                del open_z[key]
    zones = [z for z in zones if (z["t1"] is None or z["t1"] >= t[0])][-60:]
    decisions = [{"t": int(ep[e["i"]]), "from": e["from"], "to": e["to"]}
                 for e in res.events if e["type"] == "DECISION"][-40:]

    def macro_row(key, fk, arrow_up, arrow_dn):
        valid = bool(F[f"{fk}_valid"][i]) if f"{fk}_valid" in F else False
        cs = F["corr"][key]
        return {"valid": valid, "value": _f(F[f"{fk}_c1"][i], 4), "ema10": _f(F[f"{fk}_e10"][i], 4), "ema20": _f(F[f"{fk}_e20"][i], 4),
                "gold_bullish": bool(arrow_up[i]), "gold_bearish": bool(arrow_dn[i]),
                "corr": [_f(cs[0][i], 3), _f(cs[1][i], 3), _f(cs[2][i], 3)], "avg_corr": _f(F["avg_corr"][key][i], 3),
                "health": _f(F["corr_health"][key][i], 1)}
    macro = {
        "DXY": macro_row("DXY", "dxy", F["dxy_bear"], F["dxy_bull"]),
        "US10Y": {**macro_row("Yld", "yld", F["yld_falling"], F["yld_rising"]),   # Amendment G: the factor is ZN=F, inverted
                  "source": SYM["us10y"], "inverted": bool(cfg.invert_yield), "level_source": SYM["us10y_level"],
                  "yield": _f(F["y10_level"][i], 3) if "y10_level" in F else None, "yield_t": _level_asof(market, i)},
        "XAG": macro_row("Slv", "slv", F["slv_bull"], F["slv_bear"]),
        "SPX": macro_row("SPX", "spx", F["spx_bull"], F["spx_bear"]),
        "EURUSD": macro_row("EUR", "eur", F["eur_bull"], F["eur_bear"]),
        "TIPS": macro_row("TIPS", "tips", F["tips_falling"], F["tips_rising"]),
        "tips_source": cfg.tips_source, "tips_on": bool(F.get("tips_on", True)),
        "dxy_rsi": _f(F["dxy_rsi"][i], 1),
        "curve_2s10s": _f(F["curve_2s10s"][i], 3), "curve_steepening": bool(F["curve_steep"][i]),
        "vix": _f(F["vix"][i], 2),
        "cot": {"valid": bool(F["cot_valid"][i]), "pct": _f(F["cot_pct"][i], 1), "crowded_long": bool(F["cot_crowd_long"][i]),
                "crowded_short": bool(F["cot_crowd_short"][i]), "gating": cfg.cot_enable, "regime": int(F["cot_regime"][i])},
        "oi": {"valid": bool(F["oi_valid"][i]), "chg_pct": _f(F["oi_chg_pct"][i], 2), "state": str(F["oi_state"][i]),
               "conviction": int(F["oi_conviction"][i]), "note": "weekly CFTC open interest (TradingView uses daily)"},
        "gc": {"enabled": bool(F["gc_enabled"]), "valid": bool(F["gc_valid"][i]), "fail": str(F["gc_fail"][i]),
               "confirms_bull": bool(F["gc_confirms_bull"][i]), "confirms_bear": bool(F["gc_confirms_bear"][i]),
               "diverges": bool(F["gc_diverges"][i]), "strong_bull": bool(F["gc_strong_bull"][i]), "strong_bear": bool(F["gc_strong_bear"][i]),
               "value": _f(F["gc_c1"][i], 2)},
        "status_line": " ".join(f"{k}:{'OK' if F[f'{k}_STATUS'][i] == 0 else 'NA'}" for k in ("GC", "OI", "US2Y", "COT")),
        "corr_sig": {str(k): _f(v, 3) for k, v in F["corr_sig"].items()},
        "avg_corr_health": _f(F["avg_corr_health"][i], 1), "avg_stability": _f(F["avg_stability"][i], 3),
    }

    # analog diagnostics (Diagnostics §3, §5)
    A = L["analog"]
    ow = A.get("oos_wr")
    o_neff = L["oos_neff"]
    wr_dir = (A["bear"] if L["bear_bias"] > L["bull_bias"] else A["wr"]) / 100.0
    diag_wr_ci = 1.96 * math.sqrt(max(wr_dir * (1 - wr_dir), 0.0) / max(A["match"] / max(N, 1), 1.0)) * 100.0 if A["match"] >= 30 else None
    diag_oos_ci = 1.96 * math.sqrt(max(ow / 100.0 * (1 - ow / 100.0), 0.0025) / max(A["oos_n"] / N, 1.0)) * 100.0 if o_neff >= 10 else None
    rel = []
    cr = L["cal_rel"]
    for k in range(5):
        rel.append({"bin": k, "n": cr[k * 3], "pred": _f(cr[k * 3 + 1], 1), "obs": _f(cr[k * 3 + 2], 1)})

    band = max(F["aatr"][i], F["atr"][i]) * 2.0
    eff_fb = max(4, int(math.floor(cfg.forecast_bars * float(F["reg_horizon_mult"][i]) + 0.5)))
    c_prev = F["c"][i - 1] if i > 0 else F["c"][i]
    cone = {"band": _f(band), "bars": eff_fb, "z": 2.0,
            "breach_up": bool(F["c"][i] > c_prev + band), "breach_dn": bool(F["c"][i] < c_prev - band),
            "upper": [_f(F["c"][i] + band * math.sqrt(k)) for k in range(1, eff_fb + 1)],
            "lower": [_f(F["c"][i] - band * math.sqrt(k)) for k in range(1, eff_fb + 1)],
            "note": "volatility envelope (Z x ATR x sqrt(bars)); it does not forecast direction"}

    # backtests
    bt = {}
    for name, rr in (("treatment", res), ("control", res_ctrl), ("challenger", res_chal)):
        if rr is None:
            continue
        trades = backtest.simulate(rr, cfg)
        pre, _ = holdout.split(trades, man["freeze_utc"])
        post = holdout.update_ledger(store_dir, market.tf, name, trades, man["freeze_utc"], man.get("freeze_key") or holdout.freeze_key(cfg), market.price_source) \
            if not market.synthetic else holdout.split(trades, man["freeze_utc"])[1]
        m_all = backtest.metrics(trades, cfg.risk_percent)
        eq = []
        acc = 0.0
        for tr in trades:
            if tr.get("open"):
                continue
            acc += tr["r"]
            eq.append({"t": tr["exit_time"], "r": round(acc, 3)})
        bt[name] = {
            "metrics": m_all, "holdout": backtest.metrics(post, cfg.risk_percent), "in_sample": backtest.metrics(pre, cfg.risk_percent),
            "walk_forward": backtest.walk_forward(trades, idx), "monte_carlo": backtest.monte_carlo(trades, risk_pct=cfg.risk_percent),
            "calibration": backtest.calibration_test(trades), "by_session": backtest.breakdown(trades, "session"),
            "by_regime": backtest.breakdown(trades, "regime"), "by_dir": backtest.breakdown(trades, "dir"),
            "equity": eq[-800:], "trades": trades[-300:], "open": [tr for tr in trades if tr.get("open")],
            "holdout_trades": post[-300:],
            "funnel": rr.last["funnel"],
        }

    # arm H2 "Sweep and Value" (pre-registered, Amendment 5): its own freeze key and ledger
    try:
        h2 = h2_section(market, res, cfg, man, now, store_dir, idx)
    except Exception as e:  # noqa: BLE001 - H2 must never break the page
        h2 = {"error": f"{type(e).__name__}: {e}"[:200]}
    # arm H4 "Playbook" (Amendment 8): the displayed playbook and its own freeze key and ledger
    try:
        h4 = h4_section(market, res, cfg, man, now, store_dir, idx)
    except Exception as e:  # noqa: BLE001 - H4 must never break the page
        h4 = {"error": f"{type(e).__name__}: {e}"[:200]}
    try:   # arm H5 "High confidence" (Amendment 10): its own freeze key and ledger
        h5 = h5_section(market, res, cfg, man, now, store_dir, idx)
    except Exception as e:  # noqa: BLE001 - H5 must never break the page
        h5 = {"error": f"{type(e).__name__}: {e}"[:200]}
    try:   # arm H6 "No score veto" (Amendment 12): its own freeze key and ledger
        h6 = h6_section(market, res, cfg, man, now, store_dir, idx)
    except Exception as e:  # noqa: BLE001 - H6 must never break the page
        h6 = {"error": f"{type(e).__name__}: {e}"[:200]}
    # arm H3 "Sweep-to-Value" (the Pine line's H2 rule, Amendment 7): its own freeze key and ledger
    try:
        h3 = h3_section(market, res, cfg, man, now, store_dir, idx)
    except Exception as e:  # noqa: BLE001 - H3 must never break the page
        h3 = {"error": f"{type(e).__name__}: {e}"[:200]}

    try:   # "Your trade" panel (display only): how often each decision source reached a TP before an SL, vs random
        race = trade_race.build(market, res, res_chal, cfg, man, store_dir)
    except Exception as e:  # noqa: BLE001 - the panel must never break the page
        race = {"error": f"{type(e).__name__}: {e}"[:200]}
    sr = sr_scanner(F)
    try:   # high-confidence confirmation panel (display only): data quality + nine-layer approval (quantum/confirm.py)
        hc = confirm.build(market, res, race, checks, sr, now)
    except Exception as e:  # noqa: BLE001 - the panel must never break the page
        hc = {"error": f"{type(e).__name__}: {e}"[:200]}

    forming = None
    if market.forming is not None:
        fb = market.forming
        forming = {"t": int(pd.Timestamp(fb.name).timestamp()), "o": _f(fb["open"]), "h": _f(fb["high"]), "l": _f(fb["low"]), "c": _f(fb["close"])}
    last_open = idx[-1]
    last_close = last_open + np.timedelta64(market.tf_sec, "s")
    plan = L["plan"]
    payload = {
        "meta": {
            "tf": market.tf, "tf_sec": market.tf_sec, "generated_utc": now.isoformat(), "engine_version": ENGINE_VERSION,
            "schema_build": SCHEMA_BUILD, "config_hash": cfg.hash(), "price_source": market.price_source,
            "volume_source": market.volume_source, "synthetic": market.synthetic, "bars": n,
            "first_bar": idx[0].isoformat(), "last_bar_open": last_open.isoformat(), "last_bar_close": last_close.isoformat(),
            "outcome_n": N, "hist_max": res.hist_max, "vol_imputed_bars": F["vol_imputed"],
            "forming": forming, "config": cfg.to_dict(),
        },
        "data_status": [st.to_dict() for st in market.status.values()],
        "holdout": {k: man.get(k) for k in ("freeze_key", "config_hash", "engine_code_hash", "engine_version", "freeze_utc", "status", "history")},
        "chart": chart, "markers": markers, "zones": zones, "sr": sr, "decisions": decisions, "cone": cone,
        "dashboard": {**{k: v for k, v in L.items() if k not in ("analog", "plan")}, "plan": plan, "kelly": ks, "checks": checks,
                      "gate_sides": gate_sides(L, F, n - 1), "gold_arrows": gold_arrows(L, F, n - 1, market.tf_sec),
                      # the Master's _sessTicks reads session MEMBERSHIP, New York first; the engine's label puts London
                      # and the kill zones first, so the dashboard needs the flags (display only, audit 2026-12-02)
                      "sess_in": {k: bool(F["cal"][f"in_{k}"].to_numpy(bool)[n - 1]) for k in ("asian", "london", "ny")},
                      "daily_regime": daily_regime(market.htf.get("D"), last_close, market.ext_daily.get("DFII10"),
                                                   market.ext_macro.get("dxy"))},
        "analog": {**A, "scan": L["analog_scan"], "hit_prob": L["hit_prob"], "hit_n": L["hit_n"],
                   "race_prob": L["race_prob"], "race_n": L["race_n"], "reliability": rel, "base_rate": _f(cr[15], 1),
                   "wr_ci": _f(diag_wr_ci, 1), "oos_ci": _f(diag_oos_ci, 1), "cal_q": L["cal_q"]},
        "macro": macro,
        "backtest": bt,
        "h2": h2,
        "h3": h3,
        "h4": h4,
        "h5": h5,
        "h6": h6,
        "cost_profiles": cost_profiles.export(),   # display-only sizing profiles (audit/COST_PROFILES.md)
        "news": news_calendar.export(),            # dated NFP / CPI / FOMC (display; Pine Visuals v86 / v92)
        "trade_race": race,                        # "Your trade" panel (quantum/trade_race.py)
        "hc": hc,                                  # high-confidence confirmation panel (quantum/confirm.py)
    }
    return _clean(payload)
