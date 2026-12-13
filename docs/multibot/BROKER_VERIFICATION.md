# Broker verification: FundingPips vs FundedNext commission (2026-12-07)

## Three separate categories

| Category | Meaning | Items |
|---|---|---|
| **OBSERVED** | seen on the operator's own account (MT5 history or quote screenshots of 3 Dec and 19–26 Nov) | commission 0.0016% of the opening value, charged **once** (5 closed positions); stop fills $0.00–0.07 beyond the stop (4); a target filled at its level (1); spreads: $0.37 (12:45 UTC, n 1), Asia $0.52, 0.45, 0.61, 0.49, 0.55, 0.33 (n 6, median $0.505), New York close about $0.80 (n 1) |
| **DOCUMENTED** | stated in the account's MT5 symbol specification | contract 100 oz; tick $0.01 = $1 per lot; volume 0.01–50, step 0.01; market execution, FOK / IOC, stop level 0; swap long −107.151 / short −46.917 points per lot per night, ×3 Wednesday; quote sessions 01:00–24:00 server time (UTC+2); commission line "Instant by deal volume, in deals: 0.0016% in USD per lot" |
| **ASSUMED** | not seen anywhere; used only with this label | entry slippage on market orders ($0.20 per side); spread distributions by session beyond the 8 readings; spread around releases; latency; requotes and rejections |

**Rule.** A profitability claim uses OBSERVED and DOCUMENTED figures, and shows every ASSUMED input with its label and a sensitivity.

## The discrepancy and its resolution as far as the evidence goes

The operator describes the account as **FundingPips**.

**What each source says:**
- **FundingPips' published schedules** (its help-centre "Legacy Rules" page and 2026 third-party summaries) list **flat per-lot** commissions on metals: $5 Standard, $10 swap-free; an older version lists $7. No source shows a percentage-of-notional commission for FundingPips metals; its only percentage fee is on crypto (0.04%).
- **FundedNext's official rules page** lists **0.0016% on Metals** for its Stellar models. Its Stellar Instant material lists commodities at 0.0016%. Its help article (recorded in `quantum/cost_profiles.py` on 2026-11-01) says the Stellar Instant commission is charged on the opening price only.
- One third-party page (ctrader.com) gives $7 per lot for Instant metals instead. That conflicts with FundedNext's own material.

**Conclusion.**
- **The account's observed commission matches FundedNext's published metals rate and its Stellar Instant basis** (0.0016% of notional, charged once, at opening).
- **It does not match any published FundingPips schedule.**
- The most likely explanation is that the MT5 account is a FundedNext account, probably Stellar Instant.
- **This is not certain.** FundingPips may have introduced a schedule no source shows, and only the account's company or server name proves which firm it is (MT5: the login window, or Help → About). That item remains DATA REQUIRED.

**What B36 does.** It uses the **observed** commission (0.0016% of the opening value, once), whichever firm runs the account. No contract or commission figure from either firm's published schedule enters a profitability claim unless the account's own specification or history confirms it.

**Sources (searched 2026-12-07):**
- [FundingPips Legacy Rules](https://help.fundingpips.com/hc/en-us/articles/51307058233361-FundingPips-Legacy-Rules)
- [propfirmmatch FundingPips](https://propfirmmatch.com/prop-firms/funding-pips)
- [FundingPips review (thefxgeek)](https://thefxgeek.com/reviews/fundingpips)
- [FundedNext rules: symbols and conditions](https://fundednext.com/general-rules/cfds/symbols-and-conditions)
- [FundedNext Stellar Instant explained (DE)](https://fundednext.com/de/blog/fundednext-cfds-stellar-instant-explained)
- [ctrader.com FundedNext](https://ctrader.com/prop-firms/fundednext)
