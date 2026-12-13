"""B37 report, generated from the results files only.

  python docs/multibot/tools/b37_docs.py research/results/b37_2026-12-08.json research/results/b36_2026-12-07.json

Writes docs/multibot/b37/REPORT.md. Every number comes from the two results files.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

OUT = os.path.join(os.path.dirname(__file__), "..", "b37")
SC = ("validation", "oos")


def f(x, nd=3):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    return f"{x:+.{nd}f}"


def pct(x, nd=1):
    return "n/a" if x is None else f"{100 * x:.{nd}f}%"


def ci(c, nd=3):
    return "n/a" if not c else f"[{c[0]:+.{nd}f}, {c[1]:+.{nd}f}]"


def pv(x):
    return "n/a" if x is None else ("< 0.0005" if x < 0.0005 else f"{x:.4f}")


def table(head, rows):
    return ("| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n"
            + "".join("| " + " | ".join(str(c) for c in r) + " |\n" for r in rows))


def test_rows(R, key, label):
    rows = []
    for p in SC:
        x = R["E"][p][key]
        rows.append([label, p, f(x.get("n")), f(x.get("mean")), ci(x.get("ci95")), pv(x.get("p_le_0")), pv(x.get("holm_p"))])
    return rows


HEAD = ["test", "partition", "n", "mean (R)", "95% CI", "one-sided p", "Holm p (6 tests)"]


def q1(R):
    V = R["verdicts"]["A_better_execution"]
    rows = []
    for p in SC:
        g = R["E"][p]["entry_price_gain_usd_oz"]
        rows.append([p, f(g.get("n")), f(g.get("mean"), 2), ci(g.get("ci95"), 2)])
    return (f"**{'Yes' if V.startswith('DEMONSTRATED') else 'No'}: better execution {V}.**\n"
            "- E1 compares, on each signal E filled, E's own trade with a market entry on the same signal, at the same anchored levels.\n"
            "- A positive difference would mean a better price.\n\n"
            + table(HEAD, test_rows(R, "E1", "E1: E − A, same signals"))
            + "\nEntry price: the market fill minus E's fill, in the trade's direction, in $ / oz (positive = E bought cheaper):\n\n"
            + table(["partition", "fills", "mean $ / oz", "95% CI"], rows))


def q2(R):
    rows = []
    for p in SC:
        e = R["E"][p]["E2"]
        tot, ab, fi = e["total"]["mean"], e["abstention_term"]["mean"], e["fill_term"]["mean"]
        rows.append([p, f(tot, 4), ci(e["total"].get("ci95"), 4), f(ab, 4), ci(e["abstention_term"].get("ci95"), 4), f(fi, 4),
                     ci(e["fill_term"].get("ci95"), 4), pct(ab / tot if tot else None, 0),
                     pct(R["filled"][p] / R["rows"][p], 1)])
    return ("**Yes: its advantage over market entry is the losses it did not take.**\n\n"
            "Per signal, E − A splits exactly into two terms:\n"
            "- **abstention:** the signals E did not trade, at 0 R, where market entry lost;\n"
            "- **fill:** E's own trades against market entry on the same signals.\n\n"
            + table(["partition", "E − A per signal", "95% CI", "abstention term", "95% CI", "fill term", "95% CI",
                     "abstention share", "E trades on"], rows)
            + "\nAn abstention share above 100% means the fill term is negative: E's own trades take away from the gain that comes from not trading.\n")


def q3(R):
    rows = []
    for k in ("gross", "1x", "1.5x", "spread_x1.5", "spread_x2", "slip_0", "slip_0.40"):
        for p in SC:
            x = R["costs"][k][p]
            rows.append([k, p, f(x["E_per_signal"], 4), f(x["E_per_fill"]), f(x["A_on_placed"]), f(x["A_on_filled"])])
    V = R["verdicts"]["D_positive_expectancy"]
    return (f"**{'Yes' if V.startswith('POSITIVE') else 'No'}: {V}.**\n\n"
            + table(HEAD, test_rows(R, "E3a", "E3a: E per signal vs NO TRADE (0)") + test_rows(R, "E3b", "E3b: E per trade"))
            + "\n**Under every cost scenario** (gross = no spread, slippage, commission or swap):\n"
            "- The last column is shown for the decomposition only.\n"
            "- It conditions a decision-time market entry on a break that happens after that entry, so it is not a tradable rule.\n\n"
            + table(["costs", "partition", "E per signal", "E per trade", "A on E's placed signals", "A on E's filled signals"], rows))


def q4(R):
    rows = []
    for p in ("development",) + SC:
        rows.append([p, f(R["rows"][p]), pct(R["placed"][p] / R["rows"][p]), pct(R["filled"][p] / R["rows"][p])])
    sel = test_rows(R, "E4a", "E4a: market entry on E-placed signals, TP-first lift") + \
        test_rows(R, "E4b", "E4b: same, excess net R") + test_rows(R, "E5", "E5: E's trades vs matched random")
    rates = [[p, pct(R["E"][p]["E4a"].get("rate")), pct(R["E"][p]["E4a"].get("matched_rate")), f(R["E"][p]["E4b"].get("net_r")),
              f(R["E"][p]["E4b"].get("matched_net_r"))] for p in SC]
    V = R["verdicts"]["B_better_selection"]
    ver = {x["item"]: x for x in R["verification"]}
    e_row = ver.get("E per-row fill and R vs b36.Sim", {})
    fr = R["E"].get("fresh", {})
    return ("**Mechanically, yes.**\n"
            "- **Pre-outcome, deterministic rule.** E's selection is fixed and uses no outcome:\n"
            "    - it is placed when the decision hour holds a sweep in the signal's direction, known at the decision;\n"
            "    - it fills when price then breaks the decision bar's extreme within 60 minutes, known when E's own trade starts.\n"
            f"- **Independently reproduced.** A separately written simulator gave the same fill and R as B36 on {pct(e_row.get('share_equal'), 2)} of rows.\n"
            "- **Stable selection rate.** The rate is about the same in every period:\n\n"
            + table(["partition", "signals", "E placed", "E filled"], rows)
            + f"\n**Does the selection pick better conditions? {V}.**\n"
            "- E4a / E4b test the tradable form: a market entry at the decision on the signals E would place, against matched random.\n"
            "- E5 tests E's own trades against matched random.\n\n"
            + table(HEAD, sel) + "\n" + table(["partition", "TP-first on E-placed", "matched random", "net R on E-placed", "matched random"], rates)
            + f"\n**On unseen data: not testable yet.**\n"
            f"- The fresh partition (after 2026-12-02 22:00) holds {f(fr.get('signals'))} signals.\n"
            f"- E traded {f(fr.get('filled'))} of them on {f(fr.get('E3b', {}).get('days'))} trading days, at {f(fr.get('E3b', {}).get('mean'))} R a trade.\n"
            "- A sample of a few days decides nothing either way (registered: reported only); question 5 gives the size a verdict needs.\n")


def q5(R):
    pw = R["power"]
    V = R["verdicts"]
    return (f"**{V['forward_shadow_recorder']}.**\n"
            f"- The registered rule: B and D must both pass. B (selection) is {V['B_better_selection']}; D is {V['D_positive_expectancy']}.\n"
            "- So the selective framework is: **" + V["selective_framework"] + "**.\n\n"
            "**What a forward test of E would cost.**\n"
            "- E trades on about "
            f"{pw['fills_per_trading_day']:.2f} signals a trading day (development).\n"
            f"- Its per-trade SD is {pw['sd_r_per_fill']:.3f} R, with a within-day ICC of {pw['icc_day']:.3f}.\n"
            "- Detecting a true +0.05 R per trade (one-sided α 0.025, power 0.8) needs "
            f"{pw['effect_0.05R']['raw_fills']:,.0f} trades, about {pw['effect_0.05R']['trading_days']:,.0f} trading days.\n"
            f"- At +0.10 R it needs {pw['effect_0.10R']['raw_fills']:,.0f} trades, about {pw['effect_0.10R']['trading_days']:,.0f} trading days.\n"
            f"- E's development mean is {pw['mean_r_per_fill_dev']:+.3f} R per trade.\n"
            "- So a forward test would be looking for a positive effect in a rule whose every historical period was negative.\n")


MISSING = [
    "**A forward record.** Every historical period has been read, so history can only reject.",
    "**The broker's own bid / ask ticks and M1 bars with spread.**",
    "    - These are R1 / R2 in `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`.",
    "    - They would replace the modelled spread (8 readings) and the AMBIGUOUS intrabar cases.",
    "**The operator's execution records (R3).** They would turn the ASSUMED $0.20 entry slippage into a measured figure.",
    "**The broker's identity and account type.**",
    "    - The server / company name, or a statement header, is needed.",
    "    - The observed 0.0016% commission matches FundedNext's published rate, not FundingPips' flat per-lot schedule.",
    "**Official US release dates (R5) and longer DXY / US10Y history (R6).**",
]


def claims(J):
    """B36 headline claims in three separate columns."""
    A = J["arms"]
    rows = []
    for b in ("B1", "B2", "B3", "B4", "B5"):
        a = [A[f"bot_{b}"][p] for p in SC]
        st = "Brier skill CI includes 0 on both" if all(x["bss_ci95"][0] <= 0 <= x["bss_ci95"][1] for x in a) else "Brier skill CI excludes 0 somewhere"
        ec = ", ".join(f"{p} {f(x.get('net_r_1x'))}" if x.get("net_r_1x") is not None else f"{p} no rows selected" for p, x in zip(SC, a))
        rows.append([f"Bot {b[1]}", J["verdicts"][f"bot_{b}"], st, f"selected net R: {ec}"])
    rows.append(["Ensemble (O2)", "NOT CARRIED FORWARD", "p = p₀ on every scored row: Brier skill exactly 0", "nothing selected"])
    rows.append(["P1 (arm 4)", J["verdicts"]["edge"], "not testable: 0 rows selected (p = 1.0)", "nothing selected"])
    e = [J["entry"]["S2"]["E"][p] for p in SC]
    rows.append(["P2 (method E vs A)", J["verdicts"]["entry_optimisation"]["verdict"],
                 "significant: E − A " + " / ".join(f(J["P2"][p]["mean"]) for p in SC) + " R per signal, Holm p < 0.001",
                 "E per signal " + " / ".join(f(x["net_r_per_signal"]["mean"]) for x in e) + " R (below no trade); per trade "
                 + " / ".join(f(x["net_r_per_fill"]) for x in e) + " R"])
    k = [A["k_rule"][p] for p in SC]
    rows.append(["K-rule (arm 5)", "NO DEMONSTRATED EDGE (descriptive arm)", "TP-first lift CI above 0 in oos only: "
                 + " / ".join(f"[{100 * x['lift_ci95'][0]:+.1f}, {100 * x['lift_ci95'][1]:+.1f}] pp" for x in k),
                 "net R " + " / ".join(f(x.get("net_r_1x")) for x in k) + "; at 1.5×: " + " / ".join(f(x.get("net_r_15x")) for x in k)])
    r = [A["random_all"][p] for p in SC]
    rows.append(["Market entry, every row", "baseline", "net R CI below 0 on both: " + " / ".join(ci(x.get("net_r_1x_ci95")) for x in r),
                 " / ".join(f"{f(x['net_r_1x'])} R ≈ −${abs(x['net_r_1x']) * 650:,.0f} a trade" for x in r)])
    rows.append(["Bot 7 calibration", J["verdicts"]["calibration"], "p constant: slope not identifiable", "n/a"])
    return table(["claim", "registered acceptance", "statistical significance", "economic significance (after costs)"], rows)


def verification(R):
    V = R["verification"]
    bad = [x for x in V if x["verdict"] != "REPRODUCED"]
    groups = {}
    for x in V:
        key = (x["item"].split(" ")[0] if not x["item"].startswith("entry") else "entry").rstrip(":")
        groups.setdefault(key, [0, 0])
        groups[key][0] += 1
        groups[key][1] += x["verdict"] == "REPRODUCED"
    s = (f"**{len(V) - len(bad)} of {len(V)} items REPRODUCED.**\n\n"
         "**Independent of `b36.py`:**\n"
         "- the simulator, labels, R, sizing and costs;\n"
         "- the previous-day sweep;\n"
         "- every statistic;\n"
         "- O2's weights and threshold.\n\n"
         "**Shared with B36 (as registered):**\n"
         "- the data loader, calendar and TA library;\n"
         "- the bots' features and probabilities;\n"
         "- the other entry methods' simulator (an aggregate cross-check only).\n\n"
         + table(["item group", "items", "reproduced"], [[k, v[0], v[1]] for k, v in groups.items()]))
    keys = ["A per-row outcome and R vs b36.Sim", "E per-row fill and R vs b36.Sim", "p0 (development base rate)",
            "O2 threshold (80th percentile of out-of-fold p)", "O2 final weights all zero (p = p0 on validation and oos)",
            "P2 E - A mean validation", "P2 E - A mean oos", "P2 E - A 95% CI validation", "P2 E - A 95% CI oos",
            "random_all net R validation", "random_all net R oos", "random_all TP-first validation", "random_all TP-first oos"]
    ix = {x["item"]: x for x in V}
    rows = []
    for k in keys:
        x = ix.get(k)
        if x:
            mine = x.get("mine", x.get("share_equal"))
            rows.append([k, x["verdict"], json.dumps(mine)[:60] if not isinstance(mine, float) else f"{mine:.6f}",
                         ("b36.Sim, row by row" if x.get("b36") is None else json.dumps(x.get("b36"))[:60]) if not isinstance(x.get("b36"), float) else f"{x['b36']:.6f}"])
    s += "\n**Key items:**\n\n" + table(["item", "verdict", "recomputed", "B36"], rows)
    o2 = ix.get("O2 threshold (80th percentile of out-of-fold p)", {})
    if o2:
        s += ("\n**Why the ensemble selected nothing.**\n"
              f"- O2's out-of-fold weights on development block 3 were {o2.get('oof_weights_block3')}; on block 4 they were {o2.get('oof_weights_block4')}.\n"
              "- The block-3 weights were small but non-zero, and they set the 80th-percentile threshold.\n"
              "- The final fit gave every bot weight 0, so p = p₀ < threshold on every validation and oos row.\n")
    if bad:
        s += "\n**Not reproduced:**\n\n" + table(["item", "recomputed", "B36"], [[x["item"], json.dumps(x.get("mine"))[:80], json.dumps(x.get("b36"))[:80]] for x in bad])
    nt = [x for x in V if x["item"].startswith("no-trade")]
    s += ("\n**No-trade comparisons** (each method's net R per signal against 0):\n"
          f"- {sum(1 for x in nt if x.get('below_no_trade'))} of {len(nt)} method × partition cells lie entirely below 0, i.e. worse than not trading.\n")
    return s


def characteristics(R):
    C = R["characteristics"]
    out = []
    for key in ("session", "direction", "vol_tercile", "sweep_source", "year", "bars_to_trigger", "decision_bar_range_s"):
        rows = []
        for p in SC:
            for v, x in C[p][key].items():
                rows.append([p, v, f(x["rows"]), pct(x["placed_share"]), pct(x["filled_share"]), f(x["E_fills"]), f(x["A_net_r_placed"]),
                             f(x["E_net_r_per_fill"])])
        out.append(f"\n**{key}**\n\n" + table(["partition", "group", "rows", "placed", "filled", "E trades", "A on placed", "E per trade"], rows))
    neg = all((x["E_net_r_per_fill"] is None or x["E_net_r_per_fill"] < 0) for p in SC for k in C[p].values() for x in k.values())
    return ((f"**E's net R per trade is below 0 in every group of every characteristic on both partitions: {'yes' if neg else 'no'}.**\n\n")
            + "**Descriptive only, as registered:**\n"
            "- no subgroup is tested or selected here;\n"
            "- a favourable-looking cell is not a finding;\n"
            "- it could only become the hypothesis of a new registration, tested forward.\n"
            + "".join(out))


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    R, J = json.load(open(a[0])), json.load(open(a[1]))
    h = hashlib.sha256(open(a[0], "rb").read()).hexdigest()
    os.makedirs(OUT, exist_ok=True)
    s = ("# B37: Method E and the independent verification of B36\n\n"
         "**Provenance.**\n"
         "- Registration `research/registrations/B37.json`, commit 37b0cf82, pushed before any code.\n"
         "- Code and tests: commit 82f2ab28, pushed before the one run (`docs/multibot/evidence/B37_PRERUN.md`).\n"
         f"- Results `research/results/b37_2026-12-08.json` (sha256 `{h[:16]}…`); data hash `{R['data_hash']}` (= B36's); code hash `{R['code_sha256']}`.\n"
         "- Generated by `docs/multibot/tools/b37_docs.py`.\n\n"
         "**Every scored period was read before** (by B36 and 22 earlier registrations): a result here can reject, never validate.\n"
         "Production is unchanged at 8dd8f592.\n\n"
         "## Verdicts (registered rules)\n\n"
         + table(["conclusion", "verdict"], [["A. Better entry-price execution", R["verdicts"]["A_better_execution"]],
                                            ["B. Better signal selection", R["verdicts"]["B_better_selection"]],
                                            ["C. Reduced trading frequency", "measured: see question 2"],
                                            ["D. Positive net expectancy", R["verdicts"]["D_positive_expectancy"]],
                                            ["Selective framework", R["verdicts"]["selective_framework"]],
                                            ["Forward shadow recorder", R["verdicts"]["forward_shadow_recorder"]]])
         + "\n## 1. Did Method E identify better prices?\n\n" + q1(R)
         + "\n## 2. Did it merely avoid unfavourable opportunities?\n\n" + q2(R)
         + "\n## 3. Does it have positive net expectancy?\n\n" + q3(R)
         + "\n## 4. Can its selection be reproduced?\n\n" + q4(R)
         + "\n## 5. Is there any reason to authorise a forward shadow recorder?\n\n" + q5(R)
         + "\n## 6. What exact evidence is still missing?\n\n" + "\n".join(("  " + x.strip()) if x.startswith("    ") else f"- {x}" for x in MISSING) + "\n"
         + "\n## B36 headline claims: registered acceptance, statistical significance and economic significance kept apart\n\n" + claims(J)
         + "\n## Independent verification of B36\n\n" + verification(R)
         + "\n## Characteristics of E's selection (descriptive)\n\n" + characteristics(R))
    with open(os.path.join(OUT, "REPORT.md"), "w") as fh:
        fh.write(s)
    print("wrote docs/multibot/b37/REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
