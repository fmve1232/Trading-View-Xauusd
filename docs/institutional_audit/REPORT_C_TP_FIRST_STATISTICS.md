# Report C — TP-first statistical report: +$10 before the stop (2 Dec 2026)

## C1. Definitions

**The race**
- **TP** is +$10 of XAU/USD price from the executable entry: the next 5m open after the decision bar closes.
- **SL** is the strategy's predefined stop: **$13**, the production phone plan's fixed stop.
- **Which comes first** is decided on 5-minute bars:
  - a bar that touches both counts as the stop (conservative);
  - a bar that opens beyond a level fills at its open;
  - the horizon is 24 hours; a trade that hits neither is "neither-hit".
- **Research scaling:** the levels are $10 × s and $13 × s, with s = price / 3600. That is $10 at today's price, and $5 in 2020 when gold was at $1,800.

**$10 of price is not $10 of profit**
- One lot is 100 oz (assumed; the broker's contract specification has not been supplied).
- At a $13 stop, the $650 risk budget including the modelled cost gives **0.46 lot**: $650 / ((13 + 0.97) × 100), rounded down to 0.01.
- At 0.46 lot:
  - +$10 of price is **+$460 gross**, about **+$415 net** of modelled costs;
  - the stop is **−$643** including cost.
- Break-even therefore needs about 643 / (415 + 643) ≈ **61%** TP-first. B33's per-trade cost model gives 60.2% at $13.
- At 0.01 lot, +$10 of price is +$10.

**Costs are MODELLED**, not measured (Report A5):
- session spread $0.18–0.50 per oz;
- 2 × $0.20 slippage;
- $0.07 commission;
- × 3 around releases;
- +$0.20 on stop exits.

**Statistics**
- Wilson 95% intervals on the decided trades.
- Matched random entries: same direction, same decision timeframe's bars, ±60 minutes of New York time, same volatility tercile, same partition, other days; raced with the same stop, target, costs and horizon.
- Day-block bootstrap (4,000) for differences and net R; Holm across units.

## C2. The no-edge reference: what the stop distance alone gives

B33 Part A, 77,000+ random hourly entries per stop, out-of-sample (2026-01 → 2026-11):

| Stop | Geometric S / (T + S) | TP-first, random entries | Net $ / oz | Net break-even |
|---|---|---|---|---|
| $5 | 33.3% | 33.8% | −0.80 | 39.2% |
| $10 | 50.0% | 49.7% | −0.92 | 54.3% |
| **$13** | **56.5%** | **56.3%** | **−0.89** | **60.2%** |
| $20 | 66.7% | 66.0% | −1.03 | 69.5% |
| $30 | 75.0% | 73.5% | −1.47 | 77.1% |
| $90 | 90.0% | 93.0% (7–25% time out) | −2.17 | 90.8% |

**The probability of +$10 first is set by the stop distance.** A higher TP-first rate is bought with a wider stop, and the net result stays negative at every stop.

## C3. Every tested mechanism, pooled (B34: 74 units, mechanisms A–N × 5m–4h)

| Partition | Decided | TP-first | SL-first | Matched random | Net R | Net $ / trade at $650 risk |
|---|---|---|---|---|---|---|
| Development (2020-04 → 2023-01) | 79,073 | 55.93% | 44.07% | 56.40% | — | −$98 |
| Validation (2023-01 → 2024-06) | 35,130 | 56.35% | 43.65% | 56.27% | — | −$87 |
| **Out-of-sample (2024-07 → 2026-11)** | **84,537** | **56.79%** | **43.21%** | **56.21%** | **−0.076** | **−$44** |
| Fresh (18 Nov → 2 Dec) | 1,915 | 56.81% | 43.19% | 55.10% | — | −$45 |

**Out-of-sample, per unit (70 units with at least 30 trades)**

| Measure | Value |
|---|---|
| Neither-hit within 24 hours | at most 0.6% of trades |
| Average favourable excursion before exit | $8.84 per oz (pooled; units $8.36–9.96) |
| Average adverse excursion | $9.32 per oz (units $7.38–9.98) |
| Profit factor | 0.70–1.14 (median 0.84) |
| Net $ per trade | −$92 to +$32 |
| Median maximum drawdown | $41,091 over 2.4 years at $650 risk per trade |
| Median minutes to TP when won | 50–185 |
| Trades per month | 1 to 118 per unit |

Per-timeframe, session, regime and filter breakdowns: `research/B34_RESULTS.md` §3–5. Every unit: `research/B34_TABLES.md`.

**Significance**
- **Statistical:** 0 of 74 primary units and 0 of 222 filtered units are significant after Holm. The best, K_30m, has Holm p 0.073.
- **Economic:** 0 units have a net R 95% lower bound above 0.
- **Verdict:** NOT SUPPORTED for every unit, or INSUFFICIENT where n < 30.

## C4. Production and live records

| Source | Decided | TP +$10 before SL −$13 [Wilson 95%] | No-edge | Reading |
|---|---|---|---|---|
| Engine signals, live forward (B15–B15c) | 35 | 60.0% [43.6, 74.4] | 56.5% | No edge demonstrated. 35 trades cannot separate 56.5% from 60%. |
| C1 confirmed setups, live | 121 | 51.2% [42.4, 60.0] | 56.5% | Below no-edge |
| Engine rebuild 15m (web.10, from 10 Sep) | 50 | 64.0% [50, 76] | 59.3% matched random | Diff +4.7 [−27.5, +29.2] |
| Engine rebuild 1h | 67 | 43.3% [32, 55] | 58.6% matched random | Diff −16.2 [−32.1, −1.3]: worse than random |

**Sample size needed to show an edge** (one-sided α 0.05, power 0.8; n ≈ 6.18 × p(1 − p) / δ²):

| Edge over 56.5% | Decided trades needed |
|---|---|
| +10 points | about **150** |
| +5 points | about **610** |
| +3 points | about **1,690** |

At the engine's live rate of about 1–2 decided signals a day, a +5-point edge needs **one to two years** of forward record.

## C5. Probability models and calibration (B34 Part C)

**Inputs:**
- rows are every distinct entry the 74 units took: development 51,231; validation 23,098; out-of-sample 53,765; fresh 1,108;
- features are the mechanisms that fired on every timeframe, direction, session, volatility, 1h / 4h / daily trend agreement, room to PDH / PDL, the news window, hour and weekday;
- each model was fit on development, calibrated on validation and evaluated once out-of-sample.

| Model | Calibration | Out-of-sample Brier | Constant 56.52% Brier | Brier skill [95%] | AUC | Calibration slope | Verdict |
|---|---|---|---|---|---|---|---|
| Logistic (L2) | raw | 0.2463 | 0.2455 | −0.0032 [−0.0054, −0.0010] | 0.500 | −0.02 | — |
| Logistic | Platt | 0.2455 | 0.2455 | −0.0002 [−0.0005, +0.0001] | 0.500 | 0.06 | NO VALIDATED PROBABILITY |
| Logistic | isotonic | 0.2456 | 0.2455 | −0.0005 [−0.0009, −0.0001] | 0.498 | −0.02 | — |
| Gradient boosting | raw | 0.2466 | 0.2455 | −0.0045 [−0.0078, −0.0012] | 0.507 | 0.06 | — |
| Gradient boosting | Platt | 0.2456 | 0.2455 | −0.0004 [−0.0011, +0.0004] | 0.507 | 0.06 | NO VALIDATED PROBABILITY |
| Gradient boosting | isotonic | 0.2462 | 0.2455 | −0.0030 [−0.0052, −0.0010] | 0.508 | 0.02 | — |
| Random forest | raw | 0.2456 | 0.2455 | −0.0004 [−0.0014, +0.0005] | 0.503 | 0.06 | — |
| Random forest | Platt | 0.2455 | 0.2455 | −0.0002 [−0.0004, −0.0000] | 0.503 | 0.06 | NO VALIDATED PROBABILITY |
| Random forest | isotonic | 0.2459 | 0.2455 | −0.0017 [−0.0030, −0.0004] | 0.502 | −0.00 | — |

- **Reliability:**
  - Every calibrated model places almost every out-of-sample entry in the 50–60% bin. Gradient boosting with Platt: 53,764 of 53,765 entries, mean prediction 56.0%, realised 56.7%.
  - There is nothing to sort: the models cannot tell a 50% entry from a 65% one.
- **Decision test:** a threshold was chosen on validation and applied once out-of-sample. Examples:
  - logistic, threshold 0.56: 22,820 trades, TP-first 56.7% against random 56.6%, net R −0.079 [−0.099, −0.059];
  - gradient boosting, threshold 0.58: 520 trades, +2.0 points [−4.5, +8.6], net R −0.055 [−0.178, +0.070].
- **Walk-forward** (expanding window, refit yearly), Brier skill against the constant:

| Year | Logistic | Gradient boosting | AUC |
|---|---|---|---|
| 2023 | −0.003 | −0.001 | 0.50–0.52 |
| 2024 | −0.006 | −0.005 | 0.47–0.49 |
| 2025 | +0.0015 | +0.0011 | 0.52–0.53 |
| 2026 | −0.001 | −0.002 | 0.50 |

  No year's lower bound is above 0.
- **Time Machine method** (Report D1.6): Brier skill −0.003 on random entries and −0.021 on mechanism trades. NOT RELIABLE.

**Answer to the mandate's section 9:**
- The architecture can host these models; Part C ran all three with both calibrations. **None yields a probability that is better than the constant geometric rate**, so per the rule, **no model may output a probability**.
- **Kelly stays disabled.**
- The only defensible statement for any alert is "TP-first probability **UNVERIFIED**; geometric no-edge rate for this stop and target 56.5%".

## C6. Conclusion

| Question | Measured answer |
|---|---|
| TP-first % at +$10 / −$13 | 56.8% out-of-sample across 84,537 trades of 74 rules. Engine live: 60.0% [43.6, 74.4] on 35. C1 live: 51.2% [42.4, 60.0] on 121. |
| Better than matched random? | +0.6 points pooled; no unit significant after Holm |
| Net expectancy after costs | Negative: about −$44 per $650-risk trade out-of-sample (−0.076 R) |
| Statistically meaningful improvement? | **No** |
| Economically meaningful improvement? | **No** |
| Decision | **NO TRADE — INSUFFICIENT EVIDENCE** |
