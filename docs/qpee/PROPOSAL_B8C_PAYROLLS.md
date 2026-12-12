# Proposal B8-C: confirm or close the one open lead — fading the first 30 minutes after US payrolls

**Status:** proposal (2026-12-12). Nothing has been registered, coded or run. Under the standing rule (NO VALIDATED EDGE = NO TRADE; no new research without an approved written proposal), it needs the operator's approval first.

## Why this, and why now

Across B1–B8, B10–B37, QPEE-A/B and QPEE-SW1, every family of public-information entry has been tested at the operator's +$10 to +$20 horizon:
- price patterns, momentum, breakouts, mean reversion;
- SMC structure, order blocks, liquidity sweeps;
- COMEX order flow, macro, seasonality;
- machine learning;
- entry timing.

None beat matched random entries on data it had not seen.

The record holds **one lead that was never settled**.

- **The lead:** B8 (`research/B7_B8_DEVELOPMENT_RESULTS.md`) found that after US payrolls, trading **against** the first 30 minutes' move reached +$13 before −$13 in 23 of 35 releases (65.7%, 2020–2023). Random entries at that clock time did 50%.
- **Why it is unsettled:** B8 wrote that this was "a possible lead, not an edge". 35 releases are too few, and with 32 rules tried, chance alone could produce it (Reality Check p = 0.82). Its own validation years held only about 18 more releases.
- **Why it can be settled now:** the 2010–2019 HistData ticks used for QPEE-SW1 sit in the repository's GitHub Actions cache, already checked (clock fixed, 100% coverage, matched to gold futures daily closes). They cover about **118 payrolls releases this project has never read for news**, more than three times B8's sample.

This is a **confirmation of one rule that was fixed in advance, not a new search**. One test on 118 new releases has real power. Another search on the same years would not.

## The rule (B8's, unchanged)

| Part | Definition (from `quantum/research/b8_news.py`) |
|---|---|
| Event | US Employment Situation (payrolls), 08:30 New York, every release 2010-01 → 2019-12. Dates come from the official BLS release archive, with the source recorded. If BLS refuses automated access, ALFRED's vintage dates for PAYEMS are used instead. |
| Direction | Close of the 08:45–09:00 New York 15-minute bar minus the open of the 08:30 bar; trade **against** it (FADE) |
| Entry | The 09:00 New York close (B8's W30) |
| Exit | +13 before −13, scaled by price / $4,000 (B8's scaling). Paths and fills follow B2's rules: 15-minute bars, 3 trading days, a bar touching both levels counts as a loss. |
| Baseline | Long and short entries at the same New York clock time on weekdays with no CPI, payrolls or FOMC release, matched to the trade's long / short mix (B8's baseline). |
| Integrity check | B8's release-bar range ratio. It is reported and never used to select. |

## Test and pass rule (fixed before any payrolls outcome is read)

- **Primary:** the rate at which price reaches the target first, against the baseline rate, using a one-sided exact binomial test. Pass needs p < 0.05.
- **AND economics:** the lower 95% bound of net R per trade is above 0 under today's FundedNext cost: spread by hour, commission 0.0016%, swap with Wednesday ×3, and sizing at $650 including cost.
- **Both must hold.** Fewer than 80 usable releases is INSUFFICIENT, which is not a pass.
- **Power:** with about 118 releases (one-sided 5% against a 50% baseline), a true rate of 65% is detected about 19 times in 20. A true rate of 58% is detected about half the time.

## Measured alongside (descriptive; does not decide the verdict)

1. **The operator's own trade on the same signal:**
   - entry 60 seconds after 09:00 New York (manual entry from a phone alert);
   - real tick fills, at the ask for a buy and the bid for a sell;
   - stop −13 s, targets +15 s and +20 s (s = price / 3600), resolved tick by tick as in QPEE-SW1;
   - today's cost;
   - compared with matched random entries.
2. **The fixed-dollar reading:** the trade at a real $13, $15 and $20, without scaling.
3. **Per year,** to show whether any effect holds steady or comes from a few releases.

## What follows

- **If it passes:** the exact rule, its measured rates and intervals are put to the operator for a **silent forward test on the website** (separate approval), before any phone ENTRY alert carries it. At most **12 alerts a year** (one per payrolls release), at about the measured success rate.
- **If it fails:** the lead is closed. The verdict "B8 payrolls lead NOT CONFIRMED" goes into the record, and no variant (other minutes, targets, events) is tried on these years.
- **Either way:** no production, alert, Pine, B9 / B15 or freeze-key change.

## Practicalities

| Item | Detail |
|---|---|
| Where | GitHub Actions only, from the existing HistData cache (one job, under an hour) |
| Cost | $0 |
| Data | Raw data stays in the Actions cache; only summary results are committed |
| Order of work | 1. registration frozen and pushed; 2. code and tests on synthetic data; 3. one run; 4. report; stop |
| 90% | Not expected. A rate near 65% at +13 / −13 would already be a validated edge for the operator's target. |
