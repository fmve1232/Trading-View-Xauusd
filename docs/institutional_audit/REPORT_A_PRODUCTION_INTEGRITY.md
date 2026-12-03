# Report A — Production integrity audit (2 Dec 2026)

**Scope:** read-only, under the operator's institutional audit mandate of 2 Dec 2026.

**Records read:**
- production branch `claude/audit-prompt-real-artefacts-nekqv6` at `178a22a1`;
- `market-data` at `638e38c7` (2026-12-02 22:04 UTC);
- `forward-ledger` at `095cc657` (22:04 UTC);
- GitHub Actions run metadata.

Nothing in production was changed.

## A1. Freeze key: the mandate names a superseded key

| Key | Engine | In force (UTC) | Status |
|---|---|---|---|
| `1f88aad357497da4:4440d52587f5cc6b` **(the key in the mandate)** | Q7.2-web.8, Amendment F | 2026-11-15 11:46:48 → 2026-11-30 08:23:29 | **Ended.** It is in the holdout manifest's `history`. |
| `0302b60eab39b86c:944ec2fd008cdde7` | Q7.2-web.9, Amendment G | 2026-11-30 08:23:29 → 2026-12-02 21:09:34 | Ended (operator-approved Amendment G, 30 Nov) |
| `0302b60eab39b86c:478383aa922bb788` | **Q7.2-web.10, Amendment H** | **since 2026-12-02 21:09:34** | **In force** (operator-approved Amendment H, 2 Dec; B15d started 21:11:03) |

- **Evidence:** `audit/PREREGISTRATION.md` (Amendment F, G and H sections); the live store's `holdout_manifest.json` (`evidence/protected_check_2026-12-02.txt`).
- **What production runs:** the operator approved two engine changes after the key in the mandate. Production runs the third key, not the one the mandate asks to preserve.
- **What this audit did:**
  - It preserved the key actually in force and changed nothing.
  - It did not revert to `1f88…`, which would itself be a production change.
  - **Decision for the operator:** whether the mandate's key is a typo for the current key, or an instruction to roll back. Until the operator says, production stays at `0302…:478383…`.

**Integrity of the key in force: PASS.**

| Check | Command | Result |
|---|---|---|
| Freeze key, the seven Pine hashes against `audit/MANIFEST.sha256` and `PREREGISTRATION.md` §2, the store manifest | `python3 audit/tools/protected_check.py --store <market-data>` | `PASS` (freeze_key, pine_count, pine_manifest, pine_prereg, manifest_all, store_manifest) |
| Pine manifest | `sha256sum -c audit/MANIFEST.sha256` | 7 of 7 OK |
| Pine static checkers (precheck, undeclared, order, deadcode, pinelimits, diag_parity) | per `CLAUDE.md` | 0 issues in all 7 files. These checkers do not replace the TradingView compiler, which was **NOT RUN**. |

## A2. Deployed code versus GitHub source

| Item | Evidence | Verdict |
|---|---|---|
| Site runs 4540–4544 (21:01–22:01 UTC) | Actions API: every `quantum-site` run's `head_sha` is `178a22a1` = the production branch head | **Deployed code = source**, as far as run metadata shows |
| GitHub Pages deployments | `deployments?environment=github-pages`: sha `178a22a1`, 21:32 / 21:47 / 22:02 UTC | Same commit |
| The published page itself | GitHub Pages is not reachable from this sandbox | **NOT VERIFIED** byte-for-byte. A rebuild of the same commit from the same store reproduced the engine output (Report B). |
| Engine stamp in the live store | `holdout_manifest.json`: `Q7.2-web.10`, key `0302…:478383…`, frozen 21:09:34 | Matches source |

What is not production:

| Component | State |
|---|---|
| **TradingView chart** | Runs the separately developed Pine line: stamp "Q7.2-B5" in the operator's screenshots of 2 Dec; "PFres" and "LINK the Master" labels. This is display only under `PREREGISTRATION.md` Amendment 6. It is **not** the frozen reference v32 and not the website engine. Dashboard values differ for that reason, and because of the forming bar and a different feed. |
| **Fast lane** (Cloudflare Worker: C1 entry and the sweep alert seconds after the 15m close) | Code merged (PRs #157, #162). **Not deployed:** the `fast-lane` workflow has never run, and its secrets were not confirmed by the operator. Phone alerts therefore come only from the 15-minute site run. |
| Tick relay | Deployed, `stream-relay` 2026-12-01 19:14 UTC. Display only. |
| Scheduler worker | Deployed 2026-11-25. Triggers the site run every 15 minutes. |
| Working branch `claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4` | Research only, not merged: B33 results, B34, the Amendment H start record, this audit |
| Repository secrets and variables | The Actions secrets and variables API returns 403 to this session. Their presence is **UNVERIFIED** here. |

## A3. Test suites on the production commit

The suites were run in a git worktree at `178a22a1` (`evidence/test_suites_2026-12-02.txt`).

- **Python:** `python -m pytest -q tests` gives 1,375 passed and 2 skipped. Both skips are research tests that need `hmmlearn` and `sklearn` (`test_research_b22.py`). No production test was skipped.
- **JavaScript:** `node --test tests/*.test.mjs` (bbg, costs, fastlane, pwa, relay, scheduler) all pass. `costs.test.mjs` needs numpy on PATH, an environment matter and not a code defect.
- **Wiring:** `audit/tools/inventory.py` reports 43 production modules, 47 switches read, none unpassed by the workflow and none unreferenced.
- **Dashboard field map:** `dashboard_field_map.py --check` matches `site/bbg.js`.

## A4. Signal generation, timestamps and execution prices (as built)

**Signal generation**
- A signal is the engine's SIGNAL event at a closed bar of 15m, 30m, 1h or 4h (`ALERT_TFS`).
- The phone plan opens at the signal bar's close, with a fixed $13 stop, TP1 +$13 and further targets. B15 registrations: `research/registrations/B15*-ENGINE-FWD.json`.
- **Conflicting entries:** of the 267 engine SIGNAL decisions in the rebuild, 0 pairs point in opposite directions within 60 minutes across timeframes.
- **Duplicates:** a same-direction repeat within 4 hours and $15 of an open plan is sent as REPEAT and opens no plan.

**Timestamps (measured from the notification ledger)**
- The site runs at about :02, :17, :32 and :47, roughly 2 minutes after each 15-minute close, and takes several minutes.
- Engine OPEN alerts (n = 11) were accepted by ntfy a **median 6.6 minutes after the signal bar's close** (range 3.0–9.2).
- Sweep alerts: median 4.0 minutes. Breakout DETECTED alerts: median 4.1 minutes (`evidence/alert_latency_2026-12-02.txt`).

**Entry price accuracy**
- The plan's entry is the signal bar's close. By the time each OPEN alert was accepted, spot had moved a **median +$3.69 in the signal's direction** (range −$5.81 to +$25.28; n = 11).
- So the alert's entry price was usually not available when the alert arrived.
- A late entry changes the geometry. With $5 already gone, the target is $5 away and the stop $18.
- This is a **proven defect of the delivery path**, not of the signal. The fast lane was built to remove most of the delay and is not deployed.

## A5. Costs

Source: `docs/final_audit/BROKER_COST_VALIDATION.md` (26 Nov), still current.

**Engine cost:** $0.77 per oz round trip = $0.30 flat spread + 2 × $0.20 slippage + $0.07 commission.

| Input | Status |
|---|---|
| Asian-session spread | **Measured** at the operator's broker: $0.45–0.52 |
| New York-close spread | **Measured** once: about $0.80 |
| Every other spread | **Assumed** |
| Commission, contract size, slippage, swap | **Assumed** |
| Stop and target fills | **Modelled**, never compared with broker fills |

The flat $0.30 understates the measured Asian spread. Research (B32–B34) uses a session model of $0.18–0.50, × 3 around releases, + $0.20 on stop exits. That is also **modelled**.

**Gap risk breaks the $650 cap:** the worst historical gap losses on $650 plans were $6,061 (W5) and $2,922 (W7), per `BROKER_COST_VALIDATION.md`. The planned loss of $650 is therefore not a maximum loss when price gaps through the stop.

## A6. Sessions, volatility filters and confirmation (as built)

- **Sessions:** the engine reads Asian / London / New York flags (`quantum/sessions.py`). Spot bars inside the weekly closure and the daily 17–18 New York break are dropped (`sources.trading_week_only`).
- **Macro inputs:** DXY, the 10-year (ZN=F), EUR/USD, silver, S&P 500, VIX, FRED and COT.
  - They are aligned with no look-ahead. Each uses the previous completed bar (`market.align` with `htf_expr` / `ext` close[1]).
  - **Staleness tolerance:** a macro value counts as valid for up to **5 days** (`features.MACRO_STALE_DAYS`). See Report E, gap G-07.
- **One display-only look-ahead:**
  - **What:** the FRED 2-year yield is joined to its own date (`features.py` line 353, `align(..., ["close"])`). Historical dashboard bars therefore show a 2s10s curve that uses that day's final yield.
  - **Scope:** it feeds only the dashboard's 2s10s curve and `US2Y_STATUS` (`report.py` line 673). No signal, score or gate reads it.

## A7. Dead code and misleading metrics

- **Dead code:** `deadcode.py` finds 0 dead symbols in the Pine files. The production inventory lists no unreferenced module.
- **Labelled as not validated:** the dashboard and the phone label their research numbers. Examples:
  - "NOT CALIBRATED", "mP unfit", "EV … NOT CALIBRATED";
  - "analog frequency" on the plan's TP touch percentages;
  - "RECORD — NOT A VALIDATED SIGNAL — NO TRADE" on engine alerts.
- **Still at risk of being read as probabilities** (Report E, G-10):
  - the analog win rates (WR, ROLL);
  - the plan's TP touch percentages.

  Both are in-sample frequencies.
- **Volume:** the volume panels (Δ volume, CVD, value area, POC) use COMEX futures volume. The tooltips say so (`site/app.js` lines 1172, 1782, 1901, 2454), but the toolbar label "Δ volume" does not.

## A8. Verdict

| Question | Answer |
|---|---|
| Is production the approved code? | **Yes.** `178a22a1` in every run since 21:01 UTC, with key `0302…:478383…` |
| Is it the key the mandate names? | **No.** That key ended on 30 Nov. The operator needs to confirm which key is meant. |
| Are the tests and checkers green? | **Yes**, the Python, JavaScript and Pine static checks. The TradingView compiler was **NOT RUN**. |
| Are the alert prices executable? | **No.** Median 6.6 minutes of delay and a median $3.69 move before the alert (n = 11). |
