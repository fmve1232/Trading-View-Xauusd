# Proposal QPEE-CF1: confirm the two best leads before any live use

**Status: PROPOSAL, NOT APPROVED, NOT RUN** (written 2026-12-21). The registration is `research/registrations/QPEE-CF1.json`.

**Operator, 2026-12-21:** *"Considering all the criteria we have discussed so far, let's find out the best strategy for
trading live market so that we can achieve 90% goal."*

## 1. Everything measured so far, best first

| Rule | Data | Reached the target first | Matched random | Net R per trade [95%] | Status |
|---|---|---|---|---|---|
| **S2 breakout** (QPEE-SQ1): on days that open in the middle of the previous day's range, with the first previous-day touch in Asia, London's first breakout of the Asia high / low | ticks 2010–2019, 136 trades, +$10 | **66.2%** | 57.7% | **+0.140 [+0.003, +0.278]** | PROMISING ON READ DATA |
| **Previous-week-high breakout** (QPEE-LB1 LEAD) | never-read 2018–2019, 28 trades, +$15 | **60.7%** | 50.3% | +0.203 [−0.146, +0.543] | PROMISING, too few trades |
| Every other registered entry: sweeps of every level, breakouts of day / week / month / session levels, tick-flow filters, the four reference trades' own conditions, the engine's forward arms | 2010–2026 and live | at or below random | at or below 0 | | FAILED |

**90%.** No rule reaches 90% with an edge:
- the best measured rate is 66.2% (S2 breakout);
- the best out-of-sample rate anywhere is 72.0% of only 25 trades (F4-WF).

A 90% rate at +$10 appears only with stops of about $75–100, where random entries reach it too. With the costs included,
the rate needed just to break even is:

| Stop | Break-even rate at +$10 | Random entries, measured |
|---|---|---|
| $13 (S2 breakout) | about 60% | about 55–58% |
| $75 | about 89% | about 89–95% |
| $100 | about 92% | about 92–97% |

At the $650 maximum loss, a $75 stop makes each winning trade about $79, and one loss cancels about eight wins.

## 2. Why the two leads cannot be traded yet

Both were found on years that earlier studies had read, and neither has passed on data it has never seen.
**NO VALIDATED EDGE = NO TRADE.**

## 3. The proposal: two confirmations, rules unchanged

The rules stay exactly as registered: S2 breakout at +$10 with a 13 s stop, and the previous-week-high breakout at +$15
with a 13 s stop. Each is entered 60 seconds after the 15-minute close.

| Part | Data | When | What it can show |
|---|---|---|---|
| **A. Replication** | HistData ticks **2020–2026**. Their prices were read before through Twelve Data, but these two rules were never applied to them and the tick files were never read. | One GitHub Actions run, about 2–3 hours | Whether each lead holds on a second, separate period, with about 95 trades each |
| **B. Forward record** | The website's own stored gold bars **from 22 Dec 2026**: truly unseen | Read once at 30 trades each, or on 31 Dec 2028 | Whether each lead holds on the live market. No production change and nothing sent to the phone. |

**Pass rule** (per rule, in each part):
- a lift over matched random entries with a Holm-adjusted p below 0.05 over the two rules;
- a lower 95% bound of net R after costs above 0;
- at least 30 trades.

**Verdicts:**
- **VALIDATED:** a pass in **both** parts. This is the only verdict that allows a separate proposal to alert or trade the rule.
- **PROMISING:** a pass in one part only.
- **FAILED:** otherwise.

**Honest expectations:**
- Part A can detect a lift of about 14–16 points. The development lifts were +11 (S2) and +15 (week high), so a real
  effect of that size could still be missed.
- Part B needs about two years for 30 trades of each rule, at about one trade a month per rule.
- Neither part is aimed at 90%. They measure whether the best rules found so far have a real edge.

## 4. Order of work after approval

1. Code reusing the original modules unchanged. Tests prove each rule's trades are identical to the original studies'.
   A mutation test follows. All of it is committed before any run.
2. Part A: one run; results committed with generated tables.
3. Part B: nothing until its read date or count.

**Unchanged:** the alerts, the engine, the freeze key, the forward ledgers, Pine. Zero cost.
