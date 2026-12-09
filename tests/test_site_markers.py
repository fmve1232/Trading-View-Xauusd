"""TradingView's chart markers on the website (operator 2026-12-09: "Add the TradingView chart markers like BOS and sweep
crosses"): the Visuals' pivot sweep ✕ (pivotSweeps) and the BOS / CHoCH / MSS labels (structLabels), run in Node on
hand-worked bars. Display only."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _run(expr):
    with open(os.path.join(ROOT, "site", "app.js"), encoding="utf-8") as f:
        s = f.read()
    body = s[s.index("function pivotSweeps("):s.index("/* ---------- chart labels layer")]
    js = "const isNum = Number.isFinite;\n" + body + f"\nconsole.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def test_pivot_sweep_cross_by_hand():
    # a pivot high of 110 at bar 5 (strictly above bars 0-4 and 6-10) is known on bar 10; bar 11 trades to 112 and
    # closes at 108, below it: a sweep of 110 (✕ at 112). Bar 12 trades 111 but closes 111 above it: no sweep.
    h = [100, 101, 102, 103, 104, 110, 104, 103, 102, 101, 100, 112, 111, 100]
    l = [x - 5 for x in h]
    c = [x - 1 for x in h]
    c[11], c[12] = 108, 111
    out = _run(f"pivotSweeps({h}, {l}, {c})")
    assert out == [{"i": 11, "dir": -1, "px": 112, "lvl": 110}]


def test_a_pivot_is_strict_and_known_only_after_its_right_bars():
    # bar 5 ties bar 4 (110 = 110): not a pivot, so nothing is swept; and a sweep before bar 10 cannot use bar 5
    h = [100, 101, 102, 103, 110, 110, 104, 103, 102, 101, 100, 112, 100, 100]
    l = [x - 5 for x in h]
    c = [x - 1 for x in h]
    c[11] = 108
    assert _run(f"pivotSweeps({h}, {l}, {c})") == []
    h2 = [100, 101, 102, 103, 104, 110, 104, 103, 112, 101, 100, 100, 100, 100]
    c2 = [x - 1 for x in h2]
    c2[8] = 108                                          # bar 8 would sweep 110, but the pivot is known only on bar 10
    assert _run(f"pivotSweeps({h2}, {[x - 5 for x in h2]}, {c2})") == []


def test_low_side_mirror():
    l = [100, 99, 98, 97, 96, 90, 96, 97, 98, 99, 100, 88, 100]
    h = [x + 5 for x in l]
    c = [x + 1 for x in l]
    c[11] = 92                                           # trades below 90, closes back above it
    assert _run(f"pivotSweeps({h}, {l}, {c})") == [{"i": 11, "dir": 1, "px": 88, "lvl": 90}]


def test_struct_labels_from_the_payload_keep_the_last_25():
    t = list(range(1000, 1000 + 40 * 900, 900))
    tv = [[k, 1 if k % 2 else -1, "BOS"] for k in range(30)] + [[31, 1, "MSS"]]
    out = _run(f"structLabels({{ chart: {{ t: {t}, tv_struct: {json.dumps(tv)} }} }})")
    assert len(out) == 25 and out[-1] == {"t": t[31], "dir": 1, "type": "MSS", "text": "MSS▲"}
    assert out[0]["t"] == t[6] and out[0]["text"] == "BOS▼"


def test_older_payload_falls_back_to_engine_events_one_per_bar_and_side():
    m = [{"t": 5, "type": "BOS", "dir": 1}, {"t": 5, "type": "CHoCH", "dir": 1}, {"t": 6, "type": "MSS", "dir": -1},
         {"t": 6, "type": "BOS", "dir": -1}, {"t": 7, "type": "SWEEP", "dir": 1}]
    out = _run(f"structLabels({{ chart: {{ t: [] }}, markers: {json.dumps(m)} }})")
    assert [x["text"] for x in out] == ["CHoCH▲", "MSS▼"]
