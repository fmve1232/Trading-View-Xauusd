# Master research prompt (2026-12-08), step 1: evidence audit and the MetaApi pre-execution check

**Scope of this step.** The prompt's final directive asks for:
- an audit of the existing evidence;
- the security and cost verification for the one-time MetaApi connectivity check;
- a stop for approval before that check.

**Nothing in this step queried MetaApi, read account data, changed production or cost money.**
- Production stays at 8dd8f592; the freeze-key and Pine-hash checks (`audit/tools/protected_check.py`) pass.
- Method E stays rejected; the B36 / B37 records stay frozen (`tests/test_research_b36_b37_frozen.py`).

**Labels:**
- **VERIFIED:** executed or read today from a committed record.
- **PUBLISHED:** a vendor's own documentation.
- **NOT CONFIRMED:** could not be established.

## 1. Inventory (accessible today)

| Kind | What exists | Where |
|---|---|---|
| Repository | public; 91 remote branches; 166 pull requests (164 merged) | `fmve1232/trading-view-xauusd` |
| Production | Python engine (`quantum/`), site (`site/`), freeze key `744b1af2106fd6b4:fd1bc3030895d77e` (web.11) since 2026-12-03 21:52 UTC | default branch `claude/audit-prompt-real-artefacts-nekqv6` at 8dd8f592 |
| Frozen Pine reference | seven Pine v6 files at their PREREGISTRATION §2 hashes | `artefacts/`, `audit/MANIFEST.sha256` |
| Data | XAU/USD 5m, 15m, 30m, 1h, 1d (Twelve Data, **mid prices**); GC, SI, EUR/USD, DXY, ZN, ^GSPC, ^TNX, ^VIX (Yahoo); alert and outcome state | `market-data` branch (read 2026-12-08 20:49 UTC) |
| Research data | XAU/USD 5m from 2020-03 and EUR/USD 15m (Twelve Data) | `research-data` (48fd0f87) |
| Forward records | holdout ledgers per arm and key, archives, research forward tests (B9, B15–B15e, B24, B31b) | `forward-ledger` branch (read 2026-12-08 21:49 UTC) |
| Registrations and trial log | 38 registrations; 1,992 trial-log lines | `research/registrations/`, `research/trials.jsonl` |
| Research reports | 61 documents, 58 result files; strategy catalogue; rejections; literature (`01`, `16`, `ENTRY_PRICE_RESEARCH`, forensic Report C) | `research/`, `docs/forensic_audit/` |
| Audits | third-party audit pack (26 Nov); final audit (28 Nov); institutional audit (14 Nov); forensic audit Reports A–H (7 Dec); B36 / B37 (7–8 Dec) | `docs/AUDIT_PACK.md`, `docs/final_audit/`, `docs/audit/`, `docs/forensic_audit/`, `docs/multibot/` |
| Decisions | the project decision log; rejected methods | `docs/DECISION_LOG.md`, `research/REJECTIONS.md` |
| Execution evidence | broker FundedNext Stellar 2-Step; full XAUUSD specification; server UTC+2 (December); commission; spread readings; stop slippage | `docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §§1, 7, 8 |

## 2. The prompt's prior findings, reproduced today

| Finding (audit pack, 2026-11-26) | Source | Reproduced today | Status |
|---|---|---|---|
| No entry rule has positive out-of-sample expectancy after costs | catalogue, B32–B35 | B35, B36 and B37 since: none positive; Method E negative even gross | **HOLDS** |
| The 2020–22 fitted rule: 47.3% of 368 vs 46.7% random, losing | `research/results/hindsight_demo_2026-11-07.json` | 0.4728 of 368 vs 0.4673 random, z 0.21, −$0.61 / oz | **REPRODUCED** |
| 5m H4: −0.138 R over 404 trades | `forward-ledger` archive, key `1f88aad357497da4:4440d52587f5cc6b` | 402 trades recorded before 2026-11-26 07:33 UTC: −0.136 R [−0.211, −0.057] (the 2 trades are the exact cut-off). The whole key period (to 2–3 Dec): **471 trades, −0.143 R [−0.215, −0.069]** | **REPRODUCED** (±2 trades) |
| 1h H4: −0.308 R over 37 trades | same | exactly 37 trades, −0.308 R [−0.516, −0.090], sum −11.38. The whole key period: **42 trades, −0.288 R [−0.490, −0.078]** | **REPRODUCED** |
| The forward test has been frozen since 15 Nov, with no registered decision point | `holdout_manifest.json`, `audit/PREREGISTRATION.md` | **SUPERSEDED.** The engine key changed at Amendment H (2 Dec) and Amendment I (3 Dec); the current freeze is from 2026-12-03 21:52 UTC. The engine forward test **B15e-ENGINE-FWD** carries B15's registered looks (first at 30 decided). It has **0 trades** since its start. **B9-GRAB-FWD**: 33 decided (18 TP, 15 SL); its 30-trade check gave Wilson [36.1%, 69.8%], not proven | **CHANGED** |
| Notification deliveries unconfirmed | delivery log, `audit/tools/delivery_status.py` | 1,116 messages 15 Nov → 8 Dec: 1,103 accepted by ntfy, 13 refused (HTTP 429). Phone delivery and display NOT VERIFIABLE for every message | **HOLDS** |
| Outcome records capped at 300, with overwrite risk | `quantum/sweeps.py` KEEP, `quantum/breakouts.py` KEEP_EVENTS | still 300 each; held today: 81 sweeps, **285 breakout events** (near the cap) | **HOLDS** |
| Modelled costs differ from observed costs | `docs/final_audit/BROKER_COST_VALIDATION.md`, `EXECUTION_DATA_REQUIREMENTS.md` §7 | Observed: commission 0.0016% (7 positions); spreads $0.37–0.38 (London / New York) and $0.80 (New York close); stop slippage up to $0.19 (5 fills). Entry slippage is still ASSUMED. | **HOLDS** (updated) |
| 2023–2025 data were read before | registrations | B35–B37 treated validation and oos as contaminated | **HOLDS** |

**Newest forward record** (current key, since 2026-12-03; small samples, **no verdict**):
- 5m H4: 142 trades, −0.175 R [−0.314, −0.027].
- 15m H4: 51 trades, −0.026 R.
- 30m H4: 27 trades, +0.075 R.
- 1h H4: 7 trades.
- 4h H4: 3 trades.

## 3. The one-time MetaApi connectivity check: pre-execution verification

**Repository facts:**
- `METAAPI_TOKEN` is set.
- `METAAPI_ACCOUNT_ID` is empty: production logs "not set" at 2026-12-08 20:49 UTC.
- No `MT5_*` series exists in `market-data`.

| Condition (prompt Part 4) | Finding | Status |
|---|---|---|
| **1. Exact endpoint** | `https://mt-provisioning-api-v1.agiliumtrade.agiliumtrade.ai/users/current/accounts`. The SDK builds the host as `mt-provisioning-api-v1.<domain>`; production's `quantum/mt5.py` uses the same host. | **VERIFIED** (official SDK `metaapi.cloud-sdk` 29.3.4 from npm: `dist/clients/metaApi/metatraderAccount.client.js`, `dist/clients/metaApi.client.js`) |
| **2. Exact HTTP method** | `GET`, one request, header `auth-token` only, no body; optional query `limit` (default 1000) | **VERIFIED** (same source: `getAccounts`, `method: "GET"`) |
| **3. Read-only behaviour** | Documented in the SDK as "Returns trading accounts belonging to the current user". Creating (`POST /users/current/accounts`), deploying and undeploying (`…/{id}/deploy`, `…/undeploy`) are separate endpoints that this check does not call. The web page `metaapi.cloud/docs/provisioning/api/account/readAccounts/` does not resolve from this session (DNS), so the SDK source is the official evidence used. | **VERIFIED from the official SDK**; the web page itself NOT REACHABLE |
| **4a. GitHub charges** | Standard GitHub-hosted runners are free in public repositories; the repository is public. One run of under a minute. | **VERIFIED** (GitHub docs "About billing for GitHub Actions"; `visibility=public`) |
| **4b. MetaApi charges** | The SDK readme states "MetaApi is a paid service, however we may offer a free tier access in some cases". The pricing page (`metaapi.cloud/#pricing`) does not resolve from this session. The project's own note (`quantum/mt5.py`, 3 Oct 2026) and MetaApi's risk-management FAQ describe billing per **deployed account per hour**, which this GET would not start. Whether a provisioning GET request is itself billed is **not stated in any source reachable here**. | **NOT CONFIRMED** |
| **5. Token handling** | Design below: the token stays a GitHub secret; only one step sees it; it goes only into the HTTPS header to the official host; nothing third-party runs in that step | **VERIFIED design**, not executed |

**Decision under the prompt's rule** ("If the request could incur any additional cost, stop"): **STOPPED.**
- Condition 4b cannot be confirmed from an official source reachable from this session, so the check is not run.
- **What settles it** (either is enough):
  - (a) the operator reads MetaApi's pricing page or the MetaApi billing dashboard and confirms that listing accounts is not billed;
  - (b) `metaapi.cloud` is added to the session's allowed network domains, so the official pricing and the readAccounts page can be read and quoted.

### The check as it would run (not committed as a workflow; inert text)

- **Trigger and permissions.** One push of this file to the research branch, then the file is deleted in the next commit so it cannot run again. Permissions: `contents: read`.
- **Fewer moving parts near the secret.** No checkout action, no third-party action, no package install. Python's standard library on the runner sends the one request.
- **Output.** Only three facts are printed, because this public repository's run logs are public. On any error only the HTTP status is printed, never the response.

```yaml
name: metaapi-connectivity-check-once
on:
  push:
    branches: [claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-multibot]
    paths: [".github/workflows/metaapi-connectivity-check-once.yml"]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 3
    steps:
      - name: One read-only GET (counts only)
        env:
          METAAPI_TOKEN: ${{ secrets.METAAPI_TOKEN }}
        run: |
          python3 - <<'PY'
          import json, os, urllib.request, urllib.error
          req = urllib.request.Request("https://mt-provisioning-api-v1.agiliumtrade.agiliumtrade.ai/users/current/accounts",
                                       headers={"auth-token": os.environ.get("METAAPI_TOKEN", "")}, method="GET")
          try:
              with urllib.request.urlopen(req, timeout=25) as r:
                  acc = json.load(r)
          except urllib.error.HTTPError as e:
              print("HTTP", e.code); raise SystemExit(0)
          except Exception as e:
              print("request failed:", type(e).__name__); raise SystemExit(0)
          acc = acc if isinstance(acc, list) else acc.get("items", [])
          fn = [a for a in acc if str(a.get("server", "")).lower().startswith("fundednext")]
          print("accounts:", len(acc))
          print("connected (connectionStatus == CONNECTED):", sum(a.get("connectionStatus") == "CONNECTED" for a in acc))
          print("FundedNext server account present:", bool(fn), "| connected:", any(a.get("connectionStatus") == "CONNECTED" for a in fn))
          PY
```

**Output, and nothing else:**
- the number of accounts;
- the number connected;
- whether a FundedNext-server account exists, and whether it is connected.

No account id, login, name, server name, balance, token or raw response is printed or stored.

**Permission.** The session's permission system refused an earlier version of this check on 2026-12-08, before any approval. If it refuses again after the operator's approval, the operator must add a permission rule. The refusal is never worked around.

**After the check.** Stop. Any reading of trades, orders, ticks or candles needs a separate authorisation (prompt Part 4).

## 4. Cost and security record of this step

- **Cost: none.** Resources used:
  - the GitHub REST API (`gh api`), read-only;
  - git clones of public branches;
  - one download of the free public npm package `metaapi.cloud-sdk`, read as text and never executed, then deleted;
  - web searches.
- **Security.**
  - **Secrets:** no secret was read or used.
  - **Private broker details:** nothing private from the operator's screenshots is in this document. The B36 / B37 manifest test and the protected check pass.

**Sources:**
- GitHub, [About billing for GitHub Actions](https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions).
- MetaApi SDK on npm: `metaapi.cloud-sdk` 29.3.4.
- MetaApi, [readAccounts](https://metaapi.cloud/docs/provisioning/api/account/readAccounts/) (not reachable from this session).
- MetaApi, [pricing](https://metaapi.cloud/#pricing) (not reachable from this session).
