# Handover: XAUUSD alert project (state on 2026-12-12)

Read this first. It points to everything built and measured so far, so the work can continue anywhere.

## 1. The goal and the operator's rules

The full text of the target and the operator's rules is in `CLAUDE.md`.

**The target.** Phone alerts for XAUUSD entries. From the alert, price should move at least $10 in the alert's direction before the stop, preferably $15–$20. The maximum planned loss is $650 per trade, including costs. Execution is manual on MT5, in a FundedNext Stellar 2-Step account.

**Operator rules that stay in force:**
- no stop or target moved to improve a hit rate;
- no artificial signals to raise the frequency;
- nothing is called accurate or validated without evidence.
- Standing decision (2026-12-08): **NO VALIDATED EDGE = NO TRADE.**

**On "90% accuracy".** With no directional skill, a stop S and a target T give a hit rate of about S / (S + T), minus costs.
- At T = $15, 90% needs S ≈ $135.
- At $650 maximum loss, that position wins about $72 and loses about $650, so it breaks even at exactly 90% before costs and loses money after them.
- A real 90% at S ≈ T would need near-certain foresight of the next $15 move. Nothing below has shown any.

## 2. Where everything is

Repository: `github.com/fmve1232/Trading-View-Xauusd` (public).

| Branch | What it holds |
|---|---|
| `claude/audit-prompt-real-artefacts-nekqv6` (default) | **Production.** The Python website at https://fmve1232.github.io/Trading-View-Xauusd/, its engine (`quantum/`), the site (`site/`), and the phone alerts and workflows (`.github/workflows/quantum-site.yml`, `fastlane/`, `relay/`). The engine is frozen by a freeze key; see `audit/PREREGISTRATION.md`. |
| `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-qpee` | **Latest research.** Everything in production, plus QPEE Phase 1–2, the QPEE-SW1 sweep study, the final directive package, the QPEE-NR1 and QPEE-LB1 studies and this file. The zip that came with this file is a snapshot of this branch. |

Key documents:

| File | Content |
|---|---|
| `research/STRATEGY_CATALOGUE.md` | Every strategy family tested (B1–B37), with method, data, result and verdict |
| `research/trials.jsonl` | Append-only log of every trial run (2,148 lines) |
| `research/REJECTIONS.md` | Methods closed permanently (Method E) |
| `docs/DECISION_LOG.md` | Every operator decision, with evidence |
| `docs/qpee/PHASE1_AUDIT_AND_DESIGN.md` | Forensic audit of the system and data |
| `docs/qpee/STUDY_A_RESULTS.md`, `STUDY_B_RESULTS.md` | Cost / geometry map and the four-part performance breakdown |
| `docs/qpee/SWEEP_STUDY_RESULTS.md` (+ `_TABLES.md`, `_IMPLEMENTATION.md`) | The liquidity-sweep study on 2010–2019 ticks |
| `docs/qpee/PROPOSAL_B8C_PAYROLLS.md` | The one open lead (not run) |
| `docs/final_research/` | The final directive package (10 documents, 12 Dec 2026): every factor's evidence, the blockers, decision NO VALIDATED EDGE |
| `docs/multibot/` | B36 multi-bot study and B37 Method E investigation |
| `audit/` | Audit tools, the frozen forward-test registration, findings F-A01 … F-A38 |

## 3. What was measured

All results below are on data each method had not been tuned on, against matched random entries at the same moments, with realistic costs.

| Family | Studies | Result |
|---|---|---|
| Momentum, breakouts, mean reversion, sessions | B1, B4, B13 | No edge |
| SMC: order blocks, FVG, BOS / CHoCH, liquidity sweeps | B2, B3, B9, B16–B21, QPEE-SW1 | No edge. QPEE-SW1, on 2010–2019 ticks never read before: every sweep entry within ~3 points of random; validation FAIL for all 8 candidates. |
| COMEX order flow (74.5M trades) | B5 | Model AUC 0.50 |
| Multi-timeframe agreement | B6 | Worse than random |
| Macro: dollar, yields, VIX, oil, COT | B7 | No edge |
| US news: CPI, payrolls, FOMC | B8 | No edge. One untested lead: fade payrolls after 30 min, 65.7% of 35, not significant. |
| Calibrated ML: 55 features, 7 model types | B22, B23, B34 | No out-of-sample skill |
| The website engine's own signals | B10, B13, B15 | About random |
| Entry timing, limit / stop entries, confirmation | B25, B32, B37, QPEE-B | Gains come only from skipping trades, never from better prices |
| No-retest entries, pullback bands 10–78.6%, current-day high / low | QPEE-NR1 | No edge. Broken levels are retested more often than a random line; all 26 candidates FAIL in validation (2016–2017). Previous-week-high breakouts are the one PROMISING BUT UNVALIDATED subgroup (about 14 a year). |
| Sweeps and breakouts of PDH/PDL, PWH/PWL, PMH/PML and 1-hour swings, with H2's confirmation bar and trend rule | QPEE-LB1 | No edge on the never-read 2018–2019 (22 FAIL, 3 INSUFFICIENT). Day / week / month breakouts did worse than random there. No unread HistData year remains. |
| Multi-bot ensemble | B36 | No bot with predictive value |

Cost finding (QPEE-A / B):
- Random entries break even before cost.
- After FundedNext costs they lose 0.07–0.14 R per trade.
- Spread plus swap is about $1.0–1.9 per oz per round trip.

## 4. Data: sources and what was learned

| Source | Use | Notes |
|---|---|---|
| Twelve Data | Production bars, 2020-01 onward | `market-data` branch; the site's own store |
| HistData.com XAUUSD ticks | 2010–2019 research | Free, one zip per month. **Time stamps are New York local time with daylight saving, NOT the "EST without DST" its FAQ states.** Proven by US 08:30 releases landing at 12:30 UTC in summer (`research/results/qpee_sw1_tzcheck.json`). Loader: `quantum/research/qpee_sw1_histdata.py --clock new_york`. Spread is constant per file; no volume. |
| Dukascopy ticks | Not used | Throttles cloud servers to roughly 26–150 files per hour. The bulk S3 route is paid. |
| Yahoo GC=F daily | Independent price check | Request daily bars by date (period1 / period2). `range=max` returns coarser bars. |
| OANDA | Not available | Not available to the operator (Pakistan); no token is set. |

**Raw tick data is not in the repository or this package.** The sources' terms restrict redistribution. To rebuild it on GitHub Actions in about 35 minutes:
1. Set `research/qpee_sw1_stage.json` to stage `study`.
2. Push to the research branch.
3. The workflow `.github/workflows/qpee-sw1.yml` downloads, checks, and runs the study.

Only summary files are committed.

## 5. Running things

```sh
pip install -r requirements.txt
python -m pytest -q tests                      # full suite (about 1,500 tests)
python audit/tools/protected_check.py          # freeze key and frozen-file hashes
python -m quantum.research.qpee_sw1 --help     # the sweep study (needs a tick cache outside the repo)
```

The live forward tests run inside the website's pipeline (`quantum-site` workflow, every 15 minutes):
- the frozen §7 arms;
- B15-ENGINE-FWD;
- B9-GRAB-FWD.

The bar store is on the `market-data` branch and the forward ledgers on the `forward-ledger` branch.

## 6. Open items

- **Research phase closed (12 Dec, operator approval):** decision NO VALIDATED EDGE = NO TRADE. New work needs a new written proposal.
- **Final action plan (12 Dec):** `docs/final_research/FINAL_RESEARCH_DECISION.md` §6 lists what is complete, what is blocked on data, and what needs approval. The broker review is in `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md`.

- **B8-C proposal:** confirm or close the payrolls lead on about 118 unseen releases from 2010–2019. It is written, not run, and the data is ready.
- **Live forward tests:** keep accumulating; none has shown an edge yet.
- **Execution data:** the operator's real MT5 fills and spreads (`docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`) were never supplied. Real slippage and news-time spreads are still modelled, not measured.
- **Never share** account credentials, investor passwords, login IDs or unredacted statements. The repository is public.
