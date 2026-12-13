# F4-WF: the four winning trades of 11 Dec 2026 as entry rules, tested walk-forward

**Trade date.** The four trades were on Friday 11 Dec 2026, in PKT and in the market's trading day (trade 1's entry was 23:45 UTC on 10 Dec, 04:45 PKT on 11 Dec). 12 Dec, a Saturday with the market shut, is only the date of the directive and the first report.

**Instruction.** The operator's directive (received Saturday 12 Dec 2026), sections 4–6, and the operator on 13 Dec 2026: "strictly follow the instruction which I have shared with you. So please work on these 4 winning trades of 11 December."

**Order of work.**

1. Registration `research/registrations/F4-WF.json` (f6e0f70df), before any code.
2. Amendment 1 (month-matched control) with the code and tests (1d8171376, 896b2af29), before any real outcome was read.
3. One run on 13 Dec.

**Files.**

- Code: `quantum/research/f4wf.py` (SHA-256 prefix `2ad3db3aaaf84f53`).
- Results: `research/results/f4wf_2026-12-13.json`, aggregates only.
- Trial log: `research/trials.jsonl`, 24 lines.
- Tests: `tests/test_f4wf.py`, 309 passed:
  - no look-ahead at 300 trigger times, checked by planting five future reads, all caught;
  - the retest and structure-shift triggers;
  - race and costs;
  - selection unaffected by later outcomes;
  - an unbiased control on a random walk.
- Production, alerts, the freeze key, the Pine files and the B36 / B37 records are unchanged.

## 1. Verdict

# NO SETUP PASSED. NO VALIDATED EDGE = NO TRADE.

- **Out of sample, all four setup types reach +$10 / +$15 / +$20 at the same rate as random entries** of the same month and direction.
- **After costs, all four lose 0.04–0.11 R per trade.**
- **No rule qualified for trading on most training windows**, because its lower bound of net R in training was below 0.
- **Where a rule did qualify** (the last 6–12 months of training), the out-of-sample sample is 25–361 trades: below the 100 required, or no different from random.
- **90% is not reached anywhere.** The best out-of-sample rate is 72.0% of 25 trades (Wilson 52.4–85.7%), at +$10.
- **None of the four reference trades** would have been taken by the final rules.

## 2. What was tested

**Data.** Twelve Data 5-minute XAU/USD, 16 Mar 2020 – 11 Dec 2026: 475,578 bars. 15-minute bars are built from them.

**Events.** 8,701, from the registered LB1 / NR1 detectors, unchanged: previous day / week / month highs and lows, 1-hour swings, Asia and London ranges, the current day's high and low.

**Status of the data [FACT].**

- These years were read by earlier studies for other questions (QPEE-A, B33, B36).
- 15 Sep – 11 Dec 2026 was read by the forensic report for these setups.
- The walk-forward test windows are out of sample for this study's own choices only.

| Setup | From reference trade | Trigger | Trades |
|---|---|---|---|
| S1 Breakout continuation | 1 (previous-day-low break), 3 (Asia-high break) | 15m close beyond the level | 4,747 |
| S2 Sweep reversal | 2 (day-low sweep), 4 (day-high sweep) | 15m wick beyond, close back inside; trade the reversal | 3,914 |
| S3 Breakout + retest | — (the directive's class 3) | within 2 h: a 5m retest within $1 of the level, then a 5m close beyond level ± $1; no trade on a 5m close $2 the wrong side | 2,983 |
| S4 Sweep + market-structure shift | — (the directive's class 4) | within 2 h: a 5m close beyond the latest confirmed 5m swing, before price trades beyond the sweep extreme | 1,009 |

No fifth mechanism is represented by the four trades.

**Conditions.** Six per setup, each fixed from the four trades' states before the run:

| Breakouts (S1, S3) | Sweeps (S2, S4) |
|---|---|
| 1-hour trend with the trade | 1-hour trend with the trade |
| 4-hour trend with the trade | 4-hour trend with the trade |
| room ≥ $20 to the next opposing level | room ≥ $20 to the next opposing level |
| breakout bar body ≥ 1 ATR | move into the level over 4 h ≥ 1.5 ATR |
| 15m structure with the trade | 15m structure against the trade |
| 07–20 UTC | entry in the outer 20% of the day's range |

**Trade mechanics.**

- **Entry:** the 5m open at least 5 minutes after the trigger. The website's measured alert delay is a median of 244 s.
- **Exit:** a $13 stop; targets +$10 / +$15 / +$20; 24 market hours.
- **Costs:** FundedNext (commission OBSERVED, spread MODEL, entry slippage ASSUMED, stop slippage OBSERVED, swap DOCUMENTED).
- **Sizing:** the registered $650 rule.

**Walk-forward.**

- **Folds:** nine 6-month test windows from Mar 2022 to Sep 2026, each preceded by 24 months of training.
- **Selection:** in training, every combination of 0–3 conditions (42 per setup) is scored. The one with the highest lower 95% bound of net R wins.
- **Strict rule:** it trades the next 6 months only if that bound is above 0.
- **Best effort:** it always trades. This is reported and decides nothing.

**Control (amendment 1).**

- Random entries at every 15m close in both directions, 297,686 in all, raced the same way. Each trade is compared with the random entries of its calendar month and direction.
- Same-day matching was dropped before the run: on a random walk it biased breakouts by about −13 points and sweeps by about +12.

## 3. Walk-forward results (out of sample, March 2022 – September 2026)

**Strict rule (the registered test)** [STAT]:

| Setup | Target | Decided | Rate [Wilson] | Random (month, direction) | Lift, points [95%] | Net R / trade [3-day 95%] | Holm p | Verdict |
|---|---|---|---|---|---|---|---|---|
| Breakout continuation | +$10 | 0 | — | — | — | — | — | INSUFFICIENT: no training window qualified (NO TRADE) |
| Breakout continuation | +$15 | 203 | 48.8% [42.0, 55.6] | 50.8% | −2.0 [−9.9, +5.7] | −0.019 [−0.152, +0.118] | 1.0 | FAIL |
| Breakout continuation | +$20 | 361 | 42.4% [37.4, 47.5] | 44.1% | −1.7 [−7.7, +4.2] | +0.005 [−0.135, +0.145] | 1.0 | FAIL |
| Sweep reversal | +$10 / +$15 / +$20 | 0 | — | — | — | — | — | INSUFFICIENT: no training window qualified (NO TRADE) |
| Breakout + retest | +$10 | 25 | 72.0% [52.4, 85.7] | 59.5% | +12.5 [−6.4, +28.9] | +0.208 [−0.260, +0.565] | 1.0 | INSUFFICIENT |
| Breakout + retest | +$15 | 50 | 62.0% [48.2, 74.1] | 51.3% | +10.7 [−2.2, +22.7] | +0.265 [−0.060, +0.489] | 1.0 | INSUFFICIENT |
| Breakout + retest | +$20 | 100 | 46.0% [36.6, 55.7] | 44.5% | +1.5 [−8.3, +11.1] | +0.099 [−0.141, +0.334] | 1.0 | FAIL |
| Sweep + structure shift | +$10 / +$15 / +$20 | 0 | — | — | — | — | — | INSUFFICIENT: no training window qualified (NO TRADE) |

**Best effort** (the selected rule always trades; decides nothing) [STAT]:

| Setup | Target | Decided | Rate [Wilson] | Random | Lift [95%] | Net R [3-day 95%] |
|---|---|---|---|---|---|---|
| Breakout continuation | +$10 | 1,093 | 57.8% [54.9, 60.7] | 59.3% | −1.5 [−4.6, +1.6] | −0.057 [−0.107, −0.007] |
| Breakout continuation | +$15 | 1,277 | 46.4% [43.6, 49.1] | 47.9% | −1.6 [−4.6, +1.4] | −0.070 [−0.126, −0.014] |
| Breakout continuation | +$20 | 1,368 | 39.3% [36.7, 41.9] | 39.3% | −0.0 [−3.0, +2.9] | −0.039 [−0.103, +0.026] |
| Sweep reversal | +$10 | 1,013 | 60.0% [57.0, 63.0] | 59.5% | +0.5 [−2.9, +3.9] | −0.039 [−0.093, +0.014] |
| Sweep reversal | +$15 | 848 | 47.3% [43.9, 50.7] | 47.8% | −0.5 [−4.3, +3.3] | −0.049 [−0.109, +0.012] |
| Sweep reversal | +$20 | 770 | 35.8% [32.5, 39.3] | 37.2% | −1.3 [−5.0, +2.5] | −0.072 [−0.138, −0.005] |
| Breakout + retest | +$10 | 726 | 57.6% [54.0, 61.1] | 59.8% | −2.2 [−6.0, +1.7] | −0.066 [−0.127, −0.008] |
| Breakout + retest | +$15 | 615 | 44.7% [40.8, 48.7] | 47.9% | −3.1 [−7.3, +0.9] | −0.096 [−0.164, −0.029] |
| Breakout + retest | +$20 | 737 | 37.2% [33.8, 40.7] | 37.0% | +0.1 [−3.8, +4.1] | −0.064 [−0.137, +0.012] |
| Sweep + structure shift | +$10 | 221 | 58.8% [52.2, 65.1] | 59.7% | −0.9 [−7.5, +6.0] | −0.055 [−0.160, +0.052] |
| Sweep + structure shift | +$15 | 232 | 44.0% [37.7, 50.4] | 46.4% | −2.4 [−8.7, +3.9] | −0.114 [−0.225, −0.001] |
| Sweep + structure shift | +$20 | 219 | 37.4% [31.3, 44.0] | 37.1% | +0.3 [−5.9, +6.6] | −0.099 [−0.220, +0.025] |

**The conditions chosen moved from fold to fold [STAT].** No condition set was chosen in more than three consecutive folds of any unit. Examples:

- Breakout continuation at +$20, fold by fold: structure + 07–20 UTC; body + 07–20 UTC (×2); body ≥ 1 ATR (×3); 1h + 4h trend + structure; 1h trend + structure; 1h + 4h trend.
- Sweep reversal at +$20: seven different sets in nine folds.

A stable rule would keep its conditions; these did not. The full fold log is in the results file.

## 4. Each setup over the whole test span, without conditions (directive §5) [STAT]

| Setup | Target | Decided | Rate | Lift vs random [95%] | Net R [3-day 95%] | Median minutes to target | Median worst move before the target (wins) | Median best move before the stop (losses) | Longest losing run | Worst drawdown (R) |
|---|---|---|---|---|---|---|---|---|---|---|
| Breakout continuation | +$10 | 2,912 | 57.9% | −0.7 [−2.7, +1.3] | −0.058 [−0.092, −0.025] | 190 | $3.51 | $3.10 | 12 | 194.9 |
| Breakout continuation | +$15 | 2,665 | 46.9% | −0.4 [−2.5, +1.8] | −0.060 [−0.101, −0.019] | 300 | $4.00 | $3.87 | 17 | 204.7 |
| Breakout continuation | +$20 | 2,470 | 38.6% | +0.1 [−2.3, +2.5] | −0.054 [−0.102, −0.005] | 383 | $4.18 | $4.27 | 18 | 183.7 |
| Sweep reversal | +$10 | 2,346 | 56.8% | +0.4 [−2.0, +2.7] | −0.078 [−0.113, −0.043] | 248 | $3.35 | $2.89 | 13 | 211.7 |
| Sweep reversal | +$15 | 2,106 | 44.3% | −0.4 [−2.9, +2.0] | −0.098 [−0.139, −0.057] | 350 | $3.53 | $3.63 | 16 | 270.9 |
| Sweep reversal | +$20 | 1,930 | 34.6% | −1.1 [−3.5, +1.3] | −0.115 [−0.158, −0.073] | 403 | $3.69 | $4.18 | 16 | 314.1 |
| Breakout + retest | +$10 | 1,782 | 58.2% | −0.6 [−3.1, +1.9] | −0.052 [−0.093, −0.012] | 220 | $3.50 | $3.20 | 10 | 120.2 |
| Breakout + retest | +$15 | 1,616 | 47.8% | +0.3 [−2.5, +3.0] | −0.043 [−0.091, +0.006] | 315 | $3.76 | $3.82 | 11 | 124.5 |
| Breakout + retest | +$20 | 1,494 | 39.5% | +1.1 [−1.7, +3.9] | −0.034 [−0.090, +0.023] | 425 | $4.02 | $4.19 | 11 | 119.0 |
| Sweep + structure shift | +$10 | 613 | 56.9% | +0.3 [−3.8, +4.2] | −0.084 [−0.148, −0.019] | 200 | $3.19 | $3.16 | 8 | 75.0 |
| Sweep + structure shift | +$15 | 565 | 46.2% | +1.2 [−2.8, +5.3] | −0.083 [−0.152, −0.016] | 315 | $3.42 | $3.93 | 9 | 78.0 |
| Sweep + structure shift | +$20 | 528 | 37.5% | +1.5 [−2.5, +5.6] | −0.096 [−0.170, −0.022] | 383 | $3.29 | $4.41 | 9 | 85.4 |

Random entries over the same span reached +$10 / +$15 / +$20 first 57.1% / 45.8% / 37.1% of the time.

**Trigger timeframe [STAT].**

- The 15m close (S1, S2) and the 5m confirmation (S3, S4) give the same rates relative to random.
- The 5m confirmation removes trades: S3 keeps 63% of breakouts, S4 26% of sweeps. It does not improve the rate.
- 1-minute bars are not available for 2020–2026, so a 1-minute trigger could not be tested [FACT]. The operator's MT5 export covers only 28 Aug – 26 Oct 2026.

## 5. Qualification rules per setup (directive §4), as measured

Every field is the registered definition. The status column is what the test found.

| Field | Breakout continuation (S1) | Sweep reversal (S2) | Breakout + retest (S3) | Sweep + structure shift (S4) |
|---|---|---|---|---|
| Required | close beyond a liquidity level (15m) | wick beyond, close back inside (15m) | S1, then a 5m retest within $1 | S2, then a 5m structure break |
| Conditions chosen last (Sep 2024 – Sep 2026 training) | +$20: 1h and 4h trend with the trade | none qualified | +$10: 1h trend, room ≥ $20; +$15: 1h + 4h trend, room ≥ $20; +$20: 1h + 4h trend | none qualified |
| Entry trigger | 15m close | 15m close | 5m close beyond level ± $1 | 5m close beyond the latest confirmed 5m swing |
| Entry price | 5m open ≥ 5 min after the trigger | same | same | same |
| Stop | $13 from the fill | same | same | same |
| Targets | +$10 / +$15 / +$20 | same | same | same |
| Invalidation | stop; 24 market hours | same | before entry: a 5m close $2 the wrong side, or no retest in 2 h | before entry: price beyond the sweep extreme, or no shift in 2 h |
| Maximum spread | none: negative after the modelled spread; spread × 2 is worse (§7) | same | same | same |
| Maximum delay | none: +0, +5 and +15 min are all negative (§7) | same | same | same |
| Reject when | within 2 h of NFP / CPI / FOMC (§7); and always, until validated | same | same | same |
| Status | FAIL / INSUFFICIENT | INSUFFICIENT: no window qualified | FAIL at +$20; INSUFFICIENT at +$10 / +$15 (25 and 50 trades) | INSUFFICIENT: no window qualified |

## 6. The final rules and the period of the four trades

These are the rules chosen on Sep 2024 – Sep 2026, applied to 15 Sep – 11 Dec 2026. That period was read by the forensic report, so it is reported here and decides nothing [STAT].

| Setup | Target | Conditions | Training lower 95% bound | Qualifies | 15 Sep – 11 Dec: decided, rate, lift [95%], net R |
|---|---|---|---|---|---|
| Breakout continuation | +$20 | 1h + 4h trend | +0.013 | yes | 73, 50.7%, +5.3 [−8.2, +17.7], +0.222 |
| Breakout + retest | +$10 | 1h trend + room | +0.028 | yes | 22, 63.6%, +1.0 [−22.4, +23.9], +0.066 |
| Breakout + retest | +$15 | 1h + 4h trend + room | +0.100 | yes | 20, 50.0%, −3.6 [−26.2, +18.8], +0.016 |
| Breakout + retest | +$20 | 1h + 4h trend | +0.064 | yes | 47, 40.4%, −4.6 [−19.3, +9.5], −0.039 |
| All other units | | | below 0 | no | in the results file |

None of the four qualifying rules beats random in that period.

**The four reference trades under the final rules [FACT]:**

| # | Setup | Result at the +5-minute entry | Conditions met | Taken by the final rules? |
|---|---|---|---|---|
| 1 | S1 SELL previous-day-low break | — | — | **Not a trade.** Its bar is excluded by the registered missing-data rule: the hour before its close overlaps the daily 22:00–23:00 UTC break, leaving 45 minutes of bars where 50 are required. |
| 2 | S2 BUY day-low sweep, entry 3,647.79 | won at +$10 / +$15 / +$20 | 4h trend, room $34.5, 4h move into the level 1.57 ATR, structure against, outer 20% of the range; **not** the 1h trend | No: no sweep rule qualified |
| 2 | S4 (the same sweep, 5m structure shift at 04:35 UTC), entry 3,651.82 | won at all three | as above | No |
| 3 | S1 BUY Asia-high break, entry 3,706.31 | won at all three | body 1.27 ATR, room $21.1, structure with, 4h trend, London; **not** the 1h trend | No: the qualifying +$20 rule needs the 1h trend |
| 3 | S3 (retest) | no retest within 2 h | — | — |
| 4 | S2 SELL day-high sweep, entry 3,734.56 | won at all three | 1h trend, 4h move into the level 6.3 ATR, structure against, outer 20%; **not** room ($12.6) or the 4h trend | No |

## 7. Sensitivity, regimes and stress

**Parameter sensitivity** (the final rules with each threshold moved ±25%) [STAT].

- Measured on the whole test span, partly in-sample for the final rules.
- Moving the room threshold to $15 or $25, the body to 0.75 / 1.25 ATR, the 4h move to 1.0 / 2.0 ATR, or the range position to 10% / 30% changes the lift by at most 2.4 points.
- No setting reaches a lift interval above 0.
- Example, breakout + retest at +$15: +4.4 [−2.1, +10.6] at $20 room, +4.9 [−1.4, +10.9] at $15, +3.6 [−2.9, +9.9] at $25.

**By calendar year** (best-effort rate at +$20, lift in brackets) [STAT]:

| Setup | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| Breakout continuation | 31.2% (−2.0) | 32.2% (−2.6) | 39.8% (+1.3) | 47.3% (+2.6) | 41.1% (−1.8) |
| Sweep reversal | 31.1% (−1.9) | 35.2% (+0.7) | 35.6% (−2.5) | 39.2% (−3.0) | 42.9% (+1.9) |
| Breakout + retest | 35.5% (+1.9) | 33.5% (−1.0) | 37.3% (−1.2) | 47.9% (+0.5) | 45.2% (+1.5) |
| Sweep + structure shift | 41.7% (+6.4) | 33.3% (+1.2) | 33.3% (−4.7) | 36.5% (−3.9) | 44.4% (+3.0) |

**What the years show.**

- Rates rose in 2025–2026 for every setup and for random entries alike: random entries at +$20 went from 32.6% (2022) and 32.9% (2023) to 37.3%, 39.9% and 39.7%. The $13 / $20 distances shrink as gold's dollar volatility grows.
- The lift stays within a few points of 0 in every year.
- Gold's volatility tercile, the daily trend (with or against) and the session give the same picture: no subgroup with more than 100 trades has a lift interval above 0.
- The only subgroups above 0 are the 20:00–22:00 UTC hours, with 23, 7 and 4 trades (breakout +$20: +19.6 [+0.1, +37.3]). Those samples are too small to carry a rule.

**News [STAT].** Within 2 hours of NFP / CPI / FOMC, every setup did worse, where release dates exist (Feb 2020 – Jan 2023 and from Oct 2026):

| Setup | +$10 rate within 2 h of NFP / CPI / FOMC | Outside 2 h |
|---|---|---|
| Breakout continuation | 8 of 22 (36.4%) | 59.6% |
| Sweep reversal | 1 of 8 | 59.3% |
| Breakout + retest | 8 of 17 (47.1%) | 56.8% |
| Sweep + structure shift | 1 of 4 | 64.9% |

The samples are small. Near a release the rate was lower in 11 of the 12 units; the exception, breakout + retest at +$20, was 37.5% against 35.9%. "Reject within 2 h of a release" therefore stands as a rejection condition.

**Stress tests** (best-effort, net R per trade at +$20) [STAT]:

| Setup | Entry +0 / +5 / +15 min | Spread × 2 | Entry slippage $0.50 | FundingPips $5 / lot per side (UNVERIFIED) |
|---|---|---|---|---|
| Breakout continuation | −0.026 / −0.039 / −0.018 | −0.062 | −0.061 | −0.043 |
| Sweep reversal | −0.083 / −0.072 / −0.092 | −0.093 | −0.095 | −0.077 |
| Breakout + retest | −0.060 / −0.064 / −0.068 | −0.083 | −0.086 | −0.069 |
| Sweep + structure shift | −0.104 / −0.099 / −0.085 | −0.121 | −0.122 | −0.104 |

No entry delay turns any setup positive. Every added cost makes them worse.

## 8. 90%

- **Not achieved and not supported [STAT].**
- The highest out-of-sample rate is 72.0% of 25 trades (Wilson 52.4–85.7%), at +$10.
- With at least 200 trades, no rate exceeds 60.0%. Random entries reach +$10 before −$13 about 57–60% of the time.
- Under the registered rule, a 90% claim needs a Wilson lower bound of 90%.

## 9. Data still required

**Unseen data.** Only data recorded after 11 Dec 2026 is unseen. The website's store already records it; no new recorder exists or is needed.

**How much is needed.** To confirm a 10-point lift (80% power, one-sided 5%, clustering allowance 1.3), each final rule needs about 183–199 decided trades. At the final rules' own frequency [STAT]:

| Unit (qualifying final rule) | Trades per trading day | Trading days needed |
|---|---|---|
| Breakout continuation +$20 (1h + 4h trend) | 0.94 | 210 (about 10 months) |
| Breakout + retest +$20 (1h + 4h trend) | 0.59 | 337 |
| Breakout + retest +$10 (1h trend + room) | 0.27 | 669 |
| Breakout + retest +$15 (1h + 4h trend + room) | 0.22 | 892 |

**Other data the directive names that is not in the project [FACT]:**

- 1-minute bars for 2020–2026;
- gold-futures volume and DXY / EURUSD / silver / S&P / 10-year before July 2026;
- NFP / CPI / FOMC dates for Feb 2023 – Sep 2026;
- broker bid / ask for December;
- any FundingPips execution record.

## 10. Correction to the forensic report (the report written on 12 Dec)

- The forensic report compared events with random entries of their own trading day and direction. This study's synthetic check showed that benchmark is biased, as described in §2.
- The forensic report is corrected to month matching (`FOUR_TRADES_FORENSIC_2026-12-12.md`, correction note):
  - events against random at +$20 are +4.1 points [−1.4, +9.6];
  - current-day sweeps are 0.0 [−10.3, +12.2], not +9.3;
  - its second candidate is withdrawn.
- The earlier proposal QPEE-F4 is superseded by this study and was never run.

## 11. Limitations

1. **Prices.** Twelve Data mid prices, not broker bid / ask. Spreads are a model scaled by price, and 2020–2023 spreads are not measured.
2. **Bars.** 15-minute bars are built from 5-minute bars, so levels can differ by cents from the website's own 15m series.
3. **Ties.** Stop-first ties on 5-minute bars make the rates conservative by a small amount.
4. **Data status.** The test windows are out of sample for this study's selection, but the years were read before by other studies.
5. **Overlap.** Overlapping trades are counted separately; the drawdowns assume every trade is taken.
6. **Sizing.** The $650 sizing question (0.49 lot loses about $662 with the spread) is unchanged and open.

## 12. Decision

**NO VALIDATED EDGE = NO TRADE stands.**

- Production, alerts and the website are unchanged.
- The four trades of 11 Dec were real wins.
- Across 2022–2026, the setups they represent did no better than random entries and lost money after costs. No combination of their own conditions, chosen on earlier data, changed that on later data.
