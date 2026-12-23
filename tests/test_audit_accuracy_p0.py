"""Audit accuracy, P0 tools: merged trial ledger and N, data access log, cost model, forward reachability, ledger durability."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import cost_model as CM  # noqa: E402
import data_access_check as DA  # noqa: E402
import forward_reachability as FR  # noqa: E402
import ledger_durability as LD  # noqa: E402
import n_recompute as NR  # noqa: E402
import trial_count as TC  # noqa: E402
import trial_merge as TM  # noqa: E402

DAY = 86400


def git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *a], cwd=cwd, check=True, capture_output=True)


def commit(cwd, files, msg="x"):
    for p, text in files.items():
        f = cwd / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", msg)


# ---- trial_merge / trial_count ----

@pytest.fixture
def two_branches(tmp_path, monkeypatch):
    a = {"study": "B1", "id": "r1", "partition": "development", "utc": "2026-11-01T00:00:00", "n": 50, "net_r": 0.1, "net_r_ci95": [-0.1, 0.3]}
    b = {"study": "B2", "id": "r2", "partition": "development", "utc": "2026-11-02T00:00:00", "n": 40, "mean_net_r": -0.2, "t": -1.5}
    c = {"study": "B26", "id": "map", "partition": "development", "utc": "2026-11-03T00:00:00", "n": 10}
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, {"research/trials.jsonl": json.dumps(a) + "\n"})
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(tmp_path, "checkout", "-q", "-b", "other")
    commit(tmp_path, {"research/trials.jsonl": "".join(json.dumps(x) + "\n" for x in (a, b, c))})
    git(tmp_path, "update-ref", "refs/remotes/origin/other", "HEAD")
    monkeypatch.setattr(TM, "ROOT", str(tmp_path))
    return tmp_path, (a, b, c)


def test_the_merge_keeps_one_line_a_record_with_every_branch_that_holds_it(two_branches):
    out = TM.collect()
    assert [(x["study"], x["class"]) for x in out] == [("B1", "test"), ("B2", "test"), ("B26", "descriptive")]
    assert out[0]["branches"] == ["main", "other"] and out[1]["branches"] == ["other"]
    assert out[0]["src"] == hashlib.sha1(json.dumps(two_branches[1][0]).encode()).hexdigest()
    assert out[0]["z_net"] == pytest.approx(0.1 / (0.4 / 3.919928)) and out[1]["z_net"] == -1.5
    assert TC.count(out)["N"] == 2


def test_the_merge_only_appends_and_check_finds_a_missing_record(two_branches, monkeypatch, capsys):
    out = two_branches[0] / "merged.jsonl"
    monkeypatch.setattr(sys, "argv", ["trial_merge.py", "--out", str(out)])
    assert TM.main() == 0
    first = out.read_text()
    assert TM.main() == 0 and out.read_text() == first                      # nothing new: nothing is written
    git(two_branches[0], "checkout", "-q", "-b", "third")
    commit(two_branches[0], {"research/trials.jsonl": json.dumps({"study": "B9", "id": "new", "utc": "2026-11-04T00:00:00"}) + "\n"})
    git(two_branches[0], "update-ref", "refs/remotes/origin/third", "HEAD")
    monkeypatch.setattr(sys, "argv", ["trial_merge.py", "--out", str(out), "--check"])
    assert TM.main() == 1 and "missing: B9 new" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["trial_merge.py", "--out", str(out)])
    assert TM.main() == 0 and out.read_text().startswith(first) and len(out.read_text().splitlines()) == 4


def test_a_rule_logged_twice_on_the_same_data_counts_once():
    x = {"study": "B1", "mechanism": "r", "partition": "development", "class": "test", "utc": "2026-11-01", "src": "a", "z_net": 1.0, "z_random": None, "split_from": None}
    assert TC.count([x, {**x, "class": "reanalysis"}, {**x, "class": "rerun"}])["N"] == 1


def test_the_committed_ledger_holds_every_line_of_this_branch_and_its_count():
    lines = TM.read()
    assert [x["seq"] for x in lines] == list(range(1, len(lines) + 1))
    src = {x["src"] for x in lines}
    with open(os.path.join(ROOT, "research", "trials.jsonl"), encoding="utf-8") as f:
        mine = {hashlib.sha1(x.strip().encode()).hexdigest() for x in f if x.strip()}
    assert mine <= src                                                       # a new trial must be merged before it is reported
    c = TC.count(lines)
    assert c["N"] == sum(x["class"] == "test" for x in lines) >= 4501 and sum(c["by_class"].values()) == len(lines)
    assert len({TM.key(x) for x in lines}) == len(lines)


# ---- n_recompute ----

def test_the_luck_of_the_search_matches_a_simulation():
    z = np.random.default_rng(1).standard_normal((4000, 1000)).max(1).mean()
    assert abs(NR.emax(1000) - z) < 0.03
    assert NR.emax(1) == 0.0 and NR.dsr(NR.emax(500), 500) == pytest.approx(0.5)
    assert NR.dsr(2.5, 4501) < NR.dsr(2.5, 10)                                # more tries, less credit


def test_the_n_page_is_current_and_no_rule_passes_the_programme_line(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["n_recompute.py"])
    assert NR.main() == 0, capsys.readouterr().out
    text = open(os.path.join(ROOT, NR.DOC), encoding="utf-8").read()
    assert f"**{TC.count(TM.read())['N']:,}**" in text and "Rules above that line: **0**" in text


# ---- data_access_check ----

def test_every_read_is_logged_and_the_page_is_current(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["data_access_check.py"])
    assert DA.main() == 0, capsys.readouterr().out


def _log():
    return {"periods": {"DEV": {}, "VAL": {}, "FWD": {}}, "shared_modules": ["harness.py"], "branch_only_registrations": [], "branch_only_modules": [],
            "studies": [{"study": "B1", "ledger_names": ["B1"], "reads": ["DEV"], "registrations": ["B1.json"], "modules": ["b1.py"], "first_utc": "2026-11-01"}]}


def test_the_access_check_finds_each_kind_of_missing_entry():
    ok = [{"study": "B1", "partition": "development"}]
    run = lambda log, t=ok, r=("B1.json",), m=("b1.py", "harness.py"): DA.check(log, t, list(r), list(m))  # noqa: E731
    assert run(_log()) == []
    assert "does not name VAL" in run(_log(), ok + [{"study": "B1", "partition": "validation"}])[0]
    assert "has no entry" in run(_log(), ok + [{"study": "NEW", "partition": "development"}])[0]
    assert "registration NEW.json" in run(_log(), r=("B1.json", "NEW.json"))[0]
    assert "module quantum/research/new.py" in run(_log(), m=("b1.py", "harness.py", "new.py"))[0]
    late = _log()
    late["studies"][0].update(first_utc="2026-12-23T00:00:00", reads=["DEV", "VAL"])
    assert "without an approval" in run(late)[0]
    late["studies"][0]["approved"] = "Operator, 2026-12-23: yes"
    assert run(late) == []


# ---- cost_model ----

def test_the_cost_page_is_current_and_keeps_its_assumed_labels(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["cost_model.py"])
    assert CM.main() == 0, capsys.readouterr().out
    text = open(os.path.join(ROOT, CM.DOC), encoding="utf-8").read()
    fields = [x for x in text.split("## Fields")[1].split("**The two spread")[0].splitlines() if x.startswith("| ") and "Field | Value" not in x]
    assert len(fields) == 12 and all(("MEASURED" in x) != ("ASSUMED" in x) for x in fields)
    assert sum("ASSUMED" in x for x in fields) == 2 and "What the assumed fields could change" in text


def test_the_cost_follows_the_hour_and_its_multiple():
    at = lambda h: 1_797_897_600 + h * 3600  # noqa: E731                       # 2026-12-22 00:00 UTC
    fixed = 0.0016 / 100 * 4000 + 0.20 + 0.07
    assert CM.cost("screen_x1", at(12)) == pytest.approx(0.37 + fixed) and CM.cost("screen_x1", at(20)) == pytest.approx(0.80 + fixed)
    assert CM.cost("screen_x2", at(3)) == pytest.approx(2 * CM.cost("screen_x1", at(3)))
    assert CM.cost("screen_slip0", at(3)) == pytest.approx(CM.cost("screen_x1", at(3)) - 0.20)
    assert (CM.cost("engine_old", 0), CM.cost("engine_now", 0), CM.cost("zero", 0)) == (0.77, 0.83, 0.0)
    assert CM.cost("m1_x1", at(12)) < CM.cost("screen_x1", at(12))
    from quantum.config import Config
    c = Config()                                                               # the frozen engine's own constants
    assert c.spread_cost + 2 * c.slippage_pts + c.commission_l / 100 == pytest.approx(CM.cost("engine_now", 0))


def test_the_break_even_multiple_is_interpolated():
    row = {"trades": 10, "zero": 1.0, "screen_x0.5": 0.5, "screen_x1": 0.0, "screen_x1.5": -0.5, "screen_x2": -1.0}
    assert CM.crossing([row]) == pytest.approx(1.0)
    assert CM.crossing([{**row, "zero": -0.1}]) is None
    assert math.isinf(CM.crossing([{**row, "screen_x1": 0.4, "screen_x1.5": 0.3, "screen_x2": 0.2}]))


# ---- forward_reachability ----

def test_trading_days_skip_the_weekend_both_ways():
    fri = 1_797_552_000                                                        # Friday 2026-12-18 00:00 UTC
    assert FR.trading_days(fri, fri + 3 * DAY) == pytest.approx(1.0)
    assert FR.trading_days(fri, fri + 7 * DAY) == pytest.approx(5.0)
    assert FR.add_trading_days(fri + DAY / 2, 1.0) == pytest.approx(fri + 3.5 * DAY)
    assert FR.trading_days(fri, FR.add_trading_days(fri, 12.25)) == pytest.approx(12.25)


def test_the_projection_brackets_the_simple_rate_and_is_repeatable():
    now = 1_797_811_200.0                                                      # Monday 2026-12-21 00:00 UTC
    p = FR.project(50, 25, 100, now)
    assert p == FR.project(50, 25, 100, now) and p["lo"] < p["median"] < p["hi"]
    assert FR.trading_days(now, p["median"]) == pytest.approx(25, abs=1.5)      # the same rate again
    wide = FR.project(5, 2.5, 100, now)
    assert (wide["hi"] - wide["lo"]) / DAY > (p["hi"] - p["lo"]) / DAY           # fewer results, a wider range
    assert FR.project(100, 25, 100, now)["need"] == 0


def _row(rid, kind, tf, t_close, first, final=True, **rec):
    r = {"id": rid, "t_close": t_close, **rec}
    return {"rid": f"{kind}|{rid}", "kind": kind, "tf": tf, "t_close": t_close, "final": final, "first_seen_utc": first, "logged_utc": first, "record": r}


def test_only_live_first_final_records_count(tmp_path):
    t, on = 1_797_897_600, "2026-12-22T00:10:00Z"
    ok = {"res": {"10": ["TP", 1]}, "phone": {"SWEEP": "SENT"}}
    x = {"ready": True, "res": {"10": ["SL", 1]}}
    rows = [_row("a", "sweep", "4h", t, on, final=False, res={}, phone={"SWEEP": "SENT"}), _row("a", "sweep", "4h", t, on, **ok),
            _row("a", "sweep", "4h", t, on, **ok),                               # a re-created copy
            _row("late", "sweep", "4h", t, on, res=ok["res"], phone={"SWEEP": "LATE"}),
            _row("old", "sweep", "4h", t - 6 * DAY, on, **ok), _row("a5", "sweep", "4h", t, on, a5=True, **ok),
            _row("b", "breakout", "1h", t, on, shadow={"E1": x, "E2": {**x, "ready": False}}),
            _row("c", "breakout", "1h", t, on, shadow={"E1": {**x, "res": {"10": None}}}),
            {"rid": "setup|1", "kind": "setup", "tf": "15m", "t_close": t, "final": True, "first_seen_utc": on, "logged_utc": on, "record": {"id": 1}}]
    (tmp_path / "outcomes").mkdir()
    (tmp_path / "outcomes" / "2026-12-22.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert FR.counts(str(tmp_path)) == {("sweep", "W7", "4h"): 1, ("sweep", "A5", "4h"): 1, ("sweep", "excluded", "4h"): 2, ("E1", "W7", "1h"): 1}


def test_the_reachability_page_reads_no_result():
    src = open(os.path.join(ROOT, "audit", "tools", "forward_reachability.py"), encoding="utf-8").read()
    assert '"SL"' not in src.replace('("TP", "SL", "BOTH")', "") and "wilson" not in src.lower()
    text = open(os.path.join(ROOT, "docs", "FORWARD_REACHABILITY.md"), encoding="utf-8").read()
    for want in ("| 4h |", "| 1h |", "The primary decision", "PROPOSED_AMENDMENT_K"):
        assert want in text
    k = open(os.path.join(ROOT, "docs", "PROPOSED_AMENDMENT_K.md"), encoding="utf-8").read()
    assert "APPROVED by the operator on 23 December 2026" in k and "Not approved" not in k


# ---- ledger_durability ----

def _trade(i, key="k1", **kw):
    return {"freeze_key": key, "entry_time": f"2026-12-{i:02d}", "dir": "LONG", "open": False, **kw}


@pytest.fixture
def ledger(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, {"outcomes/d.jsonl": '{"a":1}\n', "holdout/1h_h4.json": json.dumps([_trade(1), _trade(2, open=True)]),
                      LD.SETUP: json.dumps({"setups": [{"id": 1}, {"id": 2}]})})
    commit(tmp_path, {"outcomes/d.jsonl": '{"a":1}\n{"a":2}\n', "holdout/1h_h4.json": json.dumps([_trade(3, "k2")]),
                      "holdout/archive/1h_h4.json": json.dumps([_trade(1)]), LD.SETUP: json.dumps({"setups": [{"id": 2}, {"id": 3}]})})
    return tmp_path


def test_appends_and_moves_to_the_archive_lose_nothing(ledger):
    r = LD.walk("main", None, str(ledger))
    assert (r["commits"], r["lost"], r["trades_moved_to_archive"], r["setups_dropped_by_the_500_cap"]) == (2, [], 1, 1)
    assert [x["id"] for x in LD.recover_setups("main", str(ledger))] == [1, 2, 3]


@pytest.mark.parametrize("files, word", [({"outcomes/d.jsonl": '{"a":1}\n{"a":9}\n'}, "older lines changed"), ({"outcomes/d.jsonl": '{"a":2}\n'}, "older lines changed"),
                                         ({"holdout/archive/1h_h4.json": "[]"}, "in neither the live file nor the archive"), ({"holdout/1h_h4.json": "[]"}, "in neither")])
def test_a_changed_line_or_a_vanished_trade_is_found(ledger, files, word):
    commit(ledger, files)
    r = LD.walk("main", None, str(ledger))
    assert len(r["lost"]) == 1 and word in r["lost"][0]


def test_a_deleted_log_file_is_found(ledger):
    git(ledger, "rm", "-q", "outcomes/d.jsonl")
    git(ledger, "commit", "-q", "-m", "x")
    assert "older lines changed or removed" in LD.walk("main", None, str(ledger))["lost"][0]


def test_the_recovered_setups_are_complete():
    with open(os.path.join(ROOT, "research", "lineage", "setups_recovered_2026-12-22.jsonl"), encoding="utf-8") as f:
        ids = [json.loads(x)["id"] for x in f]
    assert ids == list(range(1, 591))


# ---- governance: the documents and the wall between tools and production ----

def test_amendment_j_marks_every_read_period_contaminated():
    text = open(os.path.join(ROOT, "audit", "PREREGISTRATION.md"), encoding="utf-8").read().split("## Amendment J")[1]
    log = DA.load()
    n = lambda c: sum(c in e["reads"] for e in log["studies"])  # noqa: E731
    assert f"| Validation, 24 Jan 2023 to 1 Jul 2024 | {n('VAL')} |" in text and f"| Holdout, 1 Jul 2024 to 1 Jan 2026 | {n('HOLD')} |" in text
    assert f"| 2026 up to each study (never sealed) | {n('Y2026')} |" in text
    assert f"| {n('H1015')}, {n('H1617')}, {n('H1819')} and {n('T2026')} |" in text


def test_production_never_imports_the_audit_tools():
    names = "trial_merge|trial_count|data_access_check|cost_model|n_recompute|w_series_weekly|forward_reachability|ledger_durability"
    for d in ("quantum",):
        for f in os.listdir(os.path.join(ROOT, d)):
            if f.endswith(".py"):
                assert not re.search(rf"^\s*(import|from)\s+.*\b({names})\b", open(os.path.join(ROOT, d, f), encoding="utf-8").read(), re.M), f
