# Report G — Final readiness assessment (2 Dec 2026)

## Classification by component

| Component | Classification | Basis |
|---|---|---|
| Production integrity: code, freeze key in force, Pine references, tests | **Production verified** | `178a22a1` in every run; key `0302…:478383…`; protected check PASS; 1,375 Python tests and 6 JavaScript test files pass (Report A). Caveat: the mandate names a superseded key (G-11). |
| Spot price data (Twelve Data XAU/USD) | **Production verified** | 0 missing bars in gold trading hours over 60 days at 5m / 15m / 30m / 1h. The vendor's 15m and 1h bars equal the 5m aggregation. No duplicates; no OHLC faults (Report A, `evidence/feed_audit_2026-12-02.json`). |
| Macro and confirmation feeds | **Production verified, with a defect** | No look-ahead in the votes (previous completed bar). The S&P 500 and VIX values used are often hours to days old (G-07). The FRED 2-year display has a look-ahead (G-15). |
| Phone alerts | **Partly verified** | Server acceptance 796 / 801. Phone receipt NOT VERIFIABLE. Latency defect: median 6.6 minutes, with a median $3.69 of the move gone (G-02). |
| Engine entry signals | **Insufficient evidence; forward testing required** | Live 60.0% [43.6, 74.4] on 35 at +$10 / −$13, against no-edge 56.5% and break-even about 60%. B15d continues (started 21:11 UTC 2 Dec). |
| Mechanisms A–O, combinations, timeframes, filters | **Research only: no edge** | B34: 0 of 296 units SUPPORTED; out-of-sample 56.79% against matched random 56.21% (Report C) |
| Probability / ML models | **Not suitable** | Out-of-sample Brier skill ≤ 0 against a constant 56.5%; AUC 0.50–0.51; walk-forward with no positive year (Report C5) |
| Time Machine method (Day Trader Skill) | **Not suitable** | NOT RELIABLE on gold: skill −0.003 (random entries) and −0.021 (mechanism trades); slope 0.41 / −0.43 (Report D1.6) |
| External skill packs (3 repositories) | **Not suitable** | No XAUUSD TP-first capability. Crypto execution with private keys and unattended `claude -p` automation must not be installed (Report D). |
| Cost model and the $650 cap | **Insufficient evidence** | Costs mostly assumed (G-04). The cap is breached by gaps (G-03). |

## Overall

**The system is NOT SUITABLE FOR LIVE TRADING as a source of high-probability +$10-before-the-stop entries.**

1. **What is verified:** it is a correctly deployed, well-tested, honest decision-support display. Its integrity is verified.
2. **What is not:** its accuracy claim is not. The probability that +$10 comes before a $13 stop is the geometry, 56.5%.
   - No rule, combination, timeframe, filter, model or external method separates better entries from worse ones out of sample.
   - The expectation after modelled costs is negative, about −$44 per $650-risk trade.
3. **The decision for every alert is NO TRADE — INSUFFICIENT EVIDENCE.**
   - The TP-first probability must be stated as **UNVERIFIED (geometric 56.5%)**.
   - No percentage may be presented as a probability.
   - Kelly stays disabled.

## What would change this classification

Only the gates of Report F, in order:
1. Execution integrity (fast lane, the loss cap).
2. Cost truth (broker data).
3. New information (the operator's record, broker prices, an event calendar).
4. A forward test that passes its pre-registered gate with measured costs.
5. Then a calibrated probability.

No backtest on 2020–2026 can change it. Those data have been searched 1,950 times without an edge.

## Production protection in this phase

| Item | State |
|---|---|
| Freeze key in force | `0302b60eab39b86c:478383aa922bb788`, unchanged |
| Engine, configuration, alert conditions, Pine references | Unchanged |
| Forward tests and ledgers | Unchanged; B15d running |
| New dependencies in production | None. scikit-learn 1.6.1 ran in a scratch environment for B34 only. |
| Pull requests | None opened. The research and this audit are on the working branch only. |
