# The four winning trades of Friday 11 Dec 2026: every trait, the criteria and the benchmark

**Generated** by `audit/tools/four_trades_traits_doc.py` from committed evidence only:

- `docs/four_trades/evidence/forensic.json` (tool `4ea2447830726cf2`);
- `research/results/f4fp_2026-12-13.json` (code `7ef08fe73281088d`).

Regenerate with `python3 audit/tools/four_trades_traits_doc.py`; `--check` verifies it.

**Trade date.** Friday 11 Dec 2026, in Pakistan time (PKT) and in the market's trading day. Saturday 12 Dec had no trading.

## 1. The four trades

| # | Signal close (PKT) | Event | Level | Entry | +$10 / +$15 / +$20 before −$13 | Minutes to each | Worst move against before +$20 |
|---|---|---|---|---|---|---|---|
| 1 | 11 Dec 04:45 | break of PDL | 3,681.98 | SELL 3,674.72 | won / won / won | 20 / 40 / 130 | $8.25 |
| 2 | 11 Dec 09:15 | sweep of CDL | 3,642.85 | BUY 3,647.27 | won / won / won | 50 / 150 / 155 | $1.23 |
| 3 | 11 Dec 13:00 | break of ASH | 3,689.76 | BUY 3,696.11 | won / won / won | 5 / 10 / 55 | $0.00 |
| 4 | 11 Dec 16:15 | sweep of CDH | 3,733.71 | SELL 3,733.08 | won / won / won | 90 / 105 / 110 | $6.44 |

**The turns on the chart.**

- The low of 09:00 PKT and the high of 16:00 PKT are where trades 2 and 4 entered: sweeps of the day's low and high, known at the 15-minute close.
- The turns themselves, as swing points, were knowable only five hours later.
- On 11 Dec the rules gave 4 events, these four. The 20:00 PKT low (3,684.87) gave none.

## 2. Every trait at entry

**How the traits were measured.**

- Every value uses only bars closed at the signal candle's close. A test removes all later bars and gets the same values.
- "With" and "against" are relative to the trade's direction.

**How "predicts wins?" was tested.**

- The same trait was measured on all 343 sweep and breakout entries of 15 Sep – 11 Dec 2026.
- Each trait was then tested for whether it separated the ones that reached +$20 before −$13 from the ones that did not.
- AUC 0.50 means it carries no information.
- Holm is the correction for testing many traits; a trait counts only if Holm < 0.05.

### Time and session

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| Session (UTC hour of the signal bar) | ASIA (23) | ASIA (04) | LONDON (07) | LONDON (11) | no | no (best of the four sessions: NY AUC 0.48, Holm 1.00) |
| Minutes from the nearest NFP / CPI / FOMC | 615 | 885 | 1110 | 1305 | range 615 to 1305 | no (AUC 0.52 [0.45, 0.59], Holm 1.00) |
| Within 2 h of NFP / CPI / FOMC | no | no | no | no | all four: no | no (AUC 0.48 [0.45, 0.49], Holm 0.38) |

### Trend and structure

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| 1-hour trend (EMA 20 vs 50) | with | against | against | with | split 2 against / 2 with | no (AUC 0.51 [0.43, 0.58], Holm 1.00) |
| 4-hour trend (EMA 20 vs 50) | against | with | with | against | split 2 against / 2 with | no (AUC 0.54 [0.47, 0.61], Holm 1.00) |
| 15m EMA 20 vs EMA 100 | with | against | against | against | 3 of 4: against | no (AUC 0.52 [0.45, 0.59], Holm 1.00) |
| 15m close vs EMA 200 | with | against | against | against | 3 of 4: against | no (AUC 0.52 [0.45, 0.59], Holm 1.00) |
| 1-hour EMA 20 slope over 4 h ($, signed) | +24.7 | -24.0 | -12.9 | -7.7 | range -24.0 to +24.7 | no (AUC 0.55 [0.46, 0.63], Holm 1.00) |
| 4-hour EMA 20 slope over 4 bars ($, signed) | +9.4 | -28.9 | -29.7 | +29.7 | range -29.7 to +29.7 | no (AUC 0.53 [0.43, 0.62], Holm 1.00) |
| 15m structure (last break of a swing) | with | against | with | against | split 2 against / 2 with | no (AUC 0.49 [0.42, 0.55], Holm 1.00) |
| Break of structure on the signal bar | yes | no | no | no | 3 of 4: no | no (AUC 0.53 [0.47, 0.59], Holm 1.00) |
| Change of character on the signal bar | no | no | no | no | all four: no | no (AUC 0.51 [0.47, 0.54], Holm 1.00) |

### Signal candle and momentum

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| Signal candle colour | with | against | with | against | split 2 against / 2 with | no (AUC 0.52 [0.46, 0.57], Holm 1.00) |
| Candle body / ATR | 1.99 | 0.11 | 1.27 | 0.43 | range 0.11 to 1.99 | no (AUC 0.47 [0.40, 0.53], Holm 1.00) |
| Candle body / candle range | 0.89 | 0.21 | 0.76 | 0.61 | range 0.21 to 0.89 | no (AUC 0.50 [0.43, 0.57], Holm 1.00) |
| Close position in the candle (1 = at the trade's end) | 0.95 | 0.79 | 0.90 | 0.33 | range 0.33 to 0.95 | no (AUC 0.50 [0.42, 0.56], Holm 1.00) |
| Close beyond the level (break) or wick through it (sweep), $ | 8.53 | 0.27 | 9.46 | 1.40 | range 0.27 to 9.46 | no (AUC 0.47 [0.41, 0.54], Holm 1.00) |
| RSI 14 minus 50 (signed) | +27.0 | -14.3 | +21.7 | -24.2 | range -24.2 to +27.0 | no (AUC 0.54 [0.46, 0.62], Holm 1.00) |
| Bollinger position, standard deviations (signed) | +1.76 | -1.04 | +2.77 | -1.07 | range -1.07 to +2.77 | no (AUC 0.50 [0.42, 0.57], Holm 1.00) |
| Move over the previous 1 h, $ (signed) | +10.3 | +2.9 | +34.8 | -2.8 | range -2.8 to +34.8 | no (AUC 0.51 [0.42, 0.59], Holm 1.00) |
| Move over the previous 4 h, $ (signed) | +27.0 | -17.9 | +49.7 | -59.2 | range -59.2 to +49.7 | no (AUC 0.53 [0.44, 0.60], Holm 1.00) |

### Volatility and range

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| 15m ATR, $ | 4.77 | 11.44 | 9.13 | 9.37 | range 4.77 to 11.44 | no (AUC 0.48 [0.43, 0.55], Holm 1.00) |
| 15m ATR / its 20-day median | 0.54x | 1.28x | 1.02x | 1.04x | range 0.54x to 1.28x | no (AUC 0.47 [0.41, 0.53], Holm 1.00) |
| Day's range so far / 20-day average range | 0.15 | 0.42 | 0.52 | 0.82 | range 0.15 to 0.82 | no (AUC 0.48 [0.43, 0.53], Holm 1.00) |
| Position in the day's range (0 = adverse extreme, 1 = far extreme) | 0.97 | 0.10 | 0.97 | 0.02 | range 0.02 to 0.97 | no (AUC 0.52 [0.43, 0.60], Holm 1.00) |

### Liquidity

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| Room to the next known opposing level, $ | 42.4 | 34.5 | 21.1 | 12.6 | range 12.6 to 42.4 | no (AUC 0.52 [0.44, 0.59], Holm 1.00) |
| Room of $20 or more | yes | yes | yes | no | 3 of 4: yes | no (AUC 0.55 [0.49, 0.61], Holm 1.00) |
| Earlier pivots within $1.50 of the level (equal highs / lows) | 1 | 1 | 1 | 3 | range 1 to 3 | no (AUC 0.47 [0.42, 0.53], Holm 1.00) |
| Fair-value gap in the trade's direction | no | no | yes | no | 3 of 4: no | no (AUC 0.52 [0.47, 0.57], Holm 1.00) |

### Volume and VWAP (gold futures)

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| Futures volume / same-time 20-day median | 1.42x | 0.90x | 2.52x | 1.21x | range 0.90x to 2.52x | no (AUC 0.46 [0.40, 0.51], Holm 1.00) |
| Futures vs day VWAP, ATR (signed) | +1.50 | -1.50 | +3.86 | -5.34 | range -5.34 to +3.86 | no (AUC 0.53 [0.44, 0.60], Holm 1.00) |
| Futures move over 1 h, % (signed) | no data | -0.01 | +0.98 | -0.21 | — | no (AUC 0.51 [0.43, 0.58], Holm 1.00) |

### Macro and intermarket (signed: + = the usual relation supports the trade)

| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |
|---|---|---|---|---|---|---|
| DXY over 1 h, % | -0.008 | -0.029 | +0.268 | +0.030 | range -0.029 to +0.268 | no (AUC 0.49 [0.41, 0.56], Holm 1.00) |
| DXY over 4 h, % | +0.146 | +0.033 | +0.352 | -0.458 | range -0.458 to +0.352 | no (AUC 0.50 [0.42, 0.58], Holm 1.00) |
| EURUSD over 1 h, % | -0.000 | -0.054 | +0.281 | +0.130 | range -0.054 to +0.281 | no (AUC 0.47 [0.39, 0.55], Holm 1.00) |
| Silver futures over 1 h, % | no data | +0.21 | +1.03 | -0.44 | — | no (AUC 0.52 [0.43, 0.59], Holm 1.00) |
| US 10-year yield over 1 h, points | no data | no data | no data | no data | — | no (AUC 0.48 [0.32, 0.64], Holm 1.00) |
| S&P 500 over 1 h, % | no data | no data | no data | no data | — | no (AUC 0.47 [0.28, 0.65], Holm 1.00) |

**What all four shared.**

- Each was at a liquidity level: a previous-day level, the Asia range or the day's high or low.
- None was within 2 hours of NFP / CPI / FOMC.
- Every other trait differs between them.
- No trait separated winners from losers after correction.
- The one exception, sweeps only: a 15m structure with the trade did worse (Holm 0.04).
  It does not hold for buys and follows the period's falling price.

## 3. The criteria built from the traits (F4-FP)

**How they were built.**

- Each trade's criterion requires every registered condition that trade met at entry.
- The registered conditions are the traits that exist in the 2020–2026 history.
- Futures volume, VWAP and the macro series start in July 2026, so a criterion using them cannot be tested on earlier years.
- An alert would fire on any of the four criteria (ALL).

| Criterion | From trade | Setup | Requires all of |
|---|---|---|---|
| C1 | 1 | breakout | 1h trend with; room >= $20; body >= 1 ATR; 15m structure with |
| C2 | 2 | sweep | 4h trend with; room >= $20; 4h move into the level >= 1.5 ATR; 15m structure against; outer 20% of the day's range |
| C3 | 3 | breakout | 4h trend with; room >= $20; body >= 1 ATR; 15m structure with; 07-20 UTC |
| C4 | 4 | sweep | 1h trend with; 4h move into the level >= 1.5 ATR; 15m structure against; outer 20% of the day's range |

**Entry and exit.** Entry is 5 minutes after the 15m close (the measured alert delay); the stop is $13 and the targets +$10 / +$15 / +$20.

## 4. The benchmark

An entry rule is worth an alert only if it clears the first four rows. The last row is the bar for any 90% claim.

| Benchmark | +$10 | +$15 | +$20 |
|---|---|---|---|
| Random entries, same month and direction (2020–2026) | 60.1% | 48.9% | 39.5% |
| Break-even rate after FundedNext costs ($13 stop, at $3,700) | 59.4% | 48.8% | 41.5% |
| Statistical bar | at least 100 trades; lift over random with Holm p < 0.05; lower 95% bound of net profit > 0 | same | same |
| Confirmation | the same result again on market data recorded after the rule was fixed | same | same |
| 90% | Wilson lower bound of 90% or more | same | same |

## 5. The criteria against the benchmark (28 Apr 2020 – 15 Sep 2026)

| Criterion | Target | Trades | Rate | Random | Lift, points [95%] | Break-even | Net R / trade | Verdict |
|---|---|---|---|---|---|---|---|---|
| ALL | +$10 | 1,364 | 59.6% | 60.1% | -0.5 [-3.4, +2.3] | 59.4% | -0.035 | FAIL |
| ALL | +$15 | 1,224 | 47.5% | 48.9% | -1.3 [-4.3, +1.6] | 48.8% | -0.046 | FAIL |
| ALL | +$20 | 1,119 | 38.2% | 39.5% | -1.4 [-4.4, +1.7] | 41.5% | -0.048 | FAIL |
| C1 | +$10 | 596 | 60.4% | 61.1% | -0.7 [-4.8, +3.3] | 59.4% | -0.011 | FAIL |
| C1 | +$15 | 554 | 48.7% | 50.4% | -1.7 [-6.1, +2.8] | 48.8% | -0.026 | FAIL |
| C1 | +$20 | 514 | 40.5% | 41.7% | -1.2 [-5.6, +3.3] | 41.5% | -0.015 | FAIL |
| C2 | +$10 | 56 | 50.0% | 56.8% | -6.8 [-20.6, +6.9] | 59.4% | -0.179 | INSUFFICIENT |
| C2 | +$15 | 56 | 46.4% | 47.4% | -1.0 [-14.8, +12.7] | 48.8% | -0.068 | INSUFFICIENT |
| C2 | +$20 | 54 | 37.0% | 40.4% | -3.4 [-16.7, +11.0] | 41.5% | -0.100 | INSUFFICIENT |
| C3 | +$10 | 365 | 61.1% | 61.9% | -0.8 [-6.0, +4.3] | 59.4% | +0.001 | FAIL |
| C3 | +$15 | 337 | 50.1% | 51.2% | -1.1 [-6.4, +4.3] | 48.8% | -0.001 | FAIL |
| C3 | +$20 | 303 | 39.3% | 42.3% | -3.0 [-8.6, +2.5] | 41.5% | -0.023 | FAIL |
| C4 | +$10 | 735 | 59.3% | 59.6% | -0.2 [-4.0, +3.6] | 59.4% | -0.048 | FAIL |
| C4 | +$15 | 637 | 46.9% | 47.7% | -0.8 [-4.9, +3.4] | 48.8% | -0.054 | FAIL |
| C4 | +$20 | 573 | 36.5% | 37.6% | -1.2 [-5.4, +3.2] | 41.5% | -0.065 | FAIL |

## 6. Alerts

**No criterion beats the benchmark.**

- Every rate is at or below the random rate of the same months and directions (every lift is negative).
- ALL at +10 (59.6%), C1 at +10 (60.4%), C3 at +10 (61.1%), C3 at +15 (50.1%) are above the break-even rate, but random entries did as well or better there.
  Their net result per trade is zero or negative, and every interval includes zero (-0.035 R [-0.078, +0.007], -0.011 R [-0.074, +0.051], +0.001 R [-0.075, +0.076], -0.001 R [-0.094, +0.092]).
- The other 11 units are at or below break-even.
- Under the operator's rules (no signal without sufficient evidence) and the directive's three states, the state for every one of them is **NO VALID SIGNAL = NO TRADE**.
- No alert is generated from them.
- The website's existing sweep and breakout alerts continue unchanged, as information.
- The registered check on bars recorded from 14 Dec 2026 continues. An alert becomes possible only if a criterion beats the benchmark there.
