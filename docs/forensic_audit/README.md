# XAUUSD Quantum — master independent forensic audit (2026-12-07)

**Verdict: NOT READY — NO DEMONSTRATED EDGE** (Report H).

At +$10 before a $13 stop, gold reached the target first on **56.2%** of 77,625 hourly entries (2020-04 → 2026-12-07). A driftless price gives 56.5%. Break-even after costs is 62.8%:
- **No rule, filter, model or technique** tested in this programme selects entries better than matched random entries by enough to pay costs.
- **The live records** are negative (H4) or too small (everything else).
- **90% is not supported by any evidence.**

| Report | Content |
|---|---|
| [A — Project reconstruction](REPORT_A_PROJECT_RECONSTRUCTION.md) | chronology from 7 Sep (a Pine-script audit) to web.11; intended vs built; abandoned and retained; contradicted conclusions; look-ahead and leakage; what is production-ready |
| [B — Strategy and indicator audit](REPORT_B_STRATEGY_AUDIT.md) | every implemented strategy in the mandate's categories A–H, with its evidence and decision |
| [C — Literature](REPORT_C_LITERATURE.md) | the project's 26 sources (as recorded), 8 added and verified here, 5 NOT VERIFIED; the literature-to-implementation matrix |
| [D — Statistics](REPORT_D_STATISTICS.md) | the audit pack reproduced (H4 404 / −0.138 R and 37 / −0.308 R exact); the mandate's §6 questions answered; baselines; multiple testing; holdout contamination |
| [E — Broker and execution](REPORT_E_BROKER_EXECUTION.md) | verified vs measured vs assumed costs; the FundingPips / commission discrepancy; the evidence still required |
| [F — Technical](REPORT_F_TECHNICAL.md) | parity, look-ahead, timestamps, durability, delivery, silent failures; production risks |
| [G — Roadmap](REPORT_G_ROADMAP.md) | acceptance criteria (§13), the entry framework (§12), ranked opportunities, the research protocol |
| [H — Verdict](REPORT_H_VERDICT.md) | the verdict and the evidence for it |

## What was done (phases 1–6)

1. **Inventory.** A full fetch of the history: 89 branches, 1,086 commits, 167 pull requests, 50 registrations and every trial log (`evidence/`).
2. **History.** Reconstructed from the pull requests, amendments, changelog and registrations (Report A).
3. **Reproduction.** The audit pack's figures were recomputed from raw records with new code (`tools/h4_repro.py`; `evidence/audit_pack_reproduction.txt`).
4. **Broker costs.** Compared with the operator's MT5 evidence (Report E).
5. **New research: B35.** It was registered (`research/registrations/B35.json`, commit `36b98713`) before any code (`70bbf332`), then run once (`4fbe146e`). Results are in `research/B35_RESULTS.md`, `research/results/b35_2026-12-07.json` and 12 trial-log lines.
6. **Reports A–H.**

## What was not changed

- Production code, the freeze key `744b1af2106fd6b4:fd1bc3030895d77e`, the Pine files and every ledger are untouched.
- Everything here is on the research branch `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-forensic-audit`.
- No history was rewritten.

## Reproduce

```sh
git fetch origin research-data market-data forward-ledger
mkdir rd st && git archive origin/research-data | tar -x -C rd && git archive origin/market-data | tar -x -C st
python -m pytest -q tests/test_research_b35.py
python -m quantum.research.b35 --rd rd --store st --out b35.json      # fresh rows and data hash grow with the store
git show origin/forward-ledger:holdout/archive/5m_h4.json > 5m.json; git show origin/forward-ledger:holdout/archive/1h_h4.json > 1h.json
python docs/forensic_audit/tools/h4_repro.py 5m.json 1h.json
python docs/forensic_audit/tools/b34_matrix.py
```

## Required from the operator (DATA REQUIRED)

- **The account's company and server name.** The MT5 commission terms do not match FundingPips' published schedule (Report E §2).
- **Two weeks of MT5 tick or M1 data with the spread column, plus the Journal and History report.** These fix spread, slippage, latency and rejections (Report E §3).
- **The firm's risk rules for the account type:** daily loss, maximum drawdown, news and weekend restrictions (Report G criterion 7).
- **Approval of the acceptance criteria** (Report G §1) before any new forward test is registered.
