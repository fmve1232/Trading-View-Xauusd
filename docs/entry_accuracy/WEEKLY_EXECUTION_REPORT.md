# D. Weekly execution report, week ending 27 Nov 2026

## Results

### TP before stop, separate from entry accuracy

**Engine forward record since 15 Nov:** 836 trades on the 5m, 15m, 30m and 1h live ledgers; costs modelled. Source: `docs/final_audit/FINAL_AUDIT_2026-11-28.md` §8, §11 and §13, generated from `docs/final_audit/evidence/forward_matched_2026-11-28.json`. The market has been shut since the 27 Nov close, so these are the latest figures.

**Method:**
- Race from the fill on 5-minute bars, against the trade's original stop, within 7 days.
- A bar touching both the target and the stop counts as the stop.
- Each trade has 50 random entries matched on clock time, direction, stop and target distances, cost and holding period.

| Target before the stop | Engine, TP first [Wilson 95%] | Stop first | Undecided after 7 days | Matched random | Engine − random [95%, whole days resampled] |
|---|---|---|---|---|---|
| +$10 | 53.9% [50.6, 57.3] | 46.1% | 0 of 836 | 55.8% | −1.9 pts [−4.9, +1.5] |
| +$15 | 46.1% [42.7, 49.4] | 53.9% | 0 of 836 | 46.8% | −0.7 pts [−3.9, +3.7] |
| +$20 | 40.0% [36.7, 43.3] | 60.0% | 0 of 836 | 40.8% | −0.9 pts [−4.8, +4.7] |

**Net expectancy after costs:**
- engine: −0.123 R per trade;
- matched random: −0.065 R;
- difference: −0.058 R [−0.131, +0.052].

**By ledger:**
- No ledger is above its matched random entries after Holm or BH correction.
- 1h is below random (interval wholly under zero).

**Drawdown:**
- largest observed, 5m ledger: 68.2 R;
- largest observed, 15m ledger: 18.6 R;
- whole alert stream: 105.1 R combined.

**Verdict:** NO EDGE — INSUFFICIENT EVIDENCE.

A target-hit rate alone is not an edge: it is set mostly by the stop distance, and the random entries share that distance.

### C1 confirmed setups (n = 4; PROXY prices)

| Setup | Outcome | What happened |
|---|---|---|
| #1 | TP2 | |
| #2 | TP2 | |
| #5 | SL | A genuine reversal: the 5m bars reached 3526.83, then 3561.18 within minutes |
| #6 | TP2 | |

**#5 correction (29 Nov).** The first version of this report blamed setup #5's stop on "the stale reopen quote". That was wrong: #5 was mid-session on Thursday 20 Nov and its bars are genuine (`ENTRY_ACCURACY_REPORT.md`).

**Estimate.** 3 of 4 reached TP2: Wilson 95% interval 30.1–95.4%. That is too few to estimate a rate: INSUFFICIENT EVIDENCE.

### Executions and costs

**Actual executions.** None recorded.
- No MT5 fill or statement has been received.
- The ledger is ready (`docs/MANUAL_LEDGER.md`).

**Costs.** Modelled per ounce:

| Item | Cost |
|---|---|
| Spread | $0.50 |
| Slippage | $0.40 |
| Commission | $0.07 |

- The screenshot read a spread of about $0.60 at the close.
- There are no fills to compare actual costs against.

## Status

**Is the 90% target achieved?** No, on neither measure:
- **Entry accuracy:** 25% (n = 4, PROXY).
- **TP-first rate:** no edge over matched random.
