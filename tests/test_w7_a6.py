"""W7 amendment A6 (research/registrations/B31b-W7.json; audit of 21 Dec 2026): the monitors never record an old event as
new (the rolling window's edge, events evicted by the cap), the sweep record counts only sweeps seen live, the per-trade
diagnostics read settled 5-minute bars only, and the daily report names the range market."""
import json
import os

import pytest

from quantum import breakouts as B
from quantum import notify as N
from quantum import sweeps as W
from quantum import trade_diag as TD
from tests import test_trade_diag as D
from tests.test_sweeps import T0, flat, only_swings, payload, swing15  # noqa: F401  (only_swings is a fixture)

DAY = 86400


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in ("ALERT_BREAKOUTS", "BREAKOUT_TFS", "ALERT_SWEEPS"):
        monkeypatch.delenv(k, raising=False)


def _swept():
    rows = swing15()[:50] + flat(20)
    rows[55] = (4000.0, 4003.8, 3999.9, 4002.0)          # sweeps the 4003.0 swing high
    return rows


def _started(kind):
    """A state whose monitor started before the bars: every event is newer than its start."""
    return {"brk": {"since_sw": T0, "sw": {}} if kind == "sw" else {"since": T0, "events": {}, "since_tf": {"15m": T0}}}


@pytest.mark.parametrize("age, recorded", [(B.RECORD_MAX_AGE_SEC, True), (B.RECORD_MAX_AGE_SEC + 1, False)])
def test_a_sweep_first_seen_more_than_five_days_after_its_close_is_not_recorded(only_swings, age, recorded):  # noqa: F811
    st, close = _started("sw"), T0 + 56 * 900
    assert W.scan(st, {"15m": payload(_swept()[:56], "15m", 900)}, close + age) == []
    assert (list(st["brk"]["sw"]) == [f"SWP:{T0 + 55 * 900}:HI"]) is recorded and (st["brk"]["sw"] == {}) is not recorded


def test_a_sweep_already_recorded_is_followed_however_old(only_swings):  # noqa: F811
    st, rows, eid = _started("sw"), _swept(), f"SWP:{T0 + 55 * 900}:HI"
    W.scan(st, {"15m": payload(rows[:56], "15m", 900)}, T0 + 56 * 900 + 60)
    assert st["brk"]["sw"][eid]["phone"] == {"SWEEP": "DUE"}
    rows[57] = (4001.0, 4002.0, 3991.5, 3992.5)
    W.scan(st, {"15m": payload(rows, "15m", 900)}, T0 + 6 * DAY)
    assert "MOVE10" in st["brk"]["sw"][eid]["stages"] and st["brk"]["sw"][eid]["phone"]["SWEEP"] == "DUE"


def _broken():
    rows = swing15()[:50] + flat(20)
    rows[55:] = [(4000.0, 4006.0, 3999.9, 4005.0)] + flat(14, 4005.0)       # closes above the 4003.0 swing high and stays
    return rows


@pytest.mark.parametrize("age, recorded", [(B.RECORD_MAX_AGE_SEC, True), (B.RECORD_MAX_AGE_SEC + 1, False)])
def test_a_breakout_first_seen_more_than_five_days_after_its_close_is_not_recorded(only_swings, age, recorded):  # noqa: F811
    st, close = _started("brk"), T0 + 56 * 900
    B.scan(st, {"15m": payload(_broken()[:56], "15m", 900)}, close + age, 650.0)
    assert (f"BRK:M15:{T0 + 55 * 900}:UP" in st["brk"]["events"]) is recorded


def test_an_evicted_breakout_is_not_created_again_and_a_kept_one_keeps_its_phone_status(only_swings):  # noqa: F811
    st, rows, eid = _started("brk"), _broken(), f"BRK:M15:{T0 + 55 * 900}:UP"
    p = {"15m": payload(rows, "15m", 900)}
    B.scan(st, {"15m": payload(rows[:56], "15m", 900)}, T0 + 56 * 900 + 60, 650.0)
    first = next(iter(st["brk"]["events"][eid]["stages"]))
    st["brk"]["events"][eid]["phone"][first] = "SENT"
    B.scan(st, p, T0 + 8 * DAY, 650.0)
    assert st["brk"]["events"][eid]["phone"][first] == "SENT"              # still kept: followed, its status stays
    del st["brk"]["events"][eid]                                            # the 300-event cap evicted it
    B.scan(st, p, T0 + 8 * DAY, 650.0)
    assert st["brk"]["events"] == {}


def test_a_window_whose_first_bars_were_cut_creates_no_old_record(only_swings):  # noqa: F811
    """The high at bar 40 is swept at bar 55 and again at bar 62. Seen in full, bar 62 is no sweep (each level counts
    once). A window that starts after bar 55 forgets that and finds a new sweep there: A6 does not record it."""
    rows = swing15() + flat(40)
    rows[55] = (4000.0, 4003.8, 3999.9, 4002.0)
    rows[62] = (4000.0, 4004.5, 3999.9, 4002.0)
    rows[62 + 3:] = flat(len(rows) - 65)
    whole = {e["id"] for e in W.detect(B._bars(payload(rows, "15m", 900)), {})}
    cut = payload(rows[56:], "15m", 900, T0 + 56 * 900)
    rows2 = flat(6) + [(4000.0, 4004.5, 3999.5, 4000.0)] + flat(6) + [(4000.0, 4005.0, 3999.9, 4002.0)] + flat(20)
    late = payload(rows2, "15m", 900, T0 + 56 * 900)
    assert f"SWP:{T0 + 55 * 900}:HI" in whole and W.detect(B._bars(late), {})
    for p in (cut, late):
        st = _started("sw")
        W.scan(st, {"15m": p}, T0 + 20 * DAY)
        assert st["brk"]["sw"] == {}


def test_the_sweep_record_counts_only_sweeps_seen_live():
    rec = lambda phone, win: {"ref_tf": "15m", "phone": phone, "res": {"10": ["TP" if win else "SL", 0], "15": None, "20": None}}  # noqa: E731
    recs = {"a": rec({"SWEEP": "SENT", "MOVE10": "LATE"}, True), "b": rec({"SWEEP": "SEND_FAILED"}, False),
            "c": rec({"SWEEP": "SITE"}, True), "phantom": rec({"SWEEP": "LATE", "FAILED": "LATE"}, False)}
    r = W.record(recs)
    assert r["ALL"]["sweeps"] == r["15m"]["sweeps"] == 3 and (r["ALL"]["10"]["target_first"], r["ALL"]["10"]["decided"]) == (2, 3)
    assert W.record({"x": {**rec({}, True), "a5": True}, "y": {**rec({"SWEEP": "LATE"}, True), "a5": True}})["A5"]["sweeps"] == 1


def test_the_diagnostics_wait_until_the_last_bar_read_has_settled(tmp_path):
    """TP2 trade in the 15m bar 10:30-10:45: the record needs the 5-minute bar that closes at 10:45 (E0 + 30 min), and
    reads it only 15 minutes after that close."""
    d = D._store(tmp_path, D.ALL_TARGETS_PATH, [D._trade(**D.TP2_TRADE)])
    close = D.E0 + 30 * 60
    assert TD.SETTLE_SEC == 900 and int(TD.bars5(d)["t"][5]) + 300 == close
    assert TD.append(d, t_now=close + 1)["appended"] == 0
    assert TD.append(d, t_now=close + 899)["appended"] == 0
    assert TD.append(d, t_now=close + 900)["appended"] == 1


def test_the_daily_report_names_the_range_market():
    st = {}
    pay = lambda lb, log, gs=None: {"meta": {"last_bar_open": lb}, "dashboard": {"gate_sides": gs, "decision_log": log}}  # noqa: E731
    N.gate_tally(st, pay("2026-12-18T14:00:00+00:00", "RANGE 65/130 [no dir. edge]"), "15m")
    N.gate_tally(st, pay("2026-12-18T14:15:00+00:00", "something else"), "15m")
    N.gate_tally(st, pay("2026-12-18T14:30:00+00:00", "RANGE 65/130 [no dir. edge]", {"long": ["Trend"], "short": [], "logged": "long"}), "15m")
    g = st["gates"]["2026-12-18"]["15m"]
    assert g["long"] == {"Range": 1, "?": 1, "Trend": 1} and g["short"] == {"Range": 1, "?": 1, "all passed": 1}
    line = N.engine_line(st, "2026-12-18", ["15m"], None)
    assert "range market, no directional edge 33%" in line and "reason unclear 33%" in line


def test_the_amendment_fixes_what_the_code_runs():
    reg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "research", "registrations", "B31b-W7.json")))
    a6 = [a for a in reg["amendments"] if a["id"] == "A6"][0]
    assert "at most 5 days (432000 s)" in a6["rule_1_age"] and B.RECORD_MAX_AGE_SEC == 432000 and B.FRESH_SEC == 1200
    assert "SWEEP stage is LATE is left out" in a6["rule_2_live_record"]
