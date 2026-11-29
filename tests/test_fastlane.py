"""The fast lane (fastlane/, ENTRY-ACC-1 amendment A2) against the production rule.

1. node --test tests/fastlane.test.mjs (the rule by hand; the Worker end to end with a fake site, Twelve Data and ntfy).
2. Parity: thousands of generated setups and bar paths go through quantum.confirm_entry (open_setup, snapshot, advance:
   the production code) and through fastlane/rule.js evaluate() fed with exactly what production publishes (the
   snapshot's row and fields). Event, bar, plan and reasons must be equal. The one allowed difference is
   conservative: on a bar of a new New York trading day the fast lane SKIPs (its levels are not published yet).
3. round2 equals Python's round(x, 2); tradingDay equals sessions.calendar's trading_date on every trading bar of 2026.
"""
import copy
import json
import os
import random
import shutil
import subprocess
from datetime import datetime, timezone

import pandas as pd
import pytest

from quantum import confirm_entry as C1
from quantum import notify as N
from quantum import sessions

HERE = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")
KEYS = ("CONFIRM_MIN_USD", "CONFIRM_CAP_USD", "PLAN", "PLAN_LOT", "PLAN_SL_USD", "PLAN_TP_USD", "PLAN_TP2_USD", "PLAN_COST_PER_LOT",
        "PLAN_RISK_PCT", "ACCOUNT_USD", "PLAN_SIZING", "PLAN_LOT_MAX", "MT5_PRICE_OFFSET")
DONE = ("ACTIVE", "TP1", "TP2", "BE", "SL", "AMBIGUOUS", "TIMEOUT")


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


def _node(payload: dict) -> dict:
    r = subprocess.run([NODE, os.path.join(HERE, "fastlane_parity.mjs")], input=json.dumps(payload), capture_output=True, check=False,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_node_suite():
    r = subprocess.run([NODE, "--test", os.path.join(HERE, "fastlane.test.mjs")], capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def _case(rng: random.Random, monkeypatch) -> tuple[dict, dict]:
    """One setup: production opens it, publishes the snapshot, then advances it on the bars; the fast lane gets the same."""
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    if rng.random() < 0.15:
        monkeypatch.setenv("CONFIRM_CAP_USD", str(rng.choice([12, 15, 20])))
    if rng.random() < 0.15:
        monkeypatch.setenv("CONFIRM_MIN_USD", str(rng.choice([15, 20])))
    if rng.random() < 0.08:
        monkeypatch.setenv("ACCOUNT_USD", "1000")                    # the minimum lot is over the budget
    if rng.random() < 0.1:
        monkeypatch.setenv("PLAN_TP2_USD", "0")                      # one $13 target: net R:R below 1.0 after costs
    # signal bars from Monday 18:00 to Thursday 12:00 New York, so long paths cross trading days
    t_sig = int(datetime(2026, 11, 23, 23, 0, tzinfo=timezone.utc).timestamp()) + 900 * rng.randrange(0, 250)
    d, p0 = rng.choice((1, -1)), round(rng.uniform(3500, 4200), 2)
    n = rng.choice([rng.randrange(1, 12), rng.randrange(12, 60), rng.randrange(90, 110)])
    vol = rng.choice([1.0, 2.5, 4.0])
    t, o, h, l, c = [t_sig], [p0], [p0 + 0.3], [p0 - 0.3], [p0]
    for k in range(1, n + 1):
        oo = c[-1]
        cc = round(oo + rng.gauss(0.15 * d * rng.choice((0, 1, -1)), vol), 2)
        t.append(t_sig + 900 * k)
        o.append(oo)
        c.append(cc)
        h.append(round(max(oo, cc) + abs(rng.gauss(0, vol / 2)), 2))
        l.append(round(min(oo, cc) - abs(rng.gauss(0, vol / 2)), 2))
    x = float(os.environ.get("CONFIRM_MIN_USD", "10"))
    first = next((k for k in range(1, len(c)) if (c[k] - p0) * d >= x), None)
    if first is not None and rng.random() < 0.5:                    # a live run sees the confirming bar as its latest
        t, o, h, l, c = t[:first + 1], o[:first + 1], h[:first + 1], l[:first + 1], c[:first + 1]
    lv = {k: (None if rng.random() < 0.4 else round(p0 + rng.uniform(-35, 35), 2)) for k in ("pdh", "pdl", "pwh", "pwl")}
    ch = {"t": t, "o": o, "h": h, "l": l, "c": c, **{k: [v] * len(t) for k, v in lv.items()}}
    pl = N.plan_cfg()
    st: dict = {}
    s = C1.open_setup(st, {"t": t_sig, "dir": d, "px": p0, "type": "SIGNAL"}, "15m", "twelvedata:XAU/USD")
    t_snap = s["t_close"] + 360                                     # the run that opened it published this snapshot
    pub = {k: v[:1] for k, v in ch.items()}                         # that run's chart ends with the signal bar
    snap = json.loads(json.dumps(C1.snapshot(copy.deepcopy(st), t_snap, 0.0, pl, {"chart": pub})))
    t_now = t[-1] + 900 + rng.choice([5, 40, 300, 1500])
    C1.advance(s, ch, [], t_now, pl)
    js = {"setup": snap["open"][0], "c1": snap, "t_now": t_now,
          "bars": [{"t": t[k], "o": o[k], "h": h[k], "l": l[k], "c": c[k]} for k in range(len(t))]}
    return js, s


def _python_event(s: dict) -> tuple[str, int | None]:
    if s["status"] == "PENDING":
        return "NONE", None
    if s["status"] in DONE:
        return "READY", s["entry_bar"]
    return s["status"], s["t_done"] - 900


def test_rule_parity_with_the_production_rule(monkeypatch):
    rng = random.Random(20261129)
    cases, pys = [], []
    for _ in range(3000):
        js, s = _case(rng, monkeypatch)
        cases.append(js)
        pys.append(s)
    out = _node({"cases": cases, "rounds": [], "days": []})["cases"]
    tally, skipped, rr_rejects = {}, 0, 0
    for js, s, ev in zip(cases, pys, out):
        want, bar = _python_event(s)
        if ev["event"] == "SKIP":                                    # the one allowed difference, and only this one
            assert "new trading day" in ev["why"], (ev, want)
            assert want in ("READY", "REJECTED") and bar == ev["bar_t"], (ev, want, bar)
            assert sessions.calendar(pd.DatetimeIndex([pd.Timestamp(bar, unit="s", tz="UTC")]))["trading_date"].iloc[0] != \
                sessions.calendar(pd.DatetimeIndex([pd.Timestamp(js["c1"]["last_bar"]["t"], unit="s", tz="UTC")]))["trading_date"].iloc[0]
            skipped += 1
            continue
        assert ev["event"] == want, (ev, want, s.get("why"))
        tally[want] = tally.get(want, 0) + 1
        if want == "NONE":
            continue
        assert ev["bar_t"] == bar
        if want in ("READY", "REJECTED") and s.get("plan"):
            for k in ("entry", "sl", "tp1", "tp2", "lot"):
                assert ev["plan"][k] == s["plan"][k], (k, ev["plan"][k], s["plan"][k])
            for k in ("risk_usd", "reward_both_usd", "rr_net"):
                assert ev["plan"][k] == pytest.approx(s["plan"][k], abs=1e-9)
        if want == "REJECTED":
            assert "; ".join(ev["why"]) == s["why"]
            rr_rejects += "net reward / risk" in s["why"]
    # every branch was exercised, so equality is not vacuous
    print("parity tally", tally, "skipped (new trading day)", skipped)
    assert all(tally.get(k, 0) >= 30 for k in ("NONE", "READY", "REJECTED", "INVALIDATED", "EXPIRED")), tally
    assert skipped >= 1, "the new-trading-day branch was never exercised"
    assert rr_rejects >= 10, "the net R:R check was never exercised"


def test_round2_and_trading_day_parity():
    rng = random.Random(7)
    xs = [round(rng.uniform(1, 5000), 3) for _ in range(3000)] + [k / 8 for k in range(0, 40000, 7)] + \
         [rng.uniform(-50, 50) for _ in range(1000)] + [2.675, 1.005, 0.115, 4012.365, 3849.425]
    idx = pd.date_range("2026-01-01", "2027-01-01", freq="15min", tz="UTC", inclusive="left")
    ny = idx.tz_convert("America/New_York")
    trading = ((ny.weekday <= 3) & (ny.hour != 17)) | ((ny.weekday == 4) & (ny.hour < 17)) | ((ny.weekday == 6) & (ny.hour >= 18))
    bars = idx[trading]
    got = _node({"cases": [], "rounds": xs, "days": [int(x.timestamp()) for x in bars]})
    assert got["rounds"] == [round(x, 2) for x in xs]
    want = sessions.calendar(bars)["trading_date"].dt.strftime("%Y-%m-%d").tolist()
    assert got["days"] == want


def test_the_workflows_deploy_only_by_hand_and_never_to_the_production_topic():
    """Plain-text checks (requirements.txt has no YAML library): fast-lane.yml runs only from workflow_dispatch, refuses
    a FAST_NTFY_TOPIC equal to the production NTFY_TOPIC, and the export workflow never deploys."""
    with open(os.path.join(HERE, "..", ".github", "workflows", "fast-lane.yml"), encoding="utf-8") as f:
        wf = f.read()
    on = wf.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert "workflow_dispatch:" in on and "push:" not in on and "schedule:" not in on and "pull_request" not in on
    assert '[ "$S_FAST_NTFY_TOPIC" = "$PRODUCTION_TOPIC" ]' in wf and "ready=false" in wf
    assert "PRODUCTION_TOPIC: ${{ secrets.NTFY_TOPIC }}" in wf
    assert "--var FAST_ENABLED:false" in wf and "wrangler@4 delete --name xau-fast-lane" in wf
    with open(os.path.join(HERE, "..", ".github", "workflows", "fast-lane-export.yml"), encoding="utf-8") as f:
        ex = f.read()
    assert "wrangler@" not in ex and "npx " not in ex                  # it archives; it never runs a deploy command
    with open(os.path.join(HERE, "..", "fastlane", "wrangler.toml"), encoding="utf-8") as f:
        toml = f.read()
    assert 'name = "xau-fast-lane"' in toml and 'FAST_ENABLED = "true"' in toml and "NTFY_TOPIC" not in toml
