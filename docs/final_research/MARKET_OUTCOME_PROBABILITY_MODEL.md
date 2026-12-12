# 6. Market outcome probabilities: what can be stated, and what the models showed

Read-only synthesis, 12 December 2026. Sources are named per row.

**Terms used below.**
- **Lift** = target-first rate minus the matched random rate, in percentage points.
- **Out-of-sample** = data the method had not been built or tuned on.
- **R** = the $650 risk unit; a full stop-out is about −1 R.
- **Brier skill** = improvement in probability accuracy over always stating the base rate. 0 means no improvement; negative is worse.

## A. The probabilities that can be stated with evidence today

No conditional model has beaten the base rate on data it had not seen (§C). So the only probabilities supported by evidence are the **unconditional rates for an entry at a random moment**.

**Source and conditions.** QPEE-A:
- data: 78,286 entries on 475,291 five-minute bars, 2020-03 → 2026-12;
- stop and target in fixed dollars, levels from the fill;
- 24 trading hours;
- clustered 95% intervals;
- `docs/qpee/STUDY_A_RESULTS.md` §2.

| Outcome, $13 stop | No cost (mid) | Executable, today's cost (C2) | Neither level within 24 trading h |
|---|---|---|---|
| +$10 before the stop | 56.5% (geometric; `03_EVIDENCE_SYNTHESIS.md` §1.2: 56.18% of 77,486) | — | — |
| **+$15 before the stop** | 45.6% | **43.0% [42.7, 43.3]** | 21.3% |
| **+$20 before the stop** | 36.5% | **34.2% [33.7, 34.8]** | 28.0% |
| Stop before +$15 | 54.4% of decided trades | 57.0% of decided trades | — |
| Break-even rate needed, +$15 / +$20 | — | 46.7% / 39.7% | — |

### A pullback before the target is not the opposite of continuation

B16 measured both at once (`research/B16_RESULTS.md`):

| Rule | Reaches +$15 **at some point** in the day (stop ignored) | Reaches +$15 **before** −$13 |
|---|---|---|
| Sweeps | 64.7% | 46.6% |
| Breakouts | 65.4% | 46.1% |
| Random entries | 66.4% long / 63.7% short | 46.2% |

**About one move in three that eventually reaches +$15 first pulls back $13 against the entry.**
- That adverse pullback is what the stop prices in.
- No tested rule lowered it relative to random.

### Adverse excursion and timing after sweeps

QPEE-SW1, primary cell, 2010–2015 (`docs/qpee/SWEEP_STUDY_TABLES.md`). **MAE** = maximum adverse excursion, the furthest price moved against the trade.

| Entry | MAE p50 / p75 (in s = price / 3600) | Minutes to target p50 | Minutes to stop p50 |
|---|---|---|---|
| R1 +15 s | 5.2 / 6.4 | 115.9 | 49.4 |
| R3 +15 s | 6.6 / 10.5 | 162.4 | 113.6 |
| C1 +15 s | 6.7 / 10.3 | 146.6 | 92.4 |

## B. The six-outcome model of directive §6: class rules fixed now, not yet tested

The directive asks that the classes be defined before any test. These rules are fixed here, so that any future test cannot adjust them after seeing outcomes.

**Common conditions.**
- **Horizon:** 24 trading hours from the decision.
- **Prices:** mid.
- **Scale:** s = price / 3600.
- **Anchor:** D = the decision price; ATR = ATR(14) at the decision bar.

| Class | Rule (exclusive, checked in this order) |
|---|---|
| 1. Immediate bullish continuation | +15 s is reached before −0.5 ATR, and before −13 s |
| 2. Bullish continuation after pullback | −0.5 ATR is reached first, then +15 s before −13 s |
| 3. Immediate bearish continuation | mirror of 1 |
| 4. Bearish continuation after pullback | mirror of 2 |
| 5. Failed breakout / reversal | only for breakout decisions: price closes back inside the broken level within 4 bars, then reaches 15 s on the far side before 13 s on the breakout side |
| 6. Range / no clear direction | neither +15 s nor −15 s is reached within the horizon |

**Separate conditional probabilities,** reported alongside the classes:
- P(+10 / +15 / +20 s before −13 s);
- P(an adverse move of 0.5 ATR before the target);
- P(stop first);
- P(neither).

**Status: NOT BUILT, NOT TESTED.** Building and testing it is a new study (doc 10 §3).

## C. What conditional models have shown so far

| Model | Inputs | Out-of-sample result | Source |
|---|---|---|---|
| B22 / B23: logistic, naive Bayes, random forest, histogram gradient boosting, XGBoost, LightGBM, ensemble; raw / isotonic / Platt | 55 features covering every confirmation family | AUC 0.478–0.504. Log loss 0.6910 against 0.6904 for the constant. The frozen top tail reached 52.8% of 394 on validation (95% 30–76%). | `research/B22_RESULTS.md` |
| B34: logistic, gradient boosting, random forest × Platt / isotonic; walk-forward 2023–2026 | mechanism flags, timeframe context | Brier skill −0.0045 to −0.0002; AUC 0.498–0.508. By year: −0.006 to +0.0015, no year's lower bound above 0. | `research/B34_RESULTS.md` §1 |
| B35: Bayesian cells, HMM, CUSUM, entropy, competing risks | 78,148 rows | Brier skill −0.0009 to +0.0007; AUC 0.487–0.523 | `research/B35_RESULTS.md` |
| B36: 5 bots + 4 aggregators + Platt (Bot 7) | trend, liquidity, structure, volatility, macro | every bot NO DEMONSTRATED PREDICTIVE VALUE. Bot 7 NOT CALIBRATED: its probability is constant on scored rows. | `docs/multibot/b36/README.md` |
| B34: the Time Machine method | its published procedure, applied to gold | random entries: skill −0.003, calibration slope 0.41. Mechanism trades: skill −0.021, slope −0.43. **NOT RELIABLE.** | `research/B34_RESULTS.md` |

**What a six-class model would add.**
- It would split the same direction question into classes. It adds no information about direction.
- With binary skill at zero on these inputs, the prior expectation for class skill is also zero.
- The one genuinely different output is the "range / neither" class. That is a size and volatility question, and volatility does predict size (B35 T6; doc 9).

## Verdict

- **Integrated outcome-probability model: INSUFFICIENT DATA.** The six-class model has not been built. The binary models built on the same inputs show **NO VALIDATED EDGE** (Brier skill about 0).
- **Probabilities an alert may state today:** only the unconditional rates in §A, labelled **UNVERIFIED (geometric, no demonstrated edge)**.
