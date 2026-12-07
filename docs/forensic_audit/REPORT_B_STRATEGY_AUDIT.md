# Report B — Strategy and indicator audit (forensic audit, 2026-12-07)

## 0. How to read this report

**Common definitions.** Unless a row says otherwise, every strategy was scored under one geometry and one baseline: B34's (`research/registrations/B34.json`), the most complete and most recent test.

| Item | Definition |
|---|---|
| Decision | at the close of the signal bar |
| Fill | the next 5-minute open |
| Target / stop | TP +$10 × s, SL −$13 × s, with s = price / 3600 |
| Horizon | 24 h |
| A bar touching both levels | counts as the stop |
| Costs | modelled (spread, 2 × slippage, commission) |
| Size | the $650 risk, cost included |
| Baseline | matched random entries: same partition, session, direction and volatility |
| No-edge rate | 56.52% |

Every row below was run this way, through the code at `quantum/research/b34.py` (B34) or the named study module.

**Evidence and labels.**
- B34's per-unit figures for every partition are generated from its results file into `evidence/b34_matrix.md` by `tools/b34_matrix.py`.
- **OOS** in this report is 2024-07-01 → 2026-11-18. It was read before B34 by B19–B23, B30, B31 and W1–W3, so it is a contaminated second look (Report D §3).
- "Lift" = TP-first rate minus matched random, in points, with a day-clustered 95% interval.
- "net R" = mean R per trade after modelled cost.
- RECORDED = read from a committed results file. REPRODUCED = recomputed in this audit (Report D).

**Decisions.**
- **REJECT:** tested with adequate samples, no edge.
- **RESEARCH ONLY:** a weak lead, or not adequately tested.
- **NOT IMPLEMENTED:** proposed, never built. Not counted as a strategy.
- **PRODUCTION CONSIDERATION:** none qualifies.

## A. Market structure

**Definition used by B34.** Swing pivots have 2 bars on each side and are confirmed only after the second bar closes (`b32.pivots`, `last_two_confirmed`). Structure is UP when the last two confirmed highs and lows rise.

| Strategy | Definition and code | Evidence: OOS n, TP-first vs random, lift [95%], net R [95%] (best and worst timeframe) | Weaknesses | Decision |
|---|---|---|---|---|
| BOS (break of structure) | B34 mechanism B: a close beyond the last confirmed swing in the structure's direction | 5,380 trades. Best: 30m 61.9% vs 56.7%, lift [+1.6, +8.8], net R +0.008 [−0.06, +0.07]. Worst: 15m 56.2% vs 56.6%, R −0.092. Holm: none significant | The 30m lift is one of 74 units (multiplicity); net R ≈ 0 after costs; already-read data | **RESEARCH ONLY** (weak lead, see §I) |
| CHoCH (change of character) | B34 C: a close beyond the last swing against the structure | 5,202 trades; every timeframe's lift interval contains 0; net R −0.013 … −0.110 | — | **REJECT** |
| MSS (market structure shift) | B34 D: a sweep of a swing extreme, then within 5 bars a close beyond the opposite swing | 3,352 trades; lifts contain 0 (30m [−9.0, +0.2]); net R −0.037 … −0.158 | — | **REJECT** |
| Structural continuation | B34 F (sweep with structure) and K (trend continuation) | F: 5,654 trades, net R −0.006 … −0.132. K: see section D | — | F **REJECT**; K **RESEARCH ONLY** |
| Swing high / low confirmation | B31b-W1: volume-neutral structure detector | W1: "DETECTOR INSUFFICIENT" (`research/B31B_W1_RESULTS.md`, RECORDED) | it detects; it does not predict | a component, not a strategy |

## B. Liquidity

| Strategy | Definition and code | Evidence | Decision |
|---|---|---|---|
| Buy-side / sell-side sweep reversal (stop hunt) | B34 A: a bar trades beyond the last confirmed swing (or PDH / PDL) and closes back inside → entry the other way | 12,916 trades OOS; 5m lift [−2.2, +0.6], 4h [−2.1, +5.7]; net R −0.065 … −0.103. W3 (branch): 14,090 sweep events, 48–50% +$10 first, no method beats random. B35 T9 (previous-day sweep): BSS ≈ 0; event study shows no excess move at +1 … +24 h | **REJECT** |
| Sweep and continuation | B34 F | as above | **REJECT** |
| Equal highs / lows | engine `eqh` / `eql` (`quantum/engine.py`) used as targets; B16 level rules (sweeps / breakouts of PD / PW / PM / 4h / 1h levels) | B16: 46–52% vs 46% random, FAIL (`research/B16_RESULTS.md`, RECORDED) | **REJECT** |
| Liquidity GRAB (forward) | B9-GRAB-FWD: +$13 / −$13 from each GRAB | 12 TP / 11 SL of 23 on 26 Nov (pack, RECORDED); no registered look reached | **FORWARD, no verdict** |
| Session-boundary sweep after a run | W12 (branch) | 2,100 events; +$10 first 26% against 33% needed; NO CANDIDATE (RECORDED) | **REJECT** |

## C. Breakouts

| Strategy | Definition and code | Evidence | Decision |
|---|---|---|---|
| Range breakout (contraction → expansion) | B34 J: 20-bar range ≤ 1.5 × ATR(100), then a close outside it | **88 trades OOS (too few):** 5m 65.2% vs 54.4%, lift [−1.1, +22.2]; INSUFFICIENT | **RESEARCH ONLY** (insufficient sample) |
| Breakout confirmation | W7 E0–E4 on M15 / M30 (branch); B30 ($0 / $10 / $15 / $20 confirmation) | W7: detection exact, no entry positive after costs. B30: no threshold supported out of sample (RECORDED) | **REJECT** as entries; the monitor stays as monitoring |
| Breakout retest | B34 E: after a close beyond the swing, a return to within 0.25 ATR within 10 bars | 9,996 trades; 5m lift [−0.1, +2.9], net R −0.054 [−0.08, −0.03]; every timeframe negative | **REJECT** |
| Failed breakout / false-break reversal | B34 N: a close beyond the 20-bar high or low, then within 3 bars a close back inside → entry the other way | 8,328 trades; every lift contains 0; net R −0.098 … −0.126 | **REJECT** |
| 4h candle breakout | B18 | FAIL (RECORDED) | **REJECT** |

## D. Trend and pullback

| Strategy | Definition and code | Evidence | Decision |
|---|---|---|---|
| EMA20 pullback | B34 G20: EMA20 > EMA100 > EMA200, close > EMA200, low reaches EMA20, close above it | 7,736 trades; lifts contain 0; net R −0.038 … −0.073 | **REJECT** |
| EMA100 / EMA200 pullback | B34 G100 / G200 | 3,582 / 3,152 trades; net R −0.046 … −0.130 (G100 4h +0.039 [−0.12, +0.20] on 133 trades) | **REJECT** |
| **Trend continuation** | B34 K: EMA stack, then a close at a new 20-bar closing high (mirror for sells) | 8,972 trades. **30m 60.8% vs 56.7%, lift [+1.5, +6.5]; 1h 61.2% vs 57.2%, lift [+0.8, +6.9]**. Net R −0.004 [−0.05, +0.04] and +0.004 [−0.05, +0.06]. B34's best unit, but Holm p 0.073. B35 T10 (24 h trend agreement): OOS lift [−0.3, +2.7], net R −0.048 | **RESEARCH ONLY**: the only effect seen in two independent studies; too small to pay costs |
| Pullback confirmation | W4 (15 continuation / reversal / retest methods, branch) | none beats random, Holm p 1.00 (RECORDED) | **REJECT** |
| VWAP | **No true VWAP:** spot gold has no traded volume. B34 H uses the session's time-weighted mean (TWAP proxy) | H: 6,851 trades, net R −0.084 … −0.117 | TWAP proxy **REJECT**; true VWAP **NOT TESTABLE** without volume (DATA REQUIRED: COMEX GC volume at bar level, or a broker tick-volume export) |
| Bollinger Bands | B1 mean-reversion family (part of 100 trials); a feature in B22 | B1: 0 of 100 net-positive (RECORDED); B22 models AUC 0.47–0.51 | **REJECT** (as tested). A standalone OOS test was never registered (`research/04_STRATEGY_COMPARISON_MATRIX.md` rows 21–22: NOT TESTED) |

## E. Sessions

| Strategy | Definition and code | Evidence | Decision |
|---|---|---|---|
| Asian range / London breakout | B34 L: during London, the first close beyond the completed Asian range | 1,538 trades; lifts contain 0; net R −0.019 … −0.073 | **REJECT** |
| London / New York open continuation | W13 rank 1 (branch) | −0.001 R per trade (95% −0.073 to +0.070); negative at 1.5× cost (pack, RECORDED). **NOT REPRODUCED:** its input data (hash `f113f97ad2105ff9`) was replaced on the force-pushed `research-data` branch (GA-15) | **REJECT** (no positive expectancy even as recorded) |
| Session reversal | W12; B13 overnight / intraday effects | NO CANDIDATE / fail (RECORDED) | **REJECT** |
| Session as a filter | B35 descriptive: TP-first by session at $13 / $10 | Asia 56.2%, London 56.2%, New York 56.2%, late 56.1% | no information |

## F. Key price levels

| Strategy | Evidence | Decision |
|---|---|---|
| PDH / PDL / PWH / PWL reaction (B34 I) | 1,790 trades; lifts contain 0; net R −0.048 … −0.127 | **REJECT** |
| CDH / CDL | engine display levels; no entry rule registered | **NOT TESTED** as an entry (display only) |
| Previous-session highs / lows | W12 | **REJECT** |
| Opening range | B4 session-open momentum; W13 session-open mechanisms | **REJECT** (RECORDED) |
| Round numbers | B4-RN-V1: 41.5% vs 40.3% random at its one validation | **REJECT** |

## G. Macro and intermarket

| Factor | Implementation | Evidence | Decision |
|---|---|---|---|
| DXY, US10Y (ZN=F with inversion), EUR/USD, XAG, SPX | engine macro votes and the macro score (`quantum/features.py`); since web.11 an intraday series counts only while current | **The macro score itself:** Amendment 12, "the score has no skill" (relabelled NOT CALIBRATED). **B7:** 54 macro and news rules (dollar, yields, VIX, oil, COT), all rejected (`research/B7_B8_DEVELOPMENT_RESULTS.md`). **B35 T8:** EUR/USD 1 h / 4 h sign, BSS +0.0001, OOS net R −0.068 | **REJECT** as an entry signal; display context only |
| DXY / US10Y 1-hour change on SWEEP messages | context lines (PR #140) | intraday DXY / 10Y history starts 2024-05; untested (GA-12) | **UNTESTED**, labelled so on the messages |
| COMEX GC order flow | B5: 74.5M trades (Databento) | AUC 0.50: reject | **REJECT** |
| COMEX GC confirmation / volume | engine GC confirmation layer; GC volume as the volume-profile proxy (D-07) | no standalone test | **NOT TESTED**; proxy only |
| MGC (micro gold futures) | — | — | **NOT IMPLEMENTED** |

## H. Volatility and mathematical techniques

| Technique | Implementation | Evidence (B35 unless noted; OOS) | Decision |
|---|---|---|---|
| Volatility expansion / contraction | B34 J; B35 T6 (EWMA volatility over the stop) | J insufficient (88). T6: BSS −0.0001 [−0.0003, +0.0001]; by tercile 55.9 / 56.2 / 56.3% | **NO DEMONSTRATED EDGE** |
| Regime classification | engine regime label (display); B35 T3 two-state HMM | T3: BSS +0.0007 [+0.0001, +0.0012] on OOS but [−0.0005, +0.0014] on validation; selected entries 57.6% vs matched random 58.4%; net R −0.052 | **NO DEMONSTRATED EDGE** |
| Change-point detection | B35 T4: Page CUSUM | BSS −0.0003; net R −0.081 | **NO DEMONSTRATED EDGE** |
| Bayesian TP-first probability | engine `cal_p` (NOT CALIBRATED); B35 T1, Beta-binomial with sequential updating | T1: BSS +0.0004 [−0.0008, +0.0017]; net R −0.064 | **NO DEMONSTRATED EDGE** |
| Competing risks (TP vs SL) | B35 T2 (two cause-specific models at 24 h) | BSS −0.0004; AUC 0.498 | **NO DEMONSTRATED EDGE** |
| Entropy | B35 T5: permutation entropy | BSS +0.0002 [−0.0003, +0.0006] | **NO DEMONSTRATED EDGE** |
| Statistical dependency / network analysis | only T8 (EUR/USD lead-lag) | as section G | **NOT IMPLEMENTED** beyond T8 |
| Stochastic optimisation | B27 "maximum-TP-first discovery" (a search; branch); G5-SENS (sensitivity) | B27: no configuration beats random. G5-SENS: diagnostic only | **REJECT**. A search over configurations is the overfitting risk, not a remedy |
| Machine learning (logistic, boosting, random forest, calibrated) | B22, B34 part C | AUC 0.47–0.51; Brier skill −0.0045 … −0.0002 (B34) | **REJECT** |

## I. The engine and its arms (the live system)

| Component | Forward evidence | Decision |
|---|---|---|
| Engine signals (B34 `engine_signals`, OOS + fresh) | 5m 49 trades 42.9% vs 69.1% random; 15m 50 trades 64.0% vs 59.3% (lift [−27.5, +29.2]); 1h 67 trades 43.3% vs 58.6%; 4h 21 trades 42.9% vs 55.1% | **NO DEMONSTRATED EDGE** (samples small, point estimates mostly below random) |
| B15 / B15b / c / d / e (engine-signal forward tests) | B15 5 / 13; B15b 12 / 20; B15c 2 / 2; B15d 0; B15e 0 (since 3 Dec). The engine gave 0 signals on 15m on 3 and 4 Dec | **No verdict possible**; never reached 30 under one key |
| H4 Playbook | 5m −0.143 R (n 471, 95% −0.215 … −0.069); 1h −0.288 R (n 42) under key `1f88…` | **REJECT** (negative and significant) |
| Treatment / Control / Challenger / H2 / H3 / H5 | 1–17 trades per arm per key | **INSUFFICIENT** |
| C1 confirmation ($10 confirming close) | live 51.2% on 121 (2 Dec audit); C1's own forward race | **NO DEMONSTRATED EDGE** |

## J. Summary

**What was tested.** About 45 registered studies, plus B35's 12 techniques. Across 74 mechanism × timeframe units, every registered entry rule, every filter and every model gave the same result:
- the TP-first rate is within a few points of the matched random rate;
- after costs the expectancy is negative.

**The only effect seen twice: trend continuation** (B34 K on 30m / 1h; B35 T10).
- It raises the TP-first rate by about 1–4 points over random.
- That is not enough to cover the spread, slippage and commission.
- It was measured on data already read by earlier studies.
- It is a RESEARCH ONLY lead for a forward-only test (Report G), not a trading rule.
