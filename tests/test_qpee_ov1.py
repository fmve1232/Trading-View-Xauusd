"""QPEE-OV1 (quantum/research/qpee_ov1.py) on synthetic data only: bias, levels, orders, the control, the pass rule, no look-ahead."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum import holdout
from quantum.data import sources
from quantum.research import b32 as B, qpee_ov1 as O, qpee_ov1_report as Q

T0 = pd.Timestamp("2026-06-02 08:00", tz="UTC")                                 # a Tuesday
S = 1.0                                                                         # A0 = 3600


def ctx(bars, start=T0, cost=0.77):
    """bars: (open, high, low, close) offsets from 3600."""
    a = np.array(bars, float) + 3600
    idx = pd.date_range(start, periods=len(a), freq="5min")
    t = idx.as_unit("s").asi8.astype(np.int64)
    X = B.Ctx(idx, t, a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 3] / 3600, np.full(len(a), 2.0))
    ny = idx.tz_convert("America/New_York")
    X.f.update(cost=np.full(len(a), cost), tdate=(t // 86400), nymin=(ny.hour * 60 + ny.minute).to_numpy(), news30=np.zeros(len(a), bool))
    return X


def ev(d=1, i=0, kmax=95, **kw):
    return {"i": i, "d": d, "A0": 3600.0, "s": S, "t0": 0, "kmax": kmax, "levels": ["PDL"], "kind": "sweep", **kw}


def flip(bars):
    return [(-o, -lo, -h, -c) for o, h, lo, c in bars]


FLAT = (0, 0.5, -0.5, 0)


def both(bars, unit, **kw):
    """The same order on the path and on its mirror image; the mirrored fill price is returned as an offset in the trade's direction."""
    out = []
    for d, b in ((1, bars), (-1, flip(bars))):
        X = ctx(b)
        q = O.order(X, ev(d, kmax=kw.get("kmax", len(b) - 1)), unit, O.half_spread(X))
        if "E" in q:
            q["E"] = round(d * (q["E"] - 3600), 6)
            q["sl"] = round(q["sl"], 6)
        out.append(q)
    assert out[0] == out[1]
    return out[0]


# ---- bias
def _daily(dates, v):
    return pd.Series(np.array(v, float), index=pd.DatetimeIndex(pd.to_datetime(dates, utc=True)))


def _D(x):
    return np.array([pd.Timestamp(x).value // 10**9 // 86400])


def test_daily_sign_uses_only_values_dated_before_the_day():
    s = _daily(["2026-06-01", "2026-06-02", "2026-06-03", "2026-06-04"], [1, 2, 1, 5])
    assert O.daily_sign(s, _D("2026-06-04"), 1, 0)[0] == 1                      # 3 June against 2 June: down, so gold up
    assert O.daily_sign(s, _D("2026-06-05"), 1, 0)[0] == -1
    s2 = s.copy()
    s2.iloc[3] = -9                                                             # the value of the day itself changes nothing
    assert O.daily_sign(s2, _D("2026-06-04"), 1, 0)[0] == 1
    assert O.daily_sign(_daily(["2026-06-01", "2026-06-02"], [3, 3]), _D("2026-06-03"), 1, 0)[0] == 0


@pytest.mark.parametrize("day, last", [("2026-06-04", 2), ("2026-06-05", 3), ("2026-06-08", 4), ("2026-06-09", 5), ("2026-06-07", 4), ("2026-06-06", 4)])
def test_the_real_yield_is_two_business_days_old(day, last):
    """Thursday 4 June reads Tuesday's value; Monday 8 June (and the weekend before it) Thursday's."""
    dates = pd.bdate_range("2026-05-25", "2026-06-12")
    v = np.zeros(len(dates))
    v[dates == pd.Timestamp(f"2026-06-0{last}")] = 1.0                          # only this value rises, only when it is the last one read
    assert O.daily_sign(_daily(dates, v), _D(day), 1, 2)[0] == -1


def test_missing_macro_data_is_missing_not_zero():
    s = _daily(["2026-05-01", "2026-05-04"], [1, 2])
    assert np.isnan(O.daily_sign(s, _D("2026-05-12"), 1, 0)[0])                 # 8 days old
    assert O.daily_sign(s, _D("2026-05-11"), 1, 0)[0] == -1                     # 7 days old
    assert np.isnan(O.daily_sign(s, _D("2026-05-05"), 5, 0)[0]) and np.isnan(O.daily_sign(None, _D("2026-05-05"), 1, 0)[0])


@pytest.mark.parametrize("dxy, real, eur, t1, t4, want", [(-1, -1, 1, 1, 1, 1), (-1, 1, 1, 1, 1, 1), (1, 1, 1, -1, -1, -1), (-1, -1, 1, -1, -1, 0), (-1, -1, 1, 1, -1, 0),
                                                         (0, -1, 1, 1, 1, 0), (None, -1, 1, 1, 1, 0), (-1, -1, 0, 1, 1, 0), (-1, -1, 1, 0, 0, 0)])
def test_the_bias_needs_all_three_signs_and_both_trends(monkeypatch, dxy, real, eur, t1, t4, want):
    X = ctx([FLAT] * 3)
    f = lambda c, k: None if c is None else _daily(pd.bdate_range("2026-05-18", "2026-06-02"), np.arange(12) * c)  # noqa: E731
    monkeypatch.setattr(O.B5, "eur_align", lambda t, e: (np.zeros(len(t)), np.full(len(t), float(eur))))
    monkeypatch.setattr(O.B4, "trends", lambda X: {"1h": np.full(3, float(t1)), "4h": np.full(3, float(t4))})
    assert set(O.bias(X, None, f(dxy, 5), f(real, 1))["d"]) == {want}


def test_the_bias_reads_each_daily_series_at_its_own_lag(monkeypatch):
    """Tuesday 2 June, DXY and EUR/USD disagree, so the real yield decides: Friday's fall is known, Monday's rise is not yet."""
    X = ctx([FLAT] * 3)
    monkeypatch.setattr(O.B5, "eur_align", lambda t, e: (np.zeros(len(t)), np.full(len(t), -1.0)))
    monkeypatch.setattr(O.B4, "trends", lambda X: {"1h": np.ones(3), "4h": np.ones(3)})
    days = pd.bdate_range("2026-05-18", "2026-06-02")
    real = _daily(days, [2.0] * (len(days) - 3) + [1.9, 2.5, 2.6])               # Friday 1.9, Monday 2.5, Tuesday 2.6
    assert set(O.bias(X, None, _daily(days, -np.arange(12.0)), real)["d"]) == {1}


# ---- levels
def _m(lows, closes, highs=None):
    return {"l": np.array(lows, float), "h": np.array(highs if highs is not None else np.array(closes) + 1, float), "c": np.array(closes, float)}


def test_a_level_is_liquidated_once_and_only_while_intact():
    m = _m([5, 3, 2, 5, 1, 0], [6, 5, 5, 6, 2, 1])
    assert O.taken(np.array([4, 4, 4, 4, 4, 4.0]), 1, m) == [1]                 # bars 2, 4 and 5 trade beyond a level already taken
    assert O.taken(np.array([4, 4, 1.5, 1.5, 1.5, 1.5]), 1, m) == [1, 4]        # a new value is a new instance
    assert O.taken(np.array([np.nan, np.nan, np.nan, np.nan, np.nan, 5.0]), 1, m) == []      # the close before was already beyond
    assert O.taken(np.array([5, 5, 5, 5, 5, 5.0]), 1, _m([6, 5, 5, 5, 5, 5], [7] * 6)) == []         # touching is not beyond
    assert O.taken(np.array([-4.0] * 6), -1, {"h": -m["l"], "l": -m["h"], "c": -m["c"]}) == [1]      # the mirror for a high


def _walk(seed=1, start="2026-01-05", end="2026-04-20"):
    df, eur, dx, rl = O.simulate(seed, start=start, end=end)
    return df, eur, dx, rl


@pytest.fixture(scope="module")
def sim():
    df, eur, dx, rl = _walk()
    X = B.build(df)
    return df, eur, dx, rl, X, O.bias(X, eur, dx, rl)["d"]


def test_the_levels_are_the_previous_completed_periods(sim):
    df = sim[0]
    X = sim[4]
    m = B.htf(X.t, X.o, X.h, X.l, X.c, 900)
    lv = O.levels(m)
    td = X.f["tdate"][m["last5"]]
    j = int(np.flatnonzero(td == np.unique(td)[40])[5])
    prev = np.unique(td)[39]
    a = X.f["tdate"] == prev
    assert lv["PDL"][j] == X.l[a].min() and lv["PDH"][j] == X.h[a].max()
    mon = pd.DatetimeIndex(pd.to_datetime(td, unit="D")).month.to_numpy()
    assert np.isnan(lv["PML"][mon <= 2]).all()                                  # January is the first month: no level from it
    mar = pd.DatetimeIndex(pd.to_datetime(X.f["tdate"], unit="D")).month == 3
    assert lv["PMH"][np.flatnonzero(mon == 4)[0]] == X.h[mar].max() and len(df) == len(X.c)


def test_events_have_no_look_ahead(sim):
    df, eur, dx, rl, X, d = sim
    evs, _ = O.events(X, d, 0)
    assert len(evs) > 10
    cut = evs[len(evs) // 2]["i"]
    Y = B.build(df.iloc[: cut + 1 + 96 + B.HOR + 300])
    d2 = O.bias(Y, eur, dx, rl)["d"]
    assert (d2[: cut + 1] == d[: cut + 1]).all()
    key = lambda e: (e["i"], e["d"], e["A0"], tuple(e["levels"]), e["kind"])  # noqa: E731
    assert [key(e) for e in O.events(Y, d2, 0)[0] if e["i"] <= cut] == [key(e) for e in evs if e["i"] <= cut]
    # prices, EUR/USD and daily data after the decision do not reach it
    late = df.copy()
    late.iloc[cut + 1:] = late.iloc[cut + 1:] * 1.05
    t = X.t[cut] + 300
    e2 = eur.copy()
    e2.loc[e2.index >= pd.Timestamp(t, unit="s", tz="UTC") - pd.Timedelta("14min")] = 9.9
    today = pd.Timestamp(t, unit="s", tz="UTC").normalize()
    dx2, rl2 = dx.copy(), rl.copy()
    dx2[dx2.index >= today] = 1.0
    rl2[rl2.index >= today - pd.offsets.BDay(1)] = 99.0
    Z = B.build(late)
    dz = O.bias(Z, e2, dx2, rl2)["d"]
    assert dz[cut] == d[cut]
    assert key([e for e in O.events(Z, dz, 0)[0] if e["i"] == cut][0]) == key(evs[len(evs) // 2])


def test_an_event_is_a_liquidation_against_the_bias(sim):
    X, d = sim[4], sim[5]
    evs, cnt = O.events(X, d, 0)
    for e in evs:
        assert d[e["i"]] == e["d"] and all(n in (O.LOWS if e["d"] == 1 else O.HIGHS) for n in e["levels"])
        assert (X.t[e["i"]] + 300) % 900 == 0 and e["A0"] == X.c[e["i"]] and X.t[e["kmax"]] < e["t0"] + 8 * 3600
        assert e["kmax"] + B.HOR < len(X.c)
    assert {e["d"] for e in evs} == {1, -1} and len({e["i"] for e in evs}) == len(evs)
    assert cnt["against_bias"] == len(evs) + cnt["end_of_data"]


# ---- limit orders
def test_a_limit_needs_the_price_to_trade_through_by_half_the_spread():
    assert both([FLAT, (0, 0, -10.1, -9)], "OV-L10")["state"] == "EXPIRED"       # half the spread is 0.15
    q = both([FLAT, (0, 0, -10.2, -9)], "OV-L10")
    assert q == {"state": "FILLED", "end": 1, "k": 1, "kt0": 2, "E": -10.0, "sl": 13.0}
    assert both([FLAT, (0, 0, -15.2, -9)], "OV-L15")["E"] == -15 and both([FLAT, (0, 0, -19, -9)], "OV-L20")["state"] == "EXPIRED"
    assert both([FLAT, (-12, -11, -13, -12)], "OV-L10")["E"] == -12              # a better open is taken


def test_a_limit_is_cancelled_at_plus_ten_and_by_a_gap_beyond_the_stop():
    assert both([FLAT, (0, 10, 0, 9), (9, 9, -30, -20)], "OV-L10") == {"state": "CANCELLED", "end": 1}
    assert both([FLAT, (0, 10, -12, 0)], "OV-L10") == {"state": "CANCELLED", "end": 1}       # a bar that does both
    assert both([FLAT, (-23, -22, -24, -23)], "OV-L10") == {"state": "GAP", "end": 1}
    assert both([FLAT, (0, 9.9, -10.2, 0)], "OV-L10")["state"] == "FILLED"


def test_the_order_window_is_eight_hours():
    X = ctx([FLAT] * 500)
    e = O.np.searchsorted(X.t, X.t[0] + 300 + O.WINDOW, side="left") - 1
    assert (X.t[e] - X.t[0] - 300) < 8 * 3600 <= X.t[e + 1] - X.t[0] - 300 and e == 96
    bars = [FLAT] * 96 + [(0, 0, -11, -10)]
    assert both(bars, "OV-L10", kmax=96)["state"] == "FILLED" and both(bars, "OV-L10", kmax=95) == {"state": "EXPIRED", "end": 95}


def test_the_stop_is_live_in_the_fill_bar_and_the_target_from_the_next():
    tail = [(-9, 0.5, -9.5, 0)] + [FLAT] * 400                                   # the bar after the fill reaches entry + 10
    out = lambda b, d=1: O.trades(ctx(b if d == 1 else flip(b)), [ev(d)], "OV-L10")[0][0]["T"][10.0]  # noqa: E731
    for d in (1, -1):
        assert out([FLAT, (0, 0, -23.5, -20)] + tail, d)["out"] == "LOSS"
        z = out([FLAT, (0, 0.5, -10.5, -9)] + tail, d)                           # its fill bar was above entry + 10 before the fill
        assert (z["out"], z["j"]) == ("WIN", 2)
        cost = 0.07 + 0.70
        assert z["R"] == pytest.approx((10 - cost) / 13) and z["R0"] == pytest.approx(10 / 13)


def test_both_in_one_bar_is_a_loss_and_no_decision_is_a_timeout():
    z = O.trades(ctx([FLAT, FLAT, (0, 11, -14, 0)] + [FLAT] * 400), [ev()], "BASE")[0][0]["T"][10.0]
    assert z["out"] == "AMBIGUOUS" and z["R0"] == pytest.approx(-1)
    z = O.trades(ctx([FLAT] * 400), [ev()], "BASE")[0][0]
    assert z["T"][10.0]["out"] == "TIMEOUT"
    z["rnd"] = z["rnd_after"] = {10.0: 0.5}
    c = O.cell([z], 10.0, 1)
    assert (c["filled"], c["decided"], c["net_r"]["n"], c["lift"]["n"]) == (1, 0, 1, 0)


# ---- reclaim entry
def test_the_reclaim_entry_and_its_stop():
    down, base = (0, 0, -12, -11), (-11, -10.5, -11.5, -11)
    q = both([FLAT, down, base, (-11, -9, -11, -9.5), (-9, -8, -9.5, -8)], "OV-RC")    # -9.5 is above the previous high, -10.5
    assert q == {"state": "FILLED", "end": 4, "k": 4, "kt0": 4, "E": -9.0, "sl": 5.0}        # 3 to the low + 0.5 = 3.5, at least 5
    q = both([FLAT, down, base, (-11, -5, -11, -5.5), (-5, -4, -5.5, -5)], "OV-RC")
    assert q["E"] == -5 and q["sl"] == 7.5
    assert both([FLAT, (0, 0, -18, -17), (-17, -16.5, -17, -17), (-17, -5, -17, -5.2), (-5, -4, -5, -5)], "OV-RC") == {"state": "NOT_TAKEN", "end": 3}   # 13.5
    assert both([FLAT, down, base, (-11, -9, -11, -9.5), (-13, -12, -14, -13)], "OV-RC") == {"state": "NOT_TAKEN", "end": 3}      # opens beyond the low


def test_the_reclaim_entry_waits_for_the_overshoot_and_the_close():
    assert both([FLAT, (0, 0, -9.9, -9), (-9, -3, -9, -4), (-4, 0, -5, -1)], "OV-RC")["state"] == "EXPIRED"      # never 10 beyond
    assert both([FLAT, (0, 0, -9.9, -9), (-9, -8.5, -9.5, -9), (-9, -3, -9, -4), (-4, 0, -5, -1)], "OV-RC")["state"] == "EXPIRED"       # nor with a close above
    assert both([FLAT, (0, 0, -12, -11), (-11, 1, -11, -0.5), (0, 1, 0, 0)], "OV-RC")["state"] == "EXPIRED"       # traded above, closed at or below
    assert both([FLAT, (0, 10, 0, 9), (9, 9, -20, -19), (-19, 12, -19, 11)], "OV-RC") == {"state": "CANCELLED", "end": 1}
    q = both([(0, 0.5, -11, -10.5), (-10.5, 1, -10.8, 0.8), (1, 1, 0, 1)], "OV-RC")
    assert q["state"] == "FILLED" and q["k"] == 2                               # the first bar may both overshoot and confirm
    bars = [FLAT, (0, 0, -12, -11), (-11, 0.2, -11, 0.1), (0, 1, 0, 0)]
    assert both(bars, "OV-RC", kmax=2) == {"state": "EXPIRED", "end": 2}        # the next open is outside the window


# ---- one position
def test_one_order_or_position_at_a_time():
    X = ctx([FLAT] * 10 + [(0, 0, -11, -10)] + [(-10, -9.5, -10.5, -10)] * 20 + [(-10, 1, -10, 0)] + [FLAT] * 400)
    evs = [ev(i=k, kmax=k + 4 if k > 30 else 95) for k in (0, 5, 10, 20, 31, 34, 40)]       # filled at 10, target at 31
    trs, cnt = O.trades(X, evs, "OV-L10")
    assert [z["i"] for z in trs] == [0] and trs[0]["T"][10.0]["j"] == 31
    assert cnt["SKIPPED"] == 4 and cnt["EXPIRED"] == 2                          # 5, 10, 20 and 34 skipped; 31 and 40 may order again
    assert O.trades(X, [ev(i=0, kmax=4), ev(i=4)], "OV-L10")[1]["SKIPPED"] == 0          # an order that expired in bar 4 is over at its close


# ---- the control
def test_the_control_matches_direction_week_clock_and_volatility(sim):
    X = sim[4]
    P = O.Pool(X, 0)
    ks = np.arange(6000, 14000, 777)
    n = 0
    for k in ks:
        p = P.draw(int(k), 0, 50)
        assert len(p) <= 50 and len(set(p.tolist())) == len(p)
        if not len(p):
            continue
        n += 1
        assert len(p) >= O.MIN_MATCH and (P.week[p] == P.week[k]).all() and (P.terc[p] == P.terc[k]).all()
        assert (X.f["tdate"][p] != X.f["tdate"][k]).all()
        g = np.abs(X.f["nymin"][p] - X.f["nymin"][k])
        assert (np.minimum(g, 1440 - g) <= 120).all()
        assert (P.draw(int(k), 0, 50) == p).all()                               # seeded
    assert n >= 5
    v = X.atr5 / X.s
    q = np.quantile(v[~np.isnan(v)], [1 / 3, 2 / 3])
    want = np.where(v <= q[0], 0, np.where(v <= q[1], 1, 2))
    j = np.arange(3000, 15000)
    assert (P.terc[j] == want[j - 1]).all() and (want[j] != want[j - 1]).sum() > 50 and set(P.terc[j]) == {0, 1, 2}       # the bar before the entry


def test_the_second_control_uses_only_the_seven_days_after_the_trade(sim):
    """Amendment A1: a day before the event helped to make the trend that chose the direction."""
    X = sim[4]
    P = O.Pool(X, 0)
    td, n = X.f["tdate"], 0
    for k in np.arange(6000, 14000, 777):
        p = P.draw(int(k), 0, 50, after=True)
        n += len(p) > 0
        assert ((td[p] > td[k]) & (td[p] <= td[k] + 7)).all() and (P.terc[p] == P.terc[k]).all()
        g = np.abs(X.f["nymin"][p] - X.f["nymin"][k])
        assert (np.minimum(g, 1440 - g) <= 120).all()
    assert n >= 8
    z = {"k": 9000, "d": 1, "sl_s": 13.0}
    p = P.draw(9000, 2, 50, after=True)
    oc = [B.race(X, int(k), int(k), 1, X.o[k], 13 * X.s[k - 1], 10 * X.s[k - 1])[0] for k in p]
    dec = [x for x in oc if x != "TIMEOUT"]
    assert P.rate(z, 2, after=True)[10.0] == pytest.approx(sum(x == "WIN" for x in dec) / len(dec))


def test_few_matches_give_no_control(sim, monkeypatch):
    X = sim[4]
    P = O.Pool(X, 0)
    k = 9000
    key = int(P.week[k] * 10 + P.terc[k])
    P.g[key] = P.g[key][:0]
    r = P.rate({"k": k, "d": 1, "sl_s": 13.0}, 0)
    assert r["n"] == 0 and r[10.0] is None
    z = {"k": k, "day": 1, "sl_s": 13.0, "rnd": r, "rnd_after": {10.0: 0.4}, "T": {10.0: {"out": "WIN", "R": 0.7, "R0": 0.77, "Rs": 0.6, "usd": 1.0}}}
    c = O.cell([z], 10.0, 1)
    assert c["decided"] == 1 and c["with_control"] == 0 and c["lift"]["mean"] is None and c["lift"]["p"] == 1.0
    assert c["with_control_after"] == 1 and c["lift_after"]["mean"] == pytest.approx(0.6) and c["random_rate_after"] == 0.4


def test_the_control_uses_the_trades_stop_and_the_same_race(sim):
    X = sim[4]
    P = O.Pool(X, 0)
    z = {"k": 9000, "d": -1, "sl_s": 6.5}
    p, r = P.draw(9000, 3, 50), P.rate(z, 3)
    if len(p):
        oc = [B.race(X, int(k), int(k), -1, X.o[k], 6.5 * X.s[k - 1], 10 * X.s[k - 1])[0] for k in p]
        d = [x for x in oc if x != "TIMEOUT"]
        assert r[10.0] == pytest.approx(sum(x == "WIN" for x in d) / len(d))


# ---- the map
@pytest.mark.parametrize("bars, want", [
    ([(0, 10, 0, 9)], "WITH"), ([(0, 10, -10, 0)] + [(-1, -0.5, -2, -1)] * 3, "NEVER"), ([(0, 0, -11, -9), (-9, 0, -9, 0)], "OVER_10_15"),
    ([(0, 0, -11, -9), (-9, -8, -16, -9), (-9, 0, -9, 0)], "OVER_15_20"), ([(0, 0, -11, -9), (-9, 0, -20, 0)], "OVER_20"),
    ([(0, 0, -9, -8), (-8, 9, -8, 8)], "QUIET"), ([(0, 0, -11, -9), (-9, -1, -9, -2), (-2, -1, -40, -30)], "NEVER")])
def test_the_map_classes(bars, want):
    pad = [(-1, -0.5, -2, -1)] * 400 if want == "NEVER" else [FLAT] * 400
    for d, b in ((1, [FLAT] + bars + pad), (-1, flip([FLAT] + bars + pad))):
        assert O.classify(ctx(b), 0, d) == want


# ---- statistics and the pass rule
def test_the_bootstrap_resamples_days():
    v = np.repeat([1.0, -1.0, 1.0, 1.0, -1.0, 1.0], 20)
    one, many = O.boot(v, np.repeat(np.arange(6), 20), 1), O.boot(v, np.arange(120), 1)
    assert one["mean"] == many["mean"] and one["ci95"][1] - one["ci95"][0] > 3 * (many["ci95"][1] - many["ci95"][0])
    assert O.boot(v, np.arange(120), 1) == many and O.boot(np.zeros(0), np.zeros(0), 1)["p"] == 1.0
    assert O.boot(np.ones(50), np.arange(50), 1)["p"] == pytest.approx(1 / 10001)


def _res(**kw):
    base = dict(p=0.001, lift=0.05, pa=0.001, la=0.05, lo=0.02, dec=400, l1=0.05, l2=0.05, a1=0.05, a2=0.05, r1=0.1, r2=0.1, w=0.6)
    out = {}
    for c in O.CANDS:
        q = {**base, **kw.get(c.replace("-", "_"), kw.get("all", {}))}
        per = lambda lf, la, r: {"lift": {"mean": lf}, "lift_after": {"mean": la}, "net_r": {"mean": r}}  # noqa: E731
        out[c] = {"+10": {"lift": {"mean": q["lift"], "p": q["p"]}, "lift_after": {"mean": q["la"], "p": q["pa"]}, "net_r": {"mean": 0.1, "ci95": [q["lo"], 0.3]}, "decided": q["dec"], "wilson95": [q["w"], 0.99]},
                  "2020-2023": per(q["l1"], q["a1"], q["r1"]), "2024-2026": per(q["l2"], q["a2"], q["r2"])}
    O.verdicts(out)
    return out


def test_the_pass_rule_needs_every_part():
    assert {r["verdict"] for r in _res().values()} == {"PROMISING ON READ DATA"}
    for bad in (dict(p=0.2), dict(lift=-0.01), dict(lo=-0.001), dict(l1=-0.01), dict(l2=-0.01), dict(r1=-0.1), dict(r2=-0.1),
                dict(pa=0.2), dict(la=-0.01), dict(a1=-0.01), dict(a2=-0.01)):
        assert _res(OV_L10=bad)["OV-L10"]["verdict"] == "FAIL", bad
    assert _res(OV_L10=dict(dec=299))["OV-L10"]["verdict"] == "INSUFFICIENT" and _res(OV_L10=dict(dec=300))["OV-L10"]["verdict"] == "PROMISING ON READ DATA"


def test_holm_over_the_four_candidates_and_ninety_judged_apart():
    r = _res(all=dict(p=0.9), OV_L10=dict(p=0.012), OV_RC=dict(p=0.001, pa=0.02))               # the larger p of the two controls
    assert r["OV-L10"]["holm_p"] == pytest.approx(0.048) and r["OV-L10"]["verdict"] == "PROMISING ON READ DATA"
    assert r["OV-RC"]["holm_p"] == pytest.approx(0.06) and r["OV-RC"]["verdict"] == "FAIL"
    assert not r["OV-L10"]["target_90_met"] and _res(all=dict(w=0.90))["OV-L10"]["target_90_met"]


# ---- the run
def test_the_whole_analysis_on_a_small_walk(sim):
    X, d = sim[4], sim[5]
    r = O.analyse(X, d)
    assert set(r["units"]) == set(O.UNITS) and "verdict" not in r["units"]["BASE"]
    for u in O.UNITS:
        c = r["units"][u]["orders"]
        assert c["events"] == sum(v for k, v in c.items() if k != "events") and c["FILLED"] == r["units"][u]["+10"]["filled"]
    assert sum(r["map"]["event_count"].values()) == r["events"]["used"] and sum(r["map"]["random_share"].values()) == pytest.approx(1)
    assert sum(r["map"]["random_after_share"].values()) == pytest.approx(1)
    assert r["verdict"] == "NO OVERSHOOT EDGE" and json.loads(json.dumps(r)) == r


def test_the_simulation_reads_no_market_data(monkeypatch):
    def no(*a, **k):
        raise AssertionError("network or market data")
    for f in ("_get", "yahoo", "fred", "twelvedata"):
        monkeypatch.setattr(sources, f, no)
    monkeypatch.setattr(O.B3, "load", no)
    df = O.simulate(3, start="2026-02-02", end="2026-02-14")[0]
    assert (df["high"] >= df[["open", "close"]].max(axis=1)).all() and (df["low"] <= df[["open", "close"]].min(axis=1)).all()
    assert not sources.gold_shut(df.index).any() and O.simulate(3, start="2026-02-02", end="2026-02-14")[0].equals(df)


def test_the_study_runs_once_and_only_on_the_registered_code(tmp_path, monkeypatch):
    p = tmp_path / "r.json"
    p.write_text("{}")
    monkeypatch.setattr(O, "study", lambda *a: (_ for _ in ()).throw(AssertionError("ran")))
    assert O.main(["study", "--rd", "x", "--macro", "y", "--out", str(p)]) == 2 and p.read_text() == "{}"
    O.check_reused()
    monkeypatch.setattr(O, "code_hash", lambda rel="x": "0" * 16)
    with pytest.raises(SystemExit):
        O.check_reused()


def test_the_gate_stops_on_missing_macro_data(tmp_path, monkeypatch):
    df, eur, dx, rl = O.simulate(2, start="2026-09-01", end="2026-11-26")
    monkeypatch.setattr(O.B3, "load", lambda rd, st: (df.assign(volume=0.0)[["open", "high", "low", "close"]], {"research": {}}))
    monkeypatch.setattr(O.B5, "load_eur", lambda rd: eur)
    monkeypatch.setattr(sources, "yahoo", lambda *a: pd.DataFrame({"close": dx}))
    monkeypatch.setattr(sources, "fred", lambda *a: rl)
    g = O.gate("rd", str(tmp_path))
    assert g["passed"] and g["coverage"]["dxy"] == 1.0
    assert O.read_series(str(tmp_path / "dxy.csv")).to_numpy() == pytest.approx(dx.to_numpy())
    monkeypatch.setattr(sources, "fred", lambda *a: rl[rl.index < "2026-11-01"])
    assert not O.gate("rd", str(tmp_path))["passed"]
    monkeypatch.setattr(sources, "fred", lambda *a: rl)
    for end, ok in (("2026-11-18 21:40", True), ("2026-11-18 21:35", False)):                    # amendment A2: the file's last bar
        cut = df[df.index <= pd.Timestamp(end, tz="UTC")]
        monkeypatch.setattr(O.B3, "load", lambda rd, st, c=cut: (c.assign(volume=0.0)[["open", "high", "low", "close"]], {"research": {}}))
        assert O.gate("rd", str(tmp_path))["passed"] is ok, end


@pytest.fixture(scope="module")
def ran(sim, tmp_path_factory):
    """Gate and study end to end on a simulated history, through the same files the GitHub run uses."""
    df, eur, dx, rl = sim[:4]
    tmp, mp = tmp_path_factory.mktemp("ov1"), pytest.MonkeyPatch()
    mp.setattr(O.B3, "load", lambda rd, st: (df.assign(volume=0.0)[["open", "high", "low", "close"]], {"research": {}}))
    mp.setattr(O.B5, "load_eur", lambda rd: eur)
    mp.setattr(sources, "yahoo", lambda *a: pd.DataFrame({"close": dx}))
    mp.setattr(sources, "fred", lambda *a: rl)
    try:
        assert O.main(["gate", "--rd", "x", "--macro", str(tmp), "--out", str(tmp / "qpee_ov1_gate.json")]) == 1       # the short history ends early
        assert O.main(["study", "--rd", "x", "--macro", str(tmp), "--out", str(tmp / "qpee_ov1.json")]) == 0
    finally:
        mp.undo()
    ms, res = {"mean": 0.001, "se": 0.002}, json.loads((tmp / "qpee_ov1.json").read_text())
    cal = {"sims": 160, "units": {c: {"lift": ms, "lift_after": ms, "decided_per_sim": 300} for c in O.CANDS}, "map_event": res["map"]["event_share"]}
    (tmp / "qpee_ov1_calibration.json").write_text(json.dumps(cal))
    return tmp, res


def _doc(ran, monkeypatch, edit=lambda r: None):
    res = json.loads(json.dumps(ran[1]))
    edit(res)
    monkeypatch.setattr(Q, "load", lambda n: res if n == "qpee_ov1.json" else json.loads((ran[0] / n).read_text()))
    return Q.doc(), res


def test_the_study_end_to_end_equals_the_analysis(ran, sim):
    r = O.analyse(sim[4], sim[5])
    assert {k: ran[1][k] for k in r} == json.loads(json.dumps(r)) and ran[1]["code_sha256"] == O.code_hash()


def test_the_results_page_says_what_the_file_says(ran, monkeypatch):
    t, res = _doc(ran, monkeypatch)
    assert "None of the four entries met" in t and "The 90% target is not met" in t and "validated" not in t
    for c in O.CANDS:
        a = res["units"][c]["+10"]
        row = next(x for x in t.splitlines() if x.startswith(f"| {c}:"))
        assert f"| {a['decided']} |" in row and f"**{res['units'][c]['verdict']}**" in row and (a["rate"] is None or f"{100 * a['rate']:.1f}%" in row)

    def win(r):
        u = r["units"]["OV-L10"]
        u["verdict"], u["checks"], r["verdict"], r["target_90"] = "PROMISING ON READ DATA", {k: True for k in u["checks"]}, "PROMISING ON READ DATA", "MET"
    t, _ = _doc(ran, monkeypatch, win)
    assert "1 of the four entries met every condition: OV-L10" in t and "promising, not validated" in t and "every condition met" in t and "The 90% target is met" in t


def test_the_trial_log_gets_four_lines_once(ran, monkeypatch, tmp_path):
    _doc(ran, monkeypatch)
    p = tmp_path / "t.jsonl"
    p.write_text('{"registration": "OLD", "unit": "x"}\n')
    assert Q.log_trials(str(p)) == 4 and Q.log_trials(str(p)) == 0
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    assert [r["unit"] for r in rows[1:]] == list(O.CANDS) and {r["registration"] for r in rows[1:]} == {"QPEE-OV1"}
    assert all(r["verdict"] == ran[1]["units"][r["unit"]]["verdict"] and r["decided"] == ran[1]["units"][r["unit"]]["+10"]["decided"] for r in rows[1:])


def test_it_is_research_only_and_follows_the_registration():
    r = O.registration()
    assert r["id"] == "QPEE-OV1" and "seed 20261226" in r["family_and_pass_rule"]["statistics"] and O.SEED == 20261226 and O.BOOT == 10_000
    assert not any("qpee_ov1" in x for x in holdout.ENGINE_SOURCES)
    assert os.path.exists(os.path.join(O.ROOT, "quantum", "research", "qpee_ov1.py"))
