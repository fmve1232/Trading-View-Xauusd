# QPEE Phase 1 — forensic repository and data audit, and proposed research design (2026-12-09)

**Status: Phase 1 only. Read-only.**
- Nothing was implemented, registered, collected or run beyond reading files and stored data.
- No production change, deployment, alert change or order.
- Phases 2–9 wait for the operator's approval (mandate §13).

**Scope.** The operator's QPEE mandate ("Virtu-inspired precision entry"), Phase 1: forensic repository and data audit, reusable components, data gaps and a proposed research design.

## 0. Findings in brief

1. **Production is intact and stays untouched.**
   - The site is at **fd3ef67a**; the engine is as at 8dd8f592.
   - Freeze key `744b1af2106fd6b4:fd1bc3030895d77e`; `protected_check.py` PASS.
   - All seven frozen Pine v32 files match `audit/MANIFEST.sha256` and `PREREGISTRATION.md` §2.
2. **Most QPEE components have already been tested on this data and showed no edge.**
   - 1,992 trial-log lines and 38 registration files (§4).
   - Tested and rejected: liquidity levels and sweeps; real COMEX order flow; regime models (HMM, CUSUM, entropy); macro and cross-asset factors; immediate, pullback and confirmation entries.
   - In every one, the target-first rate stayed within a few points of matched random, and net R was negative after costs.
3. **No sealed historical out-of-sample period is left in the project's price history.**
   - Every Twelve Data period from 2020-01 to 2026-12-02 has been read by 22 or more registrations. That history can **reject** a method; it can no longer **validate** one.
   - Two kinds of genuinely unseen data remain:
     - data that arrives after a registration date (forward / shadow);
     - a history this project has never read, such as Dukascopy before 2020.
4. **The data needed for components C, D and F does not exist in the repository.**
   - No bid/ask, ticks or spot volume.
   - No MT5 tick or M1-with-spread export.
   - Intraday cross-asset history only from 2024-05 (§3).
5. **The 90% aspiration, quantified** (§5).
   - At the $13 stop used for the $650 risk, random entries reach +$15 first 46.4% of the time.
   - 90% needs a lift of **+43.6 points**; the largest lift ever measured is +4.1 points, and it is not significant.
   - At random, 90% target-first comes only from a stop about nine times the target. That widens the stop and does not improve expectancy.
6. **Several mandate items conflict with the record and need the operator's decision** (§2): the broker, MetaApi, OANDA, Pine v101, the sample size, and the execution-data-first rule.

## 1. Production state (protected; nothing changed)

| Item | State on 2026-12-09 | Evidence |
|---|---|---|
| Production branch | `claude/audit-prompt-real-artefacts-nekqv6` at **fd3ef67a** (PR #171). Since 8dd8f592, only display-only changes (PRs #167–#171). | `docs/DECISION_LOG.md` |
| Engine and freeze key | `holdout.ENGINE_SOURCES` (11 files) unchanged; key `744b1af2106fd6b4:fd1bc3030895d77e` | `audit/tools/protected_check.py`: freeze_key, pine_count, pine_manifest, pine_prereg, manifest_all **PASS** |
| Frozen Pine v32 (7 files) | Master `0506208a…`, Strategy `f43b6882…`, Challenger `b5762a04…`, Control `2f0d987e…`, Diagnostics `3e1707bd…`, EdgeCases `411a73e6…`, Visuals `2d7de37f…` | `sha256sum artefacts/*.pine` = MANIFEST |
| "Pine v101" | The separate display-only Pine line (`claude/xauusd-developed-files-tmnk9g`) is now at **v110** (5bb2b70f, 6 Dec). v101 is an earlier build on that line. Display only, never evidence (CLAUDE.md "one system of record"). | `git log` of that branch |
| B15 / B9 and the 15-minute alerts | B15e-ENGINE-FWD (engine record) and B9-GRAB-FWD (registered live test) in `quantum/notify.py`; C1 ENTRY READY (`quantum/confirm_entry.py`); fast-lane sweep alert (`fastlane/`) | `research/registrations/B15e-ENGINE-FWD.json`, `B9-GRAB-FWD.json` |
| Ledgers and records | `forward-ledger` and `market-data` branches; B36 / B37 frozen | `docs/multibot/evidence/B36_B37_MANIFEST.sha256` |
| Operating decision | **NO VALIDATED EDGE = NO TRADE** (2026-12-08) | `docs/DECISION_LOG.md` |

**How QPEE would stay isolated.**
- Research code goes under `quantum/research/qpee/`. Production never imports research code (enforced by `tests/test_integrity`).
- Registrations go under `research/registrations/`.
- Results and documents stay on this research branch (`claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-qpee`).
- No workflow, engine, alert or site file changes.

## 2. The mandate against the record: items for the operator to decide

| Mandate says | Repository record | Consequence |
|---|---|---|
| "FundingPips MT5 execution conditions" | **FundedNext, Stellar 2-Step**, observed on the account screen (2026-12-08). The account's commission line is 0.0016% of opening value. FundingPips publishes a flat per-lot commission, which does not match. | The cost model follows the observed account unless the operator confirms the account has changed. |
| "Existing MetaAPI access" | Coded in `quantum/mt5.py`. The token secret exists; the account-ID secret is empty; nothing was ever stored. Operator decision of 2026-12-09: **no MetaApi request** until an official source confirms it is free. | Not used. Still blocked. |
| "Existing OANDA feeds" | OANDA v20 bid/ask is coded (`quantum/reference.py`), but the token is not set. OANDA does not accept residents of Pakistan (B5b). The site's live chip uses Finnhub's `OANDA:XAU_USD` last price: 4 hours in memory, no bid/ask, never stored. | No OANDA bid/ask history exists or can be obtained. |
| "Existing MT5 data" | 13 spread readings; 12 fills on 7 positions; 5 stop fills (slippage max $0.19); one stop fill $1.94 beyond the vendor's mid bar. **No tick, M1-with-spread, Orders or Journal export.** | The execution and adverse-selection components cannot be measured yet. |
| "Pine v101 unchanged" | That line is at v110 | Nothing is touched on either line. |
| "Sealed out-of-sample evaluation" | Development 2020-01-24 → 2023-01-24, validation → 2024-07-01, holdout → 2026-01-01 and the B36 / B37 OOS → 2026-12-02. All have been read. | A sealed test must use data after the registration date, or a history never read (§8 G-3). |
| "At least 200–300 observations" | Power (§9.3): 250 independent trades detect a lift of about **7.8 points**. The +4.2-point break-even gap needs **873** (one test) to **1,478** (a family of six), and more with day clustering. | Sample sizes are set by the power calculation, not by a round number. |
| CLAUDE.md: "execution data first" (2026-12-08) | No new strategy development until the operator's execution data has been reviewed and a new proposal approved | Phases 3–8 are new strategy development. They need the execution data and an approved registration. |

## 3. Data availability (measured 2026-12-09)

**Research history** (`research-data` branch, Twelve Data mid prices; 2026-12-03 snapshot):

| Series | Span | Rows | Bid/ask | Volume |
|---|---|---|---|---|
| XAU/USD 5 min | 2020-03-16 → 2026-11-18 | 509,379 | none | **0 in every row** |
| XAU/USD 15 min | 2020-01-24 → 2026-12-03 | 174,931 | none | none |
| XAU/USD 1 h | 2020-01-24 → 2026-12-03 | 43,852 | none | none |
| EUR/USD 15 min | 2020-01 → 2026-11 | — | none | none |

- 2020-01-24 is the feed's first bar ("the feed has no older bars"). The 5-minute series has 1,853 gaps longer than 5 minutes inside the week; most are the daily maintenance break.

**Production store** (`market-data` branch, 2026-12-09 20:55 UTC):

| Series | First bar | Notes |
|---|---|---|
| XAU/USD 5m / 15m / 60m / 1d | 2026-09-09 / 2026-08-05 / 2026-03-02 / 2007-08-24 | Twelve Data mid |
| GC=F (COMEX gold futures) 60m; 5m and 15m; 1d | 2024-05-03; 2026-07-17; 2016-09-26 | Yahoo; bar volume only |
| SI=F (COMEX silver futures) 60m; 5m and 15m | 2024-05-03; 2026-07-17 | **No XAG/USD spot** |
| DXY 60m; ^TNX 60m; ZN=F 60m | 2024-05-03; 2024-05-03; 2024-07-10 | Yahoo |
| EUR/USD 60m; 5m and 15m | 2023-12-11; 2026-07-06 | Yahoo |
| S&P 500 60m; VIX 1d | 2023-10-27; 2016-09-26 | Yahoo |
| MGC (micro gold) | — | not collected |

**Data not available:**
- **Bid/ask and ticks.** None anywhere in the repository. Spread is modelled.
- **Spot order flow.** Spot gold has no centralised volume. The only volume is COMEX bar volume, a proxy.
  - B5 used real COMEX trades (74.5M, Databento, development partition, $93.27 of a $125 sign-up credit). The raw data never left the runner (CME licensing). Result: AUC 0.50.
  - B5c (Dukascopy top of book) is declared but paused; it runs on the operator's PC.
- **Dukascopy.** Refused from this session today (the proxy returned 403 for `datafeed.dukascopy.com`). It also refuses GitHub's servers (`xcheck-dukascopy.yml`).

**Integrity of what exists** (from existing audits, not re-run):
- Clean OHLC and no duplicates (`research/DATA_INTEGRITY_AUDIT.md`).
- Weekend and shut-window quotes filtered; the reopening bar repaired (D-09).
- One reopening low marked SUSPECT (`docs/final_audit/REOPEN_VERIFICATION.md`).
- Large moves are plausible real events. Prices are cross-checked weekly against GC futures (`xcheck-prices`).

## 4. QPEE components against existing evidence

| Component | Already tested (study: result) | Genuinely new part | Data for the new part at zero cost | Assessment |
|---|---|---|---|---|
| **A. Fair value** | B7 macro factors: Reality Check p 0.999. B35 T8 EUR/USD: lift CI [−0.2, +1.4]. | A cointegration residual of spot against GC, SI, DXY, EUR/USD and yields, as a state variable at 15m–1h | 60m from 2024-05, all in read periods; 15m from 2026-07 | Partly new; the evidence so far points against it; short history. **Compliance:** trading the gap between a fast "fair value" and a lagging broker quote is latency arbitrage, which prop firms commonly prohibit (FundedNext's rules not checked here). |
| **B. Liquidity** | PDH/PDL and PWH/PWL (B16, B32); Asian / London levels, equal highs, VWAP (B31); sweeps (B2, B21, B36 / B37, W7); forward B9-GRAB: 18 TP / 15 SL | Behaviour at tick level only (HS-1) | Ticks: none | **Exhausted on bars.** Method E is permanently rejected. |
| **C. Order flow** | B5, real COMEX trades: AUC 0.50; post-trade drift about $0.3, under a fifth of the cost | Spot top of book (B5c) | Dukascopy on the operator's PC | Candle or tick volume is never reported as order flow. |
| **D. Adverse selection** | B36: limit fills got better prices but missed the winners, so they stayed below NO TRADE. B37 likewise. | **Markouts** after real fills, and P(adverse \| state) | Needs bid/ask ticks (R-A, R-E) | **New; blocked by data.** |
| **E. Regime** | B22 and B35 T3 HMM; T4 CUSUM; T5 entropy; T6 volatility clustering: Brier skill within ±0.001; volatility predicts the size of a move, not its direction | Only as a stratum for D and F, not as a signal | Existing bars | Not re-tested as a signal. |
| **F. Execution** | B25: 0–60 min delay, retest, stop order. B30: waiting. B36: 10 entry methods on modelled bid/ask. | **Measured** spread, slippage and latency per session | R-A exports | **New; blocked by data.** |
| **Immediate / pullback / confirmation** | Immediate = B36 market baseline. Pullback = B36 limits B, C, G (adverse selection). Confirmation = B19, B25, B30 (none beat the close). | The same comparison on **measured** costs and **new** data | R-A; forward | Tested on bars. Consistent with the optional-stopping theorem: if price is unpredictable, no waiting rule changes expected value. |

**Sources:**
- `docs/master_research/03_EVIDENCE_SYNTHESIS.md` §1
- `research/REJECTIONS.md`
- `research/B5_DEVELOPMENT_RESULTS.md`
- `docs/multibot/b36/REPORT_F_ENTRY.md`
- `docs/multibot/b37/REPORT.md`
- `research/registrations/B16.json`, `B31.json`, `B32.json`

## 5. The 90% aspiration, quantified

**Random entries** (hourly, both directions, $13 stop, 2020–2026; `research/results/base_rates_2026-12-03.json`):

| Target | Random target-first | Break-even after modelled cost | Lift needed for 90% | Largest lift ever measured |
|---|---|---|---|---|
| +$15 | 46.4% (n 76,256) | 50.7% | **+43.6 points** | +4.1 points (B34 K_30m, Holm p 0.073; not significant) |
| +$20 | 39.4% (n 74,344) | 43.2% | **+50.6 points** | the same |

**Why the stop matters.**
- For random entries, the chance that the target T comes before the stop S is S / (S + T). This fits within about 1 point (B33, BASE-RATES).
- 90% at +$15 therefore needs a stop of about **$135**. At the $650 cap that is about **0.05 lot**, and the expectancy is still negative after costs (B33: −$2.17 per oz at a $90 stop for +$10).

**Rule for QPEE.**
- Every target-first figure is reported with S / (S + T) at the same registered geometry, and with net R per signal against NO TRADE.
- A stop is never widened to raise the rate.

## 6. Virtu mechanisms mapped to this project (public sources)

| Virtu mechanism | Why it works for Virtu | Available to a retail taker on FundedNext MT5? | QPEE use |
|---|---|---|---|
| **Market making: profit from the bid/ask spread** (10-K) | Virtu earns the spread on very many small trades | **No.** Every trade here pays the spread ($0.37–$0.80 observed) plus commission. | Cost discipline: measure the spread by session; avoid wide-spread windows. |
| **Scale: one losing day in 1,278 trading days** (S-1, 2014) | Spread capture across thousands of instruments and millions of trades | **No.** At most a few trades a day, and no demonstrated per-trade edge. | Never read a run of winning days as an edge; report day-clustered uncertainty. |
| **Adverse selection: trading with better-informed counterparties** (10-K) | Measured and managed through quoting and inventory | **Partly.** Markouts after our own fills can be measured with ticks. | Component D. |
| **Four-pronged risk control: strategy lockdowns, central monitoring, aggregate exposure, operational controls** (10-K) | Halts a strategy when it leaves preset limits | **Yes** | Lockdown rules: the $650 cap, NO TRADE by default, a stop rule for the research itself. |
| **Low-latency pricing from related instruments** | Colocation, microseconds | **No.** Our path is the 15m close → phone alert → manual MT5 entry: seconds to minutes. Exploiting a lagging broker quote would be latency arbitrage (see §4 A). | Fair value only as a slow state variable. |
| **Transaction-cost analysis** (Virtu's execution-services business) | Decision price against fill price | **Yes** | Component F: implementation shortfall from the MT5 exports. |

**Sources:**
- [Form S-1, March 2014](https://sec.gov/Archives/edgar/data/1592386/000104746914003675/filename2.pdf): one losing day in 1,278.
- [Form 10-K FY2025](https://www.sec.gov/Archives/edgar/data/1592386/000159238626000009/virt-20251231.htm): spread capture, adverse selection, the four-pronged approach.

**Conclusion.** What makes Virtu profitable (being paid the spread, scale, latency) cannot be transferred to this setup. What can be transferred is measurement: markouts, transaction-cost analysis and lockdown discipline. None of these creates directional edge.

## 7. Reusable components (no new code needed to start Phase 2)

| Component | Path | Use in QPEE |
|---|---|---|
| Partitions, look-ahead guard, PBO | `quantum/research/harness.py` | Partition control (validation and holdout need an approved registration) |
| Random baselines and geometry | `quantum/research/base_rates.py`, `b33.py` | The S / (S + T) control, the cost–geometry map |
| Entry methods on modelled bid/ask, matched random, day clustering | `quantum/research/b36.py`, `b37.py` | Immediate / pullback / confirmation comparison; separating abstention from price and timing |
| Liquidity events | `quantum/sweeps.py`, `quantum/research/b16.py`, `b31.py` | Event definitions (not re-tested on bars) |
| Spot top-of-book order flow (declared) | `quantum/research/b5c_dukascopy.py` | Component C on Dukascopy, operator's PC |
| Sessions and DST | `quantum/sessions.py` | Strata |
| MFE / MAE per trade | `quantum/trade_diag.py` | Excursions |
| MT5 exports → aggregates only | `audit/tools/execution_costs.py` | Component F |
| Matched random twins, Holm / BH | `audit/tools/h4_forward_diagnosis.py` | Comparisons |
| Wilson and bootstrap intervals | `audit/tools/forward_stats.py` | Intervals |
| Hash-chained ledger | `quantum/manual_ledger.py` | Shadow records (not wired; wiring needs approval) |
| OANDA bid/ask; MetaApi | `quantum/reference.py`; `quantum/mt5.py` | **Unusable** (residency; not approved) |

## 8. Gaps

| # | Gap | Blocks | Zero-cost route | Who acts |
|---|---|---|---|---|
| G-1 | Bid/ask and ticks | C, D, F; the order of stop and target inside a bar | **R-A:** MT5 desktop export (Symbols → Ticks / Bars with spread). **R-E:** Dukascopy on the operator's PC. Or allow `datafeed.dukascopy.com` for this cloud environment (untested whether Dukascopy then refuses cloud addresses). | Operator |
| G-2 | Entry slippage, latency, requotes | F | R-A: Orders with requested price, Deals, Journal | Operator |
| G-3 | Unread data for validation | Every validation claim | (a) data after the registration date (shadow); (b) **Dukascopy 2010–2019, never read by this project**: ECN bid/ask as a proxy; targets scaled by price (B36 rule s = price / 3600) | Operator approval |
| G-4 | Intraday cross-asset history before 2024-05 | A | Twelve Data EUR/USD from 2020 (already held); Dukascopy instruments (to be checked) | Session |
| G-5 | Official release calendar | D (news windows) | Allow `www.bls.gov` and `www.federalreserve.gov` | Operator |
| G-6 | XAG/USD spot, MGC | A | SI=F and GC=F proxies only | — |
| G-7 | Server clock offset in summer | Timestamps | One observation after the March clock change | Operator |

**Rejected as not zero-cost:**
- any paid tick vendor;
- MetaApi until verified;
- further Databento use (about $31.73 of the sign-up credit may remain; not verified; not proposed).

## 9. Proposed research design (for approval; nothing started)

### 9.1 Rules that apply to every stage

- **Register before data.** Each study's hypotheses, geometry, partitions, family and pass rule are committed before any outcome is read.
- **Primary metrics** at a fixed, registered stop and target:
  - (1) target-first lift over S / (S + T) and over matched random;
  - (2) net R per **signal** against NO TRADE, where a missed trade counts as 0;
  - (3) net R per trade.
- **Decomposition, reported for every result** (the B37 method): direction; timing; entry price (fill quality on the same signals); abstention (trading less).
- **Statistics:**
  - day-clustered intervals;
  - Holm within the registered family;
  - the sample size and the power reported;
  - the three columns kept separate (registered acceptance, statistical significance, economic significance).
- **Probabilities in the decision record** (mandate §6) are shown only when the registered sample and calibration checks pass. Otherwise the field reads **NOT CALIBRATED**.
- **Stop rule for the research.** A component that fails its registered test is closed, not re-tuned (REJECTIONS.md rule).

### 9.2 Stages mapped to the mandate's phases

| Mandate phase | Proposed work | Data | Can it validate? |
|---|---|---|---|
| 2: reusable components and gaps | Done here, plus two **descriptive** registrations already proposed on 9 Dec: (a) the cost–geometry map; (b) the three-component decomposition of existing records | Existing | No (read data: rejection only) |
| 3: isolated architecture | `quantum/research/qpee/`: the decision-record schema, a lockdown rule, a test that production never imports it | — | — |
| 4: components one by one | **D and F first**, once ticks exist (R-A / R-E). **A** as a rejection test on 60m data from 2024-05. B, C and E are **not** re-tested on bars (already exhausted); B and C only at tick level. | R-A, R-E | Only on unread data |
| 5: three entry methods | The B36 harness with **measured** instead of modelled costs | R-A ticks | Only on unread data |
| 6: integration | Only components that passed on their own | — | — |
| 7: historical and OOS validation | Sealed: Dukascopy 2010–2019 (if obtained) and/or data after the registration date | G-3 | **Yes** |
| 8: shadow | A forward recorder, which needs separate approval (CLAUDE.md) | Stored bars, or ticks on the operator's PC | Yes, slowly |
| 9: evidence and approval | GO / NO-GO by the registered rules | — | — |

### 9.3 Power: how many trades a verdict needs

One-sided test against 46.4% (+$15 at a $13 stop), power 80%, independent trades:

| Lift to detect | One test (α 5%) | Family of six (Holm worst case) |
|---|---|---|
| +4.2 points (the break-even gap) | 873 | 1,478 |
| +6 points | 428 | 724 |
| +8 points | 240 | 407 |
| +10 points | 153 | 260 |

- With 200 / 250 / 300 trades, the smallest detectable lift is **8.8 / 7.8 / 7.2 points**.
- Day clustering raises the need further: B36 measured an intraclass correlation of 0.177 within a day and an effective sample of 1,207 for +4 points.

## 10. Decisions requested to open Phase 2

1. **Broker.** Confirm the account: FundedNext Stellar 2-Step (recorded) or FundingPips (mandate).
2. **Phase 2.** Approve writing the two descriptive registrations (cost–geometry map; three-component decomposition). Existing data, zero cost, no strategy selected; each registration is shown before it runs.
3. **Execution data (G-1, G-2).** The MT5 desktop exports: ticks or M1 with spread, Orders with requested prices, Deals, Journal. Raw files stay private; only aggregates are committed. Components D and F cannot start without them.
4. **Unread history (G-3), optional.** Dukascopy 2010–2019, either on the operator's PC or by allowing `datafeed.dukascopy.com` for this environment, after Dukascopy's terms are re-read. Only aggregates committed.
5. **Unchanged.** MetaApi stays blocked; OANDA is unavailable; production, Pine, B15 / B9 alerts, ledgers and B36 / B37 records stay as they are.

**Operating decision now: NO VALIDATED EDGE = NO TRADE.**
