"""B31b-W7 amendment A5 (operator 2026-12-20): the previous month's, the current day's and the session-in-progress highs
and lows in the live breakout and sweep monitors. Checks: complete months only, the New York 17:00 month rollover, the
current-day rule equals QPEE-NR1's on 15m bars (an independent copy of its loop), the session-so-far levels live only
in their session and only up to 1h bars, no look-ahead (a prefix gives the same levels), and that the added levels
never change an event of the original levels (reference, primary, stages, shadow entries; random paths)."""
import random
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from quantum import breakouts as B
from quantum import sessions, sweeps

BAR = 900


def _ts(s: str) -> int:
    return int(pd.Timestamp(s, tz="UTC").timestamp())


def _path(seed: int, start: str = "2026-11-09 00:00", days: int = 14, sec: int = BAR):
    """A random walk on `sec` bars, Monday to Friday, with fat tails and sharp wicks (the fast-lane parity generator)."""
    rng = random.Random(seed)
    t0 = _ts(start)
    t, o, h, l, c = [], [], [], [], []
    px = 4000.0
    k_sec = sec / BAR
    for k in range(int(days * 86400 / sec)):
        tt = t0 + k * sec
        if datetime.fromtimestamp(tt, timezone.utc).weekday() >= 5:
            continue
        oo = px
        cc = round(oo + rng.gauss(0, 2.2 * k_sec ** 0.5) + (rng.choice((-1, 1)) * rng.uniform(4, 9) if rng.random() < 0.04 else 0), 2)
        hh = round(max(oo, cc) + abs(rng.gauss(0, 1.4)) + (rng.uniform(2, 8) if rng.random() < 0.12 else 0), 2)
        ll = round(min(oo, cc) - abs(rng.gauss(0, 1.4)) - (rng.uniform(2, 8) if rng.random() < 0.12 else 0), 2)
        t.append(tt); o.append(oo); h.append(hh); l.append(ll); c.append(cc)
        px = cc
    return np.array(t, np.int64), *(np.array(x, float) for x in (o, h, l, c))


def _cal(t):
    return sessions.calendar(pd.DatetimeIndex(pd.to_datetime(t, unit="s", utc=True)))


# ---------------- previous month ----------------
def test_month_levels_keep_complete_months_only_and_roll_at_new_york_17():
    t = np.arange(_ts("2026-10-15 00:00"), _ts("2026-12-10 00:00"), 3600, dtype=np.int64)
    h = np.full(len(t), 4000.0)
    l = np.full(len(t), 3990.0)
    nov = (t >= _ts("2026-11-02 00:00")) & (t < _ts("2026-11-30 21:00"))
    h[nov], l[nov] = 4100.0, 3900.0
    h[t == _ts("2026-11-10 13:00")] = 4150.0                     # November's high
    l[t == _ts("2026-11-20 13:00")] = 3850.0                     # November's low
    h[t == _ts("2026-11-30 22:00")] = 9999.0                     # 17:00 New York on 30 Nov: trading date 1 Dec
    l[t == _ts("2026-10-15 00:00")] = 1.0                        # October is the first, partial month
    m = B.month_levels({"t": t, "h": h, "l": l})
    assert set(m) == {202611}                                    # October partial, December not ended
    assert m[202611] == (4150.0, 3850.0)


def test_month_levels_need_bars_and_prefer_the_1h_payload():
    assert B.month_levels(None) == {} and B.month_levels({"t": np.array([], np.int64), "h": [], "l": []}) == {}
    p = {"1h": {"meta": {}, "chart": {"t": [1, 2], "o": [1, 1], "h": [1, 1], "l": [1, 1], "c": [1, 1]}},
         "4h": {"meta": {}, "chart": {"t": [3], "o": [1], "h": [1], "l": [1], "c": [1]}}}
    assert list(B.month_source(p)["t"]) == [1, 2]
    assert list(B.month_source({"4h": p["4h"]})["t"]) == [3]
    assert B.month_source({}) is None


def test_previous_month_high_breakout_is_an_a5_event_and_absent_without_months():
    t, o, h, l, c = _path(5, "2026-12-01 00:00", 5)
    top = float(np.max(h[:200]))
    k = 260
    o[k], h[k], l[k], c[k] = c[k - 1], top + 30.0, c[k - 1] - 0.5, top + 25.0
    c[k - 1] = min(c[k - 1], top - 1.0)
    months = {202611: (top + 20.0, 3000.0)}
    evs, _ = B.detect(t, o, h, l, c, BAR, months=months)
    ev = [e for e in evs if e["i"] == k and e["dir"] == 1]
    assert ev and any(x["kind"] == "PMH" and x["price"] == round(top + 20.0, 2) for x in ev[0]["levels"])
    evs0, _ = B.detect(t, o, h, l, c, BAR)
    assert not any(x["kind"] == "PMH" for e in evs0 for x in e["levels"])


# ---------------- the day so far = QPEE-NR1's rule on 15m bars ----------------
def _nr1_cd(t, h, l, day):
    """QPEE-NR1's current-day loop (quantum/research/qpee_nr1.py), copied independently: at bar i the day's extreme is
    a level when 16 bars of the day have closed and the bar that set it is at least 4 bars earlier."""
    n = len(t)
    hi, lo = np.full(n, np.nan), np.full(n, np.nan)
    cd_h = cd_l = None
    bars = 0
    for i in range(n):
        if i == 0 or day[i] != day[i - 1]:
            cd_h = cd_l = None
            bars = 0
            first_partial = i == 0
        if bars >= 16 and not first_partial:
            if cd_h is not None and i - cd_h[1] >= 4:
                hi[i] = cd_h[0]
            if cd_l is not None and i - cd_l[1] >= 4:
                lo[i] = cd_l[0]
        if cd_h is None or h[i] > cd_h[0]:
            cd_h = (h[i], i)
        if cd_l is None or l[i] < cd_l[0]:
            cd_l = (l[i], i)
        bars += 1
    return hi, lo


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_current_day_levels_equal_nr1_rule_on_15m_bars(seed):
    t, o, h, l, c = _path(seed)
    cal = _cal(t)
    p = B.a5_pools(t, h, l, cal, BAR, None)
    ref_h, ref_l = _nr1_cd(t, h, l, np.asarray(cal["trading_date"].to_numpy()))
    assert np.array_equal(p["CDH"], ref_h, equal_nan=True) and np.array_equal(p["CDL"], ref_l, equal_nan=True)
    assert np.isfinite(p["CDH"]).sum() > 500                     # the rule is exercised


def test_a_tied_extreme_is_dated_by_the_first_bar_that_reached_it():
    t = np.arange(_ts("2026-11-10 08:00"), _ts("2026-11-10 13:00"), BAR, dtype=np.int64)   # London, one trading day
    t = np.concatenate([[_ts("2026-11-09 23:00")], t])          # a bar before: the day's first run is complete
    h = np.full(len(t), 4000.0)
    l = np.full(len(t), 3990.0)
    j1 = 3                                                       # 08:30: the session high 4010
    h[j1] = h[j1 + 3] = 4010.0                                   # reached again at 09:15
    p = B.a5_pools(t, h, l, _cal(t), BAR, None)
    assert p["LXH"][j1 + 4] == 4010.0                            # 09:30 = 1 h after the FIRST bar reaching it
    assert not np.isfinite(p["LXH"][j1 + 3])


def test_session_so_far_lives_only_in_its_session_and_not_on_4h():
    t, o, h, l, c = _path(4)
    cal = _cal(t)
    p = B.a5_pools(t, h, l, cal, BAR, None)
    for nm, col in B.SESS_SO_FAR:
        inside = cal[col].to_numpy(bool)
        for k in (nm + "H", nm + "L"):
            assert np.isfinite(p[k]).sum() > 50
            assert not np.isfinite(p[k][~inside]).any()          # never outside the session in progress
    p4 = B.a5_pools(t, h, l, cal, 14400, None)
    assert all(not np.isfinite(p4[nm + s]).any() for nm, _ in B.SESS_SO_FAR for s in "HL")


def test_session_so_far_is_the_extreme_set_at_least_one_hour_earlier():
    t, o, h, l, c = _path(6)
    cal = _cal(t)
    p = B.a5_pools(t, h, l, cal, BAR, None)
    lon = cal["in_london"].to_numpy(bool)
    day = np.asarray(cal["trading_date"].to_numpy())
    checked = 0
    for i in range(1, len(t)):
        if not np.isfinite(p["LXH"][i]):
            continue
        j0 = i
        while j0 - 1 >= 0 and lon[j0 - 1] and day[j0 - 1] == day[i]:
            j0 -= 1
        run = h[j0:i]
        j = j0 + int(np.argmax(run))
        assert p["LXH"][i] == run.max() and t[i] - t[j] >= 3600
        checked += 1
    assert checked > 50


def test_no_look_ahead_a_prefix_gives_the_same_levels():
    t, o, h, l, c = _path(7)
    full = B.a5_pools(t, h, l, _cal(t), BAR, None)
    for cut in (300, 517, 801):
        part = B.a5_pools(t[:cut], h[:cut], l[:cut], _cal(t[:cut]), BAR, None)
        for k in full:
            assert np.array_equal(full[k][:cut], part[k], equal_nan=True), k


def test_a_run_that_starts_at_the_first_bar_gives_no_level():
    t, o, h, l, c = _path(8, "2026-11-10 09:00", 1)             # starts inside London and inside a trading day
    p = B.a5_pools(t, h, l, _cal(t), BAR, None)
    day = np.asarray(_cal(t)["trading_date"].to_numpy())
    first_day = day == day[0]
    assert not np.isfinite(p["CDH"][first_day]).any() and not np.isfinite(p["LXH"][first_day]).any()


# ---------------- the original events never change ----------------
def test_a5_ranks_below_every_original_level():
    orig = {k[:2] for s in B.STATIC for k in B.STATIC[s] if k not in B.A5} | {"EQ", "RG", "SW"}
    assert max(B.RANK[k[:2]] for k in B.A5) < min(B.RANK[k] for k in orig)
    assert all(k in B.NAMES for k in B.A5)


@pytest.mark.parametrize("seed,sec", [(1, 900), (2, 900), (3, 1800), (4, 3600)])
def test_original_events_identical_with_and_without_a5(monkeypatch, seed, sec):
    t, o, h, l, c = _path(seed, days=28 if sec > 900 else 14, sec=sec)
    months = {202610: (4010.0, 3990.0)}
    new, ctx_n = B.detect(t, o, h, l, c, sec, months=months)
    nan = lambda *a, **k: {x: np.full(len(a[0]), np.nan) for x in B.A5}   # noqa: E731
    monkeypatch.setattr(B, "a5_pools", nan)
    old, ctx_o = B.detect(t, o, h, l, c, sec, months=months)
    monkeypatch.undo()
    by = {(e["i"], e["dir"]): e for e in new}
    assert len(new) > len(old) > 20
    for e in old:
        n = by[(e["i"], e["dir"])]
        assert not n["a5"]
        for f in ("ref", "ref_kind", "primary", "beyond", "disp", "gap", "close"):
            assert n[f] == e[f], f
        assert [x for x in n["levels"] if x["kind"] not in B.A5] == e["levels"]
        st_n, st_o = B.follow(n, o, h, l, c), B.follow(e, o, h, l, c)
        assert st_n == st_o
        if e["i"] < 20:                                          # ATR14 not yet defined: no shadow entry is computed live
            continue
        assert B.shadow_entries(n, st_n, o, h, l, c, ctx_n, 650.0) == B.shadow_entries(e, st_o, o, h, l, c, ctx_o, 650.0)
    added = [e for e in new if (e["i"], e["dir"]) not in {(x["i"], x["dir"]) for x in old}]
    assert added and all(e["a5"] and all(x["kind"] in B.A5 for x in e["levels"]) for e in added)


def test_sweeps_keep_original_references_and_split_the_record(monkeypatch):
    t, o, h, l, c = _path(9)
    b15 = {"t": t, "o": o, "h": h, "l": l, "c": c}
    new = sweeps.detect(b15, {})
    monkeypatch.setattr(B, "a5_pools", lambda *a, **k: {x: np.full(len(a[0]), np.nan) for x in B.A5})
    old = sweeps.detect(b15, {})
    monkeypatch.undo()
    by = {e["id"]: e for e in new}
    assert len(new) > len(old) > 10
    for e in old:
        n = by[e["id"]]
        assert not n["a5"] and all(n[f] == e[f] for f in ("ref", "ref_kind", "ref_tf", "wick", "close", "dir"))
    a5 = [e for e in new if e["a5"]]
    assert a5 and all(x["kind"] in B.A5 for e in a5 for x in e["levels"])
    recs = {e["id"]: {**e, "res": {"10": ["TP", 1], "15": ["SL", 1], "20": ["SL", 1]}} for e in new}
    for e in a5:
        recs[e["id"]]["a5"] = True
    for e in old:
        recs[e["id"]].pop("a5", None)                            # stored records of original levels carry no a5 key
    r = sweeps.record(recs)
    assert r["ALL"]["sweeps"] == len(old) and r["A5"]["sweeps"] == len(a5)
    assert sum(r[tf]["sweeps"] for tf in sweeps.LEVEL_TFS) == len(old)
