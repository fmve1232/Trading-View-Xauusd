# Broker replay: correction report (12 Dec 2026)

**Generated** by `audit/tools/broker_corrections_doc.py` from the committed aggregates in `docs/multibot/evidence/broker_2026-12-12/`. Those aggregates are reproducible from the private MT5 exports and committed code (section 5).

**Scope.** This report answers the operator's six review points on `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md` using existing recorded data only. Two kinds of computation were done:
1. **Reproduction runs** of the committed commands on the same inputs.
2. **The `corrections` command** (`audit/tools/broker_replay.py`). It takes the **same** 6,304 random entries and races as `geometry`, with every cost line separated, and adds the intervals and inventories below.

**What was not done.** No new entry rule, stop, target, parameter, data source or experiment. No production, alert or paid-service change.

## Corrections

| # | Stated (where) | Correct | Why |
|---|---|---|---|
| C1 | "Random entries 38.3% / 52.7% / 69.0%" beside "about 56% with your $13 stop" (evaluation §4, chat) | Both are right, but the table did not say the stop. 38.3 / 52.7 / 69.0 are matched random entries with **each trade's own stop** (median $6.19 / $10.87 / $23.06). 55.7% is random entries with a **fixed $13** stop. | Section 1 |
| C2 | +$10 / −$13: net −0.021 R [−0.033, −0.008] (evaluation §5) | **-0.046 R**, 3-day-block interval [-0.056, -0.035] | The first figure had commission only; slippage and swap were left out (section 2) |
| C3 | Wide-stop net R, e.g. +$10 / −$100: +0.016 R (evaluation §5) | **+0.009 R** [-0.015, +0.033] | Same omission. Every wide-stop interval still includes 0. |
| C4 | "Risks $650 to make $65" (+$10 / $100 stop); "about $100" for +$15 (evaluation §5, chat) | **0.06 lots: win $60, loss $601**; +$15 / $100: win $90; +$10 / $75: 0.08 lots, win $79, loss $601 | The registered $650 rule rounds **down** to 0.01 lot, so the risk is below $650 (section 4) |
| C5 | "54,838 bars", "13,538 ticks", "the last line is cut mid-row" (evaluation §1, `EXECUTION_DATA_REQUIREMENTS.md` §7) | **54,839 bars, 13,539 ticks.** The last row of each file is complete but has no line ending. The files stop on 26 Oct 2026 (M1) and 2 Jan 2020 10:28 (ticks), long before the end dates in their names. | Recounted with the export reader |
| C6 | H4 5m website R −0.199 = gross −0.046 − cost 0.154 (evaluation §4). The split was computed outside the committed tools. | Now produced by `corrections` (`ledger_costs`) from the ledger's own fields: n 541, mean R -0.200, gross -0.046, modelled cost 0.154 R (median $0.77 per trade). The −0.199 figure is the mean over the 526 replayed trades. | Unchanged in substance; now reproducible |

## 1. The random-entry figures, reconciled

| Figure | Entries | Stop | Target | Horizon | Prices | Costs inside the figure | Sample |
|---|---|---|---|---|---|---|---|
| **38.3%** matched random for H4 5m | per trade: the same direction at the same UTC minute of the day on every other UTC day of the span with a broker bar then | **each trade's own** alert stop (median $6.19, mean $7.08) | +$10 | 4,320 broker minutes | broker M1, bid / ask = bid + spread field | spread only (hit rates exclude commission, slippage and swap) | 525 trades; the figure is the mean of the trades' control shares (≥ 5 decided control races each) |
| **52.7%** matched random for H4 15m | per trade: the same direction at the same UTC minute of the day on every other UTC day of the span with a broker bar then | **each trade's own** alert stop (median $10.87, mean $12.01) | +$10 | 4,320 broker minutes | broker M1, bid / ask = bid + spread field | spread only (hit rates exclude commission, slippage and swap) | 166 trades; the figure is the mean of the trades' control shares (≥ 5 decided control races each) |
| **69.0%** matched random for H4 1h | per trade: the same direction at the same UTC minute of the day on every other UTC day of the span with a broker bar then | **each trade's own** alert stop (median $23.06, mean $25.91) | +$10 | 4,320 broker minutes | broker M1, bid / ask = bid + spread field | spread only (hit rates exclude commission, slippage and swap) | 40 trades; the figure is the mean of the trades' control shares (≥ 5 decided control races each) |
| **55.7%** ("about 56%") | every 15th broker minute, both directions | **fixed $13** | +$10 | 4,320 broker minutes | same | spread only | 6291 decided of 6304 |

**The stops explain the difference.** A race with no information reaches +T before −S with probability S / (S + T). Averaged over each arm's own stops this is 39.0% / 52.9% / 70.2%, and 56.5% at a fixed $13. Each measured figure sits within about 1 point of its own no-information rate. There is no contradiction; the table should have stated the stop.

**What "+$10 before the stop" means.** It is the pure race from the broker fill to +$10 or the alert's stop. It ignores the website's TP2 and its exit on an opposite signal. The website's own exit plan is replayed separately (`broker_reasons`, `broker_mean_r`).

## 2. Complete net expectancy for every stop / target geometry

**Entries and costs.**
- **Entries:** 3152 per direction (every 15th broker minute; long and short), 44 UTC days (7 Sep – 26 Oct 2026). Filled at the broker's quote: ask = bid + the bar's spread field.
- **Exits:** target or stop as levels from the fill. The stop counts first when both fall in one minute. Unresolved races are closed at the closing-side quote 4,320 minutes after the fill.
- **Spread effect:** the race on the broker's bid / ask minus the same race on mid prices.
- **Commission:** 0.0016% of the fill, once (OBSERVED).
- **Slippage:** $0.20 per entry (ASSUMED in the cost model) plus $0.07 per stop exit (OBSERVED, the model's value).
- **Swap:** −$1.07 long / −$0.47 short per New York 17:00 rollover, Wednesday ×3 (DOCUMENTED), for the nights actually held.

**Columns.** All figures are $ per oz per trade. *Net (screen spread)* is an approximation: it replaces the M1 spread field by the December screen readings ($0.37 London / New York, $0.50 Asia). *$650 position* applies the registered sizing rule (section 4).

| +T / −S | Hit rate (quotes / mid / no-info) | Hours held | Gross mid | Spread | Comm. | Slippage | Swap | **Net** [day clusters] [3-day blocks] | Net (screen spread) | Net R [3-day blocks] | Earlier figure (commission only) | $650 position: lots, win / loss, expectancy, break-even |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| +10 / −5 | 32.1% / 33.3% / 33.3% | 0.6 | +0.00 | -0.19 | -0.068 | -0.248 | -0.04 | **-0.55** [-0.71, -0.39] [-0.65, -0.45] | -0.78 | -0.110 [-0.131, -0.090] | -0.052 | 1.26: $1251 / −$647, −$69, 34.1% |
| +10 / −8 | 43.2% / 44.4% / 44.4% | 1.0 | -0.01 | -0.21 | -0.068 | -0.240 | -0.06 | **-0.59** [-0.73, -0.45] [-0.70, -0.48] | -0.82 | -0.073 [-0.088, -0.060] | -0.036 | 0.79: $785 / −$643, −$46, 45.0% |
| +10 / −10 | 48.6% / 49.9% / 50.0% | 1.2 | -0.03 | -0.25 | -0.068 | -0.236 | -0.07 | **-0.66** [-0.75, -0.57] [-0.75, -0.57] | -0.88 | -0.066 [-0.075, -0.057] | -0.035 | 0.64: $636 / −$649, −$42, 50.5% |
| +10 / −13 | 55.7% / 56.6% / 56.5% | 1.5 | +0.01 | -0.22 | -0.068 | -0.231 | -0.09 | **-0.60** [-0.76, -0.42] [-0.73, -0.46] | -0.82 | -0.046 [-0.056, -0.035] | -0.021 | 0.49: $487 / −$644, −$29, 56.9% |
| +10 / −20 | 65.8% / 66.5% / 66.7% | 2.1 | -0.07 | -0.20 | -0.068 | -0.224 | -0.11 | **-0.67** [-1.11, -0.25] [-1.03, -0.28] | -0.90 | -0.034 [-0.051, -0.014] | -0.017 | 0.32: $318 / −$644, −$22, 67.0% |
| +10 / −30 | 75.6% / 76.3% / 75.0% | 2.9 | +0.51 | -0.26 | -0.068 | -0.217 | -0.15 | **-0.19** [-1.13, +0.75] [-0.88, +0.57] | -0.42 | -0.006 [-0.029, +0.019] | +0.006 | 0.21: $209 / −$633, −$4, 75.2% |
| +10 / −50 | 85.2% / 85.5% / 83.3% | 4.6 | +1.23 | -0.17 | -0.068 | -0.210 | -0.24 | **+0.54** [-1.33, +2.33] [-0.71, +1.90] | +0.31 | +0.011 [-0.014, +0.038] | +0.020 | 0.12: $119 / −$602, +$6, 83.5% |
| +10 / −75 | 89.4% / 89.6% / 88.2% | 6.4 | +1.00 | -0.15 | -0.068 | -0.207 | -0.34 | **+0.23** [-2.23, +2.61] [-1.52, +2.21] | +0.00 | +0.003 [-0.020, +0.030] | +0.010 | 0.08: $79 / −$601, +$2, 88.3% |
| +10 / −100 | 92.9% / 93.1% / 90.9% | 8.4 | +1.83 | -0.19 | -0.068 | -0.205 | -0.46 | **+0.91** [-1.76, +3.47] [-1.54, +3.32] | +0.68 | +0.009 [-0.015, +0.033] | +0.016 | 0.06: $60 / −$601, +$5, 91.0% |
| +10 / −135 | 96.9% / 97.0% / 93.1% | 9.9 | +2.42 | -0.14 | -0.068 | -0.202 | -0.56 | **+1.45** [-1.66, +4.21] [-1.69, +4.38] | +1.22 | +0.011 [-0.013, +0.032] | +0.016 | 0.04: $40 / −$541, +$6, 93.2% |
| +10 / −150 | 97.6% / 97.7% / 93.8% | 10.2 | +2.39 | -0.16 | -0.068 | -0.202 | -0.57 | **+1.39** [-1.90, +4.25] [-2.02, +4.49] | +1.16 | +0.009 [-0.013, +0.030] | +0.014 | 0.04: $40 / −$601, +$6, 93.8% |
| +10 / −200 | 99.6% / 99.6% / 95.2% | 10.6 | +2.39 | -0.15 | -0.068 | -0.200 | -0.60 | **+1.38** [-2.38, +4.48] [-2.60, +4.66] | +1.15 | +0.007 [-0.013, +0.023] | +0.011 | 0.03: $30 / −$600, +$4, 95.3% |
| +15 / −5 | 24.0% / 24.8% / 25.0% | 0.9 | -0.03 | -0.16 | -0.068 | -0.253 | -0.06 | **-0.57** [-0.83, -0.31] [-0.79, -0.39] | -0.80 | -0.115 [-0.158, -0.078] | -0.053 | 1.26: $1881 / −$647, −$72, 25.6% |
| +15 / −8 | 33.8% / 34.5% / 34.8% | 1.3 | -0.05 | -0.16 | -0.068 | -0.246 | -0.08 | **-0.60** [-0.89, -0.33] [-0.81, -0.40] | -0.83 | -0.076 [-0.102, -0.050] | -0.034 | 0.79: $1180 / −$643, −$48, 35.3% |
| +15 / −10 | 38.8% / 39.5% / 40.0% | 1.6 | -0.10 | -0.19 | -0.068 | -0.243 | -0.10 | **-0.70** [-0.96, -0.44] [-0.88, -0.51] | -0.93 | -0.070 [-0.088, -0.051] | -0.036 | 0.64: $956 / −$649, −$45, 40.4% |
| +15 / −13 | 45.4% / 46.0% / 46.4% | 2.1 | -0.13 | -0.16 | -0.068 | -0.238 | -0.12 | **-0.71** [-0.89, -0.54] [-0.83, -0.59] | -0.94 | -0.055 [-0.064, -0.045] | -0.027 | 0.49: $732 / −$644, −$35, 46.8% |
| +15 / −20 | 56.5% / 56.9% / 57.1% | 3.0 | -0.08 | -0.14 | -0.068 | -0.230 | -0.15 | **-0.66** [-1.02, -0.30] [-0.97, -0.31] | -0.89 | -0.033 [-0.048, -0.016] | -0.014 | 0.32: $478 / −$644, −$21, 57.4% |
| +15 / −30 | 67.2% / 67.7% / 66.7% | 4.3 | +0.47 | -0.22 | -0.068 | -0.223 | -0.21 | **-0.25** [-1.36, +0.91] [-1.09, +0.69] | -0.48 | -0.008 [-0.036, +0.023] | +0.006 | 0.21: $314 / −$633, −$5, 66.9% |
| +15 / −50 | 79.3% / 79.6% / 76.9% | 7.0 | +1.63 | -0.16 | -0.068 | -0.214 | -0.35 | **+0.84** [-1.56, +3.21] [-0.68, +2.83] | +0.61 | +0.017 [-0.014, +0.057] | +0.028 | 0.12: $179 / −$602, +$10, 77.1% |
| +15 / −75 | 84.8% / 85.0% / 83.3% | 9.6 | +1.34 | -0.19 | -0.068 | -0.210 | -0.49 | **+0.38** [-2.96, +3.63] [-2.39, +3.35] | +0.15 | +0.005 [-0.032, +0.045] | +0.014 | 0.08: $119 / −$601, +$3, 83.4% |
| +15 / −100 | 90.0% / 90.1% / 87.0% | 12.3 | +2.50 | -0.19 | -0.068 | -0.207 | -0.65 | **+1.39** [-2.43, +5.01] [-2.61, +5.22] | +1.16 | +0.014 [-0.026, +0.052] | +0.022 | 0.06: $90 / −$601, +$8, 87.0% |
| +15 / −135 | 95.5% / 95.6% / 90.0% | 14.3 | +3.17 | -0.17 | -0.068 | -0.203 | -0.79 | **+1.94** [-2.52, +5.98] [-3.01, +6.52] | +1.72 | +0.014 [-0.022, +0.048] | +0.022 | 0.04: $60 / −$541, +$8, 90.0% |
| +15 / −150 | 96.5% / 96.6% / 90.9% | 14.7 | +3.08 | -0.19 | -0.068 | -0.202 | -0.80 | **+1.82** [-2.83, +5.95] [-3.45, +6.61] | +1.59 | +0.012 [-0.023, +0.044] | +0.019 | 0.04: $60 / −$601, +$7, 91.0% |
| +15 / −200 | 99.6% / 99.6% / 93.0% | 15.3 | +3.28 | -0.16 | -0.068 | -0.200 | -0.84 | **+2.01** [-2.89, +6.30] [-3.54, +6.86] | +1.78 | +0.010 [-0.018, +0.034] | +0.015 | 0.03: $45 / −$600, +$6, 93.1% |
| +20 / −5 | 19.6% / 20.2% / 20.0% | 1.1 | +0.07 | -0.17 | -0.068 | -0.256 | -0.07 | **-0.49** [-0.81, -0.15] [-0.69, -0.30] | -0.72 | -0.098 [-0.138, -0.059] | -0.033 | 1.26: $2511 / −$647, −$62, 20.5% |
| +20 / −8 | 28.2% / 28.9% / 28.6% | 1.7 | +0.09 | -0.18 | -0.068 | -0.250 | -0.10 | **-0.50** [-0.95, -0.03] [-0.88, -0.15] | -0.73 | -0.062 [-0.110, -0.019] | -0.019 | 0.79: $1575 / −$643, −$39, 29.0% |
| +20 / −10 | 32.6% / 33.3% / 33.3% | 2.0 | +0.01 | -0.22 | -0.068 | -0.247 | -0.11 | **-0.64** [-1.12, -0.14] [-1.07, -0.24] | -0.87 | -0.064 [-0.107, -0.024] | -0.028 | 0.64: $1276 / −$649, −$41, 33.7% |
| +20 / −13 | 38.5% / 39.2% / 39.4% | 2.6 | -0.06 | -0.22 | -0.068 | -0.243 | -0.14 | **-0.73** [-1.19, -0.26] [-1.12, -0.35] | -0.96 | -0.056 [-0.086, -0.027] | -0.027 | 0.49: $977 / −$644, −$36, 39.7% |
| +20 / −20 | 49.3% / 49.8% / 50.0% | 3.8 | -0.06 | -0.20 | -0.068 | -0.235 | -0.19 | **-0.76** [-0.92, -0.63] [-0.89, -0.67] | -0.99 | -0.038 [-0.044, -0.033] | -0.017 | 0.32: $638 / −$644, −$24, 50.3% |
| +20 / −30 | 60.1% / 60.6% / 60.0% | 5.5 | +0.33 | -0.24 | -0.068 | -0.228 | -0.28 | **-0.48** [-1.39, +0.48] [-1.18, +0.32] | -0.71 | -0.016 [-0.039, +0.011] | +0.001 | 0.21: $419 / −$633, −$10, 60.2% |
| +20 / −50 | 74.8% / 75.0% / 71.4% | 9.3 | +2.37 | -0.16 | -0.068 | -0.217 | -0.46 | **+1.47** [-1.02, +3.88] [-0.35, +3.70] | +1.24 | +0.029 [-0.007, +0.074] | +0.043 | 0.12: $239 / −$602, +$18, 71.6% |
| +20 / −75 | 81.2% / 81.3% / 78.9% | 12.5 | +1.99 | -0.17 | -0.068 | -0.213 | -0.62 | **+0.92** [-2.72, +4.48] [-2.58, +4.52] | +0.69 | +0.012 [-0.034, +0.060] | +0.023 | 0.08: $159 / −$601, +$7, 79.0% |
| +20 / −100 | 87.4% / 87.6% / 83.3% | 15.8 | +3.34 | -0.17 | -0.068 | -0.208 | -0.82 | **+2.08** [-2.27, +6.11] [-2.91, +6.87] | +1.85 | +0.021 [-0.029, +0.069] | +0.031 | 0.06: $120 / −$601, +$12, 83.4% |
| +20 / −135 | 94.4% / 94.5% / 87.1% | 18.3 | +4.33 | -0.17 | -0.068 | -0.203 | -0.99 | **+2.90** [-2.29, +7.56] [-3.43, +8.63] | +2.67 | +0.021 [-0.025, +0.064] | +0.030 | 0.04: $80 / −$541, +$12, 87.1% |
| +20 / −150 | 95.8% / 95.8% / 88.2% | 18.7 | +4.25 | -0.19 | -0.068 | -0.203 | -1.01 | **+2.79** [-2.61, +7.67] [-3.85, +8.73] | +2.56 | +0.019 [-0.026, +0.058] | +0.027 | 0.04: $80 / −$601, +$11, 88.3% |
| +20 / −200 | 99.6% / 99.6% / 90.9% | 19.4 | +4.58 | -0.17 | -0.068 | -0.200 | -1.05 | **+3.09** [-2.29, +8.07] [-3.50, +8.93] | +2.87 | +0.015 [-0.018, +0.045] | +0.022 | 0.03: $60 / −$600, +$9, 90.9% |

**Reading.**
- **Every stop of $20 or less is negative with all costs**; each 3-day-block interval excludes 0. The cost is about $0.5–0.8 per oz per trade: the spread effect about $0.2, slippage about $0.2–0.26, commission $0.07, plus swap.
- **Every stop of $30 or more has a net interval that includes 0.** Hit rates near or above 90% occur only where the stop is 7–20 times the target.
- **At the widest stops the hit rate runs up to about 9 points above S / (S + T).** Up to 1,037 of the 6,304 races are still open at the horizon. They count in the net result but not in the hit rate.
- **This is one 7-week window of a falling market.** Over 2020–2026, random entries broke even before cost and lost after it (QPEE-A, 475,291 five-minute bars).

## 3. Confidence intervals: how they were made

| Quantity | Method | Overlap and clustering | Unresolved outcomes |
|---|---|---|---|
| Hit rates (arms and geometry) | Wilson 95% on decided races | **Treats races as independent: too narrow.** Geometry entries 15 minutes apart share outcomes; use the bootstrap intervals for inference. | excluded from the denominator (counts shown) |
| Geometry net ($ / oz, R) | percentile bootstrap, 4,000 resamples, seed 20261212: (a) **UTC-day clusters**; (b) **3-trading-day blocks** (consecutive days with entries grouped in threes, blocks resampled) | Races last 0.6–19 hours on average and up to 3 days, so neighbouring days are dependent. (a) understates this; (b) keeps most of a race's neighbours in its block. With 15 blocks the percentile interval is itself approximate. **The wider of the two is the one to use.** | included at the closing-side quote at the horizon (mark to market) |
| Arms lift (+$10 / +$15 before the stop minus matched random) | per trade: outcome (0/1) minus the trade's matched-random share; mean over trades; the same two bootstraps | trades of one arm overlap little, but their control races reuse the same days; block intervals are **unreliable below about 30 trades** (too few blocks) | trades whose race is unresolved, or with fewer than 5 decided control races, are excluded and counted |

| Arm, target | Trades | Lift (points) | Day clusters | 3-day blocks |
|---|---|---|---|---|
| h4|5m +$10 | 525 | -5.0 | [-8.5, -1.6] | [-8.3, -1.6] |
| h4|5m +$15 | 525 | -3.8 | [-7.2, -0.0] | [-6.0, -2.4] |
| h4|15m +$10 | 166 | -5.1 | [-11.9, +3.2] | [-13.1, +5.6] |
| h4|15m +$15 | 166 | -3.9 | [-10.0, +4.1] | [-8.4, +2.5] |
| h4|1h +$10 | 40 | -4.0 | [-17.9, +9.9] | [-13.2, +7.2] |
| h4|1h +$15 | 40 | -11.3 | [-21.3, -2.2] | [-18.5, -6.3] |

Arms with fewer than 30 trades (H2, H3, H4 4h, H5) are not interpreted; their intervals are in `corrections.json`.

**Below random under both methods: h4|5m +$10, h4|5m +$15, h4|1h +$15.** The other H4 intervals include 0. No arm is above random under either method.

## 4. The $650 sizing and the 90% scenarios

**Rule** (registered, `quantum/research/qpee_formulas.py` `lots`): lots = floor(650 / (100 × (S + commission + stop slippage)) / 0.01) × 0.01, with commission = 0.0016% × the span's mean price and stop slippage $0.07.
- Loss at the stop = lots × 100 × (S + $0.07 + commission).
- Win at the target = lots × 100 × (T − commission).
- Entry slippage moves the fill, from which both levels are set. It is therefore in the expected result, not in these two amounts.

| Scenario | Hit rate (this window) | Lots | Win | Loss | Losses that cancel wins | Break-even hit rate | Expectancy per trade [3-day blocks] |
|---|---|---|---|---|---|---|---|
| +$10 / −$75 | 89.4% | 0.08 | $79 | −$601 | 1 loss = 7.6 wins | 88.3% | +$2 [−$12, +$18] |
| +$10 / −$100 | 92.9% | 0.06 | $60 | −$601 | 1 loss = 10.1 wins | 91.0% | +$5 [−$9, +$20] |
| +$15 / −$100 | 90.0% | 0.06 | $90 | −$601 | 1 loss = 6.7 wins | 87.0% | +$8 [−$16, +$31] |
| +$20 / −$135 | 94.4% | 0.04 | $80 | −$541 | 1 loss = 6.8 wins | 87.1% | +$12 [−$14, +$35] |
| +$10 / −$13 | 55.7% | 0.49 | $487 | −$644 | 1 loss = 1.3 wins | 56.9% | −$29 [−$36, −$22] |
| +$15 / −$13 | 45.4% | 0.49 | $732 | −$644 | 1 loss = 0.9 wins | 46.8% | −$35 [−$41, −$29] |

The earlier "$65" and "about $100" used 650 × T / S without rounding the lot size. Rounding down makes the risk $541–649, not $650, across the stops in section 2.

**No scenario has an expectancy interval above 0.** A 90% hit rate here comes from the stop being 7–10 times the target, not from prediction (section 2). **90% accuracy is not supported by this evidence.**

## 5. Reproducibility

**Inputs.** Private files, kept outside the public repository. They contain prices only: the M1 columns are DATE, TIME, OPEN, HIGH, LOW, CLOSE, TICKVOL, VOL, SPREAD; the tick columns are DATE, TIME, BID, ASK, LAST, VOLUME, FLAGS. There is no account number, login, deal or balance in either.

| Input | SHA-256 |
|---|---|
| `XAUUSD_M1_202608280655_202612112259.csv` | `dbc947c25fad2dd6ff3037b9704df8b96a2cf1691f0c432be158350d9ba2e712` |
| `XAUUSD_202001020600_202612112259.csv` | `b6f5394065458af2b39ede52f406c456c46b66eed5351cdf64fcbbafafa765a1` |
| forward ledger | branch `forward-ledger` at `6a2521f399eb6ad6d0c9158c377f41b43324e7b8`, `holdout/` (identical blob by blob to the snapshot used) |
| UTC reference bars | branch `market-data` at `cf7d583bdd4f915ade3504aa87f83c9716b3f9eb`, `XAU_USD_5m/2026-09..12.csv` (identical bytes) |

**Commands** (from the repository root; `M1`, `TICKS` = the private files; `REF` = the four reference CSVs; `HOLDOUT` = the ledger's `holdout/`):

```sh
python audit/tools/execution_costs.py offset --bars M1 --ref REF --out offset.json
python audit/tools/execution_costs.py bars   --file M1 --utc-offset offset.json --point 0.01 --out spreads_m1.json
python audit/tools/execution_costs.py ticks  --file TICKS --utc-offset 2 --out spreads_ticks_2020.json
python audit/tools/broker_replay.py arms        --m1 M1 --offset offset.json --ledgers HOLDOUT --out arms.json
python audit/tools/broker_replay.py geometry    --m1 M1 --offset offset.json --out geometry.json
python audit/tools/broker_replay.py corrections --m1 M1 --offset offset.json --ledgers HOLDOUT --out corrections.json
python audit/tools/broker_replay.py armstats    --m1 M1 --offset offset.json --ledgers HOLDOUT --out arm_stats.json
```

**Result.**
- Run from a clean copy of commit `d89f61c5e`, the first five outputs are **byte-identical** to the committed evidence: offset `5a250b3da7b70991`, spreads_m1 `4741d25eb508ad29`, spreads_ticks_2020 `dfd4ec1ebaa21966`, arms `0571958a35c4103a`, geometry `91c8037a75b3878a`.
- The tool as extended for this report reproduces arms and geometry byte-identically too. Its `corrections` (`46294be834cb0245`) and `armstats` (`0d7c70a0cd20e9d3`) outputs reproduce byte-identically on rerun.
- Bootstraps are seeded, so reruns are exact. `tests/test_broker_replay.py` (6 tests) covers:
  - the offset and the ask;
  - stop-first ties;
  - TP1 then breakeven;
  - the exit on an opposite signal at the bar's close;
  - mark to market at the horizon;
  - swap nights equal to `rollovers()`;
  - the cost lines adding up to the net;
  - the $650 cap;
  - aggregates-only output.

## 6. Missing data and its effect on the conclusions

| Gap | Extent | Effect |
|---|---|---|
| M1 file stops early | data to 26 Oct 2026 19:28 server; the name says 11 Dec 22:59 (about 6.5 weeks missing) | only 807 of 3371 closed H2–H6 forward trades (all keys) fall in the span. **H6 (15 trades), H4 30m (232) and most of H2 / H3 / H5 lie outside it.** |
| No measured offset before 7 Sep | 7565 of 54839 M1 rows (28 Aug – 6 Sep); the research store's 5-minute bars start 9 Sep | excluded from spreads, replay and geometry rather than assigned an assumed offset; no forward trade of H2–H6 falls in those days |
| Daily 20:00–21:59 UTC | no broker bars in these UTC hours: [20, 21] | all 25 forward trades without a broker quote were entered in these hours (checked); the New York-close spread is unmeasured; geometry has no entries then |
| Tick data | 4.5 hours on 2 Jan 2020 only | the M1 spread field (median $0.16 London / New York) is **not validated** against ticks and is about half the December screen readings; the net figures use it, and the *screen-spread* column shows the approximate effect ($0.2–0.25 per oz per trade worse) |
| Deals / orders | none received | entry slippage stays ASSUMED ($0.20); stop slippage rests on 5 fills |
| Holiday | 7 Sep (Labor Day) early close | negligible |

**Effect on the conclusions:**
- **Broker prices agree with the website's forward record.** The H4 conclusion rests on 5m / 15m / 1h trades in one 7-week falling-market window.
- **H2, H3 and H5 cannot be judged from the broker data; H6 not at all.** Their evidence remains the website's forward record, which shows no edge.
- **The geometry figures are specific to this window.** The spread field makes every net figure a best case.
- **None of these gaps can turn a result positive.** A tighter spread or slippage than modelled does not change the hit rates, which are at the no-information rate.

## 7. Trade statistics: win rate, average win / loss, net R and $, drawdown

Added 12 Dec 2026 (final execution directive) from `arm_stats.json` (`broker_replay.py armstats`).
- **Maximum drawdown** is peak to trough of the cumulative result in trade order. It is reported only for sequential records: one position at a time per arm and timeframe.
- **The random-entry geometry has no drawdown.** Its entries overlap and are hypothetical, so a drawdown would not mean anything there.

### (a) The arms' own exit plan replayed at the operator's broker, every cost line included

**Costs.** Spread is inside the fills (ask for buys, bid for sells; the M1 spread field). Commission is once per position. Slippage is the assumed $0.20 per entry plus $0.07 per stop exit. Swap is charged for the nights actually held. Dollars use the registered $650 sizing per trade. Win = net R above 0.

| Arm | Trades (period, UTC) | Median stop / lots | Win rate [Wilson] | Avg win R / $ | Avg loss R / $ | Mean net R [day clusters] / $ | Max drawdown R / $ | Cost lines $/oz: gross, comm., slippage, swap |
|---|---|---|---|---|---|---|---|---|
| h4|5m | 526 (2026-10-12 → 2026-10-26) | $6.19 / 1.02 | 36.9% [32.9, 41.1] | +0.723 / +$454 | -0.586 / −$368 | -0.103 [-0.169, -0.039] / −$65 | 61.27 / $38,389 | -0.34, -0.066, -0.219, -0.00 |
| h4|15m | 167 (2026-10-12 → 2026-10-26) | $10.87 / 0.59 | 38.3% [31.3, 45.9] | +0.749 / +$477 | -0.535 / −$340 | -0.043 [-0.170, +0.130] / −$27 | 15.02 / $9,540 | -0.34, -0.066, -0.219, -0.04 |
| h4|1h | 41 (2026-10-12 → 2026-10-26) | $23.06 / 0.28 | 36.6% [23.6, 51.9] | +0.649 / +$412 | -0.559 / −$355 | -0.117 [-0.337, +0.204] / −$74 | 6.22 / $3,939 | -1.76, -0.066, -0.219, -0.12 |
| h4|4h | 13 (2026-10-13 → 2026-10-26) | $45.07 / 0.14 | 30.8% [12.7, 57.6] | +0.994 / +$608 | -0.394 / −$246 | +0.033 [-0.287, +0.529] / +$17 | 1.45 / $913 | +1.02, -0.066, -0.200, -0.22 |

Also replayed, too few to interpret: h2|15m (2), h2|4h (1), h2|5m (6), h3|15m (10), h3|1h (2), h3|5m (10), h5|5m (2). H6 has no trade in the broker span.

**Reading.** H4 5m at the broker averages -0.103 R per trade, [-0.169, -0.039]. Average win +0.723 R against average loss -0.586 R at a 36.9% win rate. The maximum drawdown is 61.3 R ($38,389 at the $650 sizing) in two weeks. Every H4 interval with at least 30 trades includes 0 or lies below it.

### (b) The website's own forward record under the current freeze keys

**Source.** Forward ledger `6a2521f3`, `holdout/<tf>_<arm>.json` (archives excluded), from the ledger's recorded R. The ledger's modelled cost is in that R. $ = R × $650 (lot rounding ignored).

| Arm | Trades (period, UTC) | Win rate [Wilson] | Avg win R | Avg loss R | Mean R [day clusters] | Sum R | Max drawdown R / $ | Mean gross R / modelled cost R |
|---|---|---|---|---|---|---|---|---|
| h4|5m | 285 (2026-12-03 → 2026-12-11) | 30.9% [25.8, 36.5] | +0.777 | -0.618 | -0.188 [-0.302, -0.006] | -53.45 | 64.80 / $42,120 | -0.083 / 0.105 |
| h4|15m | 105 (2026-12-04 → 2026-12-11) | 35.2% [26.8, 44.8] | +0.706 | -0.522 | -0.089 [-0.190, +0.049] | -9.35 | 15.99 / $10,393 | -0.031 / 0.058 |
| h4|30m | 68 (2026-12-04 → 2026-12-11) | 42.6% [31.6, 54.5] | +0.555 | -0.583 | -0.097 [-0.203, +0.052] | -6.63 | 9.72 / $6,320 | -0.061 / 0.036 |
| h4|1h | 22 (2026-12-04 → 2026-12-11) | 40.9% [23.3, 61.3] | +0.617 | -0.656 | -0.135 [-0.460, +0.350] | -2.97 | 6.34 / $4,121 | -0.109 / 0.026 |
| h4|4h | 7 (2026-12-04 → 2026-12-11) | 71.4% [35.9, 91.8] | +0.266 | -0.166 | +0.143 [-0.104, +0.336] | +1.00 | 0.26 / $169 | +0.153 / 0.011 |

Other ledgers, each under 10 trades: challenger|15m (1), control|15m (1), h2|15m (2), h3|15m (2), h6|15m (4), treatment|15m (1), challenger|1h (3), h2|1h (1), h6|1h (2), treatment|1h (3), challenger|30m (2), h2|30m (3), h3|30m (1), h6|30m (3), treatment|30m (2), h6|4h (1), challenger|5m (4), control|5m (4), h2|5m (7), h3|5m (8), h5|5m (4), h6|5m (3), treatment|5m (4). H6 is closed (Amendment 12; record frozen 15 Nov, no verdict); its files are that frozen record.

**Against matched random entries under identical conditions:**
- **The website record.** `docs/final_audit/H4_FORWARD_DIAGNOSIS.md` used random twins with the same direction, stop / TP1 / TP2 distances, cost and follow-up time. Its result: no arm on any timeframe differs from its random twins after correction (record 15–26 Nov). The current keys' record (3–11 Dec) has not been twin-tested. Its mean R is already negative or includes 0 on every timeframe with 20 or more trades.
- **The broker replay.** Section 3 above.

## Unresolved limitations

1. **The spread field's definition** (bar minimum or a sampled value) is unknown until a tick export of the same months exists.
2. **Entry slippage is ASSUMED**; stop slippage rests on 5 fills.
3. **The window is short and single-regime:** 7 weeks, gold −$390.
4. **The bootstrap intervals are approximate for multi-day races.** With 15 blocks, the block percentile intervals are themselves noisy.
5. **The broker replay holds the alert's levels fixed as absolute prices.** This is the operator's practice when copying an alert, but the broker fill differs from the website's entry: median +$0.10, p10–p90 about ±$1.5 on H4 5m.

## Final decision

**NO VALIDATED EDGE = NO TRADE.** The corrections change figures, not conclusions:
- No H2–H6 arm reaches +$10 or +$15 before its stop more often than matched random entries at the operator's broker. H4 5m and H4 1h are below random.
- Every stop of $20 or less loses after all costs.
- Every wider stop is indistinguishable from zero, while one loss cancels 6.7–10.1 wins in the 90% scenarios.
- **90% accuracy is not achievable on the evidence:** a 90% hit rate here is stop / target arithmetic, not an out-of-sample-validated prediction.

The evidence supports closing this research phase with this decision; closing it is the operator's decision. Production, alerts, the freeze key and the frozen records are unchanged.
