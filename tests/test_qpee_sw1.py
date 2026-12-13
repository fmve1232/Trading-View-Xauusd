"""QPEE-SW1 study code (quantum/research/qpee_sw1.py) on synthetic data only (no network, no Dukascopy file): the
registered tests (research/registrations/QPEE-SW1.json outputs.tests) — level and event definitions by hand, the intact
rule, no look-ahead (truncation), the 60 s delay, the limit fill on the correct side, tick-order resolution, the
structural stop clamp, the matched control rule, the sealed-period lock, selection reproducibility — plus the
exclusions, the trading date, swap nights, sizing, the verdict rules and the B37 identity."""
import json

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D

UTC = "UTC"


# ------------------------------------------------------------------------------------------------ synthetic builders
def minute_frame(start: str, end: str, base: float = 1200.0, half: float = 0.25) -> pd.DataFrame:
    """Flat minutes (mid o = c = base, h / l = base +- half, 6 ticks each) from start to end (exclusive), UTC."""
    idx = pd.date_range(start, end, freq="1min", tz=UTC, inclusive="left")
    m = pd.DataFrame(index=idx)
    m["mo"] = m["mc"] = base
    m["mh"], m["ml"] = base + half, base - half
    m["n"] = 6.0
    for p, off in (("b", -0.1), ("a", 0.1)):
        for c in ("h", "l", "c"):
            m[p + c] = m["m" + c] + off
    return m


def set_bar(m: pd.DataFrame, t: str, h: float | None = None, l: float | None = None, c: float | None = None):
    """Shape the 15-minute bar opening at t: its high / low on the bar's 5th minute, its close on the last minute."""
    t0 = pd.Timestamp(t, tz=UTC)
    if h is not None:
        m.loc[t0 + pd.Timedelta(minutes=5), "mh"] = h
    if l is not None:
        m.loc[t0 + pd.Timedelta(minutes=5), "ml"] = l
    if c is not None:
        k = t0 + pd.Timedelta(minutes=14)
        m.loc[k, ["mo", "mc"]] = c
        m.loc[k, "mh"] = max(m.loc[k, "mh"], c)
        m.loc[k, "ml"] = min(m.loc[k, "ml"], c)


def write_ticks(cache: str, t_ms: np.ndarray, bid: np.ndarray, ask: np.ndarray) -> None:
    """Write ticks as Dukascopy hour files (bi5) into a synthetic cache."""
    t_ms = np.asarray(t_ms, np.int64)
    hours = t_ms // 3600000
    for h in np.unique(hours):
        k = hours == h
        ts = pd.Timestamp(int(h) * 3600, unit="s", tz=UTC)
        p = D.path_for(cache, ts)
        import os
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(D.encode(t_ms[k] - int(h) * 3600000, ask[k], bid[k], np.ones(k.sum()), np.ones(k.sum())))
    D.hour_ticks.cache_clear()


def flat_ticks(start: str, end: str, mid: float = 1200.0, spread: float = 0.2, step_s: int = 10):
    t = np.arange(pd.Timestamp(start, tz=UTC).value // 10**6, pd.Timestamp(end, tz=UTC).value // 10**6, step_s * 1000)
    m = np.full(len(t), mid)
    return t, m - spread / 2, m + spread / 2


def market(cache: str, year: int = 2015) -> M.Market:
    D.build_minutes(cache, year)
    return M.load_market(cache, [year])


def ms(t: str) -> int:
    return int(pd.Timestamp(t, tz=UTC).value // 10**6)


# ------------------------------------------------------------------------------------------------ calendar
def test_trading_date_rolls_at_17_new_york_with_dst():
    idx = pd.DatetimeIndex(["2015-05-04 20:59", "2015-05-04 21:00", "2015-01-05 21:59", "2015-01-05 22:00"], tz=UTC)
    d = pd.to_datetime(M.trading_date(idx), unit="D")
    assert [str(x.date()) for x in d] == ["2015-05-04", "2015-05-05", "2015-01-05", "2015-01-06"]


def test_exclusions_daily_break_weekly_open_missing_ticks():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")             # Sunday open (summer: 17:00 NY = 21:00 UTC)
    m = m.drop(m.loc["2015-05-04 10:00":"2015-05-04 10:19"].index)       # a 20-minute feed gap
    b = M.bars15(m)
    ex = dict(zip(b.index, M.exclusion(b)))
    assert ex[pd.Timestamp("2015-05-03 21:00", tz=UTC)] == "daily_break"         # also the weekly open: break wins
    assert ex[pd.Timestamp("2015-05-03 21:45", tz=UTC)] == "daily_break"
    assert ex[pd.Timestamp("2015-05-03 22:00", tz=UTC)] == ""
    assert ex[pd.Timestamp("2015-05-04 21:15", tz=UTC)] == "daily_break"         # every day's 17:00-18:00 New York
    assert ex[pd.Timestamp("2015-05-04 10:30", tz=UTC)] == "missing_ticks"       # 40 of the last 60 minutes
    assert ex[pd.Timestamp("2015-05-04 10:45", tz=UTC)] == "missing_ticks"       # 40 of 60 (10:00-10:59)
    assert ex[pd.Timestamp("2015-05-04 11:00", tz=UTC)] == ""                    # 55 of 60 (10:15-11:14)
    m2 = minute_frame("2015-05-04 01:00", "2015-05-04 03:00")             # data that opens mid-week: first bar
    assert M.exclusion(M.bars15(m2))[0] == "weekly_open"
    w = minute_frame("2015-05-08 18:00", "2015-05-08 22:00")              # Friday 21:00-22:00 UTC = Saturday date
    assert M.bars15(w).index.max() < pd.Timestamp("2015-05-08 21:00", tz=UTC)


# ------------------------------------------------------------------------------------------------ levels and events
def two_days():
    """Day A (Mon 4 May 2015) has its high 1205 in Asia; day B (Tue) sweeps it in New York and later breaks it."""
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-04 02:00", h=1205.0)                            # day A high (Asia)
    set_bar(m, "2015-05-05 13:00", h=1206.0, c=1203.0)                  # day B: wick above, close below PDH
    set_bar(m, "2015-05-05 15:00", h=1207.0, c=1206.5)                  # later: closes above (no second event)
    return m


def test_pdh_sweep_by_hand_and_one_event_per_level():
    b = M.bars15(two_days())
    ev = [e for e in M.detect_events(b) if e["type"] in ("PDH",)]
    assert len(ev) == 1
    e = ev[0]
    assert e["t_bar"] == pd.Timestamp("2015-05-05 13:00", tz=UTC) and e["side"] == 1 and e["level"] == 1205.0
    assert e["high"] == 1206.0 and e["close"] == 1203.0 and not e["excluded"] and e["bar_ms"] == 900000
    assert e["s"] == pytest.approx(1203.0 / 3600.0)
    all_ev = M.detect_events(b)
    assert not [x for x in all_ev if x["t_bar"] == pd.Timestamp("2015-05-05 15:00", tz=UTC)]


def test_close_exactly_at_the_level_is_not_a_sweep():
    m = two_days()
    set_bar(m, "2015-05-05 13:00", h=1206.0, c=1205.0)
    assert not [e for e in M.detect_events(M.bars15(m)) if e["type"] == "PDH" and e["t_bar"].hour == 13]


def test_intact_rule_a_level_closed_beyond_never_sweeps():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-04 02:00", h=1205.0)
    set_bar(m, "2015-05-05 09:00", h=1205.6, c=1205.5)                  # day B closes above PDH first: broken
    for t in pd.date_range("2015-05-05 09:15", "2015-05-05 20:45", freq="15min"):
        set_bar(m, str(t.tz_localize(None)), c=1200.0)
    set_bar(m, "2015-05-05 13:00", h=1206.0, c=1203.0)                  # a later wick through and close below
    ev = [e for e in M.detect_events(M.bars15(m)) if e["type"] == "PDH"]
    assert ev == []


def test_session_levels_and_hierarchy():
    m = minute_frame("2015-05-03 21:00", "2015-05-04 21:00")
    set_bar(m, "2015-05-04 03:00", h=1201.0)                            # Asia high 1201
    set_bar(m, "2015-05-04 08:00", h=1201.6, c=1200.5)                  # London: sweeps ASH (live 07-20)
    set_bar(m, "2015-05-04 09:00", l=1198.0)                            # London low 1198
    set_bar(m, "2015-05-04 10:30", h=1201.8)                            # London high 1201.8
    set_bar(m, "2015-05-04 11:00", l=1197.5, c=1199.0)                  # London: LOL not live yet (12-20)
    set_bar(m, "2015-05-04 12:30", l=1197.4, c=1199.0)                  # New York: sweeps LOL (1197.5)
    ev = M.detect_events(M.bars15(m))
    got = [(str(e["t_bar"].time()), e["type"], e["side"]) for e in ev]
    assert ("08:00:00", "ASH", 1) in got
    assert ("12:30:00", "LOL", -1) in got
    assert not [g for g in got if g[0] == "11:00:00" and g[1] == "LOL"]
    assert not [g for g in got if g[0] == "11:00:00" and g[1] == "ASL"]     # 1197.5 < Asia low but close 1199 inside


def test_equal_highs_and_the_hierarchy_tag():
    m = minute_frame("2015-05-03 21:00", "2015-05-06 21:00")
    set_bar(m, "2015-05-04 02:00", h=1203.0)                            # pivot X (day A, Asia)
    set_bar(m, "2015-05-05 02:00", h=1203.1)                            # pivot Y (day B), within 0.5 s of X
    set_bar(m, "2015-05-06 13:00", h=1203.5, c=1202.0)                  # day C: sweeps PDH (1203.1) and EQH (1203.1)
    ev = [e for e in M.detect_events(M.bars15(m)) if e["t_bar"] == pd.Timestamp("2015-05-06 13:00", tz=UTC)]
    assert len(ev) == 1 and ev[0]["type"] == "PDH" and set(ev[0]["all_types"]) == {"PDH", "EQH"}
    assert ev[0]["level"] == 1203.1
    m2 = minute_frame("2015-05-03 21:00", "2015-05-06 21:00")
    set_bar(m2, "2015-05-04 02:00", h=1203.0)
    set_bar(m2, "2015-05-05 02:00", h=1204.0)                            # 1 dollar apart: not equal highs
    set_bar(m2, "2015-05-06 13:00", h=1203.5, c=1202.0)
    ev2 = M.detect_events(M.bars15(m2))
    assert not [e for e in ev2 if "EQH" in e["all_types"]]


def random_walk_minutes(seed: int = 7, days: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-05-03 21:00", periods=days * 1440, freq="1min", tz=UTC)
    idx = idx[(M.trading_date(idx) + 3) % 7 < 5]
    c = 1200 + np.cumsum(rng.normal(0, 0.15, len(idx)))
    o = np.r_[c[0], c[:-1]]
    m = pd.DataFrame({"mo": o, "mc": c, "mh": np.maximum(o, c) + rng.uniform(0, 0.3, len(c)),
                      "ml": np.minimum(o, c) - rng.uniform(0, 0.3, len(c)), "n": 6.0}, index=idx)
    return m


def test_no_lookahead_event_detection_truncation():
    m = random_walk_minutes()
    b = M.bars15(m)
    full = M.detect_events(b)
    assert len(full) > 5
    for k in (150, 222, 301, 390, len(b) - 1):
        cut = M.bars15(m[m.index < b.index[k] + pd.Timedelta(minutes=15)])
        part = M.detect_events(cut)
        want = [(e["t_bar"], e["side"], e["type"], e["level"], e["excluded"]) for e in full if e["i"] <= k]
        got = [(e["t_bar"], e["side"], e["type"], e["level"], e["excluded"]) for e in part]
        assert got == want


# ------------------------------------------------------------------------------------------------ fills and races
@pytest.fixture()
def flat_market(tmp_path):
    cache = str(tmp_path / "c")
    t, bid, ask = flat_ticks("2015-05-05 12:00", "2015-05-05 16:00")
    write_ticks(cache, t, bid, ask)
    return cache


def event(t_bar="2015-05-05 13:00", side=1, level=1205.0, high=1206.0, low=1199.0, close=1203.0, i=0):
    return {"t_bar": pd.Timestamp(t_bar, tz=UTC), "side": side, "level": level, "high": high, "low": low,
            "close": close, "s": close / 3600.0, "i": i, "bar_ms": 900000, "type": "PDH", "tdate": 0, "hour": 13}


def test_sixty_second_delay_and_executable_side(flat_market):
    mk = market(flat_market)
    ev = event()
    d, trig, t_f, px = M.entry_fill(mk, ev, "R1", "era")
    assert d == -1 and trig == ms("2015-05-05 13:15") and t_f == ms("2015-05-05 13:16") and px == pytest.approx(1199.9)
    _, _, t0, _ = M.entry_fill(mk, ev, "R1", "era", delay=0)
    assert t0 == ms("2015-05-05 13:15")
    _, _, t3, _ = M.entry_fill(mk, ev, "R1", "era", delay=180)
    assert t3 == ms("2015-05-05 13:18")
    d, _, _, px = M.entry_fill(mk, {**ev, "side": -1}, "R1", "era")             # a buy fills at the ask
    assert d == 1 and px == pytest.approx(1200.1)
    _, _, _, pz = M.entry_fill(mk, ev, "R1", "zero")                            # zero cost: at mid
    assert pz == pytest.approx(1200.0)
    _, _, _, pt = M.entry_fill(mk, ev, "R1", "today")                           # today: mid - half of 0.37 x s
    assert pt == pytest.approx(1200.0 - 0.37 / 2 * ev["s"])


def test_r1_never_reads_a_tick_after_its_fill(tmp_path):
    cache = str(tmp_path / "c")
    t, bid, ask = flat_ticks("2015-05-05 12:00", "2015-05-05 16:00")
    write_ticks(cache, t, bid, ask)
    a = M.entry_fill(market(cache), event(), "R1", "era")
    later = t > ms("2015-05-05 13:16")
    bid2, ask2 = bid.copy(), ask.copy()
    bid2[later] += 50
    ask2[later] += 50
    cache2 = str(tmp_path / "c2")
    write_ticks(cache2, t, bid2, ask2)
    assert M.entry_fill(market(cache2), event(), "R1", "era") == a


def test_limit_fills_on_the_correct_side(tmp_path):
    cache = str(tmp_path / "c")
    t, bid, ask = flat_ticks("2015-05-05 12:00", "2015-05-05 16:00", mid=1204.0, spread=0.4)
    k_ask = (t >= ms("2015-05-05 13:20")) & (t < ms("2015-05-05 13:30"))
    ask[k_ask], bid[k_ask] = 1205.1, 1204.7                                 # the ask reaches L, the bid does not
    k_bid = t == ms("2015-05-05 13:40")
    ask[k_bid], bid[k_bid] = 1205.4, 1205.0                                 # the bid reaches L = 1205
    write_ticks(cache, t, bid, ask)
    d, start, t_f, px = M.entry_fill(market(cache), event(), "R2", "era")
    assert d == -1 and start == ms("2015-05-05 13:16") and t_f == ms("2015-05-05 13:40") and px == 1205.0
    cache2 = str(tmp_path / "c2")
    bid[k_bid] = 1204.9                                                    # the bid never reaches L: missed
    write_ticks(cache2, t, bid, ask)
    assert M.entry_fill(market(cache2), event(), "R2", "era") is None


def test_limit_expires_after_sixty_minutes(tmp_path):
    cache = str(tmp_path / "c")
    t, bid, ask = flat_ticks("2015-05-05 12:00", "2015-05-05 16:00", mid=1204.0)
    k = t == ms("2015-05-05 14:17")                                         # 61 minutes after the limit goes live
    bid[k], ask[k] = 1205.2, 1205.4
    write_ticks(cache, t, bid, ask)
    assert M.entry_fill(market(cache), event(), "R2", "era") is None


def test_confirmation_entries_r3_and_c1():
    b = pd.DataFrame({"c": [1203.0, 1201.0, 1198.5, 1206.0, 1200.0]},
                     index=pd.date_range("2015-05-05 13:00", periods=5, freq="15min", tz=UTC))
    calls = []

    class FakeMk:
        b15 = b

    import quantum.research.qpee_sw1 as mod
    orig = mod.first_tick_fill
    mod.first_tick_fill = lambda mk, t_ms, d, mode, s: calls.append((t_ms, d)) or (t_ms, 1.0)
    try:
        ev = event(low=1199.0, high=1206.0, level=1205.0, i=0)
        r3 = M.entry_fill(FakeMk, ev, "R3", "era", b=b)                     # first close below the sweep low: bar 2
        assert r3[0] == -1 and r3[1] == ms("2015-05-05 13:45") and calls[-1] == (ms("2015-05-05 13:46"), -1)
        c1 = M.entry_fill(FakeMk, ev, "C1", "era", b=b)                     # first close back above L: bar 3
        assert c1[0] == 1 and c1[1] == ms("2015-05-05 14:00")
        late = pd.DataFrame({"c": [1203.0, 1203, 1203, 1203, 1203, 1198.0]},
                            index=pd.date_range("2015-05-05 13:00", periods=6, freq="15min", tz=UTC))
        assert M.entry_fill(FakeMk, ev, "R3", "era", b=late) is None          # the 5th bar is too late: missed
    finally:
        mod.first_tick_fill = orig


def race_cache(tmp_path, order: str) -> str:
    cache = str(tmp_path / order)
    t, bid, ask = flat_ticks("2015-05-05 12:00", "2015-05-05 16:00")
    k1, k2 = t == ms("2015-05-05 13:30:20"), t == ms("2015-05-05 13:30:40")
    lo, hi = (k1, k2) if order == "stop_first" else (k2, k1)
    bid[lo], ask[lo] = 1195.0, 1195.2                                       # through the stop 1196: slippage
    bid[hi], ask[hi] = 1210.0, 1210.2                                       # through the target 1205
    write_ticks(cache, t, bid, ask)
    return cache


@pytest.mark.parametrize("order,want", [("stop_first", ("LOSS", "2015-05-05 13:30:20", 1195.0)),
                                        ("target_first", ("WIN", "2015-05-05 13:30:20", 1205.0))])
def test_tick_order_resolves_a_minute_with_stop_and_target(tmp_path, order, want):
    mk = market(race_cache(tmp_path, order))
    t_fill = ms("2015-05-05 13:29")
    out = M.race(mk, 1, t_fill, 1200.1, 1196.0, (1205.0,), "era", 1200 / 3600)[0]
    assert (out[0], out[1], out[2]) == (want[0], ms(want[1]), want[2])
    assert out[3] >= 0 and out[4] >= 0
    if order == "stop_first":
        assert out[4] == pytest.approx(1200.1 - 1195.0) and out[3] == pytest.approx(0.0)
    else:
        assert out[3] == pytest.approx(1210.0 - 1200.1)


def test_race_timeout_and_mfe(flat_market):
    mk = market(flat_market)
    out = M.race(mk, 1, ms("2015-05-05 13:00"), 1200.1, 1190.0, (1220.0,), "era", 1200 / 3600)[0]
    assert out[0] == "TIMEOUT" and out[2] == pytest.approx(1199.9)                # marked at the closing-side close
    assert out[1] == ms("2015-05-05 15:59:59.999")                              # end of the data, not beyond it
    assert out[3] == pytest.approx(0.0) and out[4] == pytest.approx(0.2)


# ------------------------------------------------------------------------------------------------ stops, sizing, swap
def test_structural_stop_clamp_and_not_taken():
    ev = event(high=1206.0, low=1199.0, close=1203.0)
    s = ev["s"]
    sl, ok = M.stop_for(ev, "R1", -1, 1205.0, "struct")                        # 1.17 USD = 3.5 s -> clamped up to 5 s
    assert ok and sl == pytest.approx(1205.0 + 5 * s)
    sl, ok = M.stop_for(ev, "R1", -1, 1196.0, "struct")                        # 10.17 USD = 30.4 s > 30: not taken
    assert not ok
    sl, ok = M.stop_for(ev, "R1", -1, 1201.0, "struct")                        # 5.17 USD = 15.5 s: structural
    assert ok and sl == pytest.approx(1206.0 + 0.5 * s)
    sl, ok = M.stop_for(ev, "C1", 1, 1205.5, "struct")                         # C1: below the bar's low
    assert ok and sl == pytest.approx(1199.0 - 0.5 * s)
    sl, ok = M.stop_for(ev, "R1", -1, 1207.0, "struct")                        # fill already beyond the stop
    assert not ok
    sl, ok = M.stop_for(ev, "R1", -1, 1203.0, "fixed")
    assert ok and sl == pytest.approx(1203.0 + 13 * s)
    sl, ok = M.stop_for(ev, "R1", -1, 1203.0, "struct", s=1.0)                 # fixed-dollar table: $5 minimum
    assert ok and sl == pytest.approx(1208.0)


def test_swap_nights_wednesday_triple_and_weekend():
    mk = None
    tue, thu = ms("2015-05-05 15:00"), ms("2015-05-07 15:00")
    assert M.nights(mk, tue, thu) == 4                                     # Tue 1 + Wed 3
    fri, mon = ms("2015-05-08 15:00"), ms("2015-05-11 15:00")
    assert M.nights(mk, fri, mon) == 1                                     # Friday's rollover only
    assert M.nights(mk, tue, tue + 3600000) == 0


def test_net_r_is_minus_one_at_the_stop_including_cost():
    s = 1200 / 3600
    fill, sl = 1200.0, 1200.0 - 10 * s
    r = M.r_of(None, 1, fill, sl, ("LOSS", ms("2015-05-05 14:00"), sl), ms("2015-05-05 13:00"), s, "today")
    assert -1.0 <= r < -0.97                                               # lots are floored to 0.01
    r0 = M.r_of(None, 1, fill, sl, ("LOSS", ms("2015-05-05 14:00"), sl), ms("2015-05-05 13:00"), s, "zero")
    assert -1.0 <= r0 < -0.97
    w = M.r_of(None, 1, fill, sl, ("WIN", ms("2015-05-05 14:00"), fill + 15 * s), ms("2015-05-05 13:00"), s, "today")
    w0 = M.r_of(None, 1, fill, sl, ("WIN", ms("2015-05-05 14:00"), fill + 15 * s), ms("2015-05-05 13:00"), s, "zero")
    assert 1.4 < w < w0 <= 1.5                                             # commission costs a little of the win


# ------------------------------------------------------------------------------------------------ controls
def test_matched_control_candidates():
    m = minute_frame("2015-05-03 21:00", "2015-05-08 21:00")
    mk = M.Market("unused", m, M.bars15(m))
    n = len(mk.b15)
    terc = np.zeros(n)
    t_ref = ms("2015-05-06 14:00")                                         # Wednesday 14:00 UTC
    tdate = int(M.trading_date(pd.DatetimeIndex([pd.Timestamp(t_ref, unit="ms", tz=UTC)]))[0])
    week = int(mk.b_week[0])
    c = M.control_candidates(mk, terc, t_ref, tdate, week, 0.0)
    ts = pd.to_datetime(c, unit="ms", utc=True)
    assert len(c) and all(abs((x.hour * 60 + x.minute) - 14 * 60) <= 60 for x in ts)
    assert not any(x.day == 6 for x in ts)                                 # never the trade's own trading day
    assert {x.day for x in ts} == {4, 5, 7, 8}
    terc2 = terc.copy()
    terc2[(mk.b_tdate == mk.b_tdate[0])] = 1                               # Monday in another tercile
    c2 = M.control_candidates(mk, terc2, t_ref, tdate, week, 0.0)
    assert not any(pd.Timestamp(x, unit="ms", tz=UTC).day == 4 for x in c2)
    assert M.control_value(mk, c2[:4], -1, 10.0, "today") is None           # fewer than 5 candidates: excluded
    wide = M.control_candidates(mk, terc, t_ref, tdate, week, 0.0, span=120)
    assert len(wide) > len(c)


# ------------------------------------------------------------------------------------------------ the sealed lock
def test_sealed_years_are_locked(tmp_path):
    with pytest.raises(M.SealedError):
        M.run_partition(str(tmp_path / "nothing"), "sealed", None)
    v = tmp_path / "v.json"
    v.write_text(json.dumps({"verdicts": {"R1|15": {"verdict": "FAIL"}, "R2|15": {"verdict": "UNDERPOWERED"}}}))
    with pytest.raises(M.SealedError):
        M.run_partition(str(tmp_path / "nothing"), "sealed", str(v))
    v.write_text(json.dumps({"verdicts": {"R1|15": {"verdict": "FAIL"}, "R3|20": {"verdict": "PASS"}}}))
    assert M._check_unlocked("sealed", str(v)) == {"R3|20"}
    assert M._check_unlocked("validation", None) is None
    with pytest.raises(FileNotFoundError):                                  # unlocked, then it needs the data
        M.run_partition(str(tmp_path / "nothing"), "sealed", str(v))


# ------------------------------------------------------------------------------------------------ selection and verdicts
def dev_frame(seed: int = 3, days: int = 400, per_day: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for entry in M.ENTRIES:
        for k in range(days * per_day):
            day = k // per_day
            f = {"F1": rng.uniform(0, 100), "F2": rng.uniform(0, 5), "F3": rng.uniform(0, 3), "F4": rng.normal(),
                 "F5": int(rng.integers(0, 2)), "F6": int(rng.integers(0, 2)), "F7": int(rng.integers(0, 2))}
            edge = 0.25 if (entry == "R1" and f["F6"] == 1) else 0.0
            for T in M.TPS:
                win = float(rng.random() < 0.45 + edge / 2)
                rows.append({"ev": k, "entry": entry, "T": T, "mode": "today", "delay": M.DELAY, "rule": "struct",
                             "taken": True, "filled": True, "day": day, "win": win,
                             "r": (T / 13.0 if win else -1.0) * 0.95 + edge, "r2": 0.0, "r_sig": 0.0,
                             "ctrl_win": 0.45, "ctrl_r": -0.05, "ctrl_status": "+-60", **f})
    return pd.DataFrame(rows)


def test_selection_is_reproducible_and_follows_the_rules():
    df = dev_frame()
    a = M.select(df)
    b = M.select(df.sample(frac=1.0, random_state=1))                       # row order does not matter
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)
    assert len(a["rules"]) == 120 and len(M.RULES) == 15
    assert a["chosen"]["R1|15"]["rule"] == ["F6", 1]
    for key, ch in a["chosen"].items():
        if ch:
            entry, T = key.split("|")
            st = a["rules"][f"{key}|{ch['rule'][0]}:{ch['rule'][1]}"]
            assert st["n"] >= M.MIN_DEV_TRADES
            assert ch["dev_lower_net_r"] == max(v["net_r"]["ci95"][0] for k, v in a["rules"].items()
                                                if k.startswith(key + "|") and v.get("n", 0) >= M.MIN_DEV_TRADES)


def test_ties_go_to_the_simpler_rule():
    df = dev_frame(days=200)
    df[["F1", "F2", "F3", "F4"]] = 1.0                                     # every rule selects every trade:
    df[["F5", "F6", "F7"]] = 1                                             # 15 identical bounds (the 0 values: none)
    a = M.select(df)
    assert all(v["rule"] == ["none", None] for v in a["chosen"].values())


def test_verdicts_holm_insufficient_underpowered_and_sealed_family():
    df = dev_frame()
    sel = M.select(df)
    v = M.verdicts(df, sel)
    assert v["R1|15"]["verdict"] == "PASS" and v["R2|15"]["verdict"] == "FAIL"
    assert all(x["holm_p"] >= (x.get("lift") or {}).get("p_one_sided", 0) for x in v.values())
    s = M.verdicts(df, sel, sealed=True, passed={"R1|15"})
    assert list(s) == ["R1|15"] and s["R1|15"]["verdict"] == "PASS"            # >= 600 decided
    few = df[df["day"] < 150]                                              # about 225 decided in the F6 = 1 half
    assert M.verdicts(few, sel, sealed=True, passed={"R1|15"})["R1|15"]["verdict"] == "UNDERPOWERED"
    tiny = df[df["day"] < 15]
    assert M.verdicts(tiny, sel)["R1|15"]["verdict"] == "INSUFFICIENT"


def test_b37_identity_adds_up():
    rng = np.random.default_rng(5)
    rows = []
    for k in range(300):
        for entry in ("R1", "R2"):
            taken = entry == "R1" or rng.random() < 0.4
            r = float(rng.normal(0, 1)) if taken else 0.0
            rows.append({"ev": k, "entry": entry, "T": 15.0, "mode": "today", "delay": M.DELAY, "rule": "struct",
                         "taken": taken, "r_sig": r, "day": k // 2})
    out = M.identity(pd.DataFrame(rows), "R2", 15.0)
    assert out["sum_check"] == pytest.approx(0.0, abs=1e-12)
    assert out["price_and_timing_term"] + out["abstention_term"] == pytest.approx(out["per_signal_diff"]["mean"])


def test_ninety_wording_is_fixed():
    tabs = {"cells": {"R1|15|today|60|struct": {"decided": 200, "tp_first": 0.95, "wilson95": [0.91, 0.97],
                                                "control_tp_first": 0.5, "stop_s": {"p50": 6.0}}}}
    assert M.ninety(tabs, None, sealed=False)["wording"] == "90% is not supported by this data"
    assert M.ninety(tabs, None, sealed=True)["wording"] == "90% is supported"
    tabs["cells"]["R1|15|today|60|struct"]["wilson95"] = [0.89, 0.97]
    assert M.ninety(tabs, None, sealed=True)["wording"] == "90% is not supported by this data"


def test_cache_inside_the_repository_is_refused():
    import os
    repo = os.path.abspath(os.path.join(os.path.dirname(M.__file__), "..", ".."))
    with pytest.raises(SystemExit):
        M.main(["integrity", "--cache", os.path.join(repo, "duka"), "--out", "/tmp/x.json"])


# ------------------------------------------------------------------------------------------------ end to end (synthetic)
def test_development_pipeline_end_to_end_on_synthetic_ticks(tmp_path):
    """A week of random-walk ticks through the whole development run: events, four entries, seven cells, races,
    controls, tables, the 5-minute table, the selection file and the 120 trial lines. Checks wiring, not results."""
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(11)
    t = np.arange(ms("2015-05-03 21:00"), ms("2015-05-08 20:00"), 5000)
    t = t + rng.integers(1, 999, len(t))                                    # real ticks carry milliseconds
    mid = 1200 + np.cumsum(rng.normal(0, 0.06, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in range(2010, 2016):
        D.build_minutes(cache, y)
    res = M.run("develop", cache)
    ev = res["tables"]["events"]
    assert ev["events"] > 0 and ev["kept"] + ev["excluded"] == ev["events"]
    cells = res["tables"]["cells"]
    assert {k.split("|")[0] for k in cells} <= set(M.ENTRIES)
    prim = [v for k, v in cells.items() if k.endswith("|today|60|struct")]
    assert prim and all(v["signals"] == v["filled"] + v["missed"] for v in prim)
    assert all(v["taken"] + v["not_taken_stop_over_30s"] == v["filled"] for v in prim)
    assert len(res["selection"]["rules"]) == 120
    assert res["ninety"]["wording"] == "90% is not supported by this data"
    assert res["code_sha256"] == M.code_hash() and len(res["input_sha256"]) == 16
    path = str(tmp_path / "trials.jsonl")
    assert M.trial_lines({**res, "partition": "development"}, path) == 120
    lines = [json.loads(x) for x in open(path)]
    assert all(x["registration"] == "QPEE-SW1" and x["kind"] == "development rule" for x in lines)
    json.dumps(res, default=M._json)                                        # the result file serialises
    ref = tmp_path / "ref.csv"
    ref.write_text("date,close\n2015-05-04,1200\n2015-05-05,1201\n2015-05-06,1199.5\n2015-05-07,1202\n")
    integ = M.integrity(cache, str(ref))                                    # counts only
    assert integ["quotes"][2015]["minutes"] > 0 and integ["quotes"][2017] == "minute file not built"
    assert integ["reference_check"]["days"] >= 3 and "development" in integ["event_counts"]
    g = M.gate(json.loads(json.dumps(integ, default=M._json)))
    assert g["pass"] is False and g["checks"]["coverage"]["ok"] is False     # one synthetic week is not 99% coverage
    json.dumps(integ, default=M._json)


def test_parallel_trade_simulation_gives_identical_rows(tmp_path):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(12)
    t = np.arange(ms("2015-05-03 21:00"), ms("2015-05-08 20:00"), 5000)
    t = t + rng.integers(1, 999, len(t))                                    # real ticks carry milliseconds
    mid = 1200 + np.cumsum(rng.normal(0, 0.06, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    mk = market(cache)
    ev = M.detect_events(mk.b15)
    one = M.trades(mk, ev, (2015, 2015))
    two = M.trades(mk, ev, (2015, 2015), workers=2)
    assert len(one) > 0
    pd.testing.assert_frame_equal(one, two)


def test_data_gate_is_strict():
    res = {"coverage": {"by_year": {str(y): {"cached": 995, "of": 1000} for y in range(2010, 2020)}},
           "dst_check": {"ny_summer": {str(y): 21 for y in range(2010, 2020)},
                         "ny_winter": {str(y): 22 for y in range(2010, 2020)}},
           "reference_check": {"best_lag_days": 0, "median_abs_pct_diff": 0.4}}
    assert M.gate(res)["pass"]
    assert not M.gate({**res, "reference_check": None})["pass"]                     # NOT RUN fails
    assert not M.gate({**res, "dst_check": {"ny_summer": {str(y): 22 for y in range(2010, 2020)},
                                            "ny_winter": {str(y): 22 for y in range(2010, 2020)}}})["pass"]
    one_off = json.loads(json.dumps(res))
    one_off["dst_check"]["ny_summer"]["2012"] = 22                           # 7 of 8 years still pass
    assert M.gate(one_off)["pass"]
    one_off["dst_check"]["ny_summer"]["2013"] = 22                           # 6 of 8 fail
    assert not M.gate(one_off)["pass"]
    bad = json.loads(json.dumps(res))
    bad["coverage"]["by_year"]["2013"]["cached"] = 980
    assert not M.gate(bad)["pass"]
    assert not M.gate({**res, "reference_check": {"best_lag_days": 1, "median_abs_pct_diff": 0.4}})["pass"]
