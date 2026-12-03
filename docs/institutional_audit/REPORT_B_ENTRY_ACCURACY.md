# Report B — Entry accuracy audit (2 Dec 2026)

## How every number here was measured

All numbers in this report use one outcome definition: **+$10 of price in the alert's direction before the stop**, recorded conservatively. The rules:
- a bar that touches both levels counts as the stop;
- a gap fills at the open;
- costs are modelled.

**Matched random:** the TP-first rate of entries matched on direction, time of day (±60 minutes), volatility tercile and partition, on other days. Each is raced with the same stop and target.

**The geometric rate:** S / (T + S) is the TP-first rate of a market with no direction (a driftless walk). B33 Part A confirmed it on 77,000+ real gold entries per stop. At +$10 / −$13 it is **56.5%**. After modelled costs, break-even needs about **60%**.

## B1. What produces entries today

### Production: phoned to the operator

| Source | Rule | Phone? | Forward record |
|---|---|---|---|
| Engine SIGNAL (`quantum/engine.py`, Master port) | Gate and score model at a closed bar of 15m / 30m / 1h / 4h. Inputs: trend, structure (BOS / CHoCH / MSS), sweeps, OB / FVG, macro votes, analog, volume. Plan: entry at the signal close, SL −$13, TP1 +$13, TP2 / TP3 | Yes, labelled "RECORD — NOT A VALIDATED SIGNAL — NO TRADE" | B15, B15b, B15c (ended), B15d (live since 21:11 UTC today) |
| C1 entry confirmation (B19 rule, `quantum/confirm_entry.py`) | A breakout or sweep setup confirmed by a 15m close $15 beyond the trigger. Entry at that close, SL −$13, T15 / T20 | Yes | `CONFIRM-EVENTS.jsonl` (hash-chained) |
| W7 breakouts and sweeps (`quantum/sweeps.py`, breakout stream) | DETECTED, CONFIRMED, RETEST, MOVE10/15/20 and FAILED events | Yes (information) | `SETUP-LIVE.json` (the B16 shadow of the same setups, never phoned) |

### Research only

| Source | Phone? | Forward record |
|---|---|---|
| B9 grab: liquidity grab, ±$13 | Yes, as a research record | `B9-GRAB-FWD.json` |
| Arms H2 to H6 and Treatment / Control / Challenger (registered forward tests on the site) | No (display) | `holdout/*.json` ledgers (R-based, each arm's own targets) |

## B2. Actual performance of the production sources (live, recorded)

| Source | Decided | Geometry | TP-first [Wilson 95%] | Geometric no-edge rate | Reading |
|---|---|---|---|---|---|
| **Engine signals**, all recorded (B15 + B15b + B15c; three engine keys, pooled descriptively) | 35 | **+$10 / −$13** (re-raced on the store's 5m bars) | **60.0% [43.6, 74.4]** | 56.5% | Consistent with no edge. The interval runs from 13 points below to 18 points above. |
| Same | 35 | +$13 / −$13 (as recorded) | 54.3% [38.2, 69.5] | 50.0% | The re-race equals the ledger's own result: 19 TP / 16 SL |
| **C1 confirmed setups** | 121 | **+$10 / −$13** from the recorded entry | **51.2% [42.4, 60.0]** | 56.5% | Below no-edge. The entry is taken after a $15 move, so it chases. |
| Same | 121 | +$15 / −$13 (recorded T15) | 43.0% [34.5, 51.9] | 46.4% | Below no-edge |
| **B16 shadow of the W7 setups** | 338 | +$15 / −$13 | 47.6% [42.4, 53.0] | 46.4% | No edge |
| B9 grab | 27 | +$13 / −$13 | 48.1% [30.7, 66.0] | 50.0% | No edge |

**Arms' own-target R** (`audit/tools/forward_stats.py`, Amendment F key, which has the largest samples):

| Arm | n | Mean R [bootstrap 95%] |
|---|---|---|
| 5m H4 | 471 | **−0.143 [−0.215, −0.069]** (significantly negative) |
| 15m H4 | 171 | −0.070 [−0.190, +0.050] |
| 30m H4 | 79 | −0.006 [−0.192, +0.197] |
| 1h H4 | 42 | −0.288 [−0.490, −0.078] |
| Treatment / Challenger, each timeframe | ≤ 17 | Too few to read |

Evidence: `evidence/engine_forward_race_2026-12-02.json`, `evidence/c1_forward_race_2026-12-02.json`, `evidence/forward_streams_2026-12-02.json`, `evidence/forward_stats_2026-12-02.txt`.

## B3. The engine's signals over the store history (rebuild, descriptive)

The current engine (web.10) was replayed on the production store from 10 Sep 2026. Every signal was entered at the next 5m open at +$10 / −$13, against matched random entries (`research/B34_TABLES.md` §E):

| Timeframe | Trades | TP-first | Matched random | Difference, points [95%] | Net R [95%] |
|---|---|---|---|---|---|
| 5m | 49 | 42.9% | 69.1% | −26.2 [−50.7, −15.7] | −0.32 [−0.68, −0.12] |
| 15m | 50 | 64.0% | 59.3% | +4.7 [−27.5, +29.2] | +0.06 [−0.49, +0.46] |
| 30m | 33 | 57.6% | 58.6% | −2.3 [−47.8, +28.7] | −0.06 [−0.77, +0.43] |
| 1h | 67 | 43.3% | 58.6% | −16.2 [−32.1, −1.3] | −0.31 [−0.58, −0.06] |
| 4h | 21 | 42.9% | 55.1% | −12.3 [−32.1, +3.6] | −0.34 [−0.67, −0.07] |

**What the rebuild shows**
- The rebuild is in-sample for the current engine, and the engine's key changed three times in this window.
- No timeframe beats random. The 1h signals did significantly worse than random entries in the same windows.

## B4. Mechanisms A–O tested independently and in combination (B34)

Results: `research/B34_RESULTS.md`; every table in `research/B34_TABLES.md`.

Each mechanism's best timeframe out-of-sample is shown: the largest TP-first − random among units with at least 30 decided trades. Values are copied from `research/results/b34_2026-12-02.json`.

| Mechanism | Best unit (out-of-sample) | Decided | TP-first | Matched random | Difference, pts [95%] | p (one-sided) | Holm p | Development difference | Verdict, all timeframes |
|---|---|---|---|---|---|---|---|---|---|
| A liquidity sweep / stop hunt | A_4h | 640 | 57.3% | 55.5% | +1.8 [−2.1, +5.7] | 0.177 | 1.00 | +3.9 | NOT SUPPORTED |
| B break of structure | B_30m | 764 | 61.9% | 56.7% | +5.2 [+1.6, +8.8] | 0.003 | 0.20 | −2.7 | NOT SUPPORTED |
| C change of character | C_4h | 99 | 60.6% | 55.7% | +4.9 [−5.1, +14.6] | 0.150 | 1.00 | +2.0 | NOT SUPPORTED |
| D market structure shift | D_4h | 54 | 59.3% | 55.2% | +4.1 [−9.4, +17.1] | 0.276 | 1.00 | +4.8 | NOT SUPPORTED |
| E breakout then retest | E_30m | 1,791 | 57.5% | 56.1% | +1.4 [−1.0, +3.8] | 0.126 | 1.00 | −2.8 | NOT SUPPORTED |
| F sweep then continuation | F_4h | 181 | 60.8% | 56.5% | +4.3 [−2.7, +11.4] | 0.106 | 1.00 | +2.4 | NOT SUPPORTED |
| G20 EMA20 pullback | G20_30m | 1,327 | 58.6% | 57.0% | +1.6 [−1.1, +4.6] | 0.115 | 1.00 | −2.4 | NOT SUPPORTED |
| G100 EMA100 pullback | G100_4h | 133 | 62.4% | 56.8% | +5.6 [−2.9, +14.4] | 0.097 | 1.00 | +9.2 | NOT SUPPORTED |
| G200 EMA200 pullback | G200_4h | 135 | 58.5% | 56.6% | +1.9 [−6.9, +10.6] | 0.326 | 1.00 | +3.2 | NOT SUPPORTED |
| H VWAP reclaim / rejection (TWAP proxy: spot has no volume) | H_5m | 1,948 | 56.4% | 56.2% | +0.2 [−2.1, +2.5] | 0.432 | 1.00 | +0.7 | NOT SUPPORTED |
| I support / resistance reaction | I_1h | 268 | 58.6% | 55.4% | +3.2 [−2.8, +9.4] | 0.145 | 1.00 | −1.6 | NOT SUPPORTED |
| J contraction → expansion | J_5m | 66 | 65.2% | 54.4% | +10.7 [−1.1, +22.2] | 0.038 | 1.00 | −0.6 | NOT SUPPORTED (15m / 30m / 1h INSUFFICIENT) |
| K trend continuation | K_30m | 1,609 | 60.8% | 56.7% | +4.1 [+1.5, +6.5] | 0.001 | 0.07 | −0.9 | NOT SUPPORTED |
| L session (London break of the Asian range) | L_15m | 393 | 60.3% | 56.4% | +3.9 [−1.1, +8.9] | 0.059 | 1.00 | −3.6 | NOT SUPPORTED |
| N failed breakout / trap | N_4h | 163 | 55.2% | 54.9% | +0.3 [−7.6, +8.2] | 0.466 | 1.00 | +5.8 | NOT SUPPORTED |
| M multi-timeframe confluence (filter on all units) | — | — | — | — | +0.37 pts on average; keeps 34% of trades | — | none < 0.05 | — | NOT SUPPORTED (0 of 65 units) |
| O news exclusion (schedule proxy; filter on all units) | — | — | — | — | +0.10 pts on average; keeps 92% | — | none < 0.05 | — | NOT SUPPORTED (0 of 70) |

**Reading the best rows.** The rows above are the *best* of five timeframes per mechanism, chosen after the fact, so they flatter. The two with confidence intervals above 0 show the pattern of a chance finding, not an edge:
- **B_30m:** its development difference was negative (−2.7 points), and Holm p is 0.20.
- **K_30m:** its development difference was −0.9 points, and Holm p is 0.07.

The seven units with unadjusted p < 0.05 out-of-sample:

| Unit | p |
|---|---|
| B_1h | 0.034 |
| B_30m | 0.003 |
| E_5m | 0.036 |
| J_30m (only 3 trades: degenerate) | 0.000 |
| J_5m | 0.038 |
| K_1h | 0.008 |
| K_30m | 0.001 |

None of them was significant in validation. The three validation-significant units (A_1h, F_5m, G100_30m) were not significant out-of-sample.

**What the mechanism tests show**
- **Out-of-sample, all units pooled:** TP-first 56.79% against matched random 56.21%, over 84,537 decided trades.
- **Signal versus chance:** none of the 74 primary units had a Holm-adjusted p below 0.05. The seven units with unadjusted p below 0.05 out-of-sample are the number expected by chance among 74 tests, and none of them passed validation.
- **Net R:** the 95% lower bound is ≤ 0 for every unit.
- **Combinations:** 222 filtered units, the M and O filters on every mechanism and timeframe. Neither filter adds significant or economic value.
- **Learned combinations:** three model families found none (Report C).

## B5. Weaknesses (ranked; the gap IDs are in Report E)

1. **No entry source shows an edge over matched random at +$10 / −$13**, live or historical (G-01). The engine's live 60.0% is inside the no-edge band. It is also at the cost break-even, about 60%, so the expectation is negative after costs.
2. **The alert arrives after the move has started** (G-02).
   - Engine OPEN alerts reached ntfy a median 6.6 minutes after the bar close.
   - By then a median $3.69 of the move had already happened (n = 11).
   - An entry at the alert's price is usually not available.
   - C1 enters only after a $15 move. Its +$10 rate (51.2%) is below no-edge.
3. **The $650 loss cap is not a hard cap** (G-03). Gaps through the stop have produced historical losses of $2,922–6,061 on $650 plans.
4. **Costs are mostly assumed** (G-04). The flat $0.30 spread is below the measured $0.45–0.80, which moves break-even further away.
5. **Confluence does not compound** (B34 §4–5). More filters remove trades without raising TP-first. 15m confirmation of 5m entries spends the information during the wait: +0.5 points, against +0.7 for unconfirmed entries.
6. **A fixed $13 stop sets the probability by geometry.** A tighter stop lowers TP-first; a wider one raises it but loses more per stop. No stop rule changes the net expectation (B33 Part A, at stops from $5 to $90).
