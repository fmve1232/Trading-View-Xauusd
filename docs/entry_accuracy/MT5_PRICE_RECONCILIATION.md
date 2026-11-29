# B. MT5 price reconciliation

**Source.** The operator's three MT5 mobile screenshots of XAUUSD, taken after Friday's close (M15, M30 and H1, "Market closed").
- The screenshots and the account figures in them are private and are not in this repository.
- Only market prices were extracted.
- Tools: `audit/tools/mt5_shot_digitize.js` (candles from pixels, calibrated on the price-axis labels), then `audit/tools/mt5_shot_reconcile.py` (against the stored Twelve Data bars).

## Calibration

| Chart | $ per pixel | Bid line read | Label | Ask line read | Spread read |
|---|---|---|---|---|---|
| M15 | 0.058 | 3654.20 | 3654.27 | 3654.84 | 0.64 |
| M30 | 0.113 | 3654.10 | 3654.27 | 3654.66 | 0.56 |
| H1 | 0.118 | 3654.18 | 3654.27 | 3654.77 | 0.59 |

- The bid line read back within 1.5 pixels ($0.07–0.17) of its printed label.
- **Spread at Friday's close: about $0.60.**

## Broker clock

**MT5 server time = UTC+2.** This was read from the data, not assumed: the alignment was searched bar by bar.
- The last M15 and M30 candles open at 19:30 UTC (21:30 server). The last H1 candle opens at 19:00 UTC.
- Trading stopped at about 19:45 UTC, the early close the day after US Thanksgiving.
- Twelve Data kept printing flat quotes ($3,654.17–3,654.70) until 23:45 UTC. Those are not tradeable prices.

## MT5 bid vs Twelve Data mid, bar closes on 27 Nov

| Chart | Bars | MT5 − TD (median) | p50 \|diff\| | p90 \|diff\| | p95 \|diff\| | Within $1 | Within $2 |
|---|---|---|---|---|---|---|---|
| M15 | 40 | −0.63 | 0.87 | 1.84 | 2.05 | 25 | 37 |
| M30 | 40 | −0.37 | 0.80 | 2.18 | 2.64 | 23 | 35 |
| H1 | 20 | −0.32 | 0.51 | 1.84 | 2.04 | 14 | 18 |

**What this means for an alert:**
- Your MT5 bid sits about $0.3–0.6 below the price the alerts quote.
- Your MT5 ask sits about $0.0–0.3 above it.
- Bar closes match the feed to within $2 in 88–93% of bars, a small cost against a $3.90 tolerance. The dominant error is the 7-minute delay (`ENTRY_ACCURACY_REPORT.md`).
- Wick extremes are not compared, because a compressed screenshot does not preserve 1-pixel wicks reliably.

**Thanksgiving, 26 Nov:**
- The broker printed no bars for about 3 hours, while Twelve Data printed flat filler bars.
- Bars before that gap match only after a 3-hour shift.
- A signal computed on filler bars is not tradeable on MT5.

## Missing for MT5-grade evidence

Screenshots support the comparison but cannot replace broker prices. For ENTRY-ACC-1 acceptance, at least one of these is needed:
1. **MT5 history export:** a desktop MT5 export of XAUUSD M1 bars (bid) and your trade history for each week. The repository already reads this format (`quantum/mt5.py`, Phase D importer); the files stay on your computer, not in GitHub.
2. **A live bid/ask feed:** a small MT5 script on a desktop terminal that writes bid/ask every second to a file or to the existing relay. This gives the price at the moment each alert arrives.
3. **Screenshot per alert:** at minimum, an MT5 screenshot with the time visible each time you act on an alert.

## TradingView vs MT5 vs our feed (operator's TradingView screenshot, 29 Nov)

The screenshot shows TradingView, symbol OANDA:XAUUSD, 15m, Friday 27 Nov, at 23:20 PKT. It carries an "Indicative data" badge.

| Source | Last price at Friday's close | Day high |
|---|---|---|
| TradingView (OANDA) | 3652.33 | 3685.39 (CDH line) |
| Twelve Data (our feed, mid) | 3654.40 (last active bar) | 3684.87 |
| MT5 bid (your broker) | 3654.27 | — |
| MT5 ask (your broker) | about 3654.84 | — |

**What this means:**
- TradingView's OANDA price closed about **$1.94 below your MT5 bid** and about **$2.51 below your MT5 ask**.
- The Pine display's LONG PLAN entry (3652.33) is an OANDA price. Bought on MT5 at the ask, it would cost about $2.5 more.
- **Prices read from TradingView must be shifted to MT5 before trading. Do not enter TradingView levels directly on MT5.**
- This is a single comparison, at the close. The offset can change during the session and needs MT5-grade data to measure.
- The Pine line (v101) is display only. Its "NO EDGE SHOWN" agrees with the forward record.
