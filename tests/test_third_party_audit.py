"""The third-party audit tool (audit/tools/third_party_audit.py) must fail when something is wrong: a phone message with a
wrong side, ladder or clock, and a past value or marker that changed. Synthetic inputs only."""
import importlib.util
import json
import os

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
spec = importlib.util.spec_from_file_location("tpa", os.path.join(ROOT, "audit", "tools", "third_party_audit.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

CONFIRMED = ("🔴 GOLD M15 CONFIRMED\nDirection: SELL\nLevel: 3616.77 (New York low so far)\nPrice: 3615.65\nStatus: Displacement, retest pending\n"
             "Action: Wait\nEntry: Not validated\n+$10 / +$15 / +$20 at: 3605.65 / 3600.65 / 3595.65\nTime: 20:15 MT5 / 23:15 PKT")
SWEEP = ("🟢 GOLD SWEEP · sell-side liquidity\nSwept: 3613.85 M30 equal lows (+5 more)\nWick: 3612.72 · Close: 3614.95 (back above)\nReversal side: BUY\n"
         "+$10 / +$15 / +$20 at: 3624.95 / 3629.95 / 3634.95\nInvalid if price trades below 3612.72\nEntry: Not validated\nTime: 22:15 MT5 / 01:15 PKT")


def _messages(tmp_path, *texts):
    d = tmp_path / "notifications"
    d.mkdir(exist_ok=True)
    (d / "2026-12-21.jsonl").write_text("".join(json.dumps({"stream": "breakouts", "attempt": 1, "text": x, "t": 1797878700}) + "\n" for x in texts))
    return A.main(["messages", "--ledger", str(tmp_path)])


def test_right_messages_pass(tmp_path):
    assert _messages(tmp_path, CONFIRMED, SWEEP) == 0


@pytest.mark.parametrize("a, b", [("🔴", "🟢"), ("Price: 3615.65", "Price: 3617.65"), ("3600.65 /", "3601.65 /"), ("23:15 PKT", "22:15 PKT")])
def test_a_wrong_breakout_message_fails(tmp_path, a, b):
    assert _messages(tmp_path, CONFIRMED.replace(a, b)) == 1


@pytest.mark.parametrize("a, b", [("sell-side", "buy-side"), ("Wick: 3612.72", "Wick: 3614.72"), ("Close: 3614.95", "Close: 3613.05"),
                                  ("trades below", "trades above"), ("Reversal side: BUY", "Reversal side: SELL")])
def test_a_wrong_sweep_message_fails(tmp_path, a, b):
    assert _messages(tmp_path, SWEEP.replace(a, b)) == 1


def _payload(d, n, bull=None, markers=(), first="2026-01-01"):
    d.mkdir(exist_ok=True)
    p = {"meta": {"first_bar": first}, "chart": {"t": [900 * k for k in range(n)], "bull": bull or [float(k) for k in range(n)]}, "markers": list(markers)}
    for tf in ("5m", "15m", "30m", "1h", "4h"):
        (d / f"{tf}.json").write_text(json.dumps(p))
    return str(d)


def test_a_past_value_or_marker_that_changed_fails(tmp_path):
    m = {"t": 1800, "type": "SWEEP", "dir": 1, "px": 1.0}
    then = _payload(tmp_path / "then", 10, markers=[m])
    run = lambda now: A.main(["sequence", "--payloads", now, "--earlier", then])  # noqa: E731
    assert run(_payload(tmp_path / "same", 12, markers=[m])) == 0
    assert run(_payload(tmp_path / "value", 12, bull=[0.0, 1.0, 9.0] + [float(k) for k in range(3, 12)], markers=[m])) == 1
    assert run(_payload(tmp_path / "gone", 12)) == 1
    assert run(_payload(tmp_path / "back", 12, markers=[m, {**m, "t": 2700}])) == 1
    assert run(_payload(tmp_path / "later", 12, markers=[m, {**m, "t": 9900}])) == 0         # a marker after that time is new, not backdated


def test_the_reopen_repair_and_the_indicators_by_hand():
    ix = pd.DatetimeIndex(["2026-12-17 21:55", "2026-12-17 23:00", "2026-12-17 23:05"], tz="UTC")       # 17:00-18:00 New York shut
    d = pd.DataFrame({"open": [10.0, 20.0, 12.0], "high": [11.0, 20.0, 13.0], "low": [9.0, 11.5, 11.0], "close": [10.5, 12.0, 12.5]}, index=ix)
    r = A.reopen_repaired(d, 300, None)
    assert list(r.iloc[1]) == [12.0, 12.0, 11.5, 12.0] and list(r.iloc[2]) == [12.0, 13.0, 11.0, 12.5]
    assert np.allclose(A.ema(np.array([1.0, 2.0, 3.0, 4.0]), 3)[2:], [2.0, 3.0]) and np.allclose(A.rma(np.array([np.nan, 1.0, 2.0, 3.0]), 2)[2:], [1.5, 2.25])
