# Amendment K: how the sweep and breakout records are read at 100

**Status: APPROVED by the operator on 23 December 2026** ("Yes, approve Amendment K and merge it"). Proposed on 22 December.
The text in force is in `audit/PREREGISTRATION.md`, with the details of the calculation. Counting starts on 23 December 2026, 23:00 UTC.
Progress: `python audit/tools/amendment_k_read.py`.

## Why it is needed

1. **Some 4h samples will not reach 100 in a practical time.** At today's rate, 4h sweeps reach 100 in January 2028 and
   4h E1 breakouts in December 2027. The other forward tests end on 30 June 2027 (`docs/FORWARD_REACHABILITY.md`).
2. **No test is written down for the moment a sample reaches 100.** B31b-W7 only says that nothing is evaluated earlier.
   The 15m sweeps had passed 100 by 22 December 2026, so the test must be fixed before anyone reads that record as evidence.
3. **The record has been visible on the website from the start.** A test written now is therefore not blind for the
   records that already exist.

## The proposal

**K1. A clean start.** Only sweeps and breakouts detected after the merge of this amendment count. Earlier ones stay in the
log as description.

**K2. Groups.** Each stream is read in three groups: 15m, 30m, and 1h with 4h together. The streams are sweeps, breakout
entry E1 and breakout entry E2. That makes nine tests. Every timeframe is still shown on its own as description.

**K3. One reading.** Each group is read once, at its first 100 decided records, or on 30 June 2027. A group with fewer than
100 on that date is INSUFFICIENT.

**K4. The test.** The +$10 target before the record's own stop, in R, net of the cost in `docs/COSTS.md`.
- A group passes only when the lower end of its 95% interval, resampled by trading day, is above zero and its Holm-adjusted p over the nine tests is below 0.05.
- Anything else is NOT SUPPORTED.

**K5. What a pass would mean.** Only that a written research proposal may be put to the operator. It would not start an
entry alert. "No validated edge = no trade" stays in force.

## What it does not change

Levels, detection, alerts, targets, the engine, the freeze key and every existing record stay as they are.

## Expected timing

The rates below are the ones measured so far (`docs/FORWARD_REACHABILITY.md`); the count restarts at the merge.

| Group | Decided per trading day | Trading days to 100 |
|---|---|---|
| Sweeps 15m / 30m / 1h with 4h | 4.8 / 1.1 / 1.1 | 21 / 90 / 94 |
| E1 15m / 30m / 1h with 4h | 2.6 / 1.5 / 1.6 | 38 / 67 / 64 |
| E2 15m / 30m / 1h with 4h | 2.9 / 1.8 / 2.1 | 35 / 56 / 47 |

From 23 December 2026 to 30 June 2027 there are about 136 trading days, so all nine groups are expected in time.
