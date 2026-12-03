# Final update — 3 Dec 2026 (after the merge of PR #164)

Every line below was checked after the merge. Where something could not be checked from here, it says so.

## 1. Production now (verified)

| Item | Evidence | Result |
|---|---|---|
| Production commit | branch `claude/audit-prompt-real-artefacts-nekqv6` | `70be350e` (Merge PR #164) |
| First site run on it | Actions run #4610, 15:16:55 → 15:27:39 UTC | **success**. Published on the first attempt. Unit tests skipped "because an earlier run passed them with this exact key", which confirms the key is unchanged. |
| Engine output | run log `[15m] WAIT bias=BULL tq=78 bars=7885`; the same commit rebuilt offline on the same store | **identical** (deployed = source) |
| Freeze key | `audit/tools/protected_check.py` on `70be350e`; the store's `holdout_manifest.json` (15:27 UTC) | **PASS**: `0302b60eab39b86c:478383aa922bb788`, freeze time 2026-12-02 21:09:34 unchanged, no new reset |
| Forward test B15d | `forward-ledger` 15:27 UTC | running since 2026-12-02 21:11 UTC; 0 decided so far |
| Confirm-alert probability published | `index.json` → `alerts.c1.prob`, merged code rebuilt on the live store | rates 10 / 13 / 15 / 20: 43,528 / 77,486, 38,347 / 76,862, 35,345 / 76,256, 29,103 / 74,344 |
| Website card | merged `site/app.js`, rendered headless | "Probability (measured): +$10 before the stop 56.2% · +$13 49.9% · +$15 46.4% · +$20 39.1% …"; no page errors |
| The live page itself | GitHub Pages is not reachable from this sandbox | **NOT VERIFIED** byte for byte (covered by the rebuild above) |

## 2. What changed today

| Change | State |
|---|---|
| **Fast lane** (alerts seconds after the 15m close, own ntfy topic) | Deployed 11:41 UTC: 5 of 5 secrets found, health check passed. Record archive working (`fast-lane-records`). Phone subscribed with instant delivery. **Needs one redeploy** (Actions → fast-lane → `deploy`) to carry the new probability line. Not yet run. |
| **Measured probability on confirm alerts** (phone ENTRY ELIGIBLE, website card, fast lane after the redeploy) | **Live** on the site and phone path. The chance of each target before the $13 stop is measured on 74,344–77,486 gold entries per target, 2020-04 → 2026-12-02: +$10 56.2% · TP1 +$13 49.9% · +$15 46.4% · TP2 +$20 39.1%. It is stable in every period (+$10: 56.3 / 56.2 / 56.0 / 55.6%). Registered before its one run: `research/registrations/BASE-RATES.json`. |
| **Break-even and expected result** at the alert's own lot and cost | **Live**. At 0.46 lot, $0.97 / oz: +$10 needs 60.7% (measured 56.2%) for an expected −$48 per trade; TP1 needs 53.7% (measured 49.9%) for −$46 per trade. |
| **Your broker's commission and swap** in the cost line | **Live** (from your MT5 specification). At 0.46 lot: commission $2.95 per trade (charged once, on opening); swap −$49.29 a night for a BUY and −$21.58 for a SELL; ×3 on Wednesday night. |
| Engine, configuration, Pine references, forward-test rules | **Unchanged** |

## 3. Your broker (MT5 specification, 3 Dec)

| Input | Value | Status |
|---|---|---|
| Contract / tick | 100 oz per lot; $1 per $0.01 per lot | VERIFIED: matches the system |
| Volume | 0.01 – 50, step 0.01 | VERIFIED |
| Spread | floating; $0.37 at 12:45 UTC (earlier: $0.45–0.52 Asia, about $0.80 New York close) | MEASURED, three readings |
| Commission | 0.0016% of the opening value, charged once per trade: $6.01 per lot at $3,754 ($0.06 / oz) | VERIFIED on your MT5 history (five positions, nothing charged at the close) |
| Swap | long −107.151, short −46.917 points per lot per night (−$1.07 / −$0.47 per oz); Wednesday ×3 | VERIFIED. Not in any break-even or backtest. |
| Sessions | 01:00–24:00 server time (UTC+2) = daily break 22:00–23:00 UTC | VERIFIED: matches the system |
| Price agreement | MT5 bids 3742.42–3745.40 (12:18:36–12:19:09 UTC) inside Twelve Data's bar 3725.97–3745.69 | agree, within $0.29 of the vendor's high |
| Slippage, stop and target fills | four stop exits $0.00–0.07 beyond the stop; one target exactly at its level | MEASURED on your history, n = 5 (entry slippage not visible) |

Full table: `docs/final_audit/BROKER_COST_VALIDATION.md`.

## 4. The audit's findings (Reports A–G), unchanged by today's work

| Area | Finding |
|---|---|
| Integrity | Production = the approved code; tests green (1,400 Python; 6 JavaScript); spot data complete |
| Entry accuracy | No rule, combination, timeframe, filter or model beats matched random entries. Out-of-sample: 84,537 trades at 56.8% against 56.2%. Engine live: 60.0% on 35. C1 live: 51.2% on 121. |
| Probability | The measured chance is the geometry of the stop and target. It is now shown, with its break-even and expected result. |
| Costs | Expected about −$44 to −$48 per $650-risk trade before swap; swap makes overnight holds worse |
| Alert speed | 6.6 minutes median on the old path; the fast lane removes most of it (redeploy pending) |
| Loss cap | $650 is not a hard cap through gaps |
| External skills | None usable for XAUUSD TP-first; the Time Machine method is not reliable on gold |
| **Decision** | **NO TRADE — INSUFFICIENT EVIDENCE**: the measured chance is below break-even at every target |

## 5. Open items

| # | Item | Who |
|---|---|---|
| 1 | Run Actions → fast-lane → `deploy` once, so FAST ENTRY READY carries the probability line | You |
| 2 | Close (do not merge) draft PR #128: research meant to stay off production, and in conflict with it | You |
| 3 | ~~One closed XAUUSD deal from MT5 History~~: done (commission once per trade; stop fills $0.00–0.07) | You |
| 4 | Amendment I: the engine's cost inputs to your broker's figures, stale S&P 500 / VIX votes excluded, the 2s10s display look-ahead removed. Restarts the forward test (B15d → B15e). | Next, on your go-ahead to merge |
