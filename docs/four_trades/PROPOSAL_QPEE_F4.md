# Proposal QPEE-F4: room to the next liquidity level, and current-day sweeps at a $13 stop

**Status: SUPERSEDED, 13 Dec 2026. Never run.**

- The operator instructed work on the four trades under the directive itself. The room condition (H1) was tested there, with the other conditions, in the walk-forward study F4-WF (`F4WF_RESULTS.md`).
- **H2 is withdrawn.** Its basis, +9.3 points against same-day random entries, was an artefact of a biased benchmark. With calendar-month matching it is 0.0 [−10.3, +12.2] (forensic report, correction note).
- The text below is kept unchanged as the record.

**Original status: PROPOSED. NOT APPROVED. NOT RUN. No code has been written for it.**

- **Why it exists.** It is the next-phase recommendation of `FOUR_TRADES_FORENSIC_2026-12-12.md` §6 and §12.
- **What happens on approval.** CLAUDE.md requires a written proposal approved by the operator before any new study. On approval:
  1. this text is frozen as `research/registrations/QPEE-F4.json`;
  2. the code is written and tested;
  3. the stages below run once each.
- **What it does not touch.** No production file, alert, freeze key, Pine file or B36 / B37 record is involved. It needs no paid service and no new recorder: the website already stores the bars.

## Hypotheses (two, fixed now; nothing else will be tested)

**H1: room.** Some LB1 / NR1 events have the next known opposing level at least **$20** away. Those events reach **+$10 before −$13** more often than:

- (a) random entries on the same day, in the same direction, that also have room ≥ $20;
- (b) the same events with room < $20.

The opposing levels are:

- previous day / week high and low;
- the day's high / low so far;
- the completed Asia (22–07 UTC) and London (07–12 UTC) ranges;
- 1-hour swings confirmed in the last 7 days.

**H2: current-day sweeps.** A wick beyond the current day's high or low with a close back inside (NR1's CDH / CDL sweep, unchanged), traded in the reversal direction, reaches **+$20 before −$13** more often than random entries on the same day in the same direction.

**Where they come from.** Both were found in-sample on 15 Sep – 11 Dec 2026:

| | In-sample result | Holm |
|---|---|---|
| H1 | 65.5% of 119 vs 54.0% random with room and 51.4% events without room | 0.42 |
| H2 | +9.3 points [0.0, +19.9] | 0.39 |

They are hypotheses, not findings.

## Fixed definitions

| Item | Value |
|---|---|
| Events | `qpee_lb1.detect` and `qpee_nr1.detect`, unchanged, on 15m bars; one entry per bar and direction |
| Room | `four_trades_forensic.features()["room"]` as committed (SHA-256 prefix `3323e59fa6fc98e2`); threshold $20, no other value |
| Entry (primary) | the open of the 5-minute bar that starts 5 minutes after the signal bar's close. The website's measured alert delay is a median of 244 s. |
| Entry (reported) | the open of the first 5-minute bar after the close |
| Stop / targets | $13 from the fill; H1 decides at +$10, H2 at +$20; the other targets are reported |
| Horizon | 288 five-minute bars (24 market hours); a stop and a target in one bar count as the stop |
| Random control | every 15m close in both directions; matched on trading day and direction (H1 also on room ≥ $20) |
| Costs | FundedNext: commission 0.0016% once (OBSERVED), spread by hour 0.37 / 0.50 / 0.80 (MODEL), entry slippage $0.20 (ASSUMED), stop slippage $0.07 (OBSERVED), swap (DOCUMENTED). FundingPips is reported as an UNVERIFIED scenario. |
| Sizing | the registered $650 rule; the loss at the stop including spread is also reported (open question in the forensic report §8) |
| Statistics | day-cluster bootstrap, 10,000 resamples, seed 20261212; Holm over H1 and H2 |
| PASS (each hypothesis) | all three: matched lift > 0; Holm p < 0.05; lower 95% bound of net R per trade > 0 after costs, at the primary entry |

## Stage 1: rejection screen on previously read data

**Data.** Twelve Data 5-minute XAU/USD, 16 Mar 2020 – 14 Sep 2026: the `research-data` branch, `TD_XAU_USD_5min`. Earlier studies (QPEE-A, B33, B36) read these years for other questions, so the data **can reject but cannot validate**.

**Rule.** A hypothesis whose matched lift point estimate is ≤ 0, or whose net R point estimate is ≤ 0, is **rejected** here and goes no further.

## Stage 2: validation on unseen data

**Data.** The website's recorded 5m / 15m bars from the first trading day after approval. They are read **once**.

**When it is read.**

- H1: on the first Saturday when H1 has **195 decided events**. That is 80% power for a 10-point lift at one-sided α 0.05, with a design effect of 1.3. At the in-sample rate of 1.9 a day this takes about 105 trading days.
- H2: on the first Saturday when H2 has **240 decided events**, about 175 trading days.
- In either case, no later than **30 Sep 2027**. A sample short of its target at that date is reported as INSUFFICIENT, never as PASS.

**Result.** The verdict for each hypothesis is PASS, FAIL or INSUFFICIENT under the rule above. Nothing is tuned between the stages.

## What follows each verdict

- **FAIL or INSUFFICIENT.** NO VALIDATED EDGE = NO TRADE stands, and the hypothesis is added to `research/REJECTIONS.md` or the open list.
- **PASS.** A separate pre-registration amendment, for the operator to approve, proposes a display-only WATCHLIST line on the existing sweep / breakout alerts. No VALID SIGNAL state and no trading follow from this study alone.
- **90%.** It is not a target of this study. In-sample, H1 is 65.5% at +$10 and H2 is 38.6% at +$20.
