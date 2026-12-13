"""audit/tools/broker_replay.py on synthetic MT5 M1 exports only: the server offset, the ask from the bar's spread, stop
first on a same-minute tie, the TP1 half then breakeven, the operator's +$10 race, and aggregates-only output."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import broker_replay as B  # noqa: E402


def write_m1(path, start_srv: str, mids: list, spread_pts: int = 20, rng: float = 0.5):
    t = pd.date_range(start_srv, periods=len(mids), freq="1min")
    rows = ["<DATE>,<TIME>,<OPEN>,<HIGH>,<LOW>,<CLOSE>,<TICKVOL>,<VOL>,<SPREAD>"]
    for ts, p in zip(t, mids):
        rows.append(f"{ts:%Y.%m.%d},{ts:%H:%M:%S},{p:.2f},{p + rng:.2f},{p - rng:.2f},{p:.2f},100,0,{spread_pts}")
    open(path, "w").write("\r\n".join(rows) + "\r\n")


def test_offset_and_ask(tmp_path):
    p = str(tmp_path / "m1.csv")
    write_m1(p, "2026-09-15 13:00", [4000.0] * 5)
    m = B.load_m1(p, 3.0)
    assert str(m.index[0]) == "2026-09-15 10:00:00+00:00"            # server UTC+3
    assert m["ask_o"].iat[0] == 4000.20 and m["ask_h"].iat[0] == 4000.70


def test_plan_tp1_then_breakeven_and_tie_is_stop(tmp_path):
    p = str(tmp_path / "m1.csv")
    mids = [4000.0, 4004.0, 4011.0, 4003.0, 3999.0, 3990.0]        # up through TP1 4010, back down through the entry
    write_m1(p, "2026-09-15 13:00", mids)
    A = B.arrays(B.load_m1(p, 3.0))
    why, legs, k = B.plan_outcome(A, 0, 1, 4000.0, 3987.0, 4010.0, 4030.0, None)
    assert why == "BE" and legs == [(0.5, 4010.0), (0.5, 4000.0)] and k == 4   # 3999 - 0.5 <= 4000
    # a minute that touches both the stop and the target counts the stop
    mids2 = [4000.0, 4000.0]
    p2 = str(tmp_path / "m2.csv")
    write_m1(p2, "2026-09-15 13:00", mids2, rng=20.0)
    A2 = B.arrays(B.load_m1(p2, 3.0))
    assert B.race(A2, 0, 1, 3987.0, [4010.0]) == ["S"]
    assert B.race(A, 0, 1, 3987.0, [4010.0, 4015.0]) == ["T", None]  # +10 first; +15 and the stop (low 3989.5) never


def test_arms_replay_aggregates_only(tmp_path):
    p = str(tmp_path / "m1.csv")
    mids = list(np.linspace(4000, 4030, 120))
    write_m1(p, "2026-09-15 13:00", mids)
    led = tmp_path / "holdout"
    led.mkdir()
    trade = {"dir": "LONG", "entry_time": "2026-09-15T09:55:00+00:00", "entry": 4000.0, "sl": 3987.0, "tp1": 4010.0,
             "tp2": 4020.0, "exit_reason": "TP2", "r": 1.2, "tp1_hit": True, "exit_time": "2026-09-15T11:00:00+00:00"}
    json.dump([trade, {**trade, "open": True, "entry_time": "2026-09-15T10:05:00+00:00"}], open(led / "5m_h4.json", "w"))
    json.dump([trade], open(led / "5m_treatment.json", "w"))           # not an H arm: ignored
    trades = B.ledger_trades(str(led))
    assert len(trades) == 1 and trades[0]["arm"] == "h4"
    res = B.replay_arms(B.load_m1(p, 3.0), trades)
    a = res["by_arm"]["h4|5m"]
    assert a["replayed"] == 1 and a["broker_reasons"] == {"TP2": 1} and a["plus10_before_stop"]["share"] == 1.0
    assert a["fill_minus_ledger_entry_usd"]["p50"] > 0                  # long filled on the ask, above the ledger close
    text = json.dumps(res, default=float)
    assert "4000.2" not in text and "entry_time" not in text            # no trade-level rows in the output


def test_flip_exit_is_capped_at_the_close_of_the_exit_bar(tmp_path):
    p = str(tmp_path / "m1.csv")
    mids = [4000.0] * 10 + [4002.0] * 5 + [3995.0] * 80           # the 5m exit bar 10:10-10:15 UTC closes at 4002
    write_m1(p, "2026-09-15 13:00", mids, rng=0.2)
    led = tmp_path / "holdout"
    led.mkdir()
    t = {"dir": "LONG", "entry_time": "2026-09-15T09:55:00+00:00", "entry": 4000.0, "sl": 3980.0, "tp1": 4030.0,
         "tp2": 4040.0, "exit_reason": "FLIP", "r": 0.0, "tp1_hit": False, "exit_time": "2026-09-15T10:10:00+00:00"}
    json.dump([t], open(led / "5m_h4.json", "w"))
    res = B.replay_arms(B.load_m1(p, 3.0), B.ledger_trades(str(led)))
    a = res["by_arm"]["h4|5m"]
    assert a["broker_reasons"] == {"CAP": 1}
    # exit at 4002 (the minute ending 10:15), not 3995 (after it) nor 4000 (before the exit bar)
    assert abs(a["broker_mean_r"] - ((4002.0 - 4000.2) - B.COMM * 4000.2) / (4000.2 - 3980.0)) < 1e-9


def test_geometry_counts_every_entry_and_marks_open_races(tmp_path):
    p = str(tmp_path / "m1.csv")
    write_m1(p, "2026-09-15 13:00", list(4000 + 3 * np.sin(np.arange(600) / 20.0)))
    g = B.geometry(B.load_m1(p, 3.0), stops=(5, 50))
    for c in g["cells"]:
        assert c["entries"] == c["decided"] + c["open_at_horizon"] == 2 * g["entries_per_direction"]
        assert c["net_usd_ci95"][0] - 1e-9 <= c["net_usd_per_oz"] <= c["net_usd_ci95"][1] + 1e-9
    wide = [c for c in g["cells"] if c["stop"] == 50 and c["target"] == 20.0][0]
    assert wide["decided"] == 0 and wide["hit_rate"] is None             # a +-3 wave never reaches +20 or -50


def test_swap_nights_equals_rollovers_and_corrections_add_up(tmp_path):
    p = str(tmp_path / "m1.csv")
    # Tue 15 Sep 2026 13:00 server .. Mon 21 Sep (weekend gap included): rollovers incl. Wednesday x3 and the weekend
    t = pd.date_range("2026-09-15 13:00", "2026-09-21 13:00", freq="7min")
    t = t[t.dayofweek < 5]
    rows = ["<DATE>,<TIME>,<OPEN>,<HIGH>,<LOW>,<CLOSE>,<TICKVOL>,<VOL>,<SPREAD>"]
    for k, ts in enumerate(t):
        px = 4000 + 5 * np.sin(k / 9.0)
        rows.append(f"{ts:%Y.%m.%d},{ts:%H:%M:%S},{px:.2f},{px + 0.4:.2f},{px - 0.4:.2f},{px:.2f},100,0,20")
    open(p, "w").write("\r\n".join(rows) + "\r\n")
    m = B.load_m1(p, 3.0)
    W = B.swap_nights(m)
    for i, k in ((0, len(m) - 1), (10, 400), (300, 800), (5, 6), (0, 600)):
        assert W[k] - W[i] == B.rollovers(m.index[i], m.index[k])
    g = B.geometry_costs(m, stops=(5, 50))
    for c in g["cells"]:
        u = c["usd_per_oz"]
        assert abs(u["gross_mid"] + u["spread_effect"] + u["commission"] + u["slippage"] + u["swap"] - u["net"]) < 1e-9
        assert u["slippage"] <= -B.ENTRY_SLIP + 1e-12 and u["swap"] <= 0
        pos = c["per_position_650"]
        assert pos["loss_usd_net"] >= -650.0 and pos["lots"] == B.F.lots(c["stop"], B.STOP_SLIP, B.COMM * pos["mean_price"])


def test_corrections_report_is_generated_from_the_committed_aggregates():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
    import broker_corrections_doc as C
    assert C.main(["--check"]) == 0


def test_trade_stats_drawdown_and_averages():
    r = np.array([1.0, -1.0, -1.0, 2.0, -3.0])
    st = B.trade_stats(r, r * 650.0, np.array([1, 1, 2, 2, 3]), np.array([5, 4, 3, 2, 1]))   # order reverses the input
    # in trade order: -3, 2, -1, -1, 1 -> cumulative -3, -1, -2, -3, -2; peak stays 0 -> drawdown 3
    assert st["max_drawdown_r"] == 3.0 and st["max_drawdown_usd"] == 1950.0
    assert st["win_rate"] == 0.4 and st["avg_win_r"] == 1.5 and abs(st["avg_loss_r"] + 5 / 3) < 1e-12
    assert st["sum_r"] == -2.0 and st["n"] == 5
