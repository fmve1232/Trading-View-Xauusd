# XAUUSD Quantum: audit pack

**Date: 22 December 2026. Code: `310b3197f`. Records read: 22 December 2026, 22:12 UTC (`forward-ledger` at `c30d3b5b8`).**
Every number below refers to this date, this commit and this read time, unless its row says otherwise. The pack of 26 November is
kept in [`audit/AUDIT_PACK_2026-11-26.md`](audit/AUDIT_PACK_2026-11-26.md) and is superseded.

## Summary for the auditor

The platform works and records honestly, but no entry rule has a proven edge. The project's own conclusion is NO VALIDATED EDGE = NO TRADE.

1. **What it is.** A cloud system that reads gold prices every 15 minutes, runs a frozen market engine, publishes a website and sends
   phone alerts. It never places trades.
2. **What works.** Published values, alert directions and record order were checked on 21 December and no error was found beyond rounding (MEASURED).
3. **What fails.** The engine's probability is wrong, and the live trades lose 0.184 R each on average, before any broker surprises (MEASURED, simulated fills).
4. **What was searched.** 4,505 rules were scored on outcomes, on all branches, up to 26 December 2026 (MEASURED). None is better than the luck of that search,
   and none beat random entries after costs on data it had not seen.
5. **What can still confirm a rule.** Only forward trades. Every historical period has been read, so past results on them are exploratory out-of-sample.
6. **What is asked of you.** Check the conclusion, the evidence behind it and the gaps below, and add the gaps this pack misses.

## Accuracy status

Accuracy here means that every claim has evidence that can be re-run. It says nothing about trading performance. Green: executed on the date
of this pack and complete. Amber: executed, with a stated part missing. Red: not done.

| Dimension | Status | What was found | What is missing | Verify with |
|---|---|---|---|---|
| Cost model | **Amber** | Contract, commission, swap and spread by session MEASURED, each with source and date. The closest strategy earns +0.003 R [−0.070, +0.075] at the measured cost and stops breaking even at 1.07 × that cost | Entry slippage and news spreads are ASSUMED; their sensitivity is in [Costs](COSTS.md) | `python audit/tools/cost_model.py` |
| Trial count (N) | **Green** | One append-only ledger, one rule a line, over 110 branches: 4,505 rules scored up to 26 December (MEASURED). No verdict turned positive | — | `python audit/tools/trial_count.py`; `python audit/tools/n_recompute.py` |
| Data partition integrity | **Green** | Every read logged: 35 of 65 studies read a contaminated period (MEASURED). Amendment J makes the forward period the only confirmation set | The lost seal itself cannot be repaired | `python audit/tools/data_access_check.py` |
| Forward record durability | **Amber** | 5,290 consecutive ledger saves since 27 September: no record lost, one display-log line rewritten and explained (MEASURED); all 590 setups recovered, and each finished one is logged from the merge of 23 December on | 4h samples need until 2028. [Amendment K](PROPOSED_AMENDMENT_K.md), approved on 23 December, reads 1h and 4h together by 30 June 2027 | `python audit/tools/ledger_durability.py --all`; `python audit/tools/forward_reachability.py`; `python audit/tools/amendment_k_read.py` |
| Freeze-key consistency | **Green** | 4,139 trades checked against the key of their time: 0 unexplained (MEASURED). 15 trades of the closed arm H6 isolated in `research/lineage/h6_pre_f_trades.json` | — | `python audit/tools/freeze_key_audit.py` |
| Delivery proof | **Amber** | Sent, accepted, failed and retried are counted by day: 99.1% accepted by ntfy, 18 main messages lost (MEASURED) | Nothing reports what the phone showed. Only 5 test alerts were confirmed by a person | `python audit/tools/delivery_report.py` |
| Quality gates | **Amber** | All 24 mutation tests and the checks of wiring, frozen files, freeze keys and records succeeded on GitHub (MEASURED, `quality-gates` run [51198732249](https://github.com/fmve1232/Trading-View-Xauusd/actions/runs/51198732249)). The weekly archive of the forward tools succeeded in a trial (`forward-archive` run [51196021223](https://github.com/fmve1232/Trading-View-Xauusd/actions/runs/51196021223)) | Blocking a merge needs branch protection, which only the operator can set; the first weekly archive is due on Saturday 26 December | `python audit/tools/run_mutations.py` |
| Metadata consistency | **Green** | One date, one commit, one read time; every table carries a label | — | `python audit/tools/metadata_check.py` |

## Labels

| Label | Meaning |
|---|---|
| MEASURED | computed by running a command on 21 or 22 December 2026 |
| RECORDED | read from a committed record, not recomputed for this pack |
| ASSUMED | nobody has verified it |
| NOT RUN | not executed |

A table with one label for every number carries it in the line above the table.

## Part 1. The system today

### Baseline to audit

Audit this commit and this freeze key; earlier packs describe older ones. All RECORDED, except the file hashes (MEASURED).

| Item | Value |
|---|---|
| Production commit | `310b3197f` (merge of pull request #192, 22 Dec 2026, 22:36 UTC) |
| Engine freeze key | `744b1af2106fd6b4:fd1bc3030895d77e`, version Q7.2-web.11, since 3 Dec 2026, 21:52 UTC |
| Records read | `forward-ledger` at commit `c30d3b5b8`, 22 Dec 2026, 22:12 UTC |
| Frozen TradingView files | 7 of 7 hashes match on 22 Dec |
| Engine costs | Spread $0.37, slippage $0.20 a side, commission $6 a lot |

The accuracy work itself was merged into production on 23 December 2026, after this pack's date. It changes no engine file and no freeze key, so the
baseline above stays valid.

### How the system runs

One run every 15 minutes feeds the records, the page and the phone.

```text
Twelve Data gold candles ─┐
Yahoo, FRED, CFTC ────────┼─> site run on GitHub Actions, every 15 minutes
Cloudflare scheduler ─────┘     1. test gate (full suite once a day and after every code change)
                                2. engine, frozen: 7 forward-test arms on 5 timeframes
                                3. monitors: breakouts, sweeps, zones, entry checks
                                4. records and alerts
                                     ├─> forward-ledger branch (never rewritten)
                                     ├─> website (GitHub Pages) <── relay on Cloudflare: live OANDA ticks
                                     └─> phone, main topic
fast lane on Cloudflare: checks each 15m close itself ──> phone, fast topic (if ntfy refuses, a GitHub job sends it)
```

Everything runs in the cloud on free plans; no PC is needed and nothing places trades. The operator reads the alerts and trades by hand in MT5.

### What has been achieved

The platform is built, runs unattended and records what it does. The one goal not reached is an entry rule with a proven edge. Counts are RECORDED unless marked.

| Area | What exists now | Evidence |
|---|---|---|
| Automated platform | Runs every 15 minutes while gold trades, in the cloud, at no cost and with no PC | Last 1,000 finished runs (8–22 Dec): 989 succeeded, 10 failed, 1 cancelled (MEASURED) |
| Phone alerts | Two ntfy topics: main (breakouts, sweeps, zones, news, reports) and fast (sweeps, ENTRY READY) | 1,978 main messages accepted by ntfy since 15 Nov, 18 lost (MEASURED). Accepted by ntfy is not delivered to the phone. Median 4.2 minutes after the candle closes |
| Correct values | Every published indicator can be recomputed from raw candles | 97,500 values recomputed on 21 Dec by code that shares nothing with the engine: 0 wrong beyond rounding (MEASURED) |
| No look-ahead | Past values and markers are not changed afterwards | 213,176 past values and 1,341 markers compared with a build cut on 17 Dec: none backdated, none gone (MEASURED) |
| Forward testing | Seven engine arms on five timeframes, frozen by a code-and-settings key; any engine change restarts the test | Current key since 3 Dec: 1,103 closed trades, of which 1,000 are the H4 arm's (MEASURED) |
| Lasting records | Each sweep and breakout is logged once per version, with a hash | 816 events since 26 Nov (616 breakouts, 200 sweeps); 5,290 consecutive ledger saves since 27 Sep without a lost record (MEASURED) |
| Broker costs | Contract, commission, swap and server clock read from the operator's own account; spread measured on 47,274 one-minute bars | [Costs, field by field](COSTS.md); entry slippage and news spreads are ASSUMED |
| Research | Rules registered before the code and the result, each compared with matched random entries | 52 registration files; 4,505 rules scored on all branches up to 26 December (MEASURED, [N recomputed](N_RECOMPUTATION.md)) |
| Live ticks | Cloud tick footprint day and night; a feed for the operator's own broker (cTrader demo) is built | The cTrader feed is NOT RUN: the broker account is awaiting approval |
| Website | Trading-terminal design, TradingView-style chart, installable app, same layout on phones | 7 tabs on 5 timeframes checked on desktop, iPhone and Android on 21 Dec |
| Quality control | Tests run before every change goes live and once a day in production | 2,096 Python tests passed, 1 skipped; 105 JavaScript tests passed (MEASURED on the production commit; 2,151 passed, 1 skipped on the accuracy branch); mutation tests on the critical rules |
| Governance | Every operator decision, engine amendment and rejected method is written down | [Decision log](DECISION_LOG.md), 19 amendments in the [pre-registration](../audit/PREREGISTRATION.md) |

### Live results

The live record shows no edge: the largest arm loses money, and the alerts reach +$10 less often than their stop and target sizes alone would give. All fills are simulated on vendor prices; none is a broker fill. All numbers are MEASURED from the records, at the frozen engine's cost of $0.83.

#### Forward test of the engine

The H4 "Playbook" arm under the current key, 3 Dec 21:52 UTC to 22 Dec 22:12 UTC. R is the planned loss of one trade.

| Timeframe | Trades | Won, % [95%] | Mean net R [95%] | Sum R |
|---|---|---|---|---|
| 5m | 609 | 29.7 [26.2, 33.5] | −0.206 [−0.269, −0.139] | −125.4 |
| 15m | 202 | 38.1 [31.7, 45.0] | −0.061 [−0.162, +0.044] | −12.2 |
| 30m | 124 | 41.1 [32.9, 49.9] | −0.070 [−0.197, +0.062] | −8.7 |
| 1h | 51 | 41.2 [28.8, 54.8] | −0.099 [−0.294, +0.105] | −5.1 |
| 4h | 14 | 78.6 [52.4, 92.4] | +0.225 [+0.006, +0.441] | +3.1 |

The 4h result comes from wide stops (about $75) and only 14 trades. Random entries with the same stops reached +$10 in 86% of cases. The other arms have 1 to 16 trades each, and all but one are negative.

Pooled over all arms to 21 Dec, 1,006 trades averaged −0.184 R [−0.242, −0.113]. That is −0.089 R [−0.145, −0.020] against matched random entries.

#### Alerts sent to the phone

MEASURED on 21 Dec, 19 Nov to 21 Dec: how often price moved $10 the alert's way before its stop.

| Alert | Decided | Reached +$10 | No-edge rate | Needed after cost | Mean net R |
|---|---|---|---|---|---|
| Breakout, entry at the confirmation close | 342 | 62.3% | 66.3% | 69.3% | −0.096 |
| Breakout, limit order at the level | 232 | 44.8% | 51.1% | 55.5% | −0.193 |
| Sweep, stop at the wick | 143 | 27.3% | 34.1% | 40.1% | −0.373 |

Each alert says "Entry: Not validated".

#### Registered forward tests

RECORDED. When each record reaches its registered sample is projected in [Forward reachability](FORWARD_REACHABILITY.md). The primary decision, the Treatment arm on 1h, has 3 of 50 trades; at that rate it ends as "insufficient data" on 31 March 2027.

| Test | Since | Result so far | Next look |
|---|---|---|---|
| B9, liquidity grab, ±$13 | 4 Nov | 25 of 54 reached the target (46.3%) | Not proven at the looks at 30, 40 and 50 |
| B15e, engine signals, ±$13 | 3 Dec | 6 of 14 | At 30 |
| B15, B15b, B15c, B15d | 6 Nov to 3 Dec | 13, 20, 2 and 0 results | Ended by engine changes, no verdict |
| Level setups, +$15 before −$13 | 6 Nov | 215 of the newest 500 (43.0%); no-edge rate 46.4% | Descriptive |
| Sweeps, 100 decided per timeframe | 23 Nov | 15m 103, 30m 24, 1h 16, 4h 7 | These counts are description only. [Amendment K](PROPOSED_AMENDMENT_K.md) registers the test and counts from 23 December, 23:00 UTC |
| C1, $10 confirmation | 10 Nov | 763 setups: 197 confirmed, 485 invalidated, 81 expired | Descriptive |
| QPEE-CF1 part B, two breakout leads | 21 Dec | Not read yet, by design | At 30 events of each rule, or end of 2028 |
| Tick-source check, 14 days | 17 Dec | 41 of 45 trading hours outside its limit by 21 Dec | About 31 Dec |

### Latest internal audit

The software does what it says; the probabilities and the entries fail. MEASURED. This was an internal audit on 21 December by the same assistant that built the system, using code that imports nothing from the engine.

| Question | Result | Evidence |
|---|---|---|
| Are the published values right? | Yes | 97,500 values on four timeframes: 0 wrong beyond rounding |
| Right order, nothing repainted? | Yes | 213,176 past values and 1,341 markers: none backdated |
| Right direction? | Yes | 6,302 checks on 2,033 phone message blocks: 0 wrong |
| Does the software work? | Yes | Full test suite; 7 tabs on 5 timeframes on three device types |
| Are the probabilities calibrated? | **No** | 54% stated, 26% happened (43 trades) |
| Is there an edge? | **No** | −0.184 R a trade; −0.089 R against random entries |
| Is 90% success in every trade possible? | **No** | See below |

**Why 90% is not a target the system can meet.** Without skill, a $13 stop and a $10 target win 56.5% of the time. Measured on 10,848 entries from 28 Sep to 18 Dec, it was 56.5%. A win rate above 90% needs a stop near $100, and that loses money after costs:

| Stop, with a +$10 target | Won | Needed after a $0.90 cost | Mean net R |
|---|---|---|---|
| $13 | 56.5% | 60.4% | −0.065 |
| $30 | 74.8% | 77.2% | −0.032 |
| $50 | 83.0% | 84.8% | −0.021 |
| $100 | 90.5% | 91.7% | −0.013 |

The audit made 10 findings. Four are fixed (pull requests #190 and #191); the others are in the gap register. [Full audit report](audit/THIRD_PARTY_AUDIT_2026-12-21.md).

### The gaps that matter most

Numbers are MEASURED, except where a line says otherwise.

1. **No proven edge.** No entry rule beats random entries after costs. More features on the same price data have not changed this.
2. **No independent review until now.** One AI assistant wrote the code, the tests, the studies and the audits.
3. **The engine reads the least accurate price source.** It is $0.66 from the other live prices at the median, while 44% of sweep alerts were decided by less than that.
4. **Costs and fills are partly assumed.** Entry slippage and news spreads have never been measured, and no real trade has been compared with the system's record. At the measured cost the closest strategy, session continuation, earns +0.003 R a trade [−0.070, +0.075], which is not distinguishable from zero ([Costs](COSTS.md)).
5. **The primary forward test is slow.** Only forward trades can confirm a rule, the test has restarted 10 times, and its deciding arm has 3 of 50 trades.
6. **The $650 limit can be broken by a price gap.** A stop order does not guarantee the loss.

The complete list, with evidence and what would close each one, is in Part 4.

### Rules the project works under

- **Target:** phone alerts from which gold moves at least $10, preferably $15 to $20, before the stop. The most that may be lost on one trade is $650 including costs.
- **No validated edge = no trade** (operator decision, 8 Dec 2026).
- No stop or target is moved to improve a win rate, and no artificial signals are added.
- Nothing is called PASS, validated or calibrated unless it was run and the evidence supports it.
- A new strategy, search or forward recorder needs a written proposal and the operator's approval. So does any production change.
- Nothing may cost money, and no trading account may be connected to place trades.
- Account logins, passwords and raw statements are never shared or stored. The auditor should not ask for them.

### Where everything is

| What | Where |
|---|---|
| Repository (public) | [fmve1232/Trading-View-Xauusd](https://github.com/fmve1232/Trading-View-Xauusd) |
| Website | [XAUUSD Quantum](https://fmve1232.github.io/Trading-View-Xauusd/) |
| Production code | Branch `claude/audit-prompt-real-artefacts-nekqv6` (the default branch) |
| Forward ledgers, alert log, outcomes | Branch `forward-ledger` |
| Price store and alert state | Branch `market-data`, replaced at every run |
| Fast-lane records; tick-check log | Branches `fast-lane-records`, `tickcheck-log` |
| Research bars, order flow, macro | Branches `research-data`, `research-orderflow`, `research-macro` |
| Decisions; amendments; rejected methods | [Decision log](DECISION_LOG.md); [pre-registration](../audit/PREREGISTRATION.md); [rejections](../research/REJECTIONS.md) |
| How the website differs from the TradingView scripts | [Platform notes](PLATFORM.md) |
| Earlier audits | [14 Nov](audit/INSTITUTIONAL_AUDIT_2026-11-14.md), [28 Nov](final_audit/FINAL_AUDIT_2026-11-28.md), [7 Dec](forensic_audit/REPORT_H_VERDICT.md), [21 Dec](audit/THIRD_PARTY_AUDIT_2026-12-21.md) |

## Part 2. Features and tests

Production has 43 Python modules, three Cloudflare services and a static website. All 50 settings the code reads are passed to it, and no code is left unused (MEASURED). Test files are in `tests/`.

**Live** means running in production. **Display** means shown on the website only. **Off** means built but switched off.

### Data and scheduling

| Feature | Code | Tests | Status |
|---|---|---|---|
| Run every 15 minutes, with a slot after the daily close | `scheduler/worker.js` | `scheduler.test.mjs` | Live |
| Backup timer that stands down when the main one ran | `quantum-site.yml` | `test_site_gate` | Live |
| Gold candles, spot, 5m to 4h | `quantum/data/sources.py`, `market.py` | `test_engine`, `test_live_path`, `test_tf30` | Live |
| Dollar, yields, index, silver, volume and positioning series; an old value stops counting | `sources.py`, `market.py` | `test_macro_factors` | Live |
| Weekly price cross-check against COMEX futures (Dukascopy on request) | `audit/tools/xcheck_dukascopy.py` | `test_xcheck` | Live (scheduled) |
| Live gold ticks and tick footprint, day and night | `relay/worker.js` | `relay.test.mjs`, `test_relay` | Display |
| Hourly check of the live tick source against three others | `audit/tools/tick_source_check.py` | `test_tick_source_check` | Live (records) |
| Broker prices from the operator's cTrader demo | `relay/ctrader.js` | `ctrader.test.mjs` | Built, waiting for account approval |
| Tick footprint from the operator's own MT5 | `mt5/XAU_Footprint_Sender.mq5` | `test_mt5_footprint_ea` | Optional; not compiled in the repository |
| Broker feed through MetaApi | `quantum/mt5.py` | `test_mt5` | Off |

### Engine and forward test

| Feature | Code | Tests | Status |
|---|---|---|---|
| Market engine: structure, liquidity, value gaps, order blocks, volume profile, sessions, higher timeframes, macro | `engine.py`, `features.py`, `analog.py`, `ta.py`, `sessions.py` | `test_engine`, `test_ta`, `test_independent_math` | Live, frozen |
| Freeze key over code and settings; any change restarts the test | `holdout.py` | `test_integrity`, `test_engine_forward` | Live |
| Fills that respect price gaps and charge costs | `backtest.py` | `test_backtest_gaps` | Live, frozen |
| Arms: treatment, control, challenger | `engine.py`, `backtest.py` | `test_engine`, `test_gate_sides` | Live |
| Arms H2, H3, H4, H5 | `arm_h2.py` to `arm_h5.py` | `test_h2` to `test_h5` | Display and records |
| Arm H6 | `arm_h6.py` | `test_h6` | Closed, final record kept |
| Per-trade diagnostics | `trade_diag.py` | `test_trade_diag` | Live (records) |

### Monitors

These describe what price did. None is a validated entry.

| Feature | Code | Tests | Status |
|---|---|---|---|
| Breakouts on M15, M30, H1 and H4: detected, confirmed, retest, failed, +$10 / +$15 / +$20 | `breakouts.py` | `test_breakouts`, `test_breakouts_a5` | Live, phone |
| Sweeps at every 15-minute close, with context lines | `sweeps.py` | `test_sweeps` | Live, phone |
| Levels watched: previous and current day, week, month, sessions, swings, equal highs and lows, ranges | `breakouts.py`, `sweeps.py` | `test_breakouts_a5` | Live |
| Key zones and structure | `keyzones.py` | `test_keyzones` | Live, phone |
| $10 confirmation before an entry is offered, with a $650 plan | `confirm_entry.py` | `test_confirm_entry` | Live, phone |
| Entry price check and price path after an alert | `entry_intel.py` | `test_entry_intel` | Display |
| Two-stage confirmation panel; data-quality layers | `confirm_panel.py`, `confirm.py` | `test_confirm_panel`, `test_confirm` | Display |
| Five-module shadow test | `shadow.py` | `test_shadow` | Live (records) |
| Economic calendar and news | `events.py`, `news_calendar.py` | `test_pine_v92_port` | Display, phone |

### Phone alerts

| Feature | Code | Tests | Status |
|---|---|---|---|
| Main topic: messages, grouping, freshness limit, one retry | `notify.py` | `test_notify_delivery`, `test_alert_quality`, `test_stale_gate_paths` | Live |
| Fast topic: sweep and ENTRY READY at each 15-minute close | `fastlane/worker.js`, `rule.js`, `sweep.js` | `fastlane.test.mjs`, `test_fastlane`, `test_fastlane_sweeps` | Live |
| Refused fast alerts sent from GitHub at once | `fast-send.yml` | `test_fast_send` | Live since 22 Dec |
| Last fallback: the website's run sends them | `notify.py` | `test_fast_fallback` | Live |
| Plan sized to $650 including costs | `notify.py` | `test_notify_plan`, `test_risk_sizing` | Live |
| "Not validated" line first; measured base rates instead of a promise | `notify.py`, `confirm_entry.py` | `test_alert_disclaimer`, `test_uncalibrated_labels` | Live |
| Delivery log with five separate delivery states; outage notice | `notify.py`, `outage_notice.py` | `test_delivery_status_tool`, `test_outage_notice` | Live |
| Daily and weekly report | `notify.py` | `test_daily_report_split` | Live, phone |

### Records

| Feature | Where | Tests | Status |
|---|---|---|---|
| Forward ledgers per arm and timeframe, with archives of older keys | `forward-ledger` branch, `holdout/` | `test_engine_forward` | Live, never rewritten |
| Sweep and breakout outcomes, one line per version with a hash | `forward-ledger`, `outcomes/` | `test_outcomes` | Live |
| Finished setups, one line each, without the 500 limit | `quantum/outcomes.py` | `test_outcomes` | Live since 23 Dec |
| Phone delivery log | `forward-ledger`, `notifications/` | `test_notify_delivery` | Live |
| Data revisions and run manifests | `forward-ledger`, `revisions/`, `manifests/` | `test_manifest_env` | Live |
| Registered forward tests | `forward-ledger`, `research_forward/` | `test_grab_forward`, `test_setup_live` | Live |
| Fast-lane records | `fast-lane-records` branch | `fastlane.test.mjs` | Live, hourly |
| Manual MT5 trade ledger, hash-chained | `manual_ledger.py` | `test_manual_ledger` | Built, not in use (needs a private place) |

### Website

| Feature | Code | Tests | Status |
|---|---|---|---|
| TradingView-style chart with structure labels, sweeps, 4-hour levels and live candles | `site/app.js` | `test_site_h4_levels`, `test_site_terminal` | Live |
| Dashboard laid out like the TradingView table; every cell mapped to its source | `site/bbg.js` | `bbg.test.mjs`, `test_site_bbg` | Live |
| Right panel: watchlist, gold details, news, performance, sentiment gauge | `site/app.js`, `macro_panel.py` | `test_macro_panel` | Live |
| Decision card: bias, trigger, invalidation, reason | `site/app.js` | `test_site_terminal` | Live |
| Phone layout, installable app | `site/pwa.js`, `site/sw.js` | `test_site_phone`, `test_site_webview`, `pwa.test.mjs` | Live |
| Check after publishing that the live page is the new one | `smoke.py` | `test_smoke` | Live |

### Quality control

| Control | Where |
|---|---|
| Full tests on every pull request and once a day in production | `pr-checks.yml`, `quantum-site.yml`, `test_site_test_key` |
| Research code can never be imported by production | `test_integrity` |
| Frozen files and freeze key checked before and after each change | `audit/tools/protected_check.py` |
| Independent recomputation of values, messages and sequence | `audit/tools/third_party_audit.py`, `test_third_party_audit` |
| Mutation tests: the code is broken on purpose and the tests must notice | `audit/tools/*mutation*.py`; `quality-gates.yml` on every pull request since 23 Dec |
| Wiring check: every setting is passed, nothing unused | `audit/tools/inventory.py`, `test_inventory` |
| Reference scripts for TradingView, frozen | `artefacts/`, 7 files, hashes in `audit/MANIFEST.sha256` |

## Part 3. Research record

No study found an entry that beat matched random entries and made money after costs on data it had not seen. The operating rule since 8 Dec 2026 is NO VALIDATED EDGE = NO TRADE.

**Wording.** Validation, holdout and 2026 data have been read by many studies ([data access log](DATA_ACCESS_LOG.md)). Results on them are **exploratory out-of-sample**: they can reject a rule and cannot confirm one. The only confirmation set is the forward period (Amendment J). All results are RECORDED unless marked.

### How the studies were run

1. The rule, sample and pass line are committed before the code, and the code before the result.
2. Each entry is compared with random entries of the same direction, period, stop and target.
3. Costs are charged on every trade. A candle that touches both stop and target counts as a loss.
4. Several rules in one study are corrected together (Holm). Intervals are clustered by day.
5. Over the whole programme, 4,505 rules were scored up to 26 December. Luck alone would give a best z of 3.66; the best found is 2.51 (MEASURED, [N recomputed](N_RECOMPUTATION.md)).

With no skill, the chance of reaching a target T before a stop S is S / (S + T). For +$10 against $13 that is 56.5%, and 77,625 random entries from 2020 to 2026 gave 56.2%.

### Studies since 26 November 2026

| Study | Question | Sample | Result | Verdict |
|---|---|---|---|---|
| B32 | 36 setup families and a selection model | About 10,000 fills | +$10 first about 56%, within 3 points of random; model AUC 0.49–0.51 | Not supported |
| B33 | +$10 before a structural or $13 stop | 473,641 five-minute bars, 2020–2026 | No method beats random or covers costs | Not supported |
| B34 | 74 mechanism and timeframe units, 222 filtered, 3 models | 2020–2026 | Best unit +4.1 points, Holm p 0.073, net R around 0 | 0 supported |
| B35 | 11 statistical techniques (Bayesian, regime, change-point, others) | 78,148 rows | AUC 0.49–0.52; no skill | Not supported |
| B36 | Multi-bot system: 5 models, 4 combiners, 10 entry methods | 2020–2026 | Chosen model equalled the base rate; every method lost | Rejected |
| B37 | Stop entry after a sweep ("Method E") | Exploratory out-of-sample data | Its gain was only trading less; −0.174 and −0.133 R a trade | Permanently rejected |
| G5-SENS | Engine settings, one at a time | 144 cells, 2020–2023 | 0 cells reliably positive | Diagnostic only |
| QPEE-A | Cost and stop / target map | 78,286 entries | Random entries lose 0.07–0.14 R after costs | Descriptive |
| QPEE-B | Why the engine's entries lose | Forward record and history | Waiting costs 0.037–0.093 R; gains come only from skipping trades | Descriptive |
| QPEE-SW1 | Liquidity sweeps of major levels | 4,878 sweeps, 2010–2017 ticks | All 8 candidates fail on the second period | No edge |
| QPEE-NR1 | Breakouts without a retest, pullback depth, current-day levels | 5,699 breakouts, 2010–2017 | All 26 candidates fail | No edge |
| QPEE-LB1 | Sweeps and breakouts of day, week, month and swing levels | 2018–2019, read once | 22 fail, 3 too few trades | No edge |
| QPEE-TF1 | Tick flow in the alert candle | 2010–2019 ticks | All 4 filters fail, net R below 0 | No edge |
| QPEE-SQ1 | Day sequence of previous-day and session levels | 136 trades, 2010–2019 | One rule passed on data already read: 66.2% against 57.7% random | Not distinguishable from the luck of the search (deflated Sharpe with N = 4,505) |
| QPEE-CF1, part A | The two leads on newer data | 94 and 88 trades, 2020–2026 | 57.4% against 57.0% random; 56.8% against 51.1% | Neither confirmed |
| QPEE-OV1 (26 Dec) | Entering $10–$20 beyond the alert price after a level is taken against the macro and micro direction | 976 events, 2020–2026 | +$10 first 54.5–56.3% at the three limits against 57.3–58.6% random; every entry loses 0.14–0.23 R after costs | No edge (code and results on its research branch) |
| F4 and F4-WF | Four winning trades of 11 Dec as rules | 2020–2026, walk-forward | Same rate as random; −0.04 to −0.11 R | Not supported |
| F4-FP | The four trades' own conditions as criteria | 2020–2026 | Best 61.1% against 61.9% random | 3 fail, 1 too few |
| Broker replay | The H2–H6 arms on the operator's own broker prices | 780 trades, 7 Sep–26 Oct | H4 5m reached +$10 in 33.3% against 38.3% random; 98% of outcomes match the website's | No edge |

### Studies before 26 November 2026

| Study | Question | Verdict |
|---|---|---|
| B1 | Momentum, channels, sessions, volatility (100 trials) | 0 net-positive |
| B2, B3 | Smart-money setups and sequences (order blocks, fair-value gaps, structure breaks) | None above break-even or random |
| B4 | Round numbers, session opens, limit entries | One lead failed on exploratory out-of-sample data (41.5% against 40.3% random) |
| B5 | COMEX order flow, 74.5 million trades | No information (AUC 0.50) |
| B6, B12, B14 | Multi-timeframe agreement and level criteria | No better than random |
| B7, B8 | Dollar, yields, volatility, oil, positioning; US news | Rejected; one untested payrolls lead (35 events) |
| B10, B13 | Engine gate, overnight and intraday effects, a 31-feature model | Fail |
| B16–B21 | Sweeps and breakouts with confirmation; candle runs | Fail |
| B22, B23 | Calibrated machine learning, 55 features | No skill; failed on exploratory out-of-sample data |
| B25, B30 | Entry timing and $10 / $15 / $20 confirmation | Nothing beats entering at the close |
| B26–B29, Phases C and D | ±$15 baseline, target-first discovery, price-only sets | No qualified strategy (on branches) |
| B31, B31b W1–W13 | Liquidity-aware selection; 50 registered mechanisms in W13 | No supported mechanism; W-series code is on branches only. The nearest, session continuation, earns +0.003 R [−0.070, +0.075] at the measured cost and stops breaking even at 1.07 × that cost (MEASURED, [Costs](COSTS.md)) |

### What is left

- **Previous-week-high breakout, +$15:** positive but unproven, +0.186 R [−0.031, +0.396] over 88 trades from 2020 to 2026, about 13 a year. It is being read forward once, in QPEE-CF1 part B.
- **Payrolls fade:** 65.7% of 35 events. A confirmation study on 118 releases is [written but not approved](qpee/PROPOSAL_B8C_PAYROLLS.md).
- **Never tested, because the data is missing:** spot volume, consensus-based news surprises and intraday macro history before 2023.

More detail: [strategy catalogue](../research/STRATEGY_CATALOGUE.md), [final research decision](final_research/FINAL_RESEARCH_DECISION.md), [merged trial ledger](../research/trials_merged.jsonl).

## Part 4. Gap register

These are the gaps the project knows about on 22 December 2026. Evidence is RECORDED unless marked. Numbers GA-01 to GA-38 are the ones used since November; GA-39 onward are new here.

### Open: can the evidence be trusted

| ID | Severity | Gap | Evidence | What would close it |
|---|---|---|---|---|
| GA-39 | Critical | No entry rule has a proven edge | Every study in Part 3; the live record is negative | A registered rule that beats random after costs on forward data. Engineering cannot close it |
| GA-40 | High | No independent review. The same AI assistant wrote the code, the tests, the studies and every audit so far, including the one of 21 Dec | Commit history | This external audit |
| GA-41 | High | The engine's price source is the least accurate one. Twelve Data differs from the live OANDA stream by $0.66 at the median and $2.17 at the 95th percentile; OANDA, COMEX and Dukascopy agree within $0.05–0.14 | 45 trading hours, 17–21 Dec | The operator's own broker feed. It is built and waiting for account approval |
| GA-42 | High | The engine's probability is wrong: it says 54%, and 26% happened | 43 trades; ranking no better than a coin toss (AUC 0.486) | Nothing to calibrate until an edge exists. The site labels it NOT CALIBRATED |
| GA-01 | High | No unread history is left. 2010 to 2026 has been read, and 2009 failed its data check | [Data access log](DATA_ACCESS_LOG.md): 35 of 65 studies read a contaminated period; the check fails on an unlogged read | The log and the wording are done. The lost seal cannot be repaired: only forward data can confirm a rule |
| GA-02 | Low | 667 of the 4,505 rules have no net result with an interval, so they count in N but could not be scored | [N recomputed](N_RECOMPUTATION.md) | Rebuilding their trade series. The merged ledger and the programme-wide correction are done |
| GA-43 | High | The forward test keeps restarting: 11 engine keys since 26 Sep, and six of the first 10 lasted about 6 days or less. The current one, at 19 days, is the longest | `holdout_manifest.json` | No engine changes until a decision point is reached |
| GA-08 | High | Live samples are too small for a verdict. The primary arm has 3 of 50 trades and is not expected to reach 50 before its deadline; 4h sweeps would reach 100 in January 2028 | [Forward reachability](FORWARD_REACHABILITY.md) (projection) | Time. [Amendment K](PROPOSED_AMENDMENT_K.md), approved on 23 December, fixes one reading of each sweep and breakout group by 30 June 2027 |
| GA-06 | Medium | "Registered before code" rests on commit order, and approvals are quoted from chat | GitHub push times were added in PR #144 | Approvals given on GitHub, or outside time-stamping |
| GA-31 | Medium | 21 of 836 forward trades could not be reproduced from raw candles | Check of 28 Nov; candles revised after their close are the likely cause, not traced | Trace the 21 |
| GA-32 | Low | Two arms (control, H5) cannot be tested on history, because the macro series they need are missing | G6 study | Historical macro data |

### Open: price, cost and execution

| ID | Severity | Gap | Evidence | What would close it |
|---|---|---|---|---|
| GA-44 | High | Candles change after they close: 9.7% of 5-minute and 0.9% of 15-minute candles were revised after the site had read them | Close moved $1.45 at the median, $10.44 at most (5m) | A better feed, or a wait before reading; both change the frozen engine |
| GA-04 | High | Costs are only partly measured. Entry slippage ($0.20) and news spreads are ASSUMED, and the exported spread reads about half of what the screen shows | [Costs](COSTS.md), with the sensitivity: at $0 entry slippage session continuation earns +0.014 R, at $0.40 −0.008 R | An MT5 tick export and the order history |
| GA-28 | High | No real trade has been compared with the system's record. All results are simulated fills | — | Broker statements, shared privately |
| GA-10 | High | A price gap can lose more than the $650 limit: $2,922 and $6,061 in historical tests | W5 and W7 studies; alerts carry a gap-risk line | A rule for holding over closes and news. No stop can guarantee it |
| GA-05 | Medium | No live broker price reaches the site or the alerts | 780 trades compared once, from an export ending 26 Oct | The cTrader feed |
| GA-29 | Medium | The first candle after the weekend can carry a stale price. It decided one ledger exit in November | [Reopening check](final_audit/REOPEN_VERIFICATION.md) | An engine amendment |
| GA-37 | Medium | If the spot feed failed, the engine would fall back to futures prices and the phone alerts would still go out | Did not happen in any of 3,683 runs | Block alerts on a non-spot source |

### Open: alerts, records and operations

| ID | Severity | Gap | Evidence | What would close it |
|---|---|---|---|---|
| GA-07 | Medium | Alerts can be lost or late when ntfy refuses them, and nothing proves the phone showed a message | [Delivery report](DELIVERY_REPORT.md): 18 main messages lost since 15 Nov, and 1 of 9 retries saved a message (MEASURED); all 6 fast alerts of 22 Dec were refused at first | The new GitHub path covers the fast topic. The main topic still retries once only |
| GA-45 | Low | Setup records are cut to the newest 500 of 590 | All 590 recovered from the branch's history into `research/lineage/setups_recovered_2026-12-22.jsonl`; `quantum/outcomes.py` now logs each one | Closed by the merge of 23 December; the new log needs its first weeks of use |
| GA-50 | Low | `CONFIRM-EVENTS.jsonl`, the log of the confirmation panel, is copied into the ledger, not merged. When a run saves the ledger but not the price store, the next run rewrites the last line | Once in 5,290 saves (MEASURED): 25 Nov, 16:34 UTC. The same setup event was logged again with another panel number; no event was lost | Merge the file by event, as the outcome log is |
| GA-46 | Medium | The live tick stream can stop: 19 of 60 minutes were missing on 21 Dec, 12:00–13:00 UTC. Cause unknown | Hourly tick check | A second source; an alarm on silence |
| GA-47 | Medium | No independent security review. The repository is public, the ntfy topic names act as passwords, and one GitHub token is held by two Cloudflare services | Workflows and Worker settings | A secrets and access review; key rotation |
| GA-48 | Medium | The service depends on free plans (Twelve Data, ntfy, Cloudflare, GitHub) with no uptime guarantee and no outside uptime monitor | Ntfy refusals; one site-publish failure on 22 Dec | An external monitor; a decision on acceptable downtime |
| GA-33 | Medium | The trade ledger is built but not in use, because the repository is public | `quantum/manual_ledger.py` | A private place for the file |
| GA-34, GA-35, GA-36 | Low | Lot size on alerts rests on a set account size; two requested message fields are not wired | Contract size (100 oz) is now confirmed on the account | Operator decisions |

### Open: reproducibility and housekeeping

| ID | Severity | Gap | What would close it |
|---|---|---|---|
| GA-15 | Medium | Research input data is overwritten, so old results cannot be rebuilt bit for bit | A private, unchanging copy per study |
| GA-16 | Medium | Vendor price data sits on public branches; vendor terms have not been checked | A written check of each vendor's terms |
| GA-14, GA-18 | Medium | The code of studies W3 to W13 is only on branches | Merge it as research-only code |
| GA-30 | Low | Official US release calendars could not be reached, so news studies lack a second time source | Calendar files or network access |
| GA-20 | Low | 113 branches, and the README does not name the production one | A line in the README; archive old branches |
| GA-22 | Low | The history download may report failure at a normal end of data; not re-checked since November | Re-check |
| GA-49 | Low | The TradingView scripts were never compiled in an audit; static checks only. They are reference files, not production | Compile once in TradingView |

### Closed since 26 November

| ID | Gap | How it was closed |
|---|---|---|
| GA-03 | Sweep and breakout outcomes could be lost | Append-only log with hashes, PR #141; 5,290 consecutive saves checked without a loss (MEASURED) |
| GA-09, GA-10 (reporting) | Intervals too narrow; worst losses not shown | Day-clustered intervals and loss tail in the forward report, PR #141 |
| GA-11, GA-12 | Volume and dollar lines could be misread | Named by type and marked untested, PR #142 |
| GA-13 | Probabilities unlabelled | Labelled NOT CALIBRATED; tests enforce it |
| GA-17, GA-19, GA-24 | Stale inventory, tracked bytecode, library warning | PR #141 |
| GA-21 | Trades of the closed arm H6 looked like key errors | Isolated in a labelled file; 4,139 trades checked, 0 unexplained (MEASURED, [Freeze key log](FREEZE_KEY_LOG.md)) |
| GA-23 | No committed way to rebuild a past page | `audit/tools/offline_payloads.py`, used in the 21 Dec audit |
| GA-25, GA-27 | Two documentation errors | Recorded as errata |
| GA-38 | Site saved as a shortcut, not an app | Installable app, PR #154 |
| December audits | Old macro values used as current; a 2-year yield that looked ahead; daily candles on the wrong session; costs below the broker's | Engine amendments G, H and I (PRs #159, #163, #166) |
| 21 Dec audit | Phantom and re-created monitor records; an unclear reason text; a broken audit tool | PR #190 |
| 21 Dec audit | The day's first site run was slow and delayed alerts | PR #191 |
| 22 Dec | Fast alerts 4–5 minutes late | PR #192 |

## Part 5. How to verify

These commands need Python 3.11, Node 20 or later and a clone of the repository. None of them changes anything.

```sh
git checkout claude/audit-accuracy-p1p2      # the pack and its tools; production is 310b3197f
pip install -r requirements.lock
git fetch origin '+refs/heads/*:refs/remotes/origin/*'     # the trial logs and the ledger are on other branches

# 1. Tests
python -m pytest -q tests
node --test tests/*.mjs

# 2. The accuracy checks. The ledger grows every 15 minutes: add --ref c30d3b5b8 to a tool that reads it to get this pack's numbers
python audit/tools/trial_merge.py --check          # every branch's trials are in the merged ledger
python audit/tools/trial_count.py                  # N
python audit/tools/n_recompute.py                  # the search-bias page is current
python audit/tools/data_access_check.py            # every read of a data period is logged
python audit/tools/cost_model.py                   # the cost page matches the measurements
python audit/tools/forward_reachability.py         # when each forward record reaches its sample
python audit/tools/ledger_durability.py --all      # no record was lost, save by save (about 3 minutes; one explained line)
python audit/tools/freeze_key_audit.py             # every trade is under the key of its time
python audit/tools/delivery_report.py              # accepted, lost, retried
python audit/tools/metadata_check.py               # this pack: one date, one commit, one read time, labels

# 3. Freeze key and frozen files
python audit/tools/protected_check.py
sha256sum -c audit/MANIFEST.sha256

# 4. Mutation tests: the code is broken on purpose and the tests must notice
python audit/tools/run_mutations.py

# 5. The internal audit of 21 December, command by command
python audit/tools/third_party_audit.py --help
```

**NOT RUN by the project:** the TradingView compiler, a comparison with real broker trades, an outside security test, and a check of vendor terms.

## Part 6. Auditor's worksheet

Answer each question from the evidence, set the severity and write the finding in the last column. Paths are in the repository.

| Area | Question | Where to look | Severity | Finding |
|---|---|---|---|---|
| Conclusion | Does the evidence support "no validated edge"? Could a real edge have been missed by small samples or strict pass lines? | Part 3; `docs/final_research/` | Not reviewed |  |
| Study order | Was each rule fixed before its code and its result? | `research/registrations/`; pull request times on GitHub | Not reviewed |  |
| Statistics | Are the random comparison, the corrections and the intervals right? Is N complete, and is the correction over all trials right? | `docs/N_RECOMPUTATION.md`; `quantum/research/harness.py`; `audit/tools/forward_report.py` | Not reviewed |  |
| Look-ahead | Does any past value use later data? | `test_engine.py`; `third_party_audit.py sequence` | Not reviewed |  |
| Price data | Is Twelve Data good enough for these alerts? Which source should the engine read? | `docs/audit/evidence_2026-12-21/ticks.txt` | Not reviewed |  |
| Fills | Are simulated entries, stops, targets and gaps realistic? | `quantum/backtest.py`; `test_backtest_gaps.py` | Not reviewed |  |
| Costs | Which cost inputs are measured, and which are assumed? | `docs/COSTS.md`; `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` | Not reviewed |  |
| Risk | Is the $650 limit protected against gaps, news and sizing errors? | `quantum/confirm_entry.py`; `test_risk_sizing.py` | Not reviewed |  |
| Alerts | Are side, level, time and wording right, and how many arrive late or never? | `docs/DELIVERY_REPORT.md`; `forward-ledger` branch, `notifications/` | Not reviewed |  |
| Probability | Is any number shown that a reader could take for a success chance? | Website; `test_uncalibrated_labels.py` | Not reviewed |  |
| Records | Can a past record be changed without a trace? | `audit/tools/ledger_durability.py`; `quantum/outcomes.py --verify` | Not reviewed |  |
| Security | Who can read or send alerts, and what can each stored key do? | `.github/workflows/`; Cloudflare and GitHub settings | Not reviewed |  |
| Operations | What happens when Twelve Data, ntfy, Cloudflare or GitHub fails? | `docs/PLATFORM.md`; failed runs on GitHub | Not reviewed |  |
| Tests | Do the tests catch real mistakes? | Any `audit/tools/*mutation*.py`; add your own | Not reviewed |  |
| Terms | Do vendor data on public branches and the trading firm's rules allow this use? | `docs/qpee/FUNDEDNEXT_TERMS.md`; `DUKASCOPY_TERMS.md` | Not reviewed |  |
