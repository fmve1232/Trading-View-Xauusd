# FundedNext Stellar 2-Step: official terms against the account's own records (QPEE Phase 2, 2026-12-10)

Operator requirement 2 (2026-12-10): fetch FundedNext's official Stellar 2-Step documentation free of charge and verify the commission schedule, challenge against funded conditions, swap and server time. Do not assume that the observed opening-only commission is the complete contractual schedule.

## How the pages were read, and the limit on that

- **Direct fetch: blocked.**
  - This session's network policy refuses `fundednext.com` and `help.fundednext.com` (proxy `connect_rejected`, HTTP 403, checked 2026-12-10). A separate page fetcher failed with a DNS error for the same hosts.
  - This session runs on the account's Default environment and cannot be moved while it runs. The environment saved for this repository ("Trading-View-Xauusd") allows only `fmve1232.github.io`.
- **What was used instead: three web searches restricted to FundedNext's own pages.**
  - The search provider reads the pages and returns excerpts and a summary.
  - Every item below is labelled **PUBLISHED (search excerpt)**. The page URL is given, but the exact page wording could not be confirmed here.
  - Where a search summary quoted third-party sites, that is marked as such and not used as evidence.
- **To read the pages directly in a later session:**
  1. Add `fundednext.com` and `help.fundednext.com` to the network hosts of the repository's environment (claude.ai → Settings → environment "Trading-View-Xauusd").
  2. Start a new session on that environment.

## Findings

| Item | Official source (URL) | What it says (search excerpt) | The account's own record | Status |
|---|---|---|---|---|
| Metals commission rate, Stellar 1-Step and 2-Step | [Symbols & Conditions](https://fundednext.com/general-rules/cfds/symbols-and-conditions) | "Stellar 1-Step and 2-Step: $5 on Forex and Oil, 0.0016% on Metals …" | "0.0016% in USD per lot", "Instant by deal volume, in deals" (symbol specification) | **agrees** |
| Formula and example | [Commission charges for Stellar Challenges and FundedNext Accounts](https://help.fundednext.com/en/articles/10701368-what-are-the-commission-charges-for-stellar-challenges-and-fundednext-accounts) | "Commodities (Metals) Commission = Lot Size × Contract Size × Open Price × 0.0016%". Gold at 4466.22 gives $7.14 per lot (1 × 100 × 4466.22 × 0.000016 = 7.146, shown truncated). | each of 7 commissions equals 0.0016% of the opening value to the cent | **agrees** |
| **Opening only, or each side?** | Symbols & Conditions | the summary says commission is "charged per side, fixed by account model" | **no commission on any closing deal** of the 7 positions (OBSERVED) | **CONFLICT, unresolved.** If "per side" means both opening and closing, the contract charges twice what the account showed. Study A runs both (legs = 1 OBSERVED; legs = 2 PUBLISHED) and reports both. |
| Effective date | the same help article | the latest structure applies "from 12/01/2026": 12 January or 1 December 2026, ambiguous | the 7 positions are dated 2–7 Dec 2026 | ambiguous; if 1 December, the observed deals are already under the new structure |
| Challenge against funded account | the same help article (its title and text cover "all Stellar Challenges and FundedNext Accounts") | one commission structure for both stages | only challenge-stage deals observed | **commission: no difference published**. Spread and swap on the funded stage: **NOT VERIFIED** |
| Swap | [Holding trades overnight and at weekends](https://help.fundednext.com/en/articles/11982358-does-fundednext-allow-holding-trades-over-the-night-weekend); [Stellar 2-Step Challenge](https://help.fundednext.com/en/articles/17255124-stellar-2-step-challenge) | overnight holding allowed; swap applies; **triple swap on Wednesday for forex and commodities** (gold example); swap counts toward the daily loss; a Swap-Free Add-On costs 10% more on the challenge price | XAUUSD swap long −$1.07, short −$0.47 per oz per night (DOCUMENTED, symbol specification); never charged (all 7 positions intraday) | **agrees** (Wednesday ×3 = B36's rule). The rates themselves are not on the public pages. |
| Server time | Stellar 2-Step help page; help article 8019672 (recorded 2026-12-08) | GMT+3 during daylight saving, GMT+2 otherwise; daily loss limit reset at 00:00 server time | UTC+2 fitted to 11 of 12 fills in December (OBSERVED) | **agrees** |
| Spread | — | no XAUUSD spread figure was found on these pages | 13 readings | the published pages give no basis for a spread; the readings stay the only evidence |
| Latency arbitrage, tick scalping | — | not found in these excerpts | — | **NOT VERIFIED**; to be read on the rules pages directly |

## Consequence for Study A

- Commission runs at **legs = 1** (OBSERVED, opening only) and **legs = 2** (PUBLISHED "per side"). Every break-even and expectancy table shows both columns.
- Neither is chosen. The operator can settle it from the closing deals in the MT5 history (the Commission column of each exit deal) or by asking FundedNext support.
- Swap: the DOCUMENTED rates and the PUBLISHED Wednesday ×3, on races held over the rollover (server midnight).
- No published spread exists, so the spread stays MODELLED from the 13 readings, with a stress scenario.
