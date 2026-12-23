"""Audit accuracy, P1 and P2 tools: freeze-key audit, delivery report, mutation runner, forward archive, the pack's wording, the CI files."""
import json
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import delivery_report as DR  # noqa: E402
import forward_archive as FA  # noqa: E402
import freeze_key_audit as FK  # noqa: E402
import metadata_check as MC  # noqa: E402
import run_mutations as RM  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


# ---- freeze_key_audit ----

K1, K2 = "c1:e1", "c2:e2"


def _ledger(tmp_path, live=(), archive=(), h6=()):
    (tmp_path / "holdout" / "archive").mkdir(parents=True, exist_ok=True)
    w = lambda p, x: (tmp_path / p).write_text(json.dumps(x))  # noqa: E731
    w("holdout_manifest.json", {"freeze_key": K2, "engine_version": "v2", "freeze_utc": "2026-11-15T00:00:00+00:00",
                                "history": [{"freeze_key": K1, "engine_version": "v1", "freeze_utc": "2026-10-01T00:00:00+00:00", "ended_utc": "2026-11-15T00:00:00+00:00"}]})
    w("holdout/manifest_h6.json", {"freeze_key": K1 + ":a", "freeze_utc": "2026-10-01T00:00:00+00:00", "history": []})
    w("holdout/1h_treatment.json", list(live))
    w("holdout/archive/1h_treatment.json", list(archive))
    w("holdout/1h_h6.json", list(h6))
    return str(tmp_path)


def _t(key, at):
    return {"freeze_key": key, "entry_time": at + "T00:00:00+00:00", "dir": "LONG"}


def _log(**kw):
    return {"keys": [{"freeze_key": K1, "approval": "Operator: yes"}, {"freeze_key": K2, "approval": "Operator: go"}],
            "closed_arms": {"h6": {"since": "2026-11-15T00:00:00Z", "why": "closed"}}, **kw}


def test_a_clean_ledger_has_no_exception_and_the_closed_arm_is_isolated(tmp_path):
    r = FK.audit(_ledger(tmp_path, [_t(K2, "2026-12-01")], [_t(K1, "2026-10-05")], [_t(K1 + ":a", "2026-10-06")]), _log())
    assert r["problems"] == [] and r["trades"] == 3 and sum(r["explained"].values()) == 1
    f = FK.isolated_file(r, _log())
    assert "Never pool" in f["label"] and [t["entry_time"][:10] for t in f["trades"]] == ["2026-10-06"]


@pytest.mark.parametrize("kw, word", [
    (dict(live=[_t(K1, "2026-10-05")]), "an old key in a live ledger"), (dict(live=[_t(K2, "2026-11-01")]), "before its key started"),
    (dict(archive=[_t(K1, "2026-11-20")]), "after its key ended"), (dict(live=[_t("x:y", "2026-12-01")]), "unknown key"),
    (dict(h6=[_t(K1 + ":b", "2026-10-06")]), "not a key of its arm")])
def test_each_kind_of_wrong_key_is_found(tmp_path, kw, word):
    assert any(word in p for p in FK.audit(_ledger(tmp_path, **kw), _log())["problems"])


def test_a_key_without_a_row_or_an_approval_fails(tmp_path):
    d = _ledger(tmp_path)
    assert "no approval" in FK.audit(d, _log(keys=[{"freeze_key": K1, "approval": "x"}, {"freeze_key": K2, "approval": " "}]))["problems"][0]
    assert "no row" in FK.audit(d, _log(keys=[{"freeze_key": K1, "approval": "x"}]))["problems"][0]


def test_the_committed_key_log_names_the_production_key_and_the_isolated_trades():
    from quantum import holdout
    from quantum.config import Config
    log = json.loads(read("research", "lineage", "freeze_key_log.json"))
    assert log["keys"][-1]["freeze_key"] == holdout.freeze_key(Config()) and all(k["approval"] and k["evidence"] for k in log["keys"])
    iso = json.loads(read("research", "lineage", "h6_pre_f_trades.json"))["trades"]
    assert len(iso) == 15 and {t["freeze_key"].rsplit(":", 1)[1] for t in iso} == {"7c4ac023578836c6"} and max(t["entry_time"] for t in iso) < "2026-11-15T11:46"


# ---- delivery_report ----

def _a(key, t, ok, attempt=1, **kw):
    return {"notif_key": key, "t_run": t, "t": t, "ok": ok, "attempt": attempt, "request": True, "channel": "ntfy", "part": "1/1", "http": 200 if ok else 429, "state": "SERVER_ACCEPTED" if ok else "SEND_FAILED",
            "stream": "sweeps", "event_keys": [f"E:{key}"], "first": "x", "text": "x", **kw}


T0 = 1795391520                                                                 # 2026-11-22 23:52 UTC


def test_one_lost_message_with_two_attempts_is_one_loss():
    rows = [_a("a", T0, True), _a("b", T0, False), _a("b", T0, False, 2, state="RETRY_FAILED"), _a("c", T0 + 60, False), _a("c", T0 + 60, True, 2),
            _a("d", T0 + 3600, True, text="DELIVERY WARNING: 1 alert was NOT delivered\nx")]
    r = DR.report(rows, [{"sent_utc": "2026-11-22T10:00:00Z", "alerts": 2}])
    assert (r["messages"], r["attempts"], r["accepted"], r["lost"], r["retried"], r["saved"], r["duplicates"]) == (4, 6, 3, 1, 2, 1, [])
    assert r["losses"][0]["attempts"] == 2 and r["losses"][0]["warned"] == "2026-11-23 00:52"
    assert r["days"][0]["tests_confirmed"] == 2 and "tests_confirmed" in r["days"][1]
    tr = "\n".join(DR.trace(rows, "2026-11-22T23:52"))
    assert "attempt 2" in tr and "LOST. The phone was told at 2026-11-23 00:52 UTC" in tr


def test_a_message_split_in_parts_is_accepted_only_when_every_part_is():
    m = DR.messages([_a("a", T0, True, part="1/2"), _a("a", T0, False, part="2/2")])[0]
    assert not m["accepted"] and m["partly"]


def test_the_same_event_accepted_twice_is_a_duplicate():
    rows = [_a("a", T0, True), _a("a", T0 + 900, True), _a("b", T0, True, event_keys=["E:a"])]
    assert len(DR.duplicates(DR.messages(rows))) == 2


def test_the_page_never_calls_acceptance_delivery():
    text = read("docs", "DELIVERY_REPORT.md")
    assert '"Accepted by ntfy" is not "delivered to the phone"' in text and "one alert with two refused attempts" in text
    seen = json.loads(read("research", "lineage", "device_confirmations.json"))["confirmations"]
    assert f"{sum(s['alerts'] for s in seen)} test alerts" in text
    assert not re.search(r"ntfy\.sh/\w|topic name is|gold-(main|fast)-", json.dumps(seen) + text)    # a topic name is a password


def test_the_retry_and_the_key_the_report_describes_are_in_the_code():
    from quantum import notify
    assert (notify.RETRY_429_PAUSE_SEC, notify.RETRY_PAUSE_SEC) == (30, 5) and 429 in notify.RETRY_HTTP


# ---- run_mutations ----

def test_every_mutation_tool_is_found_and_dealt_to_exactly_one_shard():
    names = RM.tools()
    assert len(names) >= 24 and "run_mutations" not in names
    dealt = [x for k in range(1, 5) for x in RM.shard(names, k, 4)]
    assert sorted(dealt) == names and set(RM.HEAVIEST) <= set(names)


def test_a_survivor_an_unapplied_mutant_and_a_failed_baseline_fail_the_gate():
    assert RM.verdict(0, "KILLED a\n3 of 3 mutants killed") == "PASS"
    assert RM.verdict(0, "2 of 2 applied mutants killed; not applied: []\nsurvivors: []") == "PASS"
    for text in ("SURVIVED x", "survivors: ['a']", "not applied: ['a']", "BASELINE BROKEN: x", "baseline rc 1"):
        assert RM.verdict(0, text) == "FAIL", text
    assert RM.verdict(1, "3 of 3 mutants killed") == "FAIL"


def test_every_tool_proves_its_tests_pass_on_the_unchanged_copy():
    assert [t for t in RM.tools() if t not in RM.BASELINE and not RM.checks_itself(t)] == []
    assert RM.one_that_changes_nothing([("f", "a", "b", "n"), ("f", "c", "d", "m")], 1, 2) == [("f", "a", "a", "n")]
    assert RM.one_that_changes_nothing({"k": ("a", "b"), "l": ("c", "d")}, 0, 1) == {"k": ("a", "a")}
    assert RM.one_that_changes_nothing({"k": [("a", "b"), ("c", "d")]}, "pairs", None) == {"k": [("a", "a"), ("c", "c")]}


def test_a_broken_baseline_is_caught_on_a_real_tool(tmp_path):
    """pwa_mutation runs in a second: with its first mutant changed into nothing it must report 0 kills."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "audit", "tools", "run_mutations.py"), "--baseline", "pwa_mutation"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    if "NOT RUN: node" in r.stdout:
        pytest.skip("node is not installed")
    assert '"killed": 0' in r.stdout and '"mutants": 1' in r.stdout, r.stdout + r.stderr


def test_the_mutation_run_is_cut_off_from_the_internet():
    assert RM.OFFLINE["HTTPS_PROXY"] == RM.OFFLINE["https_proxy"] == "http://127.0.0.1:9"


# ---- forward_archive ----

def test_the_archive_runs_the_four_forward_tools_on_the_current_key(tmp_path):
    (tmp_path / "holdout_manifest.json").write_text(json.dumps({"freeze_key": K2}))
    c = FA.commands(str(tmp_path), "store", "out")
    assert {v[0] for v in c.values()} >= {"ledger_check", "forward_stats", "exec_sensitivity", "h4_outcome_audit", "ledger_durability", "freeze_key_audit", "delivery_report"}
    assert c["forward_stats"][-1] == K2 and all(os.path.exists(os.path.join(ROOT, "audit", "tools", v[0] + ".py")) for v in c.values())


# ---- the workflows ----

def _wf(name):
    return "\n".join(x for x in read(".github", "workflows", name).splitlines() if not x.lstrip().startswith("#"))


def test_the_quality_gates_are_read_only_and_run_everything():
    w = _wf("quality-gates.yml")
    assert "contents: read" in w and not re.search(r":\s*write\b", w) and "secrets." not in w and "github.token" not in w
    assert "pull_request:" in w and "pull_request_target" not in w and w.count("persist-credentials: false") == w.count("actions/checkout@")
    for x in ("run_mutations.py --shard", "sha256sum -c audit/MANIFEST.sha256", "inventory.py", "trial_merge.py --check", "n_recompute.py", "data_access_check.py", "cost_model.py",
              "metadata_check.py", "ledger_durability.py", "freeze_key_audit.py", "forward_reachability.py", "delivery_report.py"):
        assert x in w, x
    assert "continue-on-error" not in w and "|| true" not in w and w.count("PIPESTATUS[0]") == 1


def test_the_archive_writes_only_its_own_branch_and_never_forces():
    w = _wf("forward-archive.yml")
    assert "schedule:" in w and "secrets." not in w
    pushes = re.findall(r"git push[^\n&;]*", w)
    assert pushes == ["git push -q origin audit-archive "] and "--force" not in w
    assert "github.ref_name == github.event.repository.default_branch" in w
    assert "forward-ledger" not in "".join(pushes) and "forward_archive.py" in w


# ---- the pack ----

def test_the_pack_has_one_date_one_commit_and_no_unsupported_claim(capsys):
    assert MC.main([]) == 0, capsys.readouterr().out


@pytest.mark.parametrize("old, new, word", [
    ("exploratory out-of-sample", "out-of-sample", "without 'exploratory'"), ("| Freeze-key consistency |", "| Key consistency |", "no row Freeze-key consistency"),
    ("## Accuracy status", "The entry rule is validated.\n\n## Accuracy status", "claimed"), ("## Accuracy status", "Commit `505f05ecc`.\n\n## Accuracy status", "earlier pack"),
    ("## Accuracy status", "## Extra\n\n| a | 5 |\n\n## Accuracy status", "no label")])
def test_the_wording_check_finds_each_fault(old, new, word):
    text = read("docs", "AUDIT_PACK.md")
    assert old in text
    assert any(word in b for b in MC.check(text.replace(old, new), MC.facts())), word


def test_the_pack_holds_no_topic_name_or_personal_detail():
    for p in (("docs", "AUDIT_PACK.md"), ("docs", "ACCURACY_REPORT.md"), ("docs", "COSTS.md"), ("docs", "DELIVERY_REPORT.md")):
        assert not re.search(r"gold-(main|fast)-[a-z0-9]|@[a-z0-9-]+\.com", read(*p)), p


def test_production_never_imports_the_new_tools():
    for f in os.listdir(os.path.join(ROOT, "quantum")):
        if f.endswith(".py"):
            assert not re.search(r"^\s*(import|from)\s+.*\b(freeze_key_audit|delivery_report|run_mutations|forward_archive|metadata_check)\b", read("quantum", f), re.M), f
