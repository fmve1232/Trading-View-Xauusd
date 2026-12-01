"""The chart's W7 sweep marks (site/app.js sweepMarks, operator 2026-12-01: "liquidity sweep done but no Indication on
... website"). The engine's SWEEP marker counts only the previous day / week / month pools; the sweeps the phone gets
(alerts.sweeps.events, quantum/sweeps.py) are drawn on the chart bar that holds their 15m bar. Display only.
Run in Node on app.js's own source, checked against hand-worked bar times from the 2026-12-01 12:30 UTC sweep."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

T1230 = 1796128200                       # 2026-12-01 12:30 UTC, the 15m bar that wicked to 3677.28 and closed 3666.35
EV = {"id": f"SWP:{T1230}:HI", "t": T1230, "t_close": T1230 + 900, "side": 1, "dir": -1, "ref": 3677.01, "ref_kind": "SWH",
      "ref_tf": "30m", "wick": 3677.28, "close": 3666.35,
      "levels": [{"tf": "30m", "kind": "SWH", "price": 3677.01}, {"tf": "15m", "kind": "LOH", "price": 3669.86},
                 {"tf": "1h", "kind": "SWH", "price": 3667.0}, {"tf": "15m", "kind": "ASH", "price": 3660.0}]}


def _src():
    with open(os.path.join(ROOT, "site", "app.js"), encoding="utf-8") as f:
        return f.read()


def _marks(sw, times, tf, markers=None, mt5=0):
    s = _src()
    names = s[s.index("const SWEEP_NAMES = "):s.index("/* ---------- Workstream 7: M15 / M30 / H1 / H4 breakout")]
    fn = s[s.index("function sweepMarks("):s.index("function renderChart(")]
    js = (f"const isNum = Number.isFinite; const S = {{ mt5: {mt5} }};\n"
          "const px = (x) => (isNum(x) ? (x + Number(S.mt5 || 0)).toFixed(2) : \"—\");\n"
          f"{names}\n{fn}\nconsole.log(JSON.stringify(sweepMarks({json.dumps(sw)}, {json.dumps(times)}, {tf}, {json.dumps(markers or [])})));")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def _grid(t_last, tf, n=8):
    return [t_last - tf * k for k in range(n - 1, -1, -1)]


@node
def test_the_1230_sweep_is_marked_on_its_15m_bar_with_the_phone_alert_s_level():
    m = _marks({"events": [EV]}, _grid(T1230, 900), 900)
    assert m == [{"time": T1230, "dir": -1, "text": "Sweep BSL · M30 swing high",
                  "tag": "sweep ▼ M30 swing high 3677.01 (+3 more) · wick 3677.28 · close 3666.35 (SELL side)"}]
    one = {**EV, "levels": EV["levels"][:1]}                                     # a single level: no "(+0 more)"
    assert _marks({"events": [one]}, _grid(T1230, 900), 900)[0]["tag"].startswith("sweep ▼ M30 swing high 3677.01 · wick")
    # MT5 prices, as everywhere else on the page (px adds the offset)
    assert "wick 3680.28" in _marks({"events": [EV]}, _grid(T1230, 900), 900, mt5=3)[0]["tag"]


@node
def test_higher_timeframes_mark_the_bar_that_holds_the_15m_bar():
    h1 = _grid(T1230 - 1800, 3600)                       # 12:00 is the last 1h bar; 12:30 lies inside it
    assert [x["time"] for x in _marks({"events": [EV]}, h1, 3600)] == [T1230 - 1800]
    h4 = _grid(T1230 - 2.5 * 3600, 4 * 3600)             # 10:00 4h bar holds 12:30
    assert [x["time"] for x in _marks({"events": [EV]}, [int(x) for x in h4], 4 * 3600)] == [int(T1230 - 2.5 * 3600)]
    # two sweeps of the same side in one 1h bar give one mark; the other side gets its own
    e2 = {**EV, "id": "b", "t": T1230 - 900}
    e3 = {**EV, "id": "c", "t": T1230 - 900, "dir": 1, "side": -1, "ref_kind": "ASL", "ref_tf": "15m", "levels": []}
    m = _marks({"events": [EV, e2, e3]}, h1, 3600)
    assert sorted((x["time"], x["dir"]) for x in m) == [(T1230 - 1800, -1), (T1230 - 1800, 1)]
    assert [x["text"] for x in m if x["dir"] == 1] == ["Sweep SSL · M15 Asia low"]


@node
def test_no_double_mark_no_mark_outside_the_chart_and_nothing_when_off():
    grid = _grid(T1230, 900)
    assert _marks({"events": [EV]}, grid, 900, [{"type": "SWEEP", "t": T1230, "dir": -1}]) == []     # engine marks it
    assert len(_marks({"events": [EV]}, grid, 900, [{"type": "SWEEP", "t": T1230, "dir": 1}])) == 1  # other side
    assert _marks({"events": [EV]}, _grid(T1230 + 7200, 900), 900) == []           # before the chart's first bar
    gap = [T1230 - 3600, T1230 - 2700, T1230 + 3600]                              # 12:30 falls in a gap
    assert _marks({"events": [EV]}, gap, 900) == []
    assert _marks(None, grid, 900) == [] and _marks(False, grid, 900) == [] and _marks({"events": []}, grid, 900) == []
    assert _marks({"events": [{**EV, "dir": 0}]}, grid, 900) == []


def test_the_chart_draws_them_under_the_sweeps_toggle():
    s = _src()
    chart = s[s.index("function renderChart("):s.index("C.candles.setMarkers(mk);")]
    assert "sweepMarks(T.sweeps && S.index && S.index.alerts && S.index.alerts.sweeps," in chart
    assert chart.index("sweepMarks(") < chart.index("mk.sort((a, b) => a.time - b.time);")


@node
def test_a_run_of_sweeps_is_labelled_at_its_newest_sweep():
    s = _src()
    blk = s[s.index("  const tfS = D.meta.tf_sec, nextSw = {}"):s.index("const evs = ev.filter((e) => !drop.has(e));")]
    t0 = T1230 - 30 * 900
    ev = [{"t": t0, "dir": -1, "text": "Sweep BSL · M15 Asia high"},              # a run: t0, +4, +9 (each <= 6 bars)
          {"t": t0 + 4 * 900, "dir": -1, "text": "Sweep BSL · M15 swing high"},
          {"t": t0 + 5 * 900, "dir": 1, "text": "Sweep SSL · M15 swing low"},      # the other side: its own run
          {"t": t0 + 6 * 900, "dir": 1, "text": "BUY · TQ 60"},                    # not a sweep: always kept
          {"t": t0 + 9 * 900, "dir": -1, "text": "Sweep BSL · M30 swing high"},
          {"t": t0 + 11 * 900, "dir": 1, "text": "Sweep SSL · M15 equal lows"},     # exactly 6 bars after: same run
          {"t": t0 + 16 * 900, "dir": -1, "text": "Sweep BSL"}]                    # 7 bars on: a new run
    js = (f"const D = {{ meta: {{ tf_sec: 900 }} }}; const ev = {json.dumps(ev)};\n{blk}\n"
          "console.log(JSON.stringify(ev.filter((e) => !drop.has(e)).map((e) => e.text)));")
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out == ["BUY · TQ 60", "Sweep BSL · M30 swing high", "Sweep SSL · M15 equal lows", "Sweep BSL"]
