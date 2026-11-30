# PR #155 audit (operator mandate, 29 Nov: "PR #155 validation and next execution")

**Scope:** every file PR #155 adds. The audit was run on the branch after production (8db7c7c85) was merged in.

**Status:** PR #155 is **not merged** and waits for the operator's approval. It adds 19 files and changes none.
- It does not touch the engine, `config.py`, alerts, Pine files, workflows or forward records.

**Records the figures were re-run on:**
- `forward-ledger` 6eb0975d5 and `market-data` a34854171, both of 29 Nov 21:55 UTC;
- the market has been shut since the 27 Nov close.

## 1. Findings and what was done

| # | Area | Finding | Severity | Status |
|---|---|---|---|---|
| 1 | Missing / incomplete data | ENTRY-ACC-1 registers "lost alerts count as failures", but the tool priced every confirmed setup without reading the delivery log | Rule not implemented | **Fixed.** The tool now reads each C1 confirmation's delivery state (`CONTENT:confirm_entry:<t>:<hash>`). A message the server did not accept, or one missing from the log, is a failure. Result on the records: 0 of 4 lost, figures unchanged. Test + 4 of 4 mutants killed |
| 2 | Incomplete data | A setup without an alert time got a large negative latency | Wrong value on bad input | **Fixed:** no latency in that case. Tested |
| 3 | Registered outputs | Amendment A1's $1 / $2 / $3.90 bands and its 4 h / $15 cluster rule were registered but not computed | Missing output | **Fixed:** `bands()` and `clusters()`, hand-worked test, 5 of 5 mutants killed. On the records: 0 / 1 / 1 of 4; 4 clusters for 4 setups |
| 4 | Misleading wording | `SHADOW_CHECKER_DESIGN.md` still called all 20 engine alerts "entry alerts" (OPEN + REPEAT), the error corrected elsewhere | Misleading label | **Fixed:** OPEN 7.1 min median (n = 9), REPEAT 7.1 min (n = 11), C1 6.2–7.8 min |
| 5 | Misleading attribution | `WEEKLY_EXECUTION_REPORT.md` still said setup #5 stopped out on "the stale reopen quote". It was a genuine mid-session reversal (corrected elsewhere on 29 Nov) | Wrong cause | **Fixed,** with a correction note |
| 6 | Traceability | The weekly report cites `docs/final_audit/FINAL_AUDIT_2026-11-28.md`, which was not on this branch (cut before it merged) | Unverifiable citation on the branch | **Fixed:** production merged in. The table now carries the source sections, Wilson intervals, stop-first share, undecided count, matched-random difference with its interval, expectancy and drawdown |
| 7 | Report vs registration | `ENTRY_ACCURACY_REPORT.md` still stated the pre-A1 acceptance ("≥ 90%") | Stale rule | **Fixed:** A1 lower-bound rule and independence rule |
| 8 | Price source | The shadow design said the OANDA relay would be "used when the EA is offline". That is a fallback which switches price source, contrary to "do not silently switch between conflicting price sources" | Design conflict | **Fixed:** the relay is a labelled reference only and never fills an MT5 field; an EA outage is NO MT5 DATA. See §7 of the design |
| 9 | Untested code | `mt5_shot_digitize.js` has no automated test. Its input is the operator's private screenshots, which cannot be committed | Untested | **OPEN.** Its only check is that the bid line reads back within 1.5 px ($0.07–0.17) of its printed label on all three charts |
| 10 | Optimistic metric | `mt5_shot_reconcile.py` picks the time shift that minimises the median \|Δclose\| | Small optimistic bias | **OPEN, disclosed.** The chosen shift agrees with the broker's UTC+2 clock and the early Friday close. The agreement figures ("within $2 in 88–93% of bars") are a best alignment |
| 11 | Grade | Every accuracy figure uses the Twelve Data mid at alert time, not the MT5 bid / ask | Not acceptance-grade | **Disclosed as PROXY.** The MT5 bid sat $0.32–0.63 below the mid on 27 Nov, which would add to a BUY's deviation and subtract from a SELL's |
| 12 | Timing | The "price at alert" was read 55–73 s **before** each send, and the operator acts later still | Deviation at action time unmeasured | **Disclosed;** measuring it needs the stage prices of A1 (phone receipt, action, fill) |
| 13 | Dead / leftover fields | `latency_engine_alerts_sec` (OPEN + REPEAT combined) and `sample_needed: 100` remain in the evidence | Not dead (both are written and documented), but the combined figure invites the old mislabel | Kept for continuity. The reports cite only the split figures |

## 2. Checklist

| Item | Verdict | Evidence |
|---|---|---|
| Entry-accuracy calculation | **PASS** | Deviation sign, two-sided tolerance and LATE rule tested on hand-worked values. Wilson equals the hand value (1 of 4 → 4.6–69.9%). Re-run reproduces every figure |
| TP-first vs SL-first classification | **PASS** (not computed in this PR) | C1 tracker: a bar touching both TP1 and the stop is AMBIGUOUS and counted as the stop (`quantum/confirm_entry.py`, `_follow`). The forward study uses the same rule (final audit §11) |
| Win rate and accuracy | **INSUFFICIENT EVIDENCE** | Entry accuracy 1 of 4 (4.6–69.9%). C1 TP2 3 of 4 (30.1–95.4%) |
| Missing, duplicate, delayed, incomplete data | **PASS after fixes 1–3** | Lost = failure; an accepted copy wins over a failed duplicate; latency reported by alert kind; unpriced = failure |
| Lookahead and leakage | **PASS** | Measurement only: nothing is predicted or tuned. The tolerance is the production LATE rule declared on 3 Nov. The drift study reads later bars on purpose, because the drift is what it measures |
| Spread, commission, slippage, delay | **PASS with disclosure** | TP-first figures carry modelled costs ($0.50 spread + $0.40 slippage + $0.07 commission per oz). Accuracy is on mid (PROXY). Delay measured |
| Reproducibility | **PASS** | Tool re-run on 29 Nov 21:55 UTC records: identical except the new fields. Inputs named above |
| Dead variables | **PASS** | Every function is called; the two leftover fields are documented (#13) |
| Misleading metrics | **PASS after fixes 4–7** | — |
| Untested assumptions | **OPEN: #9, #10, #11, #12** | Disclosed in the reports |
| Private data | **PASS** | No screenshot, balance or account figure in any file. The evidence holds market prices only |
| Production protection | **PASS** | No existing file modified. Freeze key `1f88aad357497da4:4440d52587f5cc6b` |

**PR #155 audit verdict: PASS** as research tooling, a registration and documentation, with the four OPEN items disclosed.

This verdict is about the PR's correctness. It does not say that 90% has been reached. That is **NOT VERIFIED** (section 3).

## 3. Statistical evidence for the 90% target

**Entry accuracy (ENTRY-ACC-1):** 1 of 4 = 25%, Wilson 95% interval 4.6–69.9%.
- PROXY grade.
- The A1 pass rule needs the lower bound ≥ 90% on MT5 prices: at least 96 of 100 signals within $3.90.

**TP before the stop, engine forward record:** 836 trades (final audit §8, §11, §13). TP first, against matched random:

| Target | TP first [Wilson 95%] | Matched random | Difference [95%] |
|---|---|---|---|
| +$10 | 53.9% [50.6, 57.3] | 55.8% | −1.9 pts [−4.9, +1.5] |
| +$15 | 46.1% [42.7, 49.4] | 46.8% | −0.7 pts [−3.9, +3.7] |
| +$20 | 40.0% [36.7, 43.3] | 40.8% | −0.9 pts [−4.8, +4.7] |

- **Undecided after 7 days:** 0.
- **Net expectancy after costs:** −0.123 R; matched random −0.065 R.
- **Significance:** no ledger beats random after Holm or BH.
- **Out of sample:** the forward record is itself out of sample: the engine was frozen before it.
- **Regimes:** not split in the forward record. Below about 100 trades per cell the intervals would be wider than the effects.

**Earlier research** (`research/trials.jsonl`, 1,714 records): 428 trials record a Wilson interval for a target of $10 or more with n ≥ 30.
- **Highest TP-first rate:** 72.4% (15m, +$10 before a $22 stop, 2026 live window), below random at z −1.0.
- **Lower bounds:** none reaches 90%.
- **Highest above random:** round-number entries, z ≈ 2.4 on 40–48% hit rates, before multiple-testing correction.

## 4. Changed-file inventory (vs production 8db7c7c85)

| File | Kind |
|---|---|
| `research/registrations/ENTRY-ACC-1.json` | Registration, with amendment A1 |
| `audit/tools/entry_accuracy.py` | Measurement tool (read-only) |
| `audit/tools/mt5_shot_digitize.js`, `audit/tools/mt5_shot_reconcile.py` | Screenshot reconciliation (read-only) |
| `tests/test_entry_accuracy.py` | 6 tests |
| `tests/test_mt5_shot_reconcile.py` | 2 tests |
| `docs/entry_accuracy/` | Reports A–D, shadow design, this audit, and 7 evidence files (market prices and times only) |

## 5. Tests and CI

| Check | Result |
|---|---|
| Full suite on the branch after production was merged in (`python -m pytest -q tests`) | 1343 passed, 0 failed |
| `tests/test_entry_accuracy.py` and `tests/test_mt5_shot_reconcile.py`, final versions | 8 passed |
| Mutation of the new rules | 4 of 4 (lost alerts, latency) and 5 of 5 (bands, clusters) killed |
| `audit/tools/protected_check.py` | PASS |
| Freeze key | `1f88aad357497da4:4440d52587f5cc6b`, unchanged |
| ruff on the PR's Python files | clean |

GitHub's checks on the pushed head are recorded in the PR description.
