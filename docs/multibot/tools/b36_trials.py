"""B36 trial-log lines (registration: one per tested unit; 23 units). Appends to research/trials.jsonl once.

  python docs/multibot/tools/b36_trials.py research/results/b36_2026-12-07.json research/trials.jsonl

Refuses to append if B36 lines with this code hash are already in the log (append-only, no duplicates).
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from quantum.research import b36  # noqa: E402
from quantum.research import harness as H  # noqa: E402

KEYS = ("n_decided", "bss", "bss_ci95", "auc", "selected_decided", "selected_rate", "matched_rate", "lift", "lift_ci95",
        "lift_p", "holm_p_family", "net_r_1x", "net_r_1x_ci95", "net_r_15x", "matched_net_r_1x")


def _arm(res: dict, name: str) -> dict:
    return {p: {k: res["arms"][name][p].get(k) for k in KEYS if k in res["arms"][name][p]} for p in res["scored"]}


def _passes(res: dict, name: str) -> bool:
    return all(res["arms"][name][p].get("bss_ci95", [0])[0] > 0 and res["arms"][name][p].get("lift_ci95", [0])[0] > 0
               for p in b36.SCORED) and set(res["scored"]) == set(b36.SCORED)


def lines(res: dict) -> list[dict]:
    V, out = res["verdicts"], []
    base = {"registration": "B36", "data_hash": res["data_hash"], "code_sha256": res["code_sha256"]}
    for b in b36.BOTS:
        out.append({**base, "unit": f"bot_{b}", "verdict": V[f"bot_{b}"].replace(" ", "_"), **_arm(res, f"bot_{b}")})
    for a in b36.AGGS:
        out.append({**base, "unit": f"aggregator_{a}", "chosen": a == res["aggregator_chosen"],
                    "dev_oof_brier": res["aggregator_oof_brier"][a],
                    "verdict": "PREDICTIVE_VALUE_HISTORICAL_CANDIDATE" if _passes(res, f"agg_{a}") else "NO_DEMONSTRATED_PREDICTIVE_VALUE",
                    "rule": "the bot rule without a family Holm (no aggregator family registered)", **_arm(res, f"agg_{a}")})
    out.append({**base, "unit": "ensemble", "aggregator": res["aggregator_chosen"],
                "verdict": "CARRIED_FORWARD" if V["ensemble_vs_best_bot"]["ensemble_carried_forward"] else "NOT_CARRIED_FORWARD",
                "comparison": V["ensemble_vs_best_bot"]["per_partition"], **_arm(res, "ensemble")})
    a4 = {p: {**{k: res["arms"]["ensemble_veto"][p].get(k) for k in ("selected_decided", "selected_rate", "matched_rate", "lift",
                                                                       "lift_ci95", "net_r_1x", "net_r_1x_ci95", "net_r_15x")},
              "at_1_5x_cost": res["arms"]["ensemble_veto"][p].get("at_1_5x_cost"), "primary_holm": res["primary"][p]["holm"]}
          for p in res["scored"]}
    out.append({**base, "unit": "ensemble_veto (P1)", "verdict": V["edge"].replace(" ", "_"), **a4})
    for m in b36.METHODS:
        per = {}
        for p in res["scored"]:
            e = res["entry"]["S2"][m][p]
            per[p] = {"fill_rate": e["fill_rate"], "net_r_per_signal": e["net_r_per_signal"]["mean"],
                      "net_r_per_signal_ci95": e["net_r_per_signal"].get("ci95"), "paired_vs_A": e.get("paired_vs_A")}
        if m == "A":
            verdict = "REFERENCE (market entry)"
        elif m == "H":
            verdict = "REFERENCE (no entry, 0 R)"
        elif m == res["entry_best_method_dev"]:
            verdict = V["entry_optimisation"]["verdict"] + " (P2)"
        else:
            ok = all(per[p]["paired_vs_A"]["holm_p"] < 0.05 and per[p]["paired_vs_A"]["mean"] > 0 for p in b36.SCORED) \
                and set(res["scored"]) == set(b36.SCORED)
            verdict = "IMPROVES_VS_A_HISTORICAL (family Holm)" if ok else "NO_IMPROVEMENT"
        out.append({**base, "unit": f"entry_{m}", "verdict": verdict.replace(" ", "_"), **per})
    for name, unit in (("k_rule", "k_rule"), ("trend_baseline", "trend_baseline")):
        sc = _arm(res, name)
        ok = all(res["arms"][name][p].get("lift_p", 1) < 0.05 and res["arms"][name][p]["net_r_test"].get("p_le_0", 1) < 0.05
                 and res["arms"][name][p].get("net_r_15x", -1) > 0 for p in b36.SCORED) and set(res["scored"]) == set(b36.SCORED)
        out.append({**base, "unit": unit, "verdict": "CANDIDATE_FOR_A_FORWARD_TEST" if ok else "NO_DEMONSTRATED_EDGE", **sc})
    return out


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    res, log = json.load(open(a[0])), a[1]
    have = [json.loads(x) for x in open(log)] if os.path.exists(log) else []
    if any(r.get("registration") == "B36" and r.get("code_sha256") == res["code_sha256"] for r in have):
        print("B36 lines for this code hash are already in the log: nothing appended")
        return 1
    ls = lines(res)
    assert len(ls) == 23, len(ls)
    for rec in ls:
        H.log_trial(log, rec)
    print(f"appended {len(ls)} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
