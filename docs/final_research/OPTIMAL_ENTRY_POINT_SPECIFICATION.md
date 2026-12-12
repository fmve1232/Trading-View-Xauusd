# 8. The entry decision: every method measured, risk geometry and the alert

Read-only synthesis, 12 December 2026. Sources are named per row.

**Terms used below.**
- **R** = the $650 risk unit; a full stop-out is about −1 R.
- **Lift** = target-first rate minus the matched random rate, in percentage points.
- **Abstention** = the effect of not trading the signals an entry method skips.

## A. Entry methods compared on the same signals

All rows use predetermined stops and targets. A missed or unfilled order counts as 0 R per signal, so adverse selection shows.

| Method (directive §9) | Exact rule as tested | Fill rate | Entry price vs immediate | Target first vs random | Net R per signal | Delay | Source |
|---|---|---|---|---|---|---|---|
| **Immediate market entry** | next tick (or next 5m open) after the decision; buy at ask, sell at bid | 100% | — | geometry (lift about 0) | 5m H4 −0.110; 15m −0.062; sweeps R1 −0.111 | 0–60 s | QPEE-B §5; QPEE-SW1 |
| Delayed market (5 / 15 min) | the same, 5 or 15 minutes later | 100% | $0.23–0.27 / oz worse | — | 5m: A5 −0.055 R, A15 −0.093 R vs immediate (Holm p 0.002 / 0.001) | 5–15 min | QPEE-B Part 2 |
| Breakout retest | B34 E: break, then a retest within 0.25 ATR that closes back on the breakout side | signal-defined | — | lift −1.7 to +1.4 (out-of-sample) | net R per trade −0.119 to −0.054 | bars | B34 |
| Pullback limit, fixed depth | limit at 2·s from the decision (B) | 79.6% (5m) | +$2.19 / oz on fills | filled signals −0.270 R vs random | −0.170 | ≤ 12 bars | QPEE-B §5 |
| Pullback limit, volatility depth | 0.5 ATR (C); 0.5σ√2 (G) | 20.9–43.1% | +$6.58 to +$8.11 / oz | filled signals −0.527 to −0.599 R | −0.062 to −0.128 | ≤ 12 bars | QPEE-B §5 |
| Pullback rejection / structure recovery | B34 G20 / G100 / G200 (EMA touch, close back); C (change of character) | signal-defined | — | lift −2.5 to +5.6, none significant | −0.130 to +0.039 | bars | B34 |
| Order-block retest | B2 OB_RETEST: first retest within 50 bars, no close through | signal-defined | — | z −1.55 to −0.16 | −0.048 to −0.134 per trade | bars | B2 / B2b |
| Liquidity sweep → reversal | SW1 R1, market entry 60 s after the sweep bar | 100% | — | +0.9 [−0.8, +2.5] (dev); validation FAIL | −0.111 | 60 s | QPEE-SW1 |
| Sweep → limit at the level | SW1 R2 | 67.7% | +1.4 s better (median) | −3.1 [−5.0, −1.2] | −0.189 | ≤ 60 min | QPEE-SW1 |
| Sweep → displacement confirmation | SW1 R3 | 45.1% | −3.8 s worse | +0.9 (dev) | −0.051 (its gain over R1 is abstention, +0.306 R) | ≤ 4 bars | QPEE-SW1 |
| Sweep → continuation | SW1 C1 | 47.0% | −3.7 s vs an immediate entry the same way | −2.1 | −0.066 | ≤ 4 bars | QPEE-SW1 |
| Breakout → continuation (stop order) | B37 Method E: stop at the 5m bar's extreme after a sweep | 4.8–5.3% | worse than market on the same signals (−0.053 / −0.101 R) | below random | −0.174 / −0.133 R per trade; **REJECTED** | ≤ 12 bars | B37 |
| Confirmation entry | 15m close $15 beyond the trigger | 166 of 604 setups (27%) | −0.302 R price term | 44.0% vs about 44% | −0.019 [−0.074, +0.036] | until confirmed | QPEE-B §6.1 |
| No trade | — | 0% | — | — | **0 R: better than every method** | — | B36 method H |

**Selection rule applied.** The directive says not to choose by historical win rate. The criterion is net R per signal, with missed orders counted.

**Result.**
- No method reaches a positive net R per signal on any dataset.
- Immediate market entry is the least-bad way to act on a signal: every alternative either adds a price cost or makes up for it only by not trading.
- Pullback limits improve the price on fills but lose more through adverse selection.
- **Optimal executable entry for a validated signal:** immediate market entry, filled at the next tick.
- **There is currently no validated signal to enter.**

## B. Risk geometry and sizing for the operator's trade

**Sizing rule** (registered, `quantum/research/qpee_formulas.py`): lots = floor(650 ÷ (100 × (stop + commission + stop slippage)) ÷ 0.01) × 0.01.

**Inputs:**
- reference price $4,000;
- commission 0.0016% of the opening value, $0.064 per oz (OBSERVED on 7 positions);
- stop slippage $0.19 (the worst of 5 OBSERVED stop fills);
- spread and entry slippage are inside the fill.

| Stop | Lots | Loss at the stop, incl. commission and slippage | Gross at +$10 / +$15 / +$20 | Random rate, +$15 first (no cost) | Break-even rate, +$15 (modelled cost) |
|---|---|---|---|---|---|
| $10 | 0.63 | $646 | $630 / $945 / $1,260 | 40.0% | 40.3% |
| **$13** | **0.49** | **$649** | **$490 / $735 / $980** | **46.4%** | **46.7%** |
| $15 | 0.42 | $641 | $420 / $630 / $840 | 50.0% | 50.3% |
| $20 | 0.32 | $648 | $320 / $480 / $640 | 57.1% | 57.3% |

The rate columns come from QPEE-A §2 (fixed dollars, levels from the fill).

**Observed versus assumed costs** (QPEE-A §1):

| Cost item | Status |
|---|---|
| Spread | 13 readings OBSERVED; the hourly profile is MODELLED |
| Commission | OBSERVED |
| Stop slippage | OBSERVED (n 5) |
| Entry slippage | ASSUMED $0.20 |
| Swap | DOCUMENTED, never observed |
| Requotes and latency | MISSING |

**Cost per trade:** $1.20 per oz, 0.090 R, about $58 at 0.49 lot. Closed before the rollover: $0.69 per oz.

**The stop must not be widened to raise the hit rate** (operator rule). A $135 stop gives 90% target-first at +$15 with no information at all (QPEE-A: 90.0% / 98.3%). At $650 maximum loss it pays about $72 per win and loses about $650 per loss, so it breaks even at 90% before cost and loses after it.

## C. The alert (directive §14): what each field can truthfully show today

| Field | Value supported by the evidence |
|---|---|
| Header | **XAUUSD QUANTUM — NO VALID SIGNAL = NO TRADE** |
| Direction | none validated |
| Market regime, macro trend, micro trend | can be displayed (the website computes them) as **information**; none has demonstrated predictive value (doc 5) |
| Order block context, volume confirmation, liquidity condition, breakout class, pullback status | information only: tested definitions are at random (docs 2–4, 7). There is no volume source for spot (doc 2). |
| Continuation / reversal probability | **UNVERIFIED.** No model beats the base rate (doc 6). |
| P(+$10 / +$15 / +$20 before a $13 stop) | **UNVERIFIED: geometric 56.5% / 46.4% / 39.4%** (no cost); executable 43.0% at +$15 and 34.2% at +$20 (QPEE-A) |
| Executable entry | the current ask (buy) / bid (sell), if a signal existed |
| Stop, targets, maximum loss | $13 stop, 0.49 lot at $4,000, loss at the stop about $649 including costs (§B) |
| Signal invalidation | — |
| Evidence sample size | per the documents above |
| Model confidence and calibration | **NOT CALIBRATED.** Brier skill about 0 (doc 9) |

The website's SETUP alerts already carry "information, not a confirmed signal" and their live record (`research/B16_RESULTS.md`). Production was not changed: it is frozen, and any change needs approval.
