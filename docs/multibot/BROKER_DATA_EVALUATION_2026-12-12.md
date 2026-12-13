# Evaluation of the operator's MT5 exports (12 Dec 2026)

**What this is.** A read-only review of the two CSV files the operator exported from desktop MT5 (FundedNext, XAUUSD).

The review covers four things:
1. what the files contain;
2. the broker's clock and spreads;
3. how the forward-tested arms H2–H6 come out on the broker's own prices;
4. what a 90% hit rate requires at this broker.

**Corrected 12 Dec 2026** after the operator's review: see `docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md`, corrections C1–C6. Figures replaced below are marked *(corrected)*.

**What was not done.** No rule, threshold, arm, alert or production file was changed. The input files stay outside the public repository, and only aggregates are committed (`docs/multibot/evidence/broker_2026-12-12/`). The tools are:
- `audit/tools/execution_costs.py` (`execution_costs.py` `609662db0961ed4f`);
- `audit/tools/broker_replay.py` (`broker_replay.py` `f94fe64b00f70e88`, tests in `tests/test_broker_replay.py`).

## 1. The files

| File (as named) | sha256 (first 16) | Contents | Complete? |
|---|---|---|---|
| `XAUUSD_M1_202608280655_202612112259.csv` | `dbc947c25fad2dd6` | 54,839 M1 bid bars *(corrected)* with tick volume and spread, **28 Aug 06:55 → 26 Oct 19:28** server time | **No.** The name says to 11 Dec. The last row is complete but has no line ending *(corrected)*. |
| `XAUUSD_202001020600_202612112259.csv` | `b6f5394065458af2` | 13,539 bid / ask ticks *(corrected)*, **2 Jan 2020 06:00 → 10:28** server time | **No.** The name says to 11 Dec 2026. The last row is complete but has no line ending *(corrected)*. |

**Integrity.** Neither file has duplicate or out-of-order rows, and the M1 file has no inconsistent OHLC rows. The 41 gaps longer than an hour are the daily 2-hour break (31), weekends (9) and one US-holiday early close. Traded volume is 0 throughout (MT5 shows tick volume only for this symbol).

## 2. The broker's clock and trading hours

**Server offset (measured, not assumed).** The weekly fit against the website's UTC 5-minute bars gives:

| Weeks (server time) | Offset | Correlation | Every other offset |
|---|---|---|---|
| 7 Sep → 19 Oct | **UTC+3** | 0.74–0.82 | below 0.10 |
| From 26 Oct | **UTC+2** | 0.83 | below 0.10 |

The server changes with the European clocks (25 October), not the US ones (1 November). From 25 October to 1 November the broker's daily break therefore sits at a different server hour than in the rest of the year.

**Hours.** Every full day in the export runs 01:00–22:59 server time, i.e. 22:00–19:59 UTC. **There are no bars from 20:00 to 21:59 UTC.** The gold market's daily break in US summer is 21:00–22:00 UTC, and the website's data has 20:00–20:59 UTC, so that hour is missing at this broker in this export. 25 of the 807 forward-test entries in the span fell where the broker had no quote within 2 minutes.

## 3. Spreads

| | Model in use | Broker M1 `<SPREAD>` field, 47,274 bars (7 Sep – 26 Oct) | December screen readings |
|---|---|---|---|
| 07–20 UTC | $0.37 | median **$0.16**, p90 $0.24, p99 $0.30 | $0.37, $0.38, $0.38 |
| Asia 22–07 UTC | $0.50 | median **$0.23**, p90 $0.37, p99 $0.53 | — |
| 22:00 / 23:00 UTC (reopen) | — | medians $0.32 / $0.36 | — |
| 20–22 UTC | $0.80 | **no bars** | $0.80 (December, open hours then) |

The field reads about half of what the screens showed. MetaTrader does not document whether the bar's spread field is the bar's minimum or a single sampled value, so it is treated as a **lower bound** until a tick export of the same months is available.

The 2020 tick file (4.5 hours) has a median of $0.28 at about $1,520. It is too short and too old to settle the 2026 spread.

## 4. H2–H6 on the broker's prices

**Method.** Every closed forward-test trade of H2–H6 whose entry falls inside the broker span (7 Sep – 26 Oct; H6 started on 3 Nov, so it has none) is replayed on the broker's minute bars:
- **fill:** at the broker's quote at the website's entry moment (ask for a buy, bid for a sell);
- **plan:** the alert's own stop, TP1 and TP2, with the website's exit rules: half at TP1, then breakeven, the rest at TP2, and the stop counted first when both fall in the same minute;
- **opposite-signal exits:** closed at the close of the website's exit bar;
- **costs:** commission and swap.

**Your target.** For each trade, does price reach **+$10 / +$15 before the alert's stop** at the broker?

**Comparison.** That rate is compared with **matched random entries**: same direction and stop size, at the same minute of the day on every other day of the span.

| Arm, timeframe | Replayed trades | Median stop | TP1 outcome agrees with the website | +$10 before the stop | Matched random, with each trade's own stop *(clarified, C1)* | Difference, points [95%] |
|---|---|---|---|---|---|---|
| H4 5m | 526 | $6.19 | 98.1% | **33.3%** | 38.3% | **−5.0 [−8.5, −1.6]** |
| H4 15m | 167 | $10.87 | 98.8% | 47.6% | 52.7% | −5.1 [−11.9, +3.2] |
| H4 1h | 41 | $23.06 | 97.6% | 65.0% | 69.0% | −4.0 [−17.9, +9.9] |
| H4 4h | 13 | $45.07 | 100% | 84.6% | 82.6% | +2.0 [−15.2, +17.1] |
| H3 5m / 15m / 1h | 10 / 10 / 2 | $4.14 / $6.50 / $15.76 | 100% / 80% / 100% | 20% / 50% / 100% | 30% / 42% / 65% | −10.3 / +8.2 / — (intervals ±20–40) |
| H2 5m / 15m / 4h | 6 / 2 / 1 | $6.62 / $20.34 / $27.85 | 100% | 17% / 0% / 100% | 39% / 55% / 83% | too few |
| H5 5m | 2 | $13.01 | 100% | 100% | 59% | too few |

**At +$15**, H4 is 25.9% vs 29.7% random on 5m (−3.8 [−7.2, −0.0]) and 50.0% vs 61.3% on 1h (−11.3 [−21.3, −2.2]).

**Reading:**
1. **The website's record holds at the broker.** The TP1 outcome agrees in 98% of H4 trades, and the median fill is $0.10 from the website's entry. The forward record is not an artefact of the data feed.
2. **No arm reaches +$10 before its stop more often than a random entry with the same stop at the same time.**
   - H4 does worse than random on 5m (+$10, and +$15, whose day-cluster interval ends at −0.03 points) and on 1h (+$15). This holds under day clusters and under 3-day blocks *(corrected)*. Its other intervals include 0.
   - H2, H3 and H5 have 1–10 trades each in this span: too few to judge either way.
3. **The high hit rates on 1h / 4h come from the stop size.** A $45 stop reaches +$10 first about 82% of the time with no information at all (45 / 55). The arm's 84.6% is that, not prediction.
4. **H4's loss is mostly cost, on a gross result that is negative too.**
   - The website's mean R per trade (5m) is −0.199: −0.046 R gross, minus 0.154 R of modelled cost ($0.77 per trade on a $6 stop).
   - At the broker's spread field it is −0.062 R.
   - Narrower real spreads would reduce the loss; they cannot make a negative gross result positive.

## 5. What a 90% hit rate requires at this broker

**Method.** Random entries every 15 minutes in both directions, 6,304 entries over 44 trading days:
- filled at the broker's quote;
- each race counted until the stop, the target or 3 days;
- unresolved races marked to market, so none is dropped;
- commission included.

**Corrected (C2, C3).** The net column below has commission only. With slippage ($0.20 entry, ASSUMED; $0.07 per stop exit) and swap added, the figures are:
- +$10 / −$13: −0.046 R [−0.056, −0.035];
- +$10 / −$100: +0.009 R [−0.015, +0.033].

Every geometry with full costs and 3-day-block intervals is in the correction report, section 2.

| Target | Stop for ≈ 90% | Hit rate | No-information rate S / (S+T) | Net R per trade, commission only [95%, day clusters] |
|---|---|---|---|---|
| +$10 | $75 / $100 | 89.4% / 92.9% | 88.2% / 90.9% | +0.010 [−0.021, +0.042] / +0.016 [−0.010, +0.040] |
| +$15 | $100 | 90.0% | 87.0% | +0.022 [−0.015, +0.058] |
| +$20 | $135 | 94.4% | 87.1% | +0.030 [−0.007, +0.064] |
| +$10, the operator's $13 stop | $13 | 55.7% | 56.5% | **−0.021 [−0.033, −0.008]** |
| +$15, $13 stop | $13 | 45.4% | 46.4% | **−0.027 [−0.041, −0.015]** |

**What the table shows:**
- **90% appears when the stop is 7–10 times the target, and only then.** Up to a $100 stop, the hit rate follows the stop / target arithmetic (S / (S+T)) within 1–3 points, with no prediction at all. At $135–200 it sits up to about 9 points above it *(corrected)*. That is because more races are still open at the 3-day horizon, and those count in the result but not in the hit rate.
- **The money is the same at every geometry:**
  - **With wide stops, zero within the interval.** In this 7-week window, in which gold fell about $390 (from $4,417 to $4,025), every interval includes 0. Over 2020–2026 (QPEE-A, 475,291 five-minute bars), random entries broke even before cost and lost after it.
  - **With the operator's $13 stop, reliably negative** (the cost).
- **At $650 maximum loss, a 90% trade with a $100 stop is 0.06 lots: it risks $601 to make $60** *(corrected, C4: the $650 rule rounds the lot size down)*. One loss erases ten wins; break-even is 91.0% with commission.

**90% of trades reaching +$10 before the stop can be produced by widening the stop. That is arithmetic, not accuracy, and it does not make money.** Moving the stop to raise the hit rate is excluded by the operator's own rule.

## 6. Swing highs and lows

Alerts on swing highs / lows (and on PDH/PDL, PWH/PWL, PMH/PML) were tested once on the never-read 2018–2019 tick data (QPEE-LB1, `docs/qpee/LB1_RESULTS.md`): **NO EDGE FOUND ON UNSEEN DATA.**
- **Swing sweeps:** 26.5% vs 26.7% random.
- **Swing breakouts:** 43.7% vs 44.3%.
- **Swing sweeps with H2's confirmation bar:** +4.5 points, not significant.

The 7 weeks of broker bars hold about 30–40 swing events. That is too few to change that result in either direction.

## 7. Decision

**NO VALIDATED EDGE = NO TRADE stands.**
- No arm among H2–H6 and no swing-level alert reaches the operator's target more often than chance at the operator's own broker.
- 90% is reachable only through stop arithmetic, which the operator's rules exclude and which does not make money.

**What the exports settle:**
- the server clock (UTC+3 / UTC+2, European changes);
- a missing 20:00–21:59 UTC hour in this export;
- that the website's prices agree with the broker's for the forward record.

**What they leave open:**
- **The true spread distribution:** the spread field is about half the screen readings.
- **Entry slippage:** this needs the deal and order export.
