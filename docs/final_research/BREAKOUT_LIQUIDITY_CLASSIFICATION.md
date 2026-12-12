# 3. Breakouts and liquidity: classification evidence

Read-only synthesis, 12 December 2026. Sources are named per row.

**Lift** = target-first rate minus the matched random rate, in percentage points. **Out-of-sample** means data the method had not been built or tuned on.

## A. Breakouts

### Levels and definitions tested

| Level (directive §3) | Tested in | Definition |
|---|---|---|
| Previous day high / low | B2 BREAK_PD; B16; B34 I | first close beyond (B2); close beyond, outside the value area (B16) |
| Previous week high / low | B16; QPEE-SW1 (sweeps) | as B16 |
| Asian high / low | B34 L | first London close beyond the completed Asian range |
| London / New York high / low | QPEE-SW1 (London levels); B4 (session-open momentum) | — |
| Consolidation boundaries | B34 J; B1 (Donchian) | a 20-bar range ≤ 1.5 × ATR(100), then a close outside it with range ≥ 1.5 × ATR(14) |
| Intraday swing points | B34 B (break of structure), E (break then retest), N (failed breakout) | last confirmed swing high / low, 2 bars each side |
| Equal highs / lows | B2 SWEEP_EQ; QPEE-SW1 EQH / EQL | — |
| Order-block boundaries | B16 (breakout not into an opposing order block) | — |
| 4h candle high / low | B18; live SETUP-LIVE "4H BREAKOUT" | — |

### Results

| Study | Breakout rule | Data / period | n | Target first | Random | Lift | Verdict | Source |
|---|---|---|---|---|---|---|---|---|
| B16 | close beyond a level, outside the value area | Twelve Data 15m 2020-04 → 2023-01 | 6,729 | 46.1% | 46.3% | −0.2 | FAIL | `B16_RESULTS.md` |
| B17 | B16 + four confirmations | as B16 | 184 | 51.6% | 46.3% | +5.3 (p 0.072) | FAIL | catalogue |
| B18 | 4h candle breakout + confirmations | as B16 | 319 | 45.8% | 46.2% | −0.4 | FAIL | catalogue |
| B10 | BREAK in trend, ±$13 | 2020–22 | 540 | 52.4% | ~50% | ~+2 | FAIL | catalogue |
| B19 | trigger, then a 15m close $15 / $20 beyond it | development / validation | 125 dev trades | dev +$2.32 / oz → **validation −$3.04 / oz** | — | — | FAIL | `B19_RESULTS.md` |
| B21 | site breakout / liquidity alerts + confirmation | 8 units | — | 43.4–49.6% | 46.2% | ≤ +3.4 | FAIL 8 of 8 | `B21_RESULTS.md` |
| B34 E | break, then retest within 0.25 ATR, out-of-sample | 2024-07 → 2026-11 | 283–4,178 per timeframe | — | — | −1.7 to +1.4 | NOT SUPPORTED | `B34_TABLES.md` |
| B34 J | contraction then expansion, out-of-sample | as above | 3–66 | 65–100% | 52–56% | — | INSUFFICIENT (tiny n) | as above |
| B34 L | London break of the Asian range, out-of-sample | as above | 350–417 | 57.4–60.3% | 56.0–57.0% | +0.6 to +3.9 | NOT SUPPORTED | as above |
| **Live SETUP-LIVE** (B16 rules) | BREAKOUT, +$15 before −$13 | live 2026-11-06 → 2026-12-12 | 250 | **51.2%** [45.0, 57.3] | 46.4% | +4.8 | not significant; at the 50.7% break-even | forward-ledger |
| Live SETUP-LIVE | 4H BREAKOUT | as above | 74 | 48.6% [37.6, 59.8] | 46.4% | +2.2 | INSUFFICIENT | forward-ledger |

**The live breakout record (51.2% of 250, 2026-11-06 → 2026-12-12) is the largest independent sample in this family.**
- Its 95% interval includes the 46.4% random rate.
- Its point estimate is at the cost break-even.
- The same rules gave 46.1% of 6,729 historically. The live figure is therefore consistent with noise around no edge.

### Breakout classes (directive §3: seven classes)

- **Strong / weak / false / liquidity-driven / immediate rejection / controlled pullback / continuation:** never coded as a seven-class scheme.
- **Parts that were measured:**
  - failed breakout, a close back inside within 3 bars (B2 FAILED_BO; B34 N, out-of-sample lift −0.9 to +0.3);
  - breakout then retest (B34 E);
  - continuation without pullback (B34 B / K);
  - breakouts after confirmation (B17, B19, B21).
- None beat random out-of-sample.

**Breakout-strength measures:**
- ATR-normalised displacement: B34 D / J require a body ≥ 1 × ATR or a range ≥ 1.5 × ATR.
- Closing position and candle body: B20, last body / ATR; the top bin was 50.5% of 291, +4.4 points, Holm p 1.00.
- Closes beyond the level: B19 (a $15 / $20 close beyond).
- Higher-timeframe alignment: B17, B34 M.
- Volume participation, time spent beyond the level, spread behaviour: **not measured**. No volume, and only modelled spreads (doc 2, doc 10).

## B. Liquidity sweeps

### The decisive independent test: QPEE-SW1 on 2010–2019 data never read

**Setup.**
- **Data:** HistData ticks; development 2010–2015, validation 2016–2017, sealed 2018–2019.
- **Event:** a 15-minute bar wicks through an intact major level and closes back inside.
- **Levels:** previous day / week high-low, Asia / London highs-lows, equal highs / lows.
- **Entry delay:** 60 seconds.
- **Costs:** today's FundedNext costs.
- **Control:** matched random entries.
- **Sources:** `docs/qpee/SWEEP_STUDY_RESULTS.md`, `research/results/qpee_sw1_*.json`.

**Development, 3,609 sweeps, primary cell:**

| Entry | Meaning (directive §4) | Trades | Target first | Random | Lift [95%] | Net R per trade [95%] |
|---|---|---|---|---|---|---|
| R1 | sweep → immediate reversal | 3,499 | 28.6% | 27.8% | +0.9 [−0.8, +2.5] | −0.115 [−0.167, −0.063] |
| R2 | limit at the swept level (reclaim retest) | 2,444 | 21.9% | 24.7% | −3.1 [−5.0, −1.2] | −0.279 [−0.348, −0.210] |
| R3 | sweep → displacement beyond the bar's other end | 1,574 | 37.1% | 36.5% | +0.9 [−1.7, +3.5] | −0.116 [−0.179, −0.053] |
| C1 | sweep → sustained acceptance (close back beyond the level) | 1,619 | 35.2% | 37.3% | −2.1 [−4.8, +0.6] | −0.147 [−0.211, −0.075] |

Targets in this table are +15 s before a structural stop, where s = price / 3600.

**Validation, 2016–2017.** All 8 frozen candidates FAIL. Best: R1 with the F4-top filter, +4.6 points, Holm p 0.218, net R −0.040 [−0.182, +0.103]. **The sealed 2018–2019 years were never opened.**

**Live sweep record** (SETUP-LIVE, B16 rules, +$15 before −$13): **40.0% of 125** [31.8, 48.8] against 46.4% random. Below random.

**Other sweep tests:**

| Study | Result |
|---|---|
| B16 SWEEP | 46.6% of 5,918 vs 46.2% |
| B34 A (sweep reversal), out-of-sample | lift −0.8 to +1.8 |
| B34 F (sweep with structure, i.e. continuation), out-of-sample | lift −2.7 to +4.3 |
| B36 Bot 2 (liquidity) | AUC 0.492–0.507 |
| B37 Method E (stop entry after a sweep) | −0.174 / −0.133 R per trade, REJECTED |
| B9-GRAB-FWD live (+$13 before −$13) | 21 of 40, 52.5% [37.5, 67.1], against a 51.0% break-even |

### Directive §4 classes A–D

| Class | Closest measured rule | Result |
|---|---|---|
| A. Sweep → reversal | SW1 R1 / R3; B34 A; B16 SWEEP; live SWEEP | at or below random |
| B. Sweep → continuation | SW1 C1; B34 F | at or below random |
| C. Breach without meaningful rejection | SW1 counts a close beyond as "broken" (no event); B16 BREAKOUT | at random |
| D. Failed liquidity event | SW1 R3 never triggered (missed 55%); B34 N | not distinguishable |

### No-retest probability (directive §4: 15 min, 30 min, 1 h, 4 h, one session)

~~NOT MEASURED in any study.~~ *(superseded 12 Dec)* **Measured by QPEE-NR1** (validation 2016–2017, 1,381 breakouts of PDH/PDL, PWH/PWL, Asia, London and current-day levels):

| Horizon | No retest | Random line at the same distance | Difference, points [95%] |
|---|---|---|---|
| 15 min | 47.4% | 52.4% | −5.2 [−7.6, −2.9] |
| 30 min | 37.7% | 42.7% | −4.9 [−7.4, −2.4] |
| 60 min | 28.7% | 33.5% | −4.5 [−6.9, −2.0] |
| 4 h | 16.8% | 20.0% | −3.0 [−5.0, −0.8] |
| rest of session | 20.3% | 25.1% | −4.7 [−7.0, −2.3] |

**Development 2010–2015** (4,318 breakouts) shows the same: −7.2 points at 15 min, −2.9 to −7.2 at every horizon.

**What it means.** A broken level is retested **more** often than a random line at the same distance. Half the retests come within 8 minutes. No level type and no breakout-bar tercile (distance / ATR, body share) turns this around.

**Caveat.** The control is matched on the 1-hour ATR regime, not on the breakout bar's own range.

**Institutional stop locations:** never claimed. The only order data used is COMEX aggressor flow (doc 2).

## Update 12 Dec 2026: breakouts and sweeps measured after this package

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

**Main levels and swings on never-read years** (QPEE-LB1 test, 2018–2019, 516 trading days; +15 s, against matched random):

| Entry | Trades | Target first | Random | Lift [95%] | Net R / trade [95%] |
|---|---|---|---|---|---|
| Sweep of PD/PW/PM level, enter at once | 229 | 24.0% | 27.5% | −2.2 [−8.2, +4.0] | −0.198 [−0.392, +0.002] |
| Same, after H2's confirmation bar | 103 | 34.0% | 34.3% | +1.9 [−9.1, +13.0] | −0.054 [−0.327, +0.232] |
| Breakout of PD/PW/PM level, enter at once | 253 | 43.1% | 50.6% | **−9.1 [−16.8, −1.6]** | −0.106 [−0.226, +0.021] |
| Same, with H2's 1-hour trend rule | 160 | 40.6% | 53.9% | **−15.6 [−25.6, −5.6]** | −0.155 [−0.310, −0.005] |
| Sweep of the latest 1-hour swing | 185 | 26.5% | 26.7% | +0.1 [−6.9, +7.0] | −0.104 [−0.322, +0.118] |
| Breakout of the latest 1-hour swing | 213 | 43.7% | 44.3% | −1.3 [−9.5, +7.2] | −0.099 [−0.234, +0.038] |

**Current-day high / low** (QPEE-NR1 validation, structural stop):
- sweep reversal 25.5% vs 24.9% (927), net −0.169 R;
- sweep continuation 29.7% vs 32.0% (461);
- CDH / CDL breakouts 51.2% / 48.8% vs 47.3% / 44.1%. Not significant, and at random in development.

**Previous-week-high breakouts** are the one lead: 54.5% of 77 and 66.7% of 27 in QPEE-NR1, then 60.7% of 28 vs 50.3% in the LB1 test.
- They stay **PROMISING BUT UNVALIDATED**: the test had fewer than 30 trades, so it is INSUFFICIENT.
- They occur about 15 times a year.

## Verdict

- **Breakouts: NO VALIDATED EDGE.** The live breakout record is consistent with noise around no edge, at cost break-even.
- **Liquidity sweeps: NO VALIDATED EDGE.** This includes the 2010–2019 test on data never read.
- ~~No-retest probability and the seven breakout classes: INSUFFICIENT DATA.~~ *(superseded 12 Dec)*
- **No-retest probability: measured** (QPEE-NR1). Broken levels are retested more often than random lines. Entries that wait for no retest: **NO VALIDATED EDGE** (all 8 FAIL in validation).
- **Breakouts and sweeps of PDH/PDL, PWH/PWL, PMH/PML, 1-hour swings and current-day levels, with or without H2's confirmation bar and trend rule: NO VALIDATED EDGE** (QPEE-NR1; QPEE-LB1 on never-read 2018–2019: 22 FAIL, 3 INSUFFICIENT).
- **The seven breakout classes: INSUFFICIENT DATA.** They were not measured as classes; that needs a proposal and approval.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
