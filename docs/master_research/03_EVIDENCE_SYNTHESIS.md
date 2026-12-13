# Step 3: evidence synthesis — strategies, the random baseline, statistical reliability, mathematical methods (2026-12-09)

Master research prompt, deliverables 6, 7, 8 and 9.

**How this was built.**
- Every number comes from a committed result file or report, cited by study. No new experiment was run.
- **Fixed geometry, so results are comparable:** TP-first means the target is reached **before** the stop, among decided trades.
- "Matched random" means entries at random times in the same session, direction and volatility tercile.
- Costs are the modelled broker costs of each study.

## 1. Verified findings

### 1.1 Strategy performance comparison (deliverable 7)

| Study | What was tested | Sample | Best measured result vs its control | Net after costs | Verdict | Source |
|---|---|---|---|---|---|---|
| B1 | momentum, Donchian, session breakouts, volatility conditioning, mean reversion | 100 trials | — | 0 of 100 positive | REJECT | `B1_DEVELOPMENT_RESULTS.md` |
| B2 / B2b / B2c | nine SMC setups: FVG, order block, BOS, CHoCH, liquidity sweep … | 54 + 18 + 18 trials | best: 1h FVG retest 52.6% vs 52.1% break-even (+$20 / −$20) | 0 of 54 positive at −$10 | REJECT | catalogue |
| B3 | trend alignment + confirmation + SMC sequences | 210 trials | 57.1% / 48.6% / 43.5% at +$10 / 15 / 20 on small samples | — | REJECT | catalogue |
| B4 | round numbers, session-open momentum, limit entries | 48 trials | round numbers: development 47.6% vs 43.3% break-even, then **validation 41.5% vs 40.3% random** | −$22 / trade | FAIL on validation | `ENTRY_PRICE_RESEARCH.md` |
| B5 | real COMEX order flow (74.5M trades) | 18 trials | AUC 0.50 | all lose | REJECT | `B5_DEVELOPMENT_RESULTS.md` |
| B7 / B8 | macro factors; US news (CPI, payrolls, FOMC) | 54 trials | best 54.7% (n 150); fade payrolls 65.7% (n 35); neither significant | — | REJECT (Reality Check p 0.999 / 0.822) | catalogue |
| B13 | overnight / day effects, intraday momentum, 31-feature model | — | 45.7–48.0% vs 46.0–46.4%; AUC 0.51 | — | FAIL | `B13_RESULTS.md` |
| B16 / B17 | level sweeps and breakouts; + four confirmations | 5,918 / 6,729; 184 | B17: 51.6% of 184 vs 46.3% (p 0.072) | — | FAIL | catalogue |
| B19 | trigger, then a 15m close $15 / $20 beyond it | 125 dev trades | development +$2.32 / oz, **validation −$3.04 / oz** | negative OOS | FAIL | `B19_RESULTS.md` |
| B20 | candle-run continuation | 1,364 | 44.6% vs 46.2%; AUC 0.49 | — | FAIL | `B20_RESULTS.md` |
| B21 | liquidity alerts + confirmation | 8 units | 43.4–49.6% vs 46.2% | — | FAIL (8 of 8) | `B21_RESULTS.md` |
| B22 / B23 | every confirmation family in calibrated ML; its frozen tail | 55 features | AUC 0.47–0.51; tail **52.8% of 394 on validation, 95% 30–76%** | — | FAIL | `B22_RESULTS.md` |
| B25 | **entry timing** after a $15 close: delays 0–60 min, retest limit, stop order | all alert types | close 46.4%, +15 min 47.5%, +30 min 48.9%, retest 45.2%, stop order 39.9% vs 46.3% | — | no timing beats the close | `B25_RESULTS.md` |
| B30 | **waiting** for a $10 / $15 / $20 favourable move before entry | engine + random | Holm p 0.81 / 0.81 / 0.52; every OOS interval contains 0 | negative on random entries | none supported | `B30_RESULTS.md` |
| B31 | liquidity modules A–E (sweep reversal, grab continuation, breakout-retest, VWAP reversion, session expansion) | 48 OOS trades combined | 43.8% vs 41.0% | −0.01 R (−0.32, +0.31) | NOT SUPPORTED | `B31_RESULTS.md` |
| B32 | **precision entry identification**, 36 primaries; 60–90% precision levels | ~10,000 fills per period | target-first within ±3 points of matched random; model AUC 0.488–0.508 | −0.006 to −0.647 R | 0 supported; 60–90% **unreachable even on development** | `B32_RESULTS.md` |
| B33 | +$10 before the stop, structure and fixed stops | 77,000+ per stop | random entries = S / (S + T) within ~1 point | negative at every stop | 0 supported | `B33_RESULTS.md` |
| B34 | mechanisms A–O × 5 timeframes, + HTF trend / news filters; LR, GBM, RF with calibration | 296 units, 9 models | best K_30m +4.1 points, Holm p 0.073, net R CI −0.050 to +0.040; Brier skill −0.0045 to −0.0002 | negative | 0 supported | `B34_RESULTS.md` |
| B35 | 11 techniques: Bayesian, competing risks, HMM, CUSUM, entropy, volatility clustering, session × structure, EUR / USD, sweep, 24h trend, combined | 78,148 rows | Brier skill −0.0009 to +0.0007; AUC 0.487–0.523 | −0.043 to −0.098 R OOS | all NO DEMONSTRATED EDGE | `B35_RESULTS.md` |
| B36 | multi-bot ensemble with veto; 10 entry methods on modelled bid / ask | 78,148 rows | no bot predictive; the ensemble's p = the base rate (selected nothing); every entry method below 0 R per signal | negative | NO DEMONSTRATED EDGE | `docs/multibot/b36/` |
| B37 | Method E (stop-entry after a sweep) | 2,271 OOS trades | its gain over market entry is **abstention** (102% / 107%); worse prices; selection below random | −0.174 / −0.133 R per trade; negative even with zero costs | **REJECTED** | `docs/multibot/b37/REPORT.md` |
| Forward | engine H4 ledgers (15 Nov key, closed at 2–3 Dec) | 5m 471; 1h 42 | — | 5m −0.143 R [−0.215, −0.069]; 1h −0.288 R [−0.490, −0.078] | negative | step 1 §2 |
| Forward | current key (since 3 Dec) | 5m H4 142 | — | −0.175 R [−0.314, −0.027] | too early | step 1 §2 |
| Forward | B9-GRAB-FWD; B15e-ENGINE-FWD | 33 decided; 0 | B9: 18 TP / 15 SL; Wilson at 30 [36.1%, 69.8%] | — | not proven; no trades | step 1 §2 |

### 1.2 The matched-random baseline (deliverable 8)

**The no-edge race holds.** For random entries the chance that the target T comes before the stop S is S / (S + T). It holds within about 1 point at every geometry with S up to $20, and in every period. Hourly random entries, both directions, $13 stop, 2020–2026 (`research/results/base_rates_2026-12-03.json`):

| Target | Geometric S / (S + T) | Measured (pooled) | Decided entries | Wilson 95% |
|---|---|---|---|---|
| +$10 | 56.52% | 56.18% | 77,486 | [55.83, 56.52] |
| +$13 | 50.00% | 49.89% | 76,862 | [49.54, 50.24] |
| **+$15** | **46.43%** | **46.35%** | 76,256 | [46.00, 46.70] |
| **+$20** | **39.39%** | **39.15%** | 74,344 | [38.80, 39.50] |

**What a profitable rule must beat** at the $13 stop. Break-even with modelled broker costs, from the B36 target test (validation and OOS):

| Target | No-edge rate | Break-even after cost | Lift above random needed |
|---|---|---|---|
| +$10 | 56.5% | 61.3% | **+4.8 points** |
| +$15 | 46.4% | 50.7% | **+4.2 points** |
| +$20 | 39.4% | 43.2% | **+3.8 points** |

**The 90% question** (B33 Part A):
- **What gets you to 90%.** The rate among decided trades reaches 90% only with the stop about nine times the target. For +$10 that means a $90 stop; for +$15, about $135.
- **What it costs.** At $90, 7–25% of trades do not resolve within 24 h, and the net result is −$2.17 per oz (recent period).
- **Verdict.** 90% target-before-stop at a reasonable risk has **never been observed** in any period, on any rule, in any study. B32 found every level from 60% to 90% unreachable even on development data.

### 1.3 Statistical reliability (deliverable 9)

| Issue | Measured | Consequence |
|---|---|---|
| **Multiplicity** | 1,992 trial-log lines across 40 registrations and phases (`research/trials.jsonl`) | If each line were an independent test at α 0.05, about 100 nominal "significant" results would be expected by chance alone. The near misses fit that: B17 p 0.072, K_30m Holm 0.073, B4 on development, the B23 tail, the K-rule in OOS only. |
| **Contaminated history** | Development (2020-03 → 2023-01) fitted many times; validation (→ 2024-07) and OOS (→ 2026-12-02) read by 22+ registrations | Historical data can **reject**; it can no longer **validate**. |
| **Dependence** | Intraclass correlation of outcomes within a trading day 0.177, within a week 0.051 (B36, development) | Trade-level bootstraps are too narrow (audit GA-09). B35–B37 cluster by day. |
| **Power for a forward verdict** | n_eff 1,207 for a +4-point lift (≈ 708 trading days at 4 trades a day); n_eff 457 for +6.5 points (≈ 268 days) (B36 registration) | **A forward test of a lift near the break-even gap needs one to three years.** No historical result supports a lift that large. |
| **Forward record** | B15e: 0 trades since 3 Dec; B9: 33 decided | No forward verdict is near. |

**Result.** Every test is consistent with a market whose direction at the 5-minute to 4-hour scale and a $10–$20 distance is not predictable from the inputs tested. Nothing has survived multiplicity correction and out-of-sample testing together.

### 1.4 Mathematical methods assessment (deliverable 6)

| Method (prompt Part 3C) | Tested where | Measured | Status |
|---|---|---|---|
| Bayesian probability updating | B35 T1 (sequential Beta-binomial cells) | OOS Brier skill +0.0004 [−0.0008, +0.0017]; selected 56.7% vs 56.6% | **tested: no edge** |
| Market-regime classification | B22 (HMM), B35 T3 (HMM) | OOS Brier skill +0.0007 [+0.0001, +0.0012] (0.07% of the score); selected entries below random, −0.052 R | **tested: no usable edge** |
| Change-point detection | B22, B35 T4 (CUSUM) | Brier skill −0.0003; −0.081 R | **tested: no edge** |
| Information theory / entropy | B35 T5 (permutation entropy) | Brier skill +0.0002; −0.064 R | **tested: no edge** |
| Conditional probability | B13 cells, B20 bins, B35 T7 (session × structure) | every bin within ±2.2 points of random (B20); T7 −0.098 R | **tested: no edge** |
| Statistical dependence (cross-asset) | B7 (macro), B35 T8 (EUR / USD) | Reality Check p 0.999; T8 lift [−0.2, +1.4] | **tested: no edge** |
| Stochastic process model | B33 Part A, BASE-RATES | the driftless race S / (S + T) fits within ~1 point | **verified as the null model** |
| Volatility clustering | B35 T6 | Brier skill −0.0001; it predicts the **size** of moves (time to target), not their direction | **tested: no directional edge** |
| Autocorrelation / momentum persistence | B1, B13, B20, B35 T10 (24h trend), B34 K | T10 OOS 57.7% vs 56.5% (lift CI [−0.3, +2.7]); K-rule OOS only (B36) | **tested: weak and inconsistent** |
| Mean reversion | B1, B31 D (VWAP) | 23 OOS trades, +0.07 R (−0.36, +0.52) | **under-sampled** |
| Order flow | B5 (COMEX, 74.5M trades) | a reversal worth about a fifth of the cost | **tested: below cost** |
| Optimal stopping / entry timing | theory: the optional-stopping theorem (in a martingale, no stopping rule on past prices changes the expected value); B25, B30 measured | no delay, retest or wait beats the close | **consistent with theory: no edge** |
| Extreme-value analysis | not tested | — | **untested** (EVT models the size of tail moves, not their direction) |
| Point processes (e.g. Hawkes on tick arrivals) | not tested | — | **untested: needs tick data** (gap G4) |

## 2. Hypotheses (not supported by evidence; listed so they are not mistaken for findings)

- **HS-1.** A tick-level microstructure signal (point process, sweep-reversal at seconds) carries direction that 5-minute bars hide. **Untested; needs ticks.**
- **HS-2.** Real broker costs by session are lower in some windows than modelled, enough to narrow the +4 point gap. **Untested; needs R-A exports.**
- **HS-3.** The trend family (T10, K-rule) has a small real edge (+1 to +4 points) masked by noise. Historical evidence is inconsistent across periods. Detecting it forward needs one to three years.

## 3. Limitations

- **Vendor prices.** All price history is Twelve Data mid. Bid / ask, intrabar order and slippage are modelled (step 2).
- **Read data.** Every historical period has been read; results can only reject.
- **Scope.** Studies tested 5-minute to 4-hour decisions with a 24-hour horizon. Daily-horizon trend-following (the published time-series momentum literature) was not tested against the $15–$20 intraday objective, because the horizons differ.
- **Calendar.** The release calendar used a proxy (B36).

## 4. Pending experiments

None is proposed here. The research plans and their approval gates are in step 4 (`04_ENTRY_RESEARCH_PROPOSAL_AND_PRIORITIES.md`).
