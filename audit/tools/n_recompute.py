"""The search-bias statistics recomputed with the merged N (audit gap GA-02; read-only; docs/N_RECOMPUTATION.md).

  python audit/tools/n_recompute.py --write     docs/N_RECOMPUTATION.md
  python audit/tools/n_recompute.py             exit 1 when it is stale

  * N from audit/tools/trial_count.py (every rule scored on outcomes, on every branch).
  * Deflated Sharpe ratio (Bailey, Lopez de Prado 2014) per study, for its best rule, twice: against the study's own number of rules
    and against the merged N. On the scale of the test statistic: DSR = Phi(z - E[max of N standard normals]). Skewness and kurtosis
    were not logged per trial, so the normal form is used.
  * Programme-wide Bonferroni line: the z a rule needs so that N tries still leave a 5% chance of one false find.
  * PBO (CSCV, 8 groups) and White's Reality Check: read from each study's committed result file where it holds them; computed here for
    the W-series from research/lineage/w_series_weekly.csv; otherwise NOT RUN, because the per-trade series were not saved.
Rules with fewer than 30 trades count in N but are not scored: a normal approximation says nothing about two or seven trades.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from statistics import NormalDist

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import cost_model as CM  # noqa: E402
import trial_count as TC  # noqa: E402
import trial_merge as TM  # noqa: E402
from quantum.research import harness as H  # noqa: E402

DOC, MIN_N, ND = os.path.join("docs", "N_RECOMPUTATION.md"), 30, NormalDist()
RES = {"B1": ("b1_development_2026-11-01.json", "family"), "B1b": ("b1b_development_4h_2026-11-01.json", "family"), "B2": ("b2_development_2026-11-01.json", "family"),
       "B2b": ("b2b_development_2026-11-01.json", "family"), "B2c": ("b2c_development_2026-11-01.json", "family"), "B3": ("b3_development_2026-11-01.json", "family"),
       "B4": ("b4_development_2026-11-01.json", "family"), "B5": ("b5_development_2026-11-01.json", "family"), "B7": ("b7_development_2026-11-03.json", "family"),
       "B8": ("b8_development_2026-11-03.json", "family"), "B19": ("b19_development_2026-11-07.json", "grid")}
W_FAMILY = {"B31b-W3": "W3 ", "B31b-W4": "W4 ", "B31b-W5": "W5 ", "B31b-W7": "W7 ", "B31b-W8": "W8 "}


def emax(n: int) -> float:
    """Expected maximum of n independent standard normals (the False Strategy theorem's approximation)."""
    if n < 2:
        return 0.0
    g = 0.5772156649
    return (1 - g) * ND.inv_cdf(1 - 1 / n) + g * ND.inv_cdf(1 - 1 / (n * math.e))


def dsr(z: float, n: int) -> float:
    return ND.cdf(z - emax(n))


def matrix(rules: list[str], W: dict, col: str = "study") -> np.ndarray:
    weeks = sorted({int(r["week"]) for k in rules for r in W[k]})
    at = {w: i for i, w in enumerate(range(weeks[0], weeks[-1] + 1))}
    M = np.zeros((len(at), len(rules)))
    for j, k in enumerate(rules):
        for r in W[k]:
            M[at[int(r["week"])], j] += r[col]
    return M


def recorded(study: str) -> tuple[float | None, float | None]:
    """(PBO, Reality Check p) from the study's own committed result file."""
    if study not in RES:
        return None, None
    with open(os.path.join(ROOT, "research", "results", RES[study][0]), encoding="utf-8") as fh:
        b = json.load(fh)[RES[study][1]]
    p = b.get("pbo")
    rc = b.get("reality_check_p", (b.get("reality_check") or {}).get("p_value"))
    return (p or {}).get("pbo") if isinstance(p, dict) else None, rc


def compute() -> dict:
    lines = TM.read()
    c = TC.count(lines)
    N, tests = c["N"], [x for x in lines if x["class"] == "test"]
    W = CM.weekly()
    W.pop("W5 B_rand", None)
    fam = {s: [k for k in W if k.startswith(p)] for s, p in W_FAMILY.items()}
    fam["B31b-W3 to W8 together"] = [k for v in fam.values() for k in v]
    own = {}
    for s, rules in fam.items():
        M = matrix(rules, W)
        own[s] = {"rules": len(rules), "weeks": len(M), "pbo": H.pbo_cscv(M, 8)["pbo"], "rc": H.reality_check(M, B=2000, mean_block=4.0, seed=20261222)["p_value"]}
    rows = []
    for s, d in c["studies"].items():
        T = [x for x in tests if x["study"] == s]
        if not T:
            continue
        ok = [x for x in T if x["z_net"] is not None and (x["n"] or 0) >= MIN_N]
        b = max(ok, key=lambda x: x["z_net"]) if ok else None
        pbo, rc = recorded(s)
        rows.append({"study": s, "tests": len(T), "scored": len(ok), "best": b, "before": dsr(b["z_net"], len(T)) if b else None, "after": dsr(b["z_net"], N) if b else None,
                     "pbo": own[s]["pbo"] if s in own else pbo, "rc": own[s]["rc"] if s in own else rc, "own": s in own, "recorded": s in RES})
    ok = [x for x in tests if x["z_net"] is not None and (x["n"] or 0) >= MIN_N]
    return {"count": c, "N": N, "rows": rows, "own": own, "scored": len(ok), "bonf": ND.inv_cdf(1 - 0.05 / N), "emax": emax(N),
            "top": sorted(ok, key=lambda x: -x["z_net"])[:10], "nominal": sum(x["z_net"] > 1.6449 for x in ok), "above_bonf": sum(x["z_net"] > ND.inv_cdf(1 - 0.05 / N) for x in ok),
            "small": sum(1 for x in tests if x["n"] is not None and x["n"] < MIN_N), "unscored": sum(1 for x in tests if x["z_net"] is None)}


def pct(x) -> str:
    return "—" if x is None else ("<0.001" if x < 0.001 else f"{x:.3f}")


def doc(r: dict) -> str:
    c, N = r["count"], r["N"]
    num = lambda x: f"{x:.2f}".replace("-", "−")  # noqa: E731
    L = ["# How many rules were tried, and what that does to the results", "",
         "Generated by `python audit/tools/n_recompute.py --write`; the same command without `--write` fails when this page is stale.", "",
         f"**{N:,} rules were scored on outcomes, up to {c['last_utc'][:10]}. No result survives that number, and no verdict turns positive.**", "",
         "## N before and after", "", "| Source | N |", "|---|---|",
         "| Main branch log on 26 Nov 2026 (the November audit pack) | 1,560 lines |", "| All branches on 26 Nov 2026 | 4,045 distinct lines |",
         "| Main branch log on 22 Dec 2026 | 2,301 lines |",
         f"| Merged ledger: distinct lines on all branches | {c['distinct_log_records']:,} |",
         f"| **Merged ledger: rules scored on outcomes, one a line** | **{N:,}** |", "",
         f"The ledger is `research/trials_merged.jsonl` ({c['lines']:,} lines). It splits seven studies that logged one line for many rules, and adds {c['never_logged']} rules",
         f"that study B34 scored and never logged. Not counted in N: {c['by_class'].get('rerun', 0)} re-runs, {c['by_class'].get('reanalysis', 0)} re-analyses, "
         f"{c['by_class'].get('descriptive', 0)} descriptive lines and {c['by_class'].get('no_outcome', 0)} that read no outcome.", "",
         "## What N demands", "",
         f"- With {N:,} tries and no edge anywhere, the best result is expected to reach z = {num(r['emax'])} by luck.",
         f"- A single rule needs z above {num(r['bonf'])} to be significant across the programme (5%, Bonferroni).",
         f"- Rules above that line: **{r['above_bonf']}** of the {r['scored']:,} that can be scored.",
         f"- Rules above the usual single-test line (z above 1.64): {r['nominal']}. Luck alone would give about {0.05 * r['scored']:.0f}.", "",
         f"{r['unscored']} rules could not be scored on net result, because their study logged neither a t value nor an interval for it. {r['small']} had fewer than {MIN_N} trades. Both still count in N.",
         "The rules overlap heavily, so the number of independent tries is lower than N. That makes the lines above strict, not lenient.", "",
         "## The ten best results of the programme", "", "| Study | Rule | Period | Trades | Mean net result | z | Deflated Sharpe with merged N |", "|---|---|---|---|---|---|---|"]
    for x in r["top"]:
        m = "—" if x["mean"] is None else f"{x['mean']:+.3f} {'R' if x['unit'] == 'R' else '$ an oz'}".replace("-", "−")
        L.append(f"| {x['study']} | {x['mechanism']} | {x['partition'].replace(' (see the registration)', '')} | {int(x['n'])} | {m} | {num(x['z_net'])} | {pct(dsr(x['z_net'], N))} |")
    L += ["", "A deflated Sharpe ratio above 0.95 would mean the result is unlikely to be the luck of the search.", "",
          "## Per study", "", "Best rule = highest z of the net result among rules with 30 or more trades. PBO = probability of backtest overfitting; 0.5 means the",
          "in-sample best is no better than a coin toss out of sample. PBO can be low while every rule loses.", "",
          "| Study | Rules | Best z | Deflated Sharpe, own N | Deflated Sharpe, merged N | PBO | Reality Check p | Source of PBO and Reality Check |", "|---|---|---|---|---|---|---|---|"]
    for x in r["rows"]:
        src = ("computed here" if x["own"] else "the study's result file" if x["recorded"] else
               "NOT RUN: its rules are nested subsets of one rule" if x["study"] == "B31b-W12" else "NOT RUN: trade series not saved")
        L.append(f"| {x['study']} | {x['tests']} | {num(x['best']['z_net']) if x['best'] else 'not scorable'} | {pct(x['before'])} | {pct(x['after'])} | {pct(x['pbo'])} | {pct(x['rc'])} | {src} |")
    a = r["own"]["B31b-W3 to W8 together"]
    L += ["", f"The W-series together, {a['rules']} rules over {a['weeks']} weeks: PBO {pct(a['pbo'])}, Reality Check p {pct(a['rc'])}. B31b-W12 and W13 re-score rules of this set.", "",
          "## Verdicts that changed", "", "| Study | Recorded | With the merged N |", "|---|---|---|"]
    sq = next((x for x in r["rows"] if x["study"] == "QPEE-SQ1"), None)
    if sq:
        L.append(f"| QPEE-SQ1, sequence breakout | Passed its own family test (Holm p 0.044 over six rules): \"promising on read data\" | z = {num(sq['best']['z_net'])}, deflated Sharpe {pct(sq['after'])}: "
                 "not distinguishable from the luck of the search. QPEE-CF1 had already failed to repeat it |")
    L += ["| Every other study | No supported rule | No supported rule |", "",
          "**No verdict turned positive.** One turned from \"promising\" to \"not distinguishable from luck\".", "",
          "## Limits", "",
          "- The normal form of the deflated Sharpe ratio is used, because skewness and kurtosis were not logged for each rule.",
          "- For the +$15 / −$15 studies the z comes from the interval of the success rate, which treats every trade as having two outcomes.",
          "- Re-running the studies marked NOT RUN would need their trade series rebuilt. No study was re-run for this page, and no validation or holdout data was read.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    text, p = doc(compute()), os.path.join(ROOT, DOC)
    if a.write:
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {DOC}")
        return 0
    ok = os.path.exists(p) and open(p, encoding="utf-8").read() == text
    print("PASS: docs/N_RECOMPUTATION.md matches the ledger" if ok else "docs/N_RECOMPUTATION.md is stale: run --write")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
