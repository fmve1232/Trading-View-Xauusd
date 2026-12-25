"""Amendment K (audit/PREREGISTRATION.md): which records count, no result before 100, the arithmetic, Holm, the deadline."""
import datetime as dt
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import amendment_k_read as K  # noqa: E402

S, H, DAY = K.START, 3600, 86400
BEFORE, AFTER = dt.datetime(2027, 6, 30, 23, 59, tzinfo=dt.timezone.utc).timestamp(), dt.datetime(2027, 7, 1, tzinfo=dt.timezone.utc).timestamp()


def row(rid, kind="sweep", tf="15m", t=S, final=True, seen=None, **rec):
    iso = dt.datetime.fromtimestamp(t + 60 if seen is None else seen, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = {"close": 4000.0, "wick": 3990.0, "phone": {"SWEEP": "SENT"}, "res": {"10": ["TP", t + H]}} if kind == "sweep" else {}
    return {"rid": f"{kind}|{rid}", "kind": kind, "tf": tf, "t_close": t, "final": final, "first_seen_utc": iso, "logged_utc": iso, "record": {"id": rid, "t_close": t, **base, **rec}}


def entry(res="TP", ready=True, fill=4000.0, stop=4008.0, t=S + H):
    return {"ready": ready, "fill": {"t": t, "px": fill} if fill else None, "stop": stop, "res": {"10": [res, t + H] if res else None}}


def ledger(tmp_path, rows):
    (tmp_path / "outcomes").mkdir(exist_ok=True)
    (tmp_path / "outcomes" / "2026-12-24.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return str(tmp_path)


def many(n, won, tf="15m", per_day=5, t0=K.holidays.epoch("2027-01-04T01:00Z"), prefix="s"):       # after the holidays, which do not count
    """n sweeps, won(i) says which reach +$10 first, per_day a day from t0."""
    return [row(f"{prefix}{i}", tf=tf, t=t0 + (i // per_day) * DAY + (i % per_day) * H,
                res={"10": ["TP" if won(i) else "SL", t0 + (i // per_day) * DAY + (i % per_day) * H + 900]}) for i in range(n)]


def test_only_the_registered_records_count(tmp_path):
    rows = [row("ok"), row("ok", res={"10": ["SL", S + H]}),                                      # only an id's first final line
            row("running", final=False), row("watching", final=False, res={"10": None}), row("before", t=S - 1), row("late", phone={"SWEEP": "LATE"}), row("a5", a5=True),
            row("undecided", res={"10": None}), row("old", seen=S + 5 * DAY + 60), row("hour", tf="1h"), row("four", tf="4h"),
            {**row("setup"), "kind": "setup"},
            row("b", "breakout", "30m", shadow={"E1": entry(), "E2": entry(ready=False)}), row("nofill", "breakout", "30m", shadow={"E1": entry(fill=None)}),
            row("amb", "breakout", "4h", shadow={"E1": entry(None), "E2": entry("AMBIGUOUS")})]
    neither: dict = {}
    d = ledger(tmp_path, rows)
    got = {(e["test"], e["id"].split("|")[1], e["won"], e["d"]) for e in K.entries(d, neither)}
    assert got == {(("sweep", "15m"), "ok", True, 10.0), (("sweep", "15m"), "running", True, 10.0), (("sweep", "1h with 4h"), "hour", True, 10.0), (("sweep", "1h with 4h"), "four", True, 10.0),
                   (("E1", "30m"), "b", True, 8.0), (("E2", "1h with 4h"), "amb", False, 8.0)}
    assert neither == {("sweep", "15m"): 1, ("E1", "1h with 4h"): 1}          # "undecided" and the E1 of "amb": shown, not counted


def test_nothing_but_a_count_is_shown_before_100(tmp_path, capsys):
    d = ledger(tmp_path, many(99, lambda i: True))
    r = K.report(d, S + 40 * DAY)
    assert all(x["result"] is None and x["sensitivity"] is None for x in r["tests"]) and r["tests"][0]["decided"] == 99
    K.main(["--ledger", d])
    out = capsys.readouterr().out
    assert "  99 of 100  COLLECTING" in out and "mean" not in out and "+$10 first" not in out


def test_the_first_100_by_decision_time_are_read_and_later_ones_change_nothing(tmp_path):
    first = many(100, lambda i: i % 3 > 0)
    a = K.report(ledger(tmp_path, first), S + 60 * DAY)["tests"][0]
    b = K.report(ledger(tmp_path, first + many(80, lambda i: False, t0=S + 50 * DAY, prefix="z")), S + 90 * DAY)["tests"][0]
    assert a == b and a["decided"] == a["result"]["n"] == 100 and a["result"]["days"] == 20 and a["result"]["won"] == 66


def test_the_result_is_net_of_the_cost_and_a_tie_is_a_loss():
    assert K.net_r(True, 8.0, 0.4) == pytest.approx(9.6 / 8) and K.net_r(False, 8.0, 0.4) == pytest.approx(-8.4 / 8)
    rows = [{"won": i % 2 == 0, "d": 10.0, "t_entry": S + H + i * DAY} for i in range(10)]
    x = K.evaluate(rows)
    cost = sum(K.CM.cost("screen_x1", e["t_entry"]) for e in rows) / 10
    assert cost > 0 and x["mean_r"] == pytest.approx(-cost / 10) and x == K.evaluate(rows)
    assert x["mean_usd"] == pytest.approx(-cost) and K.evaluate(rows, "zero")["mean_r"] == pytest.approx(0)
    assert all(K.CM.cost("screen_x1", S + h * H) > 0 for h in range(24))


def test_the_interval_resamples_days_not_records():
    """Ten records of one day that share their result are one piece of evidence, not ten."""
    same = [{"won": d % 5 != 0, "d": 10.0, "t_entry": S + H + d * DAY + i} for d in range(10) for i in range(10)]
    apart = [{"won": (d * 10 + i) % 5 != 0, "d": 10.0, "t_entry": S + H + d * DAY + i} for d in range(10) for i in range(10)]
    a, b = K.evaluate(same, "zero"), K.evaluate(apart, "zero")
    assert a["mean_r"] == pytest.approx(b["mean_r"]) and a["hi"] - a["lo"] > 5 * (b["hi"] - b["lo"])


def _read(**p):
    """tests by index -> p; an interval above zero unless p is 0.05 or more."""
    out = {t: None for t in K.TESTS}
    for k, v in p.items():
        out[K.TESTS[int(k[1:])]] = {"p": v, "lo": 0.1 if v < 0.05 else -0.1}
    return out


def test_holm_over_the_nine_tests():
    v = K.verdicts(_read(t0=0.004, t1=0.02, t2=0.3), past=False)
    assert [v[t] for t in K.TESTS[:4]] == ["SUPPORTED", "HOLM PENDING", "NOT SUPPORTED", "COLLECTING"]
    v = K.verdicts(_read(t0=0.004, t1=0.02, t2=0.3), past=True)
    assert [v[t] for t in K.TESTS[:4]] == ["SUPPORTED", "NOT SUPPORTED", "NOT SUPPORTED", "INSUFFICIENT"]
    v = K.verdicts(_read(t0=0.004, t1=0.006), past=True)                         # 0.006 < 0.05 / 8: the second step of Holm
    assert v[K.TESTS[1]] == "SUPPORTED"
    x = _read(t0=0.001)
    x[K.TESTS[0]]["lo"] = 0.0                                                   # the interval has to be above zero as well
    assert K.verdicts(x, past=True)[K.TESTS[0]] == "NOT SUPPORTED"
    assert len(K.TESTS) == 9


def test_the_deadline(tmp_path):
    d = ledger(tmp_path, many(99, lambda i: True) + [row("too late", t=int(AFTER) - 60, res={"10": ["TP", int(AFTER) + 60]})])
    before, after = K.report(d, BEFORE)["tests"][0], K.report(d, AFTER)["tests"][0]
    assert before["verdict"] == "COLLECTING" and after["verdict"] == "INSUFFICIENT" and after["decided"] == 99 and after["result"] is None


def test_records_of_an_exchange_holiday_do_not_count(tmp_path):
    """Correction K6: Twelve Data's carried quotes after the early close of 24 December 2026 are not a market."""
    x = K.holidays.epoch("2026-12-24T18:45Z")
    rows = [row("last real bar", t=x, res={"10": ["TP", x]}), row("shut", t=x + 900), row("decided while shut", t=x - H),
            row("reopened", t=K.holidays.epoch("2026-12-27T23:15Z"))]
    rows[2]["record"]["res"]["10"][1] = x + H
    neither: dict = {}
    got = [e["id"].split("|")[1] for e in K.entries(ledger(tmp_path, rows + [row("shut, undecided", t=x + 1800, res={"10": None})]), neither)]
    assert got == ["last real bar", "reopened"] and neither == {}


def test_the_registration_and_the_code_agree():
    text = open(os.path.join(ROOT, "audit", "PREREGISTRATION.md"), encoding="utf-8").read().split("## Amendment K", 1)[1]
    assert dt.datetime.fromtimestamp(K.START, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") in text and "30 June 2027" in text and K.DEADLINE == dt.date(2027, 6, 30)
    prop = open(os.path.join(ROOT, "docs", "PROPOSED_AMENDMENT_K.md"), encoding="utf-8").read()
    rules = prop.split("## The proposal\n", 1)[1].split("**K5.", 1)[0].strip()
    assert rules in text                                                        # what the operator approved, word for word
    w7 = json.load(open(os.path.join(ROOT, "research", "registrations", "B31b-W7.json"), encoding="utf-8"))
    assert [a["id"] for a in w7["amendments"]][-2:] == ["A7", "A8"] and all("Amendment K" in a["change"] for a in w7["amendments"][-2:])
