# 9. Feature ablation, interactions and calibration

Read-only synthesis, 12 December 2026. Sources are named per row.

**Terms used below.**
- **Brier skill** = improvement in probability accuracy over always stating the base rate. 0 means no improvement; negative is worse.
- **Ablation** = removing one input and measuring how much worse the model gets.
- **Lift** = target-first rate minus the matched random rate, in percentage points.
- **Out-of-sample** = data the model had not been built or tuned on.

## A. Ablation: does removing a factor make the model worse?

### B36: leave one bot out of the chosen aggregator

Data: 474,466 five-minute bars, 2020-03 → 2026-12; validation and out-of-sample partitions (`docs/multibot/b36/REPORT_I_VALIDATION_ABLATION.md`).

| Bot removed | Brier increase without it, validation / out-of-sample | Holm p | Verdict |
|---|---|---|---|
| B1 trend | +0.000000 / +0.000000 | 1.00 | redundant |
| B2 liquidity | +0.000000 / +0.000000 | 1.00 | redundant |
| B3 structure | +0.000000 / +0.000000 | 1.00 | redundant |
| B4 volatility / regime | +0.000000 / +0.000000 | 1.00 | redundant |
| B5 macro | +0.000000 / +0.000000 | 1.00 | redundant |

The aggregator gave every bot zero weight, because none had positive Brier skill on held-out folds. Removing any one changes nothing.

### Standalone skill per bot

From `docs/multibot/b36/REPORT_B_C_BOTS.md`:

| Bot | Out-of-sample AUC | Brier skill [95%] | Lift interval of selected trades |
|---|---|---|---|
| Trend | 0.499 | −0.0001 [−0.0007, +0.0005] | selected none |
| Liquidity | 0.492 | −0.0009 [−0.0020, +0.0003] | [−2.0, +2.5] |
| Structure | 0.490 | −0.0006 [−0.0013, +0.0002] | [−2.7, +4.2] |
| Volatility / regime | 0.510 | +0.0003 [−0.0005, +0.0011] | [−1.4, +6.6] |
| Macro | 0.504 | +0.0001 [−0.0002, +0.0003] | selected none |

## B. Incremental value of adding filters

B34, out-of-sample, change in lift from adding the filter, units with at least 30 trades (`research/B34_RESULTS.md` §4):

| Filter added | Units | Mean change | Units improved | Trades kept |
|---|---|---|---|---|
| M: 1h / 4h / daily trend agreement | 65 | +0.37 points | 60% | 34% |
| O: news-proxy exclusion | 70 | +0.10 points | 57% | 92% |
| M + O | 65 | +0.54 points | 65% | 32% |

## C. Interactions and false confidence

| Interaction | Finding | Source |
|---|---|---|
| Factors useful only in combination | None found. Sequences (B3), four-way confirmation (B17, p 0.072) and 55-feature models (B22) all failed out of sample. | docs 5, 7 |
| Factors that contradict | Full multi-timeframe agreement gave **36.5%** at ±$13, worse than random (B6). B19's development gain (+$2.32 per oz) reversed on validation (−$3.04). | catalogue; `B19_RESULTS.md` |
| Combinations that create false confidence | The B23 raw-ensemble tail: 62.2% top 0.5% on development fell to **52.8% of 394 on validation** (95% 30–76%). The engine's 15m signals: 64.0% of 50 (interval −27 to +29 points vs random). | `B22_RESULTS.md`; `B34_RESULTS.md` §6 |
| "A majority of bullish indicators = 90%" | Not supported. Calibrated combinations stay at the base rate. | below |

## D. Calibration

| Study | Models | Calibration | Out-of-sample result |
|---|---|---|---|
| B22 | logistic, naive Bayes, random forest, HGB, XGBoost, LightGBM, ensemble | raw / isotonic / Platt | AUC 0.478–0.504. Log loss 0.6910 against the constant's 0.6904: **worse than stating the base rate**. |
| B34 | logistic, gradient boosting, random forest | Platt / isotonic; walk-forward 2023–2026 | Brier skill −0.0045 to −0.0002; per year −0.006 to +0.0015; no lower bound above 0 |
| B35 | Bayesian cells, HMM, CUSUM, permutation entropy, competing risks | — | Brier skill −0.0009 to +0.0007; AUC 0.487–0.523 |
| B36 Bot 7 | Platt map fitted on development, out-of-fold | p' = logistic(+0.2106 − 0.1795 · logit p) | **NOT CALIBRATED:** p constant on scored rows |
| B34 Time Machine method | published procedure applied to gold | reliability slope | random entries: slope 0.41, skill −0.003. Mechanism trades: slope −0.43, skill −0.021. **NOT RELIABLE.** |

**Reliability diagram, as recorded** (`research/results/b34_2026-12-02.json`, `time_machine`; out-of-sample):

| Stated probability bin | Random entries: n / mean stated / observed | Mechanism trades: n / mean stated / observed |
|---|---|---|
| 0.3–0.4 | 2 / 0.39 / 0.50 | 3 / 0.39 / 0.33 |
| 0.4–0.5 | 196 / 0.47 / 0.57 | 176 / 0.48 / 0.60 |
| 0.5–0.6 | 927 / 0.55 / 0.56 | 975 / 0.55 / 0.57 |
| 0.6–0.7 | 360 / 0.63 / 0.62 | 336 / 0.63 / 0.56 |
| 0.7–0.8 | 10 / 0.71 / 0.50 | 9 / 0.71 / 0.56 |

How to read it:
- **Mechanism trades:** a higher stated probability did **not** come with a higher observed rate (0.60 → 0.57 → 0.56).
- **Random entries:** the observed rates stay between 0.50 and 0.62 whatever was stated.
- **Conclusion:** the stated probabilities carry no information.

**Simple versus complex models.** Logistic regression (the simple baseline) and gradient boosting / LightGBM (complex) score the same: AUC about 0.50. Under the directive's rule, keep complex models only if they improve out-of-sample, so no complex model is retained.

## Update 12 Dec 2026: filters added to fixed entries on never-read data

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

Each filter was tested on the same entries in the QPEE-LB1 test, 2018–2019, +15 s:

| Filter added | Change in lift vs the unfiltered entry | Trades kept |
|---|---|---|
| H2's 1-hour trend rule on main-level breakouts | −9.1 → −15.6 points | 160 of 253 |
| H2's 1-hour trend rule on swing breakouts | −1.3 → −4.7 | 99 of 213 |
| H2's confirmation bar on main-level sweeps | −2.2 → +1.9 (n.s.) | 103 of 229 |
| H2's confirmation bar on swing sweeps | +0.1 → +4.5 (n.s.) | 88 of 185 |

**None of these changes is significant, and the trend rule's is negative.** Fewer trades is not reported as better accuracy (`CLAUDE.md`). Calibration is unchanged: no new probability model was built.

## Verdict

**NO VALIDATED EDGE.**
- No factor adds independent predictive value.
- No combination improves out-of-sample skill.
- No probability model is calibrated beyond the base rate.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
