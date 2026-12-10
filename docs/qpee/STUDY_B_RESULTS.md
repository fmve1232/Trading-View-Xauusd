# QPEE Study B — why the existing Quantum entries have not shown positive expectancy (results, 2026-12-10)

Registration `research/registrations/QPEE-B.json`, amendment `QPEE-B-A1.json`.
- **DESCRIPTIVE.** Nothing here is a rule, a candidate or a validation. History to 2026-12-02 was read by earlier studies; the forward record is real-time but short.
- **Four separate measurements:** direction, target-first at the own stop, timing and entry price, and trading frequency. None is presented as evidence of another (operator requirement 5).

## Reproducibility

| Item | Value |
|---|---|
| Result file (reported) | `research/results/qpee_b_2026-12-10_r2.json` (run 2, after amendment A1) |
| Run 1 (kept) | `research/results/qpee_b_2026-12-10.json` |
| Inputs | research-data `48fd0f87`, market-data `8f41707c`, forward-ledger `74142680`, pinned 2026-12-10 21:09:13 UTC |
| Bars | 475,291 five-minute bars, data hash `c517c88b204afb5d`, last bar 2026-12-10 21:00 UTC |
| Code | `qpee_b.py` sha256 `55a21b83…` (run 2); `b36.py` `e8457742…` and `b32.py` `1a6a8451…` unchanged |
| Run 1 vs run 2 | identical except the two fixed parts: per-key blocks (now the eight full engine keys) and the reproduction check. Every all-keys block and the confirm-panel block are byte-identical. |
| Tests | `tests/test_qpee_b.py` (5), `test_qpee_a.py` (6), `test_qpee_formulas.py` (31), `test_integrity.py`; `protected_check.py` PASS |

**Amendment A1 (bugs found in review after run 1).**
- Per-key grouping used the first 16 characters of the freeze key, which merged eight engine keys into four.
- The reproduction check compared the ledger's three-part key for equality with the report's two-part key, so it matched no trades.
- Both were fixed, the study was re-run in full, and both runs are kept. No definition changed.

## 0. Reproduction first

| Earlier result | Recorded | Re-computed here | Verdict |
|---|---|---|---|
| H4 forward diagnosis (`docs/final_audit/H4_FORWARD_DIAGNOSIS.md`, key `1f88aad3…`, closed by 26 Nov 13:53): mean gross R | 5m −0.037 · 15m −0.007 · 1h −0.270 | 5m −0.0371 (n 413) · 15m −0.0071 (n 149) · 1h −0.2698 (n 38) | **REPRODUCED** |
| research/03 root cause: 15m playbook on market-data `0bb2c8a96` with engine web.7 (its own tool at commit `c21c3f0e`) | 986 trades, 35.1% wins, gross −0.035 R, cost 0.072 R, net −0.108 R; direction 48.8–50.0% | 986, 35.1%, −0.0352, 0.0724, −0.1077 [−0.159, −0.054]; direction 48.8 / 49.1 / 49.4 / 50.0% at 4 / 1 / 16 / 48 bars | **REPRODUCED** |

## 1. Samples

| Population | n | Trading days | Note |
|---|---|---|---|
| P1 H4 5m | 2,013 | 44 | 285 after 2026-12-02 (fresh) |
| P1 H4 15m | 664 | 44 | 105 fresh |
| P1 H4 30m | 218 | 27 | 66 fresh |
| P1 H4 1h | 172 | 44 | 24 fresh |
| P1 H4 4h | 48 | 30 | **below 30 decided in several cells**; 4 fresh |
| Excluded (no 5-minute bar within 5 minutes of the fill) | 26 | — | — |
| P2 confirm panel | 604 setups: CONFIRMED 166, INVALIDATED 374, EXPIRED 64 | 39 | 26 backfilled rows; 5 excluded (no bar) |
| P3 B9-GRAB-FWD; B15e-ENGINE-FWD | 39; 7 | — | **INSUFFICIENT for inference** |
| Other arms (treatment, challenger, control, H2–H6) | 1–55 per arm and timeframe | — | 0–40% of their trades coincide with an H4 trade (a few cells of 1–3 trades reach 50–100%), so none can serve as a gated-versus-ungated split |

**Clustering.** Intervals come from a day-cluster bootstrap (10,000 resamples). The within-day correlation of the forward outcomes is slightly negative: H4 alternates direction by flipping. The design effect is therefore below 1, and the realised resolution is better than the ±8–9 points estimated in advance. For example, 5m directional accuracy has an effective n of 2,389 and an interval about ±2 points wide.

## 2. Part 1: direction (directional accuracy only)

**Symmetric race.** Does price move +$X before −$X in the called direction, measured from the fill (mid price, zero cost)?

| TF | +$10 | +$15 | +$20 | Matched random (+$15) | Classification (all three X) |
|---|---|---|---|---|---|
| 5m | 48.4% | 49.2% | 49.2% | 50.6% | no directional information demonstrated |
| 15m | 47.1% | 49.0% | 48.6% | 51.7% | no directional information demonstrated |
| 30m | 50.5% | 54.1% | 49.1% | 51.5% | no directional information demonstrated |
| 1h | 44.8% | 48.3% | 45.9% | 49.0% | no directional information demonstrated |
| 4h | 50.0% | 47.9% | 45.8% | 51.2% | no directional information demonstrated |

- **Intervals.** 5m +$15 against 50%: [−2.8, +1.2] points; against matched random: [−3.9, +0.5]. On 15m, +$10 against matched random is [−6.9, −0.8], but Holm-adjusted p = 0.061.
- **Holm results.** No test in the five families survives Holm (smallest adjusted p 0.061).
- **Direction at fixed horizons** (5m): 49.6%, 48.3%, 49.4% and 50.3% at 15 min, 1 h, 4 h and 24 h. 15m: 48.5%, 50.5%, 48.8% and 50.4%.
- **Per engine key.** One cell is "direction-informative": 30m key `5e46…:a6f2…`, 59.3% at +$15, n 54 over 8 days. It is one of 19 key-level cells, and the key-level cells carry no Holm protection. It is not evidence.

**Result.** The H4 entries carry **no measurable directional information**. They are neither right nor systematically wrong; they behave like random entries.

## 3. Part 1b: target-first at the trade's own stop (a separate measurement)

| TF | Median own stop | +$15 first (mid) [Wilson] | p₀ = S/(S+T) | Matched random | Difference vs matched [95%] | Net R per trade, executable C2 [95%] |
|---|---|---|---|---|---|---|
| 5m | $7.41 | 33.9% [31.8, 36.0] | 34.8% | 34.8% | [−3.8, +1.2] | −0.102 [−0.171, −0.033] |
| 15m | $13.55 | 47.6% [43.8, 51.4] | 48.4% | 50.0% | [−4.6, +1.4] | −0.053 [−0.113, +0.010] |
| 30m | $22.31 | 60.6% [53.9, 66.8] | 60.3% | 61.1% | [−4.9, +4.9] | −0.014 [−0.077, +0.056] |
| 1h | $31.21 | 62.6% [55.1, 69.5] | 67.0% | 64.6% | [−6.6, +6.0] | −0.118 [−0.193, −0.040] |
| 4h | $61.44 | 87.8% (n 41) | 80.4% | 78.8% | [−3.4, +17.3] | +0.038 [−0.076, +0.140] |

- **The target-first rate follows the stop width, not the entry.** Each timeframe sits at its own geometry's no-edge rate. Wide 1h and 4h stops give high rates for the same reason as random entries do.
- **4h** is 41 decided trades, and its interval includes zero.
- **Holm:** none significant (smallest 0.294).

## 4. Part 2: timing

**How the trades start** (5m / 15m):
- **MAE in the first 60 min:** median $7.07 / $7.43, 90th percentile $19.8 / $20.3.
- **Stop-first:** 58% / 44% of trades fall half a stop before they gain +$5.
- **Order of extremes:** the worst point came before the best in 50.8% / 50.5% of trades, i.e. random.

**Signal deterioration.** The engine flips out of 19.8% of 5m trades within 1 bar, 37% within 3 and 48% within 6. Those trades average −0.42 / −0.36 / −0.30 R gross. The 15m figures are similar.

**Fill against the recorded close.** The next 5-minute open was a median **$0.38 (5m) / $0.23 (15m) better** than the engine's recorded fill (the signal bar's mid close).

**Delay counterfactual** (market entry delayed 5–60 min; net R per signal, C2; Holm over 16 tests per timeframe):

| TF | Re-anchored levels, best delay vs none | Original levels, best delay vs none | Smallest Holm p |
|---|---|---|---|
| 5m | +0.020 R at 60 min [−0.040, +0.081] | +0.058 R at 60 min [+0.007, +0.106], with **1,218 of 2,013 signals missed** | 0.43 |
| 15m | none better (all −0.02 to −0.05 R) | +0.022 R at 30 min [−0.032, +0.078] | 0.42 |
| 30m / 1h / 4h | — | — | 0.06 / 0.59 / 0.36 |

- **No delay improves the entry after multiple-testing correction.**
- The one nominal gain (5m, 60 min, original levels) comes with 61% of signals missed. That is **abstention, not timing**.

**Delayed market orders in Part 3 are significantly worse than immediate entry** (Holm): 5m A5 −0.055 R (p 0.002), A15 −0.093 R (p 0.001); 15m A5 −0.037 (p 0.031), A15 −0.060 (p 0.030).
- Price continues for a few minutes in the signal's direction: the fill is $0.23–0.27 per oz worse after 5–15 min on 5m.
- That short continuation is real but small, and it does not extend into a target-first edge (Part 1b).

## 5. Part 3: entry price on the same signals (+$15, levels anchored, C2)

| TF | Method | Fill rate | Net R per signal | vs market A [95%] (Holm p) | Fill quality on filled (median $/oz) | Price-and-timing term | Abstention term | Selection: filled signals' market R vs matched |
|---|---|---|---|---|---|---|---|---|
| 5m | A market | 100% | −0.110 | — | — | — | — | — |
| 5m | B pullback 2·s | 79.6% | −0.170 | −0.059 [−0.100, −0.021] (0.008) | +$2.19 | +0.129 | −0.188 | −0.270 R |
| 5m | C 0.5 ATR | 20.9% | −0.062 | +0.048 [−0.019, +0.115] (0.66) | +$7.94 | +0.073 | −0.025 | −0.599 R |
| 5m | G 0.5σ√2 | 26.2% | −0.075 | +0.036 [−0.028, +0.097] (0.81) | +$6.58 | +0.093 | −0.057 | −0.541 R |
| 15m | A market | 100% | −0.062 | — | — | — | — | — |
| 15m | B | 80.3% | −0.080 | −0.018 (1.0) | +$2.33 | +0.110 | −0.128 | −0.179 R |
| 15m | C | 40.1% | −0.109 | −0.047 (0.83) | +$8.11 | +0.128 | −0.175 | −0.535 R |
| 15m | G | 43.1% | −0.128 | −0.066 (0.21) | +$7.10 | +0.116 | −0.182 | −0.527 R |

- **What the pullbacks do.** They buy at genuinely better prices on the trades they fill: $2–8 per oz, +0.13 to +0.35 R. But the signals they fill are the ones where price kept going against the trade (selection −0.27 to −0.60 R against matched random), and the signals they miss were the market entry's winners (abstention term negative).
- **Net.** No pullback beats market entry after Holm, and every method's net R per signal is negative. This is the same adverse selection B36 found on modelled data.
- **30m / 1h / 4h:** no method differs from market after Holm (all adjusted p ≥ 0.37).
- **Hindsight diagnostic, not available in real time.** The MAE before the target on winning market entries is in the results file. It shows how much "better price" existed after the fact; no rule can capture it without the adverse selection above.

## 6. Part 4: trading frequency

### 6.1 Confirm panel (B19 rule live, 604 setups, S = $13)

**Registered contrasts (i) and (ii) are not evidence** (amendment A1 note).
- A setup counts as CONFIRMED only after a 15-minute close $15 beyond the trigger, before the −$13 invalidation.
- Its status is therefore decided by later prices. The immediate-entry gap between CONFIRMED and REJECTED (+1.50 R at +$15) and the "confirmation minus immediate" figure (−1.10 R) follow mechanically from that definition. They are shown only to explain the decomposition below.

**The valid comparison: the confirmation strategy against immediate entry, per setup.**

| Target | Confirmation strategy (enter at confirmation, else no trade) | Immediate entry on every setup | Difference [95%] (Holm p) | Price-and-timing term | Abstention term |
|---|---|---|---|---|---|
| +$15 | −0.019 R [−0.074, +0.036] | −0.059 R [−0.165, +0.045] | +0.040 [−0.067, +0.146] (0.97) | **−0.302 R** | **+0.342 R** |
| +$20 | −0.028 R [−0.097, +0.041] | −0.016 R [−0.131, +0.100] | −0.012 [−0.131, +0.107] (0.97) | −0.360 R | +0.349 R |

- **Confirmation does not improve the entry.** Entering after the $15 move costs about 0.30–0.36 R per signal in price.
- It offsets that only by **not trading** the 438 setups that never confirm. Those setups would have lost 0.47–0.48 R each on immediate entry.
- Net: no significant difference. Both strategies are at or below zero.
- **No edge after confirmation either.** Confirmed setups entered at the confirmation reach +$15 first 44.0% of the time, against about 44% for random entries at the same geometry (Study A, executable C2: 43.0%).

### 6.2 Other evidence on frequency

- **Part 3:** every pullback's abstention term is negative. Missing signals cost money there because the missed ones were winners.
- **Part 2:** the only nominal delay gain came with 61% of signals missed.
- **B37 (recorded):** Method E's gain over market entry was 102% / 107% abstention.

## 7. Adverse conditions (descriptive)

**Measure.** The share of stop-before-+$15 trades (own stop) in each stratum, divided by the overall share; 5m figures.
- Overall 66.1% stop-first.
- **COMPRESS regime 1.17 [1.09, 1.25]**, RANGE 1.04, EXPANSION 0.83 [0.75, 0.91], ABNORMAL 0.80 [0.69, 0.91].
- **Volatility:** low tercile 1.09 [1.04, 1.15], high tercile 0.94 [0.90, 0.98].
- **Sessions:** London kill zone 1.15 [1.05, 1.25], New York 1.13 [1.04, 1.24], NY kill zone 0.87, London 0.93.
- 15m is similar (COMPRESS 1.18, RANGE 1.13, low vol 1.15, high vol 0.86).

**Caution: most of this is geometry, not avoidable "bad conditions".**
- H4's stop scales with volatility; the $15 target does not.
- In compression and low volatility the stop is smaller, so the stop comes first more often, exactly as S/(S+T) predicts (Part 1b: every timeframe sits at its own no-edge rate).

**Too few to measure.** News windows (NFP / CPI / FOMC within ±30 min of the fill: fewer than 30 trades) and fills within 30 minutes of a weekly reopening are INSUFFICIENT.

## 8. Loss attribution: realised net R = race R + exit management − cost

FundedNext C2 costs, commission on opening only; "race" = the own stop against +$15. The three parts add up exactly (checked to within 10⁻¹⁵).

| TF | Net R per trade [95%] | Race R (entry quality) | Exit management (flips etc.) | Cost R | Cost as a share of the loss | Net with commission on both sides; C3 stress |
|---|---|---|---|---|---|---|
| 5m | **−0.141** [−0.176, −0.102] | −0.036 [−0.098, +0.026] | +0.003 [−0.049, +0.054] | 0.108 | **76%** | −0.150; −0.232 |
| 15m | **−0.063** [−0.120, −0.003] | −0.022 [−0.082, +0.038] | +0.018 [−0.036, +0.074] | 0.059 | **93%** | −0.068; −0.114 |
| 30m | +0.004 [−0.098, +0.122] | +0.003 | +0.038 | 0.038 | — | +0.001; −0.028 |
| 1h | **−0.147** [−0.251, −0.023] | −0.076 [−0.149, +0.004] | −0.042 [−0.120, +0.046] | 0.029 | 20% | −0.149; −0.169 |
| 4h | +0.064 [−0.127, +0.275] (n 48) | +0.049 | +0.034 | 0.019 | — | +0.063; +0.053 |

**Per engine key** (5m, at least 30 trades): net R between −0.19 and −0.11 for every key; one key at +0.08 has n 39 over 2 days.

Race R intervals include zero in 17 of the 19 key cells. The two exceptions are small, and with no multiplicity correction they are not evidence:
- 5m key `5e46…:60bb…`: +0.20 [+0.13, +0.29], n 62 over 2 trading days;
- 15m current key `744b…`: −0.04 [−0.08, −0.01], n 93 over 5 days.

## 9. Answers

### 9.1 Primary cause

**The entries have no directional information** (§2, all five timeframes, both controls).
- The gross outcome of the race is therefore about zero: −0.04 to +0.05 R, every interval includes zero.
- The **realised loss is then mostly transaction cost**: 76% of the 5m loss and 93% of the 15m loss.
- The small 5m and 15m stops ($7–14) turn fixed costs of about $1 per oz into 0.06–0.11 R per trade.

### 9.2 Secondary causes

- **Signal deterioration and churn:** about 20% of 5m trades are flipped out within one bar, at about −0.4 R gross.
- **1h exits:** −0.042 R, not significant.
- **Wide-spread and rollover hours:** see Study A.

### 9.3 Entry deficiencies that could be improved (cost, not edge)

- Enter **immediately**, not after 5–15 minutes: delayed market orders are significantly worse on 5m and 15m.
- Avoid holding through the broker's rollover and the 20–22 UTC wide-spread window (Study A).
- Avoid stops so small that cost exceeds 0.1 R.

None of these creates an edge; they only reduce the cost drag on a strategy that has none.

### 9.4 What existing data cannot resolve

- Real spread distribution, entry slippage, intrabar order of stop and target, latency and requotes. No ticks, no requested prices, no Journal.
- Whether commission is charged on both sides.
- Funded-stage conditions.
- Behaviour around news (too few events).
- Anything at the tick level.

### 9.5 The ten questions

| # | Question | Answer | Status |
|---|---|---|---|
| 1 | Directionally wrong, or wrong time and price? | Neither systematically: **no directional information** (§2). Changing time (§4) or price (§5) did not create an edge. | ANSWERED |
| 2 | How much of the negative expectancy is cost? | Random entries: all of it (Study A, gross ≈ 0). H4: 76% (5m), 93% (15m), 20% (1h) of the realised loss. | ANSWERED (modelled bid/ask) |
| 3 | Entry improvement needed to break even? | About $1.0–1.9 per oz better than an immediate fill, on average **with no adverse selection**: the full round-trip cost; 0.07–0.14 R at $13 / +$15 (Study A §5). | ANSWERED (modelled) |
| 4 | Does waiting for a pullback improve entry quality? | Better price on fills ($2–8 per oz), but the filled signals are adversely selected and the missed ones were winners. No net improvement; B is worse on 5m. | ANSWERED |
| 5 | Does confirmation pay for its missed opportunities? | No. It gives up 0.30–0.36 R per signal in price and recovers it only by not trading. No significant difference; no edge after confirmation. | ANSWERED |
| 6 | Are adverse conditions a large share of failures? | Stop-first concentrates in compression and low volatility (ratio 1.1–1.2), but this is mostly geometry (volatility-scaled stop, fixed target). News: too few. | PARTLY |
| 7 | Contribution of reduced trading frequency? | In every comparison where trading less looked better (confirmation, delayed entry with original levels, Method E), the gain is abstention, not better entries. | ANSWERED |
| 8 | What can be measured and improved now? | The cost side (§9.3). Direction: nothing in the existing data. | ANSWERED |
| 9 | Essential MT5 data? | Tick export or M1 with spread; Orders with requested prices; the Commission column of closing deals; the Journal; the funded-stage specification. | ANSWERED |
| 10 | A credible zero-cost path to a validated precision-entry engine? | Not from existing data: no tested input carries direction. The zero-cost path is measurement (the MT5 exports, then real costs), and a prospective registered test **only** if a candidate first shows a lift at least as large as the cost gap. None exists. | ANSWERED: no path today |

## 10. The 90% question

- **Best registered cell:** P1 4h, +$15 first at the own stop, **87.8%** (n 41, lower bound 76.9%). Its no-edge rate is 80.4% and matched random 78.8%: a $61 median stop, so the rate comes from geometry.
- 10 cells were scanned.
- **Verdict (fixed wording): "90% is not supported by this data."**
- No timeframe's own-stop rate is distinguishable from its matched random rate.

## 11. Limitations

- **Modelled execution.** Vendor mid prices with bid/ask modelled from 13 readings; only 7 real executions; entry slippage assumed. The cost share in §8 depends on that model; the stress scenario is shown.
- **Short and changing record.** About two months of forward data across eight engine keys; most of it overlaps history B36 / B37 read.
- **Mid-price direction tests.** Part 1 measures direction on mid prices at zero cost, deliberately apart from executable outcomes.
- **Horizon.** The race horizon is 288 bars; G4's 7-day horizon is in the records.
- **Confirm panel.** It runs B19, which failed validation; its contrasts (i) and (ii) are mechanical (§6.1).
- **Size.** 4h and the per-key cells are small.

**Operating decision unchanged: NO VALIDATED EDGE = NO TRADE.**
