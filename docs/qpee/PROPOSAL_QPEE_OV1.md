# Proposal QPEE-OV1: entering the overshoot after a liquidation against the day's macro and micro bias

**Status: APPROVED by the operator on 2026-12-26** ("Yes, approved, run QPEE-OV1 as written"). Registration: `research/registrations/QPEE-OV1.json`.
**Run on 2026-12-26: NO OVERSHOOT EDGE, 90% not met.** Results: `docs/qpee/OV1_RESULTS.md`. The overshoot entry is closed.

**Operator's request, 2026-12-26.** *"After the liquidity, market should go in the favor of macro and micro indicators
calculation, but in some cases market go against for few dollars, 10 to 15, or in some cases $20, then revert back ...
So we have to mark those entry points that will be fulfilled our target of 90% accuracy achievement."*

**Standing rules.** NO VALIDATED EDGE = NO TRADE. No new strategy or parameter search starts without a written proposal
the operator approves; this is that proposal. The 2026-12-08 order puts the execution data first, so approving this
study also means approving that it runs before that review. No alert changes because of this study.

## 1. The question

On a day with a bullish bias, a low is liquidated (mirror for a bearish bias and a high). Price then falls a further
$10-$20 below the alert price. Does buying **there** reach +$10 before the stop more often than a random entry, and
make money after costs?

## 2. What is already known

| Evidence | Finding | Bearing |
|---|---|---|
| QPEE-SW1, 2010-2017 ticks | Entering a sweep at once is at random. A limit at the swept level got a better price but worse trades: -3.1 points against random in development, -1.2 (not significant) in validation | The nearest test of "a better price after a sweep" |
| QPEE-NR1, breakout pullbacks | The deeper the limit, the worse the fills: at 78.6% depth, -10.2 points in development, -6.4 in validation | Deep entries filled on moves that kept going |
| B4, limits $2 / $5 better | -1.2 to +0.8 points against market entry | No gain from price alone |
| B7, daily macro rules | Best 54.7% (n 150); Reality Check p 0.999 | Macro direction alone did not predict |
| B34, 1h / 4h / daily trend agreement | +0.37 points on average, not significant | Trend agreement alone did not predict |

**Not tested before:** these parts together, that is, a liquidation against the bias, then a $10-$20 overshoot from the
alert price, then the entry.

**The pattern also appears by chance.** With no edge at all, price moves $k against an entry before $10 in favour with
probability 10 / (10 + k): 50% for $10, 40% for $15, 33% for $20. Many of those paths then return. Seeing overshoots
that return is therefore not evidence by itself; the study must also count the ones that never return.

**On 90%.** With a $13 stop and a $10 target, no edge gives 56.5% and break-even after costs is about 60%. A 90% rate
needs either a stop near $90 (no edge, and a loss after costs) or an edge no study here has come near. The expected
result is that no candidate passes.

## 3. Design (fixed before any data is read)

**Data.** Twelve Data XAU/USD 5-minute and EUR/USD 15-minute, 2020-03 to 2026-11-25; Yahoo DXY daily and FRED 10-year
real yield daily. DXY, yields and futures volume within the day have no history before 2023-2026, so they are not used.
All of these gold prices have been read by earlier studies: the result can reject the idea or make it promising, never
confirm it (Amendment J). The live sweep and breakout records under Amendment K are not read.

**Bias at decision time** (existing definitions, closed bars only, nothing fitted):
- **Macro:** the majority of three signs: DXY 5-day change (B7 USD5), real-yield 1-day change (B7 REAL1), EUR/USD 4-hour change (B35 eur4). A missing or zero sign means no bias.
- **Micro:** the 1-hour and 4-hour trends agree (B34's trend definitions).
- **Bias d** exists only when macro and micro point the same way. Otherwise there is no event.

**Event.** The first 15-minute bar that trades beyond an intact level on the side against d (a low when d is up),
whether it closes back inside (sweep) or beyond (breakout). Levels: previous day, week and month; last completed Asia,
London and New York sessions. A0 = that bar's close, the alert price. s = A0 / 3600, so $10 is scaled to the day's price.

**Part 1, the map (description only).** After every event, within 24 hours: went with the bias without a 10 s overshoot;
overshot 10-15 s, 15-20 s or more than 20 s and came back to A0; never came back. The same table for matched random times.

**Part 2, four candidates.** All are knowable in real time. Orders are valid for 8 hours after the event and are
cancelled if +10 s from A0 trades first.

| ID | Entry | Stop |
|---|---|---|
| OV-L10 | limit 10 s beyond A0, against the bias move | 13 s |
| OV-L15 | limit 15 s beyond A0 | 13 s |
| OV-L20 | limit 20 s beyond A0 | 13 s |
| OV-RC | overshoot of at least 10 s, then the first 5-minute close beyond the previous 5-minute bar's extreme in d; enter at the next open | 0.5 s beyond the overshoot's extreme, at least 5 s; above 13 s = NOT TAKEN |

- **Baseline, reported only:** market entry at A0 with a 13 s stop.
- **Exits:** +10 s decides; +15 s and +20 s are reported; 24-hour horizon. A bar touching both stop and target counts as the stop.
- **Limit fills:** only when price trades through the limit by the modelled half-spread.
- **Costs and size:** the B34 cost model, with `docs/COSTS.md` as a sensitivity; $650 at risk including costs.
- **Control:** matched random entries (same direction, stop, target, week, clock time and volatility tercile).

**Pass rule, all three:** Holm-adjusted p < 0.05 over the four candidates for the lift over random; the day-resampled
lower 95% bound of net R above zero; at least 300 decided trades (fewer = INSUFFICIENT). The same signs must hold in
2020-2023 and in 2024-2026.

**The 90% target is judged separately:** it is met only if the lower Wilson 95% bound of the +10 s rate is at least 90%.

**No rescue.** One run. No other depth, stop, bias rule or window is tried afterwards.

## 4. After the run

- **No pass:** the overshoot entry is recorded as rejected and closed.
- **A pass:** PROMISING ON READ DATA. It then needs a silent forward test, with its own proposal and approval, before any phone alert.

## 5. Order of work after approval

1. Registration `research/registrations/QPEE-OV1.json` and its data-access entry, committed before any code.
2. Code and tests (no look-ahead, order cancellation, fills, both directions), committed before the run.
3. One run, on GitHub Actions if the data is not reachable from the session. Cost: $0.
4. Results document, trial log, merged N and decision log.

The engine, freeze key, alerts, forward records and Pine files do not change.
