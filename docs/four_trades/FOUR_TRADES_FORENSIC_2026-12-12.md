# The four winning trades of 11 December 2026: forensic report

**Trade date: Friday 11 December 2026.** All four trades were on Friday 11 Dec in Pakistan time (PKT, UTC+5), in the broker's MT5 server time (UTC+2) and in the market's trading day, which starts at 17:00 New York. Trade 1's entry was 04:45 PKT, i.e. 23:45 UTC on 10 Dec. Saturday 12 Dec had no trading: gold's last bar of the week closed at 22:00 UTC on 11 Dec (03:00 PKT on 12 Dec). Where 12 Dec appears below, it is the day the analysis was done, never a trade date.

**Directive:** "XAUUSD QUANTUM — Four Winning Trades Deep Forensic Research & High-Probability Entry Engine" (operator; received on Saturday 12 Dec 2026, after the trading week had closed).

**Scope of this report.** It covers the directive's first action and its twelve deliverables as far as the recorded data allows. It is a read-only diagnosis:

- no rule, threshold or parameter was chosen, and nothing was traded;
- production, alerts, the freeze key, the Pine files and the B36 / B37 records are unchanged;
- the candidate condition found (room to the next level) was then tested, with the other conditions of the four trades, by the walk-forward study F4-WF on the operator's instruction of 13 Dec (`F4WF_RESULTS.md`).

**Correction, 13 Dec 2026.** The first version compared each event with random entries of **its own trading day** and direction.

- That benchmark is biased. It uses the day's own path: a breakout marks a day already moving its way, and a sweep reversal the opposite.
- On a driftless random walk it moved breakouts by about −13 points and sweeps by about +12 (`research/registrations/F4-WF.json`, amendment 1).
- §3.1 and §6 now use random entries of the same **calendar month** and direction, which is unbiased on the random walk. The day-matched figures stay in the evidence file under `same_day_biased`.
- The +9.3-point current-day-sweep figure of the first version was an artefact of that bias. Corrected, it is 0.0 [−10.3, +12.2], and the second candidate (H2) is withdrawn.

**Labels.** Each finding carries one of four labels:

- **[FACT]**: verified against recorded data;
- **[STAT]**: a statistical finding, with its sample and interval;
- **[HYPOTHESIS]**: a research hypothesis, not validated;
- **[ASSUMPTION]**: an unverified assumption.

## Sources

| What | Where | Version |
|---|---|---|
| Gold 5m / 15m bars (Twelve Data XAU/USD, mid) | `market-data` branch | commit `cf7d583b`, saved after Friday 11 Dec's close (02:49 UTC on 12 Dec) |
| Gold futures 5m with volume (GC=F), silver futures (SI=F), EURUSD, S&P 500 (5m); DXY, US 10-year (60m) | same | same |
| The website's live sweep / breakout records and phone delivery log | same (`outcomes/`, `alerts_delivery.json`) | same |
| The website's forward-test trades (H2–H6) | `forward-ledger` branch | commit `6a2521f3` |
| NFP / CPI / FOMC dates | `quantum/news_calendar.py` | as published 22 Oct 2026; covers only these three releases |
| Ten-year tick results for the same event classes | `docs/qpee/LB1_RESULTS.md`, `docs/qpee/NR1_RESULTS.md` | committed |

**Tool and evidence.**

- Tool: `audit/tools/four_trades_forensic.py` (SHA-256 prefix `4ea2447830726cf2`, recorded in the evidence).
- Evidence: `docs/four_trades/evidence/forensic.json` (`5d91a83811b71012`), aggregates only.
- Test: `tests/test_four_trades.py`.
  - It checks that every entry-time feature is identical when the bars after the entry are removed.
  - A planted future read in four places made it fail; one other planted change was not a future read and passed, as it should.

**Measurement, identical for every entry in this report.**

- **Entry:** the open of the first 5-minute bar after the signal 15m bar closes.
- **Race:** a $13 stop against +$10 / +$15 / +$20 on 5-minute highs and lows, for up to 24 market hours.
- **Ties:** if the stop and the target fall in the same 5-minute bar, the stop counts.
- **Span:** 15 Sep – 11 Dec 2026, 64 trading days.

## 1. The four trades, verified

**What they are [FACT].**

- They are not website alerts. I found them after the market had closed, by running the registered QPEE-LB1 / QPEE-NR1 research detectors, unchanged, on Friday 11 Dec's recorded bars.
- They were picked from a day the operator chose because it looked good on the chart. That selection is the first source of hindsight bias, and nothing below removes it.

| # | Signal close (PKT) | Event | Signal 15m bar O / H / L / C | Entry | +10 / +15 / +20 | Minutes to each | Worst move against before +20 |
|---|---|---|---|---|---|---|---|
| 1 | 11 Dec 04:45 | Close below the previous day's low 3,681.98 | 3,682.95 / 3,683.59 / 3,672.88 / 3,673.45 | SELL 3,674.72 | won / won / won | 20 / 40 / 130 | $8.25 |
| 2 | 09:15 | Wick below the day's low 3,642.85, close back above | 3,648.83 / 3,648.83 / 3,642.59 / 3,647.52 | BUY 3,647.27 | won / won / won | 50 / 150 / 155 | $1.23 |
| 3 | 13:00 | Close above the Asia high 3,689.76 | 3,687.62 / 3,700.74 / 3,685.41 / 3,699.23 | BUY 3,696.11 | won / won / won | 5 / 10 / 55 | $0.00 |
| 4 | 16:15 | Wick above the day's high 3,733.71, close back below | 3,728.94 / 3,735.11 / 3,728.56 / 3,732.95 | SELL 3,733.08 | won / won / won | 90 / 105 / 110 | $6.44 |

**Checks [FACT].**

- The entry prices and outcomes match my first reply on these trades exactly.
- The same race on gold futures (GC=F, a second source) also reaches +$20 first on all four.
- The operator's MT5 export ends on 26 Oct, so the four cannot be checked on broker bid / ask prices [ASSUMPTION: the broker's prices would give the same outcome].

**Execution delay [FACT].**

- Entered 5 minutes later, trade 1 still reaches +$10 but hits the stop before +$15 and +$20.
- Entered 15 minutes later, trade 1 loses at all three targets.
- Trades 2–4 win at both delays.
- The website's 15-minute alert path delivers a median 244 s (4 min) after the bar close (§8), so a 5-minute delay is the realistic case for those alerts.

**Money, at the registered $650 sizing [FACT].**

- Each trade is 0.49 lot.
- The net result at +$20 after FundedNext costs is +$942, +$943, +$949 and +$948.

**Did the website alert them? [FACT]** Each setup appears in the live records, in the website's own definitions:

| # | Live record | Its own result |
|---|---|---|
| 1 | 15m and 30m breakout of the same previous-day low (3,681.98), same bar | +$10 / +$15 / +$20 reached. A "FAILED" stage (a later close back above the level) was also logged. |
| 2 | Sweep of the 1-hour swing low 3,642.85, same bar | +$20 reached |
| 3 | 15m / 30m / 1h breakout of the Asia high, **one bar earlier** | +$20 reached. Its Asia high is 3,682.97, not 3,689.76: the live and research Asia windows differ. |
| 4 | Sweep of the 1-hour swing high 3,733.71, same bar | **FAILED**: its stop sits at the sweep wick, which was traded 30 minutes later. The research race's $13 stop was not reached. |

## 2. Market state at each entry (only what was known at the signal close)

The features use bars closed by the signal bar's close. Where a feature has a direction, it is signed to the trade, so "with" means it agrees with the trade.

| Feature | 1 SELL PDL break | 2 BUY day-low sweep | 3 BUY Asia-high break | 4 SELL day-high sweep | Median of the class's losers |
|---|---|---|---|---|---|
| Session (UTC hour) | Asia (23) | Asia (04) | London open (07) | London (11) | — |
| 15m ATR, × its 20-day median | $4.8, 0.54× | $11.4, 1.28× | $9.1, 1.02× | $9.4, 1.05× | about 1.0× |
| 1h trend (EMA 20 vs 50) | with | against | against | with | — |
| 4h trend | against | with | with | against | — |
| 15m structure (last break of a swing) | with (broke on this bar) | against | with | against | — |
| Signal bar body / ATR | 1.99 | 0.11 | 1.27 | 0.43 | 1.88 / 0.40 / 0.97 / 0.40 |
| Move in the trade's direction over the previous 4 h | +$27 | −$18 | +$50 | −$59 | +$24 / −$13 / +$19 / −$13 |
| Position in the day's range (0 = adverse extreme, 1 = far extreme) | 0.97 | 0.11 | 0.97 | 0.02 | — |
| Day's range so far / 20-day average | 0.15 | 0.42 | 0.52 | 0.83 | 0.48 / 0.62 / 0.49 / 0.62 |
| Room to the next known opposing level | $42.4 | $34.5 | $21.1 | $12.6 | $12.1 / $11.0 / $8.4 / $11.0 |
| Earlier pivots within $1.50 of the level (equal highs / lows) | 1 | 1 | 1 | 3 | 1 |
| Fair-value gap in the trade's direction | no | no | yes | no | — |
| Gold-futures volume, × same-time 20-day median | 1.42× | 0.90× | 2.52× | 1.21× | 2.11 / 1.37 / 1.39 / 1.37 |
| Gold futures vs their day VWAP, ATR, signed | +1.5 | −1.5 | +3.9 | −5.3 (far above VWAP, selling) | — |
| DXY in the previous hour | flat | +0.03% (against) | −0.27% (with) | +0.03% (with) | — |
| EURUSD in the previous hour | flat | −0.05% (against) | +0.28% (with) | −0.13% (with) | — |
| Silver in the previous hour | no data | +0.21% (with) | +1.03% (with) | +0.44% (against) | — |
| Nearest NFP / CPI / FOMC | 615 min after CPI (10 Dec) | 885 min after | 1,110 min after | 1,305 min after | — |

**Known only afterwards [FACT].**

- The hourly swing low of 09:00 PKT and swing high of 16:00 PKT became confirmed swings five hours later.
- That the sweeps "held", and that the breakouts did not come back, was also known only afterwards.
- None of these enters the features above.

**Economic calendar [FACT].**

- 11 Dec had no NFP, CPI or FOMC. CPI was 10 Dec 08:30 New York; FOMC was 9 Dec.
- Other US releases are not in the project's calendar, so whether one fell near these entries is **unknown** [ASSUMPTION: none mattered].

## 3. Winners against losers

### 3.1 The same rules on all 64 days [STAT]

- The detectors gave 396 events. 53 of them were a second label on the same bar and direction, i.e. the same trade, so there are **343 unique entries**.
- My first reply's "396 events" counted those 53 twice. Its rates (55.3 / 45.9 / 42.6%) are replaced by the ones below.

| Target before −$13 | 343 entries | Random entries, every 15m both ways (12,338) | Event minus random, same month and direction [95% day-cluster CI] |
|---|---|---|---|
| +$10 | 56.3% [51.0, 61.5] | 56.4% | −0.5 points [−5.6, +4.3] |
| +$15 | 47.2% [41.9, 52.5] | 46.0% | +0.7 [−5.4, +6.5] |
| +$20 | 43.7% [38.5, 49.0] | 39.1% | +4.1 [−1.4, +9.6], p 0.15 |

- No target differs from random. At +$20 the events lean positive, but the interval includes 0.
- The period mattered: gold fell, and a random SELL reached +$20 first 44.2% of the time against 34.0% for a random BUY.
- At +$20, 1 of the 64 days had every event win (11 Dec), and 4 days had every event lose.

**By class [STAT].**

- The rates carry a 95% Wilson interval; random is 56.4% at +$10 and 39.1% at +$20.
- The "vs random" columns compare each entry with random entries of the same calendar month and direction (95% day-cluster CI, Holm over the 8 classes with 15 or more entries).
- Previous-week and previous-month levels (14 entries in all) are left out of the table; they are in the evidence file.

| Class | Entries | +$10 | +$10 vs random | +$20 | +$20 vs random |
|---|---|---|---|---|---|
| Break of the current day's high / low | 66 | 61.5% of 65 | +4.7 [−7.7, +17.5] | 53.8% [41.9, 65.4] | +14.3 [+1.3, +27.6] |
| Break of the Asia high / low | 18 | 61.1% | +3.5 [−16.8, +24.2] | 55.6% [33.7, 75.4] | +15.9 [−5.0, +37.2] |
| Break of the London high / low | 29 | 58.6% | +0.2 [−15.5, +16.3] | 44.8% [28.4, 62.5] | +3.0 [−12.9, +22.0] |
| Break of the previous day's high / low | 36 | 55.6% | −1.6 [−19.3, +15.9] | 37.1% [23.2, 53.7] | −3.2 [−18.7, +14.0] |
| Break of a 1-hour swing | 42 | 47.6% | −9.4 [−24.3, +5.5] | 35.7% [23.0, 50.8] | −4.1 [−18.1, +10.6] |
| Sweep of the current day's high / low | 90 | 51.7% of 89 | −4.3 [−14.4, +6.3] | 38.6% [29.1, 49.1] | 0.0 [−10.3, +12.2] |
| Sweep of the previous day's high / low | 21 | 52.4% | −2.1 [−22.4, +18.1] | 38.1% [20.8, 59.1] | +0.6 [−18.8, +21.3] |
| Sweep of a 1-hour swing | 27 | 63.0% | +5.1 [−12.2, +21.3] | 44.4% [27.6, 62.7] | +3.4 [−14.2, +21.1] |

**What the class table shows.**

- No class differs from random after Holm; the smallest Holm p is 0.27.
- Current-day breakouts at +$20 are the closest to a positive result: +14.3 points [+1.3, +27.6], raw p 0.034, Holm 0.27. QPEE-NR1 found the same class at random on ten years of ticks. F4-WF tests breakouts (S1, which includes this class) on 2020–2026.
- Current-day sweeps, the class of trades 2 and 4, are exactly at random at +$20 (0.0 points).

Over ten years of ticks the same classes were tested with registered stops, matched random entries and costs:

- Previous-day / week / month breakouts did **worse** than random in 2018–2019 (−9.1 points [−16.8, −1.6] at +$15).
- Current-day sweeps were at random in 2016–2017 (25.5% vs 24.9%).
- Asia, London and current-day breakouts failed in 2016–2017.
- No class passed (`docs/qpee/LB1_RESULTS.md`, `NR1_RESULTS.md`).

### 3.2 The closest losing counterparts [STAT]

For each winner, these are the three same-class events nearest on hour, volatility, recent move, body, position in range, room, 1h trend and structure that hit the stop before +$20:

| Winner | Nearest losers (UTC) | Their best move before the stop |
|---|---|---|
| 1 SELL PDL break | 15 Oct 19:45 BUY PDH; 29 Sep 23:45 BUY PDH; 23 Sep 13:30 SELL PDL | $4.26; $1.88; $19.01 (reached +$15, missed +$20 by $0.99) |
| 2 BUY day-low sweep | 16 Nov 05:00 BUY; 16 Nov 03:30 BUY; 1 Dec 08:00 SELL | $9.06; $7.57; $0.00 |
| 3 BUY Asia-high break | 4 Dec 07:00 SELL; 8 Dec 13:15 SELL; 24 Nov 08:15 SELL | $7.33; $5.50; $3.37 |
| 4 SELL day-high sweep | 19 Oct 14:45 BUY; 10 Nov 13:15 BUY; 12 Oct 07:45 BUY | $5.65; $0.00; $0.79 |

**What differs.**

- The losers share the winners' session, trend and structure labels; the near matches were chosen on those.
- The one visible difference is **room to the next opposing level**. Winners 1–3 had $42, $34 and $21. Their nearest losers mostly had $2–$15.
- Winner 4 had only $12.6 and still won, so the difference is not universal.

### 3.3 Every feature, tested [STAT]

**Method.**

- 42 features were tested: the table in §2 plus 15m EMAs, Bollinger position, RSI, slopes, four session dummies, minutes to news and S&P / gold futures 1h.
- Each was tested at +$10 and +$20, for all entries, sweeps only and breakouts only.
- Statistics: AUC of winners against losers, a day-cluster bootstrap, and Holm within each table.

**Results.**

- **One result survives Holm in one of the six tables.** Among sweeps at +$20, a 15m structure **with** the trade did worse: 4 of 21 (19%) against 54 of 121 (45%), Holm p 0.042. It is not robust:
  - The "with" group has 21 trades.
  - The advantage of the "against" group comes from SELL sweeps during a falling month: 58.2% against 44.2% for random sells.
  - BUY sweeps against structure won 33.3%, the same as random buys (34.0%).
  - Across all six tables (252 tests) it would not survive correction.
- **Chronological check, fixed in the code before the run.**
  - On the first 32 days, no feature passed Holm. The three with the largest AUC were taken instead: S&P 500 1h, US 10-year 1h and EURUSD 1h.
  - On the last 32 days **all three reversed direction** (AUC 0.24 → 0.63, 0.37 → 0.63, 0.37 → 0.58). That is what noise looks like.
- **The website's own forward trades.** 3,371 H2–H6 trades from the same span were re-raced on the same geometry:
  - +$10 56.9% (random 56.4%); +$20 39.4% (39.1%);
  - no feature has a Holm p below 1.0.
- **The website's live alerts, re-raced on the same geometry:**
  - 98 live sweeps: +$10 43.9%, +$20 27.6%, below random;
  - 142 confirmed 15m breakouts: 55.9% / 41.5%, at random;
  - 30m / 1h / 4h confirmed breakouts: +$10 47.5–47.8%, below random.

**Macro, as it actually behaved [STAT]** (hourly changes over the 64 days):

| Series | Same-hour correlation with gold | Previous hour → gold's next hour |
|---|---|---|
| DXY | −0.34 | −0.02 |
| EURUSD | +0.33 | +0.03 |
| Silver futures | +0.84 | −0.03 |
| Gold futures | +0.97 | −0.04 |
| S&P 500 (New York hours) | +0.27 | +0.02 |
| US 10-year yield (442 hours of data) | −0.04 | +0.02 |

The conventional relationships hold within the same hour, but none of these series leads gold by an hour. A macro "confirmation" therefore describes the move as it happens; it does not forecast it.

### 3.4 The answer to the directive's question

**"What was objectively different immediately before the four winning entries?"**

- Nothing that also separates winners from losers across the 343 entries, the 3,371 forward trades or the live alerts.
- The four had very different states: two with the 1-hour trend and two against, one quiet and three volatile, one with a dollar move behind it and three without. That is how a sample of winners from a coin-flip process looks.
- Room to the next opposing level is the only measured condition that the winners mostly shared and their nearest losers mostly lacked (§6). It is a hypothesis.

## 4. Common factors

| Factor | Shared by all four? | Status |
|---|---|---|
| At a liquidity level (previous day, Asia, current day) | yes, by construction | [FACT]; not predictive: the events as a group are at random (§3.1) |
| No NFP / CPI / FOMC within 10 hours | yes | [FACT]; news within 2 h was worse (1 of 11 at +$20), too few to use |
| Room to the next opposing level of $20 or more | 3 of 4 | [HYPOTHESIS], §6 |
| 1h / 4h trend, 15m structure, FVG, volume, VWAP, DXY / EURUSD / silver | no; each splits 2–2 or 3–1 | [STAT] not predictive (§3.3) |
| Time of day | Asia ×2, London ×2; none in New York | [STAT] session does not change the random rate (38–40% at +$20 in every session) |

## 5. Setup classes

| # | Class | Mechanism | Ten-year record for the class |
|---|---|---|---|
| 1 | Breakout continuation (previous-day low) | close beyond a prior-day level, Asia session, with the 1h trend | worse than random in 2018–2019 |
| 3 | Breakout continuation (Asia high) | London-open expansion with a broad dollar move | NR1 breakout family: FAIL in 2016–2017 |
| 2 | Liquidity sweep and reclaim (day low) | against the 1h trend, after an $18 fall | current-day sweeps at random |
| 4 | Liquidity sweep and rejection (day high) | after a $59 rally, three equal highs, far above VWAP | current-day sweeps at random |

- **Sweep followed by a market-structure shift:** not represented. Neither sweep had a 15m break of structure on its bar.
- **Breakout and retest:** not represented. All four entries were immediate.
- **Breakout and retest on ten-year data:** QPEE-NR1 tested limit entries at seven pullback depths and waits of 15 / 30 / 60 minutes for no retest. All failed in validation.

## 6. Candidate entry conditions

**One candidate, a [HYPOTHESIS].**

> A sweep or a breakout of a liquidity level reaches +$10 before −$13 more often when the next known opposing level (previous day / week high or low, the day's high or low so far, Asia or London range, a 1-hour swing of the last 7 days) is at least $20 away.

| In-sample, 64 days, +$10 | Room ≥ $20 | Room < $20 |
|---|---|---|
| All entries | **65.5%** of 119 [56.6, 73.5] | 51.4% of 222 |
| BUY | 62.3% of 53 | 45.6% of 114 |
| SELL | 68.2% of 66 | 57.4% of 108 |
| First 32 days | 58.7% of 46 | 55.0% of 129 |
| Last 32 days | 69.9% of 73 | 46.2% of 93 |
| **Random entries, same split** | 54.0% of 2,057 | 56.9% of 9,944 |

**Why it is only a hypothesis.**

- It was chosen after reading the results.
- Its Holm-adjusted p is 0.42 (raw bootstrap p 0.01).
- It is weak in the first half.
- At its lower bound (56.6%) it does not cover costs even at zero spread. At +$10 / −$13 with FundedNext costs the break-even rate is about 59.4%.

**What supports testing it.**

- It points the same way for buys and sells.
- It does **not** help random entries, so it is specific to these events.
- The mechanism is the one the directive names: enough room to the next opposing liquidity level.

**Why it is not 90%.**

- Even in-sample, on the period it was chosen from, it is 65.5% [56.6, 73.5] at +$10.
- At +$20 it is 51.3% [42.3, 60.2].

**The second candidate of the first version is withdrawn.** It rested on the biased same-day comparison; with month matching, current-day sweeps at +$20 are 0.0 points [−10.3, +12.2] from random (see the correction at the top).

**The structure pattern of §3.3 is not proposed.** It disappears for buys and matches the period's downward drift.

**Template for the candidate** (fields the directive asks for). It is NOT VALIDATED and not for trading:

| Field | Value |
|---|---|
| Required | a registered LB1 / NR1 event (sweep or breakout) on a closed 15m bar; room to the next known opposing level ≥ $20 |
| Confirmation | none beyond the closed bar (the tested form) |
| Entry trigger | the 15m close |
| Entry price | market at the next 5-minute open (tested); with the measured alert delay, about 5 minutes later |
| Stop | $13 from the fill |
| Targets | +$10 (decides), +$15 / +$20 reported |
| Invalidation | stop hit; 24 market hours |
| Maximum spread | total cost per oz ≤ about $2.0 at the in-sample rate; **none** at its lower bound |
| Maximum delay | not established. Across all entries, net R at +$20 falls from +0.036 to +0.011 (5 min) and +0.003 (15 min). |
| Reject when | room < $20; NFP / CPI / FOMC within 2 h (1 of 11 won); and, until validated, **always**: NO VALIDATED EDGE = NO TRADE |

## 7. Backtest and out-of-sample results

- **No out-of-sample result exists for any candidate [FACT].**
- The chronological split (§3.3) found no stable feature.
- The ten-year tick studies already rejected each event class on unseen years.
- 2018–2019 was the last unread HistData period.
- The Twelve Data 5m history of 2020–2026 has been read by earlier studies (QPEE-A, B33, B36). It can **reject** a new hypothesis but cannot validate one.
- Data recorded after 11 Dec 2026 is the only unseen data.
- The walk-forward test of all four setups, the room condition included, is F4-WF: `F4WF_RESULTS.md`.

## 8. Net performance after costs, and alert quality

**Sizing [FACT].**

- The registered rule (stop + commission + stop slippage) gives **0.49 lot** at $3,700.
- At the stop, with the modelled $0.38 spread paid on top, the loss is **$662**, above the $650 limit "including costs".
- 0.47 lot keeps it at $635.
- Whether the $13 is measured on the price the stop triggers on (bid for a long) decides which applies. This is **unresolved** and listed in §11.

**All 343 entries, traded every time at $650 sizing** (net R per trade, 95% day-cluster CI; the 3-day block CI is the same to ±0.01) [STAT]:

| Target | FundedNext (commission OBSERVED, spread MODEL, entry slip ASSUMED $0.20, stop slip $0.07, swap) | FundingPips scenario ($5 / lot per side, UNVERIFIED) | FundedNext, spread × 2 | Longest losing run | Worst drawdown |
|---|---|---|---|---|---|
| +$10 | −0.067 R [−0.156, +0.020] | −0.070 | −0.104 [−0.192, −0.016] | 7 | $21,267 |
| +$15 | −0.051 R [−0.178, +0.076] | −0.054 | −0.088 | 11 | $23,879 |
| +$20 | +0.036 R [−0.102, +0.174] | +0.034 | −0.000 | 11 | $14,707 |
| +$20, entered 5 min later | +0.011 R [−0.127, +0.148] | — | — | 16 | $15,215 |
| +$20, entered 15 min later | +0.003 R [−0.117, +0.120] | — | — | 10 | $19,695 |
| Random entries, +$20 | −0.078 R [−0.100, −0.057] | — | — | 53 | — |

Every event interval includes 0. A $20 price move is **not** a $20 profit: a win at +$20 nets about **$949** on 0.49 lot, and a loss about **$662**.

**Alert quality (live delivery log, 26 Nov – 11 Dec, 1,000 messages) [FACT].**

- **Delivery:**
  - 984 accepted by ntfy (phone delivery cannot be verified from the server);
  - 8 failed after retry and 8 failed to send (1.6%);
  - 6 of 1,162 event keys were sent more than once (0.5%).
- **Delay:**
  - from the bar close that triggers a stage to the send: median **244 s**, 90th percentile 273 s, maximum 810 s;
  - this is the 15-minute pipeline; the fast lane's sweep alerts are sent within seconds and are not in this log.
- **Direction and outcome:** live sweeps were below random and live breakouts at or below random on the uniform race (§3.3).
- **Entry prices:** alerts quote the confirmation close. With the measured delay, the executable price is about four minutes later. The 5-minute-delay rows above measure that.

## 9. Real-time alert design

The directive's three states map onto the evidence as follows:

- **VALID SIGNAL:** none possible today. No setup belongs to a validated strategy.
- **WATCHLIST:** the live sweep and breakout alerts already report levels and stages. They are labelled as information, not signals, and that is correct.
- **NO VALID SIGNAL = NO TRADE:** the current state for every setup.

If a candidate passes a registered test, the alert would carry:

- the class, direction, entry and $13 stop;
- +$10 / +$15 / +$20;
- the room to the next level;
- costs at the account's spread;
- the measured rate with its interval and sample;
- an expiry.

No such alert is proposed before that.

## 10. Files that would change

**None now.** Nothing in production, the site, the fast lane, the alerts or the Pine files is changed or proposed for change.

Only after a passed registered test **and** a pre-registration amendment approved by the operator, the display-only alert text would change in:

- `quantum/sweeps.py`;
- `quantum/breakouts.py`;
- `fastlane/sweep.js`;
- `site/app.js`.

## 11. Limitations and open questions

1. **Selection.** The four were picked from a day chosen on the chart; the candidate of §6 was picked after reading the results.
2. **One regime.** The 64 days are one falling-price regime. Random sells beat random buys by 10 points at +$20, so any feature correlated with selling looks predictive.
3. **Price source.** Twelve Data mid prices, not broker bid / ask. The MT5 export ends 26 Oct; ticks and deals are still missing (`docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`).
4. **Resolution.** 5-minute bars; 2 ties counted as stops.
5. **Coverage gaps.**
   - Spot gold has no volume; futures volume stands in.
   - The US 10-year has 442 hours of data, and the S&P 500 covers New York hours only.
   - The calendar covers NFP / CPI / FOMC only.
6. **Definitions.** The live trackers and the research detectors define the Asia window differently.
7. **Costs.** FundingPips costs are UNVERIFIED and no FundingPips execution exists in the project. The FundedNext spread is a model.
8. **Overlap.** Events overlap: the drawdown figures assume every event is traded.
9. **Sizing.** The $650 sizing question in §8 is open.

## 12. Final recommendation

- **No deployment. NO VALIDATED EDGE = NO TRADE stands.**
- **90% is not achieved and not supported.** The best cell, chosen in-sample, is 65.5% at +$10 with a lower bound of 56.6%.
- The four trades are real, verified wins. The data does not show what set them apart from the losing trades that looked the same.
- On the operator's instruction of 13 Dec, the four setups and their conditions were tested walk-forward on 2020–2026 (F4-WF). The results are in `F4WF_RESULTS.md`.
- On the operator's next instruction of 13 Dec ("develop criteria so same type of trade alerts in future"), each trade's own entry conditions were fixed as alert criteria and measured on 2020–2026 (F4-FP). None passed; the results are in `F4FP_RESULTS.md`.
