# Gap remediation register (2026-11-26)

This register lists every gap from `docs/AUDIT_PACK.md` (GA-01 … GA-26) and two found in this round (GA-27, GA-28).

**How the work was done**
- Fixes were made on branch `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-remediation`, never on production.
- Production is still commit `505f05ecc`, with freeze key `1f88aad357497da4:4440d52587f5cc6b`.
- A fix reaches production only after the operator approves the merge.

**Priority** (from the mandate)
- **P0:** data loss, false alerts, incorrect calculations, execution risk, broken audit records.
- **P1:** statistical validity, forward testing, broker costs, signal reliability.
- **P2:** reproducibility, monitoring, documentation, usability.

**Status**

| Status | Meaning |
|---|---|
| VERIFIED (branch) | fixed on the remediation branch and checked by a test or by real records; production needs the operator's approval |
| VERIFIED | true now, with evidence; no change needed |
| IN PROGRESS | part done; the rest is named |
| OPEN | not done |
| BLOCKED | needs something only the operator can provide |

A gap is never closed by documentation alone.

**Evidence files** are in `docs/final_audit/evidence/`. Commits are on the remediation branch:

| Commit | Contents |
|---|---|
| `55f50727e` | outcome log |
| `ed6813c59` | audit tools |
| `acb78b4ff` | 429 pause |
| `aad2af48d` | lineage |
| (final commit) | levels check, loss tail, these documents |

## Priority 0

| ID | Gap | Affected code | Evidence | Correction | Tests and before / after | Approval | Status |
|---|---|---|---|---|---|---|---|
| GA-03 | Live sweep and breakout outcome records are capped at 300 each and kept in a branch replaced every run | `quantum/sweeps.py` `scan` (KEEP), `quantum/breakouts.py` `scan` (KEEP_EVENTS), `.github/workflows/quantum-site.yml` (store save) | `market-data` has 1 commit; caps in code; the W7 registration says records are "kept" | New `quantum/outcomes.py` (`append`, `merge_ledger`, `verify`): each record version appended once, with its SHA-256, into `store/outcomes/`, then merged by union into `forward-ledger/outcomes/` (never force-pushed). Two workflow lines. Detection, alerts and engine unchanged | `tests/test_outcomes.py` (8). Real-record replay: 120 lines for 119 records, 0 problems; pruning 60 records lost none; store loss removed nothing; a tamper and a duplicate were flagged (`GA-03_outcome_log_replay.txt`). Before: 300 cap, 1 orphan commit. After: every version kept | **Yes** (workflow and new module) | VERIFIED (branch) |
| GA-07 | Phone alerts can be lost to the ntfy rate limit; device display is not observable | `quantum/notify.py` `_deliver` | 2 RETRY_FAILED rows (HTTP 429, 22 Nov 23:52 UTC; 1 message); 375 DELIVERY_UNCONFIRMED (`alert_delivery_2026-11-26.txt`) | `RETRY_429_PAUSE_SEC = 30` before the one retry after a 429; other failures keep 5 s. Device display cannot be measured by the system | `test_a_rate_limited_send_waits_longer_before_its_one_retry`, `test_a_rate_limited_channel_waits_once_per_run`; mutation tool 42 of 42 killed (new D27b). Effect on a shared-IP limit: UNVERIFIED until it meets a real 429 | **Yes** (alert timing) | IN PROGRESS: fix VERIFIED (branch); live effect and device delivery UNVERIFIED |
| GA-21 | The ledger checker reported 13 false "problems" (H6's final record after its closure) | `audit/tools/ledger_check.py` | 13 flags, all H6 trades of 5–13 Nov | Closed-arm rule: a closed arm's trade is valid under its own key when entered before the closure | Real ledger: 13 → 0 problems; a planted H6 trade after the closure is still flagged (`ledger_check_2026-11-26.txt`) | No (audit tool) | VERIFIED (branch) |

## Priority 1

| ID | Gap | Affected code / record | Evidence | Correction | Tests and before / after | Approval | Status |
|---|---|---|---|---|---|---|---|
| GA-01 | The 2023–25 "out-of-sample" history was already read | `research/trials.jsonl` (all branches); `research/registrations/B31.json` | Partition-access ledger: validation read by B4-V, B13, B19, B23, CF-VALIDATION, B30, B31, B31b-W2; holdout by B30, B31, B31b-W2 (`research/lineage/partition_access.json`) | Partition-use ledger built (`audit/tools/lineage.py`); `RESEARCH_LINEAGE_REGISTER.md` states that no historical period is untouched; the forward period from 15 Nov is the only unseen data | Lineage tool reproducible from `git show` | No (records) | IN PROGRESS: ledger VERIFIED (branch); erratum notes on the W-series documents (on their own branches) not yet appended |
| GA-02 | The trial log is split across branches and undercounts hypotheses | `research/trials.jsonl` | 1,560 lines on production; 4,045 distinct records across 16 branches | `research/lineage/trials_union.jsonl`: every distinct record once, with its branches; no original line changed | Counts recomputed by the tool | Yes (to merge records) | IN PROGRESS: union VERIFIED (branch). A program-level correction (Deflated Sharpe / PBO over all trials) is not yet computed, because many records hold summaries, not trade series |
| GA-04 | Broker costs are not verified | `quantum/config.py` (spread 0.30, slippage 0.20, commission 7), `B31b-W8-cost.json` | MT5 screenshots: Asia $0.45–0.52; about $0.80 at 20:55 UTC (1 reading). Commission, contract size and swap: ASSUMED | `BROKER_COST_VALIDATION.md`: verified vs estimated, and the forward ledgers re-costed at $0.50 / $0.80 | `forward_report.py` `mean_r_at_spread` | — | BLOCKED: needs the MT5 symbol specification and an account statement |
| GA-05 | Feed price vs broker price | `notify.py` (`MT5_PRICE_OFFSET`), `quantum/mt5.py` (not connected) | $0.4–0.5 difference in screenshots | Per-session comparison of an MT5 M1 export with the feed (importer on `research-phase-d`) | — | — | BLOCKED: needs an MT5 M1 export or a MetaApi connection |
| GA-06 | "Registered before code" rests on author-set commit times | `research/registrations/*` | `research/lineage/registrations.json` holds committer dates only | Use GitHub's server-side times, or the operator's approval on GitHub, for future registrations | — | Process decision | OPEN |
| GA-08 | Live samples are small; no registered look reached | `research_forward/*.json`, `holdout/*.json` | B15b 20 of 30; B9 23 of 30; sweeps 21 (100 per level timeframe registered) | None possible except time, plus GA-03 so the records survive | `FORWARD_TEST_STATUS.md` | — | OPEN (time) |
| GA-09 | Forward statistics assumed independent trades | `audit/tools/forward_stats.py` | Trade-level bootstrap only | `audit/tools/forward_report.py`: day-clustered bootstrap next to the trade-level one | `tests/test_forward_report.py` (clustering widens the interval when one day carries the result). 5m H4 day-clustered 95%: −0.209 to −0.064 R | No (audit tool) | VERIFIED (branch) |
| GA-10 | The loss tail was not reported | forward summaries | Worst gap losses of $6,061 (W5) and $2,922 (W7) on $650 plans in history | `forward_report.py`: worst trade, share below −1 R, 1st percentile | Forward worst trade −1.25 R (5m H4); share below −1 R: 14.6% (5m H4), 29.7% (1h H4) | No | VERIFIED (branch) for the forward ledgers; the historical study files keep their own tails |
| GA-13 | No calibrated probability exists | `site/app.js`, `report.py` | Engine `p` labelled NOT CALIBRATED; B22 AUC 0.47–0.51 | None until a supported mechanism exists; labels kept | `test_uncalibrated_labels` | — | VERIFIED (labels correct; nothing to calibrate) |
| GA-28 *(new)* | Forward results are simulated fills at feed prices, not broker fills | `quantum/backtest.py` (`simulate`), `holdout/*.json` | Every ledger trade is the engine's simulated fill on Twelve Data bars; no broker statement has been compared | Compare with account statements for any trade actually taken | — | — | BLOCKED: needs account statements |

## Priority 2

| ID | Gap | Affected | Correction | Evidence | Approval | Status |
|---|---|---|---|---|---|---|
| GA-11 | Order flow and volume are proxies | `sweeps.tpo_poc`, `features.py` volume profile (D-07) | Name the POC type in alerts and on the site; run B5c | — | Yes (alert text) | OPEN; B5c BLOCKED (operator's laptop) |
| GA-12 | Intraday DXY / US10Y context has no historical test | `sweeps.context_lines`, `market-data` DX-Y.NYB / ^TNX 60m from 2024-05 | Label the lines "context, untested" | — | Yes (alert text) | OPEN |
| GA-14 / GA-18 | W3–W13 research code exists only on branches | `quantum/research/w*.py` | Merge as research-only code (`test_integrity` forbids production imports) | — | Yes | OPEN |
| GA-15 | Research input data is not kept immutably | `research-data` (one force-pushed commit) | A private, immutable copy per data hash | — | Operator decision (storage) | BLOCKED |
| GA-16 | Vendor data on public branches | `market-data`, `research-data` | The operator checks each vendor's terms | — | Operator | BLOCKED |
| GA-17 | The inventory appendix was stale and nothing enforced it | `docs/inventory/PRODUCTION_CONSTANTS.md`, `tests/test_inventory.py` | Regenerated; new test compares it with the tool's output | The test failed on the stale file, then passed after regeneration (41 modules) | No | VERIFIED (branch) |
| GA-19 | Tracked bytecode file | `audit/tools/__pycache__/trace.cpython-311.pyc` | Removed from the index (`__pycache__/` already ignored) | `git ls-files` lists 0 `.pyc` | No | VERIFIED (branch) |
| GA-20 | A stale `prod` branch and about 60 branches | repository | Name the production branch in the README; archive finished branches | — | Yes (branch deletion is outward-facing) | OPEN |
| GA-22 | The research-history workflow fails on a normal end of history | `.github/workflows/research-history.yml`, `quantum/research/history.py` | Treat "no data before the first bar" as the end | — | Yes | OPEN |
| GA-23 | Replays depend on 2-decimal rounding; the replay scripts are not committed | `report.py` | Commit the replay as a tool with a test | — | No | OPEN |
| GA-24 | pandas 3 deprecation in the cross-check tool | `audit/tools/xcheck_dukascopy.py` (`mid_minutes`, `compare`, the GC basis join) | `pd.merge(..., suffixes=...)`, the same semantics | `tests/test_xcheck.py` passes on both versions; 0 suffix warnings after | No | VERIFIED (branch) |
| GA-25 | The A/B comparison carries information on 5m only | ledgers | None (a property of this window) | Treatment = Challenger on 15m / 30m / 1h / 4h | — | VERIFIED (documented) |
| GA-26 | Two spellings of the holdout end | documents | One spelling | — | No | OPEN |
| GA-27 *(new)* | B31's registration lists B10 and B20–B22 among the studies that read validation / holdout; their records and documents show development only. It also omits CF-VALIDATION and B4-V | `research/registrations/B31.json` line 12 | The registration is not rewritten (registrations are immutable); the correction is in `RESEARCH_LINEAGE_REGISTER.md` | `partition_access.json` | No | VERIFIED (erratum recorded) |

## Totals

| Status | Count | Gaps |
|---|---|---|
| VERIFIED (branch) | 7 | GA-03, GA-09, GA-10, GA-17, GA-19, GA-21, GA-24 |
| VERIFIED | 3 | GA-13, GA-25, GA-27 |
| IN PROGRESS | 3 | GA-01, GA-02, GA-07 |
| OPEN | 9 | GA-06, GA-08, GA-11, GA-12, GA-14/18, GA-20, GA-22, GA-23, GA-26 |
| BLOCKED on the operator | 5 | GA-04, GA-05, GA-15, GA-16, GA-28 (GA-11's B5c run too) |

The 27 rows cover all 28 IDs; GA-14 and GA-18 share one row.

**P0 status**
- **In production:** GA-03 and GA-07 are open, because their fixes are not merged.
- **On the branch:**
  - GA-03 and GA-21 are fixed.
  - GA-07 is mitigated, but its live effect is unverified, and device delivery cannot be verified by the system.

## Update, 26 Nov 2026 (after the operator's decision)

The table above is the register as submitted. These rows changed afterwards; nothing above was rewritten.

| Gap | Change | Evidence | Status now |
|---|---|---|---|
| GA-03 (P0), GA-21, GA-09, GA-10, GA-17, GA-19, GA-24, GA-01 / GA-02 (lineage records) | Merged to production: PR #141, merge commit `db7cd6a14` (head `fde25ed99`; pr-checks run 45831024797 both jobs success) | First production run on it, 45832483937: success. `forward-ledger/outcomes/2026-11-26.jsonl` 120 lines = the store's copy; `quantum.outcomes --verify` against the live state: problems [], every state record version logged; `ledger_check.py`: problems 0; freeze key recomputed, unchanged | VERIFIED (production) |
| GA-07 (P0) | Merged in the same PR | No HTTP 429 has occurred since, so the 30 s pause is untested against a real rate limit | MITIGATED, live effect UNVERIFIED |
| GA-11 | The POC is named by its type in the alerts and on the site: sweeps "prior-day time-at-price, no volume"; SETUP alerts "15m engine profile, last 100 bars, GC futures volume" | `tests/test_sweeps.py`, `tests/test_setup_rules.py`, `tests/test_setup_live.py` | VERIFIED (branch `…-alert-wording`); B5c still BLOCKED |
| GA-12 | DXY / US 10Y on their own line: "DXY / US10Y (untested for sweeps)" | `test_decision_d_no_sweep_line_calls_the_dollar_or_yield_tested_and_the_poc_is_typed` | VERIFIED (branch `…-alert-wording`) |
| *(decision B)* | Five separate delivery statuses on every record; no record or message calls an accepted alert delivered | `tests/test_notify_delivery.py` (10 new), `tests/test_delivery_status_tool.py`; mutation 46 of 46 | VERIFIED (branch `…-alert-wording`) |
| *(decision D, found in the wording audit)* | The one-target plan line called the no-edge odds "measured"; they are stop / (stop + target) | `test_decision_d_the_no_edge_odds_are_labelled_as_odds_not_measurements` | VERIFIED (branch `…-alert-wording`) |

## Update, 28 Nov 2026 (final audit of the 28 Nov mandate)

Production is now `f53d83338` (PR #141 to #147 merged), so every "VERIFIED (branch)" fix above that was in PR #141 is
in production. Only the rows below change; the evidence files are in `docs/final_audit/evidence/`.

| ID | Priority | Change | Evidence | Status |
|---|---|---|---|---|
| GA-07 | P0 | Live effect now observed. In the 2026-11-27 09:18:37 UTC run, ntfy returned HTTP 429 three times. The zone alert's 30 s retry succeeded. "+$10 REACHED" failed its retry. "M15 BREAKOUT" was not retried (the channel had failed twice in the run). Both lost alerts were disclosed as pending warnings in the 09:33 UTC message and were not re-sent. Proposed remedy, which needs the operator's approval because it changes alert timing: queue a rate-limited message for the next run instead of dropping it | `delivery_status_2026-11-28.json`, `delivery_429_trace_2026-11-28.json` | OPEN: live test FAILED (2 alerts lost) |
| GA-29 *(new)* | P1 | The feed's first bar after the weekly reopen can carry a stale-quote extreme that `sources.repair_reopen` keeps (22 Nov: low 3521.75, check R2b SUSPECT). It decided one ledger exit (5m H4 LONG of 2026-11-20 21:45, stop 3522.478) and changes 2 of 19 G4 records. Recurred on 29 Nov: low 3647.141 against Friday's close 3654.414 on an up gap; no ledger exit and none of the 10 G4 records spanning the bar depend on it. `data/sources.py` is an engine source, so a fix needs an amendment and the operator's approval | `REOPEN_VERIFICATION.md`, `reopen_dryrun_2026-11-22.json`, `reopen_check_2026-11-29.json` | OPEN (amendment needed) |
| GA-30 *(new)* | P1 | G3 news study: the registered second timestamp source (the official BLS, Federal Reserve, BEA and Census calendars) is unreachable from the session; no date was taken from memory | `research/g3_calendar/STATUS.md` (G3 branch) | BLOCKED (network hosts or official calendar files from the operator) |
| GA-31 *(new)* | P2 | Re-deriving every forward trade from the raw 5-minute bars under the fixed exit rules reproduces 815 of 836 recorded net R values; 21 differ (14 on 5m and 15m H4, 7 elsewhere; by exit: 10 FLIP, 5 BE_GAP, 2 SL_GAP, 2 SL, 2 BE) | `forward_matched_2026-11-28.json` (`replay_agrees_with_record`) | OPEN (trace the 21; likely bar revisions or the reopen repair) |
| GA-32 *(new)* | P2 | Arms control and H5 cannot be evaluated on the development partition: control's entry gate needs `macro_bull` / `macro_bear` and H5's checklist needs the same macro check, votes on external series the research market does not carry, so both produce 0 trades on every development timeframe. More generally, every development engine run has its macro terms inactive | `research/G6_EXPOSURE_RESULTS_A1.json` (G6 branch); `quantum/engine.py` entry gates; `quantum/features.py` macro votes | OPEN (documented limitation; needs historical external series) |
| GA-33 *(new)* | P1 | The manual trade ledger (Part 14) must be durable, but the repository is public: a ledger committed to it (or to `forward-ledger`) would publish the operator's fills and P/L. The ledger code takes any file path and no workflow writes it to the repository | `docs/MANUAL_LEDGER.md` and `quantum/manual_ledger.py` (manual-ledger PR) | BLOCKED (operator decision: where the ledger file is kept) |
| GA-34 *(new)* | P1 | Part 9 / 17: "no lot size until the account and contract are verified". The existing phone plans (N1, C1) state a lot sized on an unverified 100 oz contract and the operator's $25,000 / 2.6%. The new terminal band shows no lot without a valid MT5 specification; the alerts are unchanged (alert changes need approval) | `quantum/confirm_entry.py` plan; `site/bbg.js` G.position (PR #151) | OPEN (operator decision on the alert text) |
| GA-35 *(new)* | P2 | Part 21's notification format differs from the C1 phone text. The Part 21 formatter exists (`manual_ledger.notification`) but is not wired to the phone | `quantum/manual_ledger.py` (manual-ledger PR) | OPEN (wiring needs approval) |
| GA-36 *(new)* | P2 | Part 12 asks for higher-timeframe alignment on every actionable signal; the C1 record does not publish it, so the ledger and the band say UNAVAILABLE rather than infer it | `alerts.c1` in index.json; `docs/DASHBOARD_FIELD_MAP.md` | OPEN (needs a published field) |
| GA-04 | P1 | FundingPips inputs received: commission "3.5-4.5, unit and basis to be confirmed"; bid / ask "02 pips, interpretation to be confirmed". Nothing verified yet | operator mandate 2026-11-28, Part 8 | BLOCKED (MT5 symbol specification, a statement with fills, spreads by session, commission basis, swap) |

## Update, 29 Nov 2026 (operator: spot price and an installable app)

Not part of the 28 Nov audit document, which stays the snapshot it was generated from.

| ID | Priority | Change | Evidence | Status |
|---|---|---|---|---|
| GA-37 *(new)* | P1 | Production priced on Twelve Data XAU/USD spot in all 3,683 runs from 3 Oct to 29 Nov; no run fell back. The fallback path still exists in the frozen engine (`quantum/data/market.py`: Twelve Data spot, then Yahoo spot, then COMEX futures). On a futures fallback the website's data-quality layer blocks, but the phone path does not: C1 alerts would still be sent (their DATA line names the source), and the zone-watch price line says "Twelve Data mid" whatever the source. Blocking phone alerts on a non-spot source changes alert conditions, so it needs the operator's approval | `spot_source_audit_2026-11-29.json`; `docs/final_audit/SPOT_SOURCE_AUDIT_2026-11-29.md` | OPEN (latent; never occurred; fix needs approval) |
| GA-38 *(new)* | P2 | The site saved to a phone as a browser shortcut: it had no web-app manifest, no app icons and no service worker. Added on branch `…-pwa`; Chromium reports it installable with no errors; market data is never answered by the service worker | `pwa_check_2026-11-29.json`, `pwa_mutation_2026-11-29.json` (10 of 10) on the PWA branch | VERIFIED (branch `…-pwa`; deploys only when merged) |
