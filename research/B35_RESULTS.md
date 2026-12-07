# B35: mandate section 11 techniques at +$10 before a $13 stop — results (2026-12-07)

## How the study was run

Registration: `research/registrations/B35.json`. Each step was committed and pushed to branch
`claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-forensic-audit` before the next:

1. Registration, commit `36b98713`, before any code.
2. Code and tests, commit `70bbf332`: 8 tests. Three planted mutants are caught: a look-ahead in a feature, an unrestricted Bayesian update, and a CUSUM without reset. The CUSUM test was strengthened to catch the last one, before the run.
3. One run, the only run.

**Data**
- Hash `ddf82fb7151572f8`; code hash `bf00bf4f9ba873c2`.
- 474,466 tradable 5-minute bars, 2020-03-16 → 2026-12-07 21:15 UTC: research-data `48fd0f87`, then the production store.
- EUR/USD 15-minute bars run to 2026-11-25 17:30; 349 rows have no EUR/USD reading and get 0.

**Rows.** 78,148, one per (hourly decision bar, direction):

| Partition | Rows | Decided | Status |
|---|---|---|---|
| Development | 32,492 | 32,325 | used for fitting |
| Validation | 16,770 | 16,491 | read before by earlier studies |
| OOS | 28,750 | 28,675 | read before by earlier studies |
| Fresh | 136 | 134 | read by no study; three trading days |

**Records**
- `research/results/b35_2026-12-07.json`;
- 12 lines in `research/trials.jsonl` (1,950 → 1,962).

**Reproduce:**

```
python -m quantum.research.b35 --rd <research-data checkout> --store <market-data checkout> --out b35.json
```

With the store at a later date, the fresh rows and the data hash differ. Every partition up to 2026-12-02 22:00 is unchanged.

## 1. Answer

**No technique adds out-of-sample information worth trading.**

| Measure | Result |
|---|---|
| Verdicts | All 11 techniques are **NO DEMONSTRATED EDGE** |
| Brier skill (validation and OOS) | −0.0009 to +0.0007 |
| AUC | 0.487 to 0.523 |
| Selected entries vs matched random | none above them after Holm |
| Net result | every selected set loses money after the broker's costs |

The no-edge rate of the geometry is 13 / 23 = 56.52%. The development rate is 56.34%.

| Technique | Validation BSS [95%] | OOS BSS [95%] | OOS AUC | OOS selected: rate vs matched random, lift [95%], Holm | OOS net R [95%] (1x cost) |
|---|---|---|---|---|---|
| T1 Bayesian, sequential | −0.0007 [−0.0024, +0.0011] | +0.0004 [−0.0008, +0.0017] | 0.509 | 56.7% vs 56.6%, [−2.1, +2.2], 1.00 | −0.064 [−0.100, −0.028] |
| T2 Competing risks | −0.0008 [−0.0018, +0.0003] | −0.0004 [−0.0010, +0.0002] | 0.498 | 55.5% vs 55.8%, [−1.5, +1.0], 1.00 | −0.079 [−0.100, −0.059] |
| T3 HMM regime | +0.0005 [−0.0005, +0.0014] | +0.0007 [+0.0001, +0.0012] | 0.523 | 57.6% vs 58.4%, [−3.1, +1.6], 1.00 | −0.052 [−0.089, −0.014] |
| T4 Change point (CUSUM) | −0.0009 [−0.0030, +0.0013] | −0.0003 [−0.0017, +0.0010] | 0.499 | 55.7% vs 56.1%, [−3.0, +2.0], 1.00 | −0.081 [−0.122, −0.040] |
| T5 Permutation entropy | +0.0003 [−0.0005, +0.0011] | +0.0002 [−0.0003, +0.0006] | 0.511 | 56.8% vs 56.0%, [−1.5, +3.0], 1.00 | −0.064 [−0.103, −0.026] |
| T6 Volatility clustering | −0.0002 [−0.0005, +0.0001] | −0.0001 [−0.0003, +0.0001] | 0.503 | 56.5% vs 56.2%, [−0.3, +0.9], 1.00 | −0.063 [−0.072, −0.053] |
| T7 Session × structure | −0.0008 [−0.0017, +0.0002] | −0.0007 [−0.0014, −0.0000] | 0.490 | 54.5% vs 55.2%, [−2.9, +1.4], 1.00 | −0.098 [−0.133, −0.066] |
| T8 EUR/USD cross-asset | +0.0001 [−0.0002, +0.0004] | +0.0001 [−0.0002, +0.0003] | 0.504 | 56.5% vs 56.0%, [−0.2, +1.4], 0.85 | −0.068 [−0.081, −0.054] |
| T9 Previous-day sweep | +0.0000 [−0.0008, +0.0009] | −0.0002 [−0.0007, +0.0004] | 0.500 | 56.0% vs 56.0%, [−0.3, +0.4], 1.00 | −0.077 [−0.083, −0.071] |
| T10 Trend baseline (24 h) | +0.0001 [−0.0005, +0.0006] | +0.0004 [+0.0000, +0.0007] | 0.518 | 57.7% vs 56.5%, [−0.3, +2.7], 0.57 | −0.048 [−0.073, −0.024] |
| T11 Everything combined | −0.0005 [−0.0032, +0.0022] | +0.0002 [−0.0015, +0.0019] | 0.514 | 58.0% vs 56.4%, [−0.5, +3.6], 0.73 | −0.043 [−0.077, −0.008] |

**The near misses:**
- **T3 (HMM):** its OOS skill interval is above zero, but the gain is 0.07% of the Brier score. Its validation interval contains zero. Its selected entries do worse than matched random and lose 0.052 R each.
- **T10 (simple 24-hour trend):** it does as well as the combination of everything (T11). Complexity adds nothing.
- **Fresh rows** (3 trading days): too few. Bootstraps over 1–6 selected rows from one or two days give degenerate intervals and "Holm 0.00". These are not evidence.

## 2. The geometry (every row; no selection; all partitions)

| Stop / target ($ × price / 3600) | No-edge rate | Measured TP-first | Break-even after cost | Net R (1x / 1.5x cost) |
|---|---|---|---|---|
| 8 / 10 | 44.4% | 44.4% | 52.6% | −0.156 / −0.213 |
| 8 / 15 | 34.8% | 34.9% | 41.2% | −0.150 / −0.208 |
| 8 / 20 | 28.6% | 28.6% | 33.9% | −0.145 / −0.203 |
| 13 / 10 | 56.5% | 56.2% | 62.8% | −0.107 / −0.147 |
| 13 / 15 | 46.4% | 46.3% | 51.7% | −0.101 / −0.142 |
| 13 / 20 | 39.4% | 39.1% | 43.9% | −0.095 / −0.137 |
| 20 / 10 | 66.7% | 66.6% | 71.5% | −0.075 / −0.104 |
| 20 / 15 | 57.1% | 57.3% | 61.3% | −0.073 / −0.102 |
| 20 / 20 | 50.0% | 49.9% | 53.7% | −0.069 / −0.098 |

- **The race follows the no-edge rate.** The chance of the target before the stop equals stop / (stop + target) within 0.3 points in every geometry. That is what a driftless price path gives (gambler's ruin).
- **A wider stop raises the hit rate, not the result.** No geometry reaches its break-even. A wider stop lowers the loss per trade only because costs are a smaller share of a larger risk.
- **No condition changes it.** At $13 / $10:
  - by session, Asia 56.2%, London 56.2%, New York 56.2%, late 56.1%;
  - by volatility tercile, 55.9%, 56.2% and 56.3%;
  - in the 30 minutes around 08:30 New York, 56.1%, against 56.2% outside.
- **Holding and adverse excursion** ($13 / $10):
  - median exit after 31 five-minute bars (2.6 h) for a win and 39 (3.3 h) for a loss;
  - the 90th percentiles are 121 and 136 bars;
  - before reaching the target, winners went against the entry by a median $3.85 (90th percentile $10.20, price-scaled).
- **Event study** (sweep of the previous day's high or low, reversal direction, against all rows of the same hour and direction): no horizon (+1, +4, +12, +24 h) has an excess move whose 95% interval excludes zero. This holds in the development, validation and OOS partitions.

## 3. Limits

- **Validation and OOS were read before** by B4-RN-V1, B13–B34, W1–W3 and BASE-RATES. B35 fitted nothing on them, but they are not untouched. The only unseen data is the fresh period, and it is too short.
- **Prices are Twelve Data mid prices, not the broker's bid / ask.**
- **Costs:**
  - commission is the broker's (VERIFIED);
  - the in-session spread of $0.37 is one reading;
  - $0.50 off session and the $0.20 slippage a side are ASSUMED;
  - stop slippage of $0.07 is the largest of four fills.
- **Rows overlap.** Hourly rows overlap in time; the day-clustered bootstrap accounts for same-day dependence, not for dependence across days.
- **Scope.** Each technique is one registered specification. Other specifications could differ. Choosing one after seeing these results would be a new, unregistered trial.
