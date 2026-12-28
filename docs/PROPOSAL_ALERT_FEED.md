# Proposal: which price feed the sweep and breakout alerts read

**Status: PROPOSED on 28 December 2026. Not approved. No alert, engine file or forward record is changed.**

Operator, 25 December 2026: "Yes, write the proposal with the side-by-side comparison". The work paused while gold was shut and started again on 28 December.

## Recommendation

1. Approve a **10-trading-day comparison** of the live feeds with Twelve Data, 4 to 15 January 2027. It changes no alert and costs $0.
2. Decide on a change only after it, by the rule written below now, and with a separate approval.

Twelve Data, which every alert reads today, is the furthest from the other four price sources. In the hours compared so far, 2 of its 10 sweep alerts and none of its 12 breakout alerts were missing on the live OANDA stream. That sample is too small to act on.

**A better feed does not give the alerts an edge.** It can only remove alerts that no broker's chart shows. No study has found that sweep or breakout alerts beat random entries, and NO VALIDATED EDGE = NO TRADE stands.

## What was measured

### Prices, minute by minute

The hourly check compares the live OANDA stream with every other source. 123 trading hours, 17 to 28 December, holiday left out. Difference of the one-minute closes, as the median hour:

| OANDA stream against | Hours | Typical | 95% of minutes within | Largest |
|---|---|---|---|---|
| Dukascopy (Swiss bank) | 65 | $0.05 | $0.14 | $1.36 |
| cTrader demo (your account) | 11 | $0.08 | $0.20 | $0.92 |
| COMEX futures, premium removed | 113 | $0.14 | $0.43 | $1.74 |
| **Twelve Data** | 123 | **$0.65** | **$2.17** | **$10.53** |

cTrader against Twelve Data gives the same picture: $0.76 and $2.45 over 11 hours. The live stream agrees with three other sources, and Twelve Data is the odd one out.

### The alerts themselves

`audit/tools/feed_side_by_side.py` runs each feed through the phone's own sweep and breakout rules. It counts what is detected and reads no result of any alert.

| Period (UTC) | 15m bars | Twelve Data's alerts | Same bar on OANDA | One bar apart | Not on OANDA | OANDA's alerts missing on Twelve Data |
|---|---|---|---|---|---|---|
| Sweeps, 24 Dec 06:45 to 18:45 | 43 | 5 | 3 | 1 | 1 | 2 |
| Sweeps, 27 Dec 23:30 to 28 Dec 11:15 | 47 | 5 | 4 | 0 | 1 | 0 |
| Breakouts, 27 Dec 23:30 to 28 Dec 11:15 | 47 | 12 | 12 | 0 | 0 | 0 (1 came one bar later) |

- On 28 December cTrader gave the same answer as OANDA for every sweep, and for all 13 OANDA breakouts. It had one more breakout, one bar apart.
- The sweep that only Twelve Data showed on 28 December was a close call: $0.35.
- Against futures the sample is long but the market is different: 167 sweeps from 23 November to 28 December, 85 on the same bar, 22 one bar apart, 60 not found. Futures have wicks of their own, so this overstates the difference.

### The feeds as they run

| | OANDA stream | cTrader demo |
|---|---|---|
| Runs in | the relay, 24 hours, no PC | the relay, 24 hours, no PC |
| Live since | 16 December | 27 December 23:00 UTC, no error so far |
| Coverage | 7,261 of 7,380 trading minutes (98.4%) | 659 of 660 minutes in the 11 hours checked |
| Bid, ask, spread | no | yes; the average spread was $0.12 to $0.17 an hour on 28 December |
| Access | Finnhub's free key | the official Open API, your own demo account, read only |

A demo account's spread is not the spread of a real account, so it is not used as a cost.

## The comparison period

- **What runs:** a GitHub job every 8 hours reads the relay's last 12 hours of candles, as any visitor of the website does. It counts the sweeps and breakouts of each feed and saves counts only, on a branch of its own. Every trading hour is counted once.
- **What does not change:** the phone, the website, the engine, the freeze key, the forward records.
- **When:** 4 January 00:00 to 15 January 22:00 UTC 2027. The New Year week is left out because trading is thin.

### The rule, fixed before the first count

A change of feed is put to you only if all four hold:

| Condition | Limit |
|---|---|
| Enough alerts compared | at least 100 sweeps and breakouts from Twelve Data |
| The live feeds are complete | OANDA and cTrader each cover at least 99% of the 15-minute bars |
| The live feeds agree with each other | at least 95% of each one's alerts are on the other, on the same or a neighbouring bar |
| Twelve Data really differs | at least 10% of its alerts are on neither live feed, on the same or a neighbouring bar |

If one fails, the alerts stay on Twelve Data, and the reason is reported. The limits are not changed after the first count.

## If the rule holds: the change that would be proposed

It needs its own approval and pull request.

- **Main source: cTrader.** It has bid and ask, an official read-only interface and your own account. **OANDA is the check, Twelve Data the fallback.** A demo account can expire, so an alert must never depend on one source.
- **What moves:** only the sweep, breakout and key-zone alerts, and the fast lane's reading of the closed bar.
- **What stays:** the engine and all forward tests read Twelve Data. Moving them would change the freeze key and restart the test.
- **Amendment K is protected.** It reads the sweep and breakout records once, at 100 results a group; the largest group has 9. The Twelve Data records would go on being written silently, under the same rules, until K is read. The alerts from the new feed would be recorded apart and never mixed in.

## Sources that were considered and are not proposed

| Source | Why not |
|---|---|
| TradingView | Its terms allow display only. Reading its prices for alerts is not permitted. |
| Your MT5 on the PC | It works only while the PC and MT5 run. Nothing has arrived since 25 December 08:57 UTC. |
| An OANDA demo key | Not needed while the stream and cTrader both run. Whether one can be opened depends on the OANDA company for your country. |
| Paid data | Zero expenditure is the rule. |

## One result to expect on 31 December

The hourly check of the OANDA stream ends its 14 days around then. Its pass rule, fixed before the first check, compares the stream with Twelve Data. It will probably fail, because the two differ by $0.65. It will be reported as it comes out, without changing its rule. The table above shows that the other sources side with the stream.
