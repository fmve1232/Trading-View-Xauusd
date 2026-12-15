# Proposal QPEE-TF1: does tick flow at the alert bar raise the share of alerts that reach the target before the stop?

**Status: PROPOSAL, NOT APPROVED, NOT RUN** (written 2026-12-14). No data has been read for it and no code exists.

**Operator's request, 2026-12-14.**
- *"Site is now reading the tick data as well. Can we improve the accuracy?"*
- Asked whether they meant the footprint itself (1) or the alerts (2), they answered *"2"*.

**The standing rule (`docs/DECISION_LOG.md`).**
- NO VALIDATED EDGE = NO TRADE.
- No new strategy, bot, parameter search or forward recorder starts without a written proposal the operator approves.
- This document is that proposal.
- **Nothing in the alerts changes because of it.** That needs both phases below to pass and a separate approval.

## 1. What is already known

| Evidence | What it found | Bearing on this question |
|---|---|---|
| **B5** (2026-11-01, `research/B5_DEVELOPMENT_RESULTS.md`) | 74.5 million real COMEX gold-futures trades with aggressor side (2020-01 to 2023-01), on 15-minute bars, against −$10 / +$10 / +$15 / +$20 races.<br>All 18 trials rejected. Out-of-fold AUC 0.50 on 110,858 decisions; best +$10 rate 52.0% vs 49.8% random.<br>After the strongest hour of buying, price drifts down about $0.3, under a fifth of the cost. | Real order flow, not a proxy, carried **no information** at the 1-hour horizon on **every bar**. |
| **Order-flow literature** (`research/ORDER_FLOW_RESEARCH.md` §2) | Order-flow imbalance explains price **at the same time** and predicts about two price changes ahead, then decays. | Our target needs about an hour. |
| **QPEE-SW1, -NR1, -LB1** (2026-12-12, HistData ticks 2010–2019) | Sweeps of day / week / month / swing levels are at random. Breakouts are at random or worse (LB1 test years: −9.1 points). | The alert families themselves have no edge. A filter would have to create one. |
| **The site's footprint** (2026-12-13/14) | Up-ticks and down-ticks per price level, from the operator's MT5 through the relay: a PROXY (quote changes classed by the tick rule), not orders. | The data the alerts would use, but only 12 hours are kept. There is no history to test on. |

**The question no study has answered.** B5 tested order flow on every bar. It never asked whether the flow **inside the bar that triggers a sweep or breakout alert** separates the alerts that work from those that fail. Two ideas from footprint trading are specific to those bars:
- **Trapped flow** at a swept level: heavy selling below a low that price then closes back above.
- **Committed flow** behind a breakout.

**Honest expectation.** Given B5 and the literature, the most likely result is *no tick-flow edge*. The study is worth running because it is $0, it is one run on data already cached, and it settles the question for the operator's alerts specifically.

## 2. Two phases

| Phase | Data | What it can conclude |
|---|---|---|
| **1. Historical** (this proposal) | HistData XAUUSD ticks 2010–2019 (bid / ask, no sizes), the GitHub Actions cache used by QPEE-SW1 / -NR1 / -LB1 | Either NO TICK-FLOW EDGE (stop), or PROMISING ON READ DATA, which then needs Phase 2.<br>These years' prices and the base events' outcomes were read by SW1 / NR1 / LB1. No tick-flow feature has ever been computed on them, so the filters are new, but the data is not unseen. |
| **2. Forward** (only after a Phase 1 pass, **separately proposed and approved**) | The operator's own broker ticks through the Expert Advisor, from the approval date, on the **live** sweep and breakout alerts | The only clean test. Data never seen, the feed the alerts would actually use, the alerts the phone actually gets. |

## 3. Phase 1 design (fixed before any data is read)

### 3.1 Events, entries, exits, costs and control: QPEE-LB1 unchanged

Reused from `research/registrations/QPEE-LB1.json` and its code (`quantum/research/qpee_lb1.py`), so nothing new is chosen here:
- **Events.** LB1's sweeps and breakouts of PDH / PDL, PWH / PWL, PMH / PML and 1-hour swing highs and lows, on 15-minute mid bars, with SW1's exclusions.
  - Decision time t0 = the event bar's close; direction d.
  - These are the historical stand-in for the phone's sweep and breakout alerts. The phone's own detectors (`quantum/sweeps.py`, `quantum/breakouts.py`) use other level sets, which is why Phase 2 tests the live alerts themselves.
  - LB1 found about 2,130 sweeps and 2,600 breakouts kept over 2010–2019.
- **Entries.**
  - Sweeps: **R1**, market in d at the first tick at or after t0 + 60 s, with SW1's structural stop (beyond the wick by 0.5 s, at least 5 s; above 30 s = NOT TAKEN).
  - Breakouts: **E0**, market in d at t0 + 60 s, stop 13 s.
- **Units.** s = price / 3,600 at the event bar's close (today's dollars at the event's price).
- **Exits.**
  - Tick-resolved race over 24 trading hours.
  - Targets **+10 s** (decides: the operator's minimum), +15 s and +20 s (reported).
  - TIMEOUT is excluded from target-first.
- **Costs and sizing.**
  - Today's FundedNext cost: spread 0.37 / 0.50 / 0.80 by UTC hour, commission 0.0016%, swap −1.07 / −0.47 with Wednesday ×3, all × s.
  - Size so the stop loses $650 including cost; R = $650.
- **Control.** SW1's matched random entries at each fill:
  - same direction, stop, targets, delay and cost;
  - same ISO week, other days;
  - clock time ±60 min (else ±120);
  - same volatility tercile.

### 3.2 Tick flow inside the event bar (the only new part)

- **Ticks.** HistData bid / ask; mid = (bid + ask) / 2.
- **Tick rule.** Exactly as the site's footprint (`mt5/XAU_Footprint_Sender.mq5`, `quantum/mt5.py` `footprint()`):
  - a mid above the previous one = up-tick;
  - below = down-tick;
  - unchanged = the last direction.
  - The rule runs through the day from its first tick.
- **No look-ahead.** Every feature uses only ticks **strictly before t0**. A test checks this.

| Feature | Definition | Missing when |
|---|---|---|
| **Fd** (bar flow, in d) | d × (up − dn) / (up + dn) over the event bar | fewer than 20 ticks in the bar |
| **Fw** (flow beyond the swept level, against d) | −d × (up − dn) / (up + dn) over the bar's ticks whose mid is beyond L (above L for a swept high, below for a swept low) | fewer than 5 such ticks |
| **Fl** (flow in the last 5 minutes, in d) | d × (up − dn) / (up + dn) over ticks in [t0 − 300 s, t0) | fewer than 5 ticks |
| **N** (activity) | ticks in the event bar / median ticks in the same 15-minute clock slot over the previous 20 trading days | fewer than 10 earlier days with ticks in that slot |

A missing feature means the filter says **no**. It is counted, never imputed.

### 3.3 The four filters

Each uses signs and one ratio, so **no threshold is fitted** and there is no development partition.

| ID | Family | Keep the alert when | Idea |
|---|---|---|---|
| **TF-S1** | sweeps (R1) | Fw > 0 | the flow beyond the level ran against the reversal: traders trapped there |
| **TF-S2** | sweeps (R1) | Fl > 0 | the flow had already turned in d before the close |
| **TF-B1** | breakouts (E0) | Fd > 0 | the bar's flow agrees with the breakout |
| **TF-B2** | breakouts (E0) | Fd > 0 and N > 1 | agreeing flow on above-normal activity |

### 3.4 Pass rule, statistics and power

- **One family of four. Each filter passes on +10 s only if all three hold:**
  1. the kept alerts beat matched random entries: lift > 0 with Holm-adjusted one-sided p < 0.05;
  2. the day-cluster lower 95% bound of net R per trade, at today's cost, is above 0;
  3. at least 300 decided trades. Fewer = INSUFFICIENT.
- **Reported beside each filter, deciding nothing:**
  - the lift of the kept alerts over the alerts it drops;
  - the unfiltered family;
  - +15 s and +20 s;
  - the minimum detectable lift.
- **Statistics.** As LB1: day clusters on the New York trading day, 10,000 bootstrap resamples, seed 20261210 (`qpee_stats`).
- **Power.** A sign filter keeps about half, so roughly 1,000 sweeps, 1,300 breakouts and 650 for TF-B2. At a 45% base rate, the lift detectable with 80% power at the strictest Holm level (one-sided 1.25%) is about:

  | Filter | Kept trades (approx.) | Detectable lift |
  |---|---|---|
  | TF-S1, TF-S2 | 1,000 | 4.8 points |
  | TF-B1 | 1,300 | 4.3 points |
  | TF-B2 | 650 | 6.0 points |

  For scale, B5's best rule was +2.2 points with real order flow.
- **Verdict wording.**
  - A filter that passes is **PROMISING ON READ DATA**, and only a Phase 2 forward test can make it a candidate.
  - If none passes: **NO TICK-FLOW EDGE**.
- **No rescue.** Each year is read once, and nothing changes after outcomes. A bug found after the run is fixed in a dated amendment, and the run is repeated in full; both runs are kept.

## 4. Phase 2, only if a Phase 1 filter passes (outline; its own proposal and approval)

- **Setup.**
  - The Expert Advisor runs on the MT5 logged into the operator's **trading broker**. Today it is a MetaQuotes demo feed.
  - A forward recorder keeps the 5-minute footprints and the live alerts' outcomes beyond the relay's 12 hours. This recorder needs its own approval.
- **Test.**
  - The frozen filter(s) are applied silently to the live sweep and breakout alerts. The phone gets no change.
  - Same pass rule, with at least 100 decided kept alerts, capped at six months.
  - Expected pace: roughly 2–3 kept alerts a day, so about two months.

## 5. What does not change

- The alerts, the engine, the freeze key, the Pine files, the B36 / B37 records and the forward tests.
- NO VALIDATED EDGE = NO TRADE stands.
- **Cost: $0.** HistData cache and GitHub Actions on the public repository. No paid service.
- **Data rules.** Raw ticks never enter the repository. Only aggregate results go to `research/results/`.

## 6. Order of work after approval

1. **Registration.** `research/registrations/QPEE-TF1.json` fixes everything in §3. It is committed and pushed before any code.
2. **Code and tests.** `quantum/research/qpee_tf1.py` reuses `qpee_lb1` (events, entries, exits, control) and adds §3.2–3.4. Tests on synthetic ticks cover:
   - no look-ahead;
   - the tick rule equal to `quantum/mt5.py` `footprint()`;
   - every feature's missing rule;
   - the filters and Holm.

   A mutation test checks that the tests catch errors. Then commit.
3. **One run** on GitHub Actions, on the HistData cache. If the cache has expired, the same job downloads HistData again, one file at a time.
4. **Results** go to `research/results/qpee_tf1.json`, `research/trials.jsonl` (four lines) and `docs/qpee/TF1_RESULTS.md`. A decision log entry records the verdict.
