# Working conventions for this repo

## The operator's target and working rule (operator instruction, 2026-11-15)

**Target.** Phone alerts that give the best XAUUSD entry price: from the alert, price moves at least **$10**, preferably
**$15–$20**, in the alert's direction before the stop. The entry weighs market bias and trend, macro and micro
indicators, volume, order blocks, liquidity sweeps, reversals, pullbacks and breakouts, with historical probability and
the major liquidity areas. Maximum planned loss per trade: $650 including costs. Alerts must be accurate, validated and
calibrated.

**Working rule** (the operator, 2026-11-15: "do not deviate from the instructions which I have given to you, and do not
suggest an alternative ... put your best effort to achieve my target"):

- Work to this target and to the operator's instructions as given. Do not propose a different objective, a substitute
  rule or a list of options.
- When an instructed step is finished, go on to the next instructed step.
- Report what was measured, as measured. The non-negotiables below still apply: nothing is called accurate, validated,
  calibrated or PASS unless it was executed and the evidence supports it.
- The operator's own limits stay in force: no signal without sufficient evidence, no artificial signals to raise the
  frequency, no stop or target moved to improve a hit rate, B24 OFF.

## Production vs reference (operator decision, 2026-09-27)

**The Python website (`quantum/`, `site/`) is the production system and the primary forward
test** (`audit/PREREGISTRATION.md` Amendment 2 and §7). TradingView is **not** a dependency:
the operator does not paste builds into TradingView. The Pine artefacts are the frozen
reference implementation of the model (v32), used only to validate the website. The delivery
rule below applies only when a `.pine` file is actually changed.

## Delivery (operator instruction, 2026-09-09)

**After every code change, send ALL artefact files together — not only the changed ones —
and post the build record in chat.**

The operator pastes these into TradingView by hand. Sending only the changed files risks a
mismatched set on the chart, and there is no way to tell from the TradingView side which
build a given script is on. A full set every time removes that class of mistake.

There are **seven** artefacts (since v31). Six are chart scripts; `EdgeCases.pine` is a
run-once diagnostic that is removed after reading its table. `Diagnostics.pine` (v17)
carries the features that no longer fit under the Master's compiled-token limit, on the
Treatment twin's engine verbatim. `Strategy_CHALLENGER.pine` (v31) is the pre-registered
forward-test arm H1. Send all seven unless the
operator says to drop EdgeCases.

**The chat record must include**, every time:

| Field | Why |
|---|---|
| Build number and commit hash | so a chart can be traced back to a build |
| Per-file line count, bytes, SHA-256 | so a paste can be verified |
| Which files changed since the last send | so re-pasting unchanged files is optional |
| Checker results | precheck / undeclared / order / manifest |
| What visibly changes on the chart | so "looks different" is expected, not alarming |

Generate it with:

```sh
sha256sum artefacts/*.pine
python3 audit/tools/precheck.py   artefacts/*.pine
python3 audit/tools/undeclared.py artefacts/*.pine
python3 audit/tools/order.py      artefacts/*.pine
python3 audit/tools/deadcode.py   artefacts/*.pine
python3 audit/tools/pinelimits.py artefacts/*.pine
python3 audit/tools/diag_parity.py
sha256sum -c audit/MANIFEST.sha256
```

## Non-negotiables carried from the audit

- **OPERATING DECISION (operator 2026-12-08, `docs/DECISION_LOG.md`): NO VALIDATED EDGE = NO TRADE.**
  - Method E is permanently rejected (`research/REJECTIONS.md`).
  - The B36 / B37 records are frozen (`docs/multibot/evidence/B36_B37_MANIFEST.sha256`, enforced by `tests/test_research_b36_b37_frozen.py`).
  - No new strategy, bot, parameter search or forward recorder starts without a written research proposal approved by the operator. The current work is limited to the evidence gaps in `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`.
  - Reduced trading frequency is never reported as improved entry accuracy or profitability. Registered acceptance, statistical significance and economic significance are reported separately.
  - **Execution data first** (operator 2026-12-08). No new strategy development, parameter optimisation, bot development or forward testing until the operator's actual execution dataset has been reviewed and a new research proposal approved. The order is in `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §6; the tool is `audit/tools/execution_costs.py`, which writes aggregates only.
  - Never ask for or accept credentials, investor passwords, login IDs or unredacted statements. Raw broker files never enter the public repository.
- **ONE SYSTEM OF RECORD (operator decision 2026-10-06, `PREREGISTRATION.md` Amendment 6):** only the
  website's forward tests count (§7 arms on 1H and the Amendment 5 H2). The Pine line developed separately
  on branch `claude/xauusd-developed-files-tmnk9g` (builds v33–v41, with its own amendments A1–A6 and its own
  15M H2) is **display only**: never cite its scorecards or verdicts as evidence, and do not merge it into
  this line without a new amendment.
- **HOLDOUT FREEZE (from 2026-09-28 00:00 UTC):** the website engine is frozen by its freeze key
  (`PREREGISTRATION.md` §7; any change to `holdout.ENGINE_SOURCES` or `config.py` restarts it). The Pine
  reference files (Master, Treatment, Control, Challenger) stay at the hashes in `audit/PREREGISTRATION.md` §2. Only signal-neutral compile/runtime
  fixes and display-only changes are allowed; any other change restarts the forward test.
- **Do not tune** thresholds, weights or gates against results measured on this price
  history. The IS/OOS boundary slides and the window already had parameters selected on it.
  See `audit/AUDIT_PROMPT.md` §9. Diagnose instead; the only real fix is a frozen holdout.
- **Do not reconstruct** `cost_invariant.py` or `validate.py` from the comments describing
  them — that tests the reconstruction, not the original.
- **Never mark anything PASS that was not executed.** `NOT RUN` is the honest verdict.
- Changes to the strategy twins go to **both arms identically**, or the A/B breaks. The
  diff between them must stay at its five hunk headers; Treatment vs Challenger must stay at
  four (stamp, title, role, trend gate) and engine changes go into the Challenger too. Engine changes also go into
  `Diagnostics.pine` (outside its `DIAG` fences); `diag_parity.py` fails otherwise.
- **Do not delete features** (operator instruction, 2026-09-26). Wire them; if a file has
  no room, move the feature to a companion that runs the same engine, never drop it.
- **Token estimates are estimates.** Compiled ≈ lexical × 2.515 (measured on v23: 100,820 /
  40,081; v14 gave 2.466). Keep the Master ≥ 2% under 100,256 at that ratio.
- The checkers narrow the search; **they do not replace the compiler.** Three static passes
  gave false confidence this session, including one syntax error introduced by a fix.

## Layout

| Path | What |
|---|---|
| `artefacts/` | The seven Pine v6 files. |
| `audit/PREREGISTRATION.md` | The frozen forward test: holdout start, frozen hashes, decision rules. |
| `audit/XAUUSD_Forward_Test_Log.xlsx` | The operator's forward log and automatic verdicts (formulas verified against Python). |
| `audit/AUDIT_PROMPT.md` | The audit prompt, pinned to current hashes. |
| `audit/FINDINGS_TRACEABILITY.md` | All findings, F-A01 … F-A38. |
| `audit/CHANGELOG.md` | Per-build detail, v1 → current. |
| `audit/RUNBOOK.md` | How to collect data from TradingView. |
| `audit/MANIFEST.sha256` | Hashes; the audit's stop rule depends on these. |
| `research/` | The research programme (operator brief 2026-11-01): audits, root cause (`03`), literature (`01`), validation framework (`09`), roadmap (`14`), Phase B results; `trials.jsonl` = the append-only trial log. Harness: `quantum/research/harness.py` (development partition open; validation / holdout sealed without an approved registration). Research code is never imported by production (test_integrity). |
| `relay/` | Cloudflare Worker tick relay for the site's live chip and provisional candles; its hello carries 4 h of per-minute OANDA bars so a reloaded page rebuilds the bars the engine has not closed (display only; `relay/README.md`). It also receives the MT5 tick footprint from the operator's PC (`POST /footprint`, write key `FP_TOKEN`) and forwards it to the page's strip under the chart (operator 2026-12-13). With `ALWAYS_ON` it keeps the gold stream open while gold trades, with or without a viewer, and builds the same footprint itself, 24/7 with no PC (`fpc`; a minute alarm, a 5-minute cron, a daily message budget `TAPE_MAX_MSGS` that protects the free plan's limits; operator 2026-12-14). Its read-only `GET /tape` (state, minute bars, tick candles without levels) is read hourly by the `tick-source-check` workflow (operator 2026-12-16; `docs/data/TICK_SOURCE_CHECK.md`). With the four `CTRADER_*` secrets it also streams the gold bid / ask of the operator's cTrader DEMO account (`relay/ctrader.js`: TLS socket to port 5036, official Open API messages, read-only, token renewed and kept; a third footprint source `fpt`, the hourly check's `ct`; operator 2026-12-18; `tests/ctrader.test.mjs`). |
| `mt5/` | `XAU_Footprint_Sender.mq5`: the Expert Advisor the operator runs in their own MT5 ($0). It sends up- / down-ticks per price level of each 5-minute candle to the relay. It never trades, reads no account field and is display only. It is not compiled in the repository: the operator compiles it in MetaEditor. Setup in `mt5/README.md`; `tests/test_mt5_footprint_ea.py` checks its source, its JSON keys against the relay's, and a copy of its algorithm against `quantum/mt5.py` `footprint()`. |
| `fastlane/` | Cloudflare Worker: the C1 ENTRY READY check and the sweep alert (`sweep.js`, = `quantum/sweeps.py` detect() on the published `alerts.sweeps.watch`) seconds after each 15m close, no PC (ENTRY-ACC-1 A2; `fastlane/README.md`). Its own topic; deployed only by hand (`fast-lane` workflow). `tests/test_fastlane.py` keeps `rule.js` equal to `quantum/confirm_entry.py`; `tests/test_fastlane_sweeps.py` keeps `sweep.js` equal to `sweeps.detect()`. When ntfy refuses the lane, the website's run takes the alert over (`POST /handoff`, `notify.fast_fallback`) and sends it to the fast topic (operator 2026-12-13; `fastlane/README.md`). Before that, a refused alert starts the GitHub job `fast-send`, which sends it about a minute after the close (`POST /claim`, `/sent`; operator 2026-12-22; `tests/test_fast_send.py`). |
| `audit/tools/` | `trace.py`, `precheck.py`, `undeclared.py`, `order.py`; `race_model_check.py` / `formula_check.py` (test the maths on synthetic data, not the Pine); `deadcode.py` (unread / self-only / write-only / uncalled symbols; `retained.txt` lists code kept on operator instruction); `diag_parity.py`; `build_diag.py` (regenerates `Diagnostics.pine` from the Treatment twin — edit DIAG blocks there, not in the artefact); `sequence.py` (reads that run before a same-bar write, i.e. an earlier stage or last bar; triage by hand); `pinelimits.py` (compile-error classes the others miss, incl. "no output call").; `gap_impact.py` / `gapsim.py` (Amendment 14 proposal's impact study: fill rules compared on a store copy, offline; not the engine); `ledger_check.py` (forward-ledger attribution / duplicate / arithmetic check), `forward_stats.py` (recorded forward statistics with Wilson and bootstrap intervals), `exec_sensitivity.py` (hypothetical execution scenarios per arm; never writes a ledger), `mutation_gaps.py` (mutation test of the web.7 fill rule on a scratch copy); `h4_outcome_audit.py` (decomposition of the H4 record: triggers vs trades, exits, realised R:R, MFE / MAE, direction at horizons; research/03); `trade_diag_check.py` / `mutation_trade_diag.py` / `g4_doc.py` (G4: independent recomputation and mutation test of `quantum/trade_diag.py`, the per-trade diagnostic records; the G4 document from its evidence); `risk_analytics.py` / `mutation_risk_analytics.py` (G5: expectancy before / after modelled cost, CVaR 5%, observed and day-block Monte Carlo drawdown of the forward ledgers; read-only; its document from its evidence); `g5_sens_doc.py` (G5-SENS: the parameter-sensitivity results document from its run file); `g6_check.py` / `g6_doc.py` (G6 exposure: brute-force forward recomputation and development invariants; the results document from its files); `protected_check.py` (freeze key, the seven Pine hashes against MANIFEST and PREREGISTRATION section 2, the store's freeze key; run before and after every change); `reopen_check.py` (weekend-reopening verification of the data and the G4 records: first valid bar, stale quote, suspect first-bar extremes, shut window, futures consistency, forming bars, conventions, independent recomputation, duplicates / missing; `docs/final_audit/REOPEN_VERIFICATION.md`); `xcheck_dukascopy.py` (Twelve Data vs Dukascopy price cross-check for the website's data; runs on GitHub via the `xcheck-dukascopy` workflow); `inventory.py` (production Python inventory and wiring check: every switch the code reads is passed by quantum-site.yml, no unused definition without a stated reason; generates `docs/inventory/PRODUCTION_CONSTANTS.md`; enforced by `tests/test_inventory.py`); `delivery_status.py` (the five delivery statuses recomputed from the phone delivery log, decision B); `h4_forward_diagnosis.py` (forward-record diagnosis per arm: the `backtest.simulate` exit model without the flip, targets before the stop, matched random twins, Holm / BH; `docs/final_audit/H4_FORWARD_DIAGNOSIS.md`; diagnosis only, never a rule); `dashboard_field_map.py` (generates `docs/DASHBOARD_FIELD_MAP.md` from `site/bbg.js`'s FIELDS / GAPS; `--check`), `bbg_mutation.py` (mutation test of `site/bbg.js` on a scratch copy); `ledger_mutation.py` (mutation test of `quantum/manual_ledger.py` on a scratch copy); `webview_css.py` (the site's web view on every device: under `<html class="web-view">` every width @media rule in `site/style.css` acts as at 1600 px; rewrite in place, `--check` enforced by `tests/test_site_webview.py`; every device, phones included, gets the 1600 px web layout (operator 2026-12-15); the phone sizes of 2026-12-14 (`html.phone`, 1200 px wide) only with `?view=phone`, `tests/test_site_phone.py`); `space_audit.mjs` (the website's space audit in Chromium: content cover and empty bands per block; `docs/audit/SPACE_AUDIT_2026-12-15.md`); `site_parity.mjs` (a display change's rendered parity, old vs new copy of `site/`: page text, ids, visibility, every tab, the chart terminal's computed styles, the heights above the chart, phone layout and gesture behaviour; exit 1 on any difference), `terminal_mutation.py` (mutation test of `tests/test_site_terminal.py`, the Bloomberg-style terminal design layer's promises; `docs/design/TERMINAL_DESIGN_SYSTEM.md`); `site_content_parity.mjs` (information parity of a display change that re-arranges content: every word and number and every id of the old page still on the new page and none hidden, and the chart terminal's computed-style differences listed against an allowed list; exit 1 otherwise); `broker_replay.py` (the forward-ledger arms H2–H6 and the stop / target geometry replayed on the operator's MT5 M1 export, with matched random entries; read-only, aggregates only, the export stays outside the repository; `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md`; its `corrections` command itemises every cost line, `armstats` gives win rate, average win / loss and drawdown); `broker_corrections_doc.py` (generates `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` from the committed aggregates; `--check`); `four_trades_forensic.py` (the 11 Dec reference trades: verification, state at entry from closed bars only, winner-vs-loser comparison over the recorded days, forward trades and live alerts, costs; read-only, pinned inputs, aggregates only; `docs/four_trades/`; no-look-ahead test `tests/test_four_trades.py`); `four_trades_traits_doc.py` (generates `docs/four_trades/TRAITS_AND_BENCHMARK.md`: every trait of the four trades, the F4-FP criteria and the benchmark, from committed evidence; `--check`); `tick_source_check.py` (hourly check of the cloud tick source, the relay's `GET /tape`, against Twelve Data, COMEX futures and Dukascopy: coverage and agreement per hour, aggregates only, on the branch `tickcheck-log`; the 14-day pass rule stated before the first check; `report` applies it; `docs/data/TICK_SOURCE_CHECK.md`; workflow `tick-source-check`; tests `tests/test_tick_source_check.py`), `tick_check_mutation.py` (its mutation test); `h4_levels_mutation.py` (mutation test of the chart's 4-hour high / low lines, `site/app.js` `last4h`, against `tests/test_site_h4_levels.py`; operator 2026-12-17); `ctrader_mutation.py` (mutation test of the relay's cTrader demo feed, `relay/ctrader.js` and its hub wiring, against `tests/ctrader.test.mjs`; operator 2026-12-18); `a5_levels_mutation.py` (mutation test of B31b-W7 amendment A5, the previous-month, day-so-far and session-so-far levels in `quantum/breakouts.py` / `quantum/sweeps.py`, against `tests/test_breakouts_a5.py`; operator 2026-12-20); `third_party_audit.py` (the 21 Dec 2026 third-party audit, importing nothing from `quantum/`: values from raw candles, look-ahead on real data, every phone message, the alerts sent against no edge, feed revisions, the +$10 geometry, the cloud stream against three sources; `docs/audit/THIRD_PARTY_AUDIT_2026-12-21.md`; `tests/test_third_party_audit.py`); `w7_a6_mutation.py` (mutation test of B31b-W7 amendment A6); `fast_send_mutation.py` (mutation test of the fast lane's GitHub path, `fastlane/worker.js` and `.github/workflows/fast-send.yml`; operator 2026-12-22); the audit-accuracy tools (operator 2026-12-22; tests `tests/test_audit_accuracy_p0.py`): `trial_merge.py` (merges every branch's trial log into the append-only `research/trials_merged.jsonl`, one rule a line; run it after adding a trial; `--check`), `trial_count.py` (N from it), `n_recompute.py` (deflated Sharpe, PBO and Reality Check with the merged N; generates `docs/N_RECOMPUTATION.md`), `data_access_check.py` (which study read which period, from `research/lineage/data_access.json`; a new study or module needs an entry, and a read of a contaminated period the operator's approval, PREREGISTRATION Amendment J; generates `docs/DATA_ACCESS_LOG.md`), `cost_model.py` (the operator's measured cost by hour, research only; generates `docs/COSTS.md`), `w_series_weekly.py` (the W-series trades re-costed, weekly aggregates), `forward_reachability.py` (when each forward record reaches its registered sample; generates `docs/FORWARD_REACHABILITY.md`), `ledger_durability.py` (walks `forward-ledger` commit by commit for a lost record; `--recover-setups`); and, tested in `tests/test_audit_accuracy_p1p2.py`: `freeze_key_audit.py` (every forward trade against the key of its time; a new key needs a row with the operator's approval in `research/lineage/freeze_key_log.json`; generates `docs/FREEZE_KEY_LOG.md`), `delivery_report.py` (phone delivery by day; `--trace`; generates `docs/DELIVERY_REPORT.md`), `run_mutations.py` (every `*mutation*.py`, each also run on an unchanged copy, with the internet cut off; the `quality-gates` workflow), `amendment_k_read.py` (PREREGISTRATION Amendment K, operator 2026-12-23: the one reading of the live sweep and breakout groups at 100 decided or on 30 June 2027; counts only until then; tests `tests/test_amendment_k.py`), `forward_archive.py` (the forward tools' output, weekly, on the branch `audit-archive`; the `forward-archive` workflow), `metadata_check.py` (`docs/AUDIT_PACK.md`: one date, one commit, one read time, every table labelled, no unsupported claim). |

## Web platform (`quantum/`, `site/`)

- `quantum/holidays.py` (operator 2026-12-25; `docs/data/HOLIDAY_GUARD.md`) is the one list of exchange holidays. Add a closure or an early close there
  and in its two copies (`scheduler/worker.js`, `site/app.js`; `tests/test_holidays.py`), then redeploy the scheduler, the relay and the fast lane. The frozen
  engine does not read it.
- `quantum/` ports the Master engine to Python for the GitHub Pages site. An engine change in the
  Pine artefacts is ported to `quantum/` in the same build (and the reverse); `python -m pytest -q
  tests` must pass, including `test_no_lookahead`.
- The same non-negotiables apply: defaults in `quantum/config.py` are the Pine input defaults and are
  **not tuned**. Changing any of them changes the config hash, which restarts the frozen forward
  holdout — by design.
- Deliberate differences from Pine are listed in `docs/PLATFORM.md` (D-01 … D-07 and D-09 … D-13; D-08 is now shared with Pine v32; D-11 = the Pine line's v33–v43 fixes, Amendment 7; D-12 = its v64 / v65 macro fixes, Amendment 9; D-13 = lot sizing includes the round-trip cost, display only; D-14 / D-15 = Amendment F (2026-11-15), the weekly range and the vetoes as shadow flags; D-16 / D-17 = Amendment G (2026-11-30), the 10-year factor from ZN=F futures with the inversion, and the momentum sign under it; D-18 = Amendment H (2026-12-02), the daily bars on the New York 17:00 session, as Pine reads them; D-19 / D-20 = Amendment I (2026-12-03), an intraday macro series counts only while current, and the engine's costs from the operator's broker). Any other
  difference is a bug.
- The artefact delivery rule above applies to the `.pine` files only; the site deploys itself.
- The site installs as an app (operator 2026-11-29): `site/manifest.webmanifest`, `site/icons/`, `site/pwa.js` (registers- The terminal band at the top of the page (`site/bbg.js`, mandate 2026-11-28 Parts 18-19) is display only: it lays out- `quantum/manual_ledger.py` (mandate 2026-11-28 Parts 9, 12-17, 21; guide `docs/MANUAL_LEDGER.md`) is the append-only,
  the worker, Install button) and `site/sw.js`. The service worker must never answer `data/` or another site, so the app
  never shows a cached price or signal; the shell is network-first. Tests: `tests/pwa.test.mjs` (runs the worker),
  `tests/test_site_pwa.py`; mutation `audit/tools/pwa_mutation.py`; installability in Chromium `audit/tools/pwa_check.mjs`.

  published fields and app.js's own helpers, computes no signal, score or probability, and says N/A / UNAVAILABLE /
  DELAYED / UNTESTED / STALE instead of filling a gap. Every cell is in its FIELDS map; regenerate
  `docs/DASHBOARD_FIELD_MAP.md` with `audit/tools/dashboard_field_map.py` after changing it (`tests/test_site_bbg.py`).

  hash-chained record of signals and of the operator's own MT5 executions. It is not an engine source and nothing in
  production imports it; execution and closure come only from the operator or a broker record, never from price. The
  repository is public, so the ledger file is not kept in it; wiring it into the run, the site or the phone needs approval.

