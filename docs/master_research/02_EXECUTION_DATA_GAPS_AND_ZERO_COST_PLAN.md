# Step 2: execution-data gap analysis and zero-cost acquisition plan (2026-12-09)

Master research prompt, deliverables 3 and 10. The specification for future collection (deliverable 12) is
`docs/multibot/EXECUTION_DATA_REQUIREMENTS.md` §9.

**Built from existing repository records only.**
- **Nothing was collected, queried or bought.**
- **No MetaApi request:** the operator decision of 2026-12-09 says none until its zero-cost status is confirmed by an accessible official source.
- Production stays at 8dd8f592.

## 1. Verified findings

| Item | What is known | Category | Source |
|---|---|---|---|
| Broker and account | FundedNext, Stellar 2-Step | OBSERVED (account screen) | `EXECUTION_DATA_REQUIREMENTS.md` §1 |
| Specification | 100 oz; 0.01–50 lots; stop level 0; market execution; FOK / IOC; chart by bid; margin 1/15 of notional; quotes 01:00–24:00 and trading 01:15–24:00 server time | DOCUMENTED (account) | §7 |
| Commission | 0.0016% of the opening value, charged once, on the entry deal | OBSERVED on 7 positions + DOCUMENTED | §7 |
| Swap | −$1.07 / −$0.47 per oz per night, ×3 Wednesday | DOCUMENTED; never observed (all positions intraday) | §7 |
| Server clock | UTC+2 in December (11 of 12 fills fit; the next best offset fits 4) | OBSERVED | §7 |
| Server clock in summer | GMT+3 while US daylight saving is in effect | PUBLISHED (FundedNext help centre), not observed | §8 |
| Spread | 13 readings: Asia 6 (median $0.50), London / New York 3 ($0.37–0.38), New York close 4 ($0.80) | OBSERVED, single readings | §§2, 7 |
| Stop slippage | 5 fills: $0.00, 0.02, 0.02, 0.07, 0.19 | OBSERVED | §7 |
| Broker vs vendor prices | one stop fill $1.94 beyond the vendor's 5-minute mid bar | OBSERVED, n = 1 | §7 |

## 2. Gaps

| # | Gap | Why it matters to the objective | Have | Missing |
|---|---|---|---|---|
| G1 | **Spread distribution** by session, at rollover, around releases | Cost per trade is 0.05–0.13 R at a $13 stop (B36 / B37), larger than any lift any study has measured | 13 readings | a distribution |
| G2 | **Entry slippage** (market and stop orders) | The only ASSUMED cost ($0.20) | none | requested price vs fill |
| G3 | **Exit slippage** at stop and target | Sets the loss size | 5 stop fills, 1 target fill | a distribution |
| G4 | **Intrabar order** (did the stop or the target come first inside a bar) | Decides the AMBIGUOUS outcomes; vendor mid bars missed one broker stop | none | ticks |
| G5 | **Latency, rejections, requotes** | Timing component of entry quality | none | the MT5 Journal |
| G6 | **Summer server offset** | Timestamps from late March onward | published only | an observation after the clock change |
| G7 | **Official release dates** | B36 used a time-of-day proxy | none | BLS / Federal Reserve calendars |
| G8 | **Independent bid / ask history** for 2020–2026 | Re-checking every modelled cost on history | none | Dukascopy or OANDA history |

## 3. Zero-cost acquisition plan

**Cost rule.** A route is used only after its zero-cost status for that use is established from an official source.

| Route | Fills | Cost status | Who acts | Blocked by |
|---|---|---|---|---|
| **R-A: MT5 desktop exports from the operator's own terminal**: Symbols → Ticks / Bars (M1 with spread) → Export; History → deals and orders; Toolbox → Journal | G1–G5 for the span the server keeps | free: built into the MT5 terminal the operator already has. **The broker's published terms on data export are not checked here.** | operator (raw files stay private; only aggregates are committed) | the operator's time; needs desktop MT5 (Windows / macOS) |
| **R-B: Scheduled screenshots** of the quote and Specification screens and the Journal | G1 (slowly), G5, G6 | free | operator | the operator's time; gives single readings, not distributions |
| **R-C: The operator's own manual ledger** (`quantum/manual_ledger.py`, outside production) | G2, G3 from future executions | free | operator | the operating decision is NO TRADE, so no new executions are expected |
| **R-D: The official US calendars** (BLS, Federal Reserve) | G7 | free (public government sites) | session, once `www.bls.gov` and `www.federalreserve.gov` are allowed | the environment's network settings |
| **R-E: Dukascopy ticks**, run on the operator's own computer with the existing `audit/tools/xcheck_dukascopy.py` | G4 and G8 as an **ECN proxy** (not the operator's broker) | offered without charge on Dukascopy's public historical-data page (`docs/multibot/DATA_SOURCES.md`). The repository records that its terms restrict redistribution (`xcheck-dukascopy.yml`), so only aggregates are committed. **The official terms are to be re-read before use.** | operator's PC | it refuses GitHub's cloud addresses; blocked from this session |
| **R-F: OANDA practice-account API** (`price=BA` candles, already coded in `quantum/reference.py`) | G1 and G8 as a **retail-broker proxy** | **NOT VERIFIED**: OANDA's terms for practice API data use must be read from an official source first | operator creates the token | zero-cost status unverified; the token is not set |
| **R-G: MetaApi** (already coded in `quantum/mt5.py`) | G1–G5 directly from the broker | **NOT CONFIRMED** (2026-12-08 pre-check) | — | **not approved** (operator 2026-12-09) |

**Rejected as not zero-cost:** Databento, any paid tick vendor, paid MetaApi tiers, larger GitHub runners.

## 4. Hypotheses

- **H-X1.** The spread varies by session enough to change the cost per trade by a factor of two or more: Asia $0.50 and New York close $0.80 against $0.37.
  - **Test:** from R-A ticks, the minute-sampled spread distribution by UTC hour (`audit/tools/execution_costs.py ticks`).
- **H-X2.** Vendor mid bars understate broker stop-outs.
  - **Test:** from R-A ticks, the share of broker stop touches that the vendor's 5-minute bar does not reach.
- **H-X3.** Entry slippage on market orders is below the assumed $0.20.
  - **Test:** R-A deals against the R-A tick quote at the deal time (`execution_costs.py deals --ticks`).

## 5. Limitations

- **How far back.** MT5 servers usually keep months of ticks, not years, so the broker's own costs for 2020–2025 will stay modelled.
- **Proxies.** Dukascopy and OANDA are other venues: they approximate the broker's costs and do not reproduce them.
- **Few fills.** With NO TRADE in force, no new fills are expected, so slippage can only come from the existing history.

## 6. Pending experiments (each needs the operator's action; nothing runs without approval)

1. **R-A exports, then the three tests above.** Aggregates only, compared with the modelled values in `EXECUTION_DATA_REQUIREMENTS.md` §2.
2. **R-D**, once the two hosts are allowed: compile official release dates, hash the list, commit it.
3. **R-F and R-G.** Only after their zero-cost status is established from an official source and the operator approves.
