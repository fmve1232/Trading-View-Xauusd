# 4. Pullbacks and continuation: does waiting improve the entry?

Read-only synthesis, 12 December 2026. Sources are named per row.

**Terms used below.**
- **R** = the $650 risk unit; a full stop-out is about −1 R.
- **Lift** = target-first rate minus the matched random rate, in percentage points.
- **Out-of-sample** = data the method had not been built or tuned on.

## A. Pullback entries measured on the same signals as market entry

The cleanest test of directive §5: same signals, same anchored stop and target levels, missed orders kept in the accounting at 0 R.

**QPEE-B Part 3.**
- Engine H4 signals, +$15 target.
- Levels anchored to the decision; costs modelled (C2).
- Source: `docs/qpee/STUDY_B_RESULTS.md` §5.

| TF | Method | Fill rate | Net R per signal | vs market entry [95%] (Holm p) | Fill quality on fills ($/oz) | Price-and-timing term | Abstention term | Filled signals' market R vs matched random |
|---|---|---|---|---|---|---|---|---|
| 5m | A market | 100% | −0.110 | — | — | — | — | — |
| 5m | B pullback 2·s | 79.6% | −0.170 | −0.059 [−0.100, −0.021] (0.008) | +$2.19 | +0.129 | −0.188 | −0.270 R |
| 5m | C 0.5 ATR | 20.9% | −0.062 | +0.048 [−0.019, +0.115] (0.66) | +$7.94 | +0.073 | −0.025 | −0.599 R |
| 5m | G 0.5σ√2 | 26.2% | −0.075 | +0.036 [−0.028, +0.097] (0.81) | +$6.58 | +0.093 | −0.057 | −0.541 R |
| 15m | A market | 100% | −0.062 | — | — | — | — | — |
| 15m | B | 80.3% | −0.080 | −0.018 (1.0) | +$2.33 | +0.110 | −0.128 | −0.179 R |
| 15m | C | 40.1% | −0.109 | −0.047 (0.83) | +$8.11 | +0.128 | −0.175 | −0.535 R |
| 15m | G | 43.1% | −0.128 | −0.066 (0.21) | +$7.10 | +0.116 | −0.182 | −0.527 R |

**The same result on other data:**
- **B36**, methods B / C / G on modelled bid / ask: better prices on fills, but adverse selection. Every method is below 0 R per signal (`docs/multibot/b36/REPORT_F_ENTRY.md`).
- **QPEE-SW1 R2**, a limit at the swept level on 2010–2015:
  - fill 67.7%, median price 1.4 s better than an immediate fill;
  - lift −3.1 points;
  - per signal, a price term of +0.133 R and an abstention term of −0.211 R.

**Finding.**
- **What pullbacks gain:** a genuinely better price, $2–8 per oz.
- **What they lose:** the orders that fill are the signals where price kept going against the trade (−0.27 to −0.60 R against random). The signals they miss were the market entry's winners.
- **Net:** no pullback rule beat market entry after correction, on any dataset.

## B. Pullback completion, delay and continuation triggers

| Study | Rule | Result | Source |
|---|---|---|---|
| B25 | after a $15 close: enter at the close, +15 / +30 / +60 min, retest limit, stop order | close 46.4%, +15 min 47.5%, +30 min 48.9%, retest 45.2%, stop order 39.9%, against 46.3% random. No timing beats the close. | `research/B25_RESULTS.md` |
| B30 | wait for a $10 / $15 / $20 favourable move before entering | Holm p 0.81 / 0.81 / 0.52; every out-of-sample interval contains 0 | `research/B30_RESULTS.md` |
| QPEE-B Part 2 | delayed market orders | 5m: A5 −0.055 R (p 0.002), A15 −0.093 R (p 0.001). 15m: A5 −0.037 (p 0.031), A15 −0.060 (p 0.030). Price continues $0.23–0.27 per oz against the waiting entry. | `docs/qpee/STUDY_B_RESULTS.md` §4 |
| QPEE-B §6.1 | confirmation (a 15m close $15 beyond) vs immediate entry | price-and-timing −0.302 R, abstention +0.342 R. Net +0.040 [−0.067, +0.146], Holm 0.97. Confirmed setups 44.0% vs about 44% random. | as above §6 |
| B34 §5 | wait for the 15m bar to close in the signal's direction | +0.5 points vs random (unconfirmed 5m: +0.7). The wait costs $0.28–1.02 per oz in 14 of 15 mechanisms. | `research/B34_RESULTS.md` |
| QPEE-SW1 R3 | after a sweep, wait for a close beyond the sweep bar's other end | fill price 3.8 s worse. Per signal: price −0.246 R, abstention +0.306 R. Lift +0.9, not significant. | `docs/qpee/SWEEP_STUDY_RESULTS.md` |
| B37 / Method E | stop entry after a sweep | its gain over market entry was 102% / 107% abstention. REJECTED. | `docs/multibot/b37/REPORT.md` |

**Finding.**
- **Every "wait for completion" or "wait for confirmation" rule** either:
  - gave up price in the trade's direction (QPEE-B, B34 §5, SW1 R3); or
  - looked better only by not trading (abstention: B37, QPEE-B §6.1).
- **The few-minute drift** in the signal's direction after the decision is real but small ($0.23–1.02 per oz). It does not extend into a target-first edge.

## C. Pullback rules on trend structure

**B34 out-of-sample, +$10 before −$13** (`research/B34_TABLES.md`):

| Rule | Out-of-sample lift range across 5m–4h | Net R | Verdict |
|---|---|---|---|
| G20 (pullback to EMA20 in a stacked trend) | 0.0 to +1.6 | −0.073 to −0.038 | NOT SUPPORTED |
| G100 (pullback to EMA100) | −2.5 to +5.6 (4h, n 133) | −0.130 to +0.039 | NOT SUPPORTED |
| G200 (pullback to EMA200) | −0.8 to +1.9 | −0.114 to −0.046 | NOT SUPPORTED |
| E (breakout then retest within 0.25 ATR) | −1.7 to +1.4 | −0.119 to −0.054 | NOT SUPPORTED |

## D. Directive §5 items not measured

**Retracement-depth bands** (10–20, 20–30, 30–40, 40–50, 50–61.8, 61.8–78.6, > 78.6%), plus pullback speed, duration and the six pullback classes: ~~NOT MEASURED as such~~. *(Superseded 12 Dec: the bands were measured by QPEE-NR1; see the update below. Speed, duration and the six classes are still not measured.)*

Measured instead:
- fixed and volatility-scaled limit depths: 2·s, 0.5 ATR, 0.5σ√2, the swept level;
- EMA pullbacks.

All of them show the same adverse selection.

~~Measuring the bands needs a registered study on 2010–2019 HistData, with 2018–2019 never read; approval required.~~ *(Superseded 12 Dec: done as QPEE-NR1 with approval. 2018–2019 were later read once by QPEE-LB1, so no unread HistData year remains.)*

**Prior expectation from the evidence above:**
- a deeper band will fill less often;
- it will be more adversely selected.

That is not a result. It is why such a study needs a pre-set pass rule. *(12 Dec: the measurement confirmed both; see below.)*

## Update 12 Dec 2026: bands and waiting, measured after this package

**Sources:** `docs/qpee/NR1_RESULTS.md` (QPEE-NR1, approved 12 Dec, validation 2016–2017); `docs/qpee/LB1_RESULTS.md` (QPEE-LB1, approved 12 Dec, test 2018–2019 read once); `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md` (operator's MT5 M1 export, 7 Sep – 26 Oct 2026). Units in NR1 / LB1: s = price / 3600 (at $3,600, 1 s = $1). Lift = target-first minus matched random, points [95% day-cluster].

**Limit at a fixed share of the breakout leg** (QPEE-NR1 validation 2016–2017, 1,381 breakouts, +15 s, stop 13 s; a missed fill = 0 R per signal):

| Band | Filled | Target first | Random | Net R / trade [95%] | Fill vs immediate (s, median) |
|---|---|---|---|---|---|
| 10% | 99.8% | 43.8% | 45.8% | −0.091 [−0.156, −0.026] | −0.23 |
| 20% | 97.9% | 44.8% | 46.6% | −0.073 [−0.139, −0.007] | +0.53 |
| 30% | 83.9% | 47.1% | 47.6% | −0.028 [−0.098, +0.042] | +1.19 |
| 40% | 61.0% | 47.1% | 47.3% | −0.040 [−0.124, +0.043] | +1.95 |
| 50% | 38.7% | 45.8% | 47.7% | −0.065 [−0.165, +0.033] | +2.79 |
| 61.8% | 19.8% | 42.2% | 46.5% | −0.121 [−0.250, +0.012] | +3.85 |
| 78.6% | 7.4% | 42.0% | 47.8% | −0.124 [−0.340, +0.097] | +6.34 |

**Adverse selection grows with depth.** Lift against random:
- development: −4.2 (50%), −6.1 (61.8%), −10.2 (78.6%) points;
- validation: −1.6, −4.5, −6.4.

**Waiting for no retest** (15 / 30 / 60 min):
- target first 45.3% / 46.7% / 47.7% against random 47.4% / 48.5% / 48.6%;
- fills 0.7 / 1.1 / 2.4 s worse than immediate entry.

**Abstention.** W60's per-signal gain over immediate entry, +0.059 R [+0.001, +0.116], is a price-and-timing term of −0.069 plus an abstention term of +0.128. It is not better entries.

**Sweep pullback with H2's confirmation bar** (QPEE-LB1, 2018–2019): +1.9 (main levels) and +4.5 (swings) points against random, neither significant. It fills on 45–53% of sweeps.

## Verdict

- **Pullback entry: NO VALIDATED EDGE.** It gets better prices but is adversely selected, and is below market entry per signal.
- **Waiting for completion or confirmation: NO VALIDATED EDGE.** Price is lost during the wait, and any apparent gain is abstention.
- ~~Retracement-band study: INSUFFICIENT DATA.~~ *(superseded 12 Dec)*
- **Retracement bands 10–78.6%: NO VALIDATED EDGE** (QPEE-NR1, all 14 FAIL in validation). Deeper bands get better prices and worse selection.
- **Pullback speed, duration and the six pullback classes: INSUFFICIENT DATA.** They need a proposal and approval.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
