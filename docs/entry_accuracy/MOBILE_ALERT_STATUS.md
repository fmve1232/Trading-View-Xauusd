# C. Mobile alert status

Source: the delivery log on `forward-ledger` (`notifications/`, since 15 Nov), read by `audit/tools/entry_accuracy.py`.

## Delivery: 496 sends since 15 Nov

| State | Count |
|---|---|
| Accepted by the server (ntfy HTTP 200) | 489 |
| Accepted on retry | 1 |
| Send failed | 4 |
| Retry failed | 2 |

- **Lost:** 2 alerts on 27 Nov 09:18 UTC (HTTP 429 rate limit; GA-07). They were disclosed in the next message but not re-sent.
- **Phone receipt:** NOT MEASURED. ntfy returns no receipt, so "accepted" is the most the server can prove. No alert is called delivered.

## Delay: signal close → server acceptance

| Alert | n | Median | p90 | Max |
|---|---|---|---|---|
| Engine entry alerts | 20 | 7.1 min | 9.0 min | 9.4 min |
| C1 confirmations | 4 | 6.9 min | — | 7.8 min |

Against the mandate's targets (under 2 s processing, under 5 s end to end at p95), **NOT MET**. The send itself takes under 1 s; the time is spent waiting for the 15-minute scheduled job to start and compute.

## Required fixes

Each changes live alert behaviour, so none is deployed without approval:

| Item | Change |
|---|---|
| 429 recovery | Queue a rate-limited message and resend it in the next run, instead of dropping it |
| Receipt | Add an ntfy "Received" action button; the tap time is recorded as PHONE RECEIVED |
| States | Every entry alert carries DETECTED → CONFIRMED → ENTRY READY → ALERT SENT → PHONE RECEIVED → EXECUTED / MISSED / EXPIRED / INVALID |
| Delay | Move the ENTRY READY check out of the 15-minute job, into a minute-level checker against published trigger levels; run it in shadow first |
