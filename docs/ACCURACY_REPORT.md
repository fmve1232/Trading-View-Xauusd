# Audit accuracy report

**22 December 2026. Production code `310b3197f`; records read 22 December 2026, 22:12 UTC (`forward-ledger` at `c30d3b5b8`).**

Accuracy here means that every claim in the audit pack has evidence that can be re-run. It says nothing about trading performance.
The instruction named the pack of 26 November as its baseline (`505f05ecc`, key `1f88aad3…`). Production has moved on through three approved
amendments since then, so the work uses the production of 22 December. The engine and its freeze key were not changed.

## Headline conclusion, corrected

> No entry rule shows positive expectancy after costs. 4,501 rules were scored on outcomes (MEASURED); the best of the 3,528 that can be scored reaches z = 2.51 (MEASURED), below the
> 3.66 that luck alone would be expected to give over that many tries (MEASURED). The nearest rule, session continuation at the London and New York open, earns +0.003 R a trade at
> the measured cost, 95% interval −0.070 to +0.075 (MEASURED; entry slippage of $0.20 ASSUMED). Past out-of-sample results are exploratory. Live, the
> engine's trades lose 0.184 R each (MEASURED, simulated fills), and the deciding forward test has 3 of the 50 trades it needs (MEASURED).

## Scorecard

The rows and the commands are in the [audit pack](AUDIT_PACK.md#accuracy-status): four green, four amber, none red.

| Dimension | On 26 November | Now |
|---|---|---|
| Cost model | One flat cost; commission and contract size ASSUMED | **Amber.** Field by field with source and date; entry slippage and news spreads stay ASSUMED, with their sensitivity |
| Trial count (N) | 1,560 lines on the main branch, 4,045 on all branches | **Green.** N = 4,501, one rule a line, reproducible |
| Data partition integrity | Validation and holdout read, not logged in one place | **Green.** Log, checker, Amendment J |
| Forward record durability | 300-record limit; setups 500 | **Amber.** 5,290 saves without a lost record; setups recovered and logged, active after the merge; Amendment K awaits a decision |
| Freeze-key consistency | Closed arm H6 looked like a key error | **Green.** 4,139 trades checked, 0 unexplained |
| Delivery proof | "2 lost" of 367 | **Amber.** States counted by day; delivery to the phone cannot be measured |
| Quality gates | Run by hand | **Amber.** All 24 mutation tests and the record checks succeeded on GitHub (run [51198732249](https://github.com/fmve1232/Trading-View-Xauusd/actions/runs/51198732249)); blocking a merge needs a setting only the operator has |
| Metadata consistency | Two dates in one shared document | **Green.** One date, one commit, one read time, checked by a tool |

## Verdicts that changed

| Item | Before | Now |
|---|---|---|
| QPEE-SQ1, sequence breakout | "Promising on data already read" | Not distinguishable from the luck of the search (deflated Sharpe 0.048 with N = 4,501) |
| Session continuation | −0.001 R [−0.073, +0.070] at the old flat cost | +0.003 R [−0.070, +0.075] at the measured cost; −0.016 R at 1.5 ×, −0.034 R at 2 ×; breaks even at 1.07 × |
| The loss of 22 November | Two lost alerts | One alert, two refused attempts; the phone was told 87 minutes later |
| Primary forward test | "Collecting" | At today's rate it ends as "insufficient data" on 31 March 2027 |

No verdict became positive. The average of session continuation moved up by 0.004 R because the measured cost is slightly below the old one; its interval still
includes zero, so its verdict is unchanged.

## What the work found in the checks themselves

The 24 mutation tests had only ever been run one at a time, by hand. Run together, on two machines, six of them no longer proved what they said:

| Mutation test | What was wrong | Now |
|---|---|---|
| `mutation_alert_disclaimer` | Its unchanged copy already failed (a file was missing from the copy), so every "kill" was void | 14 of 14 killed |
| `mutation_trade_diag` | The same, and one mutant aimed at text that had changed on 21 December | 19 of 19 killed |
| `tick_check_mutation` | The same as the first, since 17 December | 32 of 32 killed |
| `ctrader_mutation` | It read a printed line that newer Node versions print differently, so on GitHub every mutant looked killed | 20 of 20 killed, by exit code |
| `mutation_pr_checks` | One mutant aimed at text that no longer exists, so the tool stopped | 11 of 11 killed |
| `mutation_gaps` | Two mutants that no test can tell apart were counted as survivors | 13 of 15 killed, 2 equivalent |

The code under test was not at fault in any of them: once repaired, every tool caught every mutant that can be caught. `run_mutations.py` now runs each tool on an unchanged copy first and fails if that copy's tests fail.
Checking the ledger's whole history found one rewritten line, on 25 November: a run saved the ledger but failed to save the price store, so the next run
logged the same setup event again over it. No event was lost. It is a new low-severity gap, GA-50.

`h4_outcome_audit.py` could not read the 30-minute timeframe; it can now, and its 1h result is identical to before.

## Residual gaps

| Gap | What it leaves open |
|---|---|
| Entry slippage never measured | Session continuation moves between +0.014 R ($0) and −0.008 R ($0.40). The conclusion holds across that range |
| News spreads never measured | They can only lower the results of rules that trade at releases |
| The bar field and the screen disagree on the spread | At the lower reading session continuation earns +0.014 R [−0.060, +0.087]: still not distinguishable from zero |
| 667 rules without an interval; W-series series rebuilt, others not | They count in N but could not be scored. PBO and Reality Check stay NOT RUN for the studies whose trade series were not saved |
| No history left to confirm a rule | Only the forward record can, and it is slow |
| `CONFIRM-EVENTS.jsonl` is copied, not merged (GA-50) | A display log's last line can be rewritten when a run half fails |
| The phone | Nothing reports what it showed; retries saved 1 of 9 refused messages |

## For the operator to decide

1. **Merge** of the two branches. Until then the setup log, the gates and the weekly archive are not active in production.
2. **[Amendment K](PROPOSED_AMENDMENT_K.md)**: how the sweep and breakout records are read at 100. Proposed only.
3. **Branch protection** in the repository's settings, so that a red gate blocks a merge.
4. **Broker data**: an MT5 tick export for one week, and the order history with requested prices. They would replace the two ASSUMED costs.

## Changes

| File | Purpose |
|---|---|
| `research/trials_merged.jsonl`, `audit/tools/trial_merge.py`, `trial_count.py`, `n_recompute.py` | One trial ledger over all branches, N, and the statistics that depend on it |
| `research/lineage/data_access.json`, `audit/tools/data_access_check.py`, `docs/DATA_ACCESS_LOG.md`, `audit/PREREGISTRATION.md` (Amendment J) | Which study read which period; read periods cannot confirm |
| `audit/tools/cost_model.py`, `w_series_weekly.py`, `docs/COSTS.md`, `quantum/cost_profiles.py`, `site/costs.js`, `site/app.js` | Measured costs; the website's sizing card can use the spread by hour (display only) |
| `quantum/outcomes.py`, `audit/tools/ledger_durability.py`, `forward_reachability.py`, `docs/FORWARD_REACHABILITY.md`, `docs/PROPOSED_AMENDMENT_K.md` | Setups logged without the 500 limit; proof that no record is lost; when samples are reached |
| `audit/tools/freeze_key_audit.py`, `research/lineage/freeze_key_log.json`, `h6_pre_f_trades.json`, `docs/FREEZE_KEY_LOG.md` | Every key with its approval; the closed arm isolated |
| `audit/tools/delivery_report.py`, `research/lineage/device_confirmations.json`, `docs/DELIVERY_REPORT.md` | Delivery by day and every loss |
| `audit/tools/run_mutations.py`, `forward_archive.py`, `.github/workflows/quality-gates.yml`, `forward-archive.yml` | Mutation tests and record checks on GitHub; a weekly archive |
| `audit/tools/metadata_check.py`, `docs/AUDIT_PACK.md`, `docs/audit/AUDIT_PACK_2026-11-26.md` | The new pack and its wording check; the November pack kept and marked superseded |
| `tests/test_audit_accuracy_p0.py`, `test_audit_accuracy_p1p2.py` | Tests for all of the above |
