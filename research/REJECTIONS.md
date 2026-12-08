# Permanently rejected methods

A method listed here is closed. It is not re-tested on the same data, its parameters are not changed, its trading
frequency is not raised, and no forward recorder is built for it.

It can be reopened only by a **new registered study** that rests on **genuinely new, independent evidence**. That study
is presented first as a written proposal and approved by the operator.

---

## Method E — liquidity-rejection stop-entry (REJECTED, operator decision 2026-12-08)

**Definition (B36, unchanged).**
- **Placed** only when the decision hour holds a sweep in the signal's direction: the previous trading day's high / low
  swept and closed back inside, else an equal-level sweep.
- **Order:** a stop-entry at the 5-minute decision bar's high + $0.05 (long) or low − $0.05 (short). It lives for 12 five-minute bars.
- **Fill:** when the ask (bid) reaches the level, at max(level, open ask) + $0.20 entry slippage.
- **Levels:** SL $13·s and TP $10·s, anchored to the next 5-minute open (s = price / 3600).
- **Sizing:** $650 risk including cost.

**What B36 recorded, and what it means.**
- In B36, Method E passed the registered P2 comparison against market entry: +0.120 R (validation) and +0.072 R (oos) per original signal, Holm p < 0.001.
- **That is a registered acceptance against market entry only.** It is **not** improved entry accuracy and **not** profitability.

**What B37 established** (`docs/multibot/b37/REPORT.md`; registration `research/registrations/B37.json`):

| Question | Finding (validation / oos) | Verdict |
|---|---|---|
| A. Better entry-price execution? | On the same signals E did 0.053 / 0.101 R worse than a market entry; it paid $0.41 / $1.33 per oz more | NOT DEMONSTRATED |
| B. Better signal selection? | Market entry on E's signals vs matched random: TP-first −2.3 / −1.6 points, net R −0.038 / −0.025; E's own trades vs matched random −0.049 / −0.050 R | NOT DEMONSTRATED |
| C. Reduced trading frequency? | E trades about 5% of signals. Not trading the other 95% (where market entry lost) is **102% / 107%** of its per-signal gain over market entry; its own trades take a little back | the whole effect |
| D. Positive net expectancy? | −0.174 / −0.133 R per trade; **−0.061 / −0.059 R even with zero costs**; per signal −0.009 / −0.006 R, below NO TRADE under every cost scenario and in every session, direction, volatility tercile, sweep type and year | NO POSITIVE NET EXPECTANCY |

**Correct reading.**
- Method E did not identify better prices, better conditions or a profitable trade.
- It reduced losses only by trading less.
- Not trading at all (0 R) is better than Method E.
- **Reduced trading frequency must never be reported as improved entry accuracy or profitability.**

**Limitations of this evidence.**
- **Read data.** Every scored period (2023-01 → 2026-12) had been read by earlier registrations. The data can reject, not validate; here it rejects.
- **Modelled execution.** Bid / ask is modelled from 8 broker spread readings, and the $0.20 entry slippage is ASSUMED. E is negative even with zero costs, so the cost model does not decide the verdict.
- **5-minute bars.** A bar touching both stop and target is AMBIGUOUS and counted as the stop.
- **Proxy calendar.** The US release calendar is a time-of-day proxy.
- **Fresh period.** After 2026-12-02 there were 9 E trades on 3 days at +0.40 R a trade. That decides nothing either way.
- **Broker.** The broker and account type are not yet confirmed (`docs/multibot/EXECUTION_DATA_REQUIREMENTS.md`).

**Records** (frozen; `docs/multibot/evidence/B36_B37_MANIFEST.sha256`, enforced by `tests/test_research_b36_b37_frozen.py`):

| Item | Record |
|---|---|
| B36 registration | d880f825 |
| B36 code and tests | bf941cce |
| B36 results | 8f60b5e3 |
| B37 registration | 37b0cf82 |
| B37 code and tests | 82f2ab28 |
| B37 results | ec27963a |
| Trial log | 23 B36 lines + 7 B37 lines in `research/trials.jsonl` |
| Independent verification of B36 | 271 of 271 items reproduced |
