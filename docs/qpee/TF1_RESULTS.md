# QPEE-TF1 results: tick flow in the alert bar

**Verdict: NO TICK-FLOW EDGE.** None of the four registered tick-flow filters made QPEE-LB1's sweep or breakout entries
reach +$10 (scaled) before the stop more often than matched random entries, and every filter's net R per trade after
today's cost is below zero. Nothing goes to a forward test (Phase 2 needed a pass). No alert, engine, Pine or freeze-key
change. NO VALIDATED EDGE = NO TRADE stands.

| | |
|---|---|
| Operator | 14 Dec 2026: "Site is now reading the tick data as well. Can we improve the accuracy?" → "2" (the alerts) → "Approved" (proposal `docs/qpee/PROPOSAL_QPEE_TF1.md`) |
| Registration | `research/registrations/QPEE-TF1.json`, committed (15cb5d783) before any code |
| Code | `quantum/research/qpee_tf1.py` (sha256/16 `a24bbc1ed389d02d`), committed (f29b093d0) before the run; 15 tests on synthetic ticks; mutation test 29 of 29 killed (`audit/tools/mutation_qpee_tf1.py`) |
| Reused unchanged | QPEE-LB1's events, R1 / E0 entries, exits, costs, matched random control and statistics; the five pinned files' hashes equal the registration's (checked inside the run) |
| Run | GitHub Actions run 49404178582, 14 Dec 22:07–22:28 UTC, one run (the result file refuses a second); HistData ticks 2010–2019, the QPEE-SW1 cache (minute files `fe16d6701dc89a3c`) |
| Data status | Read data: every year's prices and the base events' outcomes were read by QPEE-SW1 / -NR1 / -LB1. The tick-flow features had never been computed. A pass could only have read PROMISING ON READ DATA. |
| Outputs | `research/results/qpee_tf1.json`; 4 lines in `research/trials.jsonl`; `docs/qpee/TF1_TABLES.md` (generated, every number) |

## The decision (registered family: the four filters at +$10, Holm over four)

| Filter | What it keeps | Decided | Target first | Matched random | Lift, points [95%] | Holm p | Net R / trade [95%] | Verdict |
|---|---|---|---|---|---|---|---|---|
| TF-S1 | sweeps whose flow beyond the swept level ran against the reversal (Fw > 0) | 1,064 | 36.4% | 35.9% | +0.2 [−3.2, +3.5] | 1.00 | −0.108 [−0.188, −0.029] | FAIL |
| TF-S2 | sweeps whose flow in the bar's last 5 minutes had turned the trade's way (Fl > 0) | 1,264 | 36.5% | 37.2% | −1.2 [−4.3, +1.8] | 1.00 | −0.143 [−0.215, −0.071] | FAIL |
| TF-B1 | breakouts whose bar flow agrees with the break (Fd > 0) | 1,785 | 55.9% | 54.8% | +0.5 [−2.3, +3.4] | 1.00 | −0.041 [−0.082, +0.000] | FAIL |
| TF-B2 | the same on above-normal activity (Fd > 0 and N > 1) | 1,531 | 55.5% | 55.1% | −0.3 [−3.3, +2.8] | 1.00 | −0.049 [−0.093, −0.004] | FAIL |

Pass needed all three: a positive lift with Holm p < 0.05, a net R lower bound above 0, and 300 or more decided trades.
Each filter had 1,064–1,785 decided trades, so the sample was large enough: the lift it could detect with 80 % power
was 3.6–4.2 points. A lift of that size or more is unlikely to have been missed; the measured lifts are all within
±1.2 points of random.

## What else was measured (reported, deciding nothing)

- **The base events, unfiltered** (2,131 sweeps, 2,597 breakouts kept): +$10 first 35.6 % (sweeps, R1) and 54.8 %
  (breakouts, E0), each within 1.3 points of its matched random entries; net R −0.162 and −0.060 per trade. The
  filters start from no edge and do not create one.
- **+$15 and +$20:** no filter beats random by more than 2.4 points at either target; every net R stays below zero.
- **Kept minus dropped** (12 comparisons, not corrected for multiplicity): one interval excludes zero, TF-B1 at +$15,
  +5.1 points [+0.9, +9.3]. Against matched random the kept breakouts show no lift (47.4 % vs 45.7 %, +0.7); the gap is
  the dropped breakouts doing worse than random, not the kept ones doing better. It is not a candidate: it was not the
  registered test, and it would need its own proposal and unseen data.
- **The features.** The bar's flow is almost balanced: the middle half of event bars has Fd between −0.023 and +0.021
  (sweeps) and between −0.004 and +0.042 (breakouts), i.e. within about 2–4 % of an even split of up- and down-ticks,
  with 435–2,631 classed ticks per event bar (10th–90th percentile). Fw was MISSING for 215 of 2,131 sweeps (fewer than
  5 ticks beyond the level); N for 13 events; Fd and Fl for none.

## What it means for the alerts

Tick counts inside the alert bar — up-ticks against down-ticks, in the bar, beyond the swept level, in its last five
minutes, on heavy or normal activity — carry no information about whether the sweep or breakout reaches +$10 before
its stop. This matches B5 (74.5 million real COMEX trades with aggressor side: AUC 0.50). The website's tick footprint
strip stays what it is labelled: a display, not a signal. Phase 2 (a continuous cloud feed applied silently to the
live alerts) is not started; it required a Phase 1 pass.

## Readings fixed before the run

As written in the code's docstring before the run (f29b093d0): the mid rounded to 4 decimals so equal quotes are
equal numbers; the tick rule runs through each New York 17:00 trading day; N's baseline is the previous 20 trading days
that have ticks in the same New York 15-minute slot (MISSING below 10 such days or at a zero median); Fw is defined
for sweeps only. No reading was changed after the run.
