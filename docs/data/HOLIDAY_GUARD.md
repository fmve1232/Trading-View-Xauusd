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
- The scheduler, the relay and the fast lane treat a closure as a weekend. The `quantum-site` gate starts no run.
- If the calendar cannot be read, the site runs as before.

## What it does not do

- **The frozen engine still reads the carried bars** once it runs again. Removing them there would change `data/sources.py`, end the current forward test and start a new one. The 13 side-arm trades stay in the ledger and are listed here.
- **Early closes are not guessed.** CME fixes the hours about two weeks ahead. The holidays with a shortened session (18 January and 15 February 2027 come first) have to be entered when CME publishes them.
- The first run after a closure repeats the full test suite, about 15 to 18 minutes, as the first run of any trading day does.

Sources for the closure days: [CME holiday calendar](https://www.cmegroup.com/trading-hours) (Christmas 24 to 26 December 2026, New Year 31 December 2026 to 1 January 2027, Good Friday 26 to 28 March 2027).
