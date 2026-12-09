# Step 4: entry-price and entry-timing research plans, and ranked priorities — PROPOSAL (2026-12-09)

Master research prompt, deliverables 4, 5 and 11.

**This is a written research proposal. Nothing in it has been run, and nothing runs without the operator's approval.**
- **Gate:** `CLAUDE.md` and `docs/DECISION_LOG.md` require an approved proposal before any new strategy test, parameter search or forward test. Execution data come first.
- **Constraints:** zero expenditure, no MetaApi, production at 8dd8f592, B36 / B37 frozen, Method E rejected.

## 0. The objective, stated so it cannot be gamed

**Objective.** An entry time and entry price, fixed **before** the outcome, from which a pre-registered target (+$15, preferred +$20) is reached **before** a pre-registered stop. The probability must be higher than matched random by more than the cost gap, and the net expectancy (R and $) must be positive after real costs.

**Why "maximise the probability" alone is not the objective.** The probability of target-first is set by the stop-to-target ratio: random entries give S / (S + T) (step 3 §1.2). Widening the stop raises it to any level and loses money. Every comparison is therefore made **at a fixed, pre-registered stop and target, against matched random at the same geometry**.

**The bar a candidate must clear** at the $13 stop:
- **+$15:** 50.7% or more, against 46.4% random.
- **+$20:** 43.2% or more, against 39.4% random.
- These are modelled costs. Measured costs (priority 1) may move them.

## 1. The framework: three components measured separately (prompt Part 7)

Every candidate signal is recorded from its **original timestamp**. For each one:
- **Timing and prices:**
  - signal time;
  - decision price (bid and ask when available);
  - proposed entry price;
  - executable price (when available);
  - entry delay.
- **Outcomes, against the random control:**
  - maximum adverse and maximum favourable movement before the target;
  - whether +$15 and +$20 were reached before the stop;
  - time to target and time to stop;
  - net outcome after costs;
  - the matched-random twin's outcome.

| Component | Question | Measure | Control | Trap it avoids |
|---|---|---|---|---|
| **Direction** | Is the next meaningful move up or down? | symmetric race: P(±$X first in the called direction), X = 15 and 20 | 50%, and matched random by stratum | a win rate inflated by an asymmetric stop |
| **Entry price** | Given the direction, is there a price where the adverse movement is smaller and the target is likelier? | fill probability within a fixed window; adverse excursion from the fill vs from the decision price; target-first **per fill** and **per signal (missed = 0)**; **fill quality = method minus market on the same signals**; result against NO TRADE | market entry at the next open on the same signals; NO TRADE | **selectivity mistaken for better prices** (Method E, B37) |
| **Entry timing** | Is the signal early, confirmed or late? | outcome against delay (0, 5, 15, 30, 60 min) with levels (a) anchored to the trigger and (b) recomputed from the actual entry; the share of moves completed before entry (the opportunity cost of waiting) | the same signal entered at once | waiting that only filters (B25, B30) |

**Rules for all three:**
- Day-clustered intervals.
- Holm across the pre-registered family.
- Each component reported **before** any combination.
- No subgroup selected after the outcome.

## 2. Ranked research priorities (deliverable 11)

| Rank | Work | Verified facts behind it | Hypothesis | Missing evidence | Rejected approaches | Next validation step | Cost | Approval |
|---|---|---|---|---|---|---|---|---|
| **1** | **Execution-data truth**: the MT5 desktop exports (ticks, M1 with spread, deals and orders, Journal) and the official release calendar | Cost per trade is 0.05–0.13 R at a $13 stop, larger than any lift measured. Only 13 spread readings and 5 stop fills are observed; entry slippage is assumed (step 2). | H-X1–H-X3 (step 2 §4) | the exports; the two calendar hosts | MetaApi until its zero cost is confirmed; any paid vendor | `execution_costs.py` aggregates, compared with the modelled costs | 0 | the operator's action, then a review |
| **2** | **Cost–geometry map** (descriptive, like BASE-RATES): for each stop of $8–20 and each target of $15 / $20, by session, the no-edge rate, the break-even rate after **measured** costs, and the lift a rule would need | The geometry holds within ~1 point (BASE-RATES, B33) | Some sessions and geometries need a markedly smaller lift than others | priority 1's measured costs (a draft with modelled costs is possible now) | selecting a geometry by its past hit rate | a registration as a **descriptive measurement**: no rule, filter or threshold is selected | 0 | a short registration, approved first |
| **3** | **The three-component decomposition** of the signals already tested (engine H4 forward ledger, B16 / B21 levels, B36 entry methods) | B37 showed one component (selectivity) masquerading as another (price) | Some existing signal has price or timing quality even though its direction is random | none: existing data and records | treating it as a new strategy; re-tuning a rejected method | descriptive registration; outcomes on read data can only **reject** | 0 | registration, approved first |
| **4** | **Tick-level microstructure** (HS-1): sweep-reversal and point-process intensity at seconds | Vendor mid bars missed a broker stop by $1.94 (n = 1); order flow at the 1-hour scale gave no edge (B5) | Direction information exists at seconds that 5-minute bars hide | tick data (R-A for recent months; R-E Dukascopy on the operator's PC for history) | the 1-hour order-flow proxies (B5) | register on the first part of the tick span; test once on the later part; forward only after a pass | 0 | registration, approved first; data access first |
| **5** | **A forward test of at most one candidate** | No historical candidate shows a lift as large as the cost gap. The best near misses are +1 to +4 points and inconsistent across periods (step 3). A forward verdict on +4 points needs about 708 trading days. | — | a candidate worth the time | forward-testing a near miss in the hope it improves; raising the trade frequency to gain sample | **not proposed now**: the threshold is a historical lift at or above the cost gap on read data, then a registered forward test sized by the power calculation | 0 (uses the free stored bars) | a separate proposal |
| — | **Infrastructure note** (not research): sweep and breakout records are capped at 300, and 285 breakout events are held | audit pack GA-03; step 1 | — | — | — | a durability fix is a **production change** | — | separate approval |

**Not proposed: the rejected or exhausted lines.**
- Method E, the multi-bot ensemble, and more indicators or features on 5m–4h bars. B1–B37 tested EMA, VWAP, Bollinger, ATR, RSI and momentum, structure (BOS, CHoCH, MSS), liquidity sweeps, FVG and order blocks, and multi-timeframe alignment.
- Calibrated machine learning on the same inputs (B22, B34, B35).
- Waiting or confirmation rules (B19, B25, B30).
- Wider stops to raise the hit rate.

## 3. Entry-price research plan (deliverable 4)

| Item | Plan |
|---|---|
| Question | Does any objective, pre-outcome price rule (limit at a structure level, a volatility-scaled pullback, a liquidity level) give better fills **on the same signals** than market entry, after real bid / ask? |
| Verified so far | B36 / B37 on modelled bid / ask, three findings: **pullback limits (B, C, G)** filled at better prices (fill quality +0.13 to +0.38 R), but the signals they missed were the market entry's winners (adverse selection), so every method stayed below 0 R per signal. **Stop-entry E** filled worse (−0.05 / −0.10 R). **Every method** was below NO TRADE. |
| Hypothesis | The **adverse-selection cost** measured on mid bars is smaller (or larger) with real ticks, because limit fills depend on the bid / ask touch. |
| Data | Real ticks (priority 1); history beyond the tick span stays modelled. |
| Measures | Component 2 of §1: per fill, per signal, against market on the same signals, against NO TRADE, and fill-quality and missed-signal terms with intervals. |
| Pass rule (proposed) | Fill quality > 0 **and** net R per signal > 0 against NO TRADE, both with day-clustered lower bounds above 0, on data after the registration date. |
| Limitation | Few months of broker ticks give few signals. The power must be computed before any test. |

## 4. Entry-timing research plan (deliverable 5)

| Item | Plan |
|---|---|
| Question | Is there an observable state at which entering is **early** (the move has not started), **confirmed**, or **late** (part of the target distance is already used up)? Does any timing classification change the net outcome? |
| Verified so far | Delays of 0–60 minutes, retests, 5m confirmation and stop orders changed nothing (B25). Waiting for a $10 / $15 / $20 move changed nothing out of sample (B30). With levels fixed at the trigger, confirmation leaves too little room. The optional-stopping theorem predicts this for an unpredictable price. |
| Hypothesis | Timing matters only through **cost and room**: e.g. a spread-aware entry, or a minimum remaining distance to the target. Not through direction. |
| Data | Existing bars for the descriptive part (rejection only); measured spreads for the cost part. |
| Measures | Component 3 of §1, including the opportunity cost of waiting (moves completed before entry) and the share of signals that become unexecutable. |
| Pass rule (proposed) | As §3, on data after the registration date. |
| Limitation | The existing evidence predicts a null. The study's main value is measuring cost and room, not finding direction. |

## 5. What the operational system should say today (prompt Part 8)

**No signal has passed validation, so every state is NO TRADE.** "Confirmed BUY / SELL" cannot be shown until a candidate passes §2's gates and a registered forward test.

The funded account's evaluation rules (daily and maximum loss) are FundedNext's published rules. They are **not verified** here; compatibility with them is checked when a candidate exists.

## 6. Decisions requested

1. **Priority 1:** the operator's MT5 desktop exports (R-A) and allowing `www.bls.gov` / `www.federalreserve.gov` (R-D).
2. **Priorities 2 and 3:** approval to write their **descriptive registrations**. No strategy is selected, nothing is run until each registration is approved, and both use existing data at zero cost.
3. **MetaApi** stays unexecuted until official evidence shows the account-listing request is free.
