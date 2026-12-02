# Report D — Open-source trading skills: source-code audit and XAUUSD compatibility

## How the three repositories were audited

Each repository was cloned read-only and its source read:

| Repository | Commit | Date | Skills | Python files | Test files | Licence |
|---|---|---|---|---|---|---|
| `Jakeschincariol/day-trader-skill` | `3d0f4ef` | 2026-10-20 | 11 | 24 (standard library only) | 12 (unittest, offline fixtures) | MIT |
| `tradermonty/claude-trading-skills` | `9d83e78` | 2026-12-02 | 94 | 1,190 | 601 (pytest) | MIT |
| `agiprolabs/claude-trading-skills` | `981e1d7` | 2026-09-02 | 68 | 119 | 2 | MIT |

- **No code from any repository was executed.** These are untrusted packages, and this session holds repository credentials. Their test suites are therefore **NOT RUN**. Testing methodology is assessed by reading the tests.
- **What was executed instead:** the Day Trader Skill's Time Machine algorithm was **re-implemented** in `quantum/research/b34.py` (`tm_matrix`, `tm_prob`) and tested on gold. Its Python was not run (D1.6).
- **Nothing was installed or merged.**

## D1. Day Trader Skill (priority)

### D1.1 Architecture

- **Layout:** 11 folders, each with a `SKILL.md` (the instructions Claude follows) and one standard-library Python CLI.
- **Hand-off:** the skills pass work through files in the project's `trader/` folder: `entry.json`, `plan.json`, `timemachine.json` and others.
- **Chain:** scanner → news → entry → exit → **timemachine** → budget → risk → broker. Alerts, analyst and pelosi are side tools.

| Module | Source | What it does |
|---|---|---|
| `trader-scanner/scan.py` | 1,083 lines | Scans US equities for opening-range breakouts, flags and oversold bounces. Uses Nasdaq Trader symbol lists and Yahoo charts. |
| `trader-entry/entry.py` | 960 lines | Opening-range breakout (`orb`) or a level close. Long only ("v2 plans longs only"). Acts on completed bars only; the live tick is dropped. |
| `trader-exit/exit.py` | 735 lines | Stop from opening-range mid / low, a price, a percentage or `atr:K`. Target in R. Refuses a risk under 0.05% of price. Flat by 15:55. |
| `trader-timemachine/timemachine.py` | 956 lines | The Monte Carlo replay and the history replay (D1.3) |
| `trader-budget`, `trader-risk` | 881 / 819 lines | Position size from a budget and a maximum loss. Rule checks that pass or fail each order by fingerprint. |
| `trader-broker/ticket.py` | 720 lines | **Places nothing itself.** Renders the exact arguments for Alpaca's `place_stock_order` connector tool and records an explicit per-order "yes". Paper by default. |

### D1.2 Data and hidden assumptions

- **Data:**
  - Yahoo Finance's unofficial chart API, 60 days of 5-minute bars, which can lag;
  - Nasdaq Trader symbol files, Stooq, SEC EDGAR and the House Clerk.
  - The SEC tools send the user's **name and email** in the User-Agent, by design.
- **Hard-coded US-equity assumptions:**
  - regular session 9:30–16:00 New York (`SESSION_BARS = 78`, `OPEN_MIN`);
  - the NYSE holiday and early-close calendar;
  - long-only plans;
  - cent rounding of US stock prices;
  - opening-range setups that need an opening auction;
  - relative volume from exchange volume.

  None of these holds for spot gold:
  - gold trades 23 hours a day, five days a week;
  - its day rolls over at 17:00 New York, with a daily 17–18 break;
  - spot gold has no traded volume;
  - the plans must be able to sell.

### D1.3 The Time Machine: what it actually computes

Source: `timemachine.py`, `build_pool` (lines 335–343), `simulate` (lines 349–426), `history_replay` (lines 451–492).

**The algorithm:**
1. The pool is every past full session's bar *j* (of the last 60 days), stored as (open, high, low, close) / previous close.
2. One replay starts at the entry price. For each remaining bar *i*, it draws slot *j* = *i* ± 2 at random, draws one past bar from that slot, and scales it to the running price.
3. The stop is checked before the target in every bar.
4. 10,000 replays are run, seed 19.

| Required check | Finding |
|---|---|
| Genuine historical observations? | **Partly.** The bars are genuine. The paths are synthetic: every bar is drawn independently of the one before. The "history" line is genuine, but it is the same 60 days, in-sample, and small (the README's example: 33 trades). |
| Reproduces the original market conditions? | **No.** Independent draws remove volatility clustering, autocorrelation, trend and regime. **The replay never conditions on the setup:** a replay after an opening-range breakout draws from the same pool as a replay at any other time of day. The odds are those of a *random entry at that time of day* with the last 60 days' bar distribution. That is a **matched-random baseline, not a setup probability**. |
| Intrabar TP / SL ordering | Conservative and correct: a bar touching both counts as the stop. A gap through the stop is counted as exactly −1R; the docstring says a real fill can be worse. |
| Spread and slippage | **Not modelled.** R is gross. |
| Sampling leakage | **None found in the pool.** The plan's date and in-progress bars are excluded; tests `test_today_is_not_in_the_pool` and `test_the_in_progress_tick_is_dropped`. |
| Independent validation | **None.** The tests (`tests/test_timemachine.py`, 30+ cases) check determinism ("bit-for-bit with the reel"), seeds, clock and DST handling and data hygiene. No test compares the printed odds with realised outcomes. |
| Calibrated probabilities | **Never measured.** No Brier score or reliability. The verdict bands (within 5 points of break-even = "coin flip"; 5–15 = "leans"; ≥ 15 = "strongly") are fixed heuristics, not significance tests. 10,000 replays reduce Monte Carlo noise only; they do nothing about model error. |

### D1.4 Security and licence

- **Code execution and permissions:** no `subprocess`, `eval` or `exec`. Network access is `urllib` to the data hosts listed in D1.2.
- **Orders:** nothing sends an order. Orders go only through Claude's Alpaca connector, with "Allow once" per order, and the skill tells the user never to set "Always allow".
- **Licence:** MIT, compatible with reuse with attribution.

### D1.5 Reusability for XAUUSD

- **The code:** not reusable as is. Every module assumes US equities, NYSE sessions, long-only plans and Yahoo data.
- **Practices worth keeping:**
  - seeded, reproducible replays;
  - refusing in-progress bars;
  - an explicit per-order approval record.

  The website already has all three. The forward ledger is append-only, the alerts are never auto-executed, and the research is seeded.
- **The Time Machine method:** its useful core, the TP-first rate of a stop / target geometry with no conditioning, is what B33 Part A already measured on 6.7 years of genuine gold entries: 77,000+ per stop, S / (T + S) within about 1 point. The method's capacity to give a *setup-specific* probability was tested on gold (D1.6).

### D1.6 The Time Machine adapted to gold: B34 Part D result

The method was re-implemented, not run:
- **Pool:** the previous 60 trading days of 5-minute bars, by 5-minute slot of the New York trading day (276 slots), ± 2 slots.
- **Replays:** 1,000 per entry over the next 288 bars (24 hours).
- **Rules:** the stop is checked first; no costs, as in the original.
- **Geometry:** TP +$10 × s, SL −$13 × s.
- **Tests:** the re-implementation passes the B34 tests. The pool holds only earlier trading days, a bar touching both levels counts as the stop, and on a driftless walk it reproduces S / (T + S) within 0.05.

| Entries (out-of-sample) | n decided | Realised TP-first | Mean P_TM | Brier (P_TM) | Brier (constant 56.5%) | Brier skill [95%] | AUC | Calibration slope | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1,500 random hourly entries | 1,495 | 57.5% | 56.1% | 0.2451 | 0.2444 | −0.003 [−0.014, +0.008] | 0.529 | 0.41 | **NOT RELIABLE** |
| 1,500 mechanism trades (B34 units) | 1,499 | 56.8% | 56.2% | 0.2505 | 0.2453 | **−0.021 [−0.033, −0.009]** | 0.473 | −0.43 | **NOT RELIABLE** |

**What the numbers show**
- **The average is right.** The Time Machine's mean probability (56.1–56.2%) reproduces the geometric no-edge rate (56.5%) and the realised rate (56.8–57.5%).
- **The entry-by-entry differences are noise:**
  - AUC is about 0.5.
  - The calibration slope is 0.41, or negative for mechanism trades. A slope of 1 would mean its spread is right; below 1 means it is too confident; negative means it points the wrong way.
  - For mechanism trades it is significantly *worse* than quoting the constant 56.5%: its Brier score is higher, with a confidence interval wholly below zero.
- **Reliability:**
  - When it said 60–70%, mechanism trades won 56.0%.
  - When it said 40–50%, they won 59.7%.

  Full table: `research/B34_TABLES.md` §D; record `research/results/b34_2026-12-02.json` `time_machine`.

**Can it become a reliable XAUUSD TP-first probability engine? No, not by adaptation.**
- **What it measures:** it can only reproduce the unconditional rate of a geometry, which S / (T + S) already gives exactly.
- **What it cannot measure:** a setup-specific probability. That needs a model that conditions on the setup and is validated out of sample, and B34 Part C found none.
- **Why more replays do not help:** a larger replay count, 10,000 against our 1,000, reduces only the Monte Carlo noise, about ±1.6 points at 1,000. It does not touch the model's error.

## D2. tradermonty / claude-trading-skills

- **Architecture:**
  - 94 skills, each with `SKILL.md`, `scripts/` and `scripts/tests/`;
  - agents, commands, YAML workflows and a `skills-index.yaml`;
  - **macOS `launchd` jobs** (`launchd/*.plist`) run `scripts/run_skill_generation_pipeline.py`, which calls `claude -p` unattended to write and improve skills on a schedule.
- **Data dependencies:** FMP API (`FMP_API_KEY`, 420 references), FinViz / FinViz Elite, Alpaca (positions; a short-inventory adapter), CFTC COT via FMP, and economic calendars. Mostly US equities.

**Skills relevant to this objective:**

| Skill | What the source does | Usable for XAUUSD +$10 before the stop? |
|---|---|---|
| `mt5-robot-tester` | Drives the MT5 Strategy Tester on Windows (`terminal64.exe`, `Model=4` real ticks). Round 1 runs one backtest per symbol. Round 3 optimises each input in turn (± 50%, step 5%) **on the same period**, with **`ForwardMode=0`** (`mt5_batch_tester.py` line 271), so there is no forward segment. Finalists need profit ≥ 4 × deposit and drawdown ≤ 12%. | **No as a validator.** Choosing finalists by in-sample optimised profit is selection bias by construction, with no out-of-sample test, no matched random and no multiple-testing control. The INI generation is reusable only to run a fixed EA on MT5 ticks. |
| `backtest-expert` | `evaluate_backtest.py` scores **user-entered summary statistics** (trade count, win rate, average win and loss, years, number of parameters, whether slippage was tested). The methodology text recommends walk-forward and slippage stress. | **No.** It cannot check a backtest; it grades the numbers it is given. |
| `futures-position-sizer` | Contract sizing with pinned specifications. GC is 100 oz, $0.10 tick, $10 per tick, which matches CME. | For GC / MGC only. Spot CFD lots at the operator's broker need its own contract specification, which is unverified (Report A5). |
| `cot-contrarian-detector` | Weekly COT index, Shapiro's method | A weekly signal; no bearing on a move within hours. The engine already reads COT. |
| `economic-calendar-fetcher`, `fxmacrodata-calendar` | Event calendars through FMP / fxmacrodata | **Could supply what O (news exclusion) lacks:** a real event calendar (Report E, G-08). It needs an API key and would be a new external dependency. |
| `residual-edge-analyzer` | OLS attribution of a return series to declared exposures, with HAC inference | Useful as a diagnostic for return series. It does not measure TP-first. |
| `signal-postmortem` | Outcome logging and feedback | The forward ledgers already do this, append-only and hash-checked. |
| `data-quality-checker` | Checks **documents and blog text** for unit, notation and date errors | Not market-data validation |

- **Tests:** 601 files. They test code paths against mocked API responses. None tests predictive validity on any market, gold included.
- **Security:**
  - The `launchd` + `claude -p` automation runs unattended agent sessions that write code. Do not install it in a trading environment.
  - It needs FMP, FinViz and Alpaca keys.
  - The MT5 tester, to its credit, refuses to auto-discover a terminal, so a live terminal is not driven by accident.
- **Licence:** MIT.

## D3. agiprolabs / claude-trading-skills

- **Architecture:** 68 skills, mostly `SKILL.md` knowledge pages with demonstration scripts; 2 test files in the whole repository.
- **Focus:** crypto and Solana DeFi (Helius, Jito bundles, Raptor DEX, pump.fun), prediction markets (Kalshi, Polymarket) and generic quantitative topics.

| Skill | What the source does | Assessment |
|---|---|---|
| `signal-classification` | XGBoost / LightGBM with walk-forward splits and an embargo equal to the label horizon (`train_classifier.py` lines 149–180). It runs on **synthetic data with an embedded signal** by default. | The split design is sound and B34 uses the same idea. However, `optimize_threshold` (lines 334–372) picks the threshold that maximises profit factor **on the pooled out-of-sample predictions** and then reports that profit factor (lines 568–573). That is selection on the test set, so the reported result is optimistic. |
| `walk-forward-validation` | Purged / embargoed folds and an overfit detector | A conceptually sound template; it duplicates `quantum/research/harness.py` (`purged_folds`, `pbo_cscv`, `deflated_sharpe`). |
| `kelly-criterion` | Full / fractional Kelly from an estimated win rate, for crypto | **Must stay disabled here.** No probability is validated (Report C). |
| `slippage-modeling` | Slippage from **AMM liquidity depth** | Not applicable to spot gold |
| `regime-detection`, `volatility-modeling`, `feature-engineering`, `exit-strategies` | Demonstration scripts | Generic; nothing gold-specific; no validation on real data |
| `raptor-dex`, `jito-bundles`, `dex-execution` | **Signs and submits on-chain transactions with a Base58 private key from the environment** (`raptor_swap.py` lines 18, 128–160) | **Real-money execution capability. Must never be installed here.** |

**Licence:** MIT.

## D4. What any reuse would need for XAUUSD

| Requirement | What gold needs | Where it already exists here |
|---|---|---|
| Spot instrument | XAU/USD spot, not equities or GC futures. GC differs by the carry and **rolls**: about +$25 since the front-month roll on 25 Nov 2026 (Report E, G-06). | `quantum/data/sources.py` (Twelve Data spot) |
| MT5 pricing and execution | The broker's quotes differ from the vendor's: the operator's offset, spreads $0.45–0.80 measured. Lot = 100 oz is assumed. Execution manual only. | `MT5_PRICE_OFFSET`; `docs/final_audit/BROKER_COST_VALIDATION.md` |
| TradingView data | TradingView is display only (Amendment 6). Its OANDA feed differs from Twelve Data by cents to dollars. | Report A2 |
| OANDA / verified sources | OANDA practice ticks are display only (relay). A second spot reference was cross-checked against GC (Report E, G-06). Dukascopy access is available in the cross-check tool but the scheduled run uses GC. | `audit/tools/xcheck_dukascopy.py` |
| Sessions | 23 / 5. The New York 17:00 rollover, the daily 17–18 break and the Sunday open; the weekly closure dropped. | `quantum/sessions.py`, `sources.trading_week_only` |
| Costs | Session spread, slippage, commission, release-time widening, stop slip | `quantum/research/b32.trade_cost` (modelled) |
| Volume | Spot has none. Futures volume is a proxy and is labelled so. | Report A7 |

## D5. Verdict

**None of the three repositories contains a module that improves or validates XAUUSD TP-first accuracy.**

- **What the Day Trader Skill's Time Machine is:** a seeded, conservative, well-tested *baseline* generator. On gold its replay odds reproduce the geometric S / (T + S) and do not separate winning entries from losing ones (D1.6). It is not a probability engine for setups.
- **What carries over:** the useful practices are already in this repository.
- **What must not be installed:** the crypto execution skills and the unattended `claude -p` automation.
- **Recommendation:** nothing is proposed for production.
