# 2. Order blocks and volume: what has been measured

Read-only synthesis, 12 December 2026. Sources are named per row.

## A. Order blocks

### Definitions used in the tests

| Study | Definition (in code, committed before the run) | Data |
|---|---|---|
| B2 / B2b / B2c `OB_RETEST` | At each structure break, take the last opposite-colour candle in the 10 bars before the break. The signal fires on the **first** bar within 50 bars that trades into that candle's range **without closing through it**. The trade is in the break's direction. (`quantum/research/b2.py`) | Twelve Data XAU/USD, 15m and 1h, development 2020-01-24 → 2023-01-24 |
| B2 `FVG_RETEST` | A 3-bar fair-value gap of at least 0.10 ATR. The signal fires on the first bar within 20 bars that trades into the gap without closing through it. | as above |
| B16 | A sweep or breakout of a day / week / month / 4h / 1h level, tagged by zone: order block, value-area edge or POC. | Twelve Data 15m, 2020-04 → 2023-01 |
| B3 | Sequences: sweep → market-structure shift (MSS) → first FVG retest. | as B2 |
| B36 Bot 3 | Structure features (BOS, CHoCH, order-block proximity) in a calibrated logistic model | 474,466 5-minute bars, 2020-03 → 2026-12 |

### Results

**B2 order-block retests**, development data (`research/B2_DEVELOPMENT_RESULTS.md`, `B2B_`, `B2C_`):

| Geometry | TF | n | Target first | Random, same mix | z | Net R per trade |
|---|---|---|---|---|---|---|
| +$20 before −$10 | 1h | 766 | 32.8% | 33.3% | −0.31 | −0.096 |
| +$20 before −$10 | 15m | 1,928 | 31.6% | 33.3% | −1.55 | −0.134 |
| +$10 before −$10 | 15m | 2,561 | 49.6% | 49.8% | −0.16 | −0.091 |
| +$10 before −$10 | 1h | 823 | 48.4% | 49.8% | −0.84 | −0.110 |
| +$20 before −$20 (B2b) | 15m | 1,307 | 49.6% | 49.9% | −0.26 | −0.048 |
| +$20 before −$20 (B2b) | 1h | 663 | 49.2% | 50.0% | −0.42 | −0.057 |

**Fair-value-gap retests, the only positive trial.** 1h FVG retest at +$20 / −$20: 52.6% (n 1,045) against a 52.1% break-even. Across the family, White's Reality Check p = 0.996: the best of 18–54 trials is what chance produces.

**B16 by zone**, +$15 before −$13 (`research/B16_RESULTS.md`):

| Zone | Result |
|---|---|
| Order-block sweeps | 40–49% (n 60 / 85) |
| POC | 47.0% (n 2,236) |
| Value-area edge | 46.3% (n 3,537) |
| Random | 46.2% |

**B3 sweep → MSS → FVG sequences:**
- Best: 56.5% (n 108, 1h) against 48.4% random, z +1.67.
- Across 48 treatments the mean lift was +0.84 points: noise level.

**B36 Bot 3 (structure)** (`docs/multibot/b36/REPORT_B_C_BOTS.md`):

| Partition | AUC | Brier skill | Lift interval | Verdict |
|---|---|---|---|---|
| Validation | 0.510 | +0.0001 | −4.4 to +5.4 points | NO DEMONSTRATED PREDICTIVE VALUE |
| Out-of-sample | 0.490 | −0.0006 | −2.7 to +4.2 points | NO DEMONSTRATED PREDICTIVE VALUE |

### Answers to directive §2C

| Question | Answer from evidence |
|---|---|
| Do order blocks carry information beyond ordinary support / resistance? | **No.** OB retests are at or below random (z −1.55 to −0.16). The plain support/resistance reaction (B34 I) is also within noise (out-of-sample lift −1.5 to +3.2 points, n 213–563). Neither shows information. |
| First retest versus later retests | B2 tested the **first** retest only (within 50 bars, no close through). Later retests: **not measured**. |
| Fresh vs mitigated; partial vs complete mitigation; breaker blocks; failed OBs | **Not measured as separate classes.** B2's "no close through" condition is a freshness filter. Breaker blocks were never coded. |
| Distance, age, displacement, prior interactions, ATR-normalised size, penetration, reaction strength, time to reaction | **Not measured individually.** Measuring them now on 2020–2026 data would be a search on data already read 22+ times: it can reject, not validate. It would need a registered study on 2010–2019 HistData (2018–2019 never read), which requires approval (doc 10). |
| Overlap with liquidity / breakout zones | B16 order-block-tagged sweeps 40–49% (n 60 / 85), no better than untagged. |

**Order-block verdict: NO VALIDATED EDGE.** The tested definitions carry no information. The attribute-level questions are untested; see the limitation above for why that matters.

## B. Volume and participation

### Sources: what exists and its limits

| Source | Availability in this project | What it measures | Limitation |
|---|---|---|---|
| Twelve Data XAU/USD | Production and research bars 2020–2026 | **No volume.** The research series carries none (`B2_DEVELOPMENT_RESULTS.md` §2; `B16_RESULTS.md`, amendment). | B16's "volume profile" had to be time-at-price, not traded volume |
| COMEX GC trades with aggressor side | Databento `GC.v.0` trades, 2020-01-24 → 2023-01-24, **74,514,416 trades**, $93.27 paid from sign-up credit (B5) | Real exchange volume, buyer- or seller-initiated | Development period only. A further pull is paid (needs approval). No order-book data (the book was dropped at amendment A1). |
| COMEX GC=F (Yahoo) | Daily volume on the website's right panel | Exchange daily volume | No long intraday history (Yahoo keeps about 730 days of 1h) |
| MT5 tick volume | **Not available** | The broker's tick count | Needs the operator's M1 export (R2, `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §3); never supplied |
| HistData ticks 2010–2019 | In the repository's Actions cache | Tick **counts** only | HistData removes volume (its FAQ); the spread is constant per file |
| Dukascopy ticks | Not acquired at scale | Quote sizes on Dukascopy's ECN | Throttled from cloud servers (doc 10) |

**No missing volume was invented anywhere.** Where volume was absent, the test either used time-at-price, labelled as such (B16), or was marked NOT TESTED (B2 row 29).

### Results

**B5, COMEX order flow** (`research/B5_DEVELOPMENT_RESULTS.md`):

| Measure | Result |
|---|---|
| Features | aggressor imbalance over 1 / 5 / 15 / 60 minutes; trade-count z-score |
| Model AUC (out-of-fold, 110,858 decisions) | **0.50** for both models |
| Best rule | 52.0% at +$10 before −$10, against 49.8% random and a **54.4% break-even** |
| Net per trade at 0.5 lot | −$21 to −$93 for all 18 trials |
| What order flow does show | After the strongest buying hour, price drifts down about **$0.3** over the next hour (mirror after selling): about a fifth of the trading cost |

**B5c (Dukascopy book imbalance):** declared in `research/ORDER_FLOW_RESEARCH.md` for the operator's laptop and never run.

**QPEE-SW1 F3 and F4** (tick activity, and order-flow imbalance with unit sizes) on 2010–2019:
- Each was searched as top / bottom tercile filters on development (`docs/qpee/SWEEP_STUDY_TABLES.md`).
- The chosen rules (R1 / R3: F4 top; C1: F3 top) **failed validation** (Holm p 0.218–1.0).

### Answers to directive §2D

| Question | Answer |
|---|---|
| Does volume confirm or contradict price? | On COMEX flow 2020–23: it **contradicts slightly**, a reversal of about $0.3, below cost. No confirmation effect was found. |
| High-volume breakout with acceptance or rejection; low-volume pullback; divergence; exhaustion | **Not measured.** ~~No free, long, intraday volume series exists for these windows.~~ *(Updated 12 Dec: the operator's MT5 M1 export now carries the broker's **tick volume**, TICKVOL, median 254 per minute, for **28 Aug – 26 Oct 2026 only**. Traded volume, VOL, is 0 throughout. That is about 7 weeks, one market regime, overlapping the live forward period. It is a count of the broker's quote updates, not exchange volume. A volume study on it is a new study that needs approval. Not studied.)* |
| Unblocking it | The rest of the MT5 M1 export (received only to 26 Oct) plus an approved study; or an approved paid COMEX pull. |

**Volume verdict: NO VALIDATED EDGE.** The breakout-specific volume questions are INSUFFICIENT DATA.

## Change history

| Date | Commit | Change |
|---|---|---|
| 2026-12-12 | `cae0116f9` | Written (final execution directive, read-only synthesis) |
| 2026-12-12 | this commit | Directive re-issued: evidence obtained after the package added (QPEE-NR1, QPEE-LB1, the operator's MT5 exports); superseded statements marked *(superseded 12 Dec)*; no new experiment |
