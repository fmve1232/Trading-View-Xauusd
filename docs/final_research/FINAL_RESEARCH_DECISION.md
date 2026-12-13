# 10. Final research decision

**Final execution directive of 12 December 2026, deliverable 10.**

## How this package was made

This is a read-only synthesis and audit. No new experiment, strategy test or production change was made: the directive requires separate approval for those (§12).

Inputs:
- every registered study in the repository (B1–B37, QPEE-A, QPEE-B, QPEE-SW1, with amendments A1 and A2);
- the trial log (`research/trials.jsonl`, 2,148 lines);
- the live forward ledgers, read on 12 Dec 2026 at 02:49 UTC (forward-ledger `6a2521f3`; no later commit exists: the market is shut at weekends);
- the execution-data record, including the operator's MT5 exports of 12 Dec (broker clock, spreads, the H2–H6 replay at the broker, full-cost geometry: `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md`, `BROKER_REPLAY_CORRECTIONS_2026-12-12.md`);
- the studies run after this package was first written: QPEE-NR1 (no-retest, pullback bands, current-day levels) and QPEE-LB1 (sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and 1-hour swings).

The change history is at the end of this document.

## 1. Decision

# NO VALIDATED EDGE

**NO VALID SIGNAL = NO TRADE** stands.

**Basis.** No entry method, factor, combination or model has done both of these on data it had not seen:
1. reached the target first more often than matched random entries, after multiple-testing correction;
2. earned positive net expectancy after FundedNext costs.

**90%.** Genuine target-first accuracy of 90% is not supported by any evidence in the project. Without directional information, the hit rate is S / (S + T):
- 90% at +$15 requires a stop of about $135 (QPEE-A: 90.0% geometric);
- at $650 maximum loss that trade breaks even at exactly 90% before costs, and loses after them.
- **At the operator's broker** (12 Dec, every cost line, 7 Sep – 26 Oct 2026), +$10 / −$100 hits 92.9%. Under the registered sizing that is 0.06 lots: win $60 / loss $601, break-even 91.0%, net +0.009 R [-0.015, +0.033] per trade. The interval includes 0.
- **The operator's $13 stop:** +$10 first 55.7%, net -0.046 R [-0.056, -0.035] per trade.

90% is stop / target arithmetic, not accuracy.

### Status of each component (directive's four categories)

| Component | Status | Evidence (sample, period, source) |
|---|---|---|
| Liquidity sweeps (reversal, continuation, limit, displacement) | **NO VALIDATED EDGE** | QPEE-SW1: 3,609 development + 1,269 validation sweeps, 2010–2017 HistData never read before. All 8 candidates FAIL. Live sweeps 40.0% of 125. QPEE-LB1 (12 Dec): sweeps of PDH/PDL, PWH/PWL, PMH/PML and 1-hour swing highs / lows, with and without H2's confirmation bar and trend rule, on the never-read 2018–2019: 14 FAIL, 2 INSUFFICIENT. |
| Breakouts (day / week / session / swing / 4h / consolidation) | **NO VALIDATED EDGE** | B16 6,729; B17–B21; B34 E / J / L / N out-of-sample; live BREAKOUT 51.2% of 250, interval [45.0, 57.3], against 46.4% random. QPEE-LB1 (12 Dec) on 2018–2019: breakouts of the day / week / month levels −9.1 points vs random [−16.8, −1.6] (−15.6 with H2's trend rule); 1-hour swing breakouts −1.3; all 8 FAIL. |
| Order blocks / FVG | **NO VALIDATED EDGE** | B2 / B2b / B2c, 663–3,444 per cell, z −1.55 to −0.16; Reality Check p 0.996 |
| Volume (COMEX order flow) | **NO VALIDATED EDGE** | B5: 74.5M trades, AUC 0.50 on 110,858 decisions |
| Volume around breakouts and pullbacks (spot) | **INSUFFICIENT DATA** | no free intraday volume source (doc 2) |
| Pullback entries (fixed / volatility depth, EMA, swept level) | **NO VALIDATED EDGE** | QPEE-B Part 3; B36 B / C / G; SW1 R2: better price but adversely selected |
| Pullback completion, confirmation, delay | **NO VALIDATED EDGE** | B25, B30, B34 §5, QPEE-B §4 / §6.1: price is lost, and any gain is abstention |
| No-retest entries (enter only if the broken level is not retested for 15 / 30 / 60 min) | **NO VALIDATED EDGE** | QPEE-NR1 (added 12 Dec, after this package): 4,318 development + 1,381 validation breakouts, HistData 2010–2017. All 8 candidates FAIL. Broken levels are retested *more* often than a random line at the same distance (−5.2 points at 15 min, validation). Waiting's per-signal gain is abstention. |
| Retracement-depth bands 10–78.6% (limit at a fixed share of the breakout leg) | **NO VALIDATED EDGE** | QPEE-NR1: all 14 candidates FAIL. Deeper bands get a better price but fill on the adverse trades (−6.4 points at 78.6%, validation). |
| Current-day high / low (sweeps and breakouts) | **NO VALIDATED EDGE** | QPEE-NR1: 2,948 + 956 sweeps; all 4 sweep candidates FAIL. CDH / CDL breakouts at random in development (42.9% vs 42.8%; 44.4% vs 48.5%); validation +4.0 and +2.7 points, both intervals include 0. |
| Previous-week-high breakouts, immediate entry (a subgroup) | **PROMISING BUT UNVALIDATED** | QPEE-NR1 per-level table: 54.5% of 77 vs 42.1% random (development), 66.7% of 27 vs 50.1% (validation); B16 50.9% of 57 vs 46.7% (z 0.63). Picked from 10 groups after development; net R intervals include 0; the previous-week-low mirror fails (36.8% of 19 vs 67.0%); about 14 a year, too few for the registered sealed test. QPEE-LB1 test 2018–2019: 60.7% of 28 vs 50.3% (+10.5 [−12.6, +33.1]), INSUFFICIENT (fewer than 30 decided); confirming a 10-point lift would need about 230 such trades (about 15 years). |
| Breakout seven-class scheme; order-block attributes | **INSUFFICIENT DATA** | never measured (§3) |
| Macro (daily factors, news) | **NO VALIDATED EDGE** | B7: 22 trials, Reality Check p 0.999. B8: 32 trials, p 0.822. B36 Bot 5 AUC 0.504. |
| Payrolls fade (B8 lead) | **INSUFFICIENT DATA** | 65.7% of 35 (2020–23). Proposal B8-C (118 unseen releases) is written but not approved. |
| Intraday macro before 2023 | **INSUFFICIENT DATA** | needs a paid pull (R6) |
| Micro trend continuation (B34 K / B, 30m–4h) | **NO VALIDATED EDGE** | +4 points out-of-sample (2024–26) only. Development −2.7 to +0.3, validation −6.6 to +6.5. Period-dependent. |
| Integrated six-class outcome model | **INSUFFICIENT DATA** (not built) | class rules fixed in doc 6 §B. Binary models on the same inputs: Brier skill about 0. |
| Calibrated probabilities | **NO VALIDATED EDGE** | B22 / B34 / B35 / B36: Brier skill −0.0045 to +0.0007; reliability is flat (doc 9) |
| Entry execution | **Immediate market entry is the least-bad**; no method above 0 R per signal | doc 8 |
| Forward-tested arms H2–H6 replayed at the operator's broker (12 Dec) | **NO VALIDATED EDGE** | 780 trades, 7 Sep – 26 Oct 2026. The TP1 outcome agrees with the website in 98%. +$10 before the stop: H4 5m 33.3% vs 38.3% matched random (same stop), -5.0 points; below random under day-cluster and 3-day-block intervals. H2 / H3 / H5 1–10 trades; H6 none (`BROKER_REPLAY_CORRECTIONS_2026-12-12.md`) |

When this package was written (before QPEE-NR1), nothing in the record qualified as **PROMISING BUT UNVALIDATED** under a strict reading:
- The closest candidates were:
  - the trend-continuation units;
  - the live breakout rate;
  - the payrolls lead.
- Each is either period-dependent, inside its interval of no edge, or n = 35.

**Update 12 Dec 2026 (QPEE-NR1, `docs/qpee/NR1_RESULTS.md`).** One subgroup now meets that label: previous-week-high breakouts with immediate entry, positive in both partitions. It is not an edge: it was selected after development, its net R intervals include 0, its mirror fails, and it is too rare (about 14 a year) for a powered test on the data available. The decision is unchanged.

**Update 12 Dec 2026 (QPEE-LB1, `docs/qpee/LB1_RESULTS.md`).** Sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and 1-hour swing highs / lows (H2's levels, with H2's confirmation bar and trend rule) were tested once on 2018–2019, the last unread years: NO EDGE FOUND ON UNSEEN DATA (22 FAIL, 3 INSUFFICIENT). The previous-week-high lead pointed the same way again (60.7% of 28 vs 50.3%) but stays unvalidated. The decision is unchanged.

## 2. Independent forward evidence

Read-only, as of 2026-12-12 02:49 UTC. Source: the `forward-ledger` branch; `audit/tools/forward_stats.py`.

### Production engine under the current freeze key

Key `744b1af2106fd6b4:fd1bc3030895d77e`, frozen 2026-12-03 21:52 UTC. Each arm uses the engine's own geometry.

| Arm | n | Win % [Wilson 95%] | Mean net R [bootstrap 95%] |
|---|---|---|---|
| 5m H4 | 285 | 30.9 [25.8, 36.5] | **−0.188 [−0.279, −0.091]** |
| 15m H4 | 105 | 35.2 [26.8, 44.7] | −0.089 [−0.226, +0.050] |
| 30m H4 | 68 | 42.6 [31.6, 54.5] | −0.097 [−0.259, +0.065] |
| 1h H4 | 22 | 40.9 [23.3, 61.3] | −0.135 [−0.446, +0.191] |
| 4h H4 | 7 | 71.4 [35.9, 91.8] | +0.143 |

**Per-trade statistics** (added 12 Dec 2026, `broker_replay.py armstats` on the same ledger). $ = R × $650; the drawdown is peak to trough of cumulative R in exit order.

| Arm | Avg win R | Avg loss R | Sum R | Max drawdown R ($) | Mean gross R / modelled cost R |
|---|---|---|---|---|---|
| 5m H4 | +0.777 | -0.618 | -53.45 | 64.80 ($42,120) | -0.083 / 0.105 |
| 15m H4 | +0.706 | -0.522 | -9.35 | 15.99 ($10,393) | -0.031 / 0.058 |
| 30m H4 | +0.555 | -0.583 | -6.63 | 9.72 ($6,320) | -0.061 / 0.036 |
| 1h H4 | +0.617 | -0.656 | -2.97 | 6.34 ($4,121) | -0.109 / 0.026 |
| 4h H4 | +0.266 | -0.166 | +1.00 | 0.26 ($169) | +0.153 / 0.011 |

**Against matched random twins** (same direction, stop / TP1 / TP2 distances, cost; `docs/final_audit/H4_FORWARD_DIAGNOSIS.md`, record 15–26 Nov): no arm on any timeframe differs from its twins after correction. The current key's record has not been twin-tested. Its mean R is negative, or includes 0, on every timeframe with 20 or more trades.

### Research forward records

| Record (started) | Rule | Decided | Target first [95%] | No-information rate | Break-even |
|---|---|---|---|---|---|
| SETUP-LIVE BREAKOUT (2026-11-06) | B16 breakout, +$15 / −$13 | 250 | 51.2% [45.0, 57.3] | 46.4% | ≈ 50.7% |
| SETUP-LIVE 4H BREAKOUT | as above, 4h levels | 74 | 48.6% [37.6, 59.8] | 46.4% | ≈ 50.7% |
| SETUP-LIVE SWEEP | B16 sweep, +$15 / −$13 | 125 | 40.0% [31.8, 48.8] | 46.4% | ≈ 50.7% |
| B9-GRAB-FWD (2026-11-04) | liquidity grab, +$13 / −$13 | 40 | 52.5% [37.5, 67.1] | 50% | 51.0% |
| B15e-ENGINE-FWD (2026-12-03) | engine signal plans | 10 | 40.0% [16.8, 68.7] | — | — |
| CONFIRM-LIVE (2026-11-10) | B19 confirmation | 629 setups: 174 confirmed, 389 invalidated, 66 expired | — | — | — |

**Power.** A forward verdict on a +4-point lift needs about 1,207 effective trades, roughly 708 trading days at 4 trades a day (B36 registration).

## 3. Precise remaining blockers

| # | Blocker | What it blocks | Exactly what is missing | Who / what unblocks it |
|---|---|---|---|---|
| 1 | **Approval for new studies** (directive §12; `CLAUDE.md`) | The directive's unmeasured items:<br>(a) no-retest probability at 15 / 30 / 60 min, 4 h and a session: **done, QPEE-NR1 (NO EDGE)**;<br>(b) pullback retracement bands 10–78.6%: **done, QPEE-NR1 (NO EDGE)**;<br>(b2) sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and swings: **done, QPEE-LB1 (NO EDGE on 2018–2019)**;<br>(c) order-block attributes: age, displacement, mitigation, breaker, interactions, size, penetration, reaction;<br>(d) the seven breakout classes;<br>(e) the six-class outcome model (rules fixed in doc 6 §B);<br>(f) B8-C payrolls confirmation | A registered study per item, with pass rules fixed before the run | The operator's approval. The data exist free and in the cloud:<br>• HistData 2010–2019 in the GitHub Actions cache (re-download about 25 minutes if the cache expires);<br>• **no unread HistData year remains**: 2018–2019 were read once by QPEE-LB1 (12 Dec; corrected from "never read");<br>• Twelve Data 2020–2026, which has been read and can only reject;<br>• the live forward record, which grows with time. |
| 2 | **Spot volume** | Volume confirmation of breakouts, pullbacks and liquidity events (directive §2D) | No free intraday volume for XAUUSD spot: Twelve Data has none, and HistData removes it | The operator's MT5 M1 export with tick volume (R2): received for 28 Aug – 26 Oct 2026 only (12 Dec) and not studied, since a volume study needs approval. Or an approved paid COMEX pull. |
| 3 | **Execution data** | Real spread distribution, entry slippage, news-time spreads, requotes and latency; cost columns marked ASSUMED or MISSING (doc 8 §B) | MT5 desktop exports. Received 12 Dec:<br>• R2 (M1 with spread), 28 Aug – 26 Oct 2026, cut short of its name;<br>• R1 (ticks), 2 Jan 2020 only (4.5 h).<br>Still missing:<br>• R1 for the same months as R2, to settle the spread field;<br>• the rest of R2;<br>• R3 (deals / orders with requested prices), for entry slippage. | The operator (`docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §3 / §5 / §7). **No credentials are needed or accepted.** |
| 4 | **Intraday macro history** | Macro interaction at 5m–4h before 2023 | DXY / US10Y 1-minute history (R6) | Paid; needs approval |
| 5 | **Official release calendar 2010–2026** | B8-C and any news-conditioned rule | BLS / Federal Reserve dates. Blocked from this session; reachable from GitHub runners, which has not been tried. | Part of an approved study (blocker 1) |
| 6 | **Forward time** | Independent validation of any candidate | About 708 trading days for a +4-point lift | Time; a registered forward test |

## 4. What the failures say is missing, and where the entry can still improve

1. **Missing information is not another indicator on 5m–4h price bars.**
   - Over 2,148 recorded trials, every price-derived family scored AUC about 0.50 out of sample: structure, EMAs, VWAP, Bollinger, ATR, momentum, sweeps, order blocks, FVG, breakouts, multi-timeframe, sessions and regimes.
   - More combinations of the same inputs gave no skill (doc 9).
2. **Information classes never tested,** each needing data the project does not hold free:
   - tick-level microstructure (point processes, quote dynamics in seconds);
   - the broker's own tick volume;
   - consensus-based news surprises;
   - intraday macro history.
3. **Where the entry decision can be improved today: cost only.**
   - Immediate entry beats delay. Delay costs 0.037–0.093 R (doc 4).
   - Closing before the 22:00 UTC rollover cuts the modelled cost from $1.20 to $0.69 per oz (QPEE-A).
   - Avoiding the 20–22 UTC wide-spread window helps.
   - These lower the loss of a strategy with no edge. **They do not create an edge**: random entries break even before cost (QPEE-A C0 +0.0005 R).

## 5. Production and frozen evidence

**Verified 12 Dec 2026** (final execution directive). This replaces the earlier three-line note.

**Production code.**
- The default branch (production) is at `fd3ef67a0` (merge of PR #171, 9 Dec), unchanged by this work.
- No commit of the research branch touches a production path: `quantum/` (except `quantum/research/`), `site/`, `relay/`, `fastlane/`, `scheduler/`, `artefacts/`, or the production workflows.
- The research branch lacks six display-only production commits of 9 Dec (PRs #167–#171). Six production files therefore differ in a plain diff. A three-way merge keeps production's versions, because the research branch never changed them.

**Protection checks.**
- `audit/tools/protected_check.py`: **PASS** (freeze_key, pine_count, pine_manifest, pine_prereg, manifest_all).
- The freeze key `744b1af2106fd6b4:fd1bc3030895d77e` is unchanged.

**The live pipeline** (`quantum-site`, GitHub Actions API):
- Since 11 Dec 00:00 UTC: **90 successful runs, 1 failure**. The failure (11 Dec 15:01 UTC) was the live-site smoke test; every later run passed it.
- The **last run** was 12 Dec 02:41 UTC: success, including the step "Smoke test: the live site answers and serves this run's files". The GitHub Pages deployment of `fd3ef67a0` succeeded at 02:49:46 UTC.
- The workflow **skips Saturdays by design** (gold trades Sun 22:00 – Fri 21:00 UTC), so no run has happened since. The next is due after Sunday 22:00 UTC.

**Not verifiable from this session:**
- loading the page itself (this session's network does not allow `fmve1232.github.io`);
- the Cloudflare workers (fast lane, relay, scheduler);
- phone delivery.

**Tests run.**
- `tests/test_broker_replay.py`, `test_execution_costs.py`, `test_integrity.py`, `test_research_b36_b37_frozen.py`, `test_inventory.py`, `test_qpee_lb1.py` and `test_qpee_nr1.py`: **51 passed**.
- `audit/tools/broker_corrections_doc.py --check`: OK.
- The full production suite was not run, because no production file changed.

**Frozen evidence.** The B36 / B37 records are unchanged (their test passed), and every ledger is untouched.

**Features.** None removed, disabled or changed.

## 6. Final action plan

| Status | Item | Where |
|---|---|---|
| **Complete** | Final research decision: **NO VALIDATED EDGE** | this document |
| **Complete** | Broker execution-cost audit. Steps 1, 2 and 5 are done; step 3 is the M1 field only; step 4 covers stop fills only. Measured and assumed inputs are tabled separately. | `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §6–7 (12 Dec tables) |
| **Complete** | Corrected broker replay (C1–C6), random-entry comparison, full-cost expectancy for 36 stop / target pairs, $650 sizing, trade statistics with drawdown, and the reproducibility record (all outputs byte-identical on rerun) | `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md`, `BROKER_DATA_EVALUATION_2026-12-12.md` |
| **Complete** | Data-quality and coverage report | corrections report §6; execution record §7 |
| **Complete** | Strategy and factor evidence summary | §1 above (component table) |
| **Complete** | Production protection and integrity verification | §5 above |
| **Blocked: data** | Whether the M1 spread field is a minimum or a sampled value | operator: R1 ticks for the same months as the M1 file |
| **Blocked: data** | Entry slippage (ASSUMED $0.20) | operator: R3 deals / orders with requested prices |
| **Blocked: data** | Broker coverage after 26 Oct (H6, H4 30m and most of H2 / H3 / H5), and the 20:00–21:59 UTC hour | operator: the rest of the M1 export. The missing hour may be the broker's own schedule. |
| **Requires approval** (separate written proposal; none started) | Any new study: order-block attributes, the seven breakout classes, the six-class outcome model, B8-C payrolls, a volume study on the MT5 tick volume | `CLAUDE.md` governance |
| **Requires approval** | Any production change. None is proposed. | — |
| **Requires approval** | Any paid data (intraday macro history, COMEX volume). Excluded under the zero-expenditure rule. | — |
| **Approved and closed** (operator, 12 Dec 2026: "Approved") | This research phase is **closed** on the decision above: NO VALIDATED EDGE = NO TRADE | `docs/DECISION_LOG.md` |

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Package written (10 documents); decision NO VALIDATED EDGE |
| 2026-12-12 | `d222b3534` | QPEE-NR1 rows: no-retest, pullback bands, current-day levels; the previous-week-high lead PROMISING BUT UNVALIDATED |
| 2026-12-12 | `75ac000ef` | QPEE-LB1 rows: sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and swings, NO EDGE on 2018–2019 |
| 2026-12-12 | `7920fe067` | Broker replay row; the 90% figures at the operator's broker with full costs; per-trade statistics with drawdown; blockers updated ("2018–2019 never read" **corrected**: QPEE-LB1 read them); §5 production verification; §6 action plan; index |
| 2026-12-12 | `e4a802326` | The operator approved closing the research phase ("Approved"); §6 updated. No figure changed. |
| 2026-12-12 | this commit | Directive re-issued. Documents 1–9 of this package were brought up to date with the evidence obtained after it (QPEE-NR1, QPEE-LB1, the broker exports), with superseded statements marked. No new experiment. The decision is unchanged. |

## Index of the package

1. `INTEGRATED_MARKET_ANALYSIS.md`
2. `ORDER_BLOCK_AND_VOLUME_RESEARCH.md`
3. `BREAKOUT_LIQUIDITY_CLASSIFICATION.md`
4. `PULLBACK_COMPLETION_RESEARCH.md`
5. `MACRO_MICRO_INTERACTION_ANALYSIS.md`
6. `MARKET_OUTCOME_PROBABILITY_MODEL.md`
7. `FALSE_VS_GENUINE_MOVEMENT.md`
8. `OPTIMAL_ENTRY_POINT_SPECIFICATION.md`
9. `FEATURE_ABLATION_AND_CALIBRATION.md`
10. `FINAL_RESEARCH_DECISION.md` (this document)

**Execution and broker evidence** (12 Dec):
- `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` (execution-cost audit, §6–7);
- `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md`;
- `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md`.

**Studies after the package:** `docs/qpee/NR1_RESULTS.md`, `docs/qpee/LB1_RESULTS.md`.

**90% IS THE RESEARCH AMBITION. EVIDENCE IS THE ACCEPTANCE CRITERION. NO VALIDATED EDGE = NO TRADE.**
