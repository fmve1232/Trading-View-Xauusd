# 7. False versus genuine movement: what can be told apart at the time

Read-only synthesis, 12 December 2026. Sources are named per row.

**Lift** = target-first rate minus the matched random rate, in percentage points. **Out-of-sample** means data the method had not been built or tuned on.

## The rule that governs this document

A breakout is not called false because price later reversed. Every rule below classifies a move using only information available at the moment of the decision. Where a study's labels used later prices, that is stated.

## A. Classifications that were measured with information available at the time

| Class (directive §8) | Rule tested | Data | Result | Source |
|---|---|---|---|---|
| False bullish / bearish breakout | B2 FAILED_BO: close beyond the 20-bar high (low), then a close back inside within 3 bars → fade | Twelve Data 2020–23 | no trial beat random by 2 standard errors | `B2_DEVELOPMENT_RESULTS.md` |
| False breakout (trap) | B34 N: the same rule on 5m–4h | out-of-sample 2024–26 | lift −0.9 to +0.3; net R −0.126 to −0.098 | `B34_TABLES.md` |
| Liquidity-driven reversal | QPEE-SW1 R1 / R3; B34 A; B16 SWEEP | 2010–2019 (SW1), 2020–26 | at or below random (SW1 R1 +0.9, R3 +0.9; validation FAIL) | `SWEEP_STUDY_RESULTS.md` |
| Liquidity-driven continuation | QPEE-SW1 C1; B34 F | as above | C1 −2.1 (dev), −1.2 (validation); B34 F −2.7 to +4.3 | as above |
| Genuine bullish / bearish movement (continuation) | B34 B / K; B20 candle runs | out-of-sample | +4 points in 2024–26 only; development and validation about 0 or negative (doc 5) | `B34_TABLES.md`, `B20_RESULTS.md` |
| Temporary retracement vs complete reversal | B34 G20 / G100 / G200; B34 C (change of character); B34 D (market-structure shift) | out-of-sample | all NOT SUPPORTED (doc 4, doc 5) | `B34_TABLES.md` |
| Indecisive market | B34 regimes (ATR tercile, 1h trend); QPEE-B §7 | out-of-sample | every regime within −0.1 to +1.2 points. Stop-first ratio in compression 1.17 [1.09, 1.25], which is geometry | `B34_RESULTS.md`, `STUDY_B_RESULTS.md` |

## B. The earliest reliable moment, and the cost of waiting for it

Waiting for more confirmation was measured four ways. Each time, the information arrived only by spending price.

| Confirmation | What it buys | What it costs | Net | Source |
|---|---|---|---|---|
| A 15m close in the signal's direction (after 5m signals) | +0.5 points vs random (unconfirmed: +0.7) | $0.28–1.02 per oz of price, in 14 of 15 mechanisms | worse | `B34_RESULTS.md` §5 |
| A 15m close $15 beyond the trigger (B19 / CONFIRM-LIVE) | confirmed setups 44.0% vs about 44% random | −0.302 R per signal in price | +0.040 [−0.067, +0.146] vs immediate, Holm 0.97; the gain is abstention | `STUDY_B_RESULTS.md` §6.1 |
| A close beyond the sweep bar's other end (SW1 R3) | +0.9 points | 3.8 s worse fill; price term −0.246 R | the gain is abstention (+0.306 R) | `SWEEP_STUDY_RESULTS.md` |
| Waiting for a $10 / $15 / $20 move first (B30) | — | — | Holm p 0.81 / 0.81 / 0.52 | `B30_RESULTS.md` |

**The cost of classifying wrongly.**
- After a 5m signal, price continues for 5–15 minutes by about $0.23–0.27 per oz (QPEE-B Part 2), so a confirmation that arrives later has already been partly paid for.
- An early classification is no better than a coin toss at the target distance (doc 6).
- A late classification is paid for in price.

## C. Labels that used later prices (stated so they are not mistaken for findings)

- **CONFIRMED vs REJECTED setups** (QPEE-B §6.1 contrasts i and ii): the gap of +1.50 R at +$15 follows mechanically from a definition that uses later prices. It is not evidence.
- **"Trades that would have reached +$15 at some point"** (B16: about 65%): this uses the whole day's path and ignores the stop. It is not tradable.

## D. Live record: genuine or false breakouts, independent of every historical study

SETUP-LIVE, B16 rules, 2026-11-06 → 2026-12-12, +$15 before −$13. Random rate: 46.4%.

| Rule | Result | Reading |
|---|---|---|
| BREAKOUT | 51.2% of 250 [45.0, 57.3] | not distinguishable from random |
| 4H BREAKOUT | 48.6% of 74 [37.6, 59.8] | not distinguishable from random |
| SWEEP | 40.0% of 125 [31.8, 48.8] | below random |

**Reading.** The live data does not separate genuine breakouts from false ones better than chance. If anything, sweep reversals do worse than random, but the interval is wide.

## Update 12 Dec 2026: acceptance and false breakouts, measured after this package

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

**Retests.** A broken level is retested more often than a random line at the same distance: −5.2 points at 15 minutes, −3.0 to −4.9 at every longer horizon (QPEE-NR1 validation, 1,381 breakouts). Measured at the decision, the breakout bar's distance beyond the level and its body share do not reverse this.

**Breakouts on never-read years.** In 2018–2019, breakouts of the previous day / week / month high or low reached the target before the stop **less often** than random entries at the same moments: −9.1 [−16.8, −1.6] points, 253 trades. In 2010–2017 they were at random (−0.0). Whether a breakout is genuine or false is therefore not predictable from these rules, and it varies by period.

**Waiting for acceptance.** Entering after 15 / 30 / 60 minutes without a retest was never better than random. Its per-signal gain is abstention (doc 4 update).

## Verdict

**NO VALIDATED EDGE.** No rule using information available at the decision separates genuine moves from false ones out-of-sample. Waiting for confirmation moves the classification later, at a price cost equal to or greater than what it earns.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
