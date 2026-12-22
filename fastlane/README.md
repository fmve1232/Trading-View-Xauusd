# Fast lane: the entry alert in seconds, with no PC (ENTRY-ACC-1 amendment A2)

## Why

Entry accuracy was 1 of 4 (25%). Every failure had one cause: **gold moved more than $3.90 in the 6–8 minutes** between the confirming 15m close and the alert (`docs/entry_accuracy/ENTRY_ACCURACY_REPORT.md`).

That delay is built into the pipeline:
- the scheduler starts it 1 minute after the close;
- the GitHub Actions run then takes about 6 minutes.

From the November bars, how often gold stays within $3.90 of a close:

| After | Within $3.90 |
|---|---|
| 5 min | 76.7% |
| 10 min | 64.4% |

No strategy reaches 90% through that path. The operator asked (29 Nov) for notifications that do not depend on an MT5 PC.

## What it does

A Cloudflare Worker runs every minute while gold trades. It needs no PC, no MT5 terminal and no paid service.

```
15m bar closes ─► Worker (cron, seconds later)
                    ├─ reads alerts.c1 from the published site (read-only): open setups, plan, levels, offset
                    ├─ only if a setup is PENDING: reads that bar from Twelve Data (the engine's own source and call)
                    ├─ applies the C1 price rule and checks (rule.js = quantum/confirm_entry.py, line for line)
                    └─ READY ─► Twelve Data price now ─► ntfy: FAST ENTRY READY, with a "Received" button
pipeline publishes (≈ 6 min later) ─► Worker compares: AGREED, or one CANCEL message at once
```

**What it cannot see:** an opposite 15m BOS / MSS / CHoCH or an opposite engine signal on the same bar. These are engine logic and stay frozen.
- The alert says so in plain words.
- The engine's own alert follows about 6 minutes later, and a CANCEL comes at once if the engine disagrees.
- In the 7 C1 setups so far, no invalidation came from structure or signal; all 3 were price moves of $13 against.

**Where it stands aside** (SKIP, and the engine decides):
- the first bar of a new New York trading day, because its PDH / PDL / PWH / PWL are not published yet;
- no plan configured;
- incomplete data.

## Sweeps in seconds (operator 2026-12-01)

*"liquidity sweep done but no indication ... I need real-time alert on phone as well as this can be one of potential
entry point."* On 1 December the 12:30 UTC bar swept the day's high (wick 3677.28, close 3666.35). The website found
it and the phone had it at 12:49:11, four minutes after the close: the run starts one minute after the close and takes
about three. The fast lane now sends the same sweep **seconds after the close**:

```
website run (every 15 min) ─► alerts.sweeps.watch: the NEXT bar's live levels, from sweeps.detect() itself
15m bar closes ─► Worker reads that bar from Twelve Data (the same read as C1: one read serves both)
                 ├─ sweep.js: detect()'s rule (beyond the level, close back inside, the bar before inside)
                 └─ SWEEP ─► ntfy: FAST GOLD SWEEP (the website's text without its context lines), "Received" button
website's next run ─► the same id in its sweep list: AGREED; it read the bar and found none: one CANCEL at once
```

- **Same rule, same levels:** the website publishes the levels with `quantum/sweeps.py watch()`, which runs
  `detect()` on the closed bars plus a flat placeholder for the next bar, so the levels are detect()'s own (day / week /
  session, swings, equal highs / lows, ranges on 15m, 30m, 1h and 4h) and nothing reads an open bar.
  `tests/test_fastlane_sweeps.py`: on 162 generated bars (20 sweeps) the fast lane and detect() agree on every id,
  side, level, wick and close.
- **What it is not:** the same monitoring alert as the website's, not an entry. Sweep reversals tested no better than
  matched random entries (B31b-W3); each message says so.
- **Twelve Data:** one read per close (two if the bar is not final or not published yet), shared with C1. The two-read cap
  holds across minutes (the counter is stored; `tests/fastlane.test.mjs`): at most 192 a day, with the pipeline's 384
  still under the free 800.

## When ntfy refuses the fast lane: GitHub sends it at once (operator 2026-12-22)

*"fix the delay in the fast alerts"*. On 22 Dec ntfy refused the lane's own send of all 6 fast alerts (HTTP 429), on 21 Dec
of 7 of 10 (one of them had no answer). Each waited for the website's run and went out 4–5 minutes after the close.

**Why it happens:** ntfy limits a sender by its address unless the account has a paid tier (its `docs/config.md`: "against its
IP address otherwise"). The lane sends from Cloudflare's addresses, which it shares with other users. A free ntfy account
would not change that.

```
fast lane: send refused ─► starts .github/workflows/fast-send.yml at once (the scheduler's token)
GitHub job ─► POST /claim   takes every message still waiting: CLAIMED, the lane does not send it meanwhile
           ─► ntfy          the same text, headers and Received button; up to two tries 10 s apart
           ─► POST /sent    accepted: SERVER_ACCEPTED, via "github". Refused there too: back to the lane's own retries
```

- **Expected delay:** the lane decides 45–46 s after the close (it waits for the final bar; unchanged). GitHub started
  the last 120 dispatched site runs in 9 s at the median and 25 s at most. So about 1 minute after the close.
- **Nothing is lost if GitHub is slow or down:** the lane keeps its retry every minute until the job claims the message. A job
  that claims and never reports gives it back after 60 s. The website's fallback below stays as the last step; while a job
  holds an alert it gets 409 and asks again.
- **No message in public:** the repository is public, so the job is started without the text. It fetches it with the export
  token and prints only the key and ntfy's answer.
- **Test:** Actions → **fast-lane** → `test` sends two marked test messages, one each way, and prints the seconds to
  ntfy's acceptance. Tests are not in the archived records.
- **Recorded:** `gh_starts` (GitHub's answer to each start) and `gh_sends` (the job's tries) on each message.
- **Unchanged:** which alerts are sent, their text and their conditions.
- **Tests:** `tests/fastlane.test.mjs` (the lane) and `tests/test_fast_send.py` (the workflow's own script against the real Worker
  code); `audit/tools/fast_send_mutation.py`: 30 of 30 mutants killed.

## When GitHub's send fails too: the website sends it (operator 2026-12-13)

*"The alert of 9:15 at 11 December was also received, but no other alert came there ... I want all the quality alerts to
be received there."* The fast lane found the 16:15 PKT sweep of 11 Dec too, but ntfy refused all five attempts (HTTP 429).

**What the records show (4–11 Dec 2026):**
- 38 fast sweeps; **10 never reached the fast topic**, and 8 more arrived after one to three refusals.
- The fast lane publishes from Cloudflare without an ntfy account. The website's run, from GitHub, had 16 of its 1,000
  messages refused.
- All 10 lost sweeps did reach the main topic, about 4–5 minutes after the close.

**The handover:**

```
fast lane: send refused (429) ─► retry once a minute, up to 5 attempts
website run (≈ 4 min after the close) ─► POST /handoff {items: [{key, kind}]}  (the export token)
   ├─ LANE_ACCEPTED  ntfy accepted the lane's own send: nothing more
   └─ HANDED_OFF     the lane stops retrying and will never send it; the website sends it to the fast topic,
                     first line "Sent by the website: ntfy refused the fast lane's N attempts."
```

- **Both fast alert types:** sweeps (key = the sweep id) and C1 ENTRY READY (key = `<setup id>:<bar start>`).
- **An alert the lane never had** gets a record at the handover, so a later tick cannot send it.
- **BUSY (409) while a tick runs:** a tick holds the records in memory, so the website asks again, about every
  5 s for up to ~25 s.
- **A lane without `/handoff`** (404, before the worker's redeploy): nothing is sent, because ntfy may have
  accepted the lane's send.
- **When the lane cannot be asked,** the website sends anyway, marked as a possible repeat. This is the same rule as
  the main topic: a lost alert costs more than a marked duplicate.
- **Unchanged:** the alert text, conditions and frequency. The website's copy carries the same lines as its own alert.
- **Code:** `quantum/notify.py` `fast_fallback`. It is not an engine source, so the forward test is untouched.
- **Configuration:** `quantum-site.yml` passes `FAST_NTFY_TOPIC`, `FAST_LANE_URL` and `FAST_EXPORT_TOKEN`. With any of
  them unset, the fallback is off.
- **Tests:** `tests/fastlane.test.mjs` (handoff) and `tests/test_fast_fallback.py`.

## Evidence it applies the production rule

`tests/test_fastlane.py` and `tests/fastlane.test.mjs`:

| Check | Result |
|---|---|
| Parity: 3,000 generated setups through `quantum/confirm_entry.py` (open_setup, snapshot, advance) and through `rule.js`, fed what production publishes | identical event, bar, plan and reasons in every case |
| Cases by outcome | READY 160, REJECTED 501, INVALIDATED 736, EXPIRED 144, no event 1,326 |
| The only allowed difference: SKIP on a new trading day | 133 cases, each verified to be only that |
| `round2` vs Python `round(x, 2)` | equal on 3,000+ values, including exact binary ties |
| Trading day vs `sessions.calendar` | equal on every trading bar of 2026 |
| Worker end to end, with a fake site, Twelve Data and ntfy | one send per setup, never twice; AGREED and CANCEL; a 429 retried on a later minute, never at once; never a stale resend; Received recorded; export token; kill switch; closed market |
| Mutation | rule.js 18 of 18 mutants killed, worker.js 13 of 13 |

## What it records

One record per setup event. Read it from `GET /export` (bearer token); `fast-lane-export` archives it hourly to the branch `fast-lane-records`. Each record holds:

| Group | Fields |
|---|---|
| Event | event and reasons |
| Times | t_bar_close, t_fetch, t_decide, every send attempt with its HTTP status, t_server_ack, t_phone_ack (the Received tap) |
| Prices | Twelve Data close of the bar; entry, SL, TP1, TP2, lot |
| At send | price now and its deviation from the entry against the $3.90 tolerance |
| Engine | its later result (AGREED / DISAGREED / ENGINE_SILENT, with status and reason); the CANCEL send |

Prices and times only: no account, balance, position or broker data.

These are the fields ENTRY-ACC-1 A2 scores. The grade is PROXY, because Twelve Data is a vendor mid. It becomes MT5-grade only with broker bid / ask from MetaApi (`quantum/mt5.py`), which also needs no PC.

## Costs and limits

| Item | Use |
|---|---|
| Cloudflare Workers free plan | 1,440 cron ticks a day; one Durable Object (SQLite, free) |
| Twelve Data (the pipeline's key) | at most 2 reads per close in total, across minutes, and only when a setup is pending or the website published a sweep watch for that bar (every close while gold trades; none at the weekend): ≤ 192 a day plus one price read per READY. The pipeline uses 384 of the free 800 |
| ntfy.sh | one message per READY, per SWEEP and per CANCEL, on the fast lane's own topic |

## Deploy, stop, remove (each needs the operator's approval)

1. **Secrets** (Settings → Secrets and variables → Actions):
   - `FAST_NTFY_TOPIC`: a new topic name, different from the production one. The workflow refuses the production topic.
   - `FAST_EXPORT_TOKEN`: any long random string.
   - `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `TWELVEDATA_API_KEY` and `GH_DISPATCH_TOKEN` (the scheduler's) already
     exist. When `GH_DISPATCH_TOKEN` is renewed, deploy the fast lane again as well as the scheduler.
2. **Deploy:** Actions → **fast-lane** → Run workflow → `deploy`. The summary prints the address and the `/health` check.
3. **Phone:** subscribe to `FAST_NTFY_TOPIC` in the ntfy app.
4. **Records:** set the repository variable `FAST_LANE_URL` to the printed address.

| To | Run fast-lane with |
|---|---|
| Stop at once (kill switch) | `disable`: it stays deployed and does nothing |
| Remove completely | `delete` |
| Check both ways to the phone | `test`: two marked test messages |

Production is never touched, so neither affects the engine, the phone alerts, the records or the forward test.

## Not changed

- `quantum/` engine files, `config.py` and the freeze key;
- the production alert path and topic;
- the relay and the scheduler.

The only production-side change is six fields added to `alerts.c1` in `index.json` (`plan_cfg`, `last_bar`, `mt5_offset`, `cap_usd`, `win_bars` and `rr_min`). No alert text or decision changes; they let this Worker read the same numbers the rule uses.
