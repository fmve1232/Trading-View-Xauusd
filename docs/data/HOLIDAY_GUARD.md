# Alerts while gold was shut: the Christmas 2026 fault and its guard

Found on 25 December 2026, when the live MT5 ticks were read for the spread. All times are UTC. Counts are MEASURED from the public ledger at `265c88f34` (25 December, 12:19), the last save before the fix, and from the `fast-send` runs up to 12:31, when the fix was merged.

## What happened

Gold closed early on 24 December at 18:45. The website went on as if it were open.

| Source | Last real price |
|---|---|
| OANDA stream (the relay) | 24 Dec 18:44:19 |
| The operator's MT5 demo account | the 18:40 candle; its average spread rose from $0.15 to $16 |
| COMEX futures (Yahoo, 15-minute bars) | the bar opened at 18:00; none since |
| Twelve Data (what the engine and the alerts read) | none: it still prints a price every minute |

Twelve Data's 15-minute bars after the close mostly move $0.20 to $1, with single spikes up to $3. The monitors read the spikes as sweeps and breakouts.

| Effect, 24 Dec 18:45 until the fix | Count |
|---|---|
| New sweep and breakout records | 12 (7 sweeps, 5 breakouts) |
| Alert messages ntfy accepted from 19:00 on, main topic | 22 |
| The same, fast topic (9 through `fast-send`, 1 from the website; sends straight from the lane are not in these records) | at least 10 |
| Messages ntfy refused | 2 |
| Amendment K records counted from them | 4 of 21 |
| Trades in the side arms (5m H3 and H4, 15m H4) | 13 |
| Trades in the official 1-hour arms | 0 |

The first version of this page counted 19 messages. It ended at 10:49 and missed the fast topic's own sends. ntfy accepting a message does not prove the phone showed it.

## Why

`quantum/data/sources.py` drops carried quotes at weekends and in the daily break. It has no holidays, and the scheduler, the relay, the fast lane and the page follow the same weekday calendar.

## The guard

- `quantum/holidays.py` lists the closures: Christmas 2026, New Year 2027 and Good Friday 2027. The scheduler and the page hold copies, and a test keeps them equal.
- The sweep and breakout monitors skip bars that open in a closure. The fast lane gets its levels from them.
- The key-zone watch skips bars inside a closure (added on 28 December, see below).
- The scheduler, the relay and the fast lane treat a closure as a weekend. The `quantum-site` gate starts no run.
- If the calendar cannot be read, the site runs as before.

## What it does not do

- **The frozen engine still reads the carried bars** once it runs again. Removing them there would change `data/sources.py`, end the current forward test and start a new one. The 29 side-arm trades it made from them stay in the ledger and are listed at the end of this page.
- **On the first day after a closure the website still shows the engine's levels from the carried quotes:** on 28 December the previous-day high and low were 3640.95 and 3635.25; the last real session had 3663.22 and 3605.07. The website-only SETUP record reads the same levels.
- **The 4-hour breakout monitor skips the 4-hour bar across the reopening.** That bar opens at 22:00, inside the closure, and holds only real trading from 23:00. The rule of B31b-W7 A8 goes by the opening time. The key-zone watch keeps this bar.
- **Early closes are not guessed.** CME fixes the hours about two weeks ahead. The holidays with a shortened session (18 January and 15 February 2027 come first) have to be entered when CME publishes them.
- The first run after a closure repeats the full test suite, about 15 to 18 minutes, as the first run of any trading day does.

## After the reopening: the key-zone watch (28 December)

The first check after the reopening found a monitor that the guard had missed. At 27 December 23:19 the phone got a KEY ZONE WATCH message: BROKEN, 3639.29 to 3639.69, "visited 53x". Those visits were carried quotes.

`quantum/keyzones.py` read every bar of the chart. It now leaves out bars inside a closure. Rebuilt from the stored prices at 23:15:

| | Before the fix | With the fix |
|---|---|---|
| Message at 23:15 | BROKEN, a zone made of holiday quotes | none |
| 15-minute ATR (sets the width of every zone) | 1.53 | 5.79 |
| Previous-day high and low | 3640.95 and 3635.25 | 3663.22 and 3605.07 |

The second message, at 23:34, was about real swing highs, but the false ATR had made its zone too narrow. In the replay with the fix it is not sent. Every message sent up to 28 December 09:04 was read. One more touched the closure: the daily report at 23:11 counted 54 carried 15-minute bars of 25 December, with 0 signals.

## Forward trades made from carried quotes

These 29 trades were entered on bars between 24 December 18:45 and 27 December 23:00. They are not evidence about any arm. They stay in the ledger, because it is append-only, and they count in the arms' totals on the website. The official 1-hour arms have none. Read from the ledger at `616274316`.

| Arm | Trades | Sum of R |
|---|---|---|
| 5m H2 | 1 | +1.27 |
| 5m H3 | 6 | -11.53 |
| 5m H4 | 17 | -23.69 |
| 15m H4 | 4 | -5.21 |
| 30m H4 | 1 | -1.15 |
| **All** | **29** | **-40.31** |

| Arm | Side | Entry bar (UTC) | Exit bar (UTC) | Entry | Exit | R |
|---|---|---|---|---|---|---|
| 5m H2 | SELL | 25 Dec 12:45 | 27 Dec 23:15 | 3637.41 | 3630.13 | +1.27 |
| 5m H3 | SELL | 24 Dec 23:05 | 25 Dec 00:10 | 3636.74 | 3638.12 | -1.69 |
| 5m H3 | SELL | 25 Dec 04:20 | 25 Dec 05:20 | 3639.75 | 3639.93 | -6.36 |
| 5m H3 | SELL | 25 Dec 05:20 | 25 Dec 08:45 | 3639.79 | 3640.39 | -2.60 |
| 5m H3 | SELL | 25 Dec 08:45 | 25 Dec 11:25 | 3639.62 | 3640.48 | -1.96 |
| 5m H3 | SELL | 25 Dec 11:25 | 25 Dec 12:30 | 3639.67 | 3639.67 | -0.19 |
| 5m H3 | SELL | 25 Dec 12:45 | 27 Dec 23:15 | 3637.41 | 3630.04 | +1.27 |
| 5m H4 | BUY | 24 Dec 19:30 | 24 Dec 19:35 | 3638.26 | 3637.09 | -0.74 |
| 5m H4 | SELL | 24 Dec 19:35 | 24 Dec 20:55 | 3637.09 | 3637.02 | -0.34 |
| 5m H4 | BUY | 24 Dec 20:55 | 24 Dec 21:55 | 3637.02 | 3636.16 | -1.15 |
| 5m H4 | SELL | 24 Dec 21:55 | 24 Dec 23:00 | 3636.16 | 3636.96 | -1.54 |
| 5m H4 | BUY | 24 Dec 23:00 | 24 Dec 23:05 | 3636.96 | 3635.77 | -1.81 |
| 5m H4 | SELL | 24 Dec 23:05 | 25 Dec 00:10 | 3636.74 | 3637.71 | -1.98 |
| 5m H4 | BUY | 25 Dec 06:25 | 25 Dec 06:30 | 3640.18 | 3639.47 | -2.35 |
| 5m H4 | SELL | 25 Dec 06:30 | 25 Dec 12:45 | 3639.82 | 3640.61 | -2.23 |
| 5m H4 | BUY | 25 Dec 12:55 | 25 Dec 14:00 | 3640.28 | 3639.80 | -0.44 |
| 5m H4 | SELL | 25 Dec 14:00 | 25 Dec 17:30 | 3639.80 | 3639.75 | -0.68 |
| 5m H4 | BUY | 25 Dec 17:30 | 25 Dec 18:20 | 3639.75 | 3638.85 | -1.93 |
| 5m H4 | SELL | 25 Dec 18:20 | 25 Dec 18:25 | 3639.47 | 3639.79 | -1.64 |
| 5m H4 | BUY | 25 Dec 18:25 | 25 Dec 19:00 | 3639.79 | 3639.01 | -2.07 |
| 5m H4 | BUY | 25 Dec 19:10 | 25 Dec 19:15 | 3640.29 | 3639.17 | -1.74 |
| 5m H4 | SELL | 25 Dec 19:15 | 25 Dec 19:25 | 3638.35 | 3639.37 | -0.51 |
| 5m H4 | SELL | 25 Dec 21:00 | 25 Dec 21:05 | 3639.23 | 3639.72 | -0.81 |
| 5m H4 | BUY | 25 Dec 21:05 | 27 Dec 23:00 | 3639.72 | 3637.45 | -1.74 |
| 15m H4 | SELL | 25 Dec 07:45 | 25 Dec 08:00 | 3639.31 | 3639.68 | -1.52 |
| 15m H4 | BUY | 25 Dec 08:00 | 25 Dec 08:45 | 3639.68 | 3638.80 | -1.94 |
| 15m H4 | BUY | 25 Dec 19:00 | 25 Dec 19:15 | 3640.29 | 3638.94 | -1.61 |
| 15m H4 | SELL | 25 Dec 19:15 | 25 Dec 20:00 | 3639.58 | 3639.58 | -0.14 |
| 30m H4 | BUY | 25 Dec 00:00 | 27 Dec 23:00 | 3639.68 | 3633.17 | -1.15 |

Three more trades were entered on real bars before the close and ended by a carried quote: 15m H4 (+0.73 R), 30m H4 (−0.64 R) and 5m H4 (−0.37 R). They are not in this list.

Sources for the closure days: [CME holiday calendar](https://www.cmegroup.com/trading-hours) (Christmas 24 to 26 December 2026, New Year 31 December 2026 to 1 January 2027, Good Friday 26 to 28 March 2027).
