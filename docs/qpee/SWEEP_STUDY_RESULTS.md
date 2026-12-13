# QPEE-SW1 results: liquidity sweeps of major XAUUSD levels, on years never read before

**Verdict: NO SWEEP EDGE FOUND ON UNSEEN DATA.**

None of the 8 carried candidates passed validation, so the 2018–2019 sealed years stay locked (the code refuses to open them).

**90% is not supported by this data.**

Every number below comes from:
- **Results:** `research/results/qpee_sw1_{integrity,gate,selection,validation}.json` (commits d1d722477, ee5944cbc, e9e8718ab);
- **Code:** `quantum/research/qpee_sw1.py` (sha256 prefix ed29fce354ced78a);
- **Tables:** `docs/qpee/SWEEP_STUDY_TABLES.md`, generated from those files by `quantum/research/qpee_sw1_report.py`.

Units:
- **s** = price / 3600 at the sweep bar's close: +15 s is +$15 at $3,600, about +$4.4 to +$7 at 2010–2017 prices.
- **R** = the $650-including-cost risk unit.
- **Today's cost** = FundedNext's spread, commission and swap.

## What was tested

QPEE-SW1 is registered in `research/registrations/QPEE-SW1.json`, with two amendments written before any outcome:
- **A1:** the data source;
- **A2:** the data's clock.

**The sweep.** A 15-minute bar wicks through an intact major level and closes back inside. The levels are:
- the previous day's high/low;
- the previous week's high/low;
- the Asia and London session highs/lows;
- equal highs/lows.

**Four real-time entries.** Each fills 60 seconds after the alert, at the ask for a buy and the bid for a sell:

| Entry | What it does |
|---|---|
| R1 | Immediate reversal. |
| R2 | Limit order at the swept level for 60 minutes. |
| R3 | Reversal after a 15-minute close beyond the sweep bar's other end. |
| C1 | Continuation after a close back beyond the level. |

**Stops, targets and costs.**
- **Stop:** beyond the wick, with a minimum of 5 s and a maximum of 30 s.
- **Targets:** +15 s and +20 s, resolved tick by tick over 24 hours.
- **Costs:** today's costs.
- **Comparison:** each trade is compared with matched random entries (same week, same clock time, same volatility, same direction, same stop and target).

**The search.** It used development years only: 15 rules × 4 entries × 2 targets, giving 120 rules and 8 carried candidates.

**The pass rule.** Holm-adjusted lift over random < 0.05 AND the lower 95% bound of net R > 0.

## Data

**Source.** HistData.com XAUUSD ticks 2010–2019, 120 monthly files, fetched one at a time by one GitHub Actions job. Nothing ran on a PC, and raw data was never committed.

**Clock.**
- **Finding:** HistData's time stamps turned out to be New York local time, not the fixed EST its FAQ states.
- **Catch:** the data gate caught this, so the first run stopped before any outcome.
- **Proof:** only under New York time do 08:30 New York data releases peak at 12:30 UTC in summer and 13:30 UTC in winter (`research/results/qpee_sw1_tzcheck.json`).
- **Result:** amendment A2 re-read the data with the New York clock.

**Data gate (passed).**

| Check | Result |
|---|---|
| Coverage | 100% of 63,092 trading hours |
| Daily break | At 21:00 UTC in summer and 22:00 UTC in winter in all 8 years |
| GC futures daily closes | 2,513 days; median gap 0.14%; daily-return correlation 0.90 at lag 0 |
| Price ranges | Match gold's known history (2011 high $1,920; 2015 low $1,047) |

## Results

### Development, 2010–2015

There were 3,609 sweeps after 115 exclusions. Primary cell (today's cost, 60 s delay, structural stop):

| Entry | Trades | Price reached the target first | Matched random | Lift (points, 95%) | Net R per trade (95%) |
|---|---:|---:|---:|---|---|
| R1 +15 s | 3,499 | 28.6% | 27.8% | +0.9 [−0.8, +2.5] | −0.115 [−0.167, −0.063] |
| R1 +20 s | 3,499 | 23.9% | 22.3% | +1.6 [−0.0, +3.2] | −0.099 [−0.158, −0.040] |
| R2 +15 s | 2,444 | 21.9% | 24.7% | −3.1 [−5.0, −1.2] | −0.279 [−0.348, −0.210] |
| R3 +15 s | 1,574 | 37.1% | 36.5% | +0.9 [−1.7, +3.5] | −0.116 [−0.179, −0.053] |
| C1 +15 s | 1,619 | 35.2% | 37.3% | −2.1 [−4.8, +0.6] | −0.147 [−0.211, −0.075] |

- **Against random:** no entry beats random entries by more than 1.6 points.
- **Net R:** every entry loses money after cost.
- **At zero cost:** R1 is still flat: −0.024 R (+15 s) and −0.014 R (+20 s).
- **The search:** the chosen rules (R1 / R3: top tercile of F4; R2: session or equal levels; C1: top tercile of F3) all had negative lower bounds in development.

### Validation, 2016–2017 (read once)

There were 1,269 sweeps. All 8 candidates failed.

| Candidate | Rule | Decided | Price reached the target first | Random | Lift (95%) | Holm p | Net R (95%) | Verdict |
|---|---|---:|---:|---:|---|---:|---|---|
| R1 +15 s | F4 top | 480 | 30.8% | 26.0% | +4.6 [−0.1, +9.2] | 0.218 | −0.040 [−0.182, +0.103] | FAIL |
| R1 +20 s | F4 top | 468 | 24.1% | 21.0% | +2.7 [−1.8, +7.1] | 0.593 | −0.050 [−0.214, +0.112] | FAIL |
| R2 +15 s | F7 = 0 | 741 | 22.8% | 24.0% | −1.2 [−4.9, +2.6] | 1.000 | −0.199 [−0.316, −0.082] | FAIL |
| R2 +20 s | F7 = 0 | 733 | 17.6% | 19.3% | −1.7 [−5.1, +1.7] | 1.000 | −0.226 [−0.356, −0.094] | FAIL |
| R3 +15 s | F4 top | 191 | 39.8% | 34.3% | +5.9 [−2.2, +14.1] | 0.459 | −0.029 [−0.218, +0.172] | FAIL |
| R3 +20 s | F4 top | 184 | 33.2% | 26.6% | +6.6 [−2.0, +14.9] | 0.459 | −0.026 [−0.249, +0.207] | FAIL |
| C1 +15 s | F3 top | 124 | 35.5% | 40.2% | −4.9 [−14.8, +5.7] | 1.000 | −0.139 [−0.364, +0.092] | FAIL |
| C1 +20 s | F3 top | 121 | 31.4% | 34.8% | −4.5 [−14.5, +6.0] | 1.000 | −0.114 [−0.364, +0.147] | FAIL |

No candidate's lift survived the multiple-test correction, and no candidate's net R lower bound was above zero.

## What the measurements say about entering after a sweep

1. **Sweeps of major levels do not predict the next +$15 / +$20 move.**
   - **Reversal entries:** reach the target about as often as random entries at the same moments.
   - **Continuation entries:** do the same.
   - **Development:** within ±3 points of random.
   - **Validation:** within ±7 points, never significant.
2. **The limit order at the swept level (R2) gets a better price, but worse trades.**
   - **Price:** its median fill is 1.4 s better than an immediate fill.
   - **Selection:** the orders that fill are the sweeps that keep going: lift −3.1 points in development.
   - **Per signal:** better price adds +0.13 R; the selection effect costs −0.21 R.
3. **Waiting for confirmation (R3) does not improve the entry.**
   - **Price:** the fill is 3.8 s worse.
   - **Selection:** its small gain over R1 per signal comes entirely from skipping trades. The price-and-timing term is −0.25 R and the abstention term +0.31 R.
   - **Precedent:** this is the same pattern that closed Method E.
4. **Speed is not the problem.** Entering 0, 60 or 180 seconds after the sweep changes R1 by about 0.01 R (−0.126, −0.115 and −0.120 R).
5. **Costs make a flat result negative.**
   - **Zero cost:** about −0.02 R.
   - **Today's FundedNext costs:** −0.10 to −0.15 R per trade for R1, R3 and C1, and −0.28 R for R2.
6. **Fixed-dollar targets are worse.**
   - **Development:** a real $15 target at 2010s prices was reached first 19% of the time (R1, −0.19 R).
   - **Validation:** 13% of the time (−0.23 R).
7. **5-minute sweeps behave the same**: 10,231 development events, all net R negative.

**On 90%.** The highest rate any cell reached:
- **Development:** 45.4% (R1, fixed 13 s stop, +15 s), the highest among 176 cells with at least 100 decided trades.
- **Validation:** 45.6%.

With a 13 s stop and a 15 s target, a driftless price reaches the target first about 13/28 ≈ 46% of the time. So the stop/target geometry explains these rates; there is no predictive skill in them.

## Limitations

- **HistData's quote source is not named.** Its spread is constant within a file, so the era-cost table is descriptive only. Its prices and clock were checked against GC futures and against US release times.
- **F4 uses quote changes with unit sizes,** because HistData publishes no sizes.
- **These are 2010–2017 conditions.** At those prices, +15 s means about $5 per oz.
- **The study tests these 4 entries on these 10 level types only.** It does not test other sweep definitions; testing them on these years would be a rescue, which the registration forbids.

## Consequences (as registered)

- **Verdict:** NO SWEEP EDGE FOUND ON UNSEEN DATA.
- **Alerts:** the sweep alerts stay information only. No ENTRY alert, forward test or production change follows from this study.
- **Sealed years:** 2018–2019 stay unread.
- **No rescue:** no new filter, level, stop, target or timeframe is tried on these years.
- **Standing decision:** NO VALIDATED EDGE = NO TRADE is unchanged.
