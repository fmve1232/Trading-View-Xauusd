"""audit/tools/entry_accuracy.py (ENTRY-ACC-1): the deviation sign, the two-sided tolerance from the existing LATE rule, the
denominator (an unconfirmed setup is not eligible; a confirmed one always is) and the drift study, on hand-worked data."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import entry_accuracy as E


def _setup(i, d, entry, now_px, t=1_000_000, t_alert=1_000_420):
    sl = entry + 13 if d < 0 else entry - 13
    return {"id": i, "dir": d, "status": "TP2", "conf": {"t": t, "t_alert": t_alert, "now": {"px": now_px, "t_px": t_alert - 60}},
            "plan": {"entry": entry, "sl": sl}}


def test_tolerance_is_the_late_rule_on_both_sides():
    state = {"c1": {"log": [
        _setup(1, -1, 100.0, 98.0),      # SELL, price already $2 lower: moved its way, within 3.90
        _setup(2, -1, 100.0, 95.0),      # SELL, $5 its way: LATE, outside both rules
        _setup(3, -1, 100.0, 104.5),     # SELL, $4.50 against: within the one-sided LATE rule, outside both sides
        _setup(4, 1, 100.0, 103.9),      # BUY, exactly at the tolerance: within
        {"id": 5, "dir": 1, "status": "INVALIDATED"},   # never confirmed: not an eligible signal
    ]}}
    rows = E.c1_rows(state)
    assert [r["id"] for r in rows] == [1, 2, 3, 4]
    assert [r["deviation"] for r in rows] == [2.0, 5.0, -4.5, 3.9]
    assert all(r["tolerance"] == 3.9 for r in rows)
    assert [r["within_both_sides"] for r in rows] == [True, False, False, True]
    assert [r["within_late_rule"] for r in rows] == [True, False, True, True]
    assert rows[0]["latency_sec"] == 420 and rows[0]["grade"] == "PROXY" and rows[0]["read_before_send_sec"] == 60


def test_wilson_interval_matches_the_hand_value():
    assert E.wilson(1, 4) == [0.046, 0.699]
    assert E.wilson(0, 0) == [None, None]


def test_drift_counts_only_active_weekday_bars(tmp_path):
    p = tmp_path / "b.csv"
    p.write_text("datetime,open,high,low,close,volume\n"
                 "2026-11-23 10:00:00+00:00,1,101,100,100,\n"
                 "2026-11-23 10:05:00+00:00,1,106,100,105,\n"
                 "2026-11-23 10:10:00+00:00,1,103,102,102,\n"
                 "2026-11-23 10:15:00+00:00,1,102.1,102,102.05,\n"          # flat after-hours bar: dropped
                 "2026-11-28 10:00:00+00:00,1,101,100,100,\n")              # Saturday: dropped
    d = E.drift(str(p), 3.9)
    assert d["5min"]["n"] == 2 and d["5min"]["share_within_tolerance"] == 0.5     # |105-100| = 5 out, |102-105| = 3 in
    assert d["10min"]["n"] == 1 and d["10min"]["median"] == 2.0


def test_engine_latency_reads_signal_keys(tmp_path):
    n = tmp_path / "n"
    n.mkdir()
    rec = [{"state": "SERVER_ACCEPTED", "t_end": (1_000_000 + 900 + 426) * 1000, "event_keys": ["OPEN:15m:1000000:SELL"]},
           {"state": "SEND_FAILED", "t_end": 0, "event_keys": ["OPEN:15m:1:BUY"]},
           {"state": "SERVER_ACCEPTED", "t_end": 5, "event_keys": ["SWP:1:HI:SWEEP"]}]
    (n / "2026-11-20.jsonl").write_text("\n".join(json.dumps(r) for r in rec) + "\n")
    assert E.engine_latency(str(n)) == [426.0]
    assert E.engine_latency(str(n), ("REPEAT",)) == []
    assert E.delivery_counts(str(n)) == {"SERVER_ACCEPTED": 2, "SEND_FAILED": 1}


def test_a_lost_confirmation_counts_as_a_failure_and_a_missing_alert_time_has_no_latency(tmp_path):
    """ENTRY-ACC-1: lost alerts count as failures. Setup 1 was accepted on retry, setup 2's send failed, setup 3 is not in
    the log; all three were priced within the tolerance."""
    n = tmp_path / "n"
    n.mkdir()
    rec = [{"state": "SEND_FAILED", "t_end": 1, "event_keys": ["CONTENT:confirm_entry:1000420:aa"]},
           {"state": "RETRY_SUCCEEDED", "t_end": 2, "event_keys": ["CONTENT:confirm_entry:1000420:aa"]},
           {"state": "RETRY_FAILED", "t_end": 3, "event_keys": ["CONTENT:confirm_entry:2000420:bb"]},
           {"state": "SERVER_ACCEPTED", "t_end": 4, "event_keys": ["CONTENT:confirm_entry:4000420:cc"]},
           {"state": "SEND_FAILED", "t_end": 5, "event_keys": ["CONTENT:confirm_entry:4000420:cc"]}]   # a later failed copy
    (n / "2026-11-20.jsonl").write_text("\n".join(json.dumps(r) for r in rec) + "\n")
    d = E.c1_delivery(str(n))
    assert d == {1000420: "RETRY_SUCCEEDED", 2000420: "RETRY_FAILED", 4000420: "SERVER_ACCEPTED"}   # accepted wins
    state = {"c1": {"log": [_setup(1, -1, 100.0, 99.0), _setup(2, -1, 100.0, 99.0, 2_000_000, 2_000_420),
                            _setup(3, -1, 100.0, 99.0, 3_000_000, 3_000_420)]}}
    rows = E.c1_rows(state, d)
    assert [r["within_both_sides"] for r in rows] == [True, False, False]
    assert [r["delivery"] for r in rows] == ["RETRY_SUCCEEDED", "RETRY_FAILED", "NOT IN LOG"]
    assert [r["lost"] for r in rows] == [False, True, True]
    assert E.c1_rows(state)[1]["within_both_sides"] is True          # without the log: price only, as before
    bare = {"c1": {"log": [{"id": 9, "dir": 1, "conf": {"t": 5, "now": {"px": 1.0}}, "plan": {"entry": 1.0, "sl": -12.0}}]}}
    assert E.c1_rows(bare)[0]["latency_sec"] is None


def test_a1_bands_and_clusters_by_hand():
    """A1: bands within $1 / $2 / $3.90, and one cluster per idea: setup 2 joins setup 1 (same side, 1 h later, $5 away,
    1 still open); setup 3 is $16 from setup 2 and $21 from setup 1; setup 4 confirms after setup 1 closed; setup 5 is the other side."""
    def row(i, d, entry, dev, tc, done):
        return {"id": i, "dir": d, "entry": entry, "deviation": dev, "within_both_sides": abs(dev) <= 3.9, "lost": False,
                "t_confirm": tc, "t_done": done}
    rows = [row(1, "SELL", 100.0, 0.5, 0, 9000), row(2, "SELL", 105.0, -1.5, 3600, 7200), row(3, "SELL", 121.0, 3.0, 3600, None),
            row(4, "SELL", 101.0, 5.0, 9600, None), row(5, "BUY", 100.0, -0.2, 1800, None)]
    b = E.bands(rows)
    assert (b["within_1usd"]["k"], b["within_2usd"]["k"], b["within_tolerance"]["k"], b["outside_tolerance"]) == (2, 3, 4, 1)
    assert E.clusters(rows) == [[1, 2], [5], [3], [4]]
    lost = dict(rows[0], lost=True, within_both_sides=False)
    assert E.bands([lost])["within_1usd"]["k"] == 0
