# 5. Macro and micro factors, alone and together

Read-only synthesis, 12 December 2026. Sources are named per row.

**Terms used below.**
- **Lift** = target-first rate minus the matched random rate, in percentage points.
- **Out-of-sample** = data the method had not been built or tuned on.
- **R** = the $650 risk unit; a full stop-out is about −1 R.

## A. Macro

### B7: the macro factors, measured as yesterday's move predicting today's direction

**How it was run** (`research/B7_B8_DEVELOPMENT_RESULTS.md`):
- Entry at 08:00 UTC on 771 development days; target ±$13.
- Inputs: data published before the entry only.
  - Yahoo DXY, US 10-year yield, VIX, WTI: 2016-11 → 2026-11.
  - FRED 10-year real yield and breakeven inflation: at least 2 business days old.
  - CFTC COT positions, as already released.

| Rule (gold direction from yesterday's move) | n | Target first ±$13 | Random | z | $ per trade |
|---|---|---|---|---|---|
| Dollar fell → buy (1 day) | 435 | 51.7% | 49.7% | +0.85 | −$16 |
| 10y yield fell → buy | 428 | 49.1% | 49.7% | −0.27 | −$51 |
| Real yield fell → buy (1 day) | 465 | 45.2% | 49.7% | −1.94 | −$102 |
| VIX rose → buy | 385 | 50.6% | 49.7% | +0.37 | −$29 |
| Oil rose → buy (5 days) | 434 | 49.1% | 49.6% | −0.21 | −$50 |
| Breakevens rose → buy (5 days) | 421 | 52.3% | 49.6% | +1.10 | −$9 |
| **Dollar and real yield agree** | 150 | 54.7% | 49.7% | +1.22 | +$21 |
| COT crowded → fade it | 313 | 44.1% | 49.6% | −1.96 | −$115 |
| COT weekly change → follow it | 762 | 52.6% | 49.7% | +1.63 | −$5 |

Across all 22 trials, White's Reality Check p = **0.999**.

**What B7 established:**
- **The relationships are real but simultaneous.** Gold falls when the dollar and real yields rise *at the same time*; yesterday's move is already priced.
- **"A falling dollar means rising gold" did not hold as a prediction.** Dollar fell → buy: 51.7%, z +0.85.
- **The drift is small.** The 08:00–20:00 UTC move in the rule's direction averaged +$4.48 for the best combined rule, against the $13 the trade needs.

### Other macro measurements

| Measurement | Result | Source |
|---|---|---|
| B36 Bot 5 (macro) | AUC 0.504, Brier skill +0.0001 [−0.0002, +0.0004]; selected no trades | `docs/multibot/b36/REPORT_B_C_BOTS.md` |
| B35 T8 (EUR / USD dependence) | lift interval [−0.2, +1.4] | `research/B35_RESULTS.md` |
| B8 news (CPI, payrolls, FOMC 2020-01 → 2023-01, official schedules) | 32 trials, Reality Check p 0.822. Best: fade payrolls after 30 min, 65.7% of 35 (95% range 49–79%). | `research/B7_B8_DEVELOPMENT_RESULTS.md` |
| B34 O (news-proxy exclusion) | +0.10 points mean | `research/B34_RESULTS.md` §4 |

### Not tested (directive §2A)

| Item | Status |
|---|---|
| **Intraday** DXY / US10Y before 2023–24 | Needs a paid Databento pull (R6, `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §3) |
| US 2-year yield | Never included (FRED DGS2 daily is free) |
| Silver, equities (SPX) | Specified for B36 forward only; no development history |
| Global risk sentiment | No source |

## B. Micro

### B34 mechanisms, out-of-sample 2024-07 → 2026-11

**+$10 before −$13** (`research/B34_TABLES.md`, `research/registrations/B34.json`):

| Mechanism | Indicators | Out-of-sample lift range, 5m–4h | Best unit (n, Holm p) | Net R best |
|---|---|---|---|---|
| K trend continuation | EMA20 > 100 > 200, new 20-bar closing high | +1.3 to +4.1 | K_30m +4.1 (n 1,609, Holm 0.07) | −0.004 [−0.050, +0.040] |
| B break of structure (with trend) | swing structure | −2.8 to +5.2 | B_30m +5.2 (n 764, Holm 0.20) | +0.008 [−0.058, +0.073] |
| C change of character | swing structure | −0.9 to +4.9 | C_4h +4.9 (n 99) | −0.013 |
| D market-structure shift | sweep + displacement ≥ 1 ATR | −4.5 to +4.1 | — | — |
| H VWAP-proxy reclaim | running session mean | −1.7 to +0.2 | — | −0.117 to −0.084 |
| I support / resistance reaction | PDH / PDL / PWH / PWL | −1.5 to +3.2 | — | — |
| G20 / G100 / G200 | EMA pullbacks | −2.5 to +5.6 | G100_4h +5.6 (n 133) | +0.039 [−0.116, +0.198] |

### Does the trend-continuation lift hold over time? No

The out-of-sample gain is confined to 2024-07 → 2026-11, the strong gold bull market:

| Unit | Development 2020–23 | Validation 2023–24 | Out-of-sample 2024–26 |
|---|---|---|---|
| K_30m | −0.9 (n 1,414) | −0.1 (n 651) | +4.1 (n 1,609) |
| K_1h | −0.1 (n 889) | +1.9 (n 443) | +4.0 (n 1,072) |
| K_4h | −1.3 (n 387) | +6.5 (n 176) | +3.8 (n 469) |
| B_30m | −2.7 (n 853) | +1.2 (n 389) | +5.2 (n 764) |
| B_1h | −0.1 (n 486) | **−6.6** (n 208) | +4.1 (n 442) |

The gain is period-dependent, consistent with trend-following paying during one strong trend. It is **not** a stable edge. QPEE-A reproduced K_30m from the result file and confirmed this pattern (`docs/qpee/STUDY_A_RESULTS.md` §0).

### Other micro measures

| Measure | Result | Source |
|---|---|---|
| Candle runs, bodies, run size (64,838 decided 15m closes, 2020–22) | every bin within ±2.2 points of random, except body / ATR ≥ 2.5: 50.5% of 291, +4.4, Holm p 1.00 | `research/B20_RESULTS.md` |
| Momentum, Donchian, Bollinger, mean reversion (100 trials) | 0 of 100 positive | `research/B1_DEVELOPMENT_RESULTS.md` |
| Intraday momentum, overnight / day effect | 45.7–48.0% vs 46.0–46.4%; AUC 0.51 | `research/B13_RESULTS.md` |
| Volatility clustering, entropy, HMM, CUSUM (B35) | Brier skill −0.0009 to +0.0007 | `research/B35_RESULTS.md` |

## C. Interactions: macro × micro × timeframe

| Combination | Result | Source |
|---|---|---|
| Full multi-timeframe agreement (B6) | 36.5% at ±$13 against about 50%: **worse than random** | catalogue |
| B17: four confirmations (level, trend 3 of 3, engine bias, London / New York) | 51.6% of 184 vs 46.3%, p 0.072 | catalogue |
| B34 M (1h / 4h / daily trend agreement) added to each mechanism | +0.37 points mean (+0.79 median); 60% of units improved; keeps 34% of trades | `B34_RESULTS.md` §4 |
| B34 M + O (news-proxy exclusion) | +0.54 points mean; keeps 32% | as above |
| B3: sweep → MSS → FVG sequences × trend / confirmation (48 treatments) | mean +0.84 points; noise level | `B3_DEVELOPMENT_RESULTS.md` |
| B22: 55 features (all confirmation families) in 7 calibrated model types | AUC 0.478–0.504; top-5% bucket 43–46% vs 46.3% random | `B22_RESULTS.md` |
| B36: 5 bots (trend, liquidity, structure, volatility / regime, macro) + 4 aggregators | the chosen aggregator gave every bot zero weight; it selected nothing | `docs/multibot/b36/REPORT_I_VALIDATION_ABLATION.md` |

**Contradicting factors and false confidence (directive §7):**
- **Contradiction:** B6 shows that stacking agreeing timeframes *lowered* the hit rate.
- **False confidence:** a simple majority of bullish factors is not a probability. When the factors are combined in calibrated models, the output stays at the base rate (B22, B34, B36). Any score above that is uncalibrated.

## Update 12 Dec 2026: a micro trend rule tested as a filter on never-read data

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

**H2's 1-hour trend rule**: close above EMA200 and EMA20 above EMA100 for a long, mirrored for a short. It was tested as a filter on the same entries, in the QPEE-LB1 test, 2018–2019, +15 s, against matched random:

| Entry | Without the rule | With the rule |
|---|---|---|
| Breakout of PD/PW/PM level | 43.1% vs 50.6% (253), −9.1 [−16.8, −1.6] | 40.6% vs 53.9% (160), **−15.6 [−25.6, −5.6]** |
| Sweep of PD/PW/PM level, at once | 24.0% vs 27.5% (229), −2.2 | 25.0% vs 30.6% (60), −2.9 [−15.7, +10.8] |
| Breakout of the latest 1-hour swing | 43.7% vs 44.3% (213), −1.3 | 47.5% vs 50.8% (99), −4.7 [−17.2, +7.8] |

**The trend rule improved no entry.** On main-level breakouts it made the shortfall against random larger. This agrees with B34 M (+0.37 points, doc 9) and with the period-dependence above.

## Verdict

- **Macro: NO VALIDATED EDGE.** Intraday macro is INSUFFICIENT DATA: no free history before 2023.
- **Micro: NO VALIDATED EDGE.** The trend-continuation family is period-dependent, positive only in 2024–26.
- **Interaction: NO VALIDATED EDGE.** No combination raised out-of-sample skill above zero.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
