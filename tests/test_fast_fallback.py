"""The fast topic's fallback (operator 2026-12-13: "I want all the quality alerts to be received there").

ntfy refused 10 of the fast lane's 38 sweeps of 4-11 Dec 2026. For each sweep / C1 entry the website's run sends, it asks
the lane (POST /handoff); when ntfy did not accept it from the lane, the website sends it to the fast topic, once, marked. The
transport is a stand-in: requests.post / get are replaced, so nothing leaves a test (any real request is an error)."""
import json

import pytest

from quantum import notify as N

TOPIC, FAST, LANE, TOK = "main-test-topic-x", "fast-test-topic-y", "https://lane.example", "export-token-z"


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b, self.text = code, body, ""

    def json(self):
        if self._b is None:
            raise ValueError("no body")
        return self._b


@pytest.fixture
def net(monkeypatch):
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "DISCORD_WEBHOOK_URL", "DELIVERY_RETRY", "GITHUB_STEP_SUMMARY", "ALERT_SWEEPS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NTFY_TOPIC", TOPIC)
    monkeypatch.setenv("FAST_NTFY_TOPIC", FAST)
    monkeypatch.setenv("FAST_LANE_URL", LANE + "/")
    monkeypatch.setenv("FAST_EXPORT_TOKEN", TOK)
    W = {"lane": [], "fast": [], "main": [], "lane_answers": [], "fast_codes": []}

    def post(url, data=None, json=None, headers=None, timeout=None):
        if url == f"{LANE}/handoff":
            assert headers["Authorization"] == f"Bearer {TOK}"
            W["lane"].append(json)
            a = W["lane_answers"].pop(0) if W["lane_answers"] else _R(200, {"ok": True, "results": {}})
            if isinstance(a, Exception):
                raise a
            return a
        if url == f"https://ntfy.sh/{FAST}":
            W["fast"].append({"text": data.decode(), "headers": headers})
            return _R(W["fast_codes"].pop(0) if W["fast_codes"] else 200, {"id": "x"})
        if url == f"https://ntfy.sh/{TOPIC}":
            W["main"].append(data.decode())
            return _R(200, {"id": "m"})
        raise AssertionError(f"a real request was attempted: {url}")

    def get(url, timeout=None):
        return _R(200, None)                                # ntfy cache poll: empty

    monkeypatch.setattr(N.requests, "post", post)
    monkeypatch.setattr(N.requests, "get", get)
    monkeypatch.setattr(N, "_sleep", lambda s: None)
    N._DELIVERIES.clear()
    yield W
    N._DELIVERIES.clear()


def _item(key="SWP:1796986800:HI"):
    return {"key": key, "kind": "SWEEP", "t_bar_close": 1796987700, "event": key,
            "title": "FAST GOLD SWEEP (sent by the website): SELL side, wick 3735.11", "lines": ["GOLD SWEEP line 1", "line 2"]}


def _lane(key, state, lane="SEND_FAILED", attempts=5):
    return _R(200, {"ok": True, "results": {key: {"state": state, "lane": lane, "attempts": attempts}}})


def test_off_unless_fully_configured_and_never_the_production_topic(net, monkeypatch):
    assert N.fast_cfg() == {"topic": FAST, "url": LANE, "token": TOK}
    for k in ("FAST_NTFY_TOPIC", "FAST_LANE_URL", "FAST_EXPORT_TOKEN"):
        with monkeypatch.context() as m:
            m.delenv(k)
            assert N.fast_cfg() is None
            assert N.fast_fallback([_item()]) == {}
    monkeypatch.setenv("FAST_NTFY_TOPIC", TOPIC)
    assert N.fast_cfg() is None
    assert net["lane"] == [] and net["fast"] == []


def test_ntfy_accepted_the_lanes_send_nothing_more(net):
    net["lane_answers"] = [_lane("SWP:1796986800:HI", "LANE_ACCEPTED", "SERVER_ACCEPTED", 1)]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "LANE"}
    assert net["lane"] == [{"items": [{"key": "SWP:1796986800:HI", "kind": "SWEEP", "t_bar_close": 1796987700}]}]
    assert net["fast"] == []


def test_refused_by_ntfy_on_the_lane_sent_from_the_website_once_marked(net):
    net["lane_answers"] = [_lane("SWP:1796986800:HI", "HANDED_OFF")]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "SENT"}
    assert len(net["fast"]) == 1 and net["main"] == []
    m = net["fast"][0]
    assert m["text"].split("\n") == ["Sent by the website: ntfy refused the fast lane's 5 attempts.", "GOLD SWEEP line 1", "line 2"]
    assert m["headers"]["Title"] == "FAST GOLD SWEEP (sent by the website): SELL side, wick 3735.11"
    assert m["headers"]["Priority"] == "high" and m["headers"]["Tags"].startswith("xf-")
    recs = [r for r in N._DELIVERIES if r.get("stream") == N.FAST_STREAM]
    assert len(recs) == 1 and recs[0]["channel"] == N.FAST_CHANNEL and recs[0]["final_state"] == N.FINAL_OK
    assert recs[0]["status"]["SENT_TO_NTFY"] == "YES"


def test_a_key_the_lane_never_had_and_an_unanswered_key_are_sent(net):
    net["lane_answers"] = [_R(200, {"ok": True, "results": {"A": {"state": "HANDED_OFF", "lane": "NONE", "attempts": 0}}})]
    out = N.fast_fallback([_item("A"), _item("B")])
    assert out == {"A": "SENT", "B": "SENT"}
    first = [m["text"].split("\n")[0] for m in net["fast"]]
    assert first == ["Sent by the website: the fast lane did not send this alert.",
                     "Sent by the website: the fast lane could not be asked (no answer for this alert); if its alert already arrived, this is a repeat."]


def test_busy_lane_is_asked_again_then_answers(net):
    net["lane_answers"] = [_R(409, {"busy": True}), _R(409, {"busy": True}), _lane("SWP:1796986800:HI", "HANDED_OFF", "RETRY_PENDING", 3)]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "SENT"}
    assert len(net["lane"]) == 3
    assert net["fast"][0]["text"].startswith("Sent by the website: ntfy refused the fast lane's 3 attempts.")


def test_unreachable_lane_fails_open_marked_as_a_possible_repeat(net):
    net["lane_answers"] = [N.requests.exceptions.ConnectionError("down")]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "SENT"}
    assert net["fast"][0]["text"].startswith("Sent by the website: the fast lane could not be asked (ConnectionError); if its alert "
                                             "already arrived, this is a repeat.")
    net["lane_answers"] = [_R(409, {})] * N.FAST_HANDOFF_TRIES
    N.fast_fallback([_item("C")])
    assert net["fast"][-1]["text"].startswith("Sent by the website: the fast lane could not be asked (the lane stayed busy")


def test_a_refused_fast_send_is_retried_once_and_recorded_as_failed(net):
    net["lane_answers"] = [_lane("SWP:1796986800:HI", "HANDED_OFF")]
    net["fast_codes"] = [429, 429]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "RETRY_FAILED"}
    assert len(net["fast"]) == 2
    recs = [r for r in N._DELIVERIES if r.get("stream") == N.FAST_STREAM]
    assert [r["attempt"] for r in recs] == [1, 2] and all(r["final_state"] == "RETRY_FAILED" for r in recs)


def test_no_secret_in_any_record(net):
    net["lane_answers"] = [N.requests.exceptions.ConnectionError(f"https://ntfy.sh/{FAST} token {TOK}")]
    net["fast_codes"] = [500, 500]
    N.fast_fallback([_item()])
    blob = json.dumps(N._DELIVERIES)
    assert FAST not in blob and TOK not in blob


def _sweep_state(stage_due):
    rec = {"id": "SWP:1796986800:HI", "t": 1796986800, "t_close": 1796987700, "side": 1, "dir": -1, "ref": 3733.71, "ref_kind": "SWH",
           "ref_tf": "15m", "wick": 3735.11, "close": 3732.95, "levels": [], "atr": 9.4, "sess": "LONDON",
           "stages": {}, "phone": {}, "res": {}}
    return {"brk": {"sw": {rec["id"]: rec}}}, [{"id": rec["id"], "stage": s, "ev": rec, "t_close": 1796987700} for s in stage_due]


def test_sweeps_run_hands_over_the_sweep_stage_only_and_only_once(net, monkeypatch):
    state, due = _sweep_state(["SWEEP"])
    monkeypatch.setattr(N.sweeps, "scan", lambda *a, **k: due)
    monkeypatch.setattr(N.sweeps, "watch", lambda *a, **k: {})
    monkeypatch.setattr(N.sweeps, "snapshot", lambda *a, **k: {})
    monkeypatch.setattr(N.sweeps, "message", lambda ev, stage, *a: [f"GOLD {stage}", "detail"])
    net["lane_answers"] = [_lane("SWP:1796986800:HI", "HANDED_OFF")]
    N.sweeps_run(state, {}, 1796987950, 0.0)
    rec = state["brk"]["sw"]["SWP:1796986800:HI"]
    assert rec["phone"]["SWEEP"] == "SENT" and rec["fast"] == "SENT"
    assert len(net["main"]) == 1 and len(net["fast"]) == 1
    assert net["fast"][0]["text"].split("\n")[1:3] == ["GOLD SWEEP", "detail"]
    # the next stage of the same sweep, or the same sweep again: never handed over a second time
    _, due2 = _sweep_state(["MOVE10"])
    due2[0]["ev"] = rec
    monkeypatch.setattr(N.sweeps, "scan", lambda *a, **k: due2 + due)
    N.sweeps_run(state, {}, 1796988850, 0.0)
    assert len(net["lane"]) == 1 and len(net["fast"]) == 1


def test_a_fallback_failure_never_stops_the_sweep_alerts(net, monkeypatch):
    state, due = _sweep_state(["SWEEP"])
    monkeypatch.setattr(N.sweeps, "scan", lambda *a, **k: due)
    monkeypatch.setattr(N.sweeps, "watch", lambda *a, **k: {})
    monkeypatch.setattr(N.sweeps, "snapshot", lambda *a, **k: {})
    monkeypatch.setattr(N.sweeps, "message", lambda ev, stage, *a: [f"GOLD {stage}"])

    def boom(items):
        raise RuntimeError("x")
    monkeypatch.setattr(N, "fast_fallback", boom)
    block, sent = N.sweeps_run(state, {}, 1796987950, 0.0)
    assert block["ok"] is True and sent and sent[0]["sent"]
    assert len(net["main"]) == 1


def test_a_lane_without_the_handoff_endpoint_sends_nothing(net):
    """Before the fast lane is redeployed its /handoff answers 404: ntfy may have accepted the lane's
    send, so nothing is sent (a duplicate of every accepted sweep would follow otherwise)."""
    net["lane_answers"] = [_R(404, {"ok": False})]
    assert N.fast_fallback([_item()]) == {"SWP:1796986800:HI": "LANE_NO_HANDOFF"}
    assert net["fast"] == []
