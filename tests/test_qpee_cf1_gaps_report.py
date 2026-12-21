"""The QPEE-CF1 data-diagnosis document generator (quantum/research/qpee_cf1_gaps_report.py) on hand-built inputs: the
short months, the events each scenario removes, the most-favourable bound's arithmetic and the rendered document."""
import math

import pytest

from quantum.research import qpee_cf1_gaps_report as R


def _diag():
    months = {"2023-03": {"hours_with_ticks": 370, "calendar_hours": 540, "share": 0.685},
              "2023-08": {"hours_with_ticks": 520, "calendar_hours": 550, "share": 0.945},
              "2024-12": {"hours_with_ticks": 480, "calendar_hours": 540, "share": 0.889}}
    ev = {"S2-BR": {"included": 3, "gap_hours_24h": {"0": 1, "1": 1, "2": 0, "3-5": 1, "6+": 0},
                    "by_month": {"2023-03": {"events": 1, "included": 1, "excluded_by_reason": {}},
                                 "2023-08": {"events": 2, "included": 2, "excluded_by_reason": {}}},
                    "gap_hours_24h_by_month": {"2023-03": {"0": 0, "1": 0, "2": 0, "3-5": 1, "6+": 0},
                                               "2023-08": {"0": 1, "1": 1, "2": 0, "3-5": 0, "6+": 0}}},
          "LEAD": {"included": 4, "gap_hours_24h": {"0": 1, "1": 0, "2": 1, "3-5": 1, "6+": 1},
                   "by_month": {"2023-03": {"events": 2, "included": 2, "excluded_by_reason": {}},
                                "2024-12": {"events": 2, "included": 2, "excluded_by_reason": {}}},
                   "gap_hours_24h_by_month": {"2023-03": {"0": 0, "1": 0, "2": 0, "3-5": 1, "6+": 1},
                                              "2024-12": {"0": 0, "1": 0, "2": 1, "3-5": 0, "6+": 1}}}}
    return {"months": months, "events": ev, "input_sha256": "a" * 16, "minutes_content_sha256": "b" * 16,
            "code_sha256": {"qpee_cf1_gaps": "c" * 16, "qpee_cf1": "d" * 16},
            "matches_part_a": {"input_sha256": True, "minutes_content_sha256": True,
                               "included_by_rule": {"S2-BR": {"diag": 3, "part_a": 3, "equal": True},
                                                    "LEAD": {"diag": 4, "part_a": 4, "equal": True}}}}


def _pa():
    v = lambda tp, d, lm, lci, rm, rci: {"decided": d, "tp_first": tp, "lift": {"n": d, "mean": lm, "ci95": lci},
                                         "net_r": {"n": d, "mean": rm, "ci95": rci}, "verdict": "FAIL"}
    return {"verdict": "NO RULE PASSED",
            "verdicts": {"S2-BR": v(0.5, 40, 0.0, [-0.1, 0.1], 0.0, [-0.2, 0.2]),
                         "LEAD": v(0.5, 40, 0.05, [-0.05, 0.15], 0.1, [-0.1, 0.3])},
            "tables": {"by_year": {"S2-BR|2023": {"decided": 4, "tp_first": 0.5, "control": 0.6},
                                   "LEAD|2023": {"decided": 4, "tp_first": 0.25, "control": 0.5},
                                   "LEAD|2024": {"decided": 6, "tp_first": 1.0, "control": 0.4}}}}


def test_short_months_and_removed_events():
    d = _diag()
    assert R.short_months(d) == ["2023-03"]                         # 0.889 is a complete December, not short
    assert R.removed_by_year(d, "LEAD", ["2023-03"], near=False) == {2023: 2}
    assert R.removed_by_year(d, "LEAD", ["2023-03"], near=True) == {2023: 2, 2024: 1}   # one 6+ event in 2024-12
    assert R.removed_by_year(d, "S2-BR", ["2023-03"], near=True) == {2023: 1}


def test_the_bound_removes_losses_first_then_wins():
    pa = _pa()
    b = R.bound(pa, "LEAD", {2023: 2})                                # 2023: 4 decided, 1 win, 3 losses
    assert (b["removed"], b["losses_removed"], b["wins_removed"], b["decided"]) == (2, 2, 0, 38)
    assert b["tp_first"] == pytest.approx(20 / 38)
    assert b["lift"] == pytest.approx((0.05 * 40 + 2 * 0.5) / 38)
    assert b["net_r"] == pytest.approx((0.1 * 40 + 2 * 1.0) / 38)
    se = 0.2 / 3.92 * math.sqrt(40 / 38)
    assert b["p_one_sided"] == pytest.approx(1 - R.phi(b["lift"] / se))
    assert b["net_r_lo"] == pytest.approx(b["net_r"] - 1.96 * 0.4 / 3.92 * math.sqrt(40 / 38))
    w = R.bound(pa, "LEAD", {2024: 2})                                # 2024: all six won, so the removed are wins
    assert (w["losses_removed"], w["wins_removed"]) == (0, 2)
    assert w["tp_first"] == pytest.approx(18 / 38)
    assert w["net_r"] == pytest.approx((0.1 * 40 - 2 * 15.0 / 13.0) / 38)
    assert w["lift"] == pytest.approx((0.05 * 40 - 2 * 0.6) / 38)
    assert R.bound(pa, "LEAD", {2023: 9})["removed"] == 4             # never more than the year's decided trades


def test_holm_and_the_registered_line_in_a_scenario():
    sc = R.scenario(_pa(), _diag(), ["2023-03"], near=False)
    p = sorted((sc[r]["p_one_sided"], r) for r in R.RULES)
    assert sc[p[0][1]]["holm_p"] == pytest.approx(min(1.0, 2 * p[0][0]))
    assert sc[p[1][1]]["holm_p"] == pytest.approx(max(min(1.0, 2 * p[0][0]), p[1][0]))
    assert not any(sc[r]["would_pass"] for r in R.RULES)


def test_would_pass_needs_lift_holm_net_r_and_30_trades():
    pa = _pa()
    pa["verdicts"]["LEAD"]["lift"] = {"n": 40, "mean": 0.30, "ci95": [0.25, 0.35]}      # lift far above the Holm line
    pa["verdicts"]["LEAD"]["net_r"] = {"n": 40, "mean": 0.05, "ci95": [-0.30, 0.40]}    # but net R's lower bound below 0
    assert not R.scenario(pa, _diag(), [], near=False)["LEAD"]["would_pass"]
    pa["verdicts"]["LEAD"]["net_r"] = {"n": 40, "mean": 0.30, "ci95": [0.10, 0.50]}
    sc = R.scenario(pa, _diag(), [], near=False)
    assert sc["LEAD"]["would_pass"] and sc["LEAD"]["removed"] == 0 and not sc["S2-BR"]["would_pass"]
    pa["verdicts"]["LEAD"]["decided"] = 29
    assert not R.scenario(pa, _diag(), [], near=False)["LEAD"]["would_pass"]


def test_the_document_renders_every_section():
    txt = R.render(_diag(), _pa())
    for s in ("## Same data and events as Part A", "| 2023-03 | 370 | 540 | 68.5% | 1 | 2 |", "Every other month: 88.9% to 94.5%.",
              "| LEAD | 4 | 1 | 0 | 1 | 1 | 1 |", "Events in the short months", "Also events with 3+ hours",
              "S2-BR FAIL; LEAD FAIL (NO RULE PASSED)", "The bound is not a verdict."):
        assert s in txt, s
    assert "DIFFERENT" not in txt
    d = _diag()
    d["matches_part_a"]["included_by_rule"]["LEAD"] = {"diag": 4, "part_a": 5, "equal": False}
    d["matches_part_a"]["input_sha256"] = False
    bad = R.render(d, _pa())
    assert "Minute files: DIFFERENT" in bad and "LEAD 4 (Part A 5, DIFFERENT)" in bad
