# Report F — Technical and software audit (forensic audit, 2026-12-07)

**Scope.** Production at `8dd8f592` (web.11, freeze key `744b1af2106fd6b4:fd1bc3030895d77e`) and its records.

**Nothing in production was changed by this audit.**

## 1. Integrity checks

| Check | Evidence | Result |
|---|---|---|
| Python / Pine parity | `docs/PLATFORM.md` lists deliberate differences D-01 … D-20. The 2 Dec audit recomputed every engine value independently from raw bars; all matched except the daily bars, fixed by Amendment H (D-18) | **PASS** within the listed differences. The Pine reference is frozen and display only; parity is to the port, not to any validated edge |
| No look-ahead (engine) | `test_engine::test_no_lookahead`; the Amendment I replay with data cut 3 days earlier (each other series' forming bar blanked): 0 differences on 15m (7,627 bars) and 1h (4,489) | **PASS** |
| No look-ahead (monitors and research) | `test_breakouts`, `test_confirm_panel`, `test_entry_intel`, `test_backtest_gaps` no-look-ahead tests; B35's truncation test (and a planted look-ahead mutant caught) | **PASS** |
| Known look-ahead, fixed | FRED 2-year yield read on its own date (display only), until web.11 | **FIXED** (Amendment I, I2; its test fails on the old code) |
| Repainting | the engine reads higher-timeframe values as close[1]; forming bars are excluded from signals; payload archives per run (90 days) | **PASS** by design and test; a replay against archived payloads matched 180 of 180 at 2-decimal rounding (pack GA-23) |
| Timestamps / time zones / New York sessions | IANA zoneinfo (D-02). Daily bars on the New York 17:00 session since web.10 (D-18). Sessions verified against the broker's specification (Report E) | **PASS** |
| Price-source consistency | Twelve Data spot for every gold timeframe (one instrument); Yahoo for auxiliaries. The broker offset is one constant | **PASS for internal consistency; broker parity NOT VERIFIED** (GA-05) |
| Stale macro data | until web.11 a macro value counted for up to 5 days; the S&P 500 was > 8 h old on 47.5% of 15m bars | **FIXED** (Amendment I, I1 with revision 1) |
| Missing-data and market-closure handling | closed-market bars dropped (`b33.tradable`, production `trading_week_only`); a partial-failure warning per run (`run_check.py`); stale-signal gate (`test_stale_gate_paths` 35 tests) | **PASS** |
| Signal timestamps | alerts carry the bar's close time, server time and a LATE flag; fast-lane alerts follow the 15m close by seconds | **PASS** |
| Durable records | `forward-ledger` is append-only (never force-pushed); holdout archives grew byte for byte at the 3 Dec restart (70 entries moved); sweep and breakout outcomes appended since PR #141 | **PASS** |
| Records that are not durable | `market-data` (one orphan commit, replaced every run: the live alert state); `research-data` (force-pushed: old research inputs lost, so W13 is not reproducible) | **OPEN** (GA-15) |
| Alert delivery confirmation | proven to the ntfy server only (`DELIVERY_UNCONFIRMED` is the success state). HTTP 429 losses: 2 on 22 Nov; on 4 Dec one follow-up alert ("M15 +$10 REACHED, SELL") was lost and its 5 warning sends were also refused; the warning reached the phone at 07:33 UTC | **PARTIAL.** Delivery to the phone is unmeasured; 429s recur, even for single messages |
| Hard-coded or mock dashboard values | `test_index_json_strict`; the terminal band says N/A / UNAVAILABLE instead of filling gaps (`test_site_bbg`); the engine `p` is labelled NOT CALIBRATED (`test_uncalibrated_labels`) | **PASS** |
| Dead variables / misleading metrics | `audit/tools/inventory.py`: 43 modules, every switch passed, none unreferenced. The macro score "has no skill" (Amendment 12) but is still shown, labelled. The confirm-alert probability is a measured base rate, not a per-signal probability, and is labelled "measured" | **PASS**, with the labels as the safeguard |
| Silent failures | 122 production runs 3–7 Dec: 107 success. **2 failed** at the post-publish smoke test: the live site still served the previous build after 2 min; the next run published normally; 3 such failures in the 468 runs of the week before. **2 marked "cancelled"** although every step, including the publish and the smoke test, succeeded: the job hit its 20-minute limit after its last step | **NOT SILENT** (failures are visible). The "cancelled" status misreports successful runs |

## 2. Production risks (ranked)

| # | Risk | Evidence | Effect |
|---|---|---|---|
| F-1 | **The forward test never accumulates** | 11 freeze keys in 71 days; median life 5.4 days | no engine version can reach a decision point; the restarts erase the forward evidence the mandate asks for |
| F-2 | Costs partly assumed | Report E | every net figure carries ASSUMED spread and slippage |
| F-3 | Phone delivery unmeasured; ntfy 429 losses | §1 | an alert can be lost; the operator is warned only afterwards |
| F-4 | Research inputs not immutable (GA-15) | `research-data` has 1 commit | old results cannot be reproduced bit for bit (W13 not reproduced) |
| F-5 | Trial records split across branches (GA-02) | production 1,962 vs about 4,447 distinct | no programme-level overfitting correction is possible |
| F-6 | Vendor data in a public repository (GA-16) | `market-data`, `research-data` | possible breach of vendor terms; operator to check |
| F-7 | Losses beyond the planned $650 | gap losses $6,061 (W5), $2,922 (W7) on $650 plans | a stop is not a guarantee |
| F-8 | Day-clustered intervals absent from `forward_stats.py` (GA-09) | tool source | forward intervals too narrow |

## 3. Tests run in this audit

| Commit | Suite | Result |
|---|---|---|
| Production `8dd8f592` (the merge of PR #166, on 3 Dec) | Python | 1,415 passed, 3 skipped |
| Production `8dd8f592` | JavaScript | 66 of 66 |
| The pack's commit `505f05ecc` | Python | 1,075 passed, 2 skipped (no scikit-learn in this sandbox) |
| The pack's commit `505f05ecc` | JavaScript | 20 of 20 |
| This branch (B35 only) | `tests/test_research_b35.py` | 8 tests; 3 planted mutants caught |
| This branch | `tests/test_integrity.py` | passes: research is never imported by production; seeded random streams only |

**Passing software tests show that the code does what its tests specify. They are not evidence of a trading edge.**
