"""QPEE-CF1 Part A data diagnosis (quantum/research/qpee_cf1_gaps.py) on synthetic data only: an hour counts as having
ticks only when its hour file exists and is not empty; per-month hour counts and the UTC hours without ticks; the gap
hours in the 24 hours after an event bar's close; the events are Part A's (same detectors, same exclusions) and no
outcome is ever simulated; the check against the committed Part A result."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_cf1 as C
from quantum.research import qpee_cf1_gaps as G
from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D
from tests.test_qpee_cf1 import synthetic_cache
from tests.test_qpee_sw1 import ms, write_ticks

UTC = "UTC"


def test_an_empty_or_missing_hour_file_has_no_ticks(tmp_path):
    cache = str(tmp_path / "c")
    t = np.arange(ms("2021-03-09 10:00"), ms("2021-03-09 12:00"), 5000)
    write_ticks(cache, t, np.full(len(t), 1700.0), np.full(len(t), 1700.3))
    empty = D.path_for(cache, pd.Timestamp("2021-03-09 13:00", tz=UTC))
    os.makedirs(os.path.dirname(empty), exist_ok=True)
    open(empty, "wb").close()                                         # what the HistData loader writes for an hour without ticks
    ht = G.hour_table(cache, "2021-03-09", "2021-03-09")
    assert ht.loc["2021-03-09 10:00", "ticks"] and ht.loc["2021-03-09 11:00", "ticks"]
    assert not ht.loc["2021-03-09 13:00", "ticks"]                    # the file exists but is empty
    assert not ht.loc["2021-03-09 14:00", "ticks"]                    # no file
    assert int(ht["ticks"].sum()) == 2 and len(ht) == 24
    mh = G.month_hours(ht, ["2021-03"])["2021-03"]
    assert mh["calendar_hours"] == 24 and mh["hours_with_ticks"] == 2 and mh["share"] == round(2 / 24, 4)
    assert mh["no_tick_hours_by_utc_hour"][10] == 0 and mh["no_tick_hours_by_utc_hour"][13] == 1
    assert sum(mh["no_tick_hours_by_utc_hour"]) == 22


def test_gap_hours_after_count_only_the_horizon_and_the_trading_calendar():
    hrs = D.trading_hours("2021-03-08", "2021-03-12")
    ht = pd.DataFrame({"ticks": np.ones(len(hrs), bool)}, index=hrs)
    ht.loc["2021-03-09 03:00":"2021-03-09 07:00", "ticks"] = False   # five hours without ticks
    ht.loc["2021-03-10 12:00", "ticks"] = False                      # one more, beyond 24 h of the first close
    close = pd.Timestamp("2021-03-09 01:15", tz=UTC)
    assert G.gap_hours_after(ht, close) == 5
    assert G.gap_hours_after(ht, pd.Timestamp("2021-03-09 07:15", tz=UTC)) == 1      # the 07:00 hour overlaps the window
    assert G.gap_hours_after(ht, pd.Timestamp("2021-03-09 08:00", tz=UTC)) == 0      # 2021-03-10 12:00 is after 24 h
    assert G.gap_hours_after(ht, pd.Timestamp("2021-03-09 12:15", tz=UTC)) == 1
    assert [G.bucket(n) for n in (0, 1, 2, 3, 5, 6, 40)] == ["0", "1", "2", "3-5", "3-5", "6+", "6+"]
    sat = D.trading_hours("2021-03-13", "2021-03-13")
    assert len(sat) == 0                                              # a weekend hour is never counted as a gap


def test_event_gap_hours_start_at_the_bar_close():
    hrs = D.trading_hours("2021-03-08", "2021-03-12")
    ht = pd.DataFrame({"ticks": np.ones(len(hrs), bool)}, index=hrs)
    ht.loc["2021-03-09 07:00", "ticks"] = False                      # the hour that holds both event bars
    ev = [({"t_bar": pd.Timestamp("2021-03-09 07:45", tz=UTC), "month": 202103, "excluded": False, "excl_reason": None},
           "break", "LEAD"),
          ({"t_bar": pd.Timestamp("2021-03-09 07:30", tz=UTC), "month": 202103, "excluded": False, "excl_reason": None},
           "break", "S2-BR"),
          ({"t_bar": pd.Timestamp("2021-03-09 09:00", tz=UTC), "month": 202103, "excluded": True, "excl_reason": "weekly_open"},
           "break", "LEAD")]
    out = G.event_counts(ev, ht)
    assert out["LEAD"]["gap_hours_24h"]["0"] == 1 and out["LEAD"]["included"] == 1      # closes 08:00: its bar's hour is before the window
    assert out["S2-BR"]["gap_hours_24h"]["1"] == 1                    # closes 07:45, inside the 07:00 hour, which overlaps the window
    assert out["LEAD"]["by_month"]["2021-03"] == {"events": 2, "included": 1, "excluded_by_reason": {"weekly_open": 1}}
    assert out["S2-BR"]["gap_hours_24h_by_month"]["2021-03"]["1"] == 1


def _gate(tmp_path, months):
    p = tmp_path / "gate.json"
    p.write_text(json.dumps({"pass": True, "years_kept": [2021], "months_kept": months}))
    return str(p)


def test_the_diagnosis_forms_part_a_events_and_never_computes_an_outcome(tmp_path, monkeypatch):
    cache = synthetic_cache(tmp_path)
    gate = _gate(tmp_path, ["2021-03", "2021-04"])                    # May left out: its events are 'month_not_covered'

    def no_outcome(*a, **k):
        raise AssertionError("the diagnosis must not simulate any outcome")
    for name in ("simulate_a", "verdicts", "tables"):
        monkeypatch.setattr(C, name, no_outcome)
    monkeypatch.setattr(C.Q1, "event_rows", no_outcome)
    monkeypatch.setattr(C.L, "event_rows", no_outcome)
    res = G.diag(cache, gate)
    years = [C.WARM] + list(range(C.YEARS_A[0], C.YEARS_A[1] + 1))
    mk = M.load_market(cache, years)
    want = C.rule_events(mk.b15)
    C.mark_out_of_scope(want, {"2021-03", "2021-04"})
    for rule in C.RULES:
        inc = [e for e, _, r in want if r == rule and not e["excluded"]]
        got = res["events"][rule]
        assert got["included"] == len(inc) > 0
        assert sum(got["gap_hours_24h"].values()) == len(inc)
        assert sum(m["events"] for m in got["by_month"].values()) == len([1 for _, _, r in want if r == rule])
        for m, row in got["by_month"].items():
            mine = [e for e, _, r in want if r == rule and G.ym(e) == m]
            assert row["events"] == len(mine) and row["included"] == len([e for e in mine if not e["excluded"]])
            assert row["excluded_by_reason"] == dict(pd.Series([e["excl_reason"] for e in mine if e["excluded"]],
                                                               dtype=object).value_counts())
        assert got["by_month"].get("2021-05", {"included": 0})["included"] == 0       # a month left out by the gate
    may_out = [e for e, _, r in want if G.ym(e) == "2021-05" and e["excl_reason"] == "month_not_covered"]
    assert may_out                                                    # the gate's exclusion is exercised
    assert res["kind"].startswith("data diagnosis") and "counts only" in res["kind"]
    assert res["input_sha256"] == M.input_hash(cache, years)
    assert res["months"]["2021-04"]["share"] > 0.9 and res["months"]["2020-01"]["hours_with_ticks"] == 0


def test_the_check_against_the_committed_part_a_result(tmp_path):
    cache = synthetic_cache(tmp_path)
    gate = _gate(tmp_path, ["2021-03", "2021-04", "2021-05"])
    res = G.diag(cache, gate)
    ev = {r: {"events": res["events"][r]["included"] + 3, "excluded": 3} for r in C.RULES}
    pa = {"input_sha256": res["input_sha256"], "minutes_content_sha256": res["minutes_content_sha256"],
          "tables": {"events": ev}}
    good = tmp_path / "pa.json"
    good.write_text(json.dumps(pa))
    out = tmp_path / "out.json"
    assert G.main(["--cache", cache, "--gate", gate, "--part-a", str(good), "--out", str(out)]) == 0
    m = json.loads(out.read_text())["matches_part_a"]
    assert m["input_sha256"] and m["minutes_content_sha256"] and all(x["equal"] for x in m["included_by_rule"].values())
    pa["tables"]["events"]["LEAD"]["excluded"] = 4                    # Part A simulated one LEAD event fewer
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(pa))
    assert G.main(["--cache", cache, "--gate", gate, "--part-a", str(bad), "--out", str(out)]) == 4
    pa["tables"]["events"]["LEAD"]["excluded"] = 3
    pa["input_sha256"] = "0" * 16
    bad.write_text(json.dumps(pa))
    assert G.main(["--cache", cache, "--gate", gate, "--part-a", str(bad), "--out", str(out)]) == 4


def test_the_cache_must_stay_outside_the_repository(tmp_path):
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with pytest.raises(SystemExit):
        G.main(["--cache", os.path.join(repo, "cache"), "--gate", _gate(tmp_path, [])])
