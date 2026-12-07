# Report E — Broker and execution-cost audit (forensic audit, 2026-12-07)

## 1. Actual versus assumed costs (XAUUSD, MT5)

**Evidence.**
- The operator's MT5 screenshots of 3 Dec: symbol specification, quote and closed-position history. They are not kept in the repository (privacy); the figures are recorded in `docs/final_audit/BROKER_COST_VALIDATION.md`.
- The Asian and New York-close readings of 19–26 Nov.

| Input | Value | Status | n / evidence |
|---|---|---|---|
| Contract size | 100 oz per lot | **VERIFIED** | MT5 specification |
| Tick size / tick value | $0.01 / $1 per lot | **VERIFIED** | MT5 specification |
| Volume | min 0.01, max 50, step 0.01 | **VERIFIED** | MT5 specification |
| Execution type | market execution; Fill or Kill / Immediate or Cancel; stop level 0 | **VERIFIED** | MT5 specification |
| Commission | 0.0016% of the opening value, **once per trade** (opening deal); $6.00 per lot at $3,750 | **VERIFIED** | specification + 5 closed positions |
| Swap | long −107.151, short −46.917 points per lot per night ($1.07 / $0.47 per oz); Wednesday ×3 | **VERIFIED** (specification). Not in any backtest | MT5 specification |
| Trading sessions | quotes 01:00–24:00 server time (UTC+2); daily break 22:00–23:00 UTC | **VERIFIED** | MT5 specification |
| Spread, in session | $0.37 (one reading, 12:45 UTC, 3 Dec) | **MEASURED, n = 1**; no distribution | quote screenshot |
| Spread, Asia | $0.52, $0.45, $0.61, $0.49, $0.55, $0.33 | **MEASURED, n = 6**; no distribution | screenshots 19–25 Nov |
| Spread, New York close | about $0.80 (one reading) | **MEASURED, n = 1** | screenshot |
| Spread around news | — | **DATA REQUIRED** | none |
| Slippage at the stop | $0.00, $0.02, $0.07, $0.02 beyond the stop | **MEASURED, n = 4** | MT5 history |
| Slippage at the target | 0 (filled at the level) | **MEASURED, n = 1** | MT5 history |
| Slippage at entry (market order) | — | **DATA REQUIRED** (history does not show the requested price) | none |
| Execution latency | — | **DATA REQUIRED** | none |
| Requotes / rejected orders | — | **DATA REQUIRED** | none |
| Feed vs broker price | MT5 bids within the Twelve Data bar, $0.29 below the bar's high (one comparison); the site applies one constant `MT5_PRICE_OFFSET` | **MEASURED, n = 1**; offset distribution not measured (GA-05) | 3 Dec screenshots |

**Cost models in use.**

| Where | Model | Status |
|---|---|---|
| Engine, since web.11 (Amendment I) | spread max(session floor, $0.37), off-session $0.50; 2 × $0.20 slippage; $6 per lot commission | commission VERIFIED; spread partly MEASURED; slippage ASSUMED |
| Research harness (`harness.cost_pts` defaults) and the phone plan's sizing cost ($0.77–0.97 / oz) | $0.30 spread; 2 × $0.20 slippage; $7 per lot | **ASSUMED** (kept as registered for B1–B34; B35 used the broker figures) |

**Cost of one +$10 / −$13 trade at the $650 plan (0.46 lot).**

| Item | Amount |
|---|---|
| Spread | $17.02 (n = 1) |
| Commission | $2.76 (VERIFIED) |
| Slippage | $18.40 (ASSUMED) |
| Total | **$38.18**, which is 8.3% of the +$10 win ($460) |
| Swap (BUY held overnight) | $49.29 a night, ×3 on Wednesday (VERIFIED) |

At an Asian spread of $0.52 the total is $45.08.

## 2. A discrepancy in the broker's identity (unresolved)

The mandate names the broker context as **FundingPips**. The MT5 evidence of 3 Dec shows:
- commission "Instant by deal volume, in deals: 0.0016% in USD per lot", a **percentage of notional**;
- exchange field "XCCY".

FundingPips' published schedule, as recorded in `quantum/cost_profiles.py` on 2026-11-01, is a **fixed dollar fee per lot**: $5, $7 or $10 depending on the account. A 0.0016%-of-notional, opening-only commission matches the terms FundedNext published for its Stellar Instant account (the same file, `fn_stellar_instant`).

Possible explanations:
- FundingPips has changed its schedule;
- the account belongs to another firm or another account type.

**This audit cannot tell which.** The verified commission above belongs to the account in the screenshots, whichever firm runs it.

**DATA REQUIRED.** The account's company and server name: MT5 Help → About, or the "Server" shown at login. Then that firm's specification page for the account type.

## 3. What is required to establish the cost model

| Item | How to obtain it | Closes |
|---|---|---|
| Company / server of the account | MT5 login window or Help → About | §2 |
| Spread distribution by session and around news | 2 weeks of MT5 tick or M1 export with the spread column (Tools → History Center, or an EA logging bid / ask each second), covering Asia, London, New York, the daily close and at least two scheduled US releases | spread (n = 8 today) |
| Entry slippage and latency | the MT5 Journal / Experts log of each order: request time, requested price, fill price, fill time; or the trade report (History → Report, HTML) with order and deal times | entry slippage; latency |
| Requotes and rejections | the Journal tab over the same period (or a broker statement listing rejected orders) | requotes / rejections |
| Stop and target fills | the History report for at least 30 closed XAUUSD positions | stop slippage (n = 4 today) |
| Firm rules | daily loss limit, maximum drawdown, news-trading and weekend-holding restrictions of the account type (firm's rules page) | risk limits in Report G's acceptance criteria |

**Rule.** Until these arrive, every expectancy in this programme uses the labelled mix above. Spread and slippage stay **ASSUMED** beyond their few readings.

## 4. A realistic execution model (for any future test)

1. **Entry** at the next bar's open after the signal closes, plus half the spread and one entry slippage. Use the session's measured median spread once the distribution exists; until then $0.37 in session and $0.50 off session (ASSUMED).
2. **Stop.** At the stop price, or at the open of a bar that gaps through it, plus the stop slippage distribution. Today $0.00–0.07 (n = 4); use $0.07 until n ≥ 30.
3. **Target.** At the target, or the better open on a gap.
4. **Both levels in one bar:** count it as the stop.
5. **Commission** 0.0016% of the opening value, once.
6. **Swap** per night held past 17:00 New York, ×3 on Wednesday.
7. **News.** Within ±30 minutes of a scheduled high-impact release, spread × 3 (ASSUMED until measured).
8. **Feed vs broker.** Every level test on the feed should be repeated on broker bid / ask once an MT5 M1 export exists (GA-05).

B35 already applied points 1–5 (without swap, as no B35 trade is held past 24 h by design, and without the news multiplier).
