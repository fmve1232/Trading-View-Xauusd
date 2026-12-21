# QPEE-CF1 results, Part A: the two leads on 2020–2026 ticks

**Registration:** `research/registrations/QPEE-CF1.json`, written 2026-12-21 before any code or outcome.
**Operator approval (2026-12-21):** "Yes, merge it and run the study". The approval and clarifications were committed before
any code (86a10d582). The code was committed before the run (c6f12917a).

**Run:** GitHub Actions run 50784140182 (21 Dec 2026). HistData ticks 2020-01 .. 2026-11 were downloaded one month at a time by
the same job (2019 = warm-up).
- Data gate: commit 35dae4936.
- Part A, run once: commit f0b21c94e.

**Full tables:** `docs/qpee/CF1_TABLES.md`, generated from `research/results/qpee_cf1_{gate_a,part_a}.json` by
`quantum/research/qpee_cf1_report.py`. The data diagnosis: `docs/qpee/CF1_DATA_GAPS.md`, generated from
`research/results/qpee_cf1_gap_diag.json` by `quantum/research/qpee_cf1_gaps_report.py`. No number in this document was
typed from memory.

## Verdict

# PART A: NO RULE PASSED. NEITHER LEAD REPLICATED.

| Rule | Decided | Reached the target before the 13 s stop | Matched random | Lift, points [95%] | Holm p | Net R / trade [95%] | Verdict |
|---|---|---|---|---|---|---|---|
| **S2 breakout** (QPEE-SQ1), +10 s | 94 | 57.4% (Wilson 47.4–67.0%) | 57.0% | −0.7 [−13.0, +11.5] | 0.544 | +0.002 [−0.176, +0.175] | **FAIL** |
| **Previous-week-high breakout** (QPEE-LB1 LEAD), +15 s | 88 | 56.8% (Wilson 46.4–66.7%) | 51.1% | +6.0 [−6.4, +18.3] | 0.353 | +0.186 [−0.031, +0.396] | **FAIL** |

The registered line, per rule: lift over matched random entries with Holm p < 0.05 over the two rules, the lower 95% bound
of net R after today's FundedNext cost above 0, and at least 30 decided trades. Both rules have enough trades. Neither
clears either of the other two conditions.

**What this means under the registration.** VALIDATED needs a pass in both parts. Both rules failed Part A, so neither can
be VALIDATED by QPEE-CF1. The best Part B can now give either rule is PROMISING. **NO VALIDATED EDGE = NO TRADE stands.**

## Against the earlier results

| Rule | Earlier, on 2010–2019 | Part A, 2020-01 .. 2026-11 |
|---|---|---|
| S2 breakout | 66.2% of 136 vs 57.7% random; Holm p 0.0438; net R +0.140 [+0.003, +0.278] (PASS on read data) | 57.4% of 94 vs 57.0%; net R +0.002 |
| Previous-week-high breakout | 2010–2017: 57.7% of 104 vs 44.1%. Never-read 2018–2019: 60.7% of 28 vs 50.3%, net R +0.203 [−0.146, +0.543] (INSUFFICIENT) | 56.8% of 88 vs 51.1%; net R +0.186 [−0.031, +0.396] |

- **The S2 breakout's edge is gone.** On 2020–2026 it reached +10 s about as often as random entries did (57.4% vs
  57.0%), and its net R is zero. Year by year it was above random in five of seven years and below in 2020 (53.3% vs
  53.9%) and 2024 (47.1% vs 58.0%); no year is large enough to read alone.
- **The previous-week-high breakout kept the same direction, but not significantly.** Its lift fell from about +10 to
  +14 points to +6.0 points, with an interval from −6.4 to +18.3. Its net R is positive (about +$121 a trade at $650 risk)
  but the interval runs from about −$20 to +$258. Year by year it is uneven: 70.0% in 2020 and 71.4% in 2025, 36.4% in
  2022 and 28.6% (2 of 7) in 2023.

At today's price (about $3,650), 13 s is a stop of about $13.2, +10 s a target of about $10.1 and +15 s about $15.2.

## 90%

Reported as measured, as the registration requires; nothing was tuned toward it.

| Rule | Target first | Wilson 95% | Stop and target sizes alone |
|---|---|---|---|
| S2 breakout, +10 s | 57.4% | 47.4–67.0% | 56.5% |
| Previous-week-high breakout, +15 s | 56.8% | 46.4–66.7% | 46.4% |

**90% is not supported.** The upper end of both intervals is about 67%.

## Data finding after the run

An audit of the run found that the registered data gate could not see hours missing inside a month.
- **What the gate counted.** It counts hour files in the tick cache. The HistData loader writes a file for every trading
  hour of a downloaded month, empty when HistData has no tick in that hour.
- **What the log shows.** The run's download log has the hours with ticks per month. In a normal month, 88–95% of the
  calendar's trading hours have ticks. Seven months are short:
  - February 2023: 85%;
  - March to July 2023: 65–69%;
  - November 2026: 45%.
- **Twelve Data agrees.** The project's stored Twelve Data hourly bars match HistData's hours in normal months through
  April 2025, and are short of the same 2023 months.
- **Those months are in Part A's result.**

**Part A is not repeated.** The registration allows a repeat only for a bug. The gate was coded as QPEE-SQ1's gate, which
the clarifications committed before the code name. No fix applies the registered 99% line mechanically:
- a complete HistData month has ticks in only 88–95% of calendar hours;
- Twelve Data publishes a bar in every hour from May 2025, so it is no reference there.

So any month filter would be chosen now, after the outcome was read. That is the choice the registration's no-rescue
rule forbids. **Part A r1 stands as registered.** The finding is recorded in the registration (`finding_after_part_a_r1`)
before any diagnosis code.

**Diagnosis (counts only, no outcome).** A second GitHub run (50799554356; result commit 69b73438d) downloaded the same months again. It formed Part
A's events exactly as Part A did, and never simulated an outcome. Then it counted, per month, the hours with ticks and
each rule's events. From those counts and Part A's committed per-year aggregates, `docs/qpee/CF1_DATA_GAPS.md` bounds how
far the short months could move each verdict, taking the case most favourable to each rule: every event in them was a
loss.

**What the diagnosis found** (`docs/qpee/CF1_DATA_GAPS.md`):
- **It is Part A's data.** The minute files are the same (`17e1fb0ba64ddbb1`), and so are the events: 94 S2 breakouts and
  91 LEAD breakouts.
- **Few trades fall in the short months.** 6 of the S2 breakout's 94 fall there: one each in February, April and June
  2023, and three in July 2023. 2 of LEAD's 91 fall there: February 2023 and November 2026. Only one of LEAD's 2023
  breakouts is in a short month (it had seven decided trades that year).
- **Bound, removing the trades in the short months.** Even if every one of them was a loss, the S2 breakout's lift rises
  to at most +1.1 points and LEAD's to +7.3 points (Holm p 0.251).
- **Bound, also removing near-gap trades.** These are trades with 3 or more hours without ticks in the 24 h after their
  close. Outside the short months they are 3 S2 breakouts (November 2022, September and November 2024) and 3 LEAD
  breakouts (January 2020, March 2024, September 2025). The S2 breakout's lift then rises to at most +3.7 points and LEAD's to +9.6 points
  (Holm p 0.141). In that most favourable case LEAD's net-R lower bound would be +0.035, but its lift test still fails.
- **Neither reaches the registered line in any case. The data gaps cannot change Part A's verdict.**

## Part B: the forward record

Unaffected by the finding: Part B reads the website's stored Twelve Data bars, not HistData.
- **Events:** from 22 Dec 2026, with levels from 1 Dec.
- **When it is read:** once, when both rules have 30 matured events, or on 31 Dec 2028.
- **What it can give:** at about 13–14 events of each rule a year (Part A's rates), the date may come first. Fewer than 30
  decided trades is INSUFFICIENT. A pass in Part B alone gives PROMISING.
- **Delivery:** nothing is sent to the phone.

## Decision

**NO VALIDATED EDGE = NO TRADE stands.** Nothing changes in the alerts, the engine, the freeze key, the Pine files or any
forward test.

## Files

| File | What |
|---|---|
| `research/registrations/QPEE-CF1.json` | the registration, approval, clarifications and the data finding after r1 |
| `quantum/research/qpee_cf1.py` | the study (code `0dd0408f58f7c06b`; QPEE-SQ1 `7fa646d437f4e1fc`, QPEE-LB1 `6c35929c2e603395`, QPEE-SW1 `ed29fce354ced78a` unchanged) |
| `tests/test_qpee_cf1.py` | 15 tests on synthetic ticks, run on GitHub before the study |
| `audit/tools/mutation_qpee_cf1.py` | mutation test, 30 of 30 killed |
| `research/results/qpee_cf1_gate_a.json`, `qpee_cf1_part_a.json` | gate and Part A results with code, input and content hashes |
| `docs/qpee/CF1_TABLES.md` | every Part A table, generated |
| `quantum/research/qpee_cf1_gaps.py`, `tests/test_qpee_cf1_gaps.py` | the counts-only data diagnosis and its 6 tests |
| `quantum/research/qpee_cf1_gaps_report.py`, `tests/test_qpee_cf1_gaps_report.py` | the diagnosis document and bound, 5 tests |
| `audit/tools/mutation_qpee_cf1_gaps.py` | mutation test of both, 27 of 27 killed |
| `research/results/qpee_cf1_gap_diag.json`, `docs/qpee/CF1_DATA_GAPS.md` | the diagnosis counts and its document |
| `research/trials.jsonl` | 2 trial lines (Part A) |
