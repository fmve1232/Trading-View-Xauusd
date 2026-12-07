# Report C — Scientific literature and reference verification (forensic audit, 2026-12-07)

## 0. Method and limits

**What the project already cited.** 26 sources, R1–R26, in `research/01_RESEARCH_LITERATURE_REVIEW.md`, each with a status set by an earlier session:
- **V:** title, authors, year, venue and DOI confirmed;
- **V-venue:** the venue was confirmed but not the DOI;
- **not verified:** R24.

These were not re-verified here. Their statuses are reproduced as recorded.

**What this audit added.** Eight references the mandate names or that B35 uses. Each was checked by web search on 2026-12-07; the source pages are listed in §3.
- Direct access to publishers, DOI resolvers, SSRN and arXiv is blocked from this sandbox, so **no full text was read**.
- Each check confirms the bibliographic facts and the abstract's claim, nothing deeper.

**Statuses used here.**
- **V (this audit):** bibliographic facts confirmed by at least two independent indexes, or the publisher's page.
- **V-partial:** some fields not confirmed (named).
- **NOT VERIFIED:** cited from memory; must not be relied on until checked.

**Rule.** A paper is credited only with what its abstract or index record states. Nothing here says a paper supports a trading rule for intraday gold unless the paper says so.

## 1. Bibliography

### 1.1 Added and verified in this audit

| # | Reference | Status | What it establishes | What it does not establish |
|---|---|---|---|---|
| C1 | Hansen, P. R. (2005). A Test for Superior Predictive Ability. *Journal of Business & Economic Statistics* 23(4), 365–380. doi:10.1198/073500105000000063 | V (this audit) | A test of whether any of many forecasts beats a benchmark; more powerful than White's Reality Check and less sensitive to poor or irrelevant alternatives (abstract) | That any rule in this project beats its benchmark. It is a method. |
| C2 | Lo, A. W., Mamaysky, H. & Wang, J. (2000). Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation. *Journal of Finance* 55(4), 1705–1765 (NBER w7613) | V (this audit) | Kernel-regression detection of chart patterns. On U.S. stocks 1962–1996, several patterns carry some incremental information (abstract) | Profitability after costs; anything about intraday gold or about +$10-before-stop races |
| C3 | Brock, W., Lakonishok, J. & LeBaron, B. (1992). Simple Technical Trading Rules and the Stochastic Properties of Stock Returns. *Journal of Finance* 47(5), 1731–1764. doi:10.1111/j.1540-6261.1992.tb04681.x | V (this audit) | Moving-average and trading-range-break rules on the Dow Jones 1897–1986. Buy signals were followed by higher returns than sell signals, which is inconsistent with random-walk, AR and GARCH nulls (abstract) | That such rules beat costs today, or on 5m–4h gold. The study predates the data-snooping corrections of White (2000) and Sullivan, Timmermann & White (1999; R6) |
| C4 | Fine, J. P. & Gray, R. J. (1999). A Proportional Hazards Model for the Subdistribution of a Competing Risk. *Journal of the American Statistical Association* | V-partial (journal, year, authors and title confirmed; volume, issue and pages not confirmed) | Regression on the subdistribution hazard of one event type in the presence of competing events | B35 T2 does **not** implement Fine–Gray (see §2) |
| C5 | Bandt, C. & Pompe, B. (2002). Permutation Entropy: A Natural Complexity Measure for Time Series. *Physical Review Letters* 88(17), 174102. doi:10.1103/PhysRevLett.88.174102 | V (this audit) | A complexity measure from the order patterns of neighbouring values; robust and fast (abstract) | That low entropy predicts price direction or TP-first outcomes |
| C6 | Page, E. S. (1954). Continuous Inspection Schemes. *Biometrika* 41(1–2), 100–115. doi:10.1093/biomet/41.1-2.100 | V (this audit) | The CUSUM scheme for detecting a shift in a process mean; average run length | That a detected shift in gold returns persists long enough to trade |
| C7 | Roll, R. (1984). A Simple Implicit Measure of the Effective Bid-Ask Spread in an Efficient Market. *Journal of Finance* 39(4), 1127–1139. doi:10.2307/2327617 | V (this audit) | The effective spread from the negative first-order serial covariance of **transaction**-price changes | It cannot be applied to the project's Twelve Data **mid** prices, which have no bid-ask bounce. It cannot replace broker spread data |
| C8 | Almgren, R. & Chriss, N. (2001; working paper 2000). Optimal Execution of Portfolio Transactions. *Journal of Risk* 3(2), 5–39. doi:10.21314/JOR.2001.041 | V (this audit; the journal year is 2001) | Optimal liquidation that trades volatility risk against temporary and permanent impact | Relevance at 0.46 lot: impact is negligible there; spread and slippage dominate |

### 1.2 Already cited by the project (R1–R26, statuses as recorded in `research/01`)

| R | Short reference | Recorded status | Use in the project |
|---|---|---|---|
| R1 / R2 | Fama (1970); Lo (2004), the adaptive markets hypothesis | V-venue | the null hypothesis of every study |
| R3 / R4 / R5 | Moskowitz, Ooi & Pedersen (2012); Kim, Tse & Wald (2016); Hurst, Ooi & Pedersen (2017) | V / V / V-venue | trend persistence at **1–12 month** horizons; B1 |
| R6 / R7 | Sullivan, Timmermann & White (1999); White (2000) Reality Check | V | multiple-rule testing; `harness.py` Reality Check |
| R8 / R9 / R10 | Bailey et al. (2017) PBO; Bailey & López de Prado (2014) Deflated Sharpe; Bailey et al. (2014) minimum backtest length | V | `harness.py` CPCV / PBO / DSR |
| R11 / R12 | Harvey, Liu & Zhu (2016); Benjamini & Hochberg (1995) | V / V-venue | the multiplicity thresholds |
| R13 / R14 / R19 | Bollerslev (1986) GARCH; Andersen & Bollerslev (1997) intraday periodicity; Moreira & Muir (2017) volatility management | V | volatility features; the sizing idea |
| R15 / R16 | Hamilton (1989) Markov switching; Adams & MacKay (2007) Bayesian online change-point detection | V-venue / V | regime and change-point candidates (B35 T3 / T4) |
| R17 / R18 / R25 | Gneiting & Raftery (2007) proper scoring rules; Niculescu-Mizil & Caruana (2005) calibration; Brier (1950) | V / V / V-venue | the Brier score and calibration in B22, B34 and B35 |
| R20 | Cont, Kukanov & Stoikov (2014) order-flow imbalance | V | order-book data, which the project does not have (B5 used trades) |
| R21 / R22 / R26 | Baur & Lucey (2010); Erb & Harvey (2013); Shiller (2000) | V / V / book | gold's macro links: weak and unstable at short horizons |
| R23 | López de Prado (2018), *Advances in Financial Machine Learning* | book | triple-barrier labels, purged / embargoed CV |
| R24 | Koenker & Bassett (1978) | **not verified** | not used |

### 1.3 Used but NOT VERIFIED in this audit (cited from memory; not to be relied on until checked)

- Rabiner (1989), the hidden Markov model tutorial, *Proc. IEEE*: cited in `b35.py` for the Baum–Welch scaling.
- Holm (1979), the sequentially rejective multiple test, *Scandinavian Journal of Statistics*.
- Wilson (1927), the score interval, *JASA*.
- J.P. Morgan / Reuters (1996), *RiskMetrics Technical Document* (EWMA λ = 0.94).
- Feller, *An Introduction to Probability Theory and Its Applications*, Vol. 1 (gambler's ruin).

The methods are standard and B35's tests check their arithmetic on synthetic data. Their bibliographic details have not been confirmed here.

## 2. Literature-to-implementation matrix

| Reference | Mathematical principle | Quantum component | Actual implementation | Test evidence | Verdict |
|---|---|---|---|---|---|
| R7 White; C1 Hansen | data-snooping-robust comparison of many rules against a benchmark | `quantum/research/harness.py` | **Reality Check implemented; SPA not implemented.** Studies correct per study (Holm), not across the programme | `test_research_harness` | **Partly followed.** No programme-level RC or SPA over all ~4,450 trial records exists (GA-02). |
| R8 PBO; R9 DSR | probability of backtest overfitting (CSCV); Sharpe deflated for trials | `harness.py` | implemented; used in Phase B. Not computed across the programme | harness tests | **Partly followed** (as above) |
| R12 BH; Holm | false discovery rate / family-wise error control | `b32.holm` (B32–B35); BH in some studies | Holm inside each study | `test_research_b35::…holm_by_hand` | **Followed within studies** |
| R23 triple barrier; purged / embargoed CV | label each entry by the first of TP, SL or time; purge overlapping labels at the train / test boundary | `b32.race` (TP / SL / 24 h); `harness` purged walk-forward | the race is a triple-barrier label. **B35 used a chronological split without an embargo:** the ≤ 48 rows in the 24 h before 2023-01-24 have outcomes in validation (≤ 0.15% of development rows) | B35 tests | **Followed, with one small omission (no embargo in B35), stated** |
| R15 Hamilton | Markov regime switching | B35 T3 | a two-state Gaussian HMM on hourly log returns (Baum–Welch, forward filter). Not Hamilton's switching autoregression | `test_hmm_separates_two_variances_and_the_filter_is_causal` | **Same model class, simpler specification.** Out-of-sample edge: none |
| R16 Adams & MacKay; C6 Page | change-point detection | B35 T4 | Page's two-sided CUSUM (k 0.5, h 5) on standardised returns. BOCPD not implemented | `test_cusum_finds_a_shift_and_resets` (catches a no-reset mutant) | **Follows Page.** No edge |
| C5 Bandt & Pompe | permutation entropy | B35 T5 | order 3, delay 1, window 48, normalised by log 6 | `test_permutation_entropy_bounds` | **Follows the definition.** No edge |
| C4 Fine & Gray | competing risks (subdistribution hazard) | B35 T2 | **Two cause-specific logistic models at a fixed 24 h horizon,** not a Fine–Gray hazard regression; p = pW / (pW + pL) | B35 run | **Does not follow Fine–Gray** (a simpler fixed-horizon competing-risk classifier, stated in the registration). No edge |
| R13 Bollerslev; RiskMetrics | volatility clustering | B35 T6; engine ATR / regime | EWMA λ 0.94 (not GARCH) | B35 run | **Simplified (EWMA).** No edge. Volatility does not change the TP-first rate (55.9 / 56.2 / 56.3% by tercile), as a martingale predicts |
| R17 / R25 / R18 | proper scoring and calibration | B22, B34, B35 | Brier skill against the base rate; logistic recalibration; Platt / isotonic in B34 | B34, B35 | **Followed** |
| C2 LMW; C3 BLL | technical patterns and rules carry information (stocks) | B34 A–N; B1; B2–B4; W-series | rule-based detectors with matched random baselines and costs | B34 (74 units), B1 (100 trials) | Tested on gold 5m–4h: **no edge after costs** |
| R3–R5 time-series momentum | trend persistence over 1–12 months | B1; B34 K; B35 T10 | intraday trend continuation | B34 K 30m / 1h lift [+1.5, +6.5] / [+0.8, +6.9], net R ≈ 0; B35 T10 net R −0.048 | The literature's horizon is months, not hours. A small intraday effect is seen, too small to pay costs |
| C7 Roll | effective spread from transaction prices | not implemented | — | — | **Not applicable** to mid-price data; broker spread data is needed (Report E) |
| C8 Almgren–Chriss | execution cost of large orders | not implemented | — | — | **Not relevant** at the operator's size |
| Gambler's ruin (NOT VERIFIED citation) | in a driftless walk, P(+T before −S) = S / (S + T) | BASE-RATES; B35 descriptive | — | B35: measured within 0.3 points of S / (S + T) in all nine geometries | **The data match the no-edge model** (Report D) |

## 3. Verification sources (searched 2026-12-07)

- **C1 Hansen:** [scilit](https://scilit.com/publications/3acb201045eb64ffec5aeeb2043454cc); [typeset](https://typeset.io/pdf/a-test-for-superior-predictive-ability-1fbgz05jht.pdf).
- **C2 Lo, Mamaysky & Wang:** [RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:55:y:2000:i:4:p:1705-1765); [NBER w7613](https://www.nber.org/papers/w7613); [MIT](https://web.mit.edu/Alo/www/Papers/techanal.html).
- **C3 Brock, Lakonishok & LeBaron:** [RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:47:y:1992:i:5:p:1731-64); [IDEAS](https://ideas.repec.org/a/bla/jfinan/v47y1992i5p1731-64.html).
- **C4 Fine & Gray:** [SAS PHREG documentation](https://support.sas.com/documentation/cdl/en/statug/66859/HTML/default/statug_phreg_details17.htm); [PMC review](https://pmc.ncbi.nlm.nih.gov/articles/PMC4809648).
- **C5 Bandt & Pompe:** [scilit](https://scilit.com/publications/2e4ed135c58fe6db4c29e06f698ba86f); [Santa Fe copy](https://wiki.santafe.edu/images/b/b8/2002_Bandt_PRE.pdf).
- **C6 Page:** [scilit](https://scilit.com/publications/d0055158852ec43caf186df91923e688); [Wikipedia, CUSUM](https://en.wikipedia.com/wiki/CUSUM).
- **C7 Roll:** [RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:39:y:1984:i:4:p:1127-39); [Caltech](https://resolver.caltech.edu/CaltechAUTHORS:20190501-103050384).
- **C8 Almgren & Chriss:** [Journal of Risk](https://www.risk.net/journal-risk/2161150/optimal-execution-portfolio-transactions); [RePEc](https://econpapers.repec.org/RePEc:rsk:journ4:2161150).
