# Report E — Missing capabilities and the ranked gap register (2 Dec 2026)

**PROVEN** means measured in this audit or recorded in an existing evidence file. **HYPOTHESIS** means a plausible improvement that no data here can confirm yet.

"Production change" means the change touches the website, the alerts or the engine. An engine source change restarts the forward test (freeze key). Every production change needs separate approval.

## Summary, ranked

| ID | Gap | Severity | Type | Production change? |
|---|---|---|---|---|
| G-01 | No entry source or model shows a TP-first edge over matched random at +$10 / −$13; net expectancy is negative after costs | **Critical** | PROVEN | No (nothing to deploy) |
| G-02 | Alerts arrive a median 6.6 minutes after the decision; a median $3.69 of the move has already happened | **Critical** | PROVEN | Yes: deployment of the built fast lane (not the engine) |
| G-03 | The $650 maximum loss is not enforceable through gaps (historical $2,922–6,061 on $650 plans) | **High** | PROVEN | Yes: a plan rule and alert text |
| G-04 | Costs mostly assumed; the flat $0.30 spread is below the measured $0.45–0.80 | **High** | PROVEN | Later: the engine's cost input |
| G-05 | No executable bid / ask or broker price feed; research and alerts use vendor mid prices | **High** | PROVEN | No (data access) |
| G-06 | The operator's own MT5 trade record has not been evaluated (requested, not supplied) | **High** | HYPOTHESIS (it may hold an edge the rules lack) | No |
| G-07 | Stale macro values count as valid: S&P 500 value > 8 h old on 47.5% of 15m bars, VIX on 65.2%; limit 5 days | Medium | PROVEN | Yes, engine (restarts the forward test) |
| G-08 | No historical economic-event calendar; news exclusion can only be a schedule proxy | Medium | PROVEN | No (data) |
| G-09 | Phone receipt not verifiable (801 of 801); 5 sends lost to HTTP 429 | Medium | PROVEN | Yes, delivery path |
| G-10 | In-sample frequencies (WR, ROLL, TP-touch %, analog) beside alerts can be read as probabilities | Medium | PROVEN | Yes, display only |
| G-11 | The mandate's freeze key `1f88…` is not production's `0302…:478383…` | Medium | PROVEN | No (an operator decision) |
| G-12 | Spot vs GC cross-check mislabels the 25 Nov futures roll as "unexplained"; spot 5m bars trail futures by part of a bar | Medium | PROVEN | No (audit tool) |
| G-13 | Multiple-testing burden: 1,950 trials on this history; out-of-sample data reused by B32–B34 | Medium | PROVEN | No |
| G-14 | Order flow / depth / tick data absent; spot has no volume (futures volume is a proxy) | Medium | HYPOTHESIS (information not yet tested) | No |
| G-15 | 2s10s curve on historical dashboard bars uses the FRED 2-year value of its own day (display look-ahead) | Low | PROVEN | Yes, engine source (display field) |
| G-16 | The toolbar label "Δ volume" does not say it is COMEX futures volume (the tooltips do) | Low | PROVEN | Yes, display only |
| G-17 | TradingView runs the developed Pine line (Q7.2-B5), not production; dashboards differ by design | Low | PROVEN | No (awareness) |
| G-18 | The TradingView compiler was not run in this audit (static checkers only) | Low | PROVEN | No |

## Detail

### G-01 — No demonstrated TP-first edge (Critical, PROVEN)

| Field | Content |
|---|---|
| Description | Every entry rule tested on gold at +$10 / −$13 hits the target first at the geometric rate (56.5%), within about a point of matched random entries. This covers B32's six families, B33's 32 units, B34's 74 primary and 222 filtered units, three model families with two calibrations, the Time Machine method, and the live engine, C1, B9 and B16 records. Net expectancy is negative after modelled costs. |
| Evidence | B34: out-of-sample 84,537 trades, 56.79% against random 56.21%, net −$44 per trade, 0 units SUPPORTED. B33: 0 of 32. Live engine: 60.0% [43.6, 74.4] on 35. C1: 51.2% on 121. Models: out-of-sample Brier skill ≤ 0 and AUC 0.50–0.51 (Report C). |
| Impact on TP-first | It *is* the TP-first problem: the probability is the geometry |
| Root cause | On this data (vendor mid-price OHLC, 5m–4h), the price-derived patterns carry no information about the next $10-vs-$13 race beyond the geometry. Matched random entries at the same time of day, volatility and direction do as well. |
| Proposed solution | Stop searching rule combinations on this history (G-13). Test only information the data does not contain: G-05, G-06, G-14. Every new idea goes through a registration and a forward test. |
| Required data | Broker executable quotes and fills; the operator's own trade record; order flow (if obtainable) |
| Testing methodology | B33 / B34 harness: pre-registration, matched random, day-block bootstrap, Holm, net R lower bound > 0; then a registered forward test |
| Expected measurable benefit | Unknown. No current evidence supports a benefit. |
| Implementation risk | High if any rule is deployed as "accurate" without this. Low for research. |
| Production change | No |

### G-02 — Alert latency eats the move (Critical, PROVEN)

| Field | Content |
|---|---|
| Description | The site pipeline runs every 15 minutes, about 2 minutes after each close, and takes minutes. Engine OPEN alerts were accepted by ntfy a median 6.6 minutes after the signal bar closed (range 3.0–9.2; n = 11). Spot had moved a median +$3.69 in the alert's direction by then (range −$5.81 to +$25.28). |
| Evidence | `evidence/alert_latency_2026-12-02.txt`; tool `tools/alert_latency.py` |
| Impact on TP-first | Entering at the alert's price is usually not possible. Entering at market after a $5 move turns +$10 / −$13 into +$5 / −$18. That geometry's no-edge rate is 78%, but the net payoff falls. C1, which waits for a $15 move, records 51.2%: below no-edge. |
| Root cause | A batch pipeline on GitHub Actions. The fast lane, which runs within seconds of the 15m close, is built and tested but **not deployed** (the `fast-lane` workflow has never run). |
| Proposed solution | Deploy the fast lane. This needs the two secrets (`FAST_NTFY_TOPIC`, `FAST_EXPORT_TOKEN`) and the operator's approval. Measure alert-to-close latency and the price move at receipt. |
| Required data | The ntfy delivery log (exists); the fast lane's own log |
| Testing methodology | At least 50 alerts: median latency, and the price move between close and acceptance, against the current path |
| Expected measurable benefit | Latency from minutes to seconds (design target). The share of the move lost before the alert should fall towards 0. It does not create an edge (G-01). |
| Implementation risk | Low for the engine (no signal change). Operational: a Cloudflare Worker, Twelve Data read limits (capped at 2 per close). |
| Production change | Yes: deployment, no engine change |

### G-03 — The $650 cap is breached by gaps (High, PROVEN)

| Field | Content |
|---|---|
| Description | Stops are not guaranteed. Price can open beyond the stop after the weekly closure, the daily break or a release. |
| Evidence | `docs/final_audit/BROKER_COST_VALIDATION.md`: worst historical gap losses $6,061 (W5) and $2,922 (W7) on $650 plans |
| Impact on TP-first | None on the rate. It breaks the risk limit, which the operator set as a maximum. |
| Root cause | Plans can stay open across closures; the stop is a market order |
| Proposed solution | A registered rule: no new plan within N minutes of a closure, and open plans flagged or closed before it. Measure the realised worst loss. |
| Required data | Closure calendar (exists); broker gap fills (G-04) |
| Testing methodology | Replay on the store's history: worst-loss distribution with and without the rule; then forward |
| Expected measurable benefit | Worst loss bounded near $650 plus slippage |
| Implementation risk | Fewer alerts before closures |
| Production change | Yes: alert and plan rule (approval) |

### G-04 — Costs mostly assumed (High, PROVEN)

| Field | Content |
|---|---|
| Description | The engine's cost is $0.77 per oz round trip, with a flat $0.30 spread. The broker's spread was measured at $0.45–0.52 in Asia and about $0.80 near the New York close. Commission, contract size, slippage and swap are assumed. Fills were never compared with the model. |
| Evidence | `docs/final_audit/BROKER_COST_VALIDATION.md` |
| Impact on TP-first | Break-even moves from about 60% upward as spread rises. Every net result here may be optimistic. |
| Root cause | No broker statement or symbol specification supplied |
| Proposed solution | A read-only MT5 statement and symbol specification. Measure spread by session, slippage and commission, then re-run B33 / B34 economics with measured costs. |
| Required data | MT5 account history export, symbol specification (operator) |
| Testing methodology | At least 100 fills: measured against modelled cost per session; break-even recomputed |
| Expected measurable benefit | Correct break-even and net expectancy. No change to TP-first. |
| Implementation risk | Private data must not enter the public repository (operator constraint) |
| Production change | Later (the engine's cost input) |

### G-05 — No executable prices (High, PROVEN)

| Field | Content |
|---|---|
| Description | Research uses Twelve Data mid prices. Production alerts quote the vendor's spot plus the operator's manual MT5 offset. No bid / ask, no broker feed (MT5 or MetaApi not connected). TradingView and OANDA are display only. |
| Evidence | Report A2; `quantum/data/sources.py` |
| Impact on TP-first | The race is measured on mids. A buy needs the ask to reach the target, and a sell the bid. |
| Root cause | No broker data connection |
| Proposed solution | A read-only broker price export (MT5 tick history or a MetaApi read token), only with operator approval and at $0 if possible |
| Required data | Broker ticks or bid / ask bars |
| Testing methodology | The +$10 / −$13 race on bid / ask against mid on the same entries |
| Expected measurable benefit | A truthful TP-first rate (expected slightly lower on bid / ask) |
| Implementation risk | Credentials handling |
| Production change | No |

### G-06 — The operator's discretionary record is unmeasured (High, HYPOTHESIS)

| Field | Content |
|---|---|
| Description | The target describes a discretionary method. No rule tested reproduces an edge, but the operator's own executed trades have never been measured against matched random. |
| Evidence | Requested on 2 Dec; not supplied |
| Impact on TP-first | Unknown. It may show information a human uses that the rules lack, or confirm it does not exist. |
| Root cause | No data |
| Proposed solution | The operator supplies the trade list privately. Measure TP-first at +$10 before each trade's own stop against matched random, with costs. |
| Required data | Trade list: time, side, entry, stop, exit (kept out of the public repository) |
| Testing methodology | B34 statistics on the list; at least 30 decided for any verdict, about 600 for a +5-point edge |
| Expected measurable benefit | Unknown |
| Implementation risk | Privacy (operator constraint) |
| Production change | No |

### G-07 — Stale macro inputs treated as current (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | A macro value is valid for up to 5 days (`quantum/features.py` `MACRO_STALE_DAYS = 5.0`). Measured on 15m gold bars over the last 60 days, the age of the value the engine uses: |

| Series | Older than 2 h | Older than 8 h | Maximum age |
|---|---|---|---|
| S&P 500 | 67.7% | 47.5% | 68.5 h |
| VIX (daily) | 91.3% | 65.2% | — |
| DXY, the 10-year (ZN=F), silver, EUR/USD | — | 1.0–2.6% | — |

| Field | Content |
|---|---|
| Evidence | `evidence/macro_age_2026-12-02.txt`; tool `tools/macro_age.py` |
| Impact on TP-first | Unknown and likely small. B32–B34 found no macro-based edge. It conflicts with "do not use stale macro data as a current confirmation signal". |
| Root cause | Pine `request.security` semantics carried into the port; S&P 500 trades only in the cash session |
| Proposed solution | A per-series age limit (for example, 2 bars of its own timeframe). Out-of-session values are excluded from the votes. |
| Required data | None |
| Testing methodology | Research replay of the engine with the limit against without it. B34 harness on TP-first; registration first. |
| Expected measurable benefit | Correctness. No TP-first gain is expected from the evidence. |
| Implementation risk | Changes the engine: freeze key restart (Amendment) |
| Production change | Yes, engine |

### G-08 — No event calendar (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | Mechanism O and the cost model's release windows use a schedule proxy (08:30 New York weekdays, 14:00 Wednesdays). No historical calendar exists in the data. |
| Evidence | `research/registrations/B34.json` O; B34 §4 (O changes TP-first − random by +0.1 points) |
| Impact on TP-first | Unknown. The proxy shows none. |
| Root cause | Data |
| Proposed solution | A historical calendar with actual release times and impact, from a $0 source if one exists (for example, a published calendar export) |
| Required data | Calendar 2020–2026 |
| Testing methodology | O re-tested with true events (registration first) |
| Expected measurable benefit | Unknown |
| Implementation risk | A new external dependency |
| Production change | No |

### G-09 — Delivery not verifiable; rate limits (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | 796 of 801 messages were accepted by ntfy. Phone receipt and display are NOT VERIFIABLE for all 801. 5 sends were lost to HTTP 429, all on the breakout stream. No duplicates (0 of 929 event keys sent twice). |
| Evidence | `evidence/delivery_status_2026-12-02.txt` |
| Impact on TP-first | A missed or late alert is a missed or worse entry |
| Root cause | ntfy gives no device receipt; bursts of breakout messages |
| Proposed solution | Batch the breakout stream within a run. Add an operator acknowledgement (a tap action) if ntfy supports it at $0. |
| Required data | Delivery log |
| Testing methodology | 429 count and acknowledgement rate over 30 days |
| Expected measurable benefit | 0 rate-limit losses; measured receipt |
| Implementation risk | Low |
| Production change | Yes, the delivery path |

### G-10 — In-sample frequencies near decisions (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | The dashboard shows analog win rates (WR, ROLL) and TP touch percentages ("analog frequency"). They are labelled in-sample or "NOT CALIBRATED", yet they sit beside the plan. |
| Evidence | Report A7; `site/app.js` |
| Impact on TP-first | Misleading confidence |
| Root cause | Display of research quantities |
| Proposed solution | Show "TP-first probability: UNVERIFIED (geometric 56.5% at +$10 / −$13)" in the alert and plan, per the strict mandate's Section 9 format. Already proposed; awaiting authorisation. |
| Required data | None |
| Testing methodology | Dashboard field map and tests |
| Expected measurable benefit | No unverified probability shown |
| Implementation risk | Low |
| Production change | Yes, display only (approval) |

**Update 3 Dec (operator: "confirm alerts with percentage probability based on true facts & figures").** The confirm alerts, the website card and the fast lane now state the **measured** chance of each target before the $13 stop:
- the rates: +$10 56.2%, TP1 +$13 49.9%, TP2 +$20 39.1%, from 74,000–77,000 gold entries per target (`research/registrations/BASE-RATES.json`);
- the break-even chance and the expected result at the alert's own cost.

This replaces "UNVERIFIED (geometric 56.5%)" with the measured figure. No model output is shown.

### G-11 — Freeze key in the mandate (Medium, PROVEN)

Report A1. The operator confirms which key is meant. If it is the old key, rolling back is a production change with its own approval, and a forward-test restart.

### G-12 — The cross-check reference is futures, not spot (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | The weekly `xcheck-prices` run compares Twelve Data with GC=F, removing the premium per New York day. On 25 Nov the front month rolled. The GC − spot basis stepped from −$1.13 to +$24.45 that day (`evidence/feed_audit_2026-12-02.json`). The run flagged 10 "unexplained" differences of $28–30, on bars before the roll inside that day. |
| Lag | At 5m, the return correlation with GC is 0.80 at lag 0 and 0.15 with GC one bar earlier: spot bars trail futures by part of a bar. At 15m and 1h there is no lag. |
| Proposed solution | A roll-aware premium (per contract) in the audit tool, and Dukascopy spot as the default second reference (the tool supports `--ref dukascopy`) |
| Production change | No |

### G-13 — Multiple-testing burden (Medium, PROVEN)

| Field | Content |
|---|---|
| Description | `research/trials.jsonl` holds 1,950 trial lines. B32, B33 and B34 reused the same out-of-sample period. Any future "discovery" on 2020–2026 must be treated as likely chance. |
| Proposed solution | New hypotheses are tested on fresh data only: forward tests, or a data source never read. Report the deflated Sharpe with the trial count (`quantum/research/harness.py`). |
| Production change | No |

### G-14 — Order flow / depth (Medium, HYPOTHESIS)

| Field | Content |
|---|---|
| Description | Spot gold has no exchange volume. The engine uses COMEX futures volume as a proxy, and labels it so. Depth, order flow and tick-level data are absent. Earlier research: `research/ORDER_FLOW_RESEARCH.md`. |
| Required data | CME market-by-order for GC / MGC (costly), or the broker's tick volume (a weak proxy) |
| Constraint | The operator's $0 budget probably rules out CME data |
| Production change | No |

### G-15 to G-18 (Low)

- **G-15:** `quantum/features.py` line 353 aligns the FRED 2-year on its own date. Display only (`report.py` line 673). The fix (close[1]) touches an engine source file and so changes the freeze key. Bundle it into the next approved amendment.
- **G-16:** the toolbar label "Δ volume" could read "Δ volume (GC futures)". Display only.
- **G-17:** TradingView shows the developed line (Amendment 6, display only). A label is enough.
- **G-18:** the TradingView compiler was not run. Production is the Python site; the Pine files are frozen references with green static checks.

## What the system cannot do today, against the target

| Target element | Status |
|---|---|
| +$10 before the stop with the highest defensible probability | The defensible probability is the geometry, 56.5% at a $13 stop. No higher figure is supported (G-01). |
| "Best entry price" | Not achievable through the current alert path (G-02) |
| Maximum loss $650 including costs | Not guaranteed through gaps (G-03); costs not verified (G-04) |
| "Accurate, validated, calibrated" alerts | Integrity validated (Report A). Accuracy and calibration: **not demonstrated**. No probability may be shown (Report C5). |
