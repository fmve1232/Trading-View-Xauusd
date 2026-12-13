# Report G — Research roadmap, acceptance criteria and the entry framework (forensic audit, 2026-12-07)

## 1. Acceptance criteria (mandate §13)

These criteria are proposed here for the operator's approval. Once approved, they must be registered before any data they are applied to exists.

A strategy may be called **LIVE-TRADING RESEARCH GATE PASSED** only if **all** of the following hold. Anything less is **RESEARCH ONLY** or **REJECTED**.

| # | Criterion | Why this threshold |
|---|---|---|
| 1 | Registered with a unique ID **before** its forward data exists; rule, geometry, costs and decision points fixed; server-side push time as the evidence of order | the history 2020 → 2026-12-02 is contaminated (Report D §3) |
| 2 | **Forward-only sample** of at least the size its own power calculation requires. For a +3-point lift over a 57% base: about 950 decided trades (one-sided α 0.05, power 0.8) | smaller samples cannot separate a few points from chance |
| 3 | **Net expectancy after verified costs:** day-clustered 95% lower bound > 0 R, with costs free of ASSUMED fields (Report E) | the mandate's first test is profit after realistic costs |
| 4 | **Beats matched random entries** (same session, direction, volatility; identical execution and cost): lift lower bound > 0, and still significant after the programme-level correction (Reality Check / SPA over all registered trials) | ~4,450 trials have been run; a local p-value is not enough |
| 5 | **Stable:** positive point estimate in each session and each volatility tercile with ≥ 100 trades; no calendar month contributes more than 40% of the total profit | an edge concentrated in one regime is luck until shown otherwise |
| 6 | **Calibrated, if a probability is shown:** forward calibration slope interval contains 1, intercept interval contains 0, and Brier skill lower bound > 0 | the mandate's "no unsupported probability" |
| 7 | **Tail risk:** the 99th-percentile loss and the 95th percentile of day-block Monte Carlo drawdown within the operator's and the firm's limits. Losses beyond 1 R from gaps reported, never averaged away | the $650 stop is not a cap (gap losses up to $6,061 recorded) |
| 8 | **Independent forward confirmation:** the result holds on a second, later forward period of at least half the first's size, with no change to the rule in between | one period can be luck |

Passing software tests counts for none of these.

## 2. The entry framework (mandate §12)

**The research does not support a selective entry framework today.** No component has passed criteria 2–4, so none can feed one. The framework can still be specified, so that a future supported strategy has a defined output.

**Every plan would carry:**
- direction;
- entry price or zone;
- stop-loss;
- TP1 +$10, TP2 +$15, TP3 +$20;
- the calibrated TP-first probability **only** if criterion 6 is met, else the label "INSUFFICIENT EVIDENCE";
- its confidence interval;
- expected net R after verified costs;
- the spread and commission used, with their status;
- setup type and invalidation conditions;
- data timestamp;
- reasons for the entry, or for "NO TRADE".

**Under today's evidence the framework's output is always "NO TRADE — INSUFFICIENT EVIDENCE".** The measured base rates already on the confirm alerts are frequencies of the geometry, not of any setup. They say so and must keep saying so.

## 3. Ranked research opportunities

| Rank | Opportunity | Hypothesis | Data needed | Test design | Accept if |
|---|---|---|---|---|---|
| 1 | **Let one engine version run** | a forward record long enough to decide is possible only if the freeze key stops changing | none new | no engine amendment except defect fixes whose replay shows no signal change; current key `744b…` since 3 Dec | registered looks are reached (B15e 30, H4 per §4 / §5 of the preregistration) |
| 2 | **Broker cost truth** | the real spread / slippage distribution makes every net figure exact | Report E §3: two weeks of MT5 tick / M1 data with spread, the Journal and History report, the account's company and server | register a cost amendment; re-cost the committed trade files with the existing formulas | the cost file has no ASSUMED field |
| 3 | **Programme-level multiple-testing ledger and immutable inputs** (GA-02, GA-15) | the true number of trials is about 4,450; no future "discovery" is credible without it | all branches' trial logs; a private, hashed copy of each study's input | append the union to the production log; compute Reality Check / SPA / PBO across all logged units | the ledger count equals the union; every result reproduces from its hashed input |
| 4 | **Trend continuation, forward only** (B34 K on 30m / 1h; B35 T10) | the TP-first rate is 3–4 points above matched random. This is the only effect seen in two studies, but it pays no costs (net R ≈ 0) | live 30m / 1h bars after registration | shadow recorder (records only, no alerts, outside the freeze key), registered before code. Decide at about 950 decided trades: about 17 months at K_30m's rate of about 55 a month | criteria 2–5. **Expected outcome: fail on criterion 3 unless costs fall**, so the value of this test is mainly to confirm or refute the lift |
| 5 | **Broker-price replay** | level touches and races on broker bid / ask differ from the feed | MT5 M1 export (the importer exists on `research-phase-d`) | repeat B35's geometry table on broker prices | difference reported; any rule re-scored |
| 6 | Tick and order-flow data (B5c, Dukascopy) | the only data class not yet tested at the spot level | Dukascopy ticks (the operator's laptop) | registered study as B5c | as §1. Low prior: COMEX trades gave AUC 0.50 (B5) |
| — | **Not recommended:** more indicators, more machine learning or more parameter searches on 2020–2026 history | every period is already read; ~4,450 trials; each new look raises the false-discovery risk and cannot be validated except forward | — | — | — |

## 4. Research protocol (mandate §8)

1. **Development** 2020-01-24 → 2023-01-24: open for design.
2. **Validation and holdout** 2023-01-24 → 2026-12-02 22:00: **read**. Any further use is labelled "previously read" and cannot decide anything.
3. **The only decisive data is forward:** after each registration's push time.
4. **Every experiment** gets a unique ID, an immutable registration pushed before its code, one run, one trial-log line per tested unit, and a hashed input.
5. **No parameter is tuned on forward results.** A change restarts the test under a new ID.
