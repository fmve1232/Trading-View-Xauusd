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
| Twelve Data (the pipeline's key) | at most 2 reads per close, and only while a setup is pending: ≤ 192 a day plus one price read per READY. The pipeline uses 384 of the free 800 |
| ntfy.sh | one message per READY and per CANCEL, on the fast lane's own topic |

## Deploy, stop, remove (each needs the operator's approval)

1. **Secrets** (Settings → Secrets and variables → Actions):
   - `FAST_NTFY_TOPIC`: a new topic name, different from the production one. The workflow refuses the production topic.
   - `FAST_EXPORT_TOKEN`: any long random string.
   - `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` and `TWELVEDATA_API_KEY` already exist.
2. **Deploy:** Actions → **fast-lane** → Run workflow → `deploy`. The summary prints the address and the `/health` check.
3. **Phone:** subscribe to `FAST_NTFY_TOPIC` in the ntfy app.
4. **Records:** set the repository variable `FAST_LANE_URL` to the printed address.

| To | Run fast-lane with |
|---|---|
| Stop at once (kill switch) | `disable`: it stays deployed and does nothing |
| Remove completely | `delete` |

Production is never touched, so neither affects the engine, the phone alerts, the records or the forward test.

## Not changed

- `quantum/` engine files, `config.py` and the freeze key;
- the production alert path and topic;
- the relay and the scheduler.

The only production-side change is six fields added to `alerts.c1` in `index.json` (`plan_cfg`, `last_bar`, `mt5_offset`, `cap_usd`, `win_bars` and `rr_min`). No alert text or decision changes; they let this Worker read the same numbers the rule uses.
