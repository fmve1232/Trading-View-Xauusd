# Project decision log

Operator decisions that govern the project, newest first. Each entry gives the decision, its evidence and what it
forbids. An entry is changed only by a later operator decision, which is added as a new entry; old entries stay.

## Standing operating decision

**NO VALIDATED EDGE = NO TRADE.**
- No method has demonstrated positive net expectancy after real execution costs on independent data.
- Until one does, the operating decision is **NO TRADE**.
- The objective is unchanged: evidence-based, positive net expectancy after real execution costs.

**In force:**
- **Production frozen.** The engine stays as at **8dd8f592** (freeze key `744b1af2106fd6b4:fd1bc3030895d77e`). The only production changes since are display only, approved by the operator on 9 Dec: the dashboard design (PR #167, merge **f0694f08**), the right panel beside the chart (PR #168, merge **90ffb9af**) and the TradingView chart markers, GC1! with the daily-close change, the web layout on phones and the brief / sentiment in the panel (PR #169, merge **d0a03e82**) the retry of a failed macro-panel / news load (PR #170, merge **d9a8f49e**) and the web view on every device, including a phone in Chrome "Desktop site" mode (PR #171, merge **fd3ef67a**); the freeze key is unchanged. There is no other production change, no other deployment, no alert change and no automated MT5 execution; all execution stays manual.
- **Proposal first.** No new strategy, bot, parameter search or forward recorder starts without a written research proposal approved by the operator.
- **Honest reporting.** Reduced trading frequency is never reported as improved entry accuracy or profitability.
- **Three columns.** Registered acceptance, statistical significance and economic significance (net R after costs) are reported separately.
- **Current work.** The work in progress is limited to the evidence gaps in `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`:
  - the broker and account type;
  - the XAUUSD specification and actual spread / commission;
  - private MT5 execution history and bid / ask or M1 data;
  - observed costs separated from assumptions;
  - which gaps can realistically be resolved.

## Entries

| Date | Decision (operator) | Evidence | Forbids / requires |
|---|---|---|---|
| 2026-12-09 | **Retry of a failed macro-panel / news load: approved and merged** (operator: "Yes approved"). The page fetches macro_panel.json and events.json again every 20 s while either is missing. Display only. | PR #170; the operator's phone at 12:01 UTC showed an empty panel although every build had published both files | no other production change without approval; NO TRADE unchanged |
| 2026-12-09 | **Web view on every device: approved and merged** (operator: "Yes approved"). `<html class="web-view">` lays the page out 1600 px wide whatever width the browser reports, and every width @media rule acts as at 1600 px (`audit/tools/webview_css.py`, `--check` in `tests/test_site_webview.py`). Display only. A PC window narrower than 1600 px now scrolls sideways. | PR #171, merge fd3ef67a; the operator's phone (Chrome "Desktop site", about 980 px) still showed the narrow layout after #169; in Chromium all 3,728 elements match the 1600 px layout at 980 px and 412 px | no other production change without approval; NO TRADE unchanged |
| 2026-12-09 | **TradingView chart markers, GC1! and daily-close change, web layout on phones, brief and sentiment in the right panel: approved and merged** (operator: "Yes approved"). BOS / CHoCH / MSS labels from the engine's per-bar label states (display-only copy, equal to the engine on every bar); pivot-sweep crosses; the lower gauge card removed (moved into the panel). Display only. | PR #169; full suite 1,440 passed | no other production change without approval; NO TRADE unchanged |
| 2026-12-09 | **Right panel beside the chart, as TradingView's: approved and merged** (operator: "Yes approved"). Watchlist (XAUUSD, JPYUSD, EURUSD, US10Y, DXY, NAS100), gold details (price, session, COMEX volume vs 30 sessions, latest headline), performance 1W–1Y, the gold sentiment gauge. Display only; the macro panel step reads the store read-only. | PR #168; full suite 1,424 passed | no other production change without approval; NO TRADE unchanged |
| 2026-12-09 | **Website dashboard drawn as the TradingView table: approved and merged** (operator: "Yes, open the PR and merge it"). Display only: no value, signal, rule, alert, engine file or freeze-key change. Production moves from 8dd8f592 to f0694f08 for the site's display; the engine and freeze key stay as at 8dd8f592. | PR #167; `docs/audit/TV_VS_WEBSITE_2026-12-09.md` (why the macro and micro cells differed: different bar, silver 76 % of the macro weight, stale overnight S&P on TradingView, feeds, history length, H2 = website H3); full suite 1,417 passed | no other production change without approval; the standing NO TRADE decision is unchanged |
| 2026-12-09 | **Evidence audit and MetaApi pre-execution review approved; MetaApi execution NOT approved.** No MetaApi request until official evidence confirms the account-listing request is entirely free; then evidence is presented and approval asked again. **Zero expenditure is mandatory.** Remaining research and planning continue on existing repository data only. Verified findings, hypotheses, limitations and pending experiments are kept separate. No performance level (90% or any other) is claimed without significant, independently reproducible out-of-sample evidence. | `docs/master_research/01_EVIDENCE_AUDIT_AND_METAAPI_PRECHECK.md` (MetaApi cost NOT CONFIRMED) | no subscriptions, paid services, account connections or charges; no execution without explicit approval |
| 2026-12-08 | **Execution data before any new research.** Order: the exact broker and account specification, the server's UTC offset, spreads by session, real slippage from executed trades, commission against deal history, observed costs separated from modelled ones. **The objective is not more signals but whether a statistically defensible, independently validated, profitable edge exists after real execution costs.** | B36 / B37; the cost inputs in `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §2 (8 spread readings, ASSUMED entry slippage) | no new strategy development, parameter optimisation, bot development or forward testing until the execution dataset has been reviewed and a new research proposal approved; **never send** credentials, investor passwords, login IDs or unredacted statements, only the data the execution analysis needs |
| 2026-12-08 | **Method E closed as REJECTED.** No forward shadow recorder, no parameter optimisation; reopened only by a new registered study on genuinely new, independent evidence. **Operating decision: NO VALIDATED EDGE = NO TRADE.** B36 / B37 reports, registrations, code, results and audit trails preserved unchanged. Next work limited to the evidence gaps. | B37 (`docs/multibot/b37/REPORT.md`): E's gain over market entry is abstention (102% / 107%), not better prices or selection; −0.174 / −0.133 R a trade, −0.06 R even gross; below NO TRADE. `research/REJECTIONS.md` | no strategy, bot, parameter search or forward recorder without a written proposal and approval; production frozen at 8dd8f592 |
| 2026-12-08 | **Phase 4 production deployment NOT APPROVED.** B37 (Method E investigation and independent verification of B36) authorised on the research branch. | B36 (`docs/multibot/b36/README.md`): no bot with demonstrated predictive value; ensemble selected nothing; P1 NO DEMONSTRATED EDGE; P2 passed against market entry only; Bot 7 NOT CALIBRATED | no multi-bot panel, no new production alerts, no automated MT5 execution |
| 2026-12-07 | **Multi-bot research Phases 1–3 approved** with amendments (register B36 first; missed limit orders stay in the accounting; no rescue tuning; production stays at 8dd8f592). | `docs/multibot/ARCHITECTURE_AND_RESEARCH_DESIGN.md`; `research/registrations/B36.json` | Phase 4 needs separate approval |
| 2026-12-07 | Forensic audit verdict accepted as the starting point: **NOT READY — NO DEMONSTRATED EDGE.** | `docs/forensic_audit/REPORT_H_VERDICT.md` | no promotion of any strategy without independent evidence |

**Earlier standing decisions** (recorded in `CLAUDE.md` and `audit/PREREGISTRATION.md`):
- 2026-11-15: the target and working rule.
- 2026-10-06: one system of record (Amendment 6).
- 2026-09-27: the Python website is production and the Pine files are the frozen reference.
