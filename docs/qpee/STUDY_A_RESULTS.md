# QPEE Study A — cost-and-geometry map for the FundedNext Stellar 2-Step XAUUSD trade (results, 2026-12-10)

Registration `research/registrations/QPEE-A.json`, amendment `QPEE-A-A1.json`.
- **DESCRIPTIVE.** A map, not a test: no stop, target, session or rule is selected.
- **Read data.** Every period up to 2026-12-02 was read by earlier studies. The "fresh" stratum (after 2026-12-02 22:00) is 274 entries and carries no claim.

## Reproducibility

| Item | Value |
|---|---|
| Result file (reported) | `research/results/qpee_a_2026-12-10_r2.json` (run 2, after amendment A1) |
| Run 1 (kept) | `research/results/qpee_a_2026-12-10.json`: identical except the per-key A3 groups (fixed by A1) and the code hash |
| Inputs | research-data `48fd0f87`, market-data `8f41707c`, forward-ledger `74142680`, pinned 2026-12-10 21:09:13 UTC |
| Bars | 475,291 five-minute bars, 2020-03-16 01:10 → 2026-12-10 21:00 UTC, data hash `c517c88b204afb5d` |
| Entries | 78,286 (39,143 entry times × buy and sell; one per hour after a 30-day warm-up) |
| Code | `qpee_a.py`, `qpee_formulas.py` `df6ae74c…`, `qpee_stats.py` `92330621…`; `b36.py` `e8457742…`, `b32.py` `1a6a8451…`, `b33.py` `c99e4e03…` unchanged |
| Validation before the run | `docs/qpee/FORMULA_VALIDATION.md` (31 tests); `docs/qpee/FUNDEDNEXT_TERMS.md` |

## 0. Reproduction of the recorded figures

| Figure | Recorded | Re-computed | Verdict |
|---|---|---|---|
| BASE-RATES, +$15 before a $13 stop (scaled by price / 3600, mid, decided races) | 46.35% (35,345 / 76,256) | **46.35%**, identical counts; data hash `ba2b475b5fd3f277` = recorded; +$10 / +$13 / +$20 identical too | **REPRODUCED** |
| B34 K_30m, "+4.1 points, Holm p 0.073" | `B34_RESULTS.md` | read from `b34_2026-12-02.json` (not re-run): **oos +4.08 points** [+1.47, +6.54] over random (60.8% vs 56.7%, n 1,609), net R −0.004 [−0.050, +0.040]; development −0.9, validation −0.1, fresh +0.3 (n 28) | **CONSISTENT** with the record. The lift appears in one partition only, and net R is not above zero. |

## 1. Actual cost breakdown, FundedNext Stellar 2-Step

| Item | Value used | Evidence |
|---|---|---|
| Spread | 07–20 UTC $0.37 · 22–07 UTC $0.50 · 20–22 UTC $0.80 | OBSERVED as 13 single readings; the hourly profile is MODELLED; a distribution is MISSING |
| Opening commission | 0.0016% × lot × 100 × open price: $0.061 per oz at $3,814; $2.99 at 0.49 lot | OBSERVED on 7 positions (to the cent); PUBLISHED formula |
| Closing commission | 0 observed, but PUBLISHED "per side" | **CONFLICT:** both run (legs 1 / legs 2) |
| Entry slippage | 0 / 0.20 / 0.40 by scenario | **MISSING** (no requested prices); 0.20 is ASSUMED (B36) |
| Stop slippage | 0.07 / 0.19 | OBSERVED: 5 fills $0.00–0.19 |
| Target fills | at the level | OBSERVED: n = 1 |
| Swap | long −$1.07, short −$0.47 per oz per rollover; Wednesday × 3 | DOCUMENTED (account specification) + PUBLISHED (×3); never OBSERVED |
| Rejections, requotes, latency | — | **MISSING** (Journal) |
| Challenge against funded stage | the same commission structure | PUBLISHED (search excerpt); spread and swap on the funded stage NOT VERIFIED |

**Measured cost of a trade** (random entries, $13 stop, +$15, the same entries priced with and without costs, 24 trading hours):

| Scenario | $ per oz | R per trade | $ per trade at 0.49 lot |
|---|---|---|---|
| C1 observed-only (no entry slippage) | 0.99 | 0.074 | ≈ $48 |
| **C2 registered** (entry slippage $0.20) | **1.20** | **0.090** | **≈ $58** |
| C2, commission on both sides | 1.24 | 0.093 | ≈ $60 |
| C3 stress (spread × 2, slippage $0.40 / $0.19) | 1.89 | 0.142 | ≈ $92 |
| C2 without swap (positions closed before rollover) | **0.69** | 0.052 | ≈ $34 |

- **Swap is about 40% of the 24-hour cost** of a random entry: many 24-hour races cross the rollover. Trades closed before the rollover cost about $0.69 per oz.
- **The engine's real H4 trades** hold for hours, not a day, and cost $0.73–1.16 per oz under C2 (§7).

## 2. Geometry and target-first probabilities: random entries, fixed dollars, levels from the fill

**+$15 target.** "TP-first" = target before stop among races decided within 288 trading bars (CR1 day-clustered 95%). p₀ = S/(S+T); p₀ₑ = the executable closed form at the cell's mean spread and slippage.

| Stop | C0 TP-first (no cost) | p₀ | C2 TP-first | p₀ₑ | Neither within 24 trading h | C2 net R per trade [95%] | Profit factor | Break-even p* | Lift needed over p₀ₑ | Δ* $/oz |
|---|---|---|---|---|---|---|---|---|---|---|
| $8 | 33.2% | 34.8% | 30.4% [29.9, 30.9] | 32.0% | 10.6% | −0.127 [−0.139, −0.116] | 0.81 | 35.2% | 3.2 pts | 1.10 |
| $10 | 38.4% | 40.0% | 35.7% [35.3, 36.2] | 37.4% | 14.8% | −0.109 [−0.118, −0.101] | 0.81 | 40.3% | 2.9 pts | 1.15 |
| **$13** | **45.6%** | **46.4%** | **43.0% [42.7, 43.3]** | **44.1%** | 21.3% | **−0.090 [−0.094, −0.085]** | 0.82 | **46.7%** | **2.6 pts** | **1.23** |
| $15 | 49.9% | 50.0% | 47.4% | 47.9% | 25.2% | −0.081 | 0.82 | 50.3% | 2.4 pts | 1.26 |
| $20 | 59.2% | 57.1% | 57.0% | 55.3% | 33.2% | −0.068 | 0.82 | 57.3% | 2.0 pts | 1.34 |
| $30 | 72.7% | 66.7% | 71.0% | 65.2% | 42.8% | −0.054 | 0.80 | 66.8% | 1.6 pts | 1.41 |
| $90 | 95.3% | 85.7% | 94.9% | 85.1% | 54.2% | −0.022 | 0.77 | 85.8% | 0.7 pts | 1.48 |
| $135 | 98.3% | 90.0% | 98.2% | 89.6% | 55.6% | −0.013 | 0.76 | 90.0% | 0.5 pts | 1.49 |

**+$20 target, the same columns** (C2 unless stated):

| Stop | C0 TP-first | p₀ | C2 TP-first | Neither | C2 net R per trade | p* | Lift needed | Δ* |
|---|---|---|---|---|---|---|---|---|
| $8 | 25.4% | 28.6% | 23.1% | 15.6% | −0.127 | 28.9% | 2.6 | 1.15 |
| $10 | 30.0% | 33.3% | 27.7% | 20.6% | −0.108 | 33.6% | 2.4 | 1.22 |
| **$13** | **36.5%** | **39.4%** | **34.2% [33.7, 34.8]** | 28.0% | **−0.089 [−0.097, −0.081]** | **39.7%** | **2.2** | **1.30** |
| $15 | 40.6% | 42.9% | 38.4% | 32.3% | −0.081 | 43.1% | 2.1 | 1.34 |
| $20 | 49.9% | 50.0% | 47.8% | 41.0% | −0.068 | 50.2% | 1.8 | 1.42 |
| $30 | 64.6% | 60.0% | 62.8% | 51.4% | −0.055 | 60.1% | 1.4 | 1.50 |
| $90 | 93.0% | 81.8% | 92.5% | 63.9% | −0.023 | 81.9% | 0.6 | 1.58 |
| $135 | 97.4% | 87.1% | 97.2% | 65.5% | −0.014 | 87.1% | 0.5 | 1.58 |

**How to read these two tables.**
1. **With no cost, random entries break even.** C0 net R is between −0.010 and +0.011 R in every cell; pooled at $13 / +$15 it is +0.0005 [−0.003, +0.003]. Every dollar of loss in C1–C3 is cost.
2. **Small stops: measured matches the null.** Up to $15 the measured rate sits about 1 point below p₀. The gap comes from the conservative "both levels in one bar = stop" rule and from gaps.
3. **Wide stops: the TP-first rate is inflated, and the inflation is not an edge.** From $20 up, the measured rate rises above p₀ (72.7% against 66.7% at $30; 98.3% against 90.0% at $135). That happens because 33–66% of races reach **neither** level within 24 trading hours and are left out of the rate: the near target decides first, the far stop rarely decides at all. Net R stays negative in every such cell.
4. **What a strategy must beat.** At $13 / +$15 the break-even rate is 46.7%.
   - Measured executable random entries reach 43.0%, so the empirical gap is **3.7 points**.
   - Against the closed-form 44.1%, the gap is 2.6 points.
   - The +$20 equivalents are 39.7% against 34.2%: **5.5 points** empirical, 2.2 closed-form.

**Other cost columns at $13 / +$15** (net R per trade):
- C1 −0.074 (break-even 46.7%, TP-first 43.9%);
- C2 with commission on both sides −0.093 (break-even 46.9%);
- C3 −0.142 (TP-first 40.2%, lift needed 5.1 points);
- C3 with commission on both sides −0.145.

## 3. By session, partition, year and direction ($13 stop, C2, +$15)

| Stratum | Entries | TP-first [CR1 95%] | C0 (no cost) | Net R per trade (C2) | Cost $/oz |
|---|---|---|---|---|---|
| Asia 22–07 | 29,676 | 42.9% [42.4, 43.3] | 45.7% | −0.073 | 1.01 |
| London 07–12 | 17,166 | 43.3% [42.8, 43.8] | 45.7% | −0.074 | 0.98 |
| Overlap 12–16 | 13,684 | 43.2% [42.8, 43.7] | 45.7% | −0.092 | 1.22 |
| New York 16–20 | 13,500 | 42.8% [42.2, 43.3] | 45.3% | −0.122 | 1.55 |
| Late 20–22 | 4,260 | 42.1% [41.3, 43.0] | 45.7% | **−0.163** | **2.18** |
| development / validation / oos / fresh | 32,492 / 16,770 / 28,750 / 274 | 42.0 / 42.1 / 44.1 / 42.6% | 45.0 / 45.1 / 46.4 / 45.2% | −0.100 / −0.096 / −0.074 / −0.093 | 1.32 / 1.29 / 1.00 / 0.89 |
| Years 2020 … 2026 | about 8.5k–11.8k each | 41.4–44.6% | 44.6–46.7% | −0.104 … −0.067 | 0.95–1.39 |
| Buy | 39,143 | 45.1% [43.5, 46.7] | 47.7% (C0 net **+0.046 R**) | −0.060 | 1.40 |
| Sell | 39,143 | 40.9% [39.3, 42.4] | 43.6% (C0 net −0.045 R) | −0.119 | 1.00 |

- **Session.** No session changes the random race (C0 45.3–45.7% in every session). The session only changes the **cost**: New York and late hours are dearest, from the exit spread and from crossing the rollover.
- **Direction.** Gold's rise from 2020 to 2026 shows as a gross gain for random buys (+0.046 R) and a loss for random sells. After cost, buys are still negative (−0.060 R). This is the market's drift over the sample, not an entry method, and it cannot be assumed to continue.
- **Neither share** ranges from 0.1% (2026) to 39% (2021 and 2023: 38.0% and 38.9%). Fixed $13 / $15 levels are large relative to the moves of 2020–2023, when gold traded at $1,600–2,000.

## 4. Cost sensitivity ($13 stop, C2 base, one input at a time)

| Change | +$15 TP-first | Net R per trade | Measured cost $/oz | Lift needed (pts) | Δ* $/oz |
|---|---|---|---|---|---|
| C2 base | 43.0% | −0.090 | 1.20 | 2.57 | 1.23 |
| Spread × 0.5 / × 1.5 / × 2 | 43.9 / 42.0 / 41.1% | −0.073 / −0.107 / −0.123 | 0.98 / 1.42 / 1.64 | 1.78 / 3.36 / 4.15 | 1.00 / 1.45 / 1.67 |
| Entry slippage 0 / 0.10 / 0.40 | 43.9 / 43.4 / 42.1% | −0.074 / −0.082 / −0.105 | 0.99 / 1.10 / 1.40 | 1.86 / 2.22 / 3.29 | 1.03 / 1.13 / 1.42 |
| Stop slippage 0 / 0.19 | 43.0 / 43.0% | −0.087 / −0.094 | 1.17 / 1.25 | 2.44 / 2.80 | 1.19 / 1.29 |
| Commission 0 / on both sides | 43.0 / 43.0% | −0.087 / −0.093 | 1.16 / 1.24 | 2.43 / 2.72 | 1.18 / 1.27 |
| Swap off | 43.0% | **−0.052** | **0.69** | 2.57 | **0.72** |

**Closed form by price** (S = $13, London spread, slippage $0.20, no swap). Commission scales with price but stays small:
- $2,000 → $4,000: required lift 2.28 → 2.40 points (+$15), Δ* $0.64 → $0.67 per oz with commission on opening only.
- With commission on both sides: 2.40 → 2.63 points, Δ* $0.67 → $0.74.
- At every price, 0.49 lot.

## 5. Q3: what entry improvement would reach break-even?

At $13 / +$15, an entry would have to be on average **$1.0–1.9 per oz better** than an immediate market fill, **without adverse selection**:
- $1.03 (C1), $1.23 (C2), $1.93 (C3);
- $0.72 if positions avoid the rollover.

That is 0.07–0.14 R per trade, or equivalently a target-first rate 2.6 points above the executable no-edge rate (closed form, C2) or 3.7 points above the measured random rate.

Study B shows what happened when price improvement was attempted on the engine's signals: limit pullbacks bought $2–8 per oz better on the trades they filled, but the filled trades were adversely selected, and nothing improved per signal.

## 6. The 90% question

| Question | Answer |
|---|---|
| Stop for 90% with no edge (F11) | +$15: S = $135 (C0), $141 (C2, London), $149 (C3, Asia). +$20: $180 / $186 / $194. |
| What 90% costs at $135 / +$15 | 0.04 lot, $59 per win against −$545 per loss; C2 net −0.013 R per trade; **55.6% of trades reach neither level in 24 trading hours** |
| Highest TP-first rate among the 1,596 registered cells with S ≤ $30 and at least 30 decided | 82.2% [79.4, 85.0]: C0, $30 / +$15, year 2021, when many races at that geometry went undecided (the censoring inflation of §2) |
| Registered verdict | **"90% at S ≤ $30 is not supported by this data."** |
| Lift needed at $13 / +$15 for 90% | 90% − 43.0% = **+47 points** over measured executable random entries. The largest lift ever measured on this data is +4.1 points (B34 K_30m, one partition, not significant after Holm; §0). |

## 7. Engine setups at their own stops (forward ledgers; geometry and cost only)

3,498 closed trades. 3,493 were diagnosed: G4 records where present, 1,907 recomputed with `trade_diag.diagnose` unchanged; 5 could not be. No stop was changed.

| H4 timeframe | n (trading days) | Median S | Median T1 | +$15 before the own stop | p₀ | Gross R per trade [95%] | Cost $/oz C1 / C2 / C3 | Cost R C2 | Net R C2 [95%] | Net R, commission on both sides / C3 |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m | 2,018 (44) | $7.41 | $9.29 | 33.7% | 34.7% | −0.035 [−0.073, +0.002] | 0.53 / 0.73 / 1.39 | 0.108 | **−0.143** [−0.180, −0.105] | −0.152 / −0.234 |
| 15m | 671 (44) | $13.55 | $15.10 | 47.1% | 48.3% | −0.008 [−0.064, +0.049] | 0.56 / 0.76 / 1.42 | 0.059 | **−0.067** [−0.123, −0.011] | −0.072 / −0.118 |
| 30m | 220 (27) | $22.31 | $22.30 | 60.9% | 60.4% | +0.047 [−0.068, +0.162] | 0.63 / 0.83 / 1.50 | 0.037 | +0.009 [−0.106, +0.125] | +0.006 / −0.022 |
| 1h | 173 (44) | $31.21 | $29.97 | 63.0% | 67.0% | −0.124 [−0.240, −0.007] | 0.69 / 0.89 / 1.56 | 0.029 | **−0.152** [−0.268, −0.037] | −0.155 / −0.174 |
| 4h | 55 (31) | $61.44 | $64.50 | 83.6% | 80.3% | +0.072 [−0.106, +0.249] | 0.96 / 1.16 / 1.80 | 0.019 | +0.053 [−0.123, +0.229] | +0.052 / +0.041 |

- **Small stops make cost decisive.** On 5m the median stop is $7.41, so about $0.73 per oz of cost (C2) is 0.108 R, three times the gross shortfall (−0.035 R).
- **Every timeframe sits at its own no-edge rate.** The +$15-first rates track p₀.
- **Per engine key.** All eight keys are on file (amendment A1). For 5m, net R (C2) is −0.19 to −0.11 for every key with at least 30 trades, apart from one 2-day key of 40 trades at +0.05.
- **Other arms.** Treatment, challenger and H3 on 5m have 43–55 trades and nets between +0.09 and −0.04 R. They are listed in the results file; there are too few to read.

## 8. Actual executions (FundedNext, 7 positions, 12 fills; aggregates)

- **Commission:** all 7 equal 0.0016% of the opening value to the cent; none on a closing deal.
- **Stop slippage:** $0.00, 0.02, 0.02, 0.07, 0.19.
- **Prices against the vendor:** 11 of 12 fills within $0.60 of the vendor's 5-minute bar at UTC+2; one stop fill $1.94 beyond it.

n is far too small to generalise; these anchor the scenarios, nothing more.

## 9. Missing execution data and what each gap does to the numbers

| Missing | Effect here |
|---|---|
| A spread distribution (ticks or M1 with spread) | the spread profile comes from 13 readings; C3 doubles it as a bound |
| Entry slippage (requested prices) | 0 / 0.20 / 0.40 scenarios: ±0.016 R per trade at $13 |
| Commission on closing deals | legs 1 and 2 both shown: 0.003 R per trade |
| Intrabar order of stop and target | "both levels in one bar = stop" lowers the measured rates about 1 point below p₀ |
| Swap actually charged | never observed; it is about 40% of the 24-hour random-entry cost |
| Journal (latency, requotes, rejections) | not modelled |
| Funded-stage conditions | not verified |

## 10. Statistical limitations

- **Mid prices.** Twelve Data mid with modelled bid/ask; the broker's extremes can exceed the vendor's (one observed case, $1.94).
- **Pooled-direction intervals are too narrow.** Each entry time is used as a buy and a sell, whose outcomes are almost mirror images. The pooled design effect is therefore below 1 (0.01–0.5 for S of $13–20), and those CR1 intervals understate the uncertainty of any one-direction rule. **Per-direction cells** have design effects around 8 (n_eff about 3,700 of 39,143 at $13 / +$15) and are the right scale for a strategy: about ±1.6 points.
- **Overlap.** Hourly entries with 24-hour horizons overlap; all intervals are clustered by trading day (about 1,700 days).
- **Horizon.** 288 cleaned bars spans more than 24 clock hours across breaks and weekends; the clock span is in the file.
- **Read data.** Everything to 2026-12-02 is read data and descriptive only.

**Operating decision unchanged: NO VALIDATED EDGE = NO TRADE.**
