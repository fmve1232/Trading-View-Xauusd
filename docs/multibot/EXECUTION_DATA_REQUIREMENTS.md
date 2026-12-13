# Broker identity and execution-data requirements (2026-12-08)

The operator's instruction (2026-12-08):
- continue identifying the actual broker and account type;
- keep assumed costs separate from verified costs;
- prepare the data requirements for reliable bid / ask and intrabar execution testing.

This file adds to `BROKER_VERIFICATION.md` and `DATA_SOURCES.md`.

## 1. Broker and account type: status

**Status: RESOLVED (2026-12-08). The account is FundedNext, Stellar 2-Step.**
- **Evidence.** The operator's MT5 account screen shows the account label "FundedNext-STLR 2-Step A…" (truncated on screen) and the server "FundedNext-Serve…". The login ID is not recorded.
- **Commission basis.** The account's own XAUUSD specification states the commission (section 7), so published schedules are no longer needed for the cost model.
- **What was wrong earlier.** The frozen `BROKER_VERIFICATION.md` named the firm correctly (FundedNext) and the account type wrongly: Stellar 2-Step, not "probably Stellar Instant". That record stays unchanged as B36's input; the correction is here.

The table below is the evidence as it stood before the account screen.

| Evidence | Source | Points to |
|---|---|---|
| Commission 0.0016% of the opening value, charged once | OBSERVED: the operator's MT5 history (5 positions) and the symbol specification line "Instant by deal volume, in deals: 0.0016% in USD per lot" | FundedNext's published metals rate for its Stellar models; its help article says Stellar Instant charges on the opening price |
| FundingPips metals commission | Its help centre and third-party listings: **flat per lot** ($5 standard, $7 FP Zero per one listing, $10 swap-free) | none of these is a percentage of notional, so they do not match the account's specification line |
| FundedNext Stellar Instant on cTrader's listing | third party: $7 per lot (flat) | conflicts with FundedNext's own 0.0016% page; at about $4,375 gold, 0.0016% of 100 oz is $7.00, so the two only *look* similar near that price |
| A 2026 gold prop-firm comparison | third party, affiliate: 0.0016% of the opening value for FundedNext Stellar (it says the dollar figure is its own calculation) | consistent with the account; not an official source |

**What settles it.** Any one of the following from the operator's MT5 terminal. **No balance, equity or account number is needed; redact them.**

1. **The server and company name.** It appears in Navigator → Accounts, File → Login to Trade Account, or the terminal's title bar (e.g. "<company>-Server").
2. **The header of an account statement.** History tab → right-click → Report. The first lines carry the company name and the account type; redact everything else.
3. **The XAUUSD symbol specification, in full.** Market Watch → right-click XAUUSD → Specification. It gives contract size, commission, swap, the trade and quote sessions, and stop level. Most of it is already DOCUMENTED; the full screen confirms it is the same account.

## 2. Cost inputs by category (what B36 / B37 used)

| Input | Value | Category | Used for |
|---|---|---|---|
| Commission | 0.0016% of the opening value, once | **OBSERVED** (5 positions) + DOCUMENTED (spec) | every net R |
| Spread 07:00–20:00 UTC | $0.37 | **OBSERVED**, 1 reading | every net R |
| Spread 22:00–07:00 UTC | $0.50 (median of 0.52, 0.45, 0.61, 0.49, 0.55, 0.33) | **OBSERVED**, 6 readings | every net R |
| Spread 20:00–22:00 UTC | $0.80 | **OBSERVED**, 1 reading | every net R |
| Stop slippage | $0.07 | **OBSERVED** maximum of 4 stop fills | every stop exit |
| Target fill | at the level | **OBSERVED**, 1 fill | every target exit |
| Swap | long −$1.07 / oz, short −$0.47 / oz per night, ×3 Wednesday | **DOCUMENTED** (spec) | multi-day holds |
| Contract | 100 oz; volume 0.01–50, step 0.01 | **DOCUMENTED** | sizing |
| Entry slippage on market and stop orders | $0.20 | **ASSUMED** (sensitivity $0 and $0.40) | every market / stop entry |
| Spread distribution beyond the 8 readings, spread at releases, latency, requotes, rejections | unknown | **ASSUMED / NOT MODELLED** | stated as limits |

**Rule.** A profitability statement may rest only on OBSERVED and DOCUMENTED inputs. Every ASSUMED input is named with its sensitivity.

## 3. Data needed for reliable bid / ask and intrabar execution testing

| # | Data | Where from | Fields and format | What it settles | Status |
|---|---|---|---|---|---|
| R1 | **The broker's own XAUUSD ticks** (bid and ask) | the operator's MT5: View → Symbols → Ticks → XAUUSD, a date range → Request → Export (CSV) | time in ms (server time; the offset to UTC is recorded), bid, ask, flags | real spreads by minute and around releases; which of TP or SL came first inside a 5-minute bar (the AMBIGUOUS cases); whether a limit is traded through or only touched; realistic stop-entry fills | **DATA REQUIRED** from the operator; the server usually keeps months, not years |
| R2 | **The broker's M1 bars with spread** | MT5: View → Symbols → Bars → XAUUSD, M1 → Request → Export | time, OHLC (bid), tick volume, spread in points | spread history at minute resolution over a longer span than R1 | **DATA REQUIRED** |
| R3 | **The operator's executions** | MT5 History → deals: open / close times, requested price (from the order), fill price, commission, swap | CSV; **private**: it stays outside the public repository, and only derived statistics (slippage and spread distributions) are committed | entry slippage (today ASSUMED at $0.20), stop and target slippage, rejections | **DATA REQUIRED**; append-only manual ledger (`docs/MANUAL_LEDGER.md`) when approved |
| R4 | **Dukascopy XAUUSD ticks** (bid / ask), 2020–2026 | `datafeed.dukascopy.com` (bi5 per hour) | ms ticks, bid / ask / volumes | an independent ECN bid / ask history for the whole research span (not the operator's broker: it approximates, it does not reproduce, the account's costs) | blocked from this session (network policy); reachable from GitHub Actions, which is outside the current authorisation |
| R5 | **Official US release dates** 2020–2026 (NFP, CPI, FOMC) | `www.bls.gov` news-release archives; `www.federalreserve.gov` FOMC calendars | date, time (ET), release | replaces the weekday 08:30 / Wednesday 14:00 New York proxy | blocked; the operator can add both hosts to the environment's allowed domains |
| R6 | Longer intraday DXY and US10Y | Databento (ICE DX, CME ZN), paid | 1-minute OHLCV | macro factors before 2023–24 | needs the operator's approval of a paid pull |

**Quality checks before any use** (each one recorded):
- the server-time to UTC offset, including daylight-saving changes;
- gaps and duplicate ticks;
- crossed or zero spreads;
- spread outliers around rollover (21:00–22:00 UTC) and at releases;
- the first tick after the weekly reopen;
- agreement of R1 / R2 mid prices with the Twelve Data bars the research used (the offset already measured is in Report E).

**What this data can and cannot do.**
- **It can:** replace modelled bid / ask and intrabar order with measured ones, and so tighten every net R and every AMBIGUOUS count.
- **What it would change, and what it would not.**
  - For method E the sign does not depend on the cost model: E is negative even gross, with no spread, slippage, commission or swap (B37: −0.061 R / −0.059 R a trade on validation / oos).
  - For random market entries the gross expectancy is about zero (B35: TP-first equals the no-edge rate). Their negative net R is the cost itself.
  - So measured costs would change its size, not create an edge.
- **It cannot:** turn 2020–2026 into fresh validation data. Those periods have been read. Only a registered forward record can validate a result.

## 4. Which gaps can realistically be resolved (operator decision 2026-12-08: the next work is limited to these)

| # | Gap | Resolved by | Realistic? | What it settles | What it cannot settle |
|---|---|---|---|---|---|
| G1 | Broker and account type | operator: one screenshot of the server / company name | **yes**, in minutes | which published schedule applies; the basis of the 0.0016% commission | — |
| G2 | The account's full XAUUSD specification | operator: the Specification window | **yes**, in minutes | contract, commission, swap, sessions and stop level as DOCUMENTED for this account | — |
| G3 | Actual spread by hour, at rollover and at releases | operator: R1 ticks / R2 M1 bars with spread | **yes, for the span the broker's server returns** (to be checked on export; servers often keep months, rarely years) | replaces the 8 readings with a measured distribution | spreads before the available history (2020–2025 stay modelled) |
| G4 | Commission | already OBSERVED (5 positions) + DOCUMENTED | **largely resolved**; G1 / G2 close it | — | — |
| G5 | Entry, stop and target slippage | operator: MT5 deal history, checked with `quantum/manual_ledger.py reconcile` (`docs/MANUAL_LEDGER.md`) | **partly**: only as many fills as have been traded; a few fills give a wide interval | turns the ASSUMED $0.20 into a measured figure, with its interval | a precise distribution from a handful of fills |
| G6 | Intrabar order (target or stop first inside a 5-minute bar) | R1 ticks | **yes, within the tick span** | removes AMBIGUOUS outcomes there | the read 2020–2026 history |
| G7 | An independent bid / ask history 2020–2026 | Dukascopy (R4) | **only with approval** (network host or a GitHub workflow; outside the current authorisation) | a full-span ECN proxy | the operator's broker's own fills |
| G8 | Official US release dates | R5 (`www.bls.gov`, `www.federalreserve.gov`) | **yes, if the two hosts are allowed** | replaces the time-of-day proxy | — |
| G9 | Longer intraday DXY / US10Y | R6 (Databento, paid) | **only with approval of a paid pull** | macro history before 2023–24 | — |
| G10 | Fresh validation data | time: a registered forward record | **not by any data request**; needs an approved, registered proposal | the only route to validation | — |

## 5. What to send, and how (privacy)

**Keep it out of the repository.** The repository is public. Nothing that identifies the account, its balance or its trades is committed.
- Raw files stay in this session's private scratch space and are deleted after use.
- Only derived statistics are committed, each with its source and date range. Examples: spread percentiles by UTC hour, slippage distribution, commission per lot.
- They are computed by `audit/tools/execution_costs.py` (tests: `tests/test_execution_costs.py`). It reads the standard MT5 export formats and writes aggregates only.
- The first real files are checked against the tool before any figure is used. It is evidence work, not a strategy.

**Never send** (operator safeguard, 2026-12-08):
- passwords of any kind (master, investor or broker portal);
- the login ID / account number;
- unredacted statements;
- anything beyond what the execution analysis needs.

The server and company name may be shown: it identifies the firm, not the account.

**Checklist.** Black out the login ID / account number, name, balance and equity in every item.
1. **Server and company name.** A screenshot of Navigator → Accounts, or of the File → Login window.
2. **The XAUUSD specification.** The Specification window, every field.
3. **The server clock.** The time shown in Market Watch at the moment of a screenshot, to fix the server's UTC offset.
4. **Ticks.** View → Symbols → Ticks → XAUUSD, the longest range the server returns → Export (CSV). Note the range.
5. **M1 bars.** View → Symbols → Bars → XAUUSD, M1, the longest range → Export (CSV).
6. **Deal history.** History tab, exported for the reconcile step.

Items 1–3 can be screenshots attached in the conversation. For the CSV files (4–6), attach them if the conversation accepts files; otherwise a private route is agreed first. It is never the public repository.

## 6. Order of work (operator, 2026-12-08)

The execution-data gaps are resolved before any new strategy research. Each step names what is measured and how.

| # | Step | Data | How it is measured | Category of the result |
|---|---|---|---|---|
| 1 | Exact broker and account specification | screenshots 1–2 | read and recorded | DOCUMENTED (account) |
| 2 | The broker server's UTC offset | screenshot 3, and the M1 export | the screenshot clock, cross-checked by `execution_costs.py offset`: per week, the whole-hour shift that best aligns the broker's 5-minute returns with our UTC bars, which shows clock changes | OBSERVED |
| 3 | XAUUSD spreads by session and UTC hour | tick export (and M1 bars) | `execution_costs.py ticks` / `bars`: percentiles tick-weighted and per minute; crossed and zero spreads; gaps | OBSERVED, for the exported span only |
| 4 | Real slippage on executed trades | deal history + ticks | `execution_costs.py deals`: entry fill against the last quote before it; stop and target exits against the level in MT5's deal comment ("[sl …]", "[tp …]") | OBSERVED, n = the fills traded |
| 5 | Commission against deal history | deal history | `execution_costs.py deals`: commission ÷ notional per deal, against 0.0016%, and per lot | OBSERVED |
| 6 | Observed costs separated from modelled ones | 1–5 | a table per input: the value used in B36 / B37 (OBSERVED / DOCUMENTED / ASSUMED) beside the newly observed value and its interval | — |

Nothing in this sequence is a strategy, a parameter search, a bot or a forward test. Any of those needs, after step 6, a written research proposal and the operator's approval.

## 7. Observed against modelled: running record

Section 2 stays as the record of what B36 / B37 used; those records are frozen. This section adds each new observation beside it.

**Privacy.** The operator's screenshots and every trade-level detail stay out of the repository: tickets, times, prices, P/L, balance. Only the derived figures below are committed.

### 2026-12-08: MT5 mobile History (positions, 2–7 Dec) and XAUUSD charts M5–H4

| Input | B36 / B37 used | Observed now | Category | Reading |
|---|---|---|---|---|
| **Server UTC offset** | UTC+2 (one reading, 3 Dec) | **UTC+2.** Every whole-hour offset from −12 to +12 was tested against 10 fills (2–7 Dec) and the research store's UTC 5-minute bars. At +2, 9 of 10 fills lie within $0.60 of the bar; the next best offset fits 4. The chart countdowns (M5 to H4) agree on one server clock, about 15:01 on 8 Dec. | **OBSERVED** for December | summer (US daylight-saving) offset not yet observed; `execution_costs.py offset` will show any change from M1 exports |
| **Commission** | 0.0016% of the opening value, once | 3 positions in this screenshot (2 of them after the earlier 2–3 Dec record): each commission equals 0.0016% of the opening value to the cent; none at the close | **OBSERVED**, now 7 positions | confirmed |
| **Spread 07:00–20:00 UTC** | $0.37 (1 reading) | $0.38 and $0.38 (bid / ask lines on M5 and M15, about 13:01 UTC) | **OBSERVED**, now 3 readings: 0.37, 0.38, 0.38 | consistent; still readings, not a distribution |
| **Stop slippage** | $0.07 ("maximum of 4 fills") | one new stop exit filled **$0.19** beyond the stop, at a 5-minute bar open. The other stop exit shown ($0.02) is taken to be one of the earlier four; if it is not, n = 6. | **OBSERVED**, now 5 fills: 0.00, 0.02, 0.02, 0.07, 0.19 (mean 0.06, median 0.02, max 0.19) | the model's fixed $0.07 is above the mean and below the new maximum |
| **Feed against broker** | one comparison: MT5 bids $0.29 below the vendor bar's high | 9 of 10 fills inside the vendor's 5-minute bar (±$0.60); **one stop fill $1.94 beyond the vendor bar's high** | **OBSERVED** | the broker's extremes can exceed the vendor's mid bars, so modelled intrabar outcomes on vendor bars can miss broker stops |
| Entry slippage | $0.20 ASSUMED | not measurable from these screens (no requested price) | still **ASSUMED** | needs the desktop deal export with ticks (R1, R3) |
| Asia spread; New York-close spread; target fills | $0.50; $0.80; at level | no new reading | unchanged | — |

**What this changes.**
- **The frozen B36 / B37 verdicts do not change.** Stop slippage up to $0.19 makes costs slightly higher, not lower, so every negative net R stays negative. Method E is negative even with zero costs.
- **The bots' and the ensemble's predictive-value verdicts do not depend on costs.** Their labels are the price race, not the money.
- **Still DATA REQUIRED:**
  - the server / company name and the full XAUUSD specification;
  - a spread distribution (ticks or M1 with spread);
  - entry slippage.

  The CSV exports in section 5 are functions of desktop MT5 (Windows or macOS); the mobile app is not known to offer them.

### 2026-12-08, second set: account screen, full XAUUSD specification, quote details and M1 chart (about 20:34 UTC)

**Broker and account: RESOLVED.** FundedNext, Stellar 2-Step (section 1).

**The XAUUSD specification, DOCUMENTED on the account** (the full screen, replacing the partial list in `BROKER_VERIFICATION.md`):

| Field | Value | Used by B36 / B37 |
|---|---|---|
| Exchange / sector / industry | XCCY / Commodities / Precious Metals | — |
| Digits, tick size, tick value | 2; $0.01; $1 per lot | same |
| Contract size; calculation | 100 oz; Contracts | same |
| Spread | Floating | modelled by hour (section 2) |
| Stop level | 0 | same |
| Margin and profit currency | USD | — |
| Chart mode | **by bid price**: MT5 charts and bar exports are bid prices | — |
| Execution; fill policy; orders | Market Execution; Fill or Kill, Immediate or Cancel; market, limit, stop, stop-limit, stop loss, take profit | same |
| Volume | 0.01 to 50, step 0.01 | same (50-lot cap) |
| Swap | in points: long −107.151, short −46.917 (= −$1.07 / −$0.47 per oz); Wednesday ×3, other days ×1 | same |
| Commission | "Instant by deal volume, in deals", tier 0–1000: 0.0016% in USD per lot | same (OBSERVED on 7 positions) |
| **Margin** | **Notional value; about $25,118 per lot to buy and $25,113 to sell at the time: 1/15 of notional (leverage 1:15)** | **not modelled** |
| **Quote sessions (server time, UTC+2 in December)** | Monday–Friday 01:00–24:00 = 23:00 (previous day) – 22:00 UTC | matches the daily break 22:00–23:00 UTC |
| **Trade sessions** | **Monday–Friday 01:15–24:00 = 23:15 – 22:00 UTC** | **not modelled: there are quotes but no trading from 23:00 to 23:15 UTC** |

**Spread, 20:00–22:00 UTC (New York close).** Three readings at about 20:33–20:35 UTC, all $0.80:
- the M1 chart's bid and ask lines;
- the quote details' bid and ask;
- the margin screen's buy and sell margin, ×15 / 100.

That is now 4 readings in this window (with the earlier one), all about $0.80. The day's bid and ask highs and lows each differ by $0.38. That is indicative only, not counted: the two extremes need not be the same tick.

**What this changes.**
- **Cost inputs.** Nothing changes for the frozen B36 / B37 records: commission, swap, contract, volume and stop level are as used.
- **Two constraints the B36 / B37 simulator did not model**, recorded for any future proposal:
  - **Trading opens 15 minutes after quotes.** An entry between 23:00 and 23:15 UTC (December) cannot be executed at this broker.
  - **Margin caps position size.** At 1:15 one lot needs about 1/15 of its notional, about $25,000 at $3,767. Sizes the $650 rule produces from very short stop distances (up to the 50-lot cap) are not executable on a normal account balance. Every such case in B36 / B37 was already a rare outlier inside negative results, so no verdict changes.
- **The account is a 2-Step evaluation account.** Its evaluation rules (loss limits, targets) are FundedNext's published rules. They are not verified here and are not part of the cost model.

**Status of the order of work (section 6).**

| # | Step | Status |
|---|---|---|
| 1 | Broker and account specification | **done**: FundedNext Stellar 2-Step; full specification DOCUMENTED |
| 2 | Server UTC offset | **done for December**: UTC+2 (fills and clocks). The summer offset is not yet observed. |
| 3 | Spreads by session | **readings only**: London / New York 0.37, 0.38, 0.38; New York close 0.80 ×4; Asia 6 readings (median 0.50). A distribution needs ticks or M1 with spread (desktop MT5). |
| 4 | Slippage | **stops: 5 fills** (max $0.19). **Entries: not measurable** without the requested price or ticks. |
| 5 | Commission | **done**: 0.0016% of the opening value on all 7 positions; DOCUMENTED |
| 6 | Observed against modelled | this section, kept current |

### 2026-12-08, third set: History → Deals (2–7 Dec)

- **Server offset re-fitted** with the entry fills added: 12 fills. At UTC+2, 11 lie within $0.60 of the vendor's 5-minute bar; the next best offset fits 4. **UTC+2 stands.**
- **The one fill outside is a stop on the ask, not a clock error.**
  - It is the close of a short, a buy on the ask. It lies exactly $4.00 above that short's entry six minutes earlier, which is consistent with a stop $4.00 away.
  - It sits $1.94 above the high of the vendor's mid-price bar.
  - So the broker's ask went at least about $1.7 beyond anything the vendor's mid data shows. That fits a spread widening or a broker-side quote spike.
  - **A stop can be hit at the broker when the vendor's bars never reach it.** Mid-price simulations understate such stop-outs. The stop level itself is not on this screen, so this is "consistent with", not confirmed.
- **Structure.** Every position is one entry deal and one exit deal (no partial closes); all intraday, so no swap. The collapsed deal rows show no commission or requested price.
- **Still needed to measure entry slippage and more stop slippage:**
  - the **Orders** tab, each row expanded: order type and order price; for pending orders, the requested price against the fill;
  - the **Positions** tab rows not yet expanded: their stop and target levels;
  - for market entries, the tick export from desktop MT5.

### 2026-12-12: desktop MT5 exports — M1 bars with spread (R2, partial) and ticks (R1, partial)

**Files and privacy.** Two CSV exports were received. They are kept outside the repository; only the aggregates in `docs/multibot/evidence/broker_2026-12-12/` are committed. Neither file carries an account identifier.

**What the files contain.** Both stop long before the end dates in their names. The last row of each is complete but has no line ending (corrected 12 Dec, `BROKER_REPLAY_CORRECTIONS_2026-12-12.md` C5):

| File | Contents |
|---|---|
| M1 bars | 54,839 bid bars, 28 Aug 06:55 → 26 Oct 19:28 server time |
| Ticks | 13,539 bid / ask ticks, 2 Jan 2020 06:00 → 10:28 server time (about 4.5 hours) |

The analysis is in `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md`.

| Input | Before | Observed now | Category | Reading |
|---|---|---|---|---|
| **Server UTC offset** | UTC+2 (December) | **UTC+3** in every week from 7 Sep to 19 Oct; **UTC+2** from the week of 26 Oct. Measured with `execution_costs.py offset`: 5-minute return correlation 0.74–0.83, every other offset below 0.10. | **OBSERVED** | The server follows the **European** clock change (25 Oct), not the US one (1 Nov). |
| **Daily quote window** | 01:00–24:00 server (December screen) | Every full day runs **01:00–22:59 server = 22:00–19:59 UTC**. There are **no bars 20:00–21:59 UTC**, although the market's daily break in US summer is 21:00–22:00 UTC and the research store has 20:00–20:59 UTC. | **OBSERVED** (this export) | A website signal between 20:00 and 21:59 UTC in this season had no broker quote. 25 forward-test entries had no broker quote within 2 minutes. |
| **Spread** | $0.37 (07–20 UTC), $0.50 (Asia), $0.80 (20–22 UTC); readings $0.37–0.38 at 13:00 UTC in December | M1 `<SPREAD>` field, 47,274 bars: 07–20 UTC median **$0.16** (p90 $0.24, p99 $0.30); Asia median **$0.23** (p90 $0.37); 22:00 UTC median $0.32 and 23:00 UTC median $0.36 (the reopen) | **OBSERVED** for the field | MetaTrader does not say whether this field is the bar's minimum or a point value. It is about half the December screen readings. Until a tick export of the same months exists, treat it as a lower bound. |
| Spread, 2020 ticks | — | 2 Jan 2020, 04:00–08:28 UTC: tick-weighted median $0.28 (p10 $0.25, p90 $0.30) at about $1,520; no crossed or zero quotes | **OBSERVED** (4.5 hours) | Too short, and six years earlier: it cannot settle the 2026 spread. |
| **Feed against broker** | 10–12 fills (December) | 780 forward-test entries of H2–H6: broker fill minus the website's entry, median **+$0.10** (H4 5m, p10 −$1.58, p90 +$1.25). The TP1 outcome agrees with the website's ledger in **98%** of H4 trades. | **OBSERVED** | The website's prices are usable for the forward record. Single fills can differ by $1–2. |

**Still DATA REQUIRED:**
- the full M1 export (the file stops at 26 Oct);
- a tick export (R1) for the same months, to settle the spread field;
- the deal and order export (R3), for entry slippage.

**Corrections and the full-cost results.** These are in `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md`:
- C1–C6;
- every stop / target pair with spread, commission, slippage and swap itemised;
- the $650 sizing check;
- the reproducibility record.

### Status of the order of work (section 6) as of 12 Dec 2026 (supersedes the 8 Dec status table above for steps 2–6)

| # | Step | Status | What is still missing |
|---|---|---|---|
| 1 | Broker and account specification | **done** (8 Dec): FundedNext Stellar 2-Step, full XAUUSD specification DOCUMENTED | — |
| 2 | Server UTC offset | **done**: UTC+3 from 7 Sep to 19 Oct, UTC+2 from 26 Oct (the European clock change), from the M1 export with `execution_costs.py offset` (correlation 0.74–0.83); UTC+2 in December (fills) | 28 Aug – 6 Sep: no reference bars to measure against, so those rows are excluded |
| 3 | Spreads by session and hour | **partly done**: the M1 spread field over 47,274 bars (7 Sep – 26 Oct) is measured. Tick spreads exist only for 2 Jan 2020 (4.5 h). | a tick export of the same months, to learn whether the field is a minimum (it reads about half the December screen readings); no bars at 20:00–21:59 UTC, so the New York-close spread is unmeasured |
| 4 | Slippage on executed trades | **stops: 5 fills** (mean $0.06, max $0.19). **Entries: not measured.** | the deal and order export (R3) with requested prices; matching ticks |
| 5 | Commission against deal history | **done** (8 Dec): 0.0016% of the opening value on 7 positions | — |
| 6 | Observed against modelled | **this section**, and the table below | — |

### Cost inputs: measured against assumed (12 Dec 2026)

| Input | Value used in the full-cost results | Category | Source | Measured alternative / sensitivity |
|---|---|---|---|---|
| Spread | inside the broker's quotes: ask = bid + the M1 spread field. Median $0.16 (07–20 UTC), $0.23 (Asia), $0.32–0.36 (22–23 UTC) | **OBSERVED** (the field; definition unverified) | M1 export, 7 Sep – 26 Oct | December screen readings $0.37–0.38 (07–20 UTC), $0.50 (Asia), $0.80 (20–22 UTC). With them, about $0.23 per oz per trade worse (corrections report, section 2) |
| Spread 20:00–22:00 UTC | not applicable (no bars) | **NOT MEASURED** | — | $0.80 (December readings) |
| Commission | 0.0016% of the fill, once | **OBSERVED** (7 positions) + DOCUMENTED | deals, specification | — |
| Entry slippage | $0.20 per market entry | **ASSUMED** | cost model (section 2) | sensitivity $0 / $0.40; needs R3 |
| Stop slippage | $0.07 per stop exit | **OBSERVED** (5 fills: 0.00, 0.02, 0.02, 0.07, 0.19) | MT5 history | — |
| Target fill | at the level | **OBSERVED** (1 fill) | MT5 history | — |
| Swap | −$1.07 long / −$0.47 short per oz per night, Wednesday ×3, for the nights actually held | **DOCUMENTED** | specification | — |
| Server clock | UTC+3 / UTC+2 by week | **OBSERVED** | M1 export | — |
| Lot size | floor(650 / (100 × (S + commission + $0.07)) / 0.01) × 0.01 | **REGISTERED** rule | `qpee_formulas.lots` | risk $541–649, not $650, after rounding |

**Rule (section 2).** A profitability statement may rest only on OBSERVED and DOCUMENTED inputs. The full-cost results include ASSUMED entry slippage. Setting it to 0 adds $0.20 per oz per trade:
- three cells (+$20 with a $5, $8 or $10 stop) move from reliably negative to indistinguishable from 0 under at least one interval method;
- **no cell's interval becomes entirely positive.**

So the conclusion, no validated edge, does not depend on the assumption. Only the label "reliably negative" of those three cells does.

## 8. What could be collected without the operator's hands (operator, 2026-12-08: "collect everything from the available data")

| Source | Result (checked 2026-12-08) | Category |
|---|---|---|
| Production OANDA reference feed (`quantum/reference.py`, bid / ask candles) | **not running**: the 20:49 UTC site run logs "OANDA_API_TOKEN not set" | — |
| Production MT5 broker feed (`quantum/mt5.py`, MetaApi, investor read-only) | **not running**: the token secret exists, the account-ID secret is empty ("not set"). No `MT5_*` series in the market-data branch, so no broker candles, spreads or ticks were ever stored | — |
| Dukascopy ticks | blocked from this session; refuses GitHub's cloud addresses (`xcheck-dukascopy.yml`) | — |
| Twelve Data | mid prices only (used for the server-offset fit) | OBSERVED (vendor) |
| FundedNext help centre, article 8019672 | **server GMT+3 while US daylight saving is in effect, GMT+2 otherwise**; switch dates not stated | **PUBLISHED**; consistent with the OBSERVED UTC+2 in December |
| FundedNext XAUUSD spread | no official figure found | — |
| Third parties on FundedNext spreads | a forum report of a spread frozen at 60 points ($0.60) on a Stellar 2-Step account; a review site's "10–20 cents in London / New York", contradicted by the account's own readings of $0.37–0.38 | **ANECDOTAL**, not used |

**Not obtainable without the account itself.** Order requested prices, stop and target levels, and the broker's tick / M1 history exist only inside the operator's MT5 account. The routes are:
1. **The operator's screenshots / desktop exports** (sections 5–7).
2. **MetaApi.** The production code already stores the broker's candles with spread, and the latest bid / ask, on every run once an account ID is set. That needs the operator to connect the account at MetaApi with the investor (read-only) password, never through this project. It also changes what production records, so it needs the operator's approval.
3. **A read-only probe of the existing MetaApi token**, to see whether an account is already connected there. The permission system refused it without the operator's explicit permission; it was not run and its files were deleted.

## 9. Technical specification for future execution-data collection (prompt Part 4; NOT STARTED: needs separate authorisation)

**One record per order.** It is kept privately, outside the public repository. Only aggregates are committed.

| Field | Definition | Source (zero cost) |
|---|---|---|
| `decision_utc_ms` | the time the signal was decided (bar close), in UTC milliseconds | the research or engine record |
| `decision_bid`, `decision_ask`, `decision_spread` | the broker quote at the decision time | the tick export (R-A): the last tick at or before the decision |
| `order_type` | market / limit / stop / stop-limit | the MT5 order history |
| `requested_price` | the order's price (pending) or the quote at send (market) | order history; the Journal for market orders |
| `sl_at_placement`, `tp_at_placement` | the levels sent with the order | order history |
| `send_server_ms`, `fill_server_ms`, `server_utc_offset_h` | broker server times and the offset in force (UTC+2 winter / UTC+3 summer, observed) | the Journal; deal history; offset per `execution_costs.py offset` |
| `fill_price`, `fill_spread` | the deal price and the spread at the fill | deal history; tick export |
| `entry_slippage` | signed, adverse positive: buy = fill − ask at send; sell = bid at send − fill | derived |
| `latency_ms` | fill − send | the Journal |
| `rejections`, `requotes` | return codes and count | the Journal |
| `exit_reason`, `exit_price`, `exit_vs_level` | SL / TP / manual; exit fill vs the level (adverse positive) | deal history (comment "[sl …]" / "[tp …]") |
| `commission`, `swap` | as charged | deal history |
| `tick_window` | bid / ask ticks from 60 s before the decision to the exit | the tick export; kept privately, never committed |

**Integrity checks.**
- UTC offset verified per week.
- Duplicate deals and in / out pairing checked.
- Commission recomputed as 0.0016% of the opening value.
- Crossed or zero spreads flagged.
- Ticks around the weekly reopen and the 23:00–23:15 UTC no-trading window flagged.

**Aggregates committed.**
- Spread percentiles by UTC hour and session.
- Slippage distributions (entry, stop, target).
- Latency percentiles.
- Rejection rate.
- The share of broker stop touches not reached by the vendor's bars.

**Tool.** `audit/tools/execution_costs.py` (tested; aggregates only).
