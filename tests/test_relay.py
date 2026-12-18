"""Runs the Workers' JavaScript unit tests (relay/worker.js, scheduler/worker.js) with Node's built-in test runner."""
import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_relay_worker_logic():
    r = subprocess.run(["node", "--test", os.path.join(HERE, "relay.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_relay_ctrader_feed():
    """The cTrader demo feed (relay/ctrader.js, operator 2026-12-18): framing, the official message sequence against a fake
    server, token renewal, set-up errors, the hub's third footprint."""
    r = subprocess.run(["node", "--test", os.path.join(HERE, "ctrader.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_scheduler_worker_logic():
    r = subprocess.run(["node", "--test", os.path.join(HERE, "scheduler.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_site_cost_profiles_match_python():
    r = subprocess.run(["node", "--test", os.path.join(HERE, "costs.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def test_cloud_footprint_budget_covers_a_measured_day():
    """The always-on stream's daily budget (operator 2026-12-15, "Yes please" to 1,000,000): measured 235,361 messages
    from 00:00 to 07:16 UTC on 15 Dec (9.0 a second), so a full day is about 778,000; the default in the code and the
    deployed value in wrangler.toml are the same."""
    import re
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    toml = open(os.path.join(root, "relay", "wrangler.toml")).read()
    js = open(os.path.join(root, "relay", "worker.js")).read()
    deployed = int(re.search(r'^TAPE_MAX_MSGS = "(\d+)"', toml, re.M).group(1))
    default = int(re.search(r"export const TAPE_BUDGET = (\d+);", js).group(1))
    assert deployed == default == 1_000_000
    assert deployed > 235_361 / (7 * 3600 + 16 * 60 + 5) * 86_400
