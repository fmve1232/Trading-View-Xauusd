# QPEE-NR1 results: no-retest probability, pullback bands and current-day high / low levels

**Registration:** `research/registrations/QPEE-NR1.json`, committed before any code or outcome (5aaa74aa0).

**Operator approval (2026-12-12):** "Approved, run the no-retest and pullback band studies", with current-day high / low levels added.

**Run:** GitHub Actions run 48966333551 (12 Dec 2026, 11:01–11:37 UTC), one job, on the HistData cache of QPEE-SW1.
- Development: commit 2de8eb774.
- Validation: commit 5f44d09b8.

**Full tables:** `docs/qpee/NR1_TABLES.md`, generated from `research/results/qpee_nr1_{development,validation}.json` by `quantum/research/qpee_nr1_report.py`. Nothing in this document was typed from memory.

## Verdict

# NO EDGE FOUND ON UNSEEN DATA

| Family | Candidates | Validation 2016–2017 | Sealed 2018–2019 |
|---|---|---|---|
| NR: breakout entries, immediate or after 15 / 30 / 60 min with no retest | 8 | **all 8 FAIL** | not opened |
| PB: limit entries at 10 / 20 / 30 / 40 / 50 / 61.8 / 78.6% of the breakout leg | 14 | **all 14 FAIL** | not opened |
| CD: current-day high / low sweeps, reversal and continuation | 4 | **all 4 FAIL** | not opened |

All 26 candidates also fail in development, where every lower 95% bound of net R per trade is below −0.097 R.

**No candidate reached the pass rule.** The rule needs all three of:
1. a lift over matched random entries;
2. a Holm-adjusted p below 0.05 within its family;
3. a lower 95% bound of net R per trade above 0 after FundedNext costs.

The smallest validation Holm p was 1.0. The sealed years stay locked, as registered.

**90%.** The highest target-first rate among the 25 validation cells with at least 100 decided trades was 47.7% (W60, +15). Its 95% Wilson interval is 42.7–52.8%; matched random entries reached 48.6%. **90% is not supported by this data.**

**Decision.** NO VALIDATED EDGE = NO TRADE stands. No alert, forward test or production change follows from this study.

## What was measured

| | Development 2010–2015 | Validation 2016–2017 |
|---|---|---|
| Minute files (same bytes as QPEE-SW1 for the same years) | `68e9d8ede6a3104d` = SW1 | `a06b310c33674f95` = SW1 |
| Breakouts (15m close beyond an intact level) | 4,436; 118 excluded; **4,318 kept** | 1,414; 33 excluded; **1,381 kept** |
| Of which current-day high / low (CDH / CDL) | 880 + 808 | 269 + 255 |
| Of which previous-week high / low (PWH / PWL) | 82 + 77 | 29 + 19 |
| Current-day high / low sweeps | 2,959; 11 excluded; **2,948 kept** | 957; 1 excluded; **956 kept** |

**Rates.** About 2.8 breakouts and 1.9 current-day sweeps per trading day.

**Exits.** Tick-resolved races over 24 trading hours:
- Breakout entries: stop 13 s; targets +15 s and +20 s.
- Sweeps: SW1's structural stop.
- s = price / 3600, so at $3,600, 13 s is $13 and 15 s is $15.

**Costs.** Today's FundedNext spread, commission and swap. Sizing is $650 including cost; R = $650.

**Comparison.** Each trade is compared with matched random entries:
- same direction, stop, targets and cost;
- same ISO week, at the same clock time on other days;
- same volatility tercile.

**Statistics.** Day-cluster bootstrap with 10,000 resamples.

**Integrity checks (both partitions):**
- The identity against immediate entry sums to within 3.5 × 10⁻¹⁷.
- Each W15 / W30 / W60 fill rate equals the no-retest probability at that horizon to the fourth decimal. Development: 48.24 / 39.56 / 30.80%. Validation: 47.36 / 37.73 / 28.75%.
- 0 ambiguous races.
- 52 trial lines (26 per partition) in `research/trials.jsonl`.
- The current-day reversal reproduces QPEE-SW1's reversal on other levels: development 28.2% vs SW1's 28.6%.

## Q1. Does price come back to a broken level?

Yes, usually and quickly. **It comes back more often than it does to a random line at the same distance.**

| Validation 2016–2017, 1,381 breakouts | 15 min | 30 min | 60 min | 4 h | rest of session |
|---|---|---|---|---|---|
| No retest | 47.4% | 37.7% | 28.7% | 16.8% | 20.3% |
| Random pseudo-level, no touch | 52.4% | 42.7% | 33.5% | 20.0% | 25.1% |
| Difference, points [95%] | −5.2 [−7.6, −2.9] | −4.9 [−7.4, −2.4] | −4.5 [−6.9, −2.0] | −3.0 [−5.0, −0.8] | −4.7 [−7.0, −2.3] |

Development shows the same pattern: −7.2 points at 15 min, and −2.9 to −7.2 points at every horizon.

**Timing.**
- Half of the breakouts that come back do so within 8 minutes. The 75th percentile is 47 minutes.
- Only about 1 breakout in 6 never returns to the level within 4 hours.

**Groups.**
- No level type or breakout-bar tercile turns this around consistently.
- Larger closes beyond the level are retested less, as distance alone predicts: 84% not retested within 15 min in the top distance tercile. Even there, the difference from the random line is −3.2 [−7.0, +0.4] points.

**Caveat.** The control is matched on the 1-hour ATR regime, not on the breakout bar's own range. Part of the excess retesting may come from the higher volatility right after a large bar. Either way, a broken level is not "accepted" at a useful rate.

## Q2. Entering only when the level has not been retested

| Validation, +15 s | Trades | Target first | Matched random | Net R / trade [95%] | Net R per signal |
|---|---|---|---|---|---|
| E0: immediately (60 s after the close) | 1,306 | 45.4% | 45.8% | −0.060 [−0.124, +0.006] | −0.060 |
| W15: no retest for 15 min | 614 | 45.3% | 47.4% | −0.066 [−0.156, +0.023] | −0.031 |
| W30: no retest for 30 min | 490 | 46.7% | 48.5% | −0.032 [−0.133, +0.068] | −0.012 |
| W60: no retest for 60 min | 371 | 47.7% | 48.6% | −0.002 [−0.108, +0.102] | −0.001 |

**Waiting does not make entries more accurate.** Each W cell is at or below its matched random rate. Waiting also gives a worse price: the median fill is 0.7 / 1.1 / 2.4 s worse than immediate entry.

**Per signal, waiting looks better than immediate entry. That gain is abstention.**
- In validation, W60 is +0.059 R per signal [+0.001, +0.116].
- In the identity, the price-and-timing term is −0.069 and the abstention term is +0.128. Development: −0.111 and +0.170.
- Skipping 71% of breakouts avoids 71% of a losing trade. Per signal it is still −0.001 R.

Fewer trades is not better entry accuracy (`CLAUDE.md`).

## Q3. Pullback bands (limit order at a fixed retracement of the breakout leg)

| Validation, +15 s | Filled | Target first | Matched random | Net R / trade [95%] | Fill vs immediate (s, median) |
|---|---|---|---|---|---|
| 10% | 99.8% | 43.8% | 45.8% | −0.091 [−0.156, −0.026] | −0.23 |
| 20% | 97.9% | 44.8% | 46.6% | −0.073 [−0.139, −0.007] | +0.53 |
| 30% | 83.9% | 47.1% | 47.6% | −0.028 [−0.098, +0.042] | +1.19 |
| 40% | 61.0% | 47.1% | 47.3% | −0.040 [−0.124, +0.043] | +1.95 |
| 50% | 38.7% | 45.8% | 47.7% | −0.065 [−0.165, +0.033] | +2.79 |
| 61.8% | 19.8% | 42.2% | 46.5% | −0.121 [−0.250, +0.012] | +3.85 |
| 78.6% | 7.4% | 42.0% | 47.8% | −0.124 [−0.340, +0.097] | +6.34 |

**Deeper limits get a better price, but they fill on the trades that keep going against the breakout.** Their target-first rate falls below matched random as the depth grows:
- Development: −4.2 points at 50%, −6.1 at 61.8%, −10.2 at 78.6%.
- Validation: −1.6, −4.5 and −6.4 points.

That is the adverse selection QPEE-SW1 found for sweep pullbacks.

**Shallow limits (10–20%) are worse than immediate entry.** They fill almost always, often at a worse price because the running extreme has moved on.

**No band has a positive lower bound on net R.** Per signal against immediate entry, no validation interval excludes 0 except the 10% band, and that one is negative.

## Q4. Current-day high and low

| Validation | Trades | Target first | Matched random | Net R / trade [95%] |
|---|---|---|---|---|
| CDH / CDL **sweep**, reversal (+15 s, structural stop) | 927 | 25.5% | 24.9% | −0.169 [−0.279, −0.055] |
| CDH / CDL sweep, continuation (+15 s) | 461 | 29.7% | 32.0% | −0.125 [−0.267, +0.026] |
| CDH **breakout**, immediate (+15 s, 13 s stop) | 248 | 51.2% | 47.3% | +0.036 [−0.106, +0.171] |
| CDL breakout, immediate (+15 s) | 242 | 48.8% | 44.1% | +0.025 [−0.120, +0.165] |

**Development (2010–2015):**
- CDH breakouts: 42.9% vs 42.8%, net R −0.115.
- CDL breakouts: 44.4% vs 48.5%, net R −0.076.
- Sweep reversal: 28.2% vs 27.7%.

**An alert on the current day's high or low, as a sweep or as a breakout, does not move price in the alert's direction more often than a random entry at the same time.**
- The small positive validation differences on CDH / CDL breakouts (+4.0 [−4.4, +12.2] and +2.7 [−6.1, +11.1] points) do not appear in development.
- These levels are the most frequent in the study: about 1 breakout and 1.9 sweeps a day. That frequency is what an alert on them would carry.

## The one group that was positive in both partitions (not a registered candidate)

The per-level breakdown of immediate entry (E0, +15 s) is reported for 10 level types. Previous-week-high (PWH) breakouts were the only group positive in both partitions. Its mirror, previous-week low (PWL), was not.

| PWH breakout, E0, +15 s | Trades | Target first | Matched random | Difference, points [95%] | Net R / trade [95%] |
|---|---|---|---|---|---|
| Development 2010–2015 | 77 | 54.5% | 42.1% | +13.0 [+0.7, +24.8] | +0.141 [−0.080, +0.364] |
| Validation 2016–2017 | 27 | 66.7% | 50.1% | +20.8 [+4.7, +36.8] | +0.347 [−0.012, +0.692] |
| B16, other data and rule (2020–2023, 15m bars) | 57 | 50.9% | 46.7% | z +0.63 | n/a |
| PWL breakout, validation | 19 | 36.8% | 67.0% | −35.7 [−62.1, −7.3] | −0.226 [−0.677, +0.229] |

**Status: PROMISING BUT UNVALIDATED.** It is not an edge.
- It was picked from 10 groups after looking at development.
- Its net R interval includes 0 in both partitions.
- Its mirror fails.
- It occurs about 14 times a year, about once a month.

At that rate, the sealed 2018–2019 years hold about 30 such events. A test there would be UNDERPOWERED under the registered rule (600 decided). It cannot reach the operator's evidence standard on the data available, and it does not change NO TRADE.

## What stays unchanged

Production (fd3ef67a0, engine and freeze key as at 8dd8f592), Pine, the alerts, the ledgers, B36 / B37 and QPEE-SW1 records. The sealed 2018–2019 years remain unread. Zero expenditure: GitHub Actions on the repository's own minutes and the existing HistData cache.

## Files

| File | What |
|---|---|
| `research/registrations/QPEE-NR1.json` | the registration |
| `quantum/research/qpee_nr1.py` | the study (code `2ea301f35cb4909a`; uses QPEE-SW1 `ed29fce354ced78a` unchanged) |
| `tests/test_qpee_nr1.py` | 10 tests on synthetic ticks, run on GitHub before the study |
| `research/results/qpee_nr1_development.json`, `qpee_nr1_validation.json` | results with code, input and content hashes |
| `docs/qpee/NR1_TABLES.md` | every table, generated |
| `research/trials.jsonl` | 52 trial lines |
