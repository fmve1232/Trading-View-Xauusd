# Third-party audit after PR #189 (21 December 2026)

**Asked by the operator:** "Conduct a full audit after merging the PR as a third party ... make sure that everything is at right
sequence, at right direction, and at right calibration ... give me accurate and 100% result by achieving the 90% success rate in
every trade."

**How.** Main branch at `ec9f2f6ed`, live records to 21 Dec 21:49 UTC. Every check was executed. Values were recomputed by code
that imports nothing from the engine (`audit/tools/third_party_audit.py`; it is tested to fail on corrupted input). Outputs are in
`docs/audit/evidence_2026-12-21/`.

## Verdict

| Question | Verdict | Evidence |
|---|---|---|
| Are the published values right? | **PASS** | 97,500 values on four timeframes recomputed from raw candles: 0 beyond rounding |
| Right sequence (no look-ahead, nothing repainted)? | **PASS** | 213,176 past values and 1,341 markers compared with a build cut at 17 Dec: none backdated, none gone. 38 five-minute scores moved by 0.1–0.2 because the 16,000-bar window start moved |
| Right direction? | **PASS** | 2,033 phone message blocks, 6,302 checks of side, colour, ladder, clocks: 0 wrong. 777 logged events: no stage out of order |
| Does the software work? | **PASS** | 2,078 tests pass, 1 skipped (with this audit's fixes and their tests). 7 tabs on 5 timeframes on desktop, iPhone and Android: no empty tab, no missing level |
| Are the probabilities calibrated? | **FAIL** | the engine's P(TP1 first) averaged 54%; 26% happened (43 unique trades). On every 15m bar its ranking is a coin toss (AUC 0.486) |
| Is there an edge? | **NO** | 1,006 forward trades: −0.184 R each [−0.242, −0.113], and −0.089 R [−0.145, −0.020] against matched random entries |
| 90% in every trade? | **NOT POSSIBLE to deliver** | see "The 90% question" |

**NO VALIDATED EDGE = NO TRADE stands.**

## Findings

| # | Finding | Severity | State |
|---|---|---|---|
| 1 | **Phantom and re-created records.** The monitors re-read a sliding window. Its cut first day gave 47 phantom sweeps and 12 phantom breakouts, up to three weeks old, and events evicted by the 300-event cap were created again every run: 74 lost their SENT status. The site's sweep record showed 25.0% at +$10; the live record is 27.1% (39 of 144). None reached the phone | High (records) | **Fixed here** (W7 amendment A6) |
| 2 | **Twelve Data is the inaccurate price source.** The cloud stream (OANDA) agrees with Dukascopy to $0.05 and COMEX to $0.14, but with Twelve Data only to $0.66 (median 1-minute close; 95th percentile $2.17, worst $10.53). The engine and the alerts use Twelve Data. 44% of the sweeps sent were decided by less than $0.66, and 85% by less than $2.17 (a comparison of sizes, not a count of wrong alerts) | High (alert accuracy) | Open: the engine is frozen. The operator's broker feed (cTrader, in progress) is the way to check and then replace it; using it for alerts needs the operator's word |
| 3 | **Candles change after they close.** The feed adds late ticks: 9.7% of 5-minute candles changed after the site had read them (close by $1.45 at the median, $10.44 at most); 0.9% of 15-minute candles | Medium | The per-trade diagnostics now wait 15 minutes. The engine is frozen; no 5-minute signal goes to the phone |
| 4 | **18 alert events never reached the phone service** in five weeks (15 Nov – 21 Dec; 18 of 1,891 messages): ntfy's rate limit (HTTP 429) and one connection failure. 6 were first alerts. A DELIVERY WARNING followed all 8 failed runs, 8 to 87 minutes later, but not the alert | Medium | Open: needs the operator's word, it changes delivery |
| 5 | **The engine's probability is not a probability** (known since Amendment 12) | High if used | The site labels it NOT CALIBRATED. Do not size or select with it |
| 6 | The daily report said "reason unclear" for 23–83% of bars a day. The engine's log had the reason: range market, no directional edge (231 such bars against 229 "unclear", 15–21 Dec) | Low | **Fixed here** |
| 7 | The cloud stream has no minutes for 19 of 60 minutes on 21 Dec 12:00–13:00 UTC. Cause not found | Low | Open |
| 8 | The tick-source check is heading for FAIL under its own pre-stated rule (median $0.68 against $0.50), because its reference is Twelve Data (finding 2). The rule is not changed | Note | Verdict due about 31 Dec |
| 9 | `audit/tools/engine_dump.py` hung (its offline switch no longer worked) and had a fixed October date | Low | **Fixed here** |
| 10 | **The day's first site run was slow** (found on 22 Dec, after the merge; missed by the audit). The full test suite repeats once a day, and the "day" began at 00:00 UTC, in the Asian open: that run took 9–15 minutes instead of 3–4 on each of the 7 weekdays checked (14–22 Dec). 14 of the 38 breakout and sweep messages sent more than 10 minutes after their candle's close went out in that hour | Medium | Fix prepared: the day changes at gold's daily close, so the slow run falls while gold is shut. Needs the operator's word |

Not run: a fresh Dukascopy candle comparison (its server refused this machine). The 27 Dukascopy hours in finding 2 come from the
hourly check's log.

## The live alerts, as sent to the phone (19 Nov – 21 Dec)

| Alert | Sent | +$10 before the stop | No edge (stop size alone) | Needed after cost | Result per trade |
|---|---|---|---|---|---|
| Breakout, entry at the confirmation close | 342 | 62.3% | 66.3% | 69.3% | −0.096 R |
| Breakout, limit at the level | 232 decided | 44.8% | 51.1% | 55.5% | −0.193 R |
| Sweep, stop at the wick | 143 decided | 27.3% | 34.1% | 40.1% | −0.373 R |

+$15 and +$20 are no better (`alerts.txt`). These alerts are correct as descriptions of what price did. They are not entries with an
edge, which is what each message says ("Entry: Not validated").

## The 90% question

**1. What the market gives.** With no edge, the chance of reaching a target T before a stop S is S / (S + T). For +$10 against $13 that
is 56.5%. Measured on 10,848 entries, one every 15 minutes in both directions, from 28 Sep to 18 Dec 2026: **56.5%**.

| Stop | +$10 reached first | Needed after a $0.90 cost | Result per trade | One loss cancels |
|---|---|---|---|---|
| $13 | 56.5% [55.9, 57.2] | 60.4% | −0.065 R | 1.5 wins |
| $30 | 74.8% [72.8, 76.7] | 77.2% | −0.032 R | 3.4 wins |
| $50 | 83.0% [80.7, 85.3] | 84.8% | −0.021 R | 5.6 wins |
| $75 | 87.5% [85.2, 89.8] | 89.3% | −0.020 R | 8.3 wins |
| $100 | **90.5%** [88.2, 92.8] | 91.7% | −0.013 R | 11.1 wins |

So a 90% success rate already exists, for anyone, with a $100 stop, and it loses money. It needs no analysis and proves no skill.

**2. Why short windows mislead.** On 4–18 December alone the $75 stop shows 92.3% and a profit. Over twelve weeks the same rule shows
87.5% and a loss. The 4-hour arm's 13 wins of 13 is the same effect: its stops average about $75, random entries matched to it reached
+$10 in 86%, and 13 straight wins prove only a rate above 79%.

**3. What a real 90% would mean.** At a $13 stop and $10 target it is a Sharpe ratio of about 15.6 a year at one trade a day.
Nothing in this project's record, or in the studies below, is near that.

**4. What this project has measured.** The registered entry ideas were tested against matched random entries: sweeps, breakouts,
pullbacks, no-retest entries, session sequence, tick flow, the four reference trades, and the engine's arms. Two leads were above random on
earlier data. Neither replicated on 2020–2026 (`docs/qpee/CF1_RESULTS.md`): 57.4% and 56.8%, upper bounds about 67%.

**5. What outside research says.**
- Fewer than 1% of Taiwan's day traders earned reliably positive returns after costs
  ([Barber, Lee, Liu, Odean 2014](https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:1-24)).
- In Brazil's equity futures, 97% of those who day-traded for more than 300 days lost money
  ([Chague, De-Losso, Giovannetti](https://econpapers.repec.org/paper/spawpaper/2019wpecon47.htm)).
- 74–89% of retail CFD accounts lose money ([ESMA 2018](https://www.esma.europa.eu/node/84933)).
- Technical rules on a century of Dow Jones data: the best future rules could not be selected in advance, and low costs offset even
  the in-sample results ([Bajgrowicz, Scaillet 2012](https://bashtage.github.io/kevinsheppard.com/files/teaching/mfe/advanced-econometrics/Bajgrowicz_Scaillet.pdf)).
- Stop orders do cluster near round numbers and can feed fast moves, but that effect was significant for hours and is not a trading rule by itself
  ([Osler, New York Fed](https://www.newyorkfed.org/research/staff_reports/sr150)).
- Recent gold-forecasting papers found in the search report small, cost-sensitive daily effects; none reported an intraday XAUUSD win
  rate net of costs. The most relevant one ([arXiv 2511.08571](https://arxiv.org/pdf/2511.08571)) could not be opened from here, so it is not relied on.

**Conclusion.** No honest method can promise 100%, or 90% in every trade with a $13 stop. Any system that shows it is using a wide stop,
a short window, or data it was fitted to.

## What is left of the opportunity

- **Previous-week-high breakout, +$15:** positive but unproven (+0.186 R [−0.031, +0.396] over 88 trades, 2020–2026). It is being read forward,
  once, in QPEE-CF1 Part B. About 13 trades a year.
- **Alert accuracy:** finding 2 is the largest correctable error in the system. The operator's own broker prices (cTrader feed, in progress) are
  the way to remove it. Better prices make the alerts truer; they do not create an edge.

## Re-run

```sh
python3 audit/tools/offline_payloads.py <tree> <store copy> <UTC time> <payload dir>
python3 audit/tools/third_party_audit.py values|sequence|messages|alerts|revisions|geometry|ticks ...
python3 audit/tools/w7_a6_mutation.py        # 16 of 16 killed
```
