# QPEE-LB1 results: liquidity sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and 1-hour swing highs / lows

**Registration:** `research/registrations/QPEE-LB1.json`, committed before any code or outcome (52bbc72b3), clarified before any run (52e79c5fb).

**Operator approval (2026-12-12):** "Yes please".

**Run:** GitHub Actions run 48983203782 (12 Dec 2026, 14:04–14:23 UTC), on the HistData cache of QPEE-SW1 / QPEE-NR1.
- Development 2010–2017: commit d66a9a4e6.
- Test 2018–2019: commit ed3cacaed.

**Full tables:** `docs/qpee/LB1_TABLES.md`, generated from `research/results/qpee_lb1_{test,development}.json` by `quantum/research/qpee_lb1_report.py`. Every number below is taken from those files.

## Verdict (test years 2018–2019, never read before, read once)

# NO EDGE FOUND ON UNSEEN DATA

| Family | Candidates | Test 2018–2019 |
|---|---|---|
| MS: sweeps of PDH/PDL, PWH/PWL, PMH/PML (enter at once; H2 confirmation bar; each with and without H2's trend rule) | 8 | 6 FAIL, 2 INSUFFICIENT (17–18 decided) |
| MB: breakouts of the same levels (enter at once; with and without trend) | 4 | 4 FAIL |
| SS: sweeps of the latest 1-hour swing high / low | 8 | 8 FAIL |
| SB: breakouts of the latest 1-hour swing high / low | 4 | 4 FAIL |
| LEAD: previous-week-high breakouts, enter at once, +15 | 1 | INSUFFICIENT (28 decided, the rule needs 30) |

**No candidate passed.** The smallest Holm p in a family of more than one was 1.0. LEAD, alone in its family, had p 0.182.

**90%.** The best cell with at least 100 decided trades was swing breakouts, enter at once, +15: 43.7%, against 44.3% for matched random entries. **90% is not supported by this data.**

**Decision.** NO VALIDATED EDGE = NO TRADE stands. No alert, forward test or production change follows. H2 and its forward test are unchanged.

## What was tested

**Levels.** All on 15-minute bars:
- previous day, week and calendar month high / low;
- the latest 1-hour swing high / low: the engine's swing definition, 5 bars on each side, usable only after 5 more closed hours.

**Events.** A level counts once:
- a **sweep** is a wick through the level with a close back;
- a **breakout** is a close beyond the level.

**Entries.**
- **Sweep, enter at once:** 60 s after the sweep bar closes; stop just beyond the wick (5–30 s).
- **Sweep + H2 confirmation bar:** the sweep bar or one of the next 3 bars must close beyond the previous bar's high (for a long; mirror for a short). Stop beyond the sweep extreme by 0.1 ATR, as in H2.
- **Breakout, enter at once:** 60 s after the close; stop 13 s.
- **Trend:** each entry was also tested only when H2's 1-hour trend rule agreed with the trade.

**Targets.** +15 s and +20 s decide; +10 s is reported. At $3,600, 1 s = $1.

**Comparison.**
- Matched random entries: same direction, stop, targets, time of day and week.
- Today's FundedNext costs; sizing at $650 per trade.

**Not reproducible.** H2's value-area and session conditions could not be reproduced: HistData has no traded volume.

**Data.** The 2018–2019 hour files are complete (6,316 of 6,316 each year), and the clock check matches. These were the last unread years in the cache.

## Test years 2018–2019 (516 trading days)

| Events kept | Per trading day | By level |
|---|---|---|
| Major-level breakouts: 275 | 0.53 | PDH 115, PDL 97, PWH 30, PWL 21, PMH 6, PML 6 |
| Major-level sweeps: 237 | 0.46 | PDL 110, PDH 85, PWL 21, PWH 14, PML 4, PMH 3 |
| Swing breakouts: 231 | 0.45 | SWH 131, SWL 100 |
| Swing sweeps: 192 | 0.37 | SWL 102, SWH 90 |

| +15 s, test years | Trades | Target first | Matched random | Lift, points [95%] | Net R / trade [95%] |
|---|---|---|---|---|---|
| Major sweep, enter at once | 229 | 24.0% | 27.5% | −2.2 [−8.2, +4.0] | −0.198 [−0.392, +0.002] |
| Major sweep + H2 confirmation | 103 | 34.0% | 34.3% | +1.9 [−9.1, +13.0] | −0.054 [−0.327, +0.232] |
| Major breakout, enter at once | 253 | 43.1% | 50.6% | **−9.1 [−16.8, −1.6]** | −0.106 [−0.226, +0.021] |
| Major breakout, with trend | 160 | 40.6% | 53.9% | **−15.6 [−25.6, −5.6]** | −0.155 [−0.310, −0.005] |
| Swing sweep, enter at once | 185 | 26.5% | 26.7% | +0.1 [−6.9, +7.0] | −0.104 [−0.322, +0.118] |
| Swing sweep + H2 confirmation | 88 | 34.1% | 30.5% | +4.5 [−7.7, +16.8] | +0.023 [−0.283, +0.346] |
| Swing sweep + H2 confirmation, with trend | 42 | 40.5% | 38.7% | +6.1 [−13.4, +25.4] | +0.111 [−0.370, +0.623] |
| Swing breakout, enter at once | 213 | 43.7% | 44.3% | −1.3 [−9.5, +7.2] | −0.099 [−0.234, +0.038] |
| Previous-week-high breakout (LEAD) | 28 | 60.7% | 50.3% | +10.5 [−12.6, +33.1] | +0.203 [−0.146, +0.543] |

**What the test years show:**

1. **Breakouts of the previous day / week / month high or low did worse than random in 2018–2019.**
   - They lost 9 points without the trend rule and 16 points with it.
   - In 2010–2017 they were at random: −0.0 [−3.6, +3.6] and −2.9 [−7.7, +1.9].
   - So the trend rule did not help, and the breakout result depends on the period.
2. **Entering a sweep at once is at random in both periods.** Major levels: development −0.3, test −2.2 points. Swings: +0.5 and +0.1. After costs it loses about 0.1–0.2 R per trade.
3. **H2's confirmation bar is the only rule that leaned positive in both periods. It is not an edge.**
   - Without the trend rule, lift was +0.8 to +6.5 points in development and +1.9 to +5.8 in the test.
   - Only one interval excluded 0: development major levels at +20, +6.5 [+1.1, +11.7], Holm p 0.08.
   - Net R per trade was below 0 for every major-level cell and inside the no-edge range for every swing cell.
   - It is taken on only 45–53% of sweeps. Its smaller stops (median 5.3–9.5 s) make costs a larger share of each trade.
4. **Previous-week-high breakouts.**
   - **Test years:** they kept the direction they showed before, 60.7% vs 50.3% random. But there were only 28 decided trades (31 events in two years), so the test cannot confirm or reject it.
   - **Development 2010–2017:** they show 57.7% of 104 vs 44.1%, and PASS. Those are the same years in which QPEE-NR1 found the lead, so that result is not independent. The registration fixed that development decides nothing.
   - **Status:** it stays **PROMISING BUT UNVALIDATED**, at about 15 a year. The test's detectable lift at n = 28 was 29 points. Detecting a 10-point lift at the same power needs roughly 230 trades: about 15 years of such breakouts. Previous-week-low breakouts went the other way: 40% vs 61% in the test, n 20.

## Development 2010–2017 (2,070 trading days; descriptive, decides nothing)

| Events kept | Count | Per trading day |
|---|---|---|
| Major-level breakouts | 1,167 | 0.56 |
| Major-level sweeps | 839 | 0.41 |
| Swing breakouts | 924 | 0.45 |
| Swing sweeps | 863 | 0.42 |

**Results:**
- 24 of 25 candidates FAIL. The previous-week-high lead PASSes on the years it was found in (see above).
- Major breakouts: 47.3% vs 46.4% at +15, net −0.012 R.
- Major sweeps, enter at once: 27.2% vs 27.1%, net −0.209 R.
- Swing breakouts: 45.2% vs 42.7%, net −0.065 R.

## For the alerts

**Main-area alerts (day / week / month high or low, or swing high / low):**
- They would fire about 1.8 times a trading day in total (0.37–0.56 per day for each kind and group).
- In the never-read years, no way of entering on them reached the target before the stop more often than a random entry at the same moment, and none earned money after costs.
- This holds for sweeps (enter at once or wait for H2's confirmation bar), for breakouts, and with or without H2's trend rule.

**Previous-week-high breakout:** the only lead left. It fires about once in 3–4 weeks and cannot be confirmed on the data that exists.

## What stays unchanged

Production (fd3ef67a0; engine and freeze key as at 8dd8f592), H2 and every arm, Pine, the alerts, the ledgers, the B36 / B37, QPEE-SW1 and QPEE-NR1 records. Zero expenditure.

**Data now used up.** The HistData cache holds no unread year. The 2020–2026 history has been read by earlier studies, through Twelve Data.

## Files

| File | What |
|---|---|
| `research/registrations/QPEE-LB1.json` | the registration |
| `quantum/research/qpee_lb1.py` | the study (code `6c35929c2e603395`; QPEE-SW1 `ed29fce354ced78a` and QPEE-NR1 `2ea301f35cb4909a` functions unchanged) |
| `tests/test_qpee_lb1.py` | 8 tests on synthetic ticks, run on GitHub before the study |
| `research/results/qpee_lb1_development.json`, `qpee_lb1_test.json` | results with code, input and content hashes |
| `docs/qpee/LB1_TABLES.md` | every table, generated |
| `research/trials.jsonl` | 50 trial lines (25 per partition) |
