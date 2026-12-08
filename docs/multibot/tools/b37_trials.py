"""B37 trial-log lines (registration: E1, E3a, E3b, E4a, E4b, E5 and the B36 verification; 7). Appends once.

  python docs/multibot/tools/b37_trials.py research/results/b37_2026-12-08.json research/trials.jsonl
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from quantum.research import harness as H  # noqa: E402

SC = ("validation", "oos")


def lines(R: dict) -> list[dict]:
    base = {"registration": "B37", "data_hash": R["data_hash"], "code_sha256": R["code_sha256"]}
    out = []
    for k, what in (("E1", "execution: E - A on E's filled signals"), ("E3a", "E per signal vs no trade"), ("E3b", "E per trade"),
                    ("E4a", "selection: TP-first lift of market entry on E-placed signals"),
                    ("E4b", "selection: excess net R of market entry on E-placed signals"), ("E5", "E's trades vs matched random")):
        per = {p: {x: R["E"][p][k].get(x) for x in ("n", "mean", "ci95", "p_le_0", "holm_p")} for p in SC}
        ok = all(per[p]["holm_p"] < 0.05 and per[p]["ci95"][0] > 0 for p in SC)
        out.append({**base, "unit": f"{k}: {what}", "verdict": "PASSES_ON_BOTH (CONTAMINATED)" if ok else "NOT_DEMONSTRATED", **per})
    vs = R["verification_summary"]
    out.append({**base, "unit": "B36 independent verification", "verdict": "REPRODUCED" if not vs["not_reproduced"] else "PARTLY_NOT_REPRODUCED",
                "items": vs["items"], "not_reproduced": vs["not_reproduced"]})
    return out


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    R, log = json.load(open(a[0])), a[1]
    have = [json.loads(x) for x in open(log)] if os.path.exists(log) else []
    if any(r.get("registration") == "B37" and r.get("code_sha256") == R["code_sha256"] for r in have):
        print("B37 lines for this code hash are already in the log: nothing appended")
        return 1
    ls = lines(R)
    assert len(ls) == 7
    for rec in ls:
        H.log_trial(log, rec)
    print(f"appended {len(ls)} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
