# Report D — Statistical and performance audit (forensic audit, 2026-12-07)

## 1. Independent reproduction of the audit pack (26 Nov)

**Commands.** Each line was recomputed from raw records, not from the pack's own figures:
- `tools/h4_repro.py` is new code. It reads the archived ledger entries and does not call `forward_stats.py`.
- Output: `evidence/audit_pack_reproduction.txt`.

| Pack claim | Recomputed | Result |
|---|---|---|
| 5m H4: 404 trades, win 34.7% [30.2, 39.4], −0.138 R [−0.212, −0.063], sum −55.73 | 404; 140 wins = 34.7% [30.2, 39.4]; −0.138 R; trade bootstrap [−0.211, −0.060]; **day-clustered [−0.211, −0.060] (11 days)**; sum −55.73 | **REPRODUCED** (the intervals differ only by resampling) |
| 1h H4: 37 trades, −0.308 R [−0.511, −0.093], sum −11.38 | 37; 12 wins = 32.4% [19.6, 48.5]; −0.308 R; trade bootstrap [−0.516, −0.090]; sum −11.38 | **REPRODUCED.** The day-clustered interval [−0.421, −0.208] rests on 9 days and is **not reliable** (too few clusters) |
| Whole life of that key (to 30 Nov) | 5m H4 471 trades, −0.143 R [−0.215, −0.069]; 1h H4 42 trades, −0.288 R [−0.494, −0.081] | **NEW:** both stayed negative |
| Seven forward-test arms | code: treatment, control, challenger, H2, H3, H4, H5 (H6 closed); manifests per arm | **REPRODUCED.** H6's ledgers are its frozen 15-Nov record, not new trades |
| Freeze key `1f88aad357497da4:4440d52587f5cc6b` at `505f05ecc`; manifest 7 OK | the same, from a worktree of `505f05ecc` | **REPRODUCED** |
| 1,560 production trial records; 4,045 distinct across branches | 1,560 at `505f05ecc`. Distinct across 89 branches today: 4,435, which is 4,045 + the 390 production lines added since. Production now has 1,962 (with B35) | **REPRODUCED**; GA-02 is still open |
| 367 sends 15–26 Nov: 365 accepted, 2 HTTP 429 | 367: 365 `DELIVERY_UNCONFIRMED` (200), 2 `RETRY_FAILED` (429, breakouts, 22 Nov 23:52:23); streams 249 / 49 / 26 / 21 / 13 / 9 | **REPRODUCED** |
| Latest 40 production runs succeeded | 40 of 40 `quantum-site` runs, 25 Nov 21:31 → 26 Nov 07:46, all on `505f05ecc` | **REPRODUCED** |
| 1,077 Python tests passed; 20 JavaScript | at `505f05ecc` in this sandbox: 1,075 passed and 2 skipped (both need scikit-learn, absent here); JavaScript 20 of 20 | **REPRODUCED**, apart from the environment |
| Spread readings $0.45–0.52 (Asia), about $0.80 (New York close) | the screenshots are not in the repository; the readings are as recorded in `docs/final_audit/BROKER_COST_VALIDATION.md` | **RECORDED, NOT REPRODUCED** (DATA REQUIRED) |
| 300-record outcome limit (GA-03) | `sweeps.KEEP = 300` and `breakouts.KEEP_EVENTS = 300` still cap the in-state lists, but since PR #141 every record version is appended to `forward-ledger/outcomes/` (10 day files) | **FIXED** since the pack |
| W13 session continuation −0.001 R [−0.073, +0.070] | its input data (hash `f113f97ad2105ff9`) no longer exists: `research-data` is force-pushed, 1 commit (GA-15) | **NOT REPRODUCED** |
| B-series verdicts | B34 and B35 recomputed in their own one runs; B1–B31 read from committed results | B34 / B35 **REPRODUCED by their runs**; older studies **RECORDED** |

**Discrepancies found:** none in the numbers the pack reports. Two caveats:
- **Its intervals treat trades as independent (GA-09, still open in `forward_stats.py`).** The day-clustered interval is reported above; with 9–14 days of clusters it is itself unreliable.
- **Its "1,077 passed" is not proof of profitability.** The pack says so, and so does this report.

## 2. The central question: the chance of +$10 before the stop

Source: B35 descriptive (`research/results/b35_2026-12-07.json`):
- 77,625 decided hourly entries in both directions, 2020-04 → 2026-12-07;
- broker costs (Amendment I: commission VERIFIED; spread partly measured; slippage ASSUMED).

| Question (mandate §6) | Answer from the data |
|---|---|
| 1. P(+$10 before a $13 stop) | **56.2%** (the no-edge rate 13 / 23 = 56.5%). Break-even after cost 62.8%; net −0.107 R per trade |
| 2. P(+$15 first, $13 stop) | **46.3%** (no-edge 46.4%); break-even 51.7%; −0.101 R |
| 3. P(+$20 first, $13 stop) | **39.1%** (no-edge 39.4%); break-even 43.9%; −0.095 R |
| 4. With the stop distance | $8 / $13 / $20 stop at +$10: **44.4 / 56.2 / 66.6%**. These equal S / (S + 10). A wider stop buys hit rate, not expectancy: −0.156 / −0.107 / −0.075 R |
| 5. By session | Asia 56.2%, London 56.2%, New York 56.2%, late 56.1% |
| 6. By volatility regime (EWMA terciles) | 55.9%, 56.2%, 56.3% |
| 7. By entry type | 74 mechanism × timeframe units (B34): within a few points of matched random. Best OOS: trend continuation (K) 30m 60.8% vs 56.7%, and 1h 61.2% vs 57.2%; net R ≈ 0 (Report B) |
| 8. Cost effect | at $13 / $10 the cost moves break-even from 56.5% to 62.8% (+6.3 points). At 1.5× cost, net −0.147 R |
| 9. False signals | for a no-edge entry, 43.8% of +$10 / $13 trades end at the stop. No tested rule lowers that share significantly (B34, B35) |
| 10. Holding period | median 31 five-minute bars (2.6 h) to a win and 39 (3.3 h) to a loss; 90th percentiles 121 and 136 bars |
| 11. Adverse excursion before the target | winners went a median $3.85 against the entry (90th percentile $10.20) before +$10 |
| 12. News / volatility expansion | within 30 min of 08:30 New York: 56.1% (n 4,270); highest volatility tercile 56.3%. No difference. Price gaps make losses beyond 1 R possible (worst recorded gap losses $6,061 and $2,922 on $650 plans; W5 / W7) |

**$10 of price is not $10 of profit.** Under the $650 plan the lot is 0.46 (46 oz):

| Item | Amount |
|---|---|
| A win (+$10 of price) | $460 gross |
| Costs | spread $0.37 × 46 = $17.02 (one in-session reading); commission 0.0016% of $172,500 = $2.76 (VERIFIED); slippage 2 × $0.20 × 46 = $18.40 (ASSUMED) |
| Net win | about **$422** |
| A loss at the $13 stop | $598 + $38.18 cost + stop slippage ≈ **$639** |
| Expected result at the measured 56.2% | 0.562 × 422 − 0.438 × 639 ≈ **−$43 per trade**, before swap (a BUY held past 17:00 New York loses a further $49.29 a night at 0.46 lot) |

**The 90% aspiration.**
- Under the measured behaviour, P(+$10 first) reaches 90% only with a stop of about $90: S / (S + 10) = 0.9.
- That stop gives a negative expectancy after cost, and a $650 risk would allow a lot of about 0.07.
- **No tested rule produces 90% by selection.** The best selected sets in B34 and B35 are 57–62%, against matched random 56–58%.
- An observed 90% would need n ≥ 184 for its 95% lower bound to clear 85% (`research/01`).
- **There is no evidence for 90%, and none was manufactured.**

**Confirmation after the alert ($15–$20) as an entry.**
- It is a valid entry method only if the outcome is measured from the price at the moment of confirmation. Counting the move that produced the confirmation is an outcome filter, and that is selection bias.
- Measured from the confirmation price:
  - **B30:** a $0 / $10 / $15 / $20 confirmation is not supported out of sample;
  - **B25:** entry delay does not hurt, and nothing beats entering at the close;
  - **C1 live:** 51.2% on 121.
- **Conclusion:** confirmation removes some losers and some winners in equal measure. It is not an edge.

## 3. Baselines, multiple testing and holdout contamination

**Baselines.**
- B34 compares each unit with random entries matched on partition, session, direction and volatility, under identical execution and cost.
- B35 compares each technique's selected entries with the rate of all entries in the same session × direction × volatility stratum of the same partition, and its probabilities with the constant base rate (Brier skill).
- The "buy and hold" reference does not apply to a +$10 race. The race's own no-edge rate S / (S + T) is the correct null. The data match it in every geometry (Report B §J, B35 §2).

**Multiple testing.**
- About 4,447 distinct trial records exist across all branches (4,435 + B35's 12), and several W-studies log one line for many mechanisms.
- At α = 0.05, chance alone would give about 220 "significant" results.
- A Bonferroni bound over 4,447 tests needs p < 1.1 × 10⁻⁵ (|t| ≈ 4.4).
- No unit in B34 or B35 reaches even the within-study Holm threshold.
- **No programme-level Reality Check, SPA or PBO has been computed across all studies (GA-02).** Since no study found a supported rule, the correction cannot change the conclusion. It would be needed before any future "discovery" is believed.

**Holdout contamination** (`evidence/partition_use_ledger.txt`, every registration on every branch):

| Period | First read by | Read since by | Status |
|---|---|---|---|
| Development 2020-01-24 → 2023-01-24 | the whole programme | — | open by design |
| Validation 2023-01-24 → 2024-07-01 | B4-RN-V1 (1 Nov) | B13, B14, B16–B23, B30–B34, W1–W3, BASE-RATES, B35 | **contaminated**: second and later looks |
| Holdout 2024-07-01 → 2026-01-01 | B19–B23 (7 Nov) | B30–B34, W1–W3, BASE-RATES, B35 | **contaminated** |
| 2026-01-01 → 2026-12-02 22:00 | PHASE_D ("unsealed 2026") | B32–B34, BASE-RATES, B35 | **contaminated** |
| After 2026-12-02 22:00 | — | B35 reported it only (136 rows, no verdict) | **the only unseen data** |

- **Forward-test independence.** No forward-test rule was changed on forward results. Every amendment was approved before its code and none cites a forward outcome.
- **But the amendments restarted every forward test** (11 keys in 71 days), so the forward record per engine is 1–15 days long. The research verdicts were influenced by earlier research looks (the contamination above), not by the forward test.

## 4. Forward records (current state, 7 Dec)

| Record | Result | Status |
|---|---|---|
| H4 5m / 1h under key `1f88…` | −0.143 R (n 471) / −0.288 R (n 42), both below 0 | negative |
| H4 since the 3 Dec restart (key `744b…`) | 5m 38, 15m 15, 30m 11, 1h 4, 4h 2 entries | too few |
| Engine signal tests B15 … B15e | never 30 decided under one key; B15e 0 (the engine gave 0 signals on 3 and 4 Dec) | no verdict |
| B9-GRAB-FWD | 12 / 23 on 26 Nov (pack) | no verdict |
| C1 confirm | 51.2% on 121 (2 Dec audit) | no edge |
