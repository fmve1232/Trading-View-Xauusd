# Shadow entry checker: design, test plan, files, risks and rollback

**Update, 29 Nov (operator: "be independent without using MT5 PC for notifications"):** the alert path is now the
PC-free fast lane, `fastlane/README.md` (ENTRY-ACC-1 amendment A2). The MT5 EA described below is no longer needed for
alerts. MT5-grade prices for acceptance come from MetaApi in the cloud (`quantum/mt5.py`), also without a PC.

**Status:** DESIGN ONLY.
- Nothing here is deployed, and nothing sends a phone alert or places a trade.
- Deployment needs the operator's explicit approval (mandate 29 Nov, section 2).

## 1. Root cause of the 25% (verified 29 Nov against independent records)

**Records checked.** Each C1 setup's recorded "price at alert" was compared with two independent sources:
- the stored Twelve Data 5-minute bar at the alert time;
- the phone delivery log.

All four prices lie inside the independent bar, so the 25% measurement stands. Grade: PROXY (vendor mid), not MT5.

| Setup | Confirming close (PKT) | Alert at | Delay | Entry | Price at alert | Deviation | Cause |
|---|---|---|---|---|---|---|---|
| #1 SELL | 18 Nov 00:45 | 00:51:30 | 6.5 min | 3849.42 | 3848.12 | +1.30 | within $3.90 |
| #2 SELL | 18 Nov 05:30 | 05:36:12 | 6.2 min | 3831.37 | 3824.59 | +6.78 | price ran $6.78 its way during the delay. The entry line was also second in its message (fixed later in production) |
| #5 SELL | 20 Nov 20:30 | 20:36:54 | 6.9 min | 3531.44 | 3547.00 | −15.56 | **genuine reversal during the delay**: the 5m bars went to 3526.83, then to 3561.18 within minutes |
| #6 SELL | 20 Nov 21:30 | 21:37:50 | 7.8 min | 3541.53 | 3545.74 | −4.21 | price moved $4.21 against during the delay |

**Correction.** An earlier report attributed setup #5 to the stale weekend quote (GA-29). That was wrong:
- #5 was mid-session on Thursday 20 Nov, and its bars are genuine.

**Verified root cause.** All three failures share one cause: **price moved more than $3.90 during the 6–8 minutes** between the confirming close and the alert.
- None was caused by a stale or bad price.
- The broker offset was not measurable for these alerts (no MT5 prices at those times).

**Why the delay exists.** The alert is produced by the 15-minute GitHub Actions job, which waits for the next scheduled start and then downloads and computes. Measured, signal close to server acceptance: new engine ideas (OPEN) median 7.1 min, max 9.2 (n = 9); repeats of an open idea (REPEAT) median 7.1 min, max 9.4 (n = 11); C1 confirmations 6.2–7.8 min (n = 4). *Corrected 29 Nov:* the first version called all 20 engine alerts "entry alerts".

**Ceiling.** How often gold stays within $3.90 of a bar close, after:

| 5 min | 10 min | 15 min |
|---|---|---|
| 76.7% | 64.4% | 55.9% |

Data: Twelve Data 5-minute bars, 1–27 Nov, active bars. **No strategy can reach 90% while alerts come from that job.**

**Other failures in the delivery log** (since 15 Nov):
- **3 alerts lost to HTTP 429**, all monitoring alerts, none a C1 entry:
  - 22 Nov 23:52 UTC, M15 CONFIRMED;
  - 27 Nov 09:19 UTC, +$10 REACHED;
  - 27 Nov 09:19 UTC, M15 BREAKOUT.
- **1 alert recovered on retry:** 27 Nov 09:18 UTC, zone watch.

## 2. Shadow checker: technical design

**Purpose.** Apply the existing C1 price rule to live prices the moment the confirming 15m bar closes, and record what an ENTRY READY alert would have said and when.
- No message is sent and nothing is traded.
- The output is a record, used to measure latency and entry accuracy against the 7-minute production path.

### Architecture

```
MT5 terminal (operator's PC / VPS)    Finnhub ticks (existing relay, read-only client)
  EA: symbol, bid, ask, broker time     OANDA XAU/USD: a labelled REFERENCE, logged apart, never an MT5 price
        │ HTTPS POST every 1 s (token)        │ WebSocket (existing hub)
        ▼                                     ▼
  ┌──────────────────── new Cloudflare Worker "xau-shadow-entry" (separate from the relay) ────────────────┐
  │ Durable Object ShadowHub:                                                                              │
  │  - builds 15m bars from bid (and keeps the ask) per broker clock (UTC+2) and UTC                       │
  │  - every 60 s reads the published open C1 setups (site data/index.json -> alerts.c1.open: id, side,   │
  │    P0, opened time, structure markers) READ-ONLY from the public site                                  │
  │  - at each 15m close: invalid if $13 against P0; CONFIRMED if the close is >= $10 beyond P0;           │
  │    EXPIRED after 96 bars. Records PROVISIONAL READY with entry = close, the stop and targets           │
  │    (+$10 / +$15 / +$20), the bid / ask at detection and at validation, all timestamps                  │
  │  - when the next pipeline run publishes the engine's own C1 events, it reconciles: agreed /            │
  │    engine invalidated it (structure or opposite signal) / engine did not see it                        │
  │  - append-only log in Durable Object storage; GET /export (token) returns JSON lines                    │
  └───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
        │ GitHub workflow "shadow-export" (hourly) copies /export to branch shadow-entry-records (append-only)
        ▼
  audit/tools/entry_accuracy.py (extended) -> ENTRY-ACC-1 reports
```

### Stage timestamps recorded for every setup

| Stamp | Meaning |
|---|---|
| `t_bar_close` | the 15m bar close |
| `t_tick` | the first tick after the close, with its bid / ask |
| `t_detect` | the rule evaluated |
| `t_validate` | bid / ask re-read, deviation checked against $3.90 |
| `t_would_send` | when the alert would have been sent |

Phase 4 adds `t_server_ack` and `t_phone_ack` (from the Received button), on a separate test topic only.

**Latencies reported:**
- tick→detect;
- detect→validate;
- validate→would-send;
- for comparison, the production pipeline's measured 7.1 min.

### Rejections recorded, never dropped

Each rejection is recorded with its reason, and none sends anything:
- the executable price is outside $3.90;
- spread above the session's p95, measured from the EA's own bid / ask;
- the +$10 target is already passed;
- the last tick is more than 5 s old;
- no bar yet, or the bar is still forming;
- reopen gap: first ticks after a closure;
- the engine's later data contradicts the setup.

**Rule parity.** The price rules are ported from `quantum/confirm_entry.py` to JavaScript. A parity test replays the stored 15m bars and the recorded C1 setups through both, and fails on any difference in event or time.

**Not in the shadow.** It does not compute engine signals, BOS / MSS / CHoCH, or any frozen engine logic. Those stay in Python.

## 3. Entry-identification methodology and test plan (Phase 3)

**Data.** Dukascopy XAU/USD tick bid / ask, already reachable from GitHub Actions (`xcheck-dukascopy`).
- It gives real bid / ask and spread, and second-level timing, so latency and execution can be modelled.
- Twelve Data 5-minute bars remain the cross-check.
- MT5 M1 exports (operator) calibrate the broker offset.
- No backtest is presented as live evidence.

**Methods, compared on the same signals and the same stop and targets:**

| # | Method |
|---|---|
| 0 | Current: entry at the confirming 15m close, alert at the measured delay |
| 0f | The same rule, alert in seconds (the shadow checker's path) |
| 1 | Entry after a confirmed structure break (BOS / MSS) on M5 in the HTF direction |
| 2 | Entry on the retest of the broken level |
| 3 | Liquidity sweep (PDH / PDL, previous week, Asia / London / NY highs and lows), then M5 confirmation the other way |
| 4 | Pullback into a validated displacement zone |
| 5 | Limit order at a pre-defined retracement, valid only while the setup holds |
| 6 | Immediate entry when the expected deviation plus costs are within tolerance |

**Higher-timeframe direction** (H4 / D1) comes first; conflict means NO TRADE.

**Filters, kept only where they add measured value:** ATR, spread, session, news window, range vs trend, DXY / US10Y / EURUSD / XAGUSD.

**Registration before any run** (`research/registrations/B32-ENTRY.json`, to be written and committed first):
- definitions, partitions and metrics;
- independence rule: one setup per move; setups of the same side within 4 h and $15 are one cluster, as in production;
- multiple-testing correction: Holm across the 8 methods × 3 targets.

**Partitions:** chronological development, validation (once) and an untouched holdout, with walk-forward inside development.

**Metrics per method:**
- entry accuracy at $1 / $2 / $3.90, on executable bid / ask, under each latency;
- +$10 / +$15 / +$20 before the stop, after spread, commission and slippage;
- MFE and MAE (mean and median);
- time to target and time to stop;
- net R;
- matched random entries (same session, side, stop, targets and costs);
- Wilson 95% intervals.

**Limit-order rule (registered):** an unfilled limit is MISSED and counts against accuracy. Fill rate is reported.

**Retention.** A method is kept only if it beats its random baseline after costs on validation, and holds on the holdout. Anything else is retired from the shortlist; its records are kept.

## 4. Files and services that will be touched

**New, isolated:**
- `shadow/` (Worker source, `wrangler.toml` named `xau-shadow-entry`, its own Durable Object, README)
- `shadow/test/*.mjs` (node tests)
- `audit/tools/shadow_parity.py` and `tests/test_shadow_parity.py`
- `mt5/QuantumBidAsk.mq5` (EA: sends symbol, bid, ask and time only; no account data)
- `.github/workflows/shadow-deploy.yml` (manual dispatch only)
- `.github/workflows/shadow-export.yml` (hourly, writes branch `shadow-entry-records` only)
- `research/registrations/B32-ENTRY.json`, `research/b32_entry/`

**Read-only use:**
- the published site `data/index.json`;
- the relay's broadcast stream, as one more client. This needs the shadow Worker's address added to the relay's `ALLOWED_ORIGINS`, which is a one-line change to `relay/wrangler.toml` and **needs approval**. Without it, the shadow uses the EA only.

**Not touched:**
- `quantum/`, including the engine, `notify.py` and `confirm_entry.py`;
- `config.py`, the freeze key and the Pine files;
- `quantum-site.yml`;
- the production ntfy topic;
- the `forward-ledger` and `market-data` branches.

**Services:**
- Cloudflare Workers, the operator's account, existing `CLOUDFLARE_API_TOKEN` secret, new Worker name;
- GitHub Actions;
- Finnhub, through the relay only, so no second connection on the key.

**New secret:** `SHADOW_TOKEN`, entered by the operator in GitHub settings and in the EA inputs.

## 5. Risks, dependencies and rollback

| Risk | Mitigation |
|---|---|
| A second Finnhub connection could disconnect the relay | The shadow never opens one; it is a read-only client of the relay, or EA-only |
| Cloudflare free-plan request limits (100,000 / day) | The EA posts one batch per second while the market is open: about 86,000 / day. Batches every 2 s, or a paid plan, keep headroom. Measured on deploy |
| The JavaScript rule drifts from the Python C1 | The parity test fails CI on any difference |
| Clock skew (EA, broker, Cloudflare) | Each record carries all three clocks; skew is reported, not corrected silently |
| EA offline (PC off) | Records say NO MT5 DATA, and the setup counts as a failure under ENTRY-ACC-1. The OANDA reference stays in its own field and never fills an MT5 one (section 7). MT5-grade evidence counts only EA records |
| Private data | The EA sends no balance, positions or account number; export records hold prices and times only |
| Interference with production | None by construction: different Worker, storage, branch and topic. Production code is not changed |

**Dependencies:**
- the operator's MT5 desktop terminal running the EA while the market is open (Windows PC or VPS);
- approval to deploy the Worker and the two workflows;
- optionally, the one-line relay origin change;
- for Phase 3, Dukascopy downloads in Actions (reachable now);
- for acceptance, the weekly MT5 M1 export and trade history.

**Rollback:**
- **Kill switch:** set the Worker variable `SHADOW_ENABLED=false` (instant).
- **Stop the records:** disable the `shadow-export` workflow.
- **Remove completely:** `wrangler delete xau-shadow-entry` (manual workflow), and revert the one-line relay origin change if it was made.

Production state is never touched, so rolling back cannot affect alerts, records or the forward test.

## 6. What the acceptance test needs (ENTRY-ACC-1 A1)

Pass only if the **lower bound of the Wilson 95% interval is at least 90%**, on MT5-grade prices.

| Observed accuracy | Independent signals needed |
|---|---|
| 99% | 35 |
| 97% | 69 |
| 95% | 127 |
| 93% | 362 |
| 92% | 830 |

With 100 signals, passing needs **at least 96 within $3.90**.

## 7. Shadow architecture: A (MT5 script only) vs B (MT5 primary, relay backup)

Requested 29 Nov ("compare A and B ... recommend the safest"). Nothing below is deployed.

**What the relay streams.** The existing relay streams Finnhub `OANDA:XAU_USD`, the same feed as TradingView's OANDA chart, not the broker's.
- At Friday's close (27 Nov) the OANDA close was 3652.33, against the MT5 bid of 3654.27 and ask of 3654.84.
- The gap was $1.94–2.51: half the $3.90 tolerance.
- Source: `MT5_PRICE_RECONCILIATION.md`, TradingView section.

| Criterion | A: MT5 script only | B: MT5 primary, relay as backup |
|---|---|---|
| Accuracy of the price that is scored | The broker's own bid / ask: the price the operator trades | While the EA is down, scores OANDA prices that differed by $1.94–2.51 from the broker at Friday's close: PROXY grade at best |
| Price-source integrity | One source; nothing to switch | A failover switches source mid-record. Labelling it prevents a *silent* switch, but the series mixes two sources |
| Timestamps / sync | EA sends the tick time (broker clock), the PC's UTC and a sequence number; the Worker adds its receive time | The same, plus a second clock (Finnhub) whose offset to the broker is unmeasured |
| Latency | PC → Worker, one HTTPS hop. NOT MEASURED (no EA yet) | Relay WebSocket hop; NOT MEASURED for the shadow |
| Gaps | Visible as gaps: no data means the setup is a failure, never silently filled | Hidden by the backup unless every record carries its source |
| Reconnection | MT5 reconnects to the broker itself. EA queue + resend on HTTP failure. Terminal restart needs the host set up (section 8) | Adds the relay's own reconnect to Finnhub (single connection per key; a second client can disconnect it) |
| Disagreement detection | None by itself | Possible when both run: a large broker-vs-OANDA gap can be flagged |
| Duplicates | Sequence numbers; the Worker keeps the first copy per (terminal, sequence) | The same, plus overlap between two streams at each failover |
| Logging | One append-only log | Two logs and a failover log, all required to reproduce a score |

**Recommendation: A.** It is the safest because every scored price is the broker's own, and an outage shows up as a failure, never as a substitute price. That follows the mandate: do not silently switch between conflicting price sources, and use MT5-grade prices for acceptance.

The relay may still run beside A, as **reference only**:
- logged in its own field (`ref_oanda_bid` / `ref_oanda_ask`);
- used to flag disagreement and to show that the market is live when the EA is silent;
- never used to score, and never to fill an MT5 field.

That is A with an extra log line, not B. It needs the one-line relay origin change (section 4), which needs approval. Without it, A runs alone.

## 8. MT5 desktop / VPS requirements (nothing is assumed running)

**Readiness today: NOT VERIFIED.**
- No EA exists yet: `mt5/QuantumBidAsk.mq5` is planned in section 4.
- The cloud MetaApi reader (`quantum/mt5.py`) exists but has never been connected: no credentials, no MT5 records in the store.
- The operator's screenshots are from the MT5 **mobile** app; a desktop terminal has not been confirmed.

| Requirement | What is needed | How it is checked |
|---|---|---|
| Host | A Windows 10 / 11 PC or a Windows VPS running the MT5 **desktop** terminal (the mobile app cannot run an EA), logged in to the broker account, XAUUSD in Market Watch | The EA's first heartbeat reaches the Worker |
| Connection stability | Wired or stable broadband; for a VPS, one near the broker's server. The terminal's connection indicator stays green during market hours | Heartbeat gaps per day, reported |
| Script restart | MT5 starts at Windows logon (Startup folder or Task Scheduler) with the chart and EA saved in the profile. Windows auto-logon, sleep off, updates outside market hours. **Algo Trading stays OFF**: the EA only reads prices and needs no trading permission. Expected behaviour, to be verified on the operator's terminal | After a reboot, the heartbeat returns without anyone touching the PC |
| Timestamp sync | Windows time synced to an NTP server. Each record carries the tick time in ms (broker clock), the PC's UTC and the Worker's receive time. Skew is reported, never corrected silently | Skew median and p95 per day |
| Storage | The EA also writes every batch to a local CSV (the terminal's common files folder), so a network outage loses nothing | Daily file present; row count matches the Worker's |
| Transmission | HTTPS POST every 1–2 s to the shadow Worker. The WebRequest allow-list holds the Worker's address only. Token in the EA inputs (`SHADOW_TOKEN`). Failed batches are queued and resent with their sequence numbers | Sequence gaps = lost batches; duplicates dropped by sequence |
| Monitoring and alerts | Heartbeat every 10 s. The Worker marks the feed STALE after 30 s of silence while the market is open. A stale feed sends a notice on a **separate test topic**, never the production alert topic (needs approval) | STALE minutes per day, reported |
| Privacy | The EA sends symbol, bid, ask and times only: no account number, balance, positions or history | Code review of the EA; the export holds prices and times only |
| No automatic trading | The EA contains no order functions, and Algo Trading stays off | Code review; a test that fails if the EA source contains a trade call |

**What the operator must confirm before any of this is built or deployed:**
- whether a Windows PC or VPS will run MT5 desktop during market hours;
- approval to deploy the Worker and the two workflows;
- whether the relay origin change is allowed.
