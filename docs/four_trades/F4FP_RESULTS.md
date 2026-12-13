# F4-FP: alert criteria for the same type of trade as the four winners of Friday 11 Dec 2026

**Instruction (operator, 13 Dec 2026).** "Strictly follow the instruction which I have shared with you. So please work on these 4 winning trades and develop criteria so same type of trade alerts in future."

**Trade date.** All four trades were on **Friday 11 Dec 2026**, in PKT, MT5 server time and the market's trading day. Trade 1's entry was 04:45 PKT, i.e. 23:45 UTC on 10 Dec. Saturday 12 Dec had no trading.

**Order of work.**

1. Registration `research/registrations/F4-FP.json`, committed before any code (40d95674f).
2. Code `quantum/research/f4fp.py` and tests `tests/test_f4fp.py`, committed before the run (8616db3eb).
3. One run on 13 Dec, with code `7ef08fe73281088d`, unchanged since that commit.

**Files.**

- Results: `research/results/f4fp_2026-12-13.json` (`20b4a6a80ee44def`), aggregates only.
- 15 trial lines in `research/trials.jsonl`.

**Unchanged.** Production, alerts, the freeze key, the Pine files, the B36 / B37 records and the F4-WF code and results.

## 1. Verdict

# NO CRITERION PASSED. NO VALID SIGNAL = NO TRADE.

- **The same type of trade as the four did no better than random.** Over 2020–2026, entries meeting the four trades' own conditions reached +$10 / +$15 / +$20 at the same rate as random entries of the same month and direction.
- **They lost money after costs:** −0.035 to −0.048 R per trade for the combined criterion, about −$23 to −$31 per trade at $650 risk.
- **Three criteria FAIL and one is INSUFFICIENT** (56 trades in six years).
- **No 90%.** The highest rate is 61.1% at +$10 (C3), against 61.9% for random entries.

## 2. The criteria (fixed from the four trades before any outcome was read)

Each criterion requires every registered condition its trade met at entry. A condition the trade did not meet is not required either way. The conditions and thresholds are F4-WF's, unchanged.

| Criterion | From trade | Setup | Required, all of |
|---|---|---|---|
| C1 | 1, SELL break of the previous day's low | breakout: 15m close beyond a liquidity level, trade the breakout | 1h trend with the trade; room ≥ $20 to the next opposing level; breakout bar body ≥ 1 ATR; 15m structure with the trade |
| C2 | 2, BUY sweep of the day's low | sweep: 15m wick beyond a liquidity level, close back inside, trade the reversal | 4h trend with the trade; room ≥ $20; 4h move into the level ≥ 1.5 ATR; 15m structure against the trade; entry in the outer 20% of the day's range |
| C3 | 3, BUY break of the Asia high | breakout | 4h trend with the trade; room ≥ $20; body ≥ 1 ATR; 15m structure with the trade; 07–20 UTC |
| C4 | 4, SELL sweep of the day's high | sweep | 1h trend with the trade; 4h move into the level ≥ 1.5 ATR; structure against the trade; outer 20% of the day's range |
| **ALL** | any of the four | | **the alert rule** |

**Liquidity levels:** previous day / week / month high and low, 1-hour swings, the Asia and London ranges, and the current day's high and low.

**Trade mechanics:**

- Entry at the 5m open at least 5 minutes after the 15m close; the website's median alert delay is 244 s.
- $13 stop; targets +$10, +$15 and +$20; 24 market hours.
- FundedNext costs and the registered $650 sizing.

## 3. Results, 28 Apr 2020 – 15 Sep 2026 (1,648 trading days) [STAT]

The random comparison uses entries of the same calendar month and direction; the lift interval is 95% day-cluster, and Holm is over the 15 units.

| Criterion | Target | Trades | Rate [Wilson 95%] | Random | Lift, points [95%] | Net R / trade [3-day 95%] | Holm p | Verdict |
|---|---|---|---|---|---|---|---|---|
| **ALL** | +$10 | 1,364 | 59.6% [57.0, 62.2] | 60.1% | −0.5 [−3.4, +2.3] | −0.035 [−0.078, +0.007] | 1.0 | FAIL |
| **ALL** | +$15 | 1,224 | 47.5% [44.8, 50.4] | 48.9% | −1.3 [−4.3, +1.6] | −0.046 [−0.099, +0.006] | 1.0 | FAIL |
| **ALL** | +$20 | 1,119 | 38.2% [35.4, 41.0] | 39.5% | −1.4 [−4.4, +1.7] | −0.048 [−0.107, +0.008] | 1.0 | FAIL |
| C1 (trade 1) | +$10 | 596 | 60.4% [56.4, 64.3] | 61.1% | −0.7 [−4.8, +3.3] | −0.011 [−0.074, +0.051] | 1.0 | FAIL |
| C1 | +$15 | 554 | 48.7% | 50.4% | −1.7 [−6.1, +2.8] | −0.027 | 1.0 | FAIL |
| C1 | +$20 | 514 | 40.5% | 41.7% | −1.2 [−5.6, +3.3] | −0.015 [−0.108, +0.080] | 1.0 | FAIL |
| C2 (trade 2) | +$10 | 56 | 50.0% [37.3, 62.7] | 56.8% | −6.8 [−20.6, +6.9] | −0.179 | 1.0 | INSUFFICIENT |
| C2 | +$15 | 56 | 46.4% | 47.4% | −1.0 [−14.8, +12.7] | −0.068 | 1.0 | INSUFFICIENT |
| C2 | +$20 | 54 | 37.0% | 40.4% | −3.4 [−16.7, +11.0] | −0.100 | 1.0 | INSUFFICIENT |
| C3 (trade 3) | +$10 | 365 | 61.1% [56.0, 66.0] | 61.9% | −0.8 [−6.0, +4.3] | +0.001 [−0.075, +0.077] | 1.0 | FAIL |
| C3 | +$15 | 337 | 50.1% | 51.2% | −1.1 [−6.4, +4.3] | −0.001 | 1.0 | FAIL |
| C3 | +$20 | 303 | 39.3% | 42.3% | −3.0 [−8.6, +2.5] | −0.023 [−0.124, +0.085] | 1.0 | FAIL |
| C4 (trade 4) | +$10 | 735 | 59.3% [55.7, 62.8] | 59.6% | −0.2 [−4.0, +3.6] | −0.048 [−0.106, +0.010] | 1.0 | FAIL |
| C4 | +$15 | 637 | 46.9% | 47.7% | −0.8 [−4.9, +3.4] | −0.054 | 1.0 | FAIL |
| C4 | +$20 | 573 | 36.5% | 37.6% | −1.2 [−5.4, +3.2] | −0.065 [−0.136, +0.007] | 1.0 | FAIL |

**What the criteria add.** Without any criterion, breakouts and sweeps over the same span lost −0.065 to −0.122 R per trade:

- breakouts reached +$10 first 57.9% of the time and +$20 first 37.7%;
- sweeps reached +$10 first 56.5% and +$20 first 33.3%.

The four trades' conditions halve the loss for breakouts. The trades they keep fall in months and directions where random entries also do better: the matched random rate at +$10 is 61.1% (C1) and 61.9% (C3), against 58.7% for all breakouts. Against random entries of the same month and direction they add nothing (every lift −0.2 to −3.0 points; C2 −6.8).

**Per trade, the combined criterion.**

- About **0.94 alerts per trading day**.
- Median time to +$10: 210 minutes; to +$20: 345 minutes.
- Median worst move against before +$20: $3.61. Median best move before the stop on a loser: $4.15.
- Longest losing run: 7 at +$10, 10 at +$20.
- Worst drawdown: 94 R at +$10 and 142 R at +$20 over six years, if every alert is traded.

## 4. The four trades under their own criteria [FACT]

| Trade | In the event set? | Meets | Result at the +5-minute entry |
|---|---|---|---|
| 1 SELL previous-day-low break | **No.** Its bar is excluded by the registered missing-data rule: it closed 45 minutes after the daily reopen, and the rule needs 50 minutes of bars. | — | — |
| 2 BUY day-low sweep | yes | C2 only | won at +$10 / +$15 / +$20 (entry 3,647.79) |
| 3 BUY Asia-high break | yes | C3 only | won at all three (entry 3,706.31) |
| 4 SELL day-high sweep | yes | C4 only | won at all three (entry 3,734.56) |

The criteria catch trades 2–4, each by its own criterion, as built.

## 5. Reported, decides nothing [STAT]

**The period of the four trades (15 Sep – 11 Dec 2026).** It was read by the forensic report and includes the four trades.

- The combined criterion reached +$20 first in 50.8% of 65 trades: lift +9.0 [−2.4, +20.8], net +0.217 R.
- C2 had 9 trades there, 77.8% of them winners.
- The same criteria over the six previous years are in §3.

**By year** (combined criterion, +$20 rate and lift):

| Year | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (to 15 Sep) |
|---|---|---|---|---|---|---|---|
| Rate | 37.6% | 29.0% | 28.8% | 31.9% | 38.2% | 45.3% | 45.6% |
| Lift (points) | −0.1 | −7.0 | −6.9 | −5.7 | −0.6 | +1.0 | +4.1 |

- The positive years are the recent, more volatile ones, as for random entries.
- 2021–2023 were 6–7 points below random.

**By direction** (combined, +$20):

- BUY 40.8% of 617 (−0.3 points);
- SELL 34.9% of 502 (−2.8).

**Stress** (combined, net R per trade):

| Stress | +$10 | +$20 |
|---|---|---|
| Entry at +0 minutes | −0.046 | −0.056 |
| Spread × 2 | −0.057 | −0.070 |
| Entry slippage $0.50 | −0.058 | −0.071 |
| FundingPips $5 per lot per side (UNVERIFIED) | −0.039 | −0.052 |

## 6. What the alerts can say (directive §7)

| State | Rule (registered) | Today |
|---|---|---|
| VALID SIGNAL | a criterion that passes here **and** on unseen data | none |
| WATCHLIST | a criterion that passes here, not yet confirmed on unseen data | none |
| NO VALID SIGNAL = NO TRADE | everything else | **all four criteria and their combination** |

No alert, dashboard or Pine change follows. The website's existing sweep and breakout alerts already report these setups as information. On 11 Dec they reported all four trades (forensic report §1).

## 7. Unseen data

**What is registered.** The same frozen criteria are evaluated on the website's recorded bars from Monday 14 Dec 2026; the store records them already. They are read once, when the combined criterion has its required count, or on 30 Sep 2027.

**How much is needed** (80% power for a 10-point lift):

| Target | Trades needed | Trades per day so far | Trading days needed |
|---|---|---|---|
| +$10 | 185 | 0.83 | about 223 |
| +$15 | 199 | 0.74 | about 268 |
| +$20 | 196 | 0.68 | about 288 |

**What that means.** About 209 weekdays fall between 14 Dec 2026 and 30 Sep 2027. At these rates the evaluation would have about 173 decided trades at +$10 and 142 at +$20, so it is expected to end **INSUFFICIENT** under its own rule.

## 8. Limitations

1. **Read data.** These years were read before, including by F4-WF for subsets of up to three of these conditions; the four criteria themselves were never measured. A FAIL on read data is a valid rejection.
2. **Prices.** Twelve Data mid prices, not broker bid / ask; the spread is a model.
3. **Trade 1.** It cannot be alerted under the registered event rules (its bar falls in the first hour after the daily reopen).
4. **Resolution.** 5-minute bars; a stop and a target in the same bar count as the stop.
5. **Sizing.** The $650 sizing question (0.49 lot loses about $662 with the spread) is unchanged and open.

## 9. Decision

**NO VALIDATED EDGE = NO TRADE stands.**

- The criteria for "the same type of trade as the four winners of 11 Dec" are developed, fixed and measured.
- On six years of data they did not beat random entries and lost money after costs, so they are not used for alerts.
- The four trades were real wins, but the conditions they shared at entry did not make similar trades win more often.
