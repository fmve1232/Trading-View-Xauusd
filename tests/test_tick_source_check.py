"""audit/tools/tick_source_check.py: the hourly check of the cloud live-tick source against independent prices
(operator 2026-12-16: "please ensure that we have an independent and cloud source of live tick data before
implementation"). Synthetic data only, no network: parsing, coverage and agreement, the futures premium, Dukascopy's
tick files, every verdict (holiday hours included), the 14-day pass rule, aggregates-only records, a key that never
leaks, one polite retry per source that earns one, and no call at all in a shut hour."""
import json
import lzma
import os
import struct
import sys
from datetime import datetime, timedelta, timezone

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "audit", "tools"))
import tick_source_check as T  # noqa: E402

UTC = timezone.utc
H0 = datetime(2026, 12, 15, 14, 0, tzinfo=UTC)          # Tuesday 09:00 New York: gold trades the whole hour
A0 = int(H0.timestamp())


def relay_tape(n=60, base=4300.0, drop=()):
    mins = [[(A0 + 60 * i) * 1000, base + i * 0.1, base + i * 0.1 + 0.3, base + i * 0.1 - 0.3, base + i * 0.1 + 0.05]
            for i in range(n) if i not in drop]
    mins.append([(A0 - 60) * 1000, 1, 2, 0.5, 1.5])                   # outside the hour: ignored
    cands = [{"t": A0 + 300 * k, "o": 1, "h": 1, "l": 1, "c": 1, "n": 100, "up": 50, "dn": 49} for k in range(12)]
    return {"ok": True, "status": "live", "meta": {"open": True, "market_open": True, "paused": False, "always_on": True,
            "msgs_today": 250000, "seen": (A0 + 3600 + 30) * 1000}, "minutes": mins, "candles": cands}


def td_json(n=60, base=4300.0, off=0.0):
    vals = [{"datetime": datetime.fromtimestamp(A0 + 60 * i, UTC).strftime("%Y-%m-%d %H:%M:%S"),
             "open": str(base + i * 0.1 + off), "high": str(base + i * 0.1 + 0.3 + off), "low": str(base + i * 0.1 - 0.3 + off),
             "close": str(base + i * 0.1 + 0.05 + off)} for i in range(n)]
    return {"status": "ok", "values": vals}


def yahoo_json(premium=30.0, n=60, base=4300.0):
    ts = [A0 + 60 * i + 7 for i in range(n)]                            # Yahoo stamps carry seconds: floored to the minute
    c = [base + i * 0.1 + 0.05 + premium for i in range(n)]
    return {"chart": {"result": [{"timestamp": ts, "indicators": {"quote": [{"open": c, "high": [x + 0.3 for x in c],
            "low": [x - 0.3 for x in c], "close": c}]}}]}}


def bi5(ticks):
    """ticks: [(ms within the hour, ask, bid)] in points of 0.001 -> a Dukascopy-style .bi5 (LZMA alone)."""
    raw = b"".join(struct.pack(">IIIff", ms, ask, bid, 1.0, 1.0) for ms, ask, bid in ticks)
    return lzma.compress(raw, format=lzma.FORMAT_ALONE)


def test_market_hours_match_the_pipeline():
    pd = pytest.importorskip("pandas")
    from quantum.data.sources import gold_shut as pipeline_shut
    idx = pd.date_range("2026-03-06 18:00", "2026-03-16 06:00", freq="7min", tz="UTC")   # across the US DST change and a weekend
    mine = [T.gold_shut(t.to_pydatetime()) for t in idx]
    assert mine == list(pipeline_shut(idx))


def test_target_hour_is_complete_and_an_hour_old():
    assert T.target_hour(datetime(2026, 12, 15, 16, 9, tzinfo=UTC)) == datetime(2026, 12, 15, 14, 0, tzinfo=UTC)
    assert T.target_hour(datetime(2026, 12, 15, 16, 0, tzinfo=UTC)) == datetime(2026, 12, 15, 14, 0, tzinfo=UTC)
    assert T.https_base("wss://xau-stream.example.workers.dev/stream") == "https://xau-stream.example.workers.dev"
    assert T.https_base("https://h.example/") == "https://h.example"


def test_agreement_and_coverage_against_twelve_data():
    rec = T.build_record(H0, H0 + timedelta(hours=2), relay_tape(), None, td_json(off=0.2), None, None, "x", None, "x")
    td = rec["td"]
    assert td["minutes"] == 60 and td["both"] == 60 and td["coverage"] == 1.0
    assert td["close_abs"]["median"] == pytest.approx(0.2) and td["close_abs"]["max"] == pytest.approx(0.2)
    assert td["bias"] == pytest.approx(-0.2), "signed: the relay minus Twelve Data"
    assert sum(td["hist"]) == 60 and td["hist"][4] == 60                # every |difference| in the 0.20-0.25 bin
    assert rec["relay"]["minutes"] == 60 and rec["relay"]["candles"] == 12 and rec["relay"]["ticks"] == 1200
    assert rec["relay"]["last_tick_age_s"] == 3600 * 2 - 3630
    assert rec["verdict"] == "OK"


def test_futures_premium_is_removed_and_returns_correlate():
    rec = T.build_record(H0, H0 + timedelta(hours=2), relay_tape(), None, td_json(), None, yahoo_json(premium=31.4), None, None, "x")
    gc = rec["gc"]
    assert gc["basis"] == pytest.approx(31.4) and gc["close_abs"]["max"] == pytest.approx(0.0, abs=1e-9)
    assert gc["coverage"] == 1.0 and gc["ret_corr"] == pytest.approx(1.0)


def test_each_verdict():
    later = H0 + timedelta(hours=2)
    assert T.build_record(H0, later, relay_tape(drop=range(0, 5)), None, td_json(), None, None, "x", None, "x")["verdict"] == "GAPS"
    assert T.build_record(H0, later, relay_tape(drop=(7,)), None, td_json(), None, None, "x", None, "x")["verdict"] == "OK", "59 of 60 is 98.3 %"
    assert T.build_record(H0, later, relay_tape(), None, td_json(off=0.8), None, None, "x", None, "x")["verdict"] == "DIVERGENT"
    assert T.build_record(H0, later, None, "HTTPError: 503", td_json(), None, None, "x", None, "x")["verdict"] == "RELAY_DOWN"
    assert T.build_record(H0, later, relay_tape(), None, None, "HTTP 429", None, "x", None, "x")["verdict"] == "NO_REFERENCE"
    t = relay_tape(); t["meta"]["paused"] = True
    assert T.build_record(H0, later, t, None, td_json(), None, None, "x", None, "x")["verdict"] == "PAUSED"
    sat = datetime(2026, 12, 19, 14, 0, tzinfo=UTC)
    assert T.build_record(sat, sat, None, "x", None, "x", None, "x", None, "x")["verdict"] == "CLOSED"


def test_holiday_hours_are_not_market_hours():
    later = H0 + timedelta(hours=2)
    yq = yahoo_json(n=0)
    # Twelve Data answers with no minute and the relay has none either: nothing traded (Christmas, New Year)
    assert T.build_record(H0, later, relay_tape(n=0), None, td_json(n=0), None, yq, None, None, "x")["verdict"] == "NO_TRADE"
    assert T.build_record(H0, later, None, "down", td_json(n=0), None, yq, None, None, "x")["verdict"] == "NO_TRADE", "the futures agree"
    # one source with trading minutes, or no other source at all, is not a holiday
    assert T.build_record(H0, later, relay_tape(), None, td_json(n=0), None, None, "x", None, "x")["verdict"] == "NO_REFERENCE"
    assert T.build_record(H0, later, relay_tape(n=0), None, td_json(n=0), None, yahoo_json(), None, None, "x")["verdict"] == "NO_REFERENCE"
    assert T.build_record(H0, later, None, "down", td_json(n=0), None, None, "x", None, "x")["verdict"] == "RELAY_DOWN"
    ticks = bi5([(500, 4300150, 4299950)])
    assert T.build_record(H0, later, relay_tape(n=0), None, td_json(n=0), None, None, "x", ticks, None)["verdict"] == "NO_REFERENCE"


def test_dukascopy_ticks_decoded_and_compared():
    ticks = [(60000 * i + 500, int((4300.0 + i * 0.1 + 0.05 + 0.1) * 1000), int((4300.0 + i * 0.1 + 0.05 - 0.1) * 1000)) for i in range(60)]
    rec = T.build_record(H0, H0 + timedelta(hours=2), relay_tape(), None, td_json(), None, None, "x", bi5(ticks), None)
    d = rec["duka"]
    assert d["ok"] and d["ticks"] == 60 and d["coverage"] == 1.0
    assert d["close_abs"]["max"] == pytest.approx(0.0, abs=0.002), "mid = (ask + bid) / 2 at the detected point size"
    bad = T.build_record(H0, H0, relay_tape(), None, td_json(), None, None, "x", b"not a bi5 file", None)
    assert bad["duka"] == {"ok": False, "why": "unreadable file: LZMAError"}
    empty = T.build_record(H0, H0, relay_tape(), None, td_json(), None, None, "x", b"", None)
    assert empty["duka"]["ok"] and empty["duka"]["ticks"] == 0 and empty["duka"]["both"] == 0


def test_records_hold_no_price():
    rec = T.build_record(H0, H0 + timedelta(hours=2), relay_tape(), None, td_json(off=0.2), None, yahoo_json(), None,
                         bi5([(500, 4300150, 4299950)]), None)
    floats = []

    def walk(x):
        if isinstance(x, float):
            floats.append(x)
        elif isinstance(x, dict):
            [walk(v) for v in x.values()]
        elif isinstance(x, list):
            [walk(v) for v in x]
    walk(rec)
    assert floats and max(floats) < 100, "differences, ratios and the futures premium only: no gold price"
    assert "4300" not in json.dumps(rec)


def test_report_pass_rule():
    end = H0 + timedelta(days=14)
    good = []
    t = end - timedelta(days=14)
    while t < end:
        r = T.build_record(t, t, None, "x", None, "x", None, "x", None, "x") if T.gold_shut(t) else None
        if r is None:
            r = {"hour": t.strftime("%Y-%m-%dT%H:%MZ"), "market_minutes": 60, "verdict": "OK",
                 "relay": {"ok": True, "paused": False}, "td": {"ok": True, "minutes": 60, "both": 60, "hist": [0] * 4 + [60] + [0] * (T.NBINS - 5)}}
        good.append(r)
        t += timedelta(hours=1)
    m = T.report(good, 14, end)
    assert m["verdict"] == "PASS" and m["market_hours"] >= 200 and m["median"] == pytest.approx(0.225) and m["coverage"] == 1.0
    checkable = end - timedelta(hours=2)                                 # a run at `end` checks hours up to two hours back
    assert m["calendar_hours"] == sum(r["verdict"] == "OK" and r["hour"] <= checkable.strftime("%Y-%m-%dT%H:%MZ") for r in good)
    # holiday hours (no source traded) are left out of the market hours, not counted as failures
    hol = [dict(r, verdict="NO_TRADE", relay={"ok": True, "paused": False}, td={"ok": True, "minutes": 0, "both": 0})
           if 40 <= i < 70 and r["verdict"] == "OK" else r for i, r in enumerate(good)]
    h = T.report(hol, 14, end)
    assert h["verdict"] == "PASS" and h["market_hours"] == m["market_hours"] - sum(1 for a, b in zip(good, hol) if a is not b)
    # one paused hour fails continuity; a wide median fails agreement; too few hours is not enough data
    paused = [dict(r, relay={"ok": True, "paused": True}) if i == 30 and r["verdict"] == "OK" else r for i, r in enumerate(good)]
    assert T.report(paused, 14, end)["verdict"] == "FAIL"
    wide = [dict(r, td={**r["td"], "hist": [0] * 20 + [60] + [0] * (T.NBINS - 21)}) if r["verdict"] == "OK" else r for r in good]
    w = T.report(wide, 14, end)
    assert w["verdict"] == "FAIL" and "close difference" in w["fails"][0]
    assert T.report(good[:100], 14, end)["verdict"] == "NOT ENOUGH DATA"
    down = [dict(r, relay={"ok": False}, td={**r["td"]}) if i % 50 == 1 and r["verdict"] == "OK" else r for i, r in enumerate(good)]
    assert T.report(down, 14, end)["verdict"] == "FAIL"


def test_fetch_is_polite_and_never_leaks_the_key(monkeypatch):
    monkeypatch.setenv("TWELVEDATA_API_KEY", "SECRETKEY12345")
    calls, slept = [], []
    import urllib.error

    def get(url, timeout=30):
        calls.append(url)
        if "/tape" in url:
            raise OSError("relay down at " + url)
        if "twelvedata" in url:
            raise OSError("refused " + url)                  # an error text that quotes the URL with the key
        if "yahoo" in url:
            return json.dumps(yahoo_json()).encode()
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
    out = T.fetch_all("wss://relay.example/stream", H0, get=get, sleep=slept.append)
    assert out[0] is None and out[2] is None and out[4] is not None and out[6] is None and out[7] == "HTTP 429"
    assert sum("dukascopy" in c for c in calls) == 2 and sum("/tape" in c for c in calls) == 2 and slept == [15, 30], \
        "one retry each after a pause, never more"
    assert sum("twelvedata" in c for c in calls) == 1 and any("range=2d" in c for c in calls if "yahoo" in c)
    assert "SECRETKEY12345" not in json.dumps(out[1::2])
    assert calls[0] == "https://relay.example/tape"


def test_ctrader_is_compared_but_never_judged():
    """The operator's cTrader demo feed (relay/ctrader.js, 2026-12-18): when the relay reports it set up, the hour records
    OANDA vs cTrader and cTrader vs Twelve Data; the verdict and the 14-day pass rule ignore both."""
    tape = relay_tape()
    ct = [[(A0 + 60 * i) * 1000, 1, 1, 1, 4300.0 + i * 0.1 + 0.05 + 0.3] for i in range(60) if i != 9]
    tape["ct"] = {"meta": {"configured": True, "status": "live", "broker": "DemoBroker", "seen": (A0 + 3600) * 1000}, "minutes": ct}
    rec = T.build_record(H0, H0 + timedelta(hours=2), tape, None, td_json(off=0.8), None, None, "x", None, "x")
    assert rec["ct"]["minutes"] == 59 and rec["ct"]["both"] == 59 and rec["ct"]["status"] == "live"
    assert rec["ct"]["close_abs"]["median"] == pytest.approx(0.3) and rec["ct"]["bias"] == pytest.approx(-0.3), "OANDA minus cTrader"
    assert rec["ct_td"]["close_abs"]["median"] == pytest.approx(0.5) and rec["ct_td"]["bias"] == pytest.approx(-0.5), "cTrader minus Twelve Data"
    assert rec["verdict"] == "DIVERGENT", "the verdict is against Twelve Data only, as stated before the first check"
    assert "DemoBroker" not in json.dumps(rec) and "4300" not in json.dumps(rec), "no broker name, no price"
    # not set up: nothing recorded for it
    tape2 = relay_tape(); tape2["ct"] = {"meta": {"configured": False}, "minutes": ct}
    assert "ct" not in T.build_record(H0, H0, tape2, None, td_json(), None, None, "x", None, "x")
    # the 14-day report shows it and judges without it
    end = H0 + timedelta(days=14)
    good = []
    t = end - timedelta(days=14)
    while t < end:
        if T.gold_shut(t):
            good.append(T.build_record(t, t, None, "x", None, "x", None, "x", None, "x"))
        else:
            good.append({"hour": t.strftime("%Y-%m-%dT%H:%MZ"), "market_minutes": 60, "verdict": "OK", "relay": {"ok": True, "paused": False},
                         "td": {"ok": True, "minutes": 60, "both": 60, "hist": [0] * 4 + [60] + [0] * (T.NBINS - 5)},
                         "ct": {"close_abs": {"median": 0.3}}, "ct_td": {"close_abs": {"median": 2.0}}})
        t += timedelta(hours=1)
    m = T.report(good, 14, end)
    assert m["verdict"] == "PASS" and m["ct_hours"] == m["market_hours"] and m["ct_median"] == 0.3 and m["ct_td_median"] == 2.0
    assert "cTrader demo" in T.report_md(m, None)


def test_the_relay_gets_one_retry_and_it_is_recorded():
    import urllib.error
    n = {"tape": 0}

    def flaky(url, timeout=30):
        if "/tape" in url:
            n["tape"] += 1
            if n["tape"] == 1:
                raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
            return json.dumps(relay_tape()).encode()
        raise OSError("off")
    slept = []
    out = T.fetch_all("https://relay.example", H0, get=flaky, sleep=slept.append)
    assert out[0] is not None and out[1] == "HTTP 503" and slept[0] == 15
    rec = T.build_record(H0, H0 + timedelta(hours=2), *out)
    assert rec["relay"]["ok"] and rec["relay"]["first_try"] == "HTTP 503" and rec["relay"]["minutes"] == 60

    def gone(url, timeout=30):
        if "/tape" in url:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        raise OSError("off")
    calls = []
    out = T.fetch_all("https://relay.example", H0, get=lambda u, timeout=30: (calls.append(u), gone(u))[1], sleep=lambda s: None)
    assert out[0] is None and out[1] == "HTTP 404" and sum("/tape" in c for c in calls) == 1, "a 4xx is an answer, not a blip"


def test_a_shut_hour_spends_no_call(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise AssertionError("no network in a shut hour")
    monkeypatch.setattr(T, "fetch_all", boom)
    log = tmp_path / "log.jsonl"
    assert T.main(["check", "--relay", "wss://r.example/stream", "--log", str(log), "--hour", "2026-12-12T14:00Z"]) == 0   # a Saturday
    rec = json.loads(log.read_text().strip())
    assert rec["verdict"] == "CLOSED" and rec["market_minutes"] == 0
    future = (datetime.now(UTC) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:00Z")
    assert T.main(["check", "--relay", "wss://r.example/stream", "--log", str(log), "--hour", future]) == 2
    assert T.main(["check", "--relay", "wss://r.example/stream", "--log", str(log), "--hour", "2026-12-12T14:30Z"]) == 2
    assert len(log.read_text().strip().splitlines()) == 1, "an unfinished or misaligned hour is never logged"


def test_an_hour_already_logged_spends_no_call(monkeypatch, tmp_path):
    """The workflow starts after every site run (four an hour): only the first run that reaches an hour checks it."""
    log = tmp_path / "log.jsonl"
    calls = []
    monkeypatch.setattr(T, "fetch_all", lambda relay, h0: calls.append(h0) or (None, "x", None, "x", None, "x", None, "x"))
    args = ["check", "--relay", "wss://r.example/stream", "--log", str(log), "--hour", "2026-12-15T14:00Z"]
    assert T.main(args) == 0 and len(calls) == 1
    assert T.main(args) == 0 and len(calls) == 1, "the second run of the hour fetches nothing"
    assert len(log.read_text().strip().splitlines()) == 1, "and writes nothing"
    assert T.main(args + ["--force"]) == 0 and len(calls) == 2, "a named re-check (--force) checks it again"
    assert len(log.read_text().strip().splitlines()) == 2
    rec = json.loads(log.read_text().strip().splitlines()[-1])
    assert rec["hour"] == "2026-12-15T14:00Z" and rec["verdict"] == "RELAY_DOWN"


def test_the_workflow_follows_the_site_runs():
    wf = open(os.path.join(os.path.dirname(HERE), ".github", "workflows", "tick-source-check.yml"), encoding="utf-8").read()
    assert "workflow_run:\n    workflows: [quantum-site]\n    types: [completed]" in wf
    assert 'cron: "9 * * * *"' in wf, "GitHub's cron stays as the backup"
    assert '${HOUR:+--hour "$HOUR" --force}' in wf, "only a hand-named hour is re-checked"
    site = open(os.path.join(os.path.dirname(HERE), ".github", "workflows", "quantum-site.yml"), encoding="utf-8").read()
    assert "\nname: quantum-site\n" in site, "workflow_run names the site workflow by its name"


def test_each_redaction_layer_alone(monkeypatch):
    monkeypatch.setenv("TWELVEDATA_API_KEY", "SECRETKEY12345")
    assert "SECRETKEY12345" not in T.redact("bare key in a message: SECRETKEY12345")       # the key's value, wherever it appears
    monkeypatch.delenv("TWELVEDATA_API_KEY")
    assert T.redact("https://api.example/x?apikey=OTHERKEY999&a=1") == "https://api.example/x?apikey=***&a=1"   # any key in a URL


def test_an_unpublished_hour_is_not_retried():
    import urllib.error
    calls, slept = [], []

    def get(url, timeout=30):
        calls.append(url)
        if "dukascopy" in url:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        raise OSError("down")
    out = T.fetch_all("wss://relay.example/stream", H0, get=get, sleep=slept.append)
    assert out[6] is None and out[7] == "HTTP 404"
    assert sum("dukascopy" in c for c in calls) == 1 and 30 not in slept, "only a 429 earns Dukascopy's one retry"
