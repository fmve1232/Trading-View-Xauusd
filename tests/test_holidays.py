"""quantum/holidays.py: the exchange holidays, their three copies, and what the monitors do with Twelve Data's carried quotes."""
import json
import os
import re

import numpy as np
import pandas as pd
import pytest

from quantum import breakouts as B, holdout, holidays as H, keyzones as K, sweeps as S
from quantum.data import sources

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XMAS = H.epoch("2026-12-24T18:45Z")


def test_the_closures_start_and_end_on_a_15m_bar_and_end_when_the_week_reopens():
    for a, b, _ in H.SPANS:
        assert a % 900 == b % 900 == 0 and a < b
        t = pd.DatetimeIndex(pd.to_datetime([b - 60, b], unit="s", utc=True))
        assert list(sources.gold_shut(t)) == [True, False]                    # the reopening is the weekday calendar's own
    assert all(x[1] <= y[0] for x, y in zip(H.SPANS, H.SPANS[1:]))


@pytest.mark.parametrize("at, name", [("2026-12-24T18:44Z", None), ("2026-12-24T18:45Z", "Christmas"), ("2026-12-25T12:00Z", "Christmas"),
                                      ("2026-12-27T22:59Z", "Christmas"), ("2026-12-27T23:00Z", None), ("2027-01-01T12:00Z", "New Year"),
                                      ("2027-01-04T12:00Z", None), ("2027-03-26T12:00Z", "Good Friday")])
def test_shut(at, name):
    assert H.shut(H.epoch(at)) == name


def test_the_slot_after_the_close_still_runs():
    assert H.no_run(XMAS + 60) is None and H.no_run(XMAS + 899) is None and H.no_run(XMAS + 900) == "Christmas"


@pytest.mark.parametrize("path", ["scheduler/worker.js", "site/app.js"])
def test_the_javascript_copies_are_equal(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        got = re.search(r"const HOLIDAYS = (\[\[.*?\]\]);", f.read()).group(1)
    assert json.loads(got) == [[a, b] for a, b, _ in H.CLOSED]


def test_the_frozen_engine_is_not_touched():
    assert not {"holidays.py", "breakouts.py", "sweeps.py", "keyzones.py"} & set(holdout.ENGINE_SOURCES)
    assert not bool(sources.gold_shut(pd.DatetimeIndex(["2026-12-25T12:00Z"]))[0])       # known: the engine still reads these bars


def _payload(t, c, h, lo):
    return {"meta": {"synthetic": False}, "chart": {"t": [int(x) for x in t], "o": list(c), "h": list(h), "l": list(lo), "c": list(c)}}


def _tape(n_shut):
    """300 real 15m bars up to the Christmas close, then n_shut carried ones: a few cents of jitter, with a spike each way."""
    rng = np.random.default_rng(3)
    t = XMAS - 900 * 300 + 900 * np.arange(300 + n_shut)
    c = np.r_[3640 + np.cumsum(rng.normal(0, 1.5, 300)), np.zeros(n_shut)]
    c[300:] = c[299]
    w = np.r_[np.full(300, 2.0), np.full(n_shut, 0.1)]
    h, lo = c + w, c - w
    for k in range(320, 300 + n_shut, 9):
        h[k], lo[k] = c[k] + 1.5 + k / 100, c[k] - 1.5 - k / 100
    return t, c, h, lo


def test_carried_quotes_make_no_bar_no_sweep_and_no_breakout():
    t, c, h, lo = _tape(60)
    now = int(t[-1]) + 900 + 60
    b = B._bars(_payload(t, c, h, lo))
    assert len(b["t"]) == 300 and b["t"][-1] == XMAS - 900
    raw = {"t": t, "o": c, "h": h, "l": lo, "c": c}
    assert [e for e in S.detect(raw, {}) if e["t"] >= XMAS]                   # without the calendar they do make sweeps
    for scan in (lambda st, p: S.scan(st, p, now), lambda st, p: B.scan(st, p, now, 650.0)):
        with_, without = {"brk": {"since_sw": XMAS - 86400}}, {"brk": {"since_sw": XMAS - 86400}}
        due = scan(with_, {"15m": _payload(t, c, h, lo)})
        assert due == []                                                     # nothing for the phone while gold is shut
        scan(without, {"15m": _payload(t[:300], c[:300], h[:300], lo[:300])})
        assert json.dumps(with_, sort_keys=True, default=str) == json.dumps(without, sort_keys=True, default=str)


def test_the_fast_lane_gets_no_level_for_a_shut_bar():
    t, c, h, lo = _tape(60)
    w = S.watch({"15m": _payload(t, c, h, lo)}, int(t[-1]) + 960)
    assert w is None or w["bar_t"] == XMAS                                   # the bar after the last real one, never a later one


@pytest.mark.parametrize("at, sec, name", [
    ("2026-12-24T18:30Z", 900, None), ("2026-12-24T18:45Z", 900, "Christmas"), ("2026-12-24T18:00Z", 3600, None),      # opened before the close
    ("2026-12-27T22:45Z", 900, "Christmas"), ("2026-12-27T22:00Z", 3600, "Christmas"), ("2026-12-27T23:00Z", 900, None),
    ("2026-12-27T22:00Z", 14400, None), ("2026-12-27T18:00Z", 14400, "Christmas"),                                     # 22:00 holds 23:00 to 02:00
    ("2026-12-25T12:00Z", 0, "Christmas")])
def test_shut_bar_keeps_the_4h_bar_across_the_reopening(at, sec, name):
    assert H.shut_bar(H.epoch(at), sec) == name


REOPEN = H.epoch("2026-12-27T23:00Z")


def _pl(t, c, h, lo, sec=900):
    p = _payload(t, c, h, lo)
    p["meta"]["tf_sec"] = sec
    return p


def test_the_key_zones_keep_the_4h_bar_across_the_reopening():
    t = [H.epoch(x) for x in ("2026-12-24T14:00Z", "2026-12-24T18:00Z", "2026-12-24T22:00Z", "2026-12-25T02:00Z", "2026-12-27T22:00Z")]
    b = K.bars(_pl(np.array(t), [1.0] * 5, [2.0] * 5, [0.5] * 5, 14400))
    assert list(b["t"]) == [t[0], t[1], t[4]] and len(b["h"]) == 3


def _reopened(shut=60, real=5, step=-3.5):
    """The tape with carried quotes, then real bars after the reopening that fall through them."""
    t, c, h, lo = _tape(shut)
    c2 = c[299] + step * np.arange(1, real + 1)
    return (np.r_[t, REOPEN + 900 * np.arange(real)], np.r_[c, c2], np.r_[h, c2 + 1.5], np.r_[lo, c2 - 1.5])


def _from_carried(z):
    return any(XMAS + 900 <= s["t_known"] < REOPEN for s in z["sources"])


def _messages(t, c, h, lo, first):
    """The watch's events, run after each bar from index first on, as the site does; and the last zones."""
    st, out = {}, []
    for k in range(first, len(t) + 1):
        p, now = {"15m": _pl(t[:k], c[:k], h[:k], lo[:k])}, int(t[k - 1]) + 960
        zb = K.build(p, now)
        out += K.watch(st, zb, K.bars(p["15m"]), now)
    return [e for e in out if e["bar_t"] >= REOPEN], zb


def test_the_key_zones_are_the_same_with_and_without_the_carried_quotes(monkeypatch):
    """28 Dec 2026, 04:15 PKT: a KEY ZONE WATCH message said BROKEN about a zone made of holiday quotes, visited 53 times."""
    t, c, h, lo = _reopened()
    real = np.r_[0:300, 360:365]
    a, za = _messages(t, c, h, lo, 361)
    b, zb = _messages(t[real], c[real], h[real], lo[real], 301)
    assert za["ok"] and za == zb and a == b
    monkeypatch.setattr(H, "shut", lambda x: None)                            # as before the fix
    old, zo = _messages(t, c, h, lo, 361)
    assert za != zo and [e for e in old if _from_carried(e["zone"])]          # a phone message about a zone no trade ever made


def test_the_key_zones_previous_day_is_the_last_real_one():
    t, c, h, lo = _reopened()
    s = {x["kind"]: x["price"] for x in K.level_sources(K.bars(_pl(t, c, h, lo)), 3.0)}
    day = (t >= H.epoch("2026-12-23T23:00Z")) & (t < XMAS)                     # the trading day of 24 December
    assert s["PDH"] == h[day].max() and s["PDL"] == lo[day].min()


def test_the_calendar_reads_nothing_but_the_clock():
    """breakouts.py may import it (tests/test_breakouts.py lists its imports), and the gate job runs it with no packages installed."""
    with open(H.__file__, encoding="utf-8") as f:
        src = f.read()
    assert sorted(x for x in src.splitlines() if x.startswith(("import ", "from "))) == \
        ["from __future__ import annotations", "from datetime import datetime, timezone", "import sys", "import time"]
    assert "open(" not in src
