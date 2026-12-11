# QPEE-SW1: implementation choices fixed before any data is read

Registration: `research/registrations/QPEE-SW1.json`. Code: `quantum/research/qpee_sw1.py` (study) and
`quantum/research/qpee_sweep_data.py` (download and minute bars). Tests: `tests/test_qpee_sw1.py` (28) and
`tests/test_qpee_sweep_data.py` (5), all on synthetic data.

This note lists every point where the registration's wording needed an operational definition in code. Each choice
was made and committed **before any Dukascopy price was used for an event, a feature or an outcome**. The only Dukascopy
data read so far is in the pilot download: 1 hour decoded for the terms note, plus the files the pilot fetched. No
event has been formed from either. Changing a choice after outcomes are seen is a rescue, which the registration forbids.

## Bars, days, exclusions

| Point | Registration | Code |
|---|---|---|
| Mid bars | 15-minute mid bars from ticks | Mid = (bid + ask) / 2 for each tick. 1-minute mid open, high, low and close come from those ticks; 15-minute bars come from the minutes. |
| Trading day | New York 17:00 rollover | A minute belongs to the next date from 17:00 New York (DST-aware). Trading dates on a Saturday or Sunday (a stray quote after the Friday close) are dropped from the bars. |
| Daily break | Bars containing the daily break are excluded | Every 15-minute bar in the 17:00–18:00 New York hour, the metals daily break. |
| Weekly open | The first 15 minutes after the weekly open are excluded | The first bar of each trading week. |
| Missing ticks | Events whose hour has missing ticks are excluded | Fewer than 50 of the 60 minutes ending at the sweep bar's close have a tick. This uses the hour up to the decision time, not the clock hour, so no later minute is read. |
| Excluded events | — | They still use up their level (one event per level), and their counts are reported by reason. |

## Levels and events

| Point | Code |
|---|---|
| Asia high / low | Formed from 22:00–07:00 UTC bars of the current trading day. Live from the first bar at or after 07:00 UTC until 20:00 UTC. |
| London high / low | Formed from 07:00–12:00 UTC bars. Live from the first bar at or after 12:00 UTC until 20:00 UTC. |
| Equal highs / lows | A 15-minute pivot needs a strict high (or low) against 5 bars on each side. It is used from 6 bars after the pivot, once the 5 confirming bars have closed. Pivots dated within the last 5 trading days (counted by the pivot's own trading date) that are within 0.5·s of each other form the level. The level expires 5 trading days after it forms. |
| Sweep | High above L and close **strictly** below L (mirror for lows). A close exactly at L is neither a sweep nor a break, and the level stays intact. |
| Hierarchy | One event per side per bar. It is keyed to PWH > PDH > LOH > ASH > EQH (highest value first within a type) and tagged with every level swept. |

## Entries, fills, exits

| Point | Code |
|---|---|
| Market fill | The first tick at or after trigger + delay. Buys fill at the ask, sells at the bid. |
| R2 limit | Fills **at L** at the first tick whose bid (sell limit) or ask (buy limit) reaches L, between decision + 60 s and 60 minutes later. |
| R3 / C1 | The trigger is the close of the first qualifying bar among the next four. A bar's close is compared with the sweep bar's low / high (R3) or with L (C1). |
| Stop | Fills at the first closing-side tick at or through it, **at that tick's price** (slippage included). |
| Target | Fills **at its level** when the closing-side quote reaches it (no gap gain). |
| Ticks read | The rest of the fill's own minute, and the minute that decides the race, are read tick by tick. A deciding minute without ticks cannot happen, because minutes are built from the ticks. If it did, it would count the stop first and be labelled AMBIGUOUS. |
| Horizon | 1,440 minutes with quotes after the fill's minute. A TIMEOUT is marked at the closing-side close. |
| MFE / MAE | Closing-side excursion from the fill up to the exit, in units of s. |
| Fixed-dollar table | The same rules with s = 1: buffer $0.5, stop $5–$30, targets $15 / $20, and today's dollar costs. Descriptive only. |
| 5-minute table | The same level rules on 5-minute bars; equal highs / lows come from 5-minute pivots. Primary cell only, no controls. Descriptive only. |
| Entry price vs the immediate fill | Each entry's fill is compared with a market fill **in its own direction** at decision + delay, in units of s. Positive means the entry got the better price. |

## Costs and sizing

As registered (`qpee_formulas.lots`, unchanged):

- **Today's cost:**
  - spread 0.37 / 0.50 / 0.80 × s by UTC hour, applied as mid ± half;
  - commission 0.0016% of the opening value;
  - swap −1.07 / −0.47 × s per rollover, with Wednesday counting ×3 and weekend dates skipped.
- **Era cost:** Dukascopy's own bid / ask at each tick, plus the same commission and swap.
- **Zero cost:** mid, with no commission and no swap.

## Features (decision time only)

| Feature | Code |
|---|---|
| F1 | Seconds from the first mid tick beyond L to the first mid tick back inside, within the sweep bar. |
| F2 | The sweep extreme's distance beyond L, in units of s. |
| F3 | The sweep bar's tick count ÷ the mean tick count of the previous 16 bars. |
| F4 | The Cont–Kukanov–Stoikov order-flow imbalance on Dukascopy's best bid / ask over the sweep bar, ÷ the mean shown depth. The sign is set so that + means pressure toward the reversal; the search tests both terciles, so the sign does not change which rules are tried. |
| F5 | Whether the entry direction agrees with sign(EMA20 − EMA100) of 4-hour mid closes, using the last 4-hour bar completed by the decision. The first 100 four-hour bars count as no trend. |
| F6 | 1 if the sweep bar's UTC hour is between 07 and 20, else 0. |
| F7 | 1 if the level type is PWH, PWL, PDH or PDL, else 0. |

## Controls

- **Candidate times:** 15-minute bar ends in the same ISO week, on other trading days, with clock time within ±60 minutes of the trade's fill − delay, in the same volatility tercile.
- **Tercile:** as of the last completed hour, from ATR(14) of 1-hour mid bars ranked against the previous 480 hourly values.
- **Each candidate** fills at bar end + delay, with the trade's direction, stop distance (in s) and targets, under today's cost.
- **Too few candidates:** fewer than 5 widens the window to ±120 minutes. Still fewer than 5 excludes the trade from the lift and counts it.
- **Control value:** the mean over all candidates (deterministic).

## Statistics and verdicts

- **Clusters:** the New York trading day of the fill (of the event when there is no fill).
- **Bootstrap:** day-cluster, 10,000 resamples, seed 20261210 (`qpee_stats.boot`, unchanged).
- **Lift p-value:** the share of bootstrap means ≤ 0, floored at 1/10,000.
- **Selection:**
  - The primary rows are sorted by (day, event) first, so the result does not depend on row order.
  - Tercile cuts per entry come from the development trades taken at +15 s.
  - Ties go to the earlier rule in the registered order (no filter, F1 … F7).
- **Validation PASS:** lift mean > 0, Holm-adjusted one-sided p < 0.05 over the carried candidates, AND the lower 95% bound of net R per trade > 0.
- **Other verdicts:**
  - fewer than 30 decided = INSUFFICIENT;
  - the sealed run tests only candidates that passed validation (Holm over those);
  - fewer than 600 decided in the sealed run = UNDERPOWERED.
- **Sealed lock:** the code raises `SealedError` and loads nothing unless the committed validation file shows a PASS.
- **Trial log:** 120 lines for development (one per rule), one per candidate for validation and sealed.

## Data checks before any event

The integrity command reports, with no outcomes:

- coverage by month;
- crossed and zero spreads;
- spreads by UTC hour and year;
- 8-sigma one-minute moves;
- gaps over 60 minutes;
- event counts by reason, type, session and side for development and validation.

It also checks timestamps and DST from the data itself: the quietest hour of 20–23 UTC must be 21 in New York summer time and 22 in winter, which is 17:00 New York in both.

The registration's comparison with independent daily closes (GC futures, Yahoo) needs a reference file this session cannot download, because Yahoo is not reachable from it. Unless such a file is supplied (`--reference`), that comparison is reported as **NOT RUN**.

## Amendment A1 (2026-12-11): HistData on GitHub Actions

`research/registrations/QPEE-SW1-A1.json` was written before any event, feature or outcome was computed. The source changed because:
- the operator ruled out the PC route (cloud only);
- Dukascopy throttles both this session and GitHub's runners to about 26 and 150 files per hour. Spreading the download over many runners to beat that limit would circumvent its rate limiting, so it was not done.

What changes:

| Point | Under A1 |
|---|---|
| Source | HistData.com XAUUSD tick data, 2010-01 to 2019-12: 120 monthly files fetched one at a time (`quantum/research/qpee_sw1_histdata.py`). |
| Clock | HistData times are New York standard time all year (UTC−5) and are converted to UTC. Each UTC hour is written from exactly one monthly file. |
| Storage | Ticks are written into the same hour-file cache the study already reads. The cache lives outside the checkout and in the repository's Actions cache, never in a commit or an artifact. |
| F4 | The Cont–Kukanov–Stoikov formula with unit sizes, because HistData has no sizes. |
| Era-cost spread | HistData's spread is constant within a file, so the era-cost table is descriptive only. |
| Pipeline | `.github/workflows/qpee-sw1.yml`, one job: download, minute bars, tests, the GC daily closes, the integrity scan and data gate, development, validation, then the sealed run only if validation passes. Each step commits only its aggregate file. |

Two bugs were found by benchmarks and smoke runs on synthetic data before any real data was used, and both are fixed with tests:
- millisecond fill times broke the volatility-tercile lookup;
- the summer-time helper of the integrity scan raised an error.

## Amendment A2 (2026-12-11): HistData's clock is New York time

The first run's data gate stopped the study before any outcome. Under HistData's stated clock (EST without daylight saving), the daily break fell at 22:00 UTC in summer as well as winter; it should fall at 21:00 UTC in summer.

The clock check (`quantum/research/qpee_sw1_tzcheck.py`, result `research/results/qpee_sw1_tzcheck.json`) settled it, using a rule stated before it ran:
- **Release minute:** only with HistData's times read as New York wall-clock time (DST-aware) do the 08:30 New York data releases peak at 12:30 UTC in summer and 13:30 UTC in winter.
- **Daily futures closes:** both clocks line up with GC futures daily closes at lag 0 (correlation 0.90, median gap 0.14%).

The data are downloaded again with the New York clock into a new cache. The gate is applied again before development. The record is `research/registrations/QPEE-SW1-A2.json`.
