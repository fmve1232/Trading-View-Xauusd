# QPEE Phase 2 — Study A and Study B methodologies (for approval, 2026-12-10)

**Status: methodology only.**
- Nothing in this document has been run, and no outcome of either study has been read.
- The record counts below come from schema and inventory checks only.
- Production, the Pine files (v32 frozen, v110 display), B15 / B9, the alerts, the ledgers, B36 / B37 and the freeze key stay untouched.
- All work stays on branch `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-qpee`.

**Operator instruction (Phase 2 brief, 2026-12-10).**
- FundedNext Stellar 2-Step is the only execution-cost reference.
- Studies A and B are conditionally approved as **descriptive** research.
- Present both methodologies; execute nothing until both are approved.

---

## 0. Rules common to both studies

### 0.1 Data sources

Every source is pinned to a commit before the run and hashed in the results file.

| Source | Content used | Pinned at |
|---|---|---|
| `research-data` branch | `TD_XAU_USD_5min`: Twelve Data XAU/USD mid, 2020-03-16 01:10 → 2026-11-18 21:40, 509,379 bars, volume 0 in every row | `48fd0f87` (snapshot of 2026-12-03) |
| `market-data` branch | `XAU_USD_5m` after 2026-11-18 21:40 (Twelve Data mid); `GC_F_5m` (COMEX volume proxy, from 2026-07-17) | the head at the start of the run |
| `forward-ledger` branch | `holdout/<tf>_<arm>.json` (current key), `holdout/archive/<tf>_<arm>.json` (earlier keys), `trade_diag/*.jsonl` (G4 per-trade diagnostics), `research_forward/CONFIRM-LIVE.json`, `CONFIRM-EVENTS.jsonl`, `B9-GRAB-FWD.json`, `B15e-ENGINE-FWD.json` | the head at the start of the run; records closing after the pin are excluded |
| Committed results (read only) | `research/results/base_rates_2026-12-03.json`, `b33_2026-12-02.json`, `b34_2026-12-02.json`, `b36_2026-12-07.json`, `b37_2026-12-08.json` | this branch |
| Execution evidence | `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §1 and §7: aggregates from the operator's MT5 screens. The raw files are not in the repository and are not needed. | this branch |
| FundedNext official pages | metals commission schedule; Stellar 2-Step challenge and funded conditions; swap; server time | fetched at the run (zero cost), cited with URL and date; if unreachable, **NOT VERIFIED** |

### 0.2 Conventions

These are inherited unchanged, so the results stay comparable with B33–B37 and G4.
- The race runs on 5-minute mid bars.
- A bar touching both stop and target counts as the **stop**.
- A bar that opens beyond a level fills at its open.
- Times are UTC. The broker's server clock is UTC+2 in winter (OBSERVED) and UTC+3 during US daylight saving (PUBLISHED).

**Price scale.**
- B33–B37 and BASE-RATES scale every level by s = price / 3600.
- The operator's objective is in **fixed dollars**: +$15 and +$20.
- Study A therefore runs the scaled geometry **only** to reproduce the recorded figures. Every new table is in fixed dollars and labelled as such.

### 0.3 Evidence labels on every number

| Label | Meaning |
|---|---|
| **OBSERVED** | read from the broker's own record (MT5 screen, deal history) |
| **DOCUMENTED** | the account's symbol specification |
| **PUBLISHED** | FundedNext's official pages |
| **MODELLED** | calculated from observed inputs (for example a spread profile from 13 readings) |
| **ASSUMED** | no observation exists |
| **MISSING** | the record does not exist |

- Reference prices (Twelve Data mid) are always labelled as such and never presented as executable broker prices.
- Modelled bid/ask is always labelled MODELLED.

### 0.4 Statistics

- **Rates:** Wilson 95% intervals.
- **Differences, R and $:** a bootstrap clustered by New York trading day (10,000 resamples, fixed seed, recorded).
- **Multiple tests:** Holm within each family declared below.
- **Sample size:** every table gives n decided, n timed-out and n trading days.
- **Small strata:** fewer than 30 decided trades or fewer than 10 trading days is reported as **INSUFFICIENT**, with no rate claim.

### 0.5 What the data can and cannot show

- **Historical data (2020-03 → 2026-12-02) has been read by earlier registrations.** Every result on it is **DESCRIPTIVE: read data, can reject, cannot validate**.
- Records after 2026-12-02 are reported separately as **fresh**, without any claim.
- **Nothing is selected.** No stop, target, filter, threshold, session or rule is chosen from either study. Grids are reported in full in a fixed order.

### 0.6 Files

All are created only after approval, in this order:
1. Registrations `research/registrations/QPEE-A.json` and `QPEE-B.json`: this document's definitions, frozen. Committed and pushed **before** any code reads an outcome.
2. Code `quantum/research/qpee_a.py` and `qpee_b.py`, research only. They reuse `b32.race`, `b33.load`, `b36.Sim`, `base_rates.measure` and `quantum/trade_diag.py` functions **unchanged**.
3. Tests:
   - no look-ahead;
   - every formula worked by hand;
   - the reproduction checks in A-1;
   - production never imports the new code (`tests/test_integrity.py`).
4. Results `research/results/qpee_a_<date>.json` and `qpee_b_<date>.json`; reports `docs/qpee/STUDY_A_RESULTS.md` and `STUDY_B_RESULTS.md`.
5. Trial-log lines in `research/trials.jsonl`, marked `descriptive`. The multiplicity count stays honest.

### 0.7 Integrity checks run before either study

| Check | How | Reported |
|---|---|---|
| Timestamp alignment | UTC throughout. Ledger `entry_time` is the signal bar's open label and the fill is its close (G4 convention). MT5 times are converted at the observed offset. | mismatches listed |
| Completeness | gaps over 5 minutes inside the trading week, against the daily maintenance break; days missing | count and list |
| Market closures | `sources.trading_week_only`; reopening bars flagged as in `reopen_check.py` | count |
| Bid/ask availability | none in any stored series | MISSING |
| Spread records | 13 readings | OBSERVED, readings only |
| Execution records | 7 positions, 12 fills | OBSERVED aggregates |
| Feed delay | ledger `recorded_utc` against the bar close | distribution |
| Duplicates and conflicts | trade key and SHA-256 per G4 record; `trade_diag_check.py` recomputation | count |

---

## Study A — Cost-and-Geometry Map

**Questions it answers:** Q2 (cost share of losses), Q3 (the entry improvement needed to break even); part of Q9 and Q10.

### A.1 FundedNext Stellar 2-Step cost inputs: what exists

| Cost item | Evidence today | Label | How Study A uses it |
|---|---|---|---|
| Spread | 13 readings: London / New York $0.37, 0.38, 0.38; Asia 6 readings, median $0.50; New York close $0.80 (×4) | OBSERVED (readings, not a distribution) | hour profile 22–07 UTC $0.50, 07–20 $0.37, 20–22 $0.80 (the B36 profile): **MODELLED** |
| Opening commission | 0.0016% of the opening value, on the entry deal; equal to the cent on all 7 positions | OBSERVED + DOCUMENTED | per oz c = 0.000016 × P ($0.061 at P = $3,814) |
| Closing commission | none charged at the close on all 7 positions | OBSERVED | 0 |
| Official schedule | 0.0016% for Stellar metals | PUBLISHED: re-fetched at the run | the official page against the 7 observed deals |
| Challenge vs funded | not established | **NOT VERIFIED** until an official page states it | reported as a limitation if no source |
| Entry slippage | no requested prices recorded | **MISSING** | scenarios 0 / 0.20 (B36's ASSUMED value) / 0.40 |
| Stop slippage | 5 fills: $0.00, 0.02, 0.02, 0.07, 0.19 | OBSERVED (n = 5) | 0.07 (B36) and the observed maximum 0.19 |
| Target fills | 1 fill, at the level | OBSERVED (n = 1) | 0 |
| Swap | long −$1.07, short −$0.47 per oz per night; ×3 on Wednesday | DOCUMENTED, never OBSERVED | applied to races held over the broker's daily rollover (server midnight: 22:00 UTC in winter, 21:00 UTC in summer) |
| Execution prices | 12 fills; 11 within $0.60 of the vendor's 5-minute bar at UTC+2; one stop fill $1.94 beyond it | OBSERVED | reported; a bias of mid-bar stop races is stated |
| Rejections, requotes, latency | Journal not exported | **MISSING** | limitation |

**Cost scenarios.** These are fixed now and are not chosen after the results.

| Scenario | Spread | Entry slip | Stop slip | Commission | Swap |
|---|---|---|---|---|---|
| C0 gross | 0 | 0 | 0 | 0 | 0 |
| C1 observed-only | hour profile | 0 | 0.07 | 0.0016% | yes |
| C2 B36 registered | hour profile | 0.20 | 0.07 | 0.0016% | yes |
| C3 stress | hour profile × 2 | 0.40 | 0.19 | 0.0016% | yes |
| Engine D-20 (reference only) | 0.37 | 0.20 | — | $6 per lot | — |

### A.2 Formulas

**Notation.**
- P is the price.
- d = +1 for a buy and −1 for a sell.
- S is the stop distance and T the target distance, in $.
- s is the spread, σᵢ the entry slippage, σₛ the stop slippage.
- c = 0.000016 × P is the commission per oz.
- w is the swap per oz (by direction × nights).
- m₀ is the mid at the next 5-minute open.

**Executable entry (MODELLED).**
- E = m₀ + d · (s/2 + σᵢ).
- Stop and target are anchored to E, as the operator sets them in MT5: SL = E − dS, TP = E + dT.
- MT5 closes a buy on the **bid** and a sell on the **ask**. On mid prices, the buy's target therefore needs a mid move of T + s + σᵢ, and its stop is hit after a mid move of S − s − σᵢ.

**No-edge rates** (driftless market, decided races):
- mid: p₀ = S / (S + T) (the BASE-RATES / B33 null);
- executable: p₀ₑ = (S − s − σᵢ) / (S + T);
- the spread and entry slippage alone cost (s + σᵢ) / (S + T) of probability.

**Payoff per oz:**
- win = T − c + w;
- loss = −(S + σₛ) − c + w;
- timeout = d · (executable exit at the horizon − E) − c + w.

**Size: the registered $650 rule.**
- lots = ⌊650 / (100 × (S + c + σₛ)) / 0.01⌋ × 0.01, with a minimum of 0.01 and a maximum of 50.
- R = $650. Net R = lots × 100 × payoff per oz / 650.

**Break-even** (decided trades, swap aside):
- p* = (S + σₛ + c) / (S + T + σₛ).
- Required lift over the executable null: p* − p₀ₑ. Over the mid null: p* − p₀.

**Expectancy and profit factor:**
- E[R] = p·R_win + q·R_loss + u·R_timeout, where p, q, u are the measured shares.
- PF = Σ wins / |Σ losses|.

**The entry improvement needed to break even (Q3).**
- In a driftless market the expected exit price equals the decision mid (optional stopping). A fill Δ better than the decision mid is therefore worth exactly Δ per oz, whatever the stop and target.
- Break-even needs Δ* = s + σᵢ + σₛ·q + c − w̄ per oz, on average, **without adverse selection**: the full round-trip cost.
- Study A reports Δ* in $ and in R for each scenario, and the measured gap between the closed form and the measured races.

### A.3 Samples

| Part | Sample | Purpose |
|---|---|---|
| **A-1 Reproduction** | BASE-RATES exactly as registered: every 12th 5-minute bar after the 30-day warm-up, both directions, next-open fill, SL 13 × s, TP {10, 13, 15, 20} × s, 288-bar horizon, ambiguous bar = stop; research-data 5-minute bars plus the store's bars after 2026-11-18 21:40, cut at the recorded last bar | **Pass** if the data hash equals the recorded `data_hash` and the pooled rate equals 46.35% at +$15 (n 76,256). Otherwise: "not reproducible from the records", with the difference. |
| **A-1b** | B34 K_30m: +4.1 points, Holm p 0.073 | Read from `b34_2026-12-02.json`. Re-computed with the frozen B34 code only if the data hash matches. No definition is changed. |
| **A-2 Fixed-dollar null map** | The same entry times and directions as A-1. Fixed-dollar S ∈ {8, 10, 13, 15, 20, 30} and T ∈ {15, 20}, plus S ∈ {90, 135} to show what 90% costs. Scenarios C0–C3. Horizon 24 h, plus the share of races still open at 24 h. | The relation of stop distance, target, cost and target-first probability. Pooled, by partition, by year, and by session (Asia 22–07, London 07–12, overlap 12–16, New York 16–20, late 20–22 UTC). |
| **A-3 Engine setups at their own stops** | Every closed forward trade with a G4 record (1,570 records from 2026-11-05; 1,396 of them H4 arms). Earlier ledger trades (2026-10-12 → 11-04) are recomputed with the G4 functions unchanged and labelled **recomputed**. | Geometry and cost per real setup: entry, SL, TP1 / TP2, S, T, R:R from the fill, MFE / MAE, time to target / stop, re-priced under C1–C3. **Own recorded stops only; no stop is changed.** |
| **A-4 Actual executions** | The 7 positions (12 fills) in `EXECUTION_DATA_REQUIREMENTS.md` §7 | Commission against the official schedule; observed slippage; broker against vendor. n is stated, with no generalisation. |

### A.4 Measures per cell

- p(TP first), p(SL first), p(neither within the horizon), each with Wilson 95%.
- The closed-form p₀ and p₀ₑ beside them.
- MFE and MAE in $: median, interquartile range, 90th percentile.
- Time to TP and time to SL: median and interquartile range.
- Lots, $ won at +$15 / +$20, $ lost at the stop.
- Net R per trade, profit factor, p*, required lift, Δ*.

**Sensitivity.** One input changes at a time, around C2:
- spread × {0.5, 1, 1.5, 2};
- entry slip {0, 0.10, 0.20, 0.40};
- stop slip {0, 0.07, 0.19};
- commission ± 50%;
- swap on / off;
- price level {2,000, 3,000, 4,000} (commission scales with price).

### A.5 Report structure

`docs/qpee/STUDY_A_RESULTS.md` will have these sections:
1. Actual cost breakdown, every item labelled.
2. Entry, stop and target geometry: A-3 per arm and timeframe.
3. Target-first probabilities: the A-2 map and the A-1 reproduction.
4. Cost-adjusted expectancy.
5. Break-even probability, required lift and Δ*.
6. Sensitivity.
7. Missing execution data and its effect on each number.
8. Statistical limitations.

### A.6 Known limitations, stated now

- Mid prices only; bid/ask is MODELLED from 13 readings.
- The order of stop and target inside a 5-minute bar is unknown (ambiguous = stop).
- The broker's extremes can exceed the vendor's bars (one stop fill, $1.94).
- Hourly entries overlap, so the intervals are clustered by day.
- Historical periods are read.

---

## Study B — Four-Part Performance Breakdown

**Questions it answers:** Q1, Q4, Q5, Q6, Q7, Q8; with Study A, Q9 and Q10.

**What already exists, and what is new.**
- Earlier diagnoses covered H4's losses on their own windows:
  - `research/03_CURRENT_35_PERCENT_PERFORMANCE_ROOT_CAUSE.md` (15m, 2026-08-05 → 10-30, before the forward ledgers): no directional information, churn from flips, costs;
  - `docs/final_audit/H4_FORWARD_DIAGNOSIS.md`: the 15 Nov key's forward record to 26 Nov.
- Study B **first reproduces their headline figures on their own records** as a consistency check.
- What is new:
  - one four-part attribution over **all** forward records, by engine key, including the trades after 26 Nov not yet diagnosed;
  - FundedNext costs;
  - the B37 price / abstention identity applied to the engine's signals;
  - the confirm panel's confirmed and rejected setups.

### B.0 Populations (declared now)

| Population | Records (inventory, outcomes not read) | Role |
|---|---|---|
| **P1 Engine H4 forward trades** (primary) | closed ledger records 2026-10-12 → pin: 5m 2,015, 15m 669, 30m 220, 1h 173, 4h 56 (eight engine keys; current key `744b1af2…` since 2026-12-03); G4 records cover 2026-11-05 onward | all four parts, by timeframe and by key |
| **P1b Other arms** (treatment, challenger, control, H2, H3, H5, H6) | 0–45 records per arm and timeframe | listed with n only; pooled where under 30 |
| **P2 Confirm panel** (B19 rule F0 / E1 / S13, live) | 602 setups: CONFIRMED 164, INVALIDATED 374, EXPIRED 64 | Part 3 (confirmation against immediate entry) and Part 4 (eligible against rejected) |
| **P3 B9-GRAB-FWD; B15e-ENGINE-FWD** | 38; 7 | n and fields only: too small for inference |
| **P4 Recorded references** | B36 arm 1 (engine signals from B34: 220 decided), B36 entry methods, B37 identity | cited, **not re-run** (frozen) |
| **P5 The operator's executions** | 7 positions | actual-price comparison, aggregates only |

**Expected resolution.**
- P1 covers about 43 trading days.
- Using B36's within-day intraclass correlation of 0.177, 5m H4 (about 47 trades a day) has an effective sample of about 220. The smallest detectable lift is then about **8–9 points**; 15m is similar.
- Smaller effects will read as "not demonstrated", not "absent".

### B.1 Part 1: direction

| Measure | Definition | Control |
|---|---|---|
| Directional accuracy | symmetric race: +X before −X in the called direction, X ∈ {10, 15, 20}, from the fill | 50%, and **matched random**: the same direction, time of day ±60 min, volatility tercile (ATR percentile), same calendar week, on other days |
| Direction at fixed horizons | sign of the mid change at 15 min, 1 h, 4 h, 24 h | 50% and matched random |
| Target-first at the own stop | +$15 / +$20 before the recorded stop (G4 `race`) | p₀ = S / (S + T) at each trade's own S, and matched random at the same S |

- **Strata (declared):** BUY / SELL, session, ledger `regime`, volatility tercile, engine key.
- **Family:** 3 X values × 2 controls per timeframe; Holm.
- **Classification:**
  - *direction-informative* if the lower bound exceeds both 50% and matched random;
  - *direction-adverse* if the upper bound is below 50%;
  - otherwise *no directional information demonstrated*.

### B.2 Part 2: timing

| Measure | Definition |
|---|---|
| Immediate adverse move | MAE in the first 15 / 30 / 60 min after the fill, in $ and as a share of S; share of trades reaching −0.5 S before +$5 |
| Time to favourable move | time from the fill to the first +$5 / +$10 / +$15 |
| Entry delay | signal close against fill; G4 `next_open` distance |
| Signal deterioration | share of trades the engine closes by a FLIP within 1 / 3 / 6 bars, and their outcomes |
| MFE / MAE order | whether the MAE came before the MFE |
| **Delay counterfactual** (available in real time) | market entry at the signal close + 0 / 5 / 15 / 30 / 60 min: (a) levels re-anchored to the delayed fill; (b) levels kept at the original prices. Signals whose stop or target was hit before the delayed entry are **missed** (0 R). Also reported: the share of the move completed before entry. |

- **Earlier entry is not tested.** No entry before the signal's close can be built without future information.
- **Family:** 4 delays × 2 anchors × 2 targets. Holm on net R per signal against the immediate entry.
- **Prior evidence:** B25 and B30 found no delay that helps. The optional-stopping theorem predicts this for an unpredictable price.

### B.3 Part 3: entry price

**Prices compared per signal:**
1. The signal price: the decision close, vendor mid.
2. The executable price: next open ± (spread/2 + entry slip). **MODELLED**; no historical bid/ask exists.
3. **Actual MT5 fills**: only for the operator's 7 positions (P5).
4. The pre-registered real-time rules below.

| Method | Definition (frozen code, `b36.Sim`) |
|---|---|
| Immediate | A: market at the next 5-minute open |
| Delayed market | A5, A15 |
| Pullback | B: limit at the close ∓ 2·s; C: limit at the close ∓ 0.5 ATR₁ₕ; G: limit at the close ∓ 0.5 σ₁ₕ√2. Orders live 12 bars; unfilled = missed at 0 R. |
| Confirmation | the B19 rule as run live (P2: entry at the 15-minute close $15 beyond the trigger) |
| No trade | H: 0 R |

- **Excluded on purpose.** Method E is permanently rejected and is not re-tested. D and F are not added, which keeps the family small.
- **No hindsight entry.** The "best later price" is never an entry. The MAE before the target is reported only as a labelled **hindsight diagnostic, not available in real time**.
- **Levels.** Primary: anchored to the market reference, as registered for B36. Secondary: relative to each fill.

**Measures on the same signals:**
- fill rate;
- **fill quality** = method − market on the filled signals, in $ and R;
- target-first per fill and per signal (missed = 0);
- MFE and MAE from the fill;
- net R per fill and per signal, against NO TRADE.

**The B37 identity, reported for every method.** Let M be the market entry's net R and X the method's (0 when not filled), and f the fill rate:

  per-signal difference = f · E[X − M | filled] − (1 − f) · E[M | not filled]

- The first term is the **price and timing** effect on the same signals.
- The second is the **abstention** effect of not trading the rest.
- **Selection** is checked separately: the market R of the filled signals against matched random.

**Family:** 6 methods × 2 targets; Holm.

### B.4 Part 4: trading frequency

| Comparison | Data | What it separates |
|---|---|---|
| Eligible against rejected setups | P2: CONFIRMED against INVALIDATED / EXPIRED. All raced from the trigger with the S13 stop (immediate entry). Confirmed setups are also raced from the confirmation. | whether confirmation **selects** better setups (direction) or only **removes** trades (frequency); the missed-opportunity cost of rejected setups that would have won |
| Arms that trade a subset of H4's triggers | used **only if** the subset relation is verified by time and direction (else not used, and that is stated) | the same split for the engine's gates |
| Recorded reference | B37: Method E's gain is 102% / 107% abstention | cited |

**The attribution.** For any improvement over the immediate entry:
- direction (matched-random lift);
- timing (delay effect);
- price (fill quality);
- avoided conditions (the strata in B.5);
- frequency (the abstention term).

These sum to the total, and each is shown with its interval.

### B.5 Adverse conditions (Q6)

- For each stratum, the share of stop-first trades it holds against its share of all trades: a **concentration ratio** with a day-clustered interval.
- **Strata:** session; ledger `regime`; volatility tercile; G4 `news` window (NFP / CPI / FOMC; the calendar covers only these); the first bar after a market reopening; the spread band by hour (MODELLED).

### B.6 Loss attribution (Q1, Q2)

Realised net R per trade (ledger) splits into three parts that add up exactly:
1. **The race result at fixed target and stop:** entry quality.
2. **Exit management** (realised − race; the engine's flips). This is shown separately because the earlier diagnoses found flips to be material.
3. **Costs** (C2, with C1 and C3 as bounds).

The cost share of the loss = cost R / |net R|.

### B.7 Report structure

`docs/qpee/STUDY_B_RESULTS.md` will have these sections:
1. The primary cause of the historical losses.
2. Secondary causes.
3. Entry deficiencies that could be improved.
4. Factors that existing data cannot resolve.
5. The evidence for each conclusion: tables with n, intervals and Holm results.
6. Answers to the ten questions, each marked **ANSWERED / PARTLY / CANNOT BE ANSWERED WITH EXISTING DATA**.

### B.8 Known limitations, stated now

- The forward record spans about two months; the engine changed key eight times. Results are reported by key and pooled only where the key does not change the rule being measured.
- Trades overlap, and timeframes share the same hours.
- Vendor mid prices, with modelled bid/ask; only 7 actual executions.
- The G4 horizon is 7 days; 24 h is also reported.
- The confirm panel runs B19, which failed validation in 2026-11. Its live rows are new data, but the rule is not a candidate.
- The resolution is about 8–9 points (B.0).

---

## Approval requested

1. **Study A** as specified in §A.1–A.6.
2. **Study B** as specified in §B.0–B.8.
3. **Fetching FundedNext's official pages** at the run to verify the commission schedule, challenge and funded conditions, and swap. These are free public pages; only the URLs and quoted terms are recorded.

**After approval:**
1. The registrations are committed first.
2. Then the code and its tests.
3. Then one run of each study.
4. Then the two reports.

Nothing proceeds beyond Step 5 of the operator's workflow without further instruction.

**Operating decision unchanged: NO VALIDATED EDGE = NO TRADE.**
