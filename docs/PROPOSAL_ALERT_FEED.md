# Proposal: which price feed the sweep and breakout alerts read

**Status: DRAFT, paused on 25 December 2026 at the operator's request until gold reopens. Not proposed, not approved, nothing changed.**

Operator, 25 Dec: "Yes, write the proposal with the side-by-side comparison"; then "Its off today as market is closed so we may reusme this task after opening of market".

## Measured so far (detection only; no result of any alert was read)

`audit/tools/feed_side_by_side.py` runs each feed through the phone's own sweep rule. A feed compared with itself gives no difference.

| Comparison | Period | Sweeps from Twelve Data | Same 15m bar | Next bar | Not found |
|---|---|---|---|---|---|
| Live OANDA stream (run 51819311402) | 24 Dec, 06:45 to 18:45 UTC, 43 bars | 5 | 3 | 1 | 1 |
| COMEX futures | 23 Nov to 24 Dec 18:45 UTC, bars both feeds have | 162 | 84 (52%) | 22 (14%) | 56 (35%) |

- The OANDA window is 12 hours of a holiday session. Five sweeps decide nothing. OANDA gave 6 sweeps there, 2 of them absent from Twelve Data.
- In that window the 15m highs differed by $0.36 at the median, the lows by $0.30 and the closes by $0.60; the largest gap was $5.52.
- Futures have wicks of their own, so that row overstates how far two spot feeds would differ.
- The sweeps that futures did not show were closer calls: $0.53 at the median against $1.04 for those they did.

## Still to do

1. A longer OANDA sample in normal trading. The stream keeps 12 hours, so it has to be read twice a day.
2. The design: a side-by-side period first, no alert changed; what would justify a change; the effect on Amendment K.
3. The connection for reading prices directly. TradingView's terms allow display only. The cTrader demo feed is built, read only, and waits for account approval. An OANDA demo key depends on which OANDA company serves the operator's country.
