"""The fast lane's sweep check (fastlane/sweep.js; operator 2026-12-01) against the production sweep monitor.

For generated 15m paths over two weeks: at the OPEN of bar n the website publishes sweeps.watch(...) from the bars closed
by then (15m and the 30m / 1h / 4h bars closed by then); bar n then closes. fastlane/sweep.js on that watch and bar n must
give exactly what quantum/sweeps.py detect() finds on bar n at the website's next run (the 15m and higher bars closed by
bar n's close): the same id, side, reference level, wick, close and every level swept, or no sweep in both.
"""
import json
import os
import random
import shutil
import subprocess
from datetime import datetime, timezone

import numpy as np
import pytest

from quantum import sweeps

HERE = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")
BAR = 900


def _path(seed: int):
    """Two weeks of 15m bars, Monday to Friday (the weekend shut), a random walk with fat tails and sharp wicks."""
    rng = random.Random(seed)
    t0 = int(datetime(2026, 11, 9, 0, 0, tzinfo=timezone.utc).timestamp())
    t, o, h, l, c = [], [], [], [], []
    px = 4000.0
    for k in range(14 * 96):
        tt = t0 + k * BAR
        if datetime.fromtimestamp(tt, timezone.utc).weekday() >= 5:
            continue
        oo = px
        cc = round(oo + rng.gauss(0, 2.2) + (rng.choice((-1, 1)) * rng.uniform(4, 9) if rng.random() < 0.04 else 0), 2)
        hh = round(max(oo, cc) + abs(rng.gauss(0, 1.4)) + (rng.uniform(2, 8) if rng.random() < 0.12 else 0), 2)
        ll = round(min(oo, cc) - abs(rng.gauss(0, 1.4)) - (rng.uniform(2, 8) if rng.random() < 0.12 else 0), 2)
        t.append(tt); o.append(oo); h.append(hh); l.append(ll); c.append(cc)
        px = cc
    return np.array(t, np.int64), *(np.array(x, float) for x in (o, h, l, c))


def _payloads(t, o, h, l, c, upto: int, t_now: int) -> dict:
    """The run's payloads at t_now: the 15m bars before index `upto`, and the higher timeframes' bars closed by t_now."""
    p = {"15m": {"meta": {}, "chart": {"t": t[:upto].tolist(), "o": o[:upto].tolist(), "h": h[:upto].tolist(), "l": l[:upto].tolist(), "c": c[:upto].tolist()}}}
    for tf, sec in (("30m", 1800), ("1h", 3600), ("4h", 14400)):
        g = t[:upto] // sec * sec
        rows = {"t": [], "o": [], "h": [], "l": [], "c": []}
        for st in np.unique(g):
            if st + sec > t_now:
                continue                                         # still forming at t_now
            m = g == st
            rows["t"].append(int(st)); rows["o"].append(float(o[:upto][m][0])); rows["h"].append(float(h[:upto][m].max()))
            rows["l"].append(float(l[:upto][m].min())); rows["c"].append(float(c[:upto][m][-1]))
        p[tf] = {"meta": {}, "chart": rows}
    return p


def _cmp(e: dict) -> tuple:
    return (e["id"], e["side"], e["dir"], e["ref"], e["ref_tf"], e["ref_kind"], e["wick"], e["close"],
            tuple((x["tf"], x["kind"], x["price"]) for x in e["levels"]))


def test_node_matches_detect_on_generated_paths():
    cases, truth = [], []
    for seed in (1, 2, 3):
        t, o, h, l, c = _path(seed)
        for n in range(len(t) - 160, len(t), 3):
            w = sweeps.watch(_payloads(t, o, h, l, c, n, int(t[n])), int(t[n]))
            assert w is not None and w["bar_t"] == int(t[n]) or int(t[n]) - int(t[n - 1]) != BAR
            if w is None or w["bar_t"] != int(t[n]):
                continue                                         # the bar after the weekend: watch is for Saturday
            cases.append({"watch": json.loads(json.dumps(w)), "bar": {"t": int(t[n]), "o": o[n], "h": h[n], "l": l[n], "c": c[n]}})
            p2 = _payloads(t, o, h, l, c, n + 1, int(t[n]) + BAR)
            b15 = sweeps.B._bars(p2["15m"])
            evs = sweeps.detect(b15, {tf: sweeps.B._bars(p2[tf]) for tf in ("30m", "1h", "4h")})
            truth.append([e for e in evs if e["t"] == int(t[n])])
    r = subprocess.run([NODE, os.path.join(HERE, "fastlane_sweep_parity.mjs")], input=json.dumps(cases), capture_output=True,
                       text=True, timeout=300, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    got = json.loads(r.stdout)
    assert len(got) == len(truth) >= 150
    n_ev = sum(len(x) for x in truth)
    print(f"parity: {len(truth)} bars compared, {n_ev} sweeps, {sum(1 for x in truth if x)} bars with a sweep")
    assert n_ev >= 15, "the generated paths must sweep often enough for the test to mean anything"
    for i, (g, tr) in enumerate(zip(got, truth, strict=True)):
        assert [_cmp(x) for x in g] == [_cmp(x) for x in tr], (i, cases[i]["bar"], g, tr)
