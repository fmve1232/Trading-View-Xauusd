# Report H — Final trading-readiness verdict (forensic audit, 2026-12-07)

## Verdict

# 1. NOT READY — NO DEMONSTRATED EDGE

## The evidence for it

1. **The race equals the no-edge rate.**
   - On 77,625 decided hourly entries (2020-04 → 2026-12-07, both directions), P(+$10 before a $13 stop) = **56.2%**, against 13 / 23 = 56.5% for a driftless price.
   - The same holds within 0.3 points for every stop of $8 / $13 / $20 and target of $10 / $15 / $20 (B35, `research/B35_RESULTS.md` §2).
   - Session, volatility regime and the minutes around US releases do not change it (56.1–56.3%).
2. **After costs every geometry loses.**
   - Break-even at $13 / $10 is 62.8%; the measured rate is 56.2%.
   - Net result: −0.107 R per trade, about **−$43** per trade on the $650 plan, before swap.
3. **No tested entry rule beats matched random entries after costs.**
   - Earlier studies:
     - B1–B31 and W1–W13 (RECORDED);
     - B32–B34: 74 mechanism × timeframe units, 222 filtered units and three ML models.
   - B35 adds 11 Bayesian / competing-risk / regime / change-point / entropy / volatility / conditional / cross-asset / sweep / trend / combined techniques:
     - Brier skill −0.0009 … +0.0007;
     - AUC 0.49–0.52;
     - no selection above matched random after Holm;
     - every selected set negative after the broker's costs.
4. **The live records are negative or too small.**
   - H4 Playbook: 5m **−0.143 R** (n 471) and 1h **−0.288 R** (n 42) under key `1f88…`, both intervals below 0 (reproduced exactly).
   - Engine-signal tests: never 30 decided results under one key; B15e 0.
   - C1: 51.2% on 121.
5. **No calibrated probability exists.**
   - The engine `p` is not calibrated (Amendment 12).
   - The confirm-alert figures are base-rate frequencies of the geometry.
   - No technique passes a calibration test (B34, B35).
6. **The historical "out-of-sample" data is no longer out of sample.**
   - Every period up to 2026-12-02 22:00 has been read by 22 registrations (23 with B35).
   - Any future positive result on it would be a second look. Only forward data can decide.

## What would change the verdict

- **To 2 (RESEARCH PROMISING):** a forward-only, preregistered test of a specific rule shows a lift over matched random whose lower bound is above 0 after the programme-level correction. The closest candidate is trend continuation (Report G rank 4).
- **To 3 (FORWARD TEST APPROVED):** criteria 1–2 and 4–5 of Report G §1 are met on forward data.
- **To 4 (LIVE-TRADING RESEARCH GATE PASSED):** all eight criteria are met, with broker-verified costs and a second forward period.

## On the 90% aspiration

- **Unsupported.** No rule, filter, model or confirmation selects entries above about 62% at +$10 / $13, against a random 56–58%.
- A 90% hit rate is reachable only by widening the stop to about $90, and that has a negative expectancy after costs.
- The number was not manufactured, and must not be shown.

**The evidence supports NO TRADE.**
