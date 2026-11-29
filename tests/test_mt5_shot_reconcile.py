"""audit/tools/mt5_shot_reconcile.py: the broker clock is found from the data (the shift with the smallest median close
difference), the offset and percentiles are computed on bar closes only, and --day restricts to one session. Synthetic
candles: the MT5 series is the stored series 2 hours later on the clock and $0.40 lower, with x positions 14.33 px apart."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import mt5_shot_reconcile as R


def _write(tmp_path, shift_bars=0):
    rows, candles = ["datetime,open,high,low,close,volume"], []
    closes = [3600 + 5 * ((i * 7) % 11) - i for i in range(40)]
    for i, c in enumerate(closes):
        h, m = divmod(10 * 60 + 15 * i, 60)
        rows.append(f"2026-11-27 {h:02d}:{m:02d}:00+00:00,{c - 1},{c + 2},{c - 3},{c},")
    for i, c in enumerate(closes[: len(closes) - shift_bars]):
        x = round(10 + 14.33 * i)
        candles.append({"x0": x - 4, "x1": x + 4, "o": c - 1.4, "h": c + 1.6, "l": c - 3.4, "c": c - 0.4})
    (tmp_path / "bars.csv").write_text("\n".join(rows) + "\n")
    (tmp_path / "c.json").write_text(json.dumps({"axis": {"usd_per_px": 0.06, "max_resid": 0.0},
                                                 "lines": [{"col": "green", "price": 1.0}], "candles": candles}))


def test_the_clock_and_the_offset_are_read_from_the_data(tmp_path, capsys):
    _write(tmp_path)
    # the operator's chart says 21:45 server time for the last candle; the stored bar is 19:45 UTC
    assert R.main(["--candles", str(tmp_path / "c.json"), "--bars", str(tmp_path / "bars.csv"), "--tf-min", "15",
                   "--last-bar-utc", "2026-11-27T20:15", "--search", "4"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mt5_last_bar_open_utc"] == "2026-11-27T19:45:00+00:00"
    assert out["mt5_minus_td_close_median"] == -0.4 and out["abs_close_p90"] == 0.4 and out["bars"] == 40
    assert out["within_1usd"] == 40


def test_too_few_matches_is_not_run(tmp_path, capsys):
    _write(tmp_path)
    assert R.main(["--candles", str(tmp_path / "c.json"), "--bars", str(tmp_path / "bars.csv"), "--tf-min", "15",
                   "--last-bar-utc", "2026-11-27T19:45", "--day", "2026-11-26"]) == 1
    assert "NOT RUN" in capsys.readouterr().out
