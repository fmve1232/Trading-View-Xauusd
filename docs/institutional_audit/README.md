# Institutional system audit, entry accuracy research and open-source skills evaluation (2 Dec 2026)

This is the operator's mandate "QUANTUM XAUUSD — INSTITUTIONAL SYSTEM AUDIT, ENTRY ACCURACY RESEARCH & OPEN-SOURCE TRADING SKILLS EVALUATION".

It is a read-only phase:
- no production code, configuration, alert, Pine reference, forward test or ledger was changed;
- no pull request was opened;
- every result was executed. Where something could not be executed, it says **NOT RUN** or **NOT VERIFIED**.

## Reports

| Report | File |
|---|---|
| A — Production integrity | [REPORT_A_PRODUCTION_INTEGRITY.md](REPORT_A_PRODUCTION_INTEGRITY.md) |
| B — Entry accuracy | [REPORT_B_ENTRY_ACCURACY.md](REPORT_B_ENTRY_ACCURACY.md) |
| C — TP-first statistics | [REPORT_C_TP_FIRST_STATISTICS.md](REPORT_C_TP_FIRST_STATISTICS.md) |
| D — GitHub skills audit | [REPORT_D_GITHUB_SKILLS.md](REPORT_D_GITHUB_SKILLS.md) |
| E — Missing capabilities and gap register | [REPORT_E_MISSING_CAPABILITIES.md](REPORT_E_MISSING_CAPABILITIES.md) |
| F — Roadmap with validation gates | [REPORT_F_ROADMAP.md](REPORT_F_ROADMAP.md) |
| G — Readiness | [REPORT_G_READINESS.md](REPORT_G_READINESS.md) |

The research study behind B, C and D is B34:
- registration `research/registrations/B34.json`;
- code `quantum/research/b34.py`, tests `tests/test_research_b34.py`;
- record `research/results/b34_2026-12-02.json`;
- results `research/B34_RESULTS.md`, tables `research/B34_TABLES.md`.

## Inputs read

| Record | Reference |
|---|---|
| Production branch `claude/audit-prompt-real-artefacts-nekqv6` | `178a22a1` |
| `market-data` (the live store) | `638e38c7`, 2026-12-02 22:04 UTC |
| `forward-ledger` | `095cc657`, 2026-12-02 22:04 UTC |
| `research-data` | `daae39c7` (Twelve Data XAU/USD 5m, 2020-03 → 2026-11-18) |
| External repositories (read only, not executed) | `Jakeschincariol/day-trader-skill` `3d0f4ef`; `tradermonty/claude-trading-skills` `9d83e78`; `agiprolabs/claude-trading-skills` `981e1d7` |

## Reproduce

Commands are run from the repository root. `<store>`, `<ledger>` and `<research-data>` are checkouts of the branches above.

```sh
# A: integrity
python3 audit/tools/protected_check.py --store <store>
sha256sum -c audit/MANIFEST.sha256
python -m pytest -q tests                      # 1,375 passed, 2 skipped (research: hmmlearn / sklearn)
for f in tests/*.test.mjs; do node --test "$f"; done

# Data feeds and macro staleness
python3 docs/institutional_audit/tools/feed_audit.py <store> "2026-12-02 22:04:06" feeds.json
python3 docs/institutional_audit/tools/macro_age.py <store>

# Alerts and the forward records
python3 audit/tools/delivery_status.py <ledger>/notifications
python3 audit/tools/ledger_check.py <ledger>
python3 audit/tools/forward_stats.py --archive <ledger> 1f88aad357497da4
python3 docs/institutional_audit/tools/alert_latency.py <ledger>/notifications <store>
python3 docs/institutional_audit/tools/engine_forward_race.py <ledger> <store>
python3 docs/institutional_audit/tools/c1_forward_race.py <ledger> <store>
python3 docs/institutional_audit/tools/forward_streams.py <ledger>

# B34 (scikit-learn 1.6.1 in a separate environment; never a production dependency)
python -m quantum.research.b34 --rd <research-data> --store <store> --engine <engine payloads> \
       --out research/results/b34_<date>.json
python3 research/tools/b34_tables.py research/results/b34_2026-12-02.json
```

**Engine payloads:** `--engine` takes the five site payloads (`5m.json` … `4h.json`) built from a copy of the same store by the production commit, with network access disabled and no alert topic set: `python3 docs/institutional_audit/tools/offline_pipeline.py --store <store copy> --out <dir> --tfs 15m,30m,1h,4h,5m`.

The outputs of these commands on 2 Dec are in [evidence/](evidence/).

## The answer in one paragraph

**Production is what was approved and it is healthy:**
- code `178a22a1`, freeze key `0302…:478383…`, tests green, spot data complete;
- the key the mandate names, `1f88…`, ended on 30 Nov and needs the operator's confirmation.

**The objective is not met by anything tested:**
- At +$10 before the $13 stop, every entry rule, combination, timeframe, filter, model and the Time Machine method hits the target first at the geometric 56.5%, within about a point of matched random entries.
- Out-of-sample that is 84,537 trades at 56.8% against 56.2%. The engine's live record is 60.0% on 35 trades; C1's is 51.2% on 121.
- After modelled costs the expectation is negative: about −$44 per $650-risk trade.
- Alerts arrive a median 6.6 minutes after the decision, after a median $3.69 of the move.
- Gaps can break the $650 cap.

**Therefore NO TRADE — INSUFFICIENT EVIDENCE**, with the probability stated as UNVERIFIED. The gated roadmap (Report F) starts with operator decisions, execution integrity and cost truth, not with more indicators.
