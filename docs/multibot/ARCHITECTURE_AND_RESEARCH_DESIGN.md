# XAUUSD Quantum — multi-bot research and decision system: architecture, research design, plan and risks

Status: **DESIGN FOR APPROVAL** (2026-12-07). Nothing here is registered, built or deployed yet.

**Scope and starting point.**
- Branch `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-multibot`, from the forensic-audit branch.
- The standing verdict is **NOT READY — NO DEMONSTRATED EDGE** (`docs/forensic_audit/REPORT_H_VERDICT.md`). It stays in force until forward evidence changes it.

## 0. Summary

1. **Eight bots, one orchestrator, one challenger.**
   - Each bot sees only data closed by the decision time.
   - Each writes its own ledger.
   - The orchestrator combines them with weights fitted on development data only, then frozen.
   - The challenger (Bot 8) can veto any trade and never votes with a majority.
2. **What the bots are built from has already been tested.**
   - Almost every ingredient was tested one at a time in B34 / B35 (§1).
   - None beat matched random entries after costs.
   - B34's gradient boosting and random forest, and B35's "everything combined", are ensembles already: AUC 0.50–0.51.
   - So the prior chance that the ensemble finds an edge on gold 5m–4h is **low**.
   - The design is built to find out cheaply and honestly, not to assume success.
3. **The entry-price question (Bot 6) has a theoretical ceiling.**
   - If price is close to a driftless martingale (B35: the race equals stop / (stop + target) in all nine geometries), no entry rule based on past prices changes the gross TP-first rate. That is the optional-stopping theorem.
   - Limit and pullback entries can change only two things:
     - **cost**: a limit order pays no spread and no entry slippage, about $0.39 / oz, or about 0.03 R at a $13 stop, against today's −0.107 R;
     - **which trades are filled**: limit fills are adversely selected, because price comes to the order when it is moving against it.
   - The research measures both; it does not assume either.
4. **Decisive evidence can only come forward.**
   - All history to 2026-12-02 has been read by 22 registrations.
   - The plan therefore ends in a registered forward shadow test. It needs about 950 decided trades per compared arm for a 3-point effect, which is roughly **6–12 months**.
5. **No production change before approval.**
   - Research code lives on this branch.
   - The forward recorder and the dashboard panel are later, separately approved steps, outside the freeze key.
   - No live order execution at any stage.

## 1. What exists (Part 1 findings) and what it means for each bot

| Bot | Already tested (registration, result) | Data available for development (2020-03 → 2023-01) | Consequence for the design |
|---|---|---|---|
| 1 Trend and momentum | B34 G20 / G100 / G200 / K (pullbacks, continuation); B35 T10; B1 (100 momentum / Donchian trials) | XAU 5m / 15m / 1h (Twelve Data); 4h and daily built from 1h on the New York grid | **The only twice-seen effect:** K 30m / 1h +1.5 … +6.9 points lift, net R ≈ 0. The bot's job is to test whether conditioning on regime or exhaustion makes it pay |
| 2 Liquidity | B34 A / F / N; B35 T9 (event study: no excess move); W3 (14,090 sweeps); W12; B16; B9-GRAB forward (12 / 23) | XAU bars only (no order book) | the strictest sweep definition: penetration ≥ k·ATR, close back within m bars, pool = ≥ 2 confirmed equal extremes |
| 3 Market structure | B34 B / C / D / E; W1 detector | XAU bars | a confirmed / provisional flag on every structure element; replay test for no repainting |
| 4 Volatility and regime | B34 J; B35 T3 (HMM), T4 (CUSUM), T6 (EWMA): no edge; the TP-first rate is flat across volatility terciles (55.9 / 56.2 / 56.3%) | XAU bars | its main value is **feasibility**: reject a target the remaining expected range cannot reach (§3, Bot 4). That is a filter on timeouts and costs, not a direction predictor |
| 5 Macro and intermarket | B7 (54 rules rejected); B35 T8 (EUR/USD, no edge); Amendment 12 (macro score has no skill) | **Only EUR/USD 15m** (2020 →). DXY, 10Y, SPX and silver 60m start 2023-10 / 2024-05 (contaminated years); 5–30m only from 2026-07; VIX and GC daily from 2016; **no historical release calendar** (38 dates from 2026-10); **no MGC** | in development it can be fitted on EUR/USD and the daily series only. DXY / 10Y / SPX / silver are **forward-only** features, scored descriptively until forward data exists. DATA REQUIRED: historical release dates (BLS / Fed archives) |
| 6 Entry and execution | B4 (limit entries: lead failed), W5 (20 executable mechanisms, −0.05 to −0.12 R), B25 (delay does not hurt), B33 (structural stops) | XAU 5m mid prices; **no bid / ask, no 1-minute bars** | fills simulated conservatively (§5); bid / ask-aware entry is DATA REQUIRED (Dukascopy ticks or an MT5 tick export) |
| 7 Probability | B34 part C (logistic / GBM / RF, calibrated: Brier skill ≤ 0); B35 T1 / T2 | as above | it publishes INSUFFICIENT EVIDENCE unless its calibration tests pass (§8) |
| 8 Challenger | the stale-signal gate, the data-quality checks (`confirm.py`), Amendment I's currency rule | as above | rules are explicit and logged; each veto rule gets its own ledger so its cost (vetoed winners) is measured |

**Existing infrastructure reused, not replaced.**

| Component | Path | Use here |
|---|---|---|
| Research data loader | `quantum/research/b33.load` (integrity scan, market closures) | the shared validated data layer |
| Race | `b32.race` (TP / SL / time triple barrier; both levels in one bar = stop, flagged AMBIGUOUS) | the outcome engine |
| Statistics | the B35 statistics (day-clustered bootstrap, Holm, matched expectation) and `harness` (Reality Check, CPCV / PBO, DSR) | every comparison |
| Production | engine web.11 (freeze key `744b…`); the forward ledgers; the delivery log | unchanged. The engine's own signals are one comparison arm (Configuration 1) |
| Pine artefacts | Master 5.0, Strategy twins, Diagnostics, EdgeCases, Visuals 5.5 | frozen reference; untouched |

## 2. Architecture (deliverable A)

```
                 shared data layer (research: b33.load + aligned auxiliaries; production later: the store)
                 └─ AsOfView(t): every series truncated to bars CLOSED by t; each value carries its age and source
                        │  (a bot cannot read past t: the view raises on any later index; a test enforces it)
   ┌──────┬──────┬──────┼──────┬──────┬──────┐
 Bot1   Bot2   Bot3   Bot4   Bot5   Bot7        each: BotReport (fixed schema) → its own ledger (JSONL, append-only)
 trend  liq.   struct vol/reg macro  probability
   └──────┴──────┴──────┼──────┴──────┴──────┘
                        ▼
               Orchestrator (weights frozen from development) ──► candidate direction + evidence score
                        │
                        ▼
               Bot6 entry / execution: plans A–H with fill simulation, costs, invalidation, expiry
                        │
                        ▼
               Bot8 challenger: veto rules (any one rejects; reasons logged), never majority
                        │
                        ▼
               Decision ledger (hash-chained, like quantum/manual_ledger.py) ──► dashboard panel / alerts
               states: NO TRADE · RESEARCH SIGNAL · PAPER TRADE APPROVED · FORWARD VALIDATION APPROVED ·
                       LIVE-TRADING RESEARCH GATE PASSED
```

**BotReport schema** (every bot, every decision time):

| Field | Meaning |
|---|---|
| `bot`, `version`, `config_hash` | identity; the config is versioned and hashed |
| `t_decision` | decision time = the close of the 5m bar |
| `data_asof` | per input: the time its last used bar closed |
| `stale` | per input: true when Amendment I's currency rule fails |
| `direction` | +1 / −1 / 0 (abstain) |
| `evidence` | named numeric features, small and fixed per bot |
| `score` | a log-odds contribution fitted on development, or null when abstaining |
| `status` | EVIDENCE / ABSTAIN / NO DATA / STALE |
| `reasons` | short, human-readable list |

**Determinism and replay.**
- A run is a pure function of (data hash, config hashes, code hash).
- Replaying the same inputs reproduces every ledger line byte for byte, and a test checks it.
- Every bot also passes a **truncation test**: its reports before a cut are identical when the data after the cut is removed. B35 already uses this pattern.

**Ledgers.**
- `research/multibot/ledgers/<bot>.jsonl`, `decision.jsonl` and `entries.jsonl` per run.
- Each research run's output is committed with its hashes. In production (later, with approval) they would be append-only on `forward-ledger`.

## 3. Bot specifications and mathematics (deliverables B and C)

**Common rules.**
- Features are computed on 5m, 15m, 30m, 1h, 4h and daily bars that are **closed** at t. Higher timeframes are built from 5m on the New York 17:00 grid (as D-18).
- Each bot has at most about 8 features, fixed in the registration, so the trial count stays known.
- Each bot is independently configurable.

| Bot | Features (all as-of t) | Mathematics | Validity checks (or the bot abstains) |
|---|---|---|---|
| 1 Trend / momentum | sign and slope of EMA20 − EMA100, EMA100 − EMA200 per timeframe; ROC(n) z-scored by EWMA σ; multi-timeframe alignment count (5m … daily); exhaustion = distance from EMA20 in ATR units and RSI(14) extremes; pullback state (price within 0.25 ATR of EMA20 inside an aligned stack) | EMA recursion; z = ROC / σ; alignment = Σ sign agreement; logistic score on development | ≥ 200 bars of history per timeframe; no stale timeframe |
| 2 Liquidity | pools = ≥ 2 confirmed swing extremes within 0.1 ATR (equal highs / lows), PDH / PDL / PWH / PWL; sweep = trade beyond a pool by ≥ 0.1 ATR **and** a close back inside within 3 bars; displacement = body / ATR of the closing bar; post-sweep displacement after 1–3 bars; failed breakout (B34 N) | rules are counted once per pool (no wick double-counting). The event study gives conditional excess moves with day-clustered intervals | pool confirmed before the sweep bar; no pool from the forming bar |
| 3 Structure | confirmed pivots (2 bars each side, usable only after the 2nd bar closes); BOS / CHoCH / MSS (B34 B / C / D); retest within 0.25 ATR in 10 bars; invalidation = close beyond the opposite confirmed swing; higher- / lower-timeframe agreement | finite-state machine per timeframe; `confirmed` and `provisional` flags; only confirmed states feed the score | replay equality (no repaint): states at t never change when later bars arrive |
| 4 Volatility / regime | ATR(14), Parkinson and Garman–Klass realised volatility on 5m; EWMA σ (λ 0.94); efficiency ratio (Kaufman) and ADX for trend vs range; CUSUM change points (B35 T4); two-state HMM (B35 T3); **feasibility** f = P(\|max excursion\| ≥ T within the horizon) | for feasibility, a driftless Brownian approximation P(reach +T before H) ≈ 2[1 − Φ(T / (σ√H))]. A target is infeasible when f < f_min, fixed on development | no volatility estimate from fewer than 50 returns |
| 5 Macro / intermarket | EUR/USD 1h / 4h signed returns (development-testable); DXY, 10Y (ZN with inversion), SPX, silver, GC returns and rolling correlations with gold (**forward-only**); release proximity (08:30 / 14:00 New York weekday proxy historically; the dated calendar forward); freshness per Amendment I | correlation as an association; no causal claim. Conflict = count of current factors opposing the direction | a series that is not current is marked STALE and contributes nothing |
| 6 Entry / execution | for a direction at t: plans A–H (§5) with entry, stop, TP1–3, R:R, required move, available move (Bot 4), cost, invalidation, expiry, maximum entry deviation | fill model §5; ambiguity flags; costs as Report E §4 | no plan when the stop would fall inside the spread or beyond the $650 budget at the minimum lot |
| 7 Probability | P(TP1 / TP2 / TP3 before SL) for the selected plan | hierarchical Beta-binomial by context (shrinkage to the base rate); competing-risk cumulative incidence (Aalen–Johansen) of TP vs SL with censoring at the horizon; calibration by logistic recalibration on development, tested forward | outputs INSUFFICIENT EVIDENCE when the context has fewer than its registered minimum of independent observations, or calibration is untested |
| 8 Challenger | veto rules, each logged: stale input; conflicting bots (strong disagreement); duplicated evidence (pairwise score correlation > 0.8 counted once); abnormal volatility (σ above its 99th development percentile); stop infeasible (inside 2 × spread or below 0.5 ATR); cost above 15% of the target; expired or invalidated plan; probability claim without calibration; target infeasible (Bot 4) | deterministic rules; no learning, no voting; its authority overrides the orchestrator | each rule's vetoed trades are tracked to measure what the veto costs |

## 4. Orchestrator (part of A)

**Candidate aggregators**, each fitted on **development only**, then frozen before any other data is scored:

| Aggregator | Method |
|---|---|
| (a) Stacked logistic | L2 logistic on the bot scores |
| (b) Reliability weights | each bot's weight ∝ its development log-score skill over the base rate, zero if not positive |
| (c) Bayesian model averaging | posterior weights ∝ exp(development log-likelihood), with a complexity penalty (BIC) |
| (d) Regime-dependent selection | Bot 4's regime chooses which bot set is used, chosen on development |

**Rules.**
- **Selection.** One aggregator is chosen on development by the registered criterion: the lowest Brier score, ties to the simpler.
- **No majority vote anywhere.** Bot 8's veto applies after aggregation.
- **Deployment rule (registered).** The ensemble is carried to the forward test only if, on development **and** on the read partitions (labelled contaminated), it beats the best single bot by a pre-set margin in Brier skill and net R. Otherwise the best single bot, or nothing, goes forward.
- **Ablation.** Leave-one-bot-out and add-one-bot. A bot whose removal does not worsen the out-of-sample Brier or net R is flagged for removal.

## 5. Entry-price research framework (Part 4; deliverable F)

**Setup.** For every directional setup (from the orchestrator, from each bot alone, and from matched random setups), the same signal time t, direction, stop method, targets, costs, waiting limit and sizing are applied to the eight entry methods below.

| Method | Entry rule (all orders placed at the close of bar t) |
|---|---|
| A Market | next 5m open + half spread + entry slippage |
| B Fixed pullback | limit at close ∓ $X (X fixed on development) |
| C ATR pullback | limit at close ∓ k·ATR |
| D Structure | limit at the last confirmed swing (Bot 3) ± buffer |
| E Liquidity rejection | stop-entry after a sweep's close back inside (Bot 2) |
| F Breakout retest | limit at the broken level after a confirmed break (Bot 3) |
| G Volatility-adjusted | limit at close ∓ c·σ√h (Bot 4) |
| H No entry | the abstention baseline (0 R, 0 risk) |

**Fill model** (conservative; mid prices only, no bid / ask):
- **A buy limit at L fills** only if a later bar's **low ≤ L − spread − $0.05**: price must trade **through** the level by the spread plus a margin. A touch is not a fill.
- **Fill price** = L, or the bar's open if it gaps through (better).
- **Stop-entries** fill at max(level, open) + slippage.
- **The same bar.** A bar that would both fill the order and hit its stop or target is marked **AMBIGUOUS**. It is reported separately and scored as the worse case in the primary result.
- **Unfilled orders** expire after the registered waiting period, W bars. They are **missed signals**, recorded with the outcome a market entry would have had.

**Metrics per method, reported for all signals and for filled signals separately:**
- fill rate;
- entry improvement in $ against A;
- TP1 / TP2 / TP3-first and SL-first rates;
- net R per signal (missed = 0) and per filled trade;
- MAE and MFE;
- holding time;
- the outcome of missed signals (did the market entry win?).

**The decisive number:** net R per **signal**, method vs A. This is where adverse selection shows. Improving the entry is worthless if the fills that happen are the losers.

**Theory registered in advance (to be tested, not assumed).**
- Under a driftless martingale, every method's gross TP-first rate equals the geometry rate.
- The only gains are spread and slippage saved (≈ 0.03 R) minus adverse selection.
- **Expected result: no method turns −0.107 R positive.**

## 6. The $10 / $15 / $20 target test (Part 5; deliverable G)

| Setting | Value |
|---|---|
| Geometries | targets $10 / $15 / $20 × preregistered stops $8 / $13 / $20 (scaled by price / 3600, as B34 / B35); 9 geometries |
| Arms | every bot, the ensemble and each comparison arm |
| Path rule | path-based race on 5-minute bars: the first bar touching a level decides |
| Ambiguity | a bar touching both levels is **AMBIGUOUS**: reported separately, counted as SL in the primary result, as TP in a bound |
| Finer resolution | 1-minute or tick data would resolve these bars: DATA REQUIRED (Dukascopy ticks; Twelve Data 1min history download) |
| Horizon | 24 h; timeouts closed at the horizon price |

Outputs per geometry and arm:
- target-first, stop-first and ambiguous rates;
- break-even rate after costs;
- net R and net $ at the $650 plan;
- day-clustered 95% intervals;
- maximum drawdown (observed and day-block Monte Carlo);
- holding time.

## 7. Comparison configurations and ablation (Part 6; deliverables D, E, I)

**Arms.** All use the same data periods, decision grid, entry timestamps, geometry, costs and sizing:
1. the production engine alone (its own signals, replayed);
2. each bot alone (its score's top quintile, threshold fixed on development);
3. all bots combined (the frozen orchestrator);
4. combined + Bot 8 veto;
5. strongest individual strategy from B34 (K 30m / 1h);
6. matched random entries (session × direction × volatility);
7. simple trend baseline (B35 T10);
8. B35 combined (T11) as the prior reference.

**Ablation:** leave-one-out and add-one-in for bots 1–7, and the veto on / off.

## 8. Validation protocol (Part 7)

**Partitions.**

| Partition | Range | Use |
|---|---|---|
| Development | 2020-03 → 2023-01-24 | the only data used to build, fit weights and fix thresholds |
| Validation / holdout | 2023-01-24 → 2026-12-02 | **read already**: scored once, labelled *contaminated*, used only to reject (never to accept) |
| Fresh | after 2026-12-02 22:00 | too small; reported only |
| **Forward** | after the registration's push time | **the only decisive data** |

**Purge / embargo.** 24 h (the horizon) between development and any scored period; overlapping trades are clustered by day.

**Primary hypotheses** (registered; everything else descriptive):
- **P1** — the orchestrator + veto at $10 / $13 beats matched random in TP-first lift **and** has net R > 0 after costs;
- **P2** — the best non-market entry method (chosen on development) beats market entry on net R per signal.

**Multiplicity.**
- Holm over P1 and P2.
- Secondary results get Holm within their family.
- Every tested unit is logged (one trial-log line each).
- The programme-level count, about 4,450 + this study, is reported.

**Forward sample size.** About 950 decided trades per compared arm, for a 3-point lift at a 57% base (one-sided α 0.05, power 0.8). With day clustering this is likely 6–12 months.
- **No verdict from fewer than the registered size.** A three-day sample decides nothing.
- Registered looks only; a verdict is final.

**Calibration.** Reliability curve, Brier skill with a day-clustered interval, logistic slope and intercept with intervals. "Calibrated" requires the slope interval to contain 1, the intercept interval to contain 0, and Brier skill > 0 forward.

**Cost sensitivity.** 1×, 1.5× and 2× the cost model, plus the Asian $0.52 and New York-close $0.80 spreads.

**Regime stability.** Results by session, volatility tercile and year.

**Data synchronisation and bias controls.**
- Data: one shared AsOfView, the same grid for all bots.
- Look-ahead and repainting: truncation and replay tests.
- Duplicates: de-duplication of setups per bar and direction.
- Survivorship: none, since this is one instrument.
- Selection bias and data snooping: development-only fitting, registration first, trial log.
- Unrealistic fills: the trade-through rule.

## 9. Dashboard and alerts (Part 8; deliverable J)

**Production change: needs separate approval, outside the freeze key.**

**Panel.** A new "Multi-bot" card in the site, display only, fed from the decision ledger of the forward recorder. It shows:
- market regime (Bot 4);
- each bot's direction, status and data age;
- disagreement (count, and the challenger's conflict flag);
- proposed entry zone, stop, TP1–3;
- execution cost and its status (VERIFIED / MEASURED / ASSUMED);
- probability with calibration status — UNCALIBRATED / INSUFFICIENT EVIDENCE / CALIBRATED (FORWARD);
- expected net R;
- the challenger's verdict with reasons;
- the final decision state.

**Decision states** (the rule for each, registered):

| State | Rule |
|---|---|
| NO TRADE | the default; any veto; no supported component |
| RESEARCH SIGNAL | the orchestrator selects a setup, but its component has not passed the forward gate (**every setup today**) |
| PAPER TRADE APPROVED | P1 passed on the development and read partitions; the forward test running |
| FORWARD VALIDATION APPROVED | Report G criteria 2–5 met forward |
| LIVE-TRADING RESEARCH GATE PASSED | all eight Report G criteria met |

**No probability is labelled CONFIRMED** before the calibration and sample rules are met.

**Mobile alerts** (monitoring only):
- symbol, direction, setup, entry zone, stop, targets;
- data timestamp, evidence status, expiry;
- the decision with its reason.

They are sent only for RESEARCH SIGNAL and above, and are labelled with the state. Until a gate is passed, every alert reads "RESEARCH SIGNAL — NOT VALIDATED — NO TRADE".

## 10. Implementation plan and approval gates (Part 9; deliverables A–L)

| Phase | Work | Where | Gate |
|---|---|---|---|
| 0 | This design, the plan and the risks | `docs/multibot/` (this branch) | **operator approval of the design** |
| 1 | Registration **B36** (bots, features, aggregators, entry methods, fill model, geometries, partitions, hypotheses P1 / P2, verdict rules, sample sizes), committed and pushed before any code | `research/registrations/B36.json` | the push time is the evidence |
| 2 | Code: `quantum/research/multibot/` (data layer, AsOfView, 8 bots, orchestrator, entry simulator, statistics); unit tests per bot, truncation and replay tests, planted-signal and driftless tests, mutation checks | this branch | tests pass; mutants caught |
| 3 | One historical run: development fit, then the read partitions scored once (labelled). Deliverables B–I and K as documents generated from the results file | `research/results/`, `docs/multibot/` | results reported whatever they show |
| 4 | **Production, separately approved:** a forward shadow recorder (records only, outside `ENGINE_SOURCES`, freeze key unchanged), the multi-bot panel (display only) and monitoring alerts with the state labels | a pull request to production | operator approval and merge |
| 5 | Forward evaluation at the registered looks; deliverable L | records on `forward-ledger` | verdict by the registered rules only |

**Effort.** Phase 2 is the largest: 8 bots, an orchestrator, an entry simulator, and about 40–60 tests. Phase 3 needs one long run (B34 / B35-sized data, 474k bars).

**What is preserved throughout:** the production engine and freeze key, the Pine files, the trial records, the append-only ledgers and manual MT5 execution.

## 11. Risks

| # | Risk | Effect | Mitigation |
|---|---|---|---|
| R1 | **The ingredients are already known to be null** (B34 / B35) | the ensemble probably finds nothing | registered deployment rule (§4); report the negative result in full |
| R2 | **The bots are not independent:** all but Bot 5 read the same gold price series | "eight opinions" may be one opinion eight times; correlated errors | measure pairwise score and error correlation; Bot 8 counts duplicated evidence once; ablation |
| R3 | Multiplicity: 8 bots × features × 4 aggregators × 8 entry methods × 9 geometries | false discoveries | two primary hypotheses only; everything else descriptive; full trial log; programme-level correction |
| R4 | **No untouched history** | historical results can only reject, never accept | forward test as the only decisive evidence |
| R5 | **Forward time:** about 950 decided trades per arm | 6–12 months before any verdict | registered looks; no early claims |
| R6 | Intrabar ordering at 5m; no bid / ask | ambiguous outcomes; limit fills uncertain | AMBIGUOUS reported separately; trade-through fill rule; DATA REQUIRED for ticks |
| R7 | Macro history too short (DXY / 10Y / SPX intraday only from 2023–24; no release calendar; no MGC) | Bot 5 cannot be fitted on development | EUR/USD and daily series only historically; other factors forward-only |
| R8 | Costs partly assumed (Report E) | net R uncertain by about ±0.03 R | 1× / 1.5× / 2× sensitivity; broker data requested |
| R9 | Complexity and maintenance in production | silent failures; more alert noise | research first; production only after approval; display-only panel; NO TRADE default |
| R10 | False confidence from a richer dashboard | the operator may read eight green bots as an edge | states and labels fixed by rule; no CONFIRMED probability before calibration |
| R11 | The challenger vetoes almost everything | few or no trades | measured, not tuned: the veto's cost is reported per rule |

## 12. Decisions needed from the operator

1. **Approve this design** (or name changes) before B36 is registered.
2. **Approve Phases 1–3** on this research branch (no production change).
3. Later and separately: Phase 4, the forward recorder, panel and alerts in production.
4. DATA REQUIRED, optional but it widens what can be tested:
   - historical US release dates (or approval to compile them from the BLS and Fed archives);
   - Dukascopy ticks or an MT5 tick export (bid / ask, intrabar order);
   - longer intraday DXY / 10Y history.
