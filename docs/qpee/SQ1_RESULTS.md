# QPEE-SQ1 results: the day's sequence of previous-day and session highs / lows

**Registration:** `research/registrations/QPEE-SQ1.json`, written 2026-12-20 before any code or outcome (1f403b559).
**Operator approval (2026-12-21):** "Yes, merge it and run the study". The approval and clarifications were committed before
any code (4f53aea66). The code was committed before the run (443a2f2d0).

**Run:** GitHub Actions run 50755118414 (21 Dec 2026), on the HistData cache restored from the earlier studies.
- Development: commit 855b24e38.
- 2009 data gate: commit 788ab5910.

**Full tables:** `docs/qpee/SQ1_TABLES.md`, generated from `research/results/qpee_sq1_{development,gate2009}.json` by
`quantum/research/qpee_sq1_report.py`. No number in this document was typed from memory.

## Verdict

# PROMISING ON READ DATA, NOT CONFIRMED

| Part | Result |
|---|---|
| Development 2010–2019 (6 candidates) | **1 PASS** (S2 breakout), 5 FAIL |
| Test 2009 (never read) | **NOT RUN**: the data gate failed. 65,445 of 276,110 minutes (23.7%) have the ask below the bid. |

**What passed.** On days that open in the middle half of the previous day's range, and whose first touch of the previous
day's high or low happens in Asia, London's first breakout of the Asia high or low, entered with it 60 s after the
15-minute close (13 s stop, QPEE-LB1's E0):

| | Value |
|---|---|
| Trades decided | 136 (138 days, 2010–2019) |
| Reached +10 s before the stop | **66.2%** (Wilson 57.9–73.6%) |
| Matched random entries | 57.7% |
| Stop and target sizes alone | 56.5% |
| Lift over random | +11.1 points [+2.4, +19.5]; one-sided p 0.0073; **Holm p 0.0438** (line 0.05) |
| Net R per trade after today's costs | **+0.140 [+0.003, +0.278]** |
| The same breakout on every day, without the sequence | 55.5% vs 54.7% random: no edge |
| The sequence's own effect (sequence days minus the others) | +12.1 points [+3.3, +20.5]; net R +0.204 [+0.057, +0.350] |
| How often | 138 in 10 years: about **14 a year, about one a month** |

At today's price (about $3,650), 13 s is a stop of about $13.2 and +10 s a target of about $10.1. At the $650 maximum loss,
+0.140 R is about +$91 a trade. Its interval runs from about +$2 to +$181.

## Why this is not yet an edge

1. **The years were read before.** QPEE-NR1's breakout entries, whose levels included the Asia high / low, all failed
   on 2016–2017. QPEE-SW1, -NR1, -LB1 and -TF1 read 2010–2019. The sequence selection is new, but the data is not unseen. Under the
   registration, development decides only whether the never-read year 2009 is opened.
2. **It passes by a small margin.** The Holm p is 0.0438 against a line of 0.05. The lower bound of net R is +0.003 R,
   about $2 a trade.
3. **Many candidates have been tried.** Each study keeps false passes at 5% within itself. Across the five sweep /
   breakout studies (QPEE-SW1, -NR1, -LB1, -TF1 and this one), the chance that at least one shows a false pass when
   nothing works is about one in four (1 − 0.95⁵ ≈ 23%).
4. **No unseen confirmation.** The 2009 data failed its registered gate. Even with clean data, 2009 would hold about 11
   of these trades, under the 30 the test needs: INSUFFICIENT was expected.

**The only clean test is forward, on live data.** That is the registration's Phase 2, which needs its own proposal and
the operator's approval. At about 14 trades a year, 30 decided trades take about two years.

## The other five candidates

| Candidate | Target first | Random | Net R / trade [95%] | Verdict |
|---|---|---|---|---|
| S1 sweep of the previous day's high / low, reversal | 30.8% | 33.8% | −0.299 [−0.420, −0.178] | FAIL |
| S1 breakout of the previous day's high / low | 53.3% | 55.8% | −0.087 [−0.161, −0.013] | FAIL |
| S2 London sweep of the Asia high / low, reversal | 34.1% | 30.4% | −0.103 [−0.329, +0.130] | FAIL |
| S3 New York sweep of the London high / low, reversal | 42.2% | 36.0% | +0.009 [−0.237, +0.255] | FAIL |
| S3 New York breakout of the London high / low | 60.1% | 57.3% | +0.033 [−0.109, +0.175] | FAIL |

**The day's first touch of the previous day's high or low**, the operator's "market tries to achieve the previous day low or
high level", does not give a better entry. Sweeps reversed on middle-open days did worse than random. Breakouts were at
random or worse.

**90%.** The best cell is 66.2% (Wilson 57.9–73.6%). **90% is not supported by this data.**

## How often the sequence happened (counts)

Over 2,585 trading days:
- the open was in the middle half on 1,221 days (47.2%);
- the first previous-day touch happened on 2,122 days, and inside the sequence on 970;
- London took the Asia high / low inside the sequence on 278 days;
- New York took the London high / low inside the sequence on 264 days.

## Decision

**NO VALIDATED EDGE = NO TRADE stands.** Nothing changes in the alerts, the engine, the freeze key or any forward test.

The candidate is recorded as **PROMISING ON READ DATA**. It needs a separately proposed and approved forward test before
anything uses it.

## Files

| File | What |
|---|---|
| `research/registrations/QPEE-SQ1.json` | the registration, approval and clarifications |
| `quantum/research/qpee_sq1.py` | the study (code `7fa646d437f4e1fc`; QPEE-LB1 `6c35929c2e603395`, QPEE-SW1 `ed29fce354ced78a` unchanged) |
| `tests/test_qpee_sq1.py`, `tests/test_qpee_sq1_report.py` | 14 tests on synthetic ticks, run on GitHub before the study |
| `audit/tools/mutation_qpee_sq1.py` | mutation test, 31 of 31 killed |
| `research/results/qpee_sq1_development.json`, `qpee_sq1_gate2009.json` | results with code, input and content hashes |
| `docs/qpee/SQ1_TABLES.md` | every table, generated |
| `research/trials.jsonl` | 6 trial lines (development) |
