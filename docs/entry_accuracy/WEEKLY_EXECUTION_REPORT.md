# D. Weekly execution report, week ending 27 Nov 2026

## Results

### TP before stop, separate from entry accuracy

**Engine forward record since 15 Nov** (836 trades; costs modelled; `docs/final_audit/FINAL_AUDIT_2026-11-28.md`):

| Target before the stop | Engine | Matched random entries |
|---|---|---|
| +$10 | 53.9% | 55.8% |
| +$15 | 46.1% | 46.8% |
| +$20 | 40.0% | 40.8% |

- **Net expectancy:** −0.123 R per trade after costs; matched random −0.065 R.
- **Verdict:** NO EDGE — INSUFFICIENT EVIDENCE.

**C1 confirmed setups** (n = 4; PROXY prices):

| Setup | Outcome |
|---|---|
| #1 | TP2 |
| #2 | TP2 |
| #5 | SL. The entry was the stale reopen quote |
| #6 | TP2 |

Too few to estimate a rate; INSUFFICIENT EVIDENCE.

### Executions and costs

- **Actual executions:** none recorded. No MT5 fill or statement has been received. The ledger is ready (`docs/MANUAL_LEDGER.md`).
- **Costs:** modelled at spread $0.50 + slippage $0.40 + commission $0.07 per oz. The screenshot read a spread of about $0.60 at the close; there are no fills to compare actual costs against.

## Status

**Is the 90% target achieved?**
- Entry accuracy: 25% (n = 4, PROXY).
- TP-first rate: no edge over random.

Neither is achieved.
