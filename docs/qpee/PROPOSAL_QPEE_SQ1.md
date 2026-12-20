# Proposal QPEE-SQ1: the day's sequence of previous-day and session highs / lows

**Status: PROPOSAL, NOT APPROVED, NOT RUN** (written 2026-12-20). No outcome has been read for it and no code exists.
The registration is `research/registrations/QPEE-SQ1.json`; this page explains it.

**Operator's idea, 2026-12-20.**
- *"consider as market start in the middle of the previous day low and high, and it try to achieve the previous day low
  or high level. And there are two options: either it liquidates the low or high price, or break it out ... After the
  liquidity and breakout, it sets a new high and low of the Asian session ... Asian session high and low can be breached
  in the next London session and then goes on ... So if we enter in the trade at that point, we can achieve our target."*
- Asked whether to write this registration (nothing run until approved): *"Yes, approve, but also consider the session
  low and high as well."*

**The standing rule (`docs/DECISION_LOG.md`).**
- NO VALIDATED EDGE = NO TRADE.
- No new strategy, bot, parameter search or forward recorder starts without a written proposal the operator approves.
- This document is that proposal. **Nothing in the alerts or the engine changes because of it.**

## 1. What is already known

| Evidence | What it found |
|---|---|
| **QPEE-SW1** (HistData 2010–2017) | Sweeps of the previous day / week high / low, the Asia and London highs / lows and equal highs / lows: no entry better than matched random entries. Best validation rate 45.6%, which is what the stop and target sizes give by themselves. |
| **QPEE-NR1** (2016–2017) | Breakouts of the same levels and of the current day's high / low, entered at once, after no retest or on a pullback: all 26 candidates failed. |
| **QPEE-LB1** (2018–2019, never read before) | Previous day / week / month sweeps at random (24.0% vs 27.5% at +15); breakouts **worse** than random (43.1% vs 50.6%). |
| **Your live alerts** (sweeps 23 Nov – 18 Dec, breakouts 26 Nov – 18 Dec 2026; the newest 300 of each are kept) | Sweep reversals reached +$10 before the wick 26.3% of 167 times; the stop size alone gives 34.5%. Breakout entries at the confirmation close: 58.7% of 213 against 65.3%. |

**What no study has done.** Every study above took each sweep or breakout **on its own**. None asked whether the
**sequence of the day** picks out the ones that work:
- where the day opened in the previous day's range;
- which previous-day extreme price reached first, and whether it swept it or broke it;
- what London then did with the Asia high / low, and New York with the London high / low.

The events are not new. **The selection is.**

## 2. The sequence, fixed before any data is read

All on 15-minute mid bars built from ticks. The trading day rolls at 17:00 New York. Sessions in UTC are as in QPEE-SW1:
Asia 22:00–07:00, London 07:00–12:00, New York 12:00–20:00.

| Step | Definition |
|---|---|
| **C1. The day opens in the middle** | The day's first bar opens inside the middle half of the previous day's range: between PDL + 25% and PDL + 75% of (PDH − PDL). |
| **S1. The first previous-day extreme** | On a C1 day, the first bar trading above PDH or below PDL. Its close decides the type: **closed beyond = breakout** (enter with it); **closed back inside = sweep** (enter against it). |
| **S2. London takes the Asia high / low** | On a day whose S1 happened in Asia: the Asia high / low is fixed at 07:00 UTC. The first London bar trading beyond it, typed the same way. |
| **S3. New York takes the London high / low** | On a day with an S2: the London high / low is fixed at 12:00 UTC. The first New York bar trading beyond it, typed the same way. |

A bar beyond both levels, or one that closes exactly on the level, is left out and counted.

**Entries, stops, targets and costs** are QPEE-LB1's, unchanged:
- **Sweep:** enter 60 s after the bar's close, stop just beyond the wick (5–30 s).
- **Breakout:** enter 60 s after the close, stop 13 s.
- **Targets:** +10 s **decides**; +15 s and +20 s are reported. They are raced tick by tick over 24 hours.
- **Costs and sizing:** today's FundedNext costs; sizing at $650 including cost.
- **Comparison:** every trade is compared with matched random entries at the same moments.

**Six candidates.** Sweep and breakout at each of S1, S2 and S3.

## 3. Data, and what it can and cannot settle

| Part | Years | Status |
|---|---|---|
| **Development** | HistData 2010–2019 | Prices and the **unconditioned** events were read by SW1 / NR1 / LB1. The sequence selection has never been computed. Descriptive: nothing is chosen on it. |
| **Test** | HistData **2009** | Never read by this project. Opened once, only for candidates that pass on development. |
| Not used | 2020–2026, and Dukascopy before 2009 | 2020–2026 were read by many earlier studies. Dukascopy's rate limit makes its download take weeks. |

**How often the sequence happens.** These are counts only, on 96 days of the site's 15m bars (Aug – Dec 2026), with no
outcome read. Scaled to a year:
- the day opens in the middle: about **108 days**;
- S1: about **89** (32 sweeps, 56 breakouts);
- S1 inside Asia: **48**;
- S2: **32** (16 sweeps, 16 breakouts);
- S3: **32** (19 sweeps, 13 breakouts).

So development has enough trades. **2009 alone will be too small for S2 and S3**: about 16 each, against the 30 needed.
A 10-point lift needs about 230 trades to show with 80% power (QPEE-LB1). If a candidate passes on development, the real
test is a **forward test on your live alerts**, which needs its own proposal and approval.

## 4. Pass rule and verdicts

A candidate passes only when all three hold:
1. it reaches +10 s before the stop more often than matched random entries, with a Holm-adjusted p below 0.05 over the six;
2. the lower 95% bound of net R per trade after costs is above 0;
3. it has at least 100 decided trades in development, or at least 30 in 2009.

| Verdict | Meaning |
|---|---|
| **NO EDGE** | No candidate passes on development. 2009 stays sealed for future studies. |
| **PROMISING ON READ DATA** | A candidate passes on development, but 2009 is too small or does not confirm it. |
| **PASSED ON 2009** | A candidate passes on the never-read year. |

**None of these changes an alert or permits a trade.** Any use needs a forward test proposed and approved separately.

**Also reported:**
- +15 s and +20 s;
- each step **without** the sequence, so the table shows whether the sequence adds anything;
- the rate the stop size alone gives;
- every exclusion.

**90%.** It is reported only if measured, with its interval. It is not a goal and nothing is tuned toward it.

## 5. Order of work after approval

1. This registration and proposal are committed before any code (done with this page).
2. **Your approval of this registration.** Nothing runs before it.
3. Code reusing QPEE-LB1 / -SW1 / -NR1 unchanged, plus the sequence. Tests on hand-built days (no look-ahead, every step,
   every exclusion) and a mutation test, committed before the run.
4. One GitHub Actions run: development first, committed; then 2009 only for candidates that pass.
5. The results document and a decision-log entry.

**Unchanged:** the alerts (including the new day / month / session-so-far levels of W7 amendment A5), the engine and its
freeze key, the Pine files, the forward ledgers, the B36 / B37 records. Zero cost.
