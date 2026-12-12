# 1. Integrated market analysis: what the project's evidence says, factor by factor

**Final execution directive of 12 December 2026, deliverable 1.**

## How this package was made

This is a read-only synthesis of evidence already recorded. No new experiment was run, because the directive does not authorise one without separate approval (§12). Every figure below is taken from a committed result file, report or ledger, and each table row names its source.

## The question and the yardstick

**The trade.** XAUUSD. A target of +$10 / +$15 / +$20 must be reached before a predetermined stop. The maximum loss is $650 including costs, executed by hand on MT5 at FundedNext Stellar 2-Step.

**The yardstick: what a random entry achieves with no information.** Random entries at the same moments reach the target first at the rate S / (S + T), where S is the stop distance and T the target distance. This holds within about 1 point in every period tested. Measured on hourly random entries in both directions, $13 stop, 2020–2026 (`docs/master_research/03_EVIDENCE_SYNTHESIS.md` §1.2):

| Target | No-information rate S/(S+T) | Measured | Decided entries | Rate needed to break even after modelled cost | Lift over random needed |
|---|---|---|---|---|---|
| +$10 | 56.52% | 56.18% | 77,486 | 61.3% | +4.8 points |
| +$15 | 46.43% | 46.35% | 76,256 | 50.7% | +4.2 points |
| +$20 | 39.39% | 39.15% | 74,344 | 43.2% | +3.8 points |

**What a trade costs.** Measured cost of a random trade at FundedNext ($13 stop, +$15, 24 h): **$1.20 per oz, 0.090 R, about $58 per trade at 0.49 lot**. About 40% of it is swap (QPEE-A, `docs/qpee/STUDY_A_RESULTS.md` §1).

**So the bar for any method is a lift of about 4–5 points over random entries at the same moments, held on data it was not built on.**

## The fourteen factors of directive §7: measured contribution

**Lift** means target-first rate minus the matched random rate, in percentage points. Detail and limitations for each factor are in the document named in the last column.

| # | Factor | Where measured | Best result on data not used to build it | Independent contribution | Detail |
|---|---|---|---|---|---|
| 1 | Macro trend | B7 (dollar, 10y, real yields, VIX, oil, breakevens, COT); B36 Bot 5; B34 M filter | B7 best 54.7% vs 49.7% (n 150), Reality Check p 0.999. Bot 5 AUC 0.504, selected nothing. M filter +0.37 points mean, keeping 34% of trades. | None demonstrated | doc 5 |
| 2 | Micro trend | B34 K / B / G (EMA 20/100/200, structure); B1; B20 | K_30m out-of-sample +4.1 points (Holm p 0.073), but development −0.9 and validation −0.1. Net R −0.004. | None demonstrated; the out-of-sample gain is confined to 2024–26 | doc 5 |
| 3 | Order blocks | B2 / B2b / B2c OB retest; B16 OB zones; B36 Bot 3 | OB retest z −1.55 to −0.16 against random. B16 OB-zone sweeps 40–49% (n 60 / 85). | None; at or below random | doc 2 |
| 4 | Volume | B5 (74.5M COMEX trades with aggressor side); B16 (time-at-price profile) | AUC 0.50 on 110,858 decisions. Best 52.0% vs 49.8% random against 54.4% break-even. | None; a reversal of about $0.3, a fifth of the cost | doc 2 |
| 5 | Liquidity conditions | B2, B9, B16, B21, B31, B34 A / F, B36 Bot 2, B37, QPEE-SW1 | QPEE-SW1 on 2010–2019 data never read before: every entry within about 3 points of random; 8 of 8 validation candidates FAIL. | None demonstrated | doc 3 |
| 6 | Breakout strength | B1, B4, B10, B14, B16–B19, B21, B34 E / J / L / N; live SETUP-LIVE | Live breakouts 51.2% of 250 vs 46.4% (interval 45.0–57.3). Historically 46.1% of 6,729 vs 46.3%. | Not demonstrated | doc 3 |
| 7 | Pullback depth | B34 G20 / G100 / G200 and E; QPEE-B Part 3; B36 methods B / C / G; QPEE-SW1 R2 | Pullback limits fill $2–8 per oz better, but the filled signals are adversely selected (−0.27 to −0.60 R). | Negative after selection | doc 4 |
| 8 | Pullback completion | B25, B30, QPEE-B Part 2, B34 §5 | No delay or completion rule beats immediate entry. Delayed market orders: −0.055 R (A5), −0.093 R (A15). | Negative | doc 4 |
| 9 | Momentum | B1, B13, B20, B35 T10 | Candle runs: every bin within ±2.2 points of random (B20). T10 24h trend: lift interval −0.3 to +2.7. | Weak and inconsistent | doc 5 |
| 10 | Volatility | B35 T6; QPEE-B §7; B34 regimes | Predicts the **size** of moves, not their direction. Stop-first is higher in compression (×1.17), but that is geometry. | Size only | doc 6 |
| 11 | Session | B34 §3; B20; B36 Bot 4 | All sessions within −0.1 to +1.2 points of random; net R −0.065 to −0.118. | None | doc 5 |
| 12 | News environment | B8 (CPI, payrolls, FOMC 2020–23); B34 O filter | Best: fade payrolls after 30 min, 65.7% (n 35), Reality Check p 0.822. O filter +0.10 points. | One unconfirmed lead (n 35) | doc 5 |
| 13 | Higher-timeframe structure | B6; B17; B34 M; B34 by timeframe | Full timeframe agreement 36.5% at ±$13, worse than random (B6). 4h decisions +1.5 points (B34). | None | doc 5 |
| 14 | Spread / execution | QPEE-A; B36 / B37; execution-data record | Cost 0.074–0.142 R per trade. Costs turn a random entry from about 0 R to negative. | Decides the sign of expectancy | doc 8 |

### Update 12 Dec 2026: factors measured after this package

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

| # | Factor | New evidence | Contribution |
|---|---|---|---|
| 5 | Liquidity conditions | QPEE-LB1 2018–2019: sweeps of PD/PW/PM levels 24.0% vs 27.5% random; of 1-hour swings 26.5% vs 26.7%. QPEE-NR1: current-day sweeps 25.5% vs 24.9%. | None |
| 6 | Breakout strength | QPEE-LB1: main-level breakouts 43.1% vs 50.6% (−9.1 [−16.8, −1.6]). QPEE-NR1: broken levels retested more often than random lines (−5.2 points at 15 min). | None; below random in 2018–2019 |
| 7 | Pullback depth | QPEE-NR1: limits at 10–78.6% of the breakout leg; adverse selection grows with depth (−6.4 points at 78.6%) | Negative |
| 8 | Pullback completion | QPEE-NR1: waiting 15–60 min without a retest gives a worse price and no accuracy; its per-signal gain is abstention. QPEE-LB1: H2's confirmation bar +1.9 / +4.5 points, not significant. | None |
| 2 | Micro trend | QPEE-LB1: H2's 1-hour trend rule widened the breakout shortfall (−9.1 → −15.6) | None |
| 14 | Spread / execution | Broker M1 spread field measured (median $0.16, 07–20 UTC); full-cost result at the operator's broker for +$10 / −$13 is −0.046 R per trade | Decides the sign of expectancy |

## Which timeframe does what

**Direction by decision timeframe** (B34 out-of-sample 2024-07 → 2026-11, all mechanisms, +$10 before −$13; `research/B34_RESULTS.md` §3):

| Decision timeframe | Decided | Target first | Random | Lift | Net R per trade |
|---|---|---|---|---|---|
| 5m | 35,387 | 56.8% | 56.2% | +0.7 | −0.073 |
| 15m | 21,619 | 56.3% | 56.2% | +0.1 | −0.085 |
| 30m | 14,610 | 57.1% | 56.2% | +0.9 | −0.074 |
| 1h | 9,511 | 56.8% | 56.3% | +0.5 | −0.076 |
| 4h | 3,410 | 58.0% | 56.5% | +1.5 | −0.057 |

- **Direction:** no timeframe carries it significantly. Higher timeframes add about 1 point at a fraction of the trades.
- **Setup:** no setup timeframe was distinguishable from random. 15-minute sweeps (QPEE-SW1, 3,609 events) and 5-minute sweeps (10,231 events) are both at or below random.
- **Execution:** immediate entry at the next tick was never beaten.
  - Delayed market orders lost 0.037–0.093 R (QPEE-B, Holm p 0.002–0.031).
  - Waiting for the 15-minute close spent the information in the move made during the wait (B34 §5).

## Integrated answer

**What was tried.** The project combined the factors in four ways:
- sequences (B3);
- confirmations (B17, B19, B21);
- filters (B34 M / O);
- calibrated models over up to 55 features (B22, B34, B35, B36).

**What it found.**
- No combination produced out-of-sample probability skill. Brier skill ranged from −0.0045 to +0.0007, and AUC from 0.478 to 0.523.
- No combination produced a net-positive lower bound.

On the inputs tested, the direction of the next $10–$20 at the 5-minute to 4-hour scale is not predictable beyond the S / (S + T) geometry. Costs then make the expected result negative.

**What has not been measured** is listed in doc 10 §3, with the reason for each: tick-level microstructure, real broker tick volume, intraday macro before 2023, and the multi-class outcome model.

## Limitations

- **Twelve Data history (2020–2026) has been read by 22+ registrations.** It can reject a method, never validate one. Only the HistData 2010–2019 years (QPEE-SW1) and the live forward records are independent. *(12 Dec: QPEE-NR1 and QPEE-LB1 have since used 2010–2019. 2018–2019 were read once by QPEE-LB1, so **no unread HistData year remains**; only the live forward record grows.)*
- **Costs are modelled from 13 spread readings, 12 fills and 5 stop fills.** The real distribution is missing (doc 10). *(12 Dec: the broker's M1 spread field is now measured over 47,274 bars, 7 Sep – 26 Oct 2026, median $0.16 for 07–20 UTC. Whether it is a minimum is unverified without ticks of the same months; entry slippage is still ASSUMED. See `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §7.)*

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
