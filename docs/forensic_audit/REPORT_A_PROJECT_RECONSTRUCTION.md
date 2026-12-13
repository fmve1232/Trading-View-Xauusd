# Report A — Project reconstruction (forensic audit, 2026-12-07)

**Sources.** Read on 2026-12-07 after a full (unshallowed) fetch:
- 89 remote branches and 1,086 commits; the first commit is 2026-09-07 12:34 UTC;
- 167 pull requests: 164 merged, 2 closed unmerged, 0 open (`evidence/pull_requests.txt`);
- `audit/PREREGISTRATION.md` (Amendments 1–15 and F–I), `audit/CHANGELOG.md` and `docs/PLATFORM.md`;
- 50 registrations across all branches (`evidence/partition_use_ledger.txt`);
- the trial logs.

**What was not available.** Conversations before this session are not in the repository. Where a decision is quoted, the quote is the one recorded in a registration or amendment. Anything not recorded there is **NOT FOUND**.

## 1. Chronology

| Period | What happened | Evidence |
|---|---|---|
| **7–27 Sep** | **Origin: an audit of an existing TradingView script.** "Quantum v7.2 Master" was audited against hashed artefacts (findings F-A01 … F-A38). Fixes were shipped as Pine builds v3 → v32: the calibrated-probability gate in v4, the Cornish-Fisher guard (F-A38) in v32. | first commits 2026-09-07; `audit/CHANGELOG.md`; `audit/FINDINGS_TRACEABILITY.md` |
| 26–27 Sep | **Python port and the first preregistration.** The Python port of the Master engine went live on GitHub Pages (PR #1, web.1). The preregistration fixed the forward test: Amendment 1 (v32), Amendment 2 (the website is the primary test), Amendment 3 (the primary decision, multiplicity). | PRs #1–#14 |
| 28 Sep | **First freeze.** The forward-test freeze started at 00:00 UTC. Amendment 4 fixed data integrity and restarted the website test (web.4). | PREREGISTRATION §7, Amendment 4 |
| 4–20 Oct | **Arms H2–H5 added; one system of record.** Each arm was preregistered: H2 "Sweep and Value" (Amendment 5), H3 (Amendment 7), H4 "Playbook" (Amendment 8), H5 "High confidence" (Amendment 10). Amendment 6 made the website the only system of record: the separate Pine line v33+ became display only. The website was aligned with that Pine line's v33–v73 fixes (Amendments 7 and 9; web.5 and web.6). | PRs #22–#45 |
| 22–31 Oct | **Research data split; the score has no skill.** Research data split and validation protocol: Amendment 11, re-registered as Amendment 13 (dev 2020-01-24 → 2023-01-24; validation → 2024-07-01; holdout → 2026-01-01). Amendment 12 found that **"the score has no skill"**: the score was relabelled and arm H6 created. First institutional audit on 31 Oct. Amendment 14: gap fills at the open (web.7). | PRs #46–#53 |
| 31 Oct – 15 Nov | **Research programme B0–B31.** The operator's goal at this point was a ≥ 90% +$10-first entry. Every study was declared before its run; none found an entry that beats matched random entries after costs. Meanwhile: Amendment 15 (30m, web.8); forward tests B9-GRAB and B15-ENGINE; alert delivery integrity (P-0); Amendment F (engine defects F1–F4); C1 ($10 confirming close before an entry). | PRs #58–#121 |
| 15–25 Nov | **W-series entry studies.** B31b W1–W13 studied structure, sweeps, pullbacks, executable entries, breakouts, session sweeps and entry precision: **no candidate**. Breakout and sweep monitors went to the phone as monitoring only. | PRs #122–#140; W3–W13 branches |
| **26 Nov** | **Third-party audit pack** (`docs/AUDIT_PACK.md`): 26 gaps GA-01 … GA-26; remediation followed (PRs #141–#144). | `35c9b462` |
| 27 Nov – 1 Dec | **Diagnostics and further tests.** G4 / G5 / G6 diagnostics; the final audit (29 Nov); ENTRY-ACC-1 (the 90% test registered with its baseline); the fast lane. Amendment G: the 10-year factor from ZN=F with the inversion (web.9). B32 entry research. | PRs #145–#161 |
| 2–3 Dec | **Daily bars, a second audit, Amendment I.** Amendment H: daily bars on the New York 17:00 session (web.10). Institutional audit (Reports A–G). B33 and B34: no mechanism, combination, timeframe or model beats matched random. BASE-RATES: the measured +$10 / +$13 / +$15 / +$20 chance is added to confirm alerts. Amendment I: the broker's costs, current macro values only, and the 2-year yield without look-ahead (web.11). | PRs #162–#166 |
| 7 Dec | **This audit.** B35: the section-11 techniques, no demonstrated edge. | this branch |

## 2. What was intended, built, changed, abandoned and retained

| Item | Intended | Built / changed | Status now |
|---|---|---|---|
| Pine Master v7.2 | a calibrated signal indicator | audited; fixed through v32 | **Frozen reference**, display only since Amendment 6. Never shown to have an edge. |
| Separate Pine line v33–v104 | the operator's chart | developed on `claude/xauusd-developed-files-tmnk9g` | **Display only**; never evidence (Amendment 6) |
| Python engine | a port of the Master, the system of record | web.1 → web.11. **11 freeze keys in 71 days**: median life 5.4 days, longest 14.9 days (`evidence/freeze_key_lifetimes.txt`) | Live; **no key has lived long enough to reach a registered decision point** |
| Arms Treatment / Control / Challenger | the A/B test of the Master's gates | live since 28 Sep, restarted with every key | collecting; 1–17 trades per arm per key |
| H2 / H3 / H5 | preregistered alternative arms | live, display only | collecting; tiny samples |
| H4 "Playbook" | measure the site's conditional playbook | live since 12 Oct | **Negative.** Under key `1f88…`: 5m −0.143 R (n 471), 1h −0.288 R (n 42); both intervals below 0 (Report D) |
| H6 "No score veto" | test the score veto | created 31 Oct (Amendment 12) | **Closed** at Amendment F (its question disappeared with the veto) |
| Engine score / `p` | calibrated probability | Amendment 12 found no skill | relabelled **NOT CALIBRATED** |
| Research B1–B35, W1–W13, Phase C / D | find any entry with an edge | about 45 registered studies; 4,435 distinct trial records across branches before B35 | **No supported entry** |
| C1 confirmation, breakout and sweep monitors | monitoring, then entry confirmation | live on the phone, monitoring only | descriptive records; C1 live 51.2% on 121 (2 Dec audit) |
| ENTRY-ACC-1 (90% test) | test the operator's 90% aspiration | registered with its baseline 29 Nov | the baseline is the geometry rate (Report D) |
| BASE-RATES on confirm alerts | an honest probability | the measured frequency of each target before the $13 stop | live; a base rate, not a signal |
| MT5 bridge (PR #20), W3 shadow (PR #128) | — | closed unmerged | abandoned |

## 3. What each research conclusion contradicted

- **The operator's 2026-11-06 "100% hindsight rule"** (B19-explore): on 2020–22 it changed no alert. A pattern seen in one week did not generalise.
- **Early B2 SMC setups at ±$10–$20** looked better on small samples. B2b and B2c, B16–B18 and B31 found them at or below random.
- **The B4 round-number lead:** 41.5% against 40.3% random at its one validation (B4-RN-V1: FAIL).
- **K_30m and B_30m in B34:** an OOS lift whose lower bound is just above 0 (+1.5 and +1.6 points), but Holm p is not significant and net R is around 0 (Report B). A lead, not an edge, and the 2023–26 data is already read.
- **The pack's claim that 2023–2025 is "validation" / "holdout"** was contradicted by its own GA-01. B32–B35 and BASE-RATES have since read the rest up to 2026-12-02 (section 4).

## 4. Look-ahead, leakage and overfitting introduced by changes

| Change | Risk | Found / fixed |
|---|---|---|
| FRED 2-year yield aligned on its own date (before web.11) | look-ahead, 2s10s display only | fixed by Amendment I (I2); test fails on the old code |
| Daily bars on UTC days instead of the New York session (before web.10) | a Python / Pine mismatch, not a look-ahead | fixed by Amendment H (D-18) |
| Stale S&P 500 / macro values voting for up to 5 days (before web.11) | stale information, not future information | fixed by Amendment I (I1 with revision 1) |
| Research partitions reused | **selection leakage across studies** | **Not fixable.** 2023-01 → 2026-12-02 has been read by 22 registrations before B35 (partition-use ledger). Only data after 2026-12-02 22:00 is unseen. |
| 11 engine keys in 71 days | each amendment was approved before its code; none was chosen on forward results | no forward sample is large enough to have tuned on; still, the restarts mean **no forward evidence has accumulated** |
| Trial records split across branches | the true number of trials is undercounted | production 1,962 lines vs 4,435 + 12 distinct across branches (GA-02, open) |
| Registration order evidence | author-set commit times (GA-06) | GitHub push times are used since PR #144; B35 was pushed in order (registration `36b98713` → code `70bbf332` → result `4fbe146e`) |

## 5. Components that are production-ready, and for what

| Component | Ready for | Not ready for |
|---|---|---|
| Data pipeline, scheduler, store, forward ledgers, delivery log | running and recording (122 runs since 3 Dec: 107 success, 2 smoke-test failures that recover by the next run, 2 runs marked "cancelled" by the 20-minute limit after every step succeeded) | — |
| Engine web.11 | producing the frozen reference's signals reproducibly | **trading:** no demonstrated edge |
| Monitors (breakouts, sweeps, zones) | monitoring alerts | **entry signals:** they are not validated, and every message says so |
| Confirm-alert probability (BASE-RATES) | stating the measured frequency | a calibrated per-signal probability (none exists) |
| Research harness and studies | reproducible negative results | — |
