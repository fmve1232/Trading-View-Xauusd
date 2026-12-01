# B32: high-precision entry identification — inventory and plan (registered 2026-11-30, before any B32 outcome)

**Operator, 2026-11-30:** *"discover and develop a genuinely high-precision XAUUSD entry identification methodology …
90% target-first accuracy … must be statistically demonstrated, not assumed or artificially achieved."*

Registration: `research/registrations/B32.json` (the rules, thresholds, costs, controls and verdict rules; this file
explains them). Research only: production, the freeze key `0302b60eab39b86c:944ec2fd008cdde7`, B15c and the ledgers
are not touched.

## 1. Inventory: the operator's 18 items against the 1,714 logged trials

| # | Item | Where it was tested | What was found |
|---|---|---|---|
| 1 | Liquidity sweeps / stop hunts | B2 (sweeps of equal, day and week levels), B9-GRAB-FWD, B10, B16, B21, B31 A | Rejected or failed everywhere; B10: +$13 first 49.7% vs 49.8% random. B31 A (sweep reversal) **never effectively tested**: 0 out-of-sample trades (its structure rule needed volume). |
| 2 | Buy- / sell-side liquidity | B2, B31 (pools and room to the opposing pool) | No support. |
| 3 | False breakouts | B2 / B2b / B2c FAILED_BO | Rejected. |
| 4 | BOS | B2, B3 | Rejected. B31 B's BOS needed volume: **never fired** on the research data (B31b-W1: 7 setups in 2.8 years). |
| 5 | CHoCH | B2, B3 | Rejected. |
| 6 | MSS | B3 sweep → MSS (→ FVG), B31 A | Rejected (B3) / insufficient (B31). |
| 7 | Displacement | B19 (trigger then a $15 move), B20, B25, B30 | B19 failed its registered test (t 1.52, Holm p 0.45); confirmation after a move is a late entry, not a filter. |
| 8 | FVG | B2 FVG retest, B3 sequences | Rejected. |
| 9 | Order blocks | B2 OB retest, B16 | Rejected / failed. |
| 10 | Support / resistance rejection | B4 round numbers, B12-explore | B4's lead failed on unseen data. |
| 11 | Breakout and retest | B16, B18, B21, B31 C | Failed; B31 C out-of-sample 41.7% vs 39.8% random on 24 trades (insufficient). |
| 12 | Compression → expansion | B10 (grab in range / compression), B31 E | Failed; B31 E 3 trades. |
| 13 | Session liquidity | B1 session drifts, B4 London / New York opens, B20, B31 pools | Rejected. |
| 14 | Previous day / week highs and lows | B2 sweeps and breaks of PD / PW levels, B16 | Rejected. |
| 15 | **Premium / discount, equilibrium** | **nowhere** | **Untested.** |
| 16 | Volatility expansion / exhaustion | B1 momentum by volatility, B20, B31 D (VWAP fade) | Rejected; B31 D 47.8% vs 39.8% random on 23 trades (insufficient); its target was inside $10 in 88% of setups. |
| 17 | Multi-timeframe alignment | B3 trend filter, B6-explore, B10, B17, B18 | The trend filter moved success rates by about ±1 point; B17 failed (p 0.072). |
| 18 | News liquidity and spreads | B8 (CPI / NFP / FOMC, continue or fade) | Rejected; broker spreads at releases still unmeasured (G2). |
| — | "Probability of TP-first" models | B5, B13-4, B22 / B23 (seven model families, calibrated) | The top 5% did not carry over: out-of-sample lower bound 30.1% vs 49.5% break-even. |
| — | The operator's exact trade (+$10–20 before −$13) | B13 | Every primary failed. |

**What the earlier studies have in common:**
- They used **structural or ATR stops** (B31's median structural stop: $3.7–5.5). Never the operator's fixed $13 with the structure used to decide *where* to enter.
- Their structure detectors needed **volume**, which the research history lacks.
- They entered **at the trigger's close**. Where limits were used, there was **no random limit-order control** for the adverse selection a limit fill carries.

## 2. The untested hypotheses B32 targets

| Code | Hypothesis | Family |
|---|---|---|
| U1 | Premium / discount: continuation entries only from the discount (BUY) or premium (SELL) half of the dealing range | F5 |
| U2 | The operator's fixed geometry, with the setup's invalidation inside the $13 stop as an entry condition (not as the stop) | all |
| U3 | Volume-free MSS and displacement on 5-minute execution (B31's sweep reversal and continuation, which never fired) | F1, F2 |
| U4 | The exact entry price: a limit at the displacement's midpoint or the broken level, against market entry, each with its own random control | modes M / L |
| U5 | Exhaustion fades only when the mean is at least +$10 away (B31 D's flaw) | F6 |
| U6 | Breakout-retest and compression → expansion on the fixed $13 stop | F3, F4 |
| U7 | A human checklist (no fitting) and a fitted probability, each turned into a 60 → 90% precision ladder with out-of-sample n, frequency and intervals | ladders C / P |

## 3. The decision framework (how a discretionary trader is reproduced)

For every setup, at the close of the trigger bar and with nothing later:
1. **Context:** 1h trend, yesterday's direction, position in the 24 h range (premium / discount), session, volatility, news slot.
2. **Liquidity:** the pool that was swept or broken, and the room to the next opposing pool.
3. **Trigger:** the exact candle (sweep and displacement, breakout close, expansion bar, CHoCH, climax rejection).
4. **Entry type:** at market (next open) or a limit (displacement midpoint, broken level, box edge), with a fixed validity.
5. **Executable price:** the next open or the limit fill under a trade-through rule; the stop $13 away must sit beyond the invalidation.
6. **Path:** 5-minute bars to TP +$10 / +$15 / +$20 or the stop, ambiguous bars counted as losses, 24 h limit.
7. **Output:** direction, entry, stop, targets, P(TP-first) from the ladder model, the checklist count and which factors drove it, and the historical median time to target.

## 4. What counts as success (fixed now)

- **A family is SUPPORTED** only if it passes development, then validation (n ≥ 30, better than matched random, p < 0.05), then out-of-sample (n ≥ 30, Holm p < 0.05 against random, net R lower bound > 0).
- **A precision level (60% … 90%) is DEMONSTRATED** only out-of-sample, with:
  - n ≥ 30;
  - a rate at or above the level;
  - a Wilson lower bound above both the matched random rate and the break-even rate;
  - a net R lower bound above zero.
- A high rate on a handful of trades does not count.
- **Nothing is changed after an outcome is read.**

## 5. Order of work

1. This plan and the registration, committed and pushed before any code.
2. Code and tests (no look-ahead, fills, races, structure check, controls).
3. One run on all partitions, recorded.
4. Results.
