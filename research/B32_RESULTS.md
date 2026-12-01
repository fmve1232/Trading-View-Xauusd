# B32: high-precision entry identification — results (2026-11-30)

Registration `research/registrations/B32.json`, plan and inventory `research/B32_PLAN.md`. Order of work:
1. Registration and plan committed and pushed (`74b1212`, 21:35 UTC) before any code.
2. Code and tests committed and pushed (`110fc04`, 21:44 UTC) before the run. Tests cover no look-ahead (5 of 5 planted
   look-ahead mutants killed), the fill and race rules, the structure check, seeded controls and the seal.
3. One run on all partitions (21:46 UTC). Data: `research-data` `daae39c`, 509,379 five-minute bars, 2020-03-16 →
   2026-11-18, hash `56886d48b88c134d`.

Records: `research/results/b32_2026-11-30.json`; every table in `research/B32_TABLES.md` (generated from it by
`research/tools/b32_tables.py`); 126 lines appended to `research/trials.jsonl` (earlier lines unchanged).
Production, the freeze key `0302b60eab39b86c:944ec2fd008cdde7`, B15c and every ledger: untouched.

## 1. Answer

**No setup family, combination or selection level identifies entries better than matched random entries, and none
makes money after costs. No precision level from 60% to 90% could be reached even on development data.**

- **Families (36 registered primaries):** 30 NOT SUPPORTED, 6 INSUFFICIENT (F6, too few trades). The combined units are
  NOT SUPPORTED too.
- **Target-first rates sit on the geometric baseline.** At +$10 before −$13, about 10,000 fills land within ±3 points
  of matched random in every period:
  - +$10: about 56%;
  - +$15: about 47%;
  - +$20: about 40%.

  Those are the rates of a market with no predictable direction at this scale: 13/23, 13/28 and 13/33.
- **The fitted probability model cannot rank setups.** Its out-of-fold AUC on development is 0.508 / 0.503 / 0.488
  (0.5 = a coin). Its best development selection of 30 or more trades reached 58.0% at +$10, so every level from 60%
  to 90% is **UNREACHABLE ON DEVELOPMENT**.
- **After costs every out-of-sample unit is negative** (−0.006 to −0.647 R per trade, across the three targets). With realistic costs the
  break-even rates are:
  - +$10: 61.6%;
  - +$15: 50.7%;
  - +$20: 43.0%.

  The baseline sits 3–6 points below each of them.
- **One lead, not a result.** The no-fit checklist (count ≥ 5) beat random by +3.9 points out-of-sample (95%
  +1.2 to +6.8, p 0.003, 1,262 trades), but:
  - it was −0.7 points in validation (2023 → mid-2024) and +1.9 in development;
  - it still loses after costs (net −0.037 R, 95% −0.086 to +0.011);
  - its 59.6% is below the 61.6% break-even.

  The registered rule does not count it, and nothing was changed after seeing it.

## 2. Calibration: the simulator measures what it should

- **A synthetic driftless market** gives 56.5% TP1-first at +$10 / −$13, which is exactly 13/23, and the ladder finds
  no level. That is correct behaviour on noise (test data, before the run).
- **On real gold,** the combined market-entry unit's TP-first rates, strategy vs random:

  | Period | +$10 | +$15 | +$20 |
  |---|---|---|---|
  | Development | 56.0 vs 56.0% | 45.9 vs 46.0% | 38.8 vs 38.7% |
  | Validation | 54.7 vs 56.9% | 43.1 vs 46.7% | 36.4 vs 39.2% |
  | Out-of-sample | 56.5 vs 56.0% | 47.7 vs 46.7% | 40.4 vs 40.1% |

  The random control reproduces the geometric baseline, and the strategies sit on it.

## 3. Results per family, out-of-sample (2024-07 → 2026-11), +$10 before −$13

Matched random: the same direction, period, New York clock time (±60 min), volatility tercile, entry mode, targets,
stop and costs. Random **limit** orders control the limit entries (adverse selection).

| Family / mode | Trades | TP-first | Random | Difference [95%] | Net R [95%] | Max DD (R) | Median min to TP |
|---|---|---|---|---|---|---|---|
| F1 sweep → MSS, market | 39 | 48.7% | 56.1% | −7.4 [−21.6, +7.7] | −0.251 [−0.514, +0.034] | 11 | 120 |
| F1 sweep → MSS, limit at the displacement midpoint | 36 | 30.6% | 53.5% | −22.9 [−38.6, −6.8] | −0.571 [−0.823, −0.278] | 21 | 100 |
| F2 trend grab, market | 68 | 54.4% | 56.9% | −2.5 [−14.9, +9.6] | −0.126 [−0.338, +0.082] | 14 | 125 |
| F2 trend grab, limit | 52 | 50.0% | 57.1% | −7.1 [−20.8, +6.4] | −0.207 [−0.449, +0.040] | 15 | 130 |
| F3 breakout, market | 976 | 58.7% | 56.1% | +2.6 [−0.7, +5.6] | −0.050 [−0.106, +0.006] | 53 | 60 |
| F3 breakout, limit on the retest | 796 | 55.0% | 54.3% | +0.9 [−2.8, +4.4] | −0.110 [−0.171, −0.046] | 95 | 65 |
| F4 compression → expansion, market | 629 | 55.3% | 56.5% | −1.1 [−5.0, +2.7] | −0.115 [−0.179, −0.044] | 77 | 110 |
| F4 compression → expansion, limit | 574 | 55.6% | 53.9% | +1.7 [−2.5, +5.7] | −0.125 [−0.201, −0.050] | 72 | 100 |
| F5 discount / premium CHoCH, market | 69 | 59.4% | 57.4% | +2.0 [−9.0, +13.3] | −0.042 [−0.241, +0.142] | 7 | 140 |
| F5 discount / premium CHoCH, limit | 46 | 54.3% | 52.3% | +2.0 [−13.7, +17.2] | −0.120 [−0.391, +0.139] | 8 | 110 |
| F6 exhaustion fade, market | 21 | 47.6% | 57.0% | −9.3 [−31.6, +12.4] | −0.239 [−0.584, +0.108] | 8 | 130 |
| F6 exhaustion fade, limit | 15 | 46.7% | 56.7% | −10.0 [−31.8, +14.1] | −0.246 [−0.717, +0.231] | 4 | 55 |

- **Holm-adjusted p is 1.00 for every family.** The F3 market entry also failed development (56.4 vs 56.4%) and
  validation (54.7 vs 56.2%).
- **The operator's priority setups lose to random.** F1 (sweep reversal) and F2 (continuation after a grab) are below
  random out-of-sample. F1's limit entry is significantly worse (uncorrected p): price that returns to the displacement midpoint tends
  to keep going.
- **+$15 and +$20 tell the same story** (`B32_TABLES.md`). The best is F3 market at +$20: 42.5% vs 39.6%, net −0.006 R.

## 4. The precision ladder (deliverable: 60% → 90%)

| Level | Fitted probability (P) | Checklist (C) |
|---|---|---|
| 60% | unreachable on development | out-of-sample ≥ 5 checks: 59.6% (1,262 trades, 44 / month); validation 55.3% |
| 65% … 90% | unreachable on development | the highest count with ≥ 30 trades (≥ 7) gave 61.6% out-of-sample (164 trades, 5.7 / month; Wilson 54.0–68.7%) against 57.0% random, but 54.1% in validation and 61.7% in development; net +0.002 R |

- **The model's coefficients are all small** (|w| ≤ 0.13 on standardised inputs): no feature moves the odds of a
  setup by more than a few points. That covers trend, the previous day, premium / discount, room to liquidity,
  invalidation distance, displacement, kill zone, volatility, news and session.
- **No level is DEMONSTRATED** under the registered rule.

## 5. Costs, frequency and drawdown

- **Gross R is about zero everywhere** (−0.57 to +0.09 out-of-sample). The losses are the cost of trading a coin-flip:
  - about 0.09 R per trade at the model cost ($0.77–0.97 per oz, ×3 spread in release windows, +$0.20 on stops);
  - about 0.02 R at the operator's $0.26 (combined market unit, out-of-sample).
- **Volume and drawdown of the combined unit:** 44–50 trades a month with drawdowns of 118–292 R over the periods. At
  the operator's $650 per R that is tens of thousands of dollars on simulated fills.
- **The human-style families are rare:** F1 1.3, F2 2.4, F5 2.4 and F6 0.7 trades a month out-of-sample.

## 6. What this means

- **At this scale the market behaves like a game with no predictable direction.** Below a +$10–20 target and a −$13
  stop, gold's 5-minute path does not carry information that these 18 kinds of observation can extract. That is the
  same answer as the 1,714 earlier trials, now on the operator's exact geometry, with volume-free detectors, exact
  entry prices and the right random controls.
- **For any rule that only uses the past,** the TP-first rate is S / (T + S) unless the market has a predictable drift
  over the trade's life.
- **90% at +$10 / −$13** would need the expected move in the trade's favour to be a large fraction of the stop. The
  measured gross R of the best units is +0.04–0.09 R, a few tens of cents; 90% would need several dollars.
- **Previous failures did not stop this study,** and it did not assume its answer. It looked for the edge where it
  had not been looked for, and did not find it.

## 7. The deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Inventory of existing entry research | `B32_PLAN.md` §1 |
| 2 | Most promising untested hypotheses | `B32_PLAN.md` §2 (U1–U7) |
| 3 | Reproducible historical entry simulator | `quantum/research/b32.py` (`fill`, `race`, `execute`, `random_for`); `tests/test_research_b32.py` |
| 4 | Human-style decision framework | `B32_PLAN.md` §3: context → liquidity → trigger → entry type → executable price → path → output card |
| 5 | Exact BUY / SELL entry rules | registration `families` F1–F6 (each with entry, stop, targets, invalidation check). **None is recommended: none beats random.** |
| 6 | Matched random comparisons | §3 and `B32_TABLES.md`, with random limit orders for limit entries |
| 7 | Out-of-sample validation | development / validation / out-of-sample for every unit and ladder level |
| 8 | Cost-adjusted expectancy and drawdown | §5; gross, net, the operator's cost and 2× stress per unit and target |
| 9 | Trade frequency and confidence intervals | every table |
| 10 | Recommendation | §8 |

**The operator's own entries.** None are in the repository and none were invented. `b32.score_manual(csv)` scores any
supplied list (time, direction, entry) on the same simulator and matched random control. The list is kept out of the
repository, which is public.

## 8. Recommendation

1. **Do not implement any B32 rule, and do not change production.** Nothing passed; there is nothing to propose.
2. **Treat about 56% (+$10), 47% (+$15) and 40% (+$20) before −$13 as the achievable target-first accuracy of
   rule-based entries on this market.** Treat a selling claim of 90% as a red flag.
3. **The only levers that measurably change the result are costs and geometry, not entry selection:**
   - At the operator's $0.26 the break-even at +$10 / −$13 is 57.7%. That is still above the 56.5% baseline.
   - A reward larger than the stop (+$20 / −$13) has the lowest break-even (43%), but the measured rate (40%) is still
     below it.
4. **If the operator's discretionary entries are better than this,** the one test that can show it is the
   operator's own record. Supply the list privately and it is scored on the same simulator and control.
5. **A forward shadow test would only measure the same coin-flip,** so B32 proposes none. The checklist ≥ 5 lead
   (§1) can be registered for a forward check if the operator wants it. It failed validation, so the prior for it is
   low.
