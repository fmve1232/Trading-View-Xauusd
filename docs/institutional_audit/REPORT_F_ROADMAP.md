# Report F — Prioritised improvement roadmap with validation gates (2 Dec 2026)

**Rules for every step**
- Nothing is implemented in this phase.
- A step that changes production goes to the operator separately, for approval.
- A step that changes an engine source file restarts the forward test under a new amendment.
- A step that ends at a gate stops there unless the gate passes, and the outcome is recorded as measured.

## Phase 0 — Operator decisions (no code)

| # | Decision | Why | Gate |
|---|---|---|---|
| 0.1 | Which freeze key the mandate means: `0302…:478383…` (production now), or a rollback to `1f88…` | G-11 | Written confirmation |
| 0.2 | Supply, privately and outside the public repository: the MT5 account history and symbol specification, and the operator's own trade list | G-04, G-05, G-06 | Files received |
| 0.3 | Authorise the alert format that states "TP-first probability: UNVERIFIED (geometric 56.5% at +$10 / −$13)" and "NO TRADE — INSUFFICIENT EVIDENCE" | G-10; Report C5 | Approval |
| 0.4 | Provide the fast-lane secrets (`FAST_NTFY_TOPIC`, `FAST_EXPORT_TOKEN`), $0 | G-02 | Secrets present; the `fast-lane` workflow runs |

## Phase 1 — Execution integrity (production, no engine change; each needs approval)

| # | Step | Gap | Validation gate |
|---|---|---|---|
| 1.1 | Deploy the fast lane (built, 2 Twelve Data reads per close) | G-02 | Over at least 50 alerts: median close-to-acceptance latency under 60 s, and the price move at acceptance reported. Compared with the current path's 6.6 min and $3.69. |
| 1.2 | Display "UNVERIFIED" instead of any in-sample percentage beside a plan | G-10 | Dashboard tests and field map; no percentage shown without a validated source |
| 1.3 | Closure rule: no new plan within the registered window before the weekly closure and the daily break; open plans flagged | G-03 | Replay of the store: worst loss per plan ≤ $650 + measured slippage; then 60 days forward with no plan held across a closure |
| 1.4 | Batch the breakout messages within a run | G-09 | 0 HTTP 429 in 30 days |

## Phase 2 — Cost and price truth (research; then an engine-input amendment if it changes)

| # | Step | Gap | Gate |
|---|---|---|---|
| 2.1 | Measure spread by session, commission, slippage and stop fills from the MT5 history (Phase 0.2) | G-04 | At least 100 fills; a cost table per session with intervals |
| 2.2 | Re-run the B33 frontier and B34 economics with measured costs | G-04 | Break-even and net $ per trade recomputed. Expected: more negative, since measured spread is above the model. |
| 2.3 | Race +$10 / −$13 on broker bid / ask where available | G-05 | TP-first on bid / ask against mid on the same entries |
| 2.4 | If measured costs differ from `config.py`: an amendment to the engine's cost input | G-04 | Approval; forward restart |

## Phase 3 — New information (research only; registration before any outcome)

| # | Step | Gap | Gate to continue |
|---|---|---|---|
| 3.1 | The operator's trade list against matched random, at +$10 before each trade's own stop, with measured costs | G-06 | SUPPORTED by the B33 / B34 rule. With fewer than about 600 decided trades, report the interval only. |
| 3.2 | A historical event calendar (if obtainable at $0); re-test news exclusion | G-08 | As above |
| 3.3 | Order flow / tick volume (only if obtainable at $0) | G-14 | As above |
| 3.4 | **Not recommended:** any further OHLC rule or indicator search on 2020–2026 | G-13 | — (1,950 trials; no edge found) |

## Phase 4 — Forward validation (only if Phase 3 produces a SUPPORTED unit)

| # | Step | Gate |
|---|---|---|
| 4.1 | Register the unit as a website shadow forward test: no phone, an append-only ledger, matched random computed live | Registration approved |
| 4.2 | Run until the pre-registered n: at least 150 decided for a +10-point edge, 600 for +5 | TP-first − matched random > 0 with one-sided p < 0.05; net R 95% lower bound > 0 with measured costs; independent recomputation of the ledger |
| 4.3 | Only then propose an amendment to put it on the phone, labelled with its forward interval | Approval |

## Phase 5 — Probability display (only after Phase 4)

| # | Step | Gate |
|---|---|---|
| 5.1 | Fit a calibration on the forward ledger of the approved unit | Brier skill against the geometric constant > 0 with a 95% lower bound > 0, and a calibration slope of 0.8–1.2, on forward data not used to fit |
| 5.2 | Show the calibrated probability with its interval | Approval |
| 5.3 | Kelly stays disabled until 5.1 has passed and payoffs are measured with broker fills | — |

## What each phase can and cannot deliver

| Phase | Can deliver | Cannot deliver |
|---|---|---|
| 1 | Alerts within seconds, an enforceable loss cap, no unverified percentages | A higher TP-first rate |
| 2 | True break-even and net expectancy | A higher TP-first rate |
| 3 | A test of information the rules have never had | A guaranteed edge (none is promised) |
| 4–5 | A validated, calibrated probability, if an edge exists | Anything faster than the sample size allows: 1–2 decided signals a day means months to years |

**Not recommended, with the evidence**
- Installing any of the three GitHub skill packs (Report D).
- Enabling Kelly.
- Widening the stop to raise the hit rate (B33 Part A: a higher rate is bought with larger losses; net negative at every stop).
- Adding indicators for confluence (B34 §4: M and O add under 1 point while removing 8–66% of trades).
