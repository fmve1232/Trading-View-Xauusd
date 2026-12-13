# Traceability & Wiring Audit — Findings

**Artefacts:** the five files in `artefacts/`, hashes per `audit/MANIFEST.sha256` (verified `OK` before and after this audit).
**Question asked:** end-to-end traceability — is every feature wired, is anything dead, are the engines aligned and calibrated.
**Method:** mechanical symbol-level traceability over **100% of symbols in all five files** (declarations, assignments, reads, function params, scope-aware occurrence counting), followed by hand-verification of every hit and manual trace of the decision path and each named engine.

**Coverage statement, stated honestly.** Every symbol in all 16,207 lines was mechanically traced. The decision path, the SL/TP construction, the probability/calibration chain and the liquidity / volume-profile / trend engines were then read and verified by hand. I did *not* give equal manual attention to all 16,207 lines, and I do not claim to have. Where a finding is mechanical, the evidence is reproducible; where it is judgement, it is labelled.

**Nothing was changed.** No tuning, no fixes — per `AUDIT_PROMPT.md` §9.

> ## ⚠ CORRECTION AND FIX STATUS (applied after this report was first written)
>
> **F-A01's severity rationale was wrong and is corrected below.** The volume-profile
> block is guarded by `barstate.islast` (v1 L1914 / v2 L1911), so it computes **only on
> the chart's final bar** — in the Master as well. My original claim that the Master
> "picks a stop from 7 candidates and a target from 10" while the arms pick from 6 and 8
> is true **only on the last bar**; on every historical bar the Master's VP candidates
> were `na` too. The A/B's absolute PF and win-rate figures are therefore **not**
> distorted the way I stated. The real defect that guard exposes is different, is inside
> the Master, and is recorded as **F-A07** below.
>
> **Applied:** F-A01/F-A03/F-A04/F-A06 (v2), F-A07 (v3), **F-A02 + F-A05 (v4)**.
> All seven are now applied; F-A08 … F-A20 followed, status per row in the Summary
> table below. **F-A02's wiring is not a validation** — see the
> revised Question B below.
> Build v2 hashes are in `audit/MANIFEST.sha256`; v1→v2 line mapping in
> `audit/LINE_MAP_v2.md`.

---

## Summary

| ID | Severity | Class | Finding |
|---|---|---|---|
| F-A01 | MEDIUM *(was CRITICAL — see correction)* | `BUG` | Volume-profile engine absent from both arms while still consumed by the SL/TP candidate arrays — **FIXED** (parity port) |
| F-A02 | **CRITICAL** | `STAT` | Calibration engine display-only; no calibrated probability gated any trade — **WIRED in v4**; underlying validity still unestablished |
| F-A03 | HIGH | `BUG` | The Decision Log explains failures against a gate set the engine no longer uses — **FIXED** |
| F-A04 | HIGH | `BUG` | OB/FVG volume-quality values computed every bar, consumed by nothing — **FIXED** (removed) |
| F-A05 | MEDIUM | `STAT` | Weighted evidence composite (`bullScore`) did not gate entry — **WIRED in v4** through the same calibrated channel |
| F-A06 | LOW | `PRES` | Stale line citation for the BOS complement — **FIXED** |
| F-A07 | **HIGH** | `STAT` | *(new)* Volume profile is last-bar-only, so the live plan can use levels no historical bar could — **FIXED** (option 3, marked basis) |
| F-A08 | **HIGH** | `BUG` | *(new)* Visuals drew order blocks on a 2.5× looser threshold than the Master while claiming parity — **FIXED** (engine ported) |
| F-A15 | **P0** | `BUG`+`STAT` | Platt map fitted on `bullScore` was evaluated on `bearScore`; since F-A02 this **gated entries** — **FIXED v12** |
| F-A14 | P2 | `PRES` | F-037's suppression incomplete: `wrCIStr` still rendered a ±x% interval over the rolling population (`WR 74%+/-4%`) — **FIXED v13** |
| F-A16 | P2 | `STAT` | Short probability was the complement of a bull fit whose denominator includes timeouts — optimistic by the timeout rate — **FIXED v14** (bear fit + conditional gate) |
| F-A17 | **P1** | `BUG` | Plan touch probabilities read a 1.5×ATR-unit histogram with plan-stop-unit distances; SL always the 1-unit rate — **FIXED v14** |
| F-A18 | P2 | `BUG` | Regime adjustment could push the calibrated probability to 1.175 (short complement negative) — **FIXED v14** (clamp) |
| F-A19 | **P0** | `STAT` | `planExpectancy` (a difference of marginal touch rates) vetoed trades as if it were an expectancy — **FIXED v14** (race expectancy) |
| F-A20 | MEDIUM | `PRES` | EdgeCases C3/C5 asserted pre-F-A10 behaviour and passed, because they tested the harness's own model — **FIXED v14** |
| F-A21 | MEDIUM | `BUG` | Dead and broken code: a what-if scenario engine that computed factors and never used them, unread/self-only accumulators, write-only buffers, 394 lines of dashboard remnants per strategy arm, and 2 inputs orphaned by v15 — **FIXED v16** |
| F-A22 | **P1** | `STAT` | Cornish-Fisher applied FORWARD to an observed z-score, counting fat tails twice (99th pct: 6.64 vs a true 2.33); feeds `mrComposite` and an analog feature — **FIXED v16** (Newton inverse) |
| F-A23 | P2 | `STAT` | Kelly used the bull win rate for shorts, and 1−p as the loss probability, so timeouts counted as losses — **FIXED v16** (f* = (pb−q)/(b(p+q))) |
| F-A24 | P2 | `STAT` | Platt WLS weighted each bin by n, not the inverse variance of its logit, n·p(1−p) — **FIXED v16** (Berkson) |
| F-A25 | P3 | `STAT` | Brier decomposition mixed smoothed frequencies with the raw base rate over different bin sets, so the identity failed — **FIXED v16** |
| F-A27 | MEDIUM | `PRES` | EdgeCases A3/A6 asserted the pre-F-021 rounded categories and FAILED on the chart (engine correct) — **FIXED v20** |
| F-A28 | P2 | `PRES` | Dashboard "WR" for a bearish bias was 1 − P(bull) = "bear OR timeout" (showed 80% on a ~20% chart) — **FIXED v20** (bear rate) |
| F-A29 | **P0** | `BUG` | Strategy entries required `recentBars` (last 120 bars): the backtest could only trade the final ~5 days, so it took 0 trades — **FIXED v20** (switchable, default all bars) |
| F-A30 | **P0** | `BUG` | OB, FVG, displacement, SMT and climax DETECTION were gated by display toggles defaulting OFF: the decision ignored the zones Visuals draws, and half the entry trigger was disabled — **FIXED v21** (engine inputs, default ON) |
| F-A31 | P1 | `PRES` | BUY/SELL alertconditions not confirmed-bar gated; alert text had no MT5 plan; no alert on decision change, SL/TP1 or risk lock — **FIXED v21** |
| F-A32 | **P0** | `BUG` | *(compiler-reported)* Master v23: `too many tokens: 100820` (limit 100,256); the lexical estimator's ratio had drifted 2.466 → 2.515 — **FIXED v24** (auction layer moved to Diagnostics) |
| F-A33 | P3 | `NUM` | *(compiler-reported)* Diagnostics: `ta.correlation` in a ternary skipped bars in its window; `_v` shadowed a global — **FIXED v24** |
| F-A59 | P3 | `PRES` | *(operator's v60 chart, 4H, 2026-10-16)* (a) Master SIGNAL cell and Diagnostics printed `NaN` for a feature edge with no resolved analogs (`edge S/H/L/M/C 4/NaN/9/-5/4`); (b) the Master's new analog line was wider than the SIGNAL column and clipped at both ends; (c) the Master omitted the overfit flag Diagnostics shows (`IS38%/ROLL17%!FIT`, in-sample WR > rolling + 15); (d) Diagnostics' header still said v44 and its 'Decision log' row, which is the twin's control-arm filter log (F-A03), was unlabelled and contradicted the Master's real 7-gate log; (e) Brief: a SELL / BUY trigger price had already crossed read 'away +2.79' instead of 'fires if this bar closes here', timeframes with no data on the chart (5M-4H on a 4H chart) showed a neutral ≈ instead of —, '1 bars ago', TP2 repeated when equal to TP1, and the arrow grid overlapped the panel's lower rows — **FIXED v61** (`_si` / `f_dgI` print —; analog lines re-flowed; !FIT added; labels corrected; Brief wording, — for unavailable layers, grid default Bottom Left) |
| F-A60 | P2 | `WIRE` | *(operator's v60 chart, 4H, 2026-10-16)* The Master's H2 SETUP read `H2 MIXED · last none yet` while the H2 card in Visuals read `TREND DOWN (1H 100, 4H 20, 1D 0)` with a SELL on 05-29. Same POC, same requests, same score formula, byte-identical H2 block — but the block's INPUTS, outside the fences, differed: the Master fed it the engine's `htf1hScore / htf4hScore / htf1dScore`, which are set to 50 when that layer is not above the chart timeframe (`htf1hAvailable = chartTFSeconds < 3600`, `htf4hAvailable = … < 14400`). On a 4H chart 1H and 4H were forced to 50, so 2-of-3 agreement was impossible and the Master's H2 could never fire on 1H or higher charts; Visuals and Strategy_H2 use the raw scores. On 15M / 30M (the registered TF is 15M) every layer is available and the two always agreed. `h2_parity.py` compared only the fenced block, so it passed — **FIXED v62** (the raw scores `h2S1 / h2S4 / h2SD` are computed once and the engine gates them exactly as before; `h2_parity.py` now checks the inputs too and fails on v61; `refactor_check.py` proves the engine's three scores unchanged) |
| F-A61 | P2 | `RUNTIME` | *(v63 input audit, `inputs_check.py`)* The five core lengths `ema20Len / ema100Len / ema200Len / atrLen / adxLen` had no `minval` in all six engine copies, nor Visuals' `adxLenV`: a 0 typed in Settings stops the script (`ta.ema` / `ta.atr` / `ta.dmi`: length must be > 0). Every other length input was already bounded. Defaults unchanged — **FIXED v63** (`minval=1`; the same edit in all three arms, so the A/B diffs stay 5 / 4 hunks; `inputs_check.py` check 5 fails on v62) |
| F-A62 | P1 | `CALC` | *(v63 timeframe audit, `tf_check.py`)* The London DST tracker assumed the last Sunday of March / October was the 25th until it SAW that Sunday, so in years where it falls later the days from the 25th to it had `euIsDST` wrong: 38 trading days over 2020-2027 (e.g. 25-29 March 2024). On those days London open / close and the London killzones were an hour off, which moves `sessionQuality` — an entry-gate input (`>= 30`), the TQ score and confidence — and Visuals' session shading. US DST was correct. Found by executing the session engine bar by bar against the IANA zones — **FIXED v63** (last Sunday from today's date, `31 - ((dow - 1 + 31 - dom) % 7)`, in the Master, the three arms (rebuilt into Diagnostics / Brief) and Visuals; 0 errors on every timeframe 1m-M over 2020-2027; 52,560 errors on 1m with v62) |
| F-A63 | P3 | `PRES` | *(v63 timeframe audit)* The DECISION panel's MTF line printed a layer that is not above the chart as a measured 50 (`C≈50` on 15M), averaged INST with that phantom 50 on 1H-3H charts, and `Agree x%` divided by a fixed 5, capping it at 20% on 4H. The engine itself has used only live layers since F-A40 (v34) — **FIXED v63** (display only: — for a dead layer, INST over live layers, Agree over `htfFullAvail`, — on D and above; Master, and the arms' dashboard that Diagnostics shows; executed by `refactor_check.py`: = v62 wherever every layer is live) |
| F-A64 | P1 | `CALC` | *(v63 macro review, operator: "check all the macro indicators")* Every gold-vs-macro correlation compared gold's return on THIS bar (`goldRet`) with the asset's return built from `request … close[1]`, i.e. the bar BEFORE: a lag-1 cross-correlation, near zero for liquid markets. In a model a true +0.80 read −0.02; on a 15M chart the 1H assets (DXY, US10Y, TIPS) also changed on 1 bar in 4. The correlations set the adaptive macro weights (so the weights were ratios of noise and the fixed-weight EURUSD dominated), half of macro confidence (correlation health) and the arrow strength — the v60 screen's 'every macro arrow ≈', which the v61 review wrongly read as weak coupling. The vote DIRECTIONS (EMA trend states) were right — **FIXED v64** (chart-TF assets pair with `goldRet[1]`; macroTF assets with gold requested exactly as they are, over windows counted in macroTF bars; a window beyond the history limit reads as no data. Master, three arms, Diagnostics, Brief. `macro_check.py` traces each correlation to its request and fails on v63; its model recovers the true r, v63's pairing does not) |
| F-A65 | P2 | `CALC` | *(v64 macro review, operator approved option 3)* The macro composite counted the same factors more than once. The dollar: a DXY vote and a EURUSD vote (EUR is 57.6% of DXY), DXY momentum and EURUSD momentum, with EURUSD on a fixed weight of 20. The 10Y: with the default TIPS symbol (`TVC:US10Y`, Q5.5) the 'TIPS' vote was the 10Y vote again. So the '6 macro votes' were ~4 independent factors, and the majority threshold (3 of 6) was a majority of duplicates — **FIXED v65** (USD counted once: DXY, with EURUSD voting, weighing (by |corr|, not 20) and adding momentum only when DXY has no data, gated in the score term too because the zero-correlation fallback weights still gave EUR 20; TIPS off while its symbol is the 10Y's; the majority is ceil(pool/2) over USD / 10Y / SPX / silver (+ TIPS as its own feed, + GC when valid); confidence availability over the same feeds; Diagnostics' V1 shadow uses the same majority. `macro_check.py` C executes it in every engine copy) |
| F-A66 | **P0** | `BUG` | *(compiler-reported, operator's v67 paste, 2026-10-17)* Master v67: `Compiled code contains too many tokens: 100335. The limit is 100256` (CE10117). The estimate was ~97,800: compiled tokens are not lexical x 2.515. TradingView expands every user-function call, so v67's `(x ? 1 : 0)` -> `_b1(x)` (53 calls) and earlier helper rewrites (`_gS/_gC/_gF`, `tc`, `_m`, `_si`, v59-v61) cost tokens while the lexical count fell; on the compiles of v23 and v67 a large function called once is also counted twice (definition + expansion). By the same model the v67 Brief was over too (~101,860, not yet pasted). — **FIXED v68** (nothing removed: `_b1` rewrite undone; the Master's three single-call dashboard functions placed at their call site in `if true` scopes; `_gS/_gC/_gF/tc/_m` written out at each call; the Brief grid drawn by one `table.cell` in a loop over its 28 cells instead of 28 expanded calls. `refactor_check.py` derives the Master from its v66 commit with `fix_v68.py` byte for byte; new `compile_est.py` (expansion model, calibrated on the three compiler reports) replaces lexical x 2.515: Master best-fit 92,500 / pessimistic 99,000; Brief 96,600 / 98,700. Compile NOT RUN on v68) |
| F-A67 | **P0** | `BUG` | *(compiler-reported, operator's v68 paste, 2026-10-17)* Master v68: `The main body of the script is too long. Try wrapping code in functions` (CE10295). v68 had inlined the three single-call dashboard functions to save compiled tokens; that moved ~4,400 lexical tokens into the main body (23,732 → 28,122), which has its own limit (the v68 Diagnostics compiled at 26,538). The Brief v68, the Visuals and the Diagnostics compiled — **FIXED v69** (the functions stay functions; the Master is the v66 Master, which compiled, plus only the small-helper write-outs: main body 23,794, model 99,000-99,540 vs v66's 100,100-100,200. `compile_est.py` now also gates the main body (≤ 26,538) and fails on v67 and v68. Compile NOT RUN on v69) |
| F-A68 | **P0** | `BUG` | *(compiler-reported, operator's v70 and v71 pastes, 2026-10-18)* The Master with the five gold drivers (GD block) does not compile: v70 `Compiled code contains too many tokens: 103989` and v71 `104510` (limit 100,256, CE10117), where `compile_est.py` said 99,616 and 99,602. First blamed on v70's `DCell` record type (37 `DCell.new` calls); **that explanation is REFUTED**: v71 had no record type (plain-array queues) and came out 521 tokens higher. What v70 and v71 share beyond the v69 Master (which compiled) is the GD block (5 more `request.security`, 2 `ta.correlation`, ~950 lexical tokens) and a cell queue; the model misses 4,400-4,900 tokens there and the cause is NOT identified. The Brief and Visuals carry the same block and compile. — **REVERTED v72**: the Master is the v69 file byte for byte (it compiled); the five drivers stay on screen in Visuals (always on the chart beside the Master) and the Brief. `compile_est.py` lists both failures in KNOWN_OVER with the model's miss, drops the record-type term, and FAILS a Master containing the GD block; `macro_check.py` E requires the block NOT in the Master. Placing the drivers in the Master needs the real cost measured first (a compile that fails reports its exact count). Compile of v72 = the v69 compile (same bytes) |
| F-A69 | P2 | `BUG` | *(operator's v76 screenshot, 2026-10-20)* Visuals v75/v76: the LIQUIDITY · SWEEPS and GOLD DRIVERS docks did not appear; only the H2 dock (under DECISION) did. All three were separate tables at `position.top_right`, and TradingView shows one table per position per script (the last created). No static checker models rendering, so all passed. — **FIXED v77**: one dock table (`dkT`) holds all three, in the Master's columns 4 / 6 / 8, with one gap (default 25 %); the separate candle card's Top Right moves to middle right while a dock is on. `panel_check.py` 5 now requires exactly one dock table and no other table in the top-right corner. **Confirmed by the operator's v77 screenshot (2026-10-21): all three docks render, aligned** |
| F-A70 | P3 | `BUG` | *(pre-deployment test of v81, 2026-10-21; found by executing the tiles with missing data)* Every H2 TREND row in Visuals (separate card, terminal panel, dock, and the v81 ticker's tooltip) printed the 1H / 4H / 1D scores with `str.tostring(x, "#")`, which shows **"NaN"** when a score is missing (early history, a data gap): `4H NaN`. Static checks cannot see it (Pine prints NaN silently). — **FIXED v82**: `f_sc()` prints "—" for a missing score, in all 12 places, outside the byte-locked H2 block (`h2_parity.py` PASS). `panel_check.py` 9 executes all 22 tile and TREND texts over 1,500 random states with na inputs: 0 NaN; restoring one old print brings 369 back (mutation-tested). Compile NOT RUN on v82 |
| F-A71 | P2 | `BUG` | *(bug-class scan, 2026-10-21; `bug_scan.py` T1)* The news-suppression input was labelled "News Event Window (UTC)", but `time(timeframe.period, newsSession)` has no time-zone argument, so it runs in the chart symbol's EXCHANGE time zone (America/New_York for OANDA XAUUSD, the engine's documented F-033 assumption). The tooltip's own example (1300-1500 for FOMC Wednesdays; FOMC = 14:00 New York) is New York time, so the logic was right and the label wrong. An operator entering UTC times would have blocked the wrong 4-5 hours (the default is empty = off). In every engine copy. — **FIXED v83**: label "News Event Window (New York time)" and the tooltip say exchange time, not UTC. Logic, default and token count unchanged (`fix_v83.py`), applied identically to the Master, the three arms (A/B hunks 5 / 4) and the rebuilt Diagnostics and Brief; `refactor_check.py` derivation extended. Compile NOT RUN on v83 |
| F-A72 | **P0** | `BUG` | *(compiler-reported, operator's v84 paste, 2026-10-21)* Master v84: `Compiled code contains too many tokens: 100332` (limit 100,256). v84 = the compiled v72 Master + the F-A71 label (string text only) + ~40 raw tokens of H2-sweep alert text; `compile_est.py` said 99,602, under the v66 Master's 100,204, which had compiled. So the real headroom of the v72 Master was under ~80 tokens, and the v66 ceiling is too loose for the post-v68 lineage. — **FIXED v85**: the Master is the v83 file byte for byte (= v72 + label); the H2 swing-sweep alert moved to Visuals (`panel_check.py` 10 executes it); `compile_est.py` lists v84 in KNOWN_OVER and caps the Master at the v72 estimate (99,543 / 99,005); the failed v84 Master now FAILS the gate. Rule: a Master addition needs measured savings first. Compile of v85's Master = the v83 file (NOT RUN; same tokens as v72) |
| F-A73 | P2 | `PRES` | *(Phase 1 research audit, 2026-10-22)* The Master's SIGNAL cell printed its forecast scores as "L 52% S 30% R 18%", and Visuals' glance called them "calibrated next-1R" odds. They are not calibrated: Diagnostics' reliability table (Oct 2026) has the top band predicting 52% and delivering 26%, and bands 1-4 barely separate (observed 31 / 28 / 26 / 26%). A number printed as a probability that is wrong by a factor of two invites over-trading. — **FIXED v86**: the cell reads "score L 52 S 30 R 18" (`fix_v86.py`: one literal and one concatenation fewer, so fewer tokens than the compiled v83 file; Master-only line; `refactor_check.py` derivation extended); Visuals' glance, gauge and ticker texts say "scores, not odds"; the new CHECKS · RISK panel row SCORE states it. The engine's `mP=` text is in every engine copy and is left as is (an engine-copy change); the SCORE row covers it. `v86_check.py` 9 executes the old and new cell: same numbers, no "%". Compile NOT RUN on v86 |
| F-A74 | P2 | `DESIGN` | *(Phase 1 research audit, 2026-10-22; measured against the official calendar)* The engine's scheduled-news window (`newsWindow` in `f_regimeEngine`, which sets ABNORMAL: SL x2.0, size x0.5, confidence cap 60) is a date GUESS: NFP = a Friday on day 1-7, CPI = any weekday on day 10-15, 12:15-14:00 UTC. Against the BLS / Fed schedules, Nov 2026 - Dec 2027, it misses 2 of 14 NFP releases (2027-01-08, 2027-10-08: day 8), all 10 FOMC statements (14:00 New York = 18:00 / 19:00 UTC, outside the window), and 46 of the 73 days it flags have no NFP, CPI or FOMC release. The Master's separate news SUPPRESSION takes one recurring session (default off), not dates. — **RECORDED, engine not changed** (the line is in every engine copy and the website's port; changing it changes regimes, stops and sizes, so it would be an engine change with a new pre-registration, not a display fix). **v86 display**: Visuals carries the dated official calendar (38 events to 2027-12-10), the window shading, a NEWS check with countdown and a news alert; `v86_check.py` 4-5 execute the decoding (vs the official list, DST-correct) and the window / one-alert-per-event logic bar by bar |
| F-A75 | P3 | `RUNTIME` | *(operator's chart, 2026-10-21)* EdgeCases showed "Runtime error: Unknown error" with no line. The file had shown ALL PASS 99 at v54 and was unchanged since; the error cannot be reproduced here. — **MITIGATED v86, OPEN until the operator's run**: the 99 assertions (pure functions of constants: `v86_check.py` 10) run once at bar 0 and the table is drawn on the last bar, so the harness no longer depends on `barstate.islastconfirmedhistory` or any market state; assertions unchanged (`edgecase_cites.py` PASS). If the error persists, remove the harness from the chart: it is a run-once diagnostic |
| F-A76 | P2 | `PRES` | *(operator, 2026-10-29: "in some cases Visuals & Master show different directions, it confuses me")* Three different "macro" readings were on screen: the Master's MACRO cell (DXY, 10Y, TIPS, SPX, silver, EURUSD as DXY's stand-in, correlation-weighted, ±100), Visuals' GOLD DRIVERS arrow (the net of five OTHER instruments: USDJPY, oil, real yield, breakeven, 2Y) on the ticker, dock header and glance, and the v86 daily-regime tile's ✓ / ✗ (20-day real yield + DXY). Each is computed correctly, but they measure different things, so they could point opposite ways under one label. — **FIXED v88**: Visuals carries the Master's macro chain verbatim (`MX-BEGIN` … `MX-END`, 164 lines + 9 engine lines it already had: the full backward slice of macroIntelScore / Label / Valid) and shows the Master's verdict on the ticker tile, a panel MACRO row and the glance, with each component's contribution in the tooltip; the five drivers are labelled OTHER DRIVERS · context (their net only in tooltips); the regime tile lost its macro mark (the panel row says "20d"). `v88_check.py`: block verbatim and in order, slice complete, mxVerdict == the Master's expression, score / label executed from both files (5,000 states, 0 mismatches), mutation-tested (a changed weight or comparison FAILs sections 1, 2, 4). Compile NOT RUN on v88 |
| F-A77 | P1 | `BUG` | *(institutional audit, 2026-10-31; `brief_trace.py` 7 failed on the website's new line)* Since 2026-10-22 the website's Market Brief withholds "Wait for a trigger" on a timeframe whose own live H4 record is losing (`h4Losing`: N >= 50 and t = mean / (sd / sqrt N) <= -2) and tells the trader to read the triggers as levels, not entries. The Pine Brief kept the old rule. With the ledger of 2026-10-31 the 5m H4 record is N 511, t -4.75: on 5m the Brief said the opposite of the system of record. — **FIXED v90**: `brief_panel.pine` carries the site's rule with the record typed in per timeframe (5m / 15m / 1h / 4h; defaults from the ledger, recomputed by `brief_trace.py` 7), DO NOW and PLAYBOOK say "levels only (losing H4 record)"; the Brief rebuilt (`build_brief.py`, diff = the rule + inputs + stamp). `brief_trace.py` 7 runs the site's own `h4Losing` and `doNow` lines in Node against the Brief's lines: 6 DECISIONs x 4 playbook sides x 9 records x 5 timeframes = 1,080 states, 0 mismatches; mutation-tested (the old rule: 108 mismatches; a changed default: FAIL). Compile NOT RUN |
| F-A78 | **P0** | `STAT` | *(institutional audit, 2026-10-31; `engine_calibration.py`)* The engine's calibrated probability (website `cal_p_long`, the Pine engines' calibrated P shown as `mP` and used by the calibration veto) has **no predictive skill**. The website engine was run read-only on its market-data store and its every-bar forecast scored against the event it is defined on, labelled independently (+1R before -1R within N bars, R = adaptive ATR x regime SL multiple, stop first): 15m (2026-08-05..10-30) 3,043 resolved races, AUC 0.484 (block bootstrap 0.453-0.511), Brier skill -0.056 vs a constant base rate; 1h (2026-03-02..10-30) 1,661 races, AUC 0.515 (0.483-0.548), skill -0.042; the same before and after the forward start; reliability flat (15m quintiles p 0.30..0.62 -> observed 0.43..0.51). Diagnostics' reliability table (display, F-A73) shows the same. The scorer was validated on synthetic perfect / constant forecasts. — **OPEN, BLOCKED by A7**: the line is the website's frozen engine (and every Pine engine copy); removing the veto or re-calibrating is a pre-registered website change. **Mitigated on the chart**: the Master prints scores, not % (v86); Visuals' SCORE row states the measured AUC (v90). **Website (operator: "Go for 1 & 2", 2026-10-31): PR #49** (branch `claude/website-a12-h6-a13-split`): Amendment 12 relabels the score on the site and registers arm H6 = the engine's signal without the calibration veto (own freeze key; engine key unchanged, no record restarts; pytest 158 passed); Amendment 13 re-registers the research split blind (development 2020-01-24 – 2023-01-24, validation – 2024-06-30, holdout 2024-07-01 – 2025-12-31). **PR #49 MERGED 2026-10-31**: the site relabel is live and H6's forward record starts at the next pipeline run; the engine and its veto are unchanged, so F-A78 stays open as a measured property of the engine, now tested by H6 |
| F-A79 | P2 | `RISK` | *(independent v90 audit B-01, 2026-10-31)* The Master's lot size was risk$ / (stop distance × $ per point): a stop-out also pays spread + 2 × slippage + commission (0.77 pt at defaults), so the realised loss was 8–24% ABOVE the stated risk for 3–10 point stops (e.g. $10k, 1%, 3-pt stop: 0.33 lot, $124.41 lost against a $100 ceiling), contradicting the F-002 comment ('intended risk as a CEILING'). Visuals already sized on stop + cost. — **FIXED v91** (`fix_v91.py`): lots = risk$ / ((stop + cost) × $/pt), cost = the plan's own round-trip cost (`_cR`: session spread tier; `_liveCostATR` now uses `_sessSpread`, so the cost-to-target % shows the same cost). Paid for by three identical-output guard removals in the same function (Master model 99,535 → 99,510). `v91_check.py` 1–3: identical output on 30,000 cases; v91 never exceeds the ceiling, v90 did in 10,750 (positive control); cost == plan cost in every session tier. Display only: not in the DECISION slice. |
| F-A80 | P2 | `PRES` | *(independent v90 audit B-02)* Two lot sizes for one trade on the chart: the Master's account default $10,000 vs Visuals' $25,000 (operator, v89); Visuals' default stop is 1 ATR(14), not the Master's plan stop. — **FIXED v91**: Master `accountSize` default 25,000 (operator-approved display-only default, recorded in `inputs_check.py` APPROVED and verified outside the DECISION slice by `v91_check.py` 4); Visuals' RISK row reads '(1 ATR, not the Master's plan SL: type it in)' when no stop is typed. Remaining difference by design: the Master sizes on half-Kelly capped at Risk %, Visuals on the typed Risk %. |
| F-A81 | P1 | `PROCESS` | *(independent v90 audit C-02; mutation test `v90_mutation.py`)* `bug_scan.py` printed look-ahead (R1), intrabar-alert (A1) and `timenow` (R4) hits but ALWAYS exited 0: a seeded repaint (`close` in a daily `lookahead_on` request) printed 'R1 1' and passed. — **FIXED v91**: R1 / A1 / R4 hits fail unless their code line is in a triaged ALLOW list (14 entries, all Visuals, each triaged in `STRATEGY_MAP_AND_BUG_CATALOGUE.md` §2–3; matched by line text, not number). Positive controls: the seeded repaint and an unconfirmed BUY alertcondition both exit 1. |
| F-A82 | P2 | `RISK` | *(independent v90 audit B-09)* The Master's entry gate `recentBars = bar_index > last_bar_index - recentBarsLen` (120 bars) also limited the signals the RISK LOCK counts. After any reload (chart reopen, timeframe or input change) on 5m (120 bars = 10 h) or 1m (2 h) the lock forgot losses from earlier the same NY day and could lift, while an alert created earlier kept its own state. The Master draws nothing historically and recentBars is always true on the live bar, so the window changed nothing visible except that. — **FIXED v92** (`fix_v92.py`): the Master carries the twins' `backtestAllBars` switch, byte-identical (default ON: every bar, as the arms and the website); OFF restores the 120-bar behaviour. `v92_check.py` 1: the Master's own risk-tracker block executed bar by bar on a 5m day with three early losses: ON -> LOCK:DAYLOSS (day R −3.0), OFF (v91) -> no lock (day R −1.0, positive control); 2: recentBars true on the live bar in every setting. Paid for by two identical-output rewrites (v92_check 4); Master model 99,510 -> 99,503. |
| F-A83 | P2 | `COST` | *(independent v90 audit B-03)* No file raised transaction cost at news, although the design called for 3–5× spreads around NFP / CPI / FOMC; the Master's news block is OFF by default and its engine news window is guessed with no FOMC (F-A74). — **DISPLAY PART FIXED v92**: Visuals' COST and RISK rows multiply spread + slippage by `nwCostMult` (default 3, the low end of the stated design, not fitted; set it from the broker's news-time spreads) on bars inside the dated windows, so the suggested lots shrink there; the NEWS row states that the engine neither blocks nor re-costs news. `v92_check.py` 3: the cost line executed in and out of the window, lots never larger inside (2,973 / 2,973 cases). **ENGINE PART OPEN (website):** the dated calendar in `newsWindow`, FOMC, and a default news block change signals; they are frozen engine code shared with the website (A7) and need a website amendment, then all engine copies. |
| F-A84 | **P1** | `PROCESS` | *(found while building v95, 2026-11-01)* `order.py` and `undeclared.py` printed their findings but ALWAYS exited 0 (C-03, the class of F-A81). The v94 Visuals (commit c18c4f765, pushed, NEVER sent to the operator) read `lkSLp` in the RISK stop line before the link lines declared it, a declaration-order error TradingView rejects; the suite's exit codes said `order=0`. — **FIXED v95**: the link lines moved, unchanged, above the RISK stop line (`fix_v95.py`); both tools exit 1 on any finding. Positive control: `order.py` on the v94 Visuals exits 1. Lesson recorded: read a screen's counts, or make it a gate; `precheck`, `pinelimits` and `deadcode` already gated, `sequence` is a triage screen by design. |
| F-A85 | P2 | `PRES` | *(F-030, open since v21; operator 2026-10-31: "Master & Visuals should be 100% aligned" -> "Copy the engine's code")* Visuals' BOS / CHoCH labels and CHURN came from a one-pivot detector, not the engine (labels prefixed '~'); its FVG boxes used ATR(14) × 0.3 and a 60-bar life, the engine adaptive ATR × 0.3 and 30 bars. — **FIXED v95**: the SX block is the Master's slice for bosLabel* / chochLabel* / mssLabel* / fvgDetected, 97 lines verbatim; labels (now with MSS), CHURN and FVG boxes read it; the order-block displacement and the ADX / DI display read the engine's adaptiveATR / adxVal / DI, and the three "(match Master)" inputs are the engine's own (held equal by `inputs_check`). `sx_check.py`: verbatim, complete, wired, CHURN executed, derivation. **v96 (operator: 'Go ahead with order-block retention alignment')**: the engine's OB lifecycle and displacement are in the SX block too (206 Master lines); the boxes are rebuilt on the last bar from the engine's queue (newest first, ≤ obKeep = the engine's 5), faded + '½' when 50% mitigated, bold for the engine's active block; Visuals' own displacement copy and 'OB displacement (xATR)' merged into the engine's dispMult. `sx_check.py` 3 / 4b. No retention difference remains. |
| F-A86 | P2 | `PROCESS` | *(found while preparing the v97 send, 2026-11-02)* The website restarted its engine at web.7 (Amendment 14, 2026-10-31 17:23 UTC): the forward-ledger files now hold only the new freeze key and the earlier records moved to `holdout/archive`. The site's H4 verdict became losingRec(current) OR losingRec(archived) (`site/app.js`, research/03 7). Effects here: (1) `brief_trace` 7 crashed (the site's `h4Losing` now calls `losingRec`); (2) `v86_check` 7 found no rows under its date filter, caught the ZeroDivisionError and printed "NOT RUN (forward-ledger branch not reachable)" INSIDE A PASS LINE, with a false reason; (3) `v93_check` / `v97_check` 3 lost their real-data signals (v97 FAILED on 0 signals); (4) the Brief said "H4 live" and Visuals "as of 2026-10-31 00:58" for records that are now the archived web.6 ones. The VERDICTS shown were still the site's (every typed default equals the archived record, and the web.7 records have N < 50). — **FIXED v98**: `brief_trace` 7 runs the site's `losingRec` / `h4Losing` with both records (6,840 states, positive control 108) and recomputes the verdict from the ledger by freeze key as `report.py` does; `v86_check` 7 does the same for Visuals, fails when the ledger is unreachable, and swallows nothing (mutation lgN 171 -> 172 caught); `v93` / `v97_check` read current + archive; `ledger_stats` lists each archived key separately, never pooled; the Brief and Visuals labels say "web.6 archived, to 2026-10-31 17:23 UTC". No engine, verdict or value changed. Checked too: `pine_web_parity` against web.7 (@ 6725c68bb) PASS (the outcome event is unchanged; web.7 changed backtest gap fills only). |
| F-A87 | **P1** | `BUG` | *(found by the new `level_check.py`, v99, 2026-11-02)* The NY trading-day rollover compared both bars with the CURRENT bar's 17:00 New York boundary. On the US DST-start Sunday with an 18:00 New York open (spot gold is closed Friday 17:00 -> Sunday 18:00, as the website's `sources.py` masks it), Friday's last bar (16:55 EST = 21:55 UTC) lies after the new boundary (17:00 EDT = 21:00 UTC) and before Sunday's first bar (22:00 UTC): no branch fired, and Friday + Monday were one "day". Measured on the real 1H feed, 2026-03-08: PDH / PDL wrong for 23 bars. Inherited by CDH / CDL, PWH / PWL, the plan's SL / TP candidates and the risk lock's daily reset (Friday's losses carried into Monday). In all seven engine copies (Master, three twins, Diagnostics, Brief, Visuals). The website (system of record) is correct here (`quantum/sessions.py`: crossed_day = the trading date, New York + 7 h, changes), so the Pine was OUT of parity. — **FIXED v99** (`fix_v99.py`): `_tdKey = math.floor((time - nyCloseDayMs) / msInDay)`, `crossedNYDay = not na(time[1]) and _tdKey != _tdKey[1]` (the old code kept as comments; the intermediates stay wired). `level_check.py`: == the website's semantics on every bar (real 5m / 15m / 1h; generated 1m ... 4H, 17:00 and 18:00 opens, 2024-2025), D / W / M still roll every bar, the v98 code and the F-004 regression are detected. Master model −33 / −43 tokens. |
| F-A88 | P2 | `BUG` | *(found by `level_check.py`, v99; OPEN, website engine first)* On a bar that starts a new trading day but not a new week, the `else if crossedNYDay` branch resets the daily values and does not add that bar's high / low to the week's (`nyWeeklyHigh` / `Low`). PWH / PWL can omit the first bar of each Monday-Thursday session. Real 1H feed: PWH differs from the calendar-true week high on 345 of 4,021 bars, PWL on 230; 5m / 15m real data: 0 (the first 5-minute bar is rarely the week's extreme). **The website's engine has the same structure** (`quantum/engine.py` ~294-306, a faithful port), so fixing the Pine alone would break parity with the system of record: the website project fixes its engine first (an engine change, an amendment), then the Pine follows. `level_check.py` gates on the website's semantics and prints the calendar-true difference as F-A88's measured size. **Fixed v109** (the website fixed it first: Amendment F1, IA-05, docs/PLATFORM.md D-14, 2026-11-15; the Pine follows in all 7 level copies, `fix_v109.py`; `level_check.py` now gates on the calendar-true week, and the pre-F1 block is its positive control). |
| F-A89 | P3 | `DISPLAY` | *(found by `edge_check.py` E3, v100; both engines, website first)* `macroIntelValid` (and the website's `macro_valid_any`) leave TIPS out, while `macroStrengthScore` includes `msTIPS`: with TIPS the only live feed the MACRO label shows "N/A" while the score (28 in the test) still feeds the evidence lines. Reachable only if DXY, 10Y, SPX, EURUSD and silver all fail while TIPS works. Parity with the website holds, so the fix belongs there first. |
| F-A90 | P2 | `ALERT` | *(edge case E7, v100)* The Master's BUY / SELL `alert()` fired on EVERY bar of a signal run, not once: the website's engine (the verified port) on the live 15m store, 2026-08-05 -> 11-03, had the executed BUY true on 36 bars in 7 runs (up to 9 bars), so 29 of 36 BUY alerts repeated a signal already sent, each with a fresh MT5 plan at a later price (up to two hours late on 15m); SELL 10 of 21. — **FIXED v100** (`fix_v100.py`): `and _confDirLabel[1] != "BUY"` / `"SELL"` on the two alert() lines (BUY on the DECISION cell == shouldBuy and not tqVeto, the lock included). The DECISION cell, the plan, the DECISION-change alert and the alertcondition() entries are unchanged. `edge_check.py` E7: one alert per run on its first bar over 4,000 random bars (173 BUY / 186 SELL runs, 19 flips); the v99 condition repeats 468 times. Master model +23 / +30 tokens, still below v83 (compiled). |
| F-A91 | P3 | `PARITY` | *(edge case E3, v100; documentation for the website project)* The Pine's macro stale guard (`MACRO_STALE_MAX = 2` over a cached close) cannot take effect: the EMAs from the same request have no cache, and with `barmerge.gaps_off` a request is na only before its first value. A macro feed that STOPS updating keeps voting on its frozen value; the website drops a macro value older than 5 days (`features.py` MACRO_STALE_DAYS). Not in PLATFORM.md's D-list. A Pine age check per feed needs Master tokens and should match the website's rule: website project first. — **FIXED v112** after the website's D-19 (Amendment I rev. 1): each macro request also returns `time_close[1]`; a value counts (`xxxValid`) only while its bar ended within 2 of the series' bars (5 days on 1D+), the correlation history reads `xxxHas` (<= 5 days), in every engine copy (`v112_check.py`, executed vs the website's `macro_current`). |
| F-A92 | **P0** | `COMPILE` | *(compiler-reported, operator's screenshot 2026-11-04)* Visuals (the v99 file; v100 is the same Visuals) failed with CE10295 "The main body of the script is too long", so it was not on the chart. compile_est's main-body gate (lexical tokens outside functions, calibrated on the Master) said 23,962 against a 26,538 ceiling: wrong for this file (the Master compiles at 23,844 on that measure). "Main-body tokens + 2 x the words in string literals" orders every known result: compiled Visuals v79 / v84 / v85 17,793-20,145, Master v83 27,758, Brief 29,629-29,677, Diagnostics 30,520-30,568; FAILED Master v68 32,640, Visuals v99 32,920 (its panel text is long strings in the main body). A model fitted on these points, not the rule. — **FIXED v101** (`fix_v101.py`): ten display-only top-level blocks (panel, ticker, tags, H2 card, three docks, levels, drivers card, structure labels) each wrapped in a function defined where the block was and called on the next line; each reassigns no global, calls no ta.* / request.* / plot-family function (checked). `v101_check.py`: an independent reconstruction gives v100 back exactly; one definition and one call each; v101 at 23,254 on the model. `compile_est` gains the main-body + strings gate (≤ the v83 Diagnostics' 30,568) with v99 Visuals and v68 Master as controls. Same screenshot: a Master compiled and drew its dashboard (its build stamp is not visible). |
| F-A93 | P2 | `PROCESS` | *(operator's v103 screenshot, 2026-11-14)* The chart showed the detail panel that v103's defaults switch off. TradingView keeps a chart's saved input values by POSITION; v103 inserted its two LAYOUT switches before the 159 existing Visuals inputs and 123 of them changed position, so the saved values landed on other inputs. No build had a check for this. — **Gate added** (`input_order_check.py`): every input of a file's previous build keeps its position, name and type; new inputs are appended only. v103's reorder is recorded as ACCEPTED: the operator resets Visuals' settings once (Settings → Defaults → Reset settings, then re-pick the two LINK sources, RUNBOOK Step 1a). No artefact changed: v103's defaults are correct (`v103_check.py` 4 executes them). |
| F-A94 | P1 | `RUNTIME` | *(operator's screenshots, 2026-11-26)* The Master and Visuals stopped with "Script takes too long to calculate": TradingView's run-time limit (20 s on the Basic plan). Both had carried the "Heavy script" warning since v39 / v68; v104 removed work (one table cell), so the limit was crossed by load, not by a v104 addition (the chart's bar count and TradingView's server time are not visible from here). — **Fixed v105** (TradingView's own remedy, "limit the bars it runs on"): the four chart scripts declare `calc_bars_count = 3000` (about 31 trading days on 15m); run time falls in proportion to the bars the chart had loaded. No formula, threshold, input or display changed; history-counted statistics (engine sample, H2 / BRACKET counts, CHURN) now count the last 3000 bars. `v105_check.py`. Run time itself is NOT measured here: the chart is the test. **v105 was not enough** (operator's screenshots 2026-11-27: the Master alone and Visuals alone still time out). **v106:** Visuals' footprint loaded 1-minute intrabars three times on every bar while the footprint was OFF (its default since v81): now one request, at the chart's timeframe while it is off (arrays read only under `if showFP`, output unchanged); `calc_bars_count` 3000 → 1500 in all four. If v106 still times out, the next step is the Pine Profiler on a short-history copy, not another guess. **v106: Visuals runs; the Master still times out** (operator's screenshot 2026-11-27, compiled and added, then the limit). **v107:** the Master's statistics scan (`runStatsEngines`, ~71,000 record passes on 1,500 bars, the bulk of its work) runs on the last `statsBars` bars (new LAST input, default 300, 0 = all): 82% fewer passes (`v107_check.py`); records are still written on every bar, so the last bar's statistics are the same computation on the same records (13 passes in the window, an earlier start decayed to < 1%); older bars show the statistics warming up. The twins, Brief and Diagnostics keep every bar (`statsScanOn = true`). **v107 measured on the chart** (operator, 2026-11-27, TradingView's "Calculated bars" field, which `calc_bars_count` adds to the Inputs): the PROBE (= v107) loads at 800 bars with Statistics scan 300, not at 805; the Master at 950 with Statistics scan 100; Density Spacious tips it over. **v108** removes work that changes no output (`v108_check.py`): Visuals / Master / Strategy_H2 rebuild the H2 100-bar profile only where it is read (sweep bars, the last two bars: real 15m, 10,809 bars, identical signals / plans / last-bar values), and the quantile pass copies natively in all six engine copies; defaults: engine copies 1,000 bars, Statistics scan 150 (saved chart values are kept). The run time itself is still measured only on the chart. |
| F-A95 | P3 | `DATA` | *(found building the MT5 line, 2026-11-27; website, open, information)* The website's `quantum/data/market.py` says Twelve Data daily bars "are UTC calendar days", but on its own store their closes match the New York 17:00 trading day built from its 1H bars (median gap $0.66 over 192 weekdays) and not UTC days ($4.71) (`mt5/tools/h2_mt5_check.py` 2). Behaviour is unchanged (the bars are what they are; the 1D trend score uses them as stored); only the comment is wrong, and any code that rebuilds 1D from 1H must use the NY day. For the website project; nothing changed there from this thread. The MT5 copy builds 1D on the NY trading day. |
| F-A96 | P1 | `PARITY` | *(operator, 2026-11-30: "We have updated our site. Do we need to update the pine files?")* The website changed its engine twice since v102 and listed the differences from the Pine as docs/PLATFORM.md D-14 .. D-17 (Amendment F 2026-11-15, Amendment G 2026-11-30, restart at web.9 08:23:29 UTC). The Pine still (a) left the first bar of each new day out of the week's high / low (D-14 = F-A88), (b) blocked signals on the calibrated-P and negative-EV vetoes and put the EV into trade quality (D-15), (c) scored the 10-year momentum with the wrong sign under Invert Yield Logic (D-17, inert with the default TVC:US10Y); its typed forward records were the web.8 live records of 2026-11-14 (`brief_trace` 7 / `v86_check` 7 failed). — **Fixed v109** (operator chose "All three"): the three rule fixes in every copy, the records retyped from the archived Amendment F key (the website's current key is empty). D-16 (the website's ZN=F source) is not followed: TradingView has TVC:US10Y. `v109_check.py`, `decision_check`, `formula_trace`, `level_check`. |
| F-A97 | P2 | `PARITY` | *(operator, 2026-12-06: "We have updated these sites. Do we need to update our pine files?")* The website restarted at web.10 (Amendment H, 2026-12-02: daily bars on the New York session = what the Pine reads, D-18, nothing to change) and web.11 (Amendment I, 2026-12-03: macro values count only while current, D-19; the operator's broker costs, D-20). The typed records were the archived F-key records (`brief_trace` 7 / `v86_check` 7 failed); the Pine cost defaults were $0.30 / $7. — **v110** (operator chose "Records + costs now, macro rule next"): records retyped from web.11 (current; neither key losing); spread $0.37 / commission $6 per lot in every copy, the strategy() constant re-derived 0.385 -> 0.415 in all four arms (`inputs_check` 3 APPROVED). **Open:** D-19 (= our F-A91 macro stale guard), a separate build so its run-time cost is measured on its own. **v111 (2026-12-13):** no website engine change since v110 (research, alerts and display only; key still web.11), but its 5m H4 record turned LOSING (N 285, t -3.89); the typed records were a week old and the checkers read them as of their own time, so nothing failed. Records retyped as of 2026-12-13 11:42 UTC. **v112 (2026-12-13): D-19 followed** (F-A91 fixed); all of web.11's D-rows are now followed or recorded as needing no change. |
| F-A58 | P3 | `WIRING` | *(re-audit of v57, operator: "no compromise on quality, every feature wired")* the v57 move of the cross-check line left the Master computing seven values it no longer showed (volume climax, its relative-volume block and inputs; value-area width / position; the V2 census counter and its ring buffer; the 2s10s spread and the US 2Y feed; the GC volume-expansion flag and its input), all read only by the companions' own engine copies; the `showClimax` tooltip still said the climax was on the Master's cross-check line; the Brief's schema text used the twin's wording, not the Master's — v58 removed them from the Master; **REVERSED v59 on operator instruction** ("we will not remove anything ... wire it up"): every value restored from v56 and WIRED to the Master's display (cross-check line back on the desktop cell; the six analog outputs and nine stats-engine slots, never shown in the Master even in v56, added to the SIGNAL cell); token room from identical-output helpers proven by `refactor_check.py` (51,000+ executed cases); the v58 text continues: (each is computed and displayed by the Brief's engine); schema text = the Master's v56 wording; `moved_check.py` freezes the 23 moved definitions against the v56 Master and requires each to be displayed (mutation-tested: 3 of 3 caught); `deadcode.py` now fails if the Master computes a value only a companion reads, beyond the 7 documented (mutation-tested) |
| F-A57 | **P0** | `BUG` | *(compiler-reported, operator's chart 2026-10-14)* v54 `Brief.pine` did not compile: `f_brC()` declared a 6th `sz` parameter that none of its 10 calls passed (CE10165 "No value assigned to the sz parameter"), introduced in v52 when the helper moved to global scope; plus one warning, local `tp1` shadowing the engine's `tp1`. No checker counted call arguments — **FIXED v55** (size from the global `brSz`; local renamed `t1`); `pinelimits.py` gains **G11** (user-function call arity) and **G12** (local shadows an earlier global), calibrated on the v54 file: exactly the compiler's 10 errors and 1 warning, 0 on all nine v55 files |
| F-A56 | P3 | `PRES` | *(re-audit, v54)* the Brief runs the Treatment twin's engine, which refreshes its analog statistics every 2-12 confirmed bars (15M: 4) while the Master also refreshes on the last bar, and whose risk kernel tracks signals on every bar while the Master's tracks only its last 120 (`recentBars`). L/S/R (30% analog blend), the DECISION and RISK LOCK can therefore differ from the Master's for a few bars. The DECISION, gate, veto and reach lines themselves are identical (22 lines, `diag_parity.py`) — **DISCLOSED v54** on the Brief panel ("the Master rules"); not changed, because refreshing the strategy twins on the last bar would make their live run differ from their backtest (F-A46 class) |
| F-A55 | P2 | `BUG` | *(re-audit, v54)* the Brief's DO NOW and playbook read the raw entry signal (`shouldBuy` / `shouldSell`), not the DECISION: on a bar the Master vetoes (NO TRADE: TQ floor, negative EV, calibration veto; or RISK LOCK) the Brief said "BUY signal: use the Master's MT5 plan" and hid the playbook. Its comment also claimed the twin does not compute RISK LOCK or the TQ floor; it does, with lines identical to the Master's. And with all 7 gates passing but the DECISION vetoed it printed an empty "engine waits for:" — **FIXED v54** (DO NOW = the site's doNow rule on `_confDirLabel`, executed against the site's line in Node, 24 states; the blocked reason is named; `diag_parity.py` now pins the 22 DECISION / gate / veto / reach lines Master == twin) |
| F-A54 | P2 | `BUG` | *(operator: "indicators with arrows: green if they support gold up, red if down")* (a) the Master's macro impact arrows `_arrowStr(valid, up, mag)` printed ▼ / ▼▼ whenever the gold-bullish condition was false, so a FLAT DXY, 10Y, EUR, XAG or TIPS read as gold-BEARISH (executed on v52: flat DXY, strong correlation -> ▼▼); (b) three Master cells coloured their arrows by something other than direction: the MTF / session line by session (green in London/NY even with ▼ arrows), macro line 2 by correlation health, the C/S/I bias breakdown always grey — **FIXED v53** (`dn` argument, flat = ≈; text colour = direction, session and correlation health kept as the tint; C/S/I take the BIAS colour). A table cell has one colour, so cells holding several arrows show the net direction; the Brief's new GOLD ARROWS grid gives every indicator its own cell (`brief_trace.py` §6: grid == Master arrows, colour == direction for gold) |
| F-A53 | P3 | `PRES` | *(operator: "macro was bull, now bearish -- why?")* the Master MACRO cell printed `BULL+` / `BEAR+` for the WEAKER readings (score 15..39 / -39..-15), which reads as stronger than BULL / BEAR, and showed no score — **FIXED v50** (`bull-ish` / `bear-ish` + the -100..+100 score). The verdict itself changes as DXY, yields, TIPS, EURUSD, silver and SPX move; it is a live reading |
| F-A52 | **P2** | `BUG` | *(MT5 execution review, operator)* Master Risk cell: (a) the regime size haircut `regSizeMult` (0.5 abnormal / 0.75 high-vol) was applied to the displayed Risk % but NOT to the $ risk and lots computed earlier, so in those regimes the lots shown were up to 2x the size the % said; (b) the 'below broker minimum' sentinel -1 printed as "-1.00L" in that cell; (c) the % was truncated to an integer (0.9% read 0%) and 0 lots read ".00L" — **FIXED v46** (haircut applied before $ and lots; '<min' decoded; 0.0# / 0.00 formats). Sizing lines executed on 3000 cases: lots = floor(risk$/(SL distance x 100 oz) to 0.01), never above the intended risk |
| F-A51 | P3 | `STAT` | *(4H run, 2026-10-11)* timeframe-dependent HTF gates: on charts at or above 4H only the 1D layer can vote, so the Control arm's `htfBullScoreGate` / `htfBearScoreGate` (>= 2 aligned layers) can never be true (Control made 0 trades on 4H, Jan 2023 - Oct 2026), and the Treatment's `not htfBearScoreGate` filter never removes anything (Diagnostics funnel: trend 4172 > +HTF 4172). Same class as F-A40 — **RECORDED, not changed** (display-only arms under A7; the registered timeframe was 15M, where 3-4 layers vote) |
| F-A50 | P3 | `PRES` | *(operator: "why is our win ratio too low")* TradingView's 'Profitable trades' counts each partial exit as a trade and the post-TP1 break-even remainder as a small loss, and no screen showed the win rate the payoff actually requires — **FIXED v45** (scorecard row 'Win rate vs break-even': per-position WR, avg win / avg loss and BE = avgL/(avgW+avgL), all four arms; verified by `expectancy_check.py`) |
| F-A49 | P3 | `PRES` | *(expectancy review against 'Trading is Math', ch. 1)* (a) the panel WR picked its direction from the bias composite (`bearBiasScore > bullBiasScore`) while the plan, TQ and BIAS use the final scores (v43); (b) the panel `PF` is gross wins / gross losses over RESOLVED analogs only, while the book's profit factor counts every trade and the engine's EV correctly includes timeouts — **FIXED v44** (WR side by the final scores in the Master, twins and Diagnostics CI row; label `PFres`). The EV line, the scorecard (mean = expectancy, SD, PF, t-interval, verdict) and the t quantile are verified by `expectancy_check.py` |
| F-A48 | P3 | `PRES` | *(operator's 5M chart, 2026-10-09)* the trade plan was built before the final scores and, on WAIT bars, took its side from the structure composite (`bullBiasScore` vs `bearBiasScore`), while BIAS, the WAIT reason and the trade-quality grade's context read the final scores: the panel showed a LONG plan, LONG TQ and LONG EV under BIAS BEAR-ISH with S 55% > L 31%. On BUY/SELL bars the plan already followed the signal — **FIXED v43** (plan built after the final scores in the Master and all three twins; WAIT-bar side = `bullScore >= bearScore`, the rule BIAS uses; it also stops the plan reading the previous bar's race probabilities, which `sequence.py` had listed) |
| F-A47 | P2 | `STAT` | *(raised by the website session, default-branch PREREG Amendment 6 item 4; confirmed here)* in every strategy arm the exits were placed only under `strategy.position_size != 0`; with `process_orders_on_close` the position appears after the entry bar, so the first bar after every entry had no stop and no targets in the backtest — **FIXED v42** (exits also placed on the entry bar, all four arms identically). TradingView arms are display only since A7, so no record is affected |
| F-A46 | **P1** | `STAT` | *(v40 chart review, compile warning at the VP block)* the engine volume profile (POC/VAH/VAL) was rebuilt only under `barstate.islast`, in the Master and the Treatment/Control/Challenger arms. Those levels are SL/TP candidates and feed the plan EV, which can veto entries: history planned without them, live with them, so a trade fired live could change or vanish from the recomputed record after a reload. Known since F-A07 and deferred on runtime grounds — **FIXED v41** (rebuilt on every confirmed bar, same 5-bar cadence); holdout restarted 2026-10-07 for those arms (PREREG A6); H2 unaffected (own VP every bar) |
| F-A45 | P3 | `STAT` | *(v38 chart: Diagnostics "W-22/-22/-26/-26/-17")* the per-feature numbers were labelled weights but are directional accuracy minus 50%, computed over ALL analogs including timeouts (c / t), so with ~75% timeouts every feature read ~25 points below the coin-flip line. Display only (read by nothing else) — **FIXED v40** (c / (c + w) over resolved analogs, na below 10; relabelled "edge S/H/L/M/C") |
| F-A44 | P3 | `PRES` | *(v38 chart: Diagnostics "Analog evidence" read PDH1st 100 / PDL 0%)* the three strategy twins (hence Diagnostics) never had the Master's `else if fh_ == 2` PDL-first branch, so PDH-first was always 100%. Display only (`p2`/`pT` feed nothing else). v37 moved this readout from the Master to Diagnostics on the claim "same engine, same numbers", which was **wrong for this value** — **FIXED v39** (branch restored in all twins; `diag_parity.py` now also compares the stats engine Master vs Treatment) |
| F-A42 | **P0** | `BUG` | *(compiler-reported, operator's chart 2026-10-05)* all four strategy arms: `input.time(timestamp("UTC", ...))` — CE10123, `timestamp()` with a timezone yields a simple int where input.time needs a const. Present since the v34 scorecards; no checker covered it. The arms never compiled at the holdout start, so no forward trade was recorded — **FIXED v38** (const literal; `pinelimits.py` G9) |
| F-A41 | **P1** | `STAT` | *(Diagnostics math probe, operator's chart)* every higher-timeframe `request.security` of `close[1]` (1H/4H/1D trend layers, macro feeds, VIX, COT, OI, daily closes, monthly H/L, H2 trend) used `lookahead_off`: two HTF bars back in history, one bar back live — measured 6,027 of 6,091 daily values two days old. Backtest/record and live alerts saw different data. Changes signals — **FIXED v38** (`lookahead_on` with the offset: last completed HTF bar both ways; `pinelimits.py` G10); holdout restarted 2026-10-06 (PREREG A5) |
| F-A43 | P3 | `PRES` | EdgeCases' Master line citations stale again (e.g. `regimeComposite` cited L1901, then L1863); comments only, assertions unaffected — **CLOSED v54**: line numbers replaced by 27 code anchors M`...`, each matching exactly one Master line, enforced by `audit/tools/edgecase_cites.py` so they cannot drift silently again |
| F-A40 | P2 | `STAT` | *(5M/15M review)* MTF confluence (feeds trade quality) and MTF confidence divided by a fixed 10 / 5 although layers at or below the chart timeframe can never vote: max 9/10 on 5M, 8/10 on 15M, 7/10 on 1H, so the same market scored differently per chart — **FIXED v34** (normalised by available votes; identical where all layers vote) |
| F-A38 | **P1** | `STAT` | *(formula_trace, executed Pine text)* Platt/WLS calibration is not a constrained least-squares fit: K <= 0 is rejected and the previous fit kept (stale); K is floored at 0.02 (on the operator's 15M bins the data gives 0.0029, z = 0.36: P at score 70 shown 31.8% vs 24.9%); the intercept uses the unclamped slope; intercept clamp +-1 binds at base rates < 27% (1H -1.38 -> -1.0). Feeds the calibration gate — **FIXED v33** (constrained LS; operator-approved, holdout restarted) |
| F-A39 | P2 | `NUM` | *(formula_trace)* inverse Cornish-Fisher applied outside the monotone (Maillard) domain, where no inverse exists: the 6-step Newton diverges (to 3e43 in a test). Saturates `mrComposite` (±100) -> evidence scores, regime feature, analog distance. Frequency on gold measured by the Diagnostics probe — **FIXED v33** (transform only inside the domain) |
| F-A37 | P3 | `PRES` | *(first executed harness result)* EdgeCases I7 asserted IEEE semantics ("`== 0` lets 1e-12 through"); Pine returned false — its float `==` is tolerant. The premise was never executed — **CORRECTED v29**; chart run of v29: I7 and I9 PASS (`1e-12 == 0.0` is true), I10 `1e-12 > 0.0` FALSE. **Resolved on the chart (v30, 2026-09-27): ALL PASS 99.** `1e-12 * 1e12` = 1, so the literal keeps its value and Pine's `==` AND `>` are tolerance-based. `safeDiv`'s `abs(b) > 1e-10` needs no change — **CLOSED** |
| F-A36 | **P1** | `STAT` | *(operator report)* DECISION "mostly WAIT" while price moved $30–50: the entry chain passes 1.5% of bars (152 / 10,269 on 1H); the trigger stage alone removes 86% of eligible bars — **MEASURED v27** (missed-move audit), **not tuned** (§9) |
| F-A35 | P2 | `PRES` | *(sequence audit)* `biasLabel` and the WAIT reason were computed from the evidence-stage scores but shown beside the final scores (label could contradict the numbers; alert text too) — **FIXED v26** |
| F-A34 | **P1** | `STAT` | *(first chart data)* raw score buckets predict 21→54% but observe 18–24%: no resolution on this history; Treatment PF 0.989 over 90 trades — **OPEN, not fixable by code** (needs a frozen holdout, §9) |
| F-A26 | P3 | `NUM` | t-quantile Fisher expansion evaluated one term at an already-corrected z (numerically ~1e-5) — **FIXED v16** |
| F-A13 | **CRITICAL** | `BUG` | *(compiler-reported)* `Undeclared identifier "OUTCOME_N"` — the Master and both twins never compiled — **FIXED** |
| F-A12 | **HIGH** | `BUG` | *(new)* Entry comment promised `P<pct>` per trade for the calibration test but never emitted it — **FIXED before the baseline run** |
| F-A11 | **HIGH** | `PRES` | *(new, from a mobile screenshot)* "Mobile Layout" changed only the font size — the 9-column desktop table was still rendered on phones — **FIXED** (real column reduction) |
| F-A10 | **HIGH** | `STAT` | The D-001 timeout-cost fix did not bite, **and the existing cost subtraction was in the wrong units** — **FIXED in v7** (R-unit conversion + timeout term) |
| F-A09 | MEDIUM | `PRES` | *(new)* EdgeCases' Master line citations stale (§4.5) — **FIXED** (re-derived) |

**Verified clean:** 95/95 inputs consumed (zero orphans); treatment-arm entry gates byte-identical to the Master; `EdgeCases` and `Visuals` carry zero unread symbols; plan direction cannot contradict signal direction; three flagged symbols confirmed *intentionally* dormant.

---

## F-A01 — Volume profile is inert in both backtest arms `CRITICAL` `BUG`

**Where.** `Master.pine` L1904–1956 vs `Strategy.pine` L1857–1861 and `Strategy_OLDGATES.pine` (identical).

**Evidence.**

| | Master | Strategy | OLDGATES |
|---|---:|---:|---:|
| `vpBuckets` / `bucketSize` references | 12 | **0** | **0** |
| `vpocPrice :=` assignments | 1 (L1935) | **0** | **0** |
| `vahPrice` / `valPrice` assignments | 2 (L1952–1953) | **0** | **0** |

In the Master the profile is built (L1918–1935: bucket clear, price seeding, volume accumulation, POC selection) and the value area is walked out at L1939–1953. In **both** strategy arms `vpocPrice`, `vahPrice`, `valPrice` are declared `var float … = na` and **never assigned** — the entire computation block is absent.

Both arms nevertheless still *consume* them:
- `Strategy.pine` L2485 — `_slC`, the **stop-loss** candidate array, includes `valPrice` (long) / `vahPrice` (short).
- `Strategy.pine` L2530 — `_tpLvls`, the **take-profit** candidate array, includes `vpocPrice` and `vahPrice`/`valPrice`.

**Why it is silent.** The consumer loop guards with `if not na(_lv)` (`Master.pine` L2623). A permanently-`na` candidate is skipped without warning. Nothing errors; the arrays just quietly shrink.

**Failure scenario.** On any bar where the live Master would place a stop at the value-area low, the backtest cannot: `"VAL"` is unreachable as a `tpSLBasis`, and `"VPOC"`/`"VAH"` are unreachable as TP bases. The Master chooses a stop from 7 candidates and a target from 10; both arms choose from 6 and 8. Stops and targets therefore land at systematically different prices, which changes every R-multiple, every win/loss classification, and every resulting PF and win-rate figure.

**Consequence for the A/B.** Both arms are affected **identically**, so the *comparison between arms* remains internally consistent and still isolates the gate change. But neither arm reproduces the Master's trade plan, so the **absolute** PF and win-rate numbers from either arm do not describe the live file's behaviour. Read the A/B as a relative gate experiment only.

---

## F-A02 — The calibration engine is display-only `CRITICAL` `STAT`

**The chain, traced end to end in `Master.pine`:**

```
calibration bins (c0..c4)        L3754, L3757
  -> WLS Platt fit               L4035-4037   (_pfVr > 1e-6 guard, slope from weighted least squares)
  -> clamped + stored            L4039-4040   (gCalFit[0] slope, gCalFit[1] intercept)
  -> read back                   L4383-4385   (_pfK2, _pfB2)   <-- the ONLY reads of gCalFit
  -> sigmoid                     L4386        (_calP)
  -> clamped [0.05, 0.95]        L4387
  -> _calibratedProb             L4394, L4402 (regime adjustment)
  -> calProbStr                  L4403        ("mP=NN%")
  -> table cell                  L5308        <-- TERMINAL
```

`_calibratedProb` has no consumer other than `calProbStr`; `calProbStr` has no consumer other than the dashboard cell at L5308. Verified by exhaustive occurrence search: `gCalFit` appears at 5 lines total, `_calibratedProb` at 7, `calProbStr` at 4.

**What actually gates a trade.** `Master.pine` L4554:

```pine
bool tqVeto = (effTqMinCot > 0 and tradeQuality < effTqMinCot)
              or (not na(planExpectancy) and planExpectancy < 0.0)
```

Neither term is calibrated:

- **`tradeQuality`** (L4472) is `_tqSum / _tqW` — a weighted average of hand-set heuristic components: zone 0.10, macro 0.15, session 0.08–0.12, regime 0.09, history 0–0.10, timing 0.05, forecast 0.10 (L4432–4471). The weights are literal constants, not fitted.
- **`planExpectancy`** (L2747) is `pTP1/100 - pSLhit/100` — the difference of two **marginal excursion frequencies** over the same population, per `AUDIT_PROMPT.md` §4.1. It is not an expected value.

**Failure scenario.** The Platt fit could be perfectly calibrated, badly calibrated, or rejected outright (negative slope, L4038's `if _pfK > 0`), and **not one trade would change**. The Brier decomposition (L4041–4045), the credible intervals (L2790–2795), the calibration grade — all are observability. The system's actual selectivity is an uncalibrated heuristic average plus a sign test on a quantity that is not an expectancy.

**Direct answer to "are the engines calibrated".** The calibration machinery is real and, so far as this audit can tell without executing it, correctly constructed. It is **not connected to the decision**. Wiring it would change trading behaviour and is a decision for the operator, not an audit action — see *Recommendations*.

---

## F-A03 — The Decision Log explains against the wrong gate set `HIGH` `BUG`

**The engine's actual gate** — `Master.pine` L2544:

```pine
bool buyPreFilters = bullTrend and not htfBearScoreGate and recentBars
                     and sessionQuality >= 30 and not inNewsWindow and not _ddBreach
```

**What the Decision Log reports** — `Master.pine` L2568–2578, scored out of **7**:

`bullTrend`, `htfBullScoreGate`, `macroBull`, `regimeConfHigh`, `bullRsiDiv`, `recentBars`, `sessionQuality >= 30`

Three of those (`macroBull`, `regimeConfHigh`, `bullRsiDiv`) are **not in the gate at all**. A fourth is inverted: the log tests `htfBullScoreGate`, the gate tests `not htfBearScoreGate` — different conditions, not complements (`htfAlignmentLong >= 2` vs `htfAlignmentShort >= 2`, L702–703; both can be false simultaneously).

That 7-filter set is exactly the **control arm's** pre-filter (`Strategy_OLDGATES.pine` L2426). The Master's explainability surface is wired to the pre-Q5.5 gate configuration.

**Reaches the screen:** `_buyLog` (L2578) → `decisionLog` (L2592) → dashboard cell (L5334).

**Failure scenario.** The engine declines to trade because `htfBearScoreGate` is true. The log shows `▲6/7 [✗Macro]`, blaming a filter that has no bearing on the decision, while never mentioning the condition that actually blocked it. Operator diagnosis is misdirected on every such bar — and this is the surface built specifically to answer "why no trade".

---

## F-A04 — OB/FVG volume-quality computed, consumed by nothing `HIGH` `BUG`

`obBullVolPct` (L1663, assigned L1698/L1726), `obBearVolPct` (L1664, assigned L1686/L1712), `fvgVolPctAtDetect` (L1625, assigned L1644) each have **zero reads**.

**Why there is no consumer.** `Master.pine` contains **0 `label.new` calls** (exhaustive count). The zone labels these values were computed for were removed with the drawing layer under Q5.4-CORE (L13–18).

**The comment is wrong.** L246 still asserts `obBull/BearVolPct→OB labels; fvgVolPctAtDetect→FVG label`. Two lines above, L243–244 correctly records that a *different* set of transfer vars was removed because "their dashboard consumers no longer existed; this comment claimed otherwise." The same correction was never applied to L246.

**The replacement does not carry the data.** `Visuals.pine` now draws these labels — L370 (`"FVG"`), L411 (`"OB▲"`), L417 (`"OB▼"`) — as plain text with no volume term, and `Visuals` has no access to the Master's `volPercentile` (L1616). So the volume-quality read on a zone exists in **neither** file's output while still costing computation every bar in the Master.

---

## F-A05 — The weighted evidence composite does not gate entry `MEDIUM` `STAT`

`bullScore` (`Master.pine` L2431–2458, then re-normalised L4345–4350) is where the evidence engines converge — L2406:

```pine
rawBullScore = evTrendBull*wTrend + evStructBull*wStruct + evFlowBull*wFlow
             + evMacroBull*wMacro + evLiqBull*wLiq + ...
```

That includes the **liquidity** engine (`evLiqBull`, L2367, fed by the PDH/PDL/PWH/PWL/PMH/EQH pool scorer at L2135–2176).

`bullScore` does **not** appear in `shouldBuy`/`shouldSell` (L2544–2549) or in `tqVeto` (L4554). Its consumers are: `biasLabel` (display), `hPred` (calibration record, L2958/L4363), the forecast blend (L4273–4350), `_calibratedProb` (→ display, F-A02), auction state (L4510), `_bullPct` (display), and `_bullSide` (L2564).

The entry decision is a conjunction of boolean state flags only — `bullTrend` (EMA/ADX/volume score ≥ threshold, L1369–1390), `htfBearScoreGate` (HTF alignment count, L703), session, news, drawdown, and a structure/displacement event.

**Judgement, not defect.** This is defensible design: score gates opportunity-starve, which L2556–2561 says was the explicit reason for the Q5.8 change. But it means liquidity and macro evidence influence *direction and presentation*, not *whether to enter*. Anyone reasoning about "the liquidity engine gating trades" is reasoning about a path that does not exist.

**Verified non-issue:** `_bullSide` (L2564) sits inside `if not shouldBuy and not shouldSell`, so it is diagnostic-only. The plan's direction **cannot** contradict the signal's direction.

---

## F-A06 — Stale complement citation `LOW` `PRES`

`Master.pine` L4723 states `oBosFail` and `oBosCont` "sum to 100 by construction **at L3545**". L3543–3548 is the analog-skip guard for missing lookbacks — unrelated code. The actual construction is **L4096** (`_cBosFail := 100 - _cBosCont`). The claim itself is true; the pointer is wrong. Same failure class as `AUDIT_PROMPT.md` §4.5.

---

## F-A07 — Volume profile is last-bar-only `HIGH` `STAT` *(new; FIXED in v3, option 3)*

**Where.** `Master.pine` v2 L1911 (v1 L1914):

```pine
if barstate.islast and barstate.isconfirmed and not perfMode
```

**What it means.** `vpocPrice`, `vahPrice` and `valPrice` are assigned **only inside this
guard**, and `barstate.islast` is true only on the chart's final bar. On every historical
bar they are `na`. They are nonetheless consumed on every bar by `_slC` (stop candidates)
and `_tpLvls` (target candidates), whose loops skip `na` silently.

**Failure scenario.** On the live bar the plan may select a stop at the value-area low or
a target at the VPOC — `tpSLBasis` reads `"VAL"`, a TP basis reads `"VPOC"`. No historical
bar could ever have produced those bases, because the values did not exist then. **The
live trade plan is therefore drawn from a candidate set that no backtest bar used**, which
is precisely the property a backtest exists to rule out. It is a live-vs-history asymmetry
*inside the Master* — not, as F-A01 originally claimed, a Master-vs-arms asymmetry.

**Why it was not fixed.** The obvious change — drop `barstate.islast`, keep the existing
`vpRefresh % 5` throttle — makes a 100-iteration inner loop run every fifth confirmed bar
across all history. On a 5,461-line script with **no measured compile or runtime baseline**
(`AUDIT_PROMPT.md` §8.1) that is a blind performance change, and `perfMode`/`barstate.islast`
exist specifically to avoid timeouts. Making it would be guessing.

**Options, for the operator to choose:**

1. **Measure first, then unguard.** Establish the runtime baseline (§8.1), then change the
   guard to `barstate.isconfirmed and not perfMode` and re-measure. Highest fidelity,
   needs the baseline that does not yet exist.
2. **Exclude VP from the plan.** Drop `vpocPrice`/`vahPrice`/`valPrice` from `_slC` and
   `_tpLvls`. Live then matches history exactly, at the cost of the feature.
3. **Mark it.** Keep as-is but suffix the basis string (e.g. `"VAL*"`) when the level came
   from a last-bar-only source, so the plan is honest about it.

**RESOLVED in v3 by option 3.** Every plan basis whose level can only exist at the live
edge now carries a trailing `°`: `VAL°`/`VAH°` in the stop-candidate names and
`POC°`/`VAH°`/`VAL°` in the target-candidate names, applied identically in all three
files. Marker placement was verified **positionally**, not by string match: in each of
the four branches (SL long/short, TP long/short) every `°` name maps to a VP-sourced
candidate and every VP-sourced candidate has a `°` name.

The marker is a literal inside the existing name arrays, so it costs **zero runtime
tokens** — which matters on a file near the compile ceiling. It is distinct from `*`
(a stop clamped into the R-unit band); both can appear, e.g. `VAL°*`.

Verified safe: the basis strings are display-only — no equality or substring test is
performed against them anywhere in any of the three files, so lengthening the literals
cannot change behaviour.

**This marks the asymmetry; it does not remove it.** The live plan can still select a
level no historical bar could produce — it now says so. Option 1 (measure, then unguard)
remains the correct structural fix if you ever get a runtime baseline.

---

## F-A08 — Visuals drew order blocks the engine would never recognise `HIGH` `BUG` *(FIXED in v5)*

**Where.** `Visuals.pine` OB block vs `Master.pine` L1524–1527, L1686–1700.

| | Master | Visuals (before) |
|---|---|---|
| Threshold | `adaptiveATR × dispMult`, **dispMult default 2.5** | `atr14 × obDispATR`, **default 1.0** |
| Hysteresis | 2.5× enter / 1.5× hold, latched | none |
| Trigger | `dispOnsetUp` — the **onset edge** | `dispUp` — true every bar of the run |
| Extra filter | none | `close[1] < open[1]` |
| ATR source | `adaptiveATR` | `ta.atr(14)` |

The block's own comment claimed *"Master logic mirrored"*. It was not mirrored.

**Failure scenario.** At default settings `showAdaptiveATR` is OFF and `atrLen` is 14, so
`adaptiveATR` collapses to `ta.atr(14)` and the ATR sources agree — meaning the entire gap
was the **2.5× multiplier**. Any candle with a body between 1.0 and 2.5 ATR (plus the
shared direction/body%/volume terms) was drawn as an order block on the chart while the
Master's engine did not register displacement at all. Because `dispUp` is not edge-gated,
a sustained displacement also pushed a **fresh box every bar** of the run.

**Fixed** by porting the Master's displacement engine verbatim — adaptive-ATR regime blend,
the five displacement terms, the hysteresis latch, and the `dispOnsetUp`/`dispOnsetDown`
edge the Master's OB detector actually triggers on. `obDispATR` default moved 1.0 → 2.5 to
match `dispMult`, and the local `close[1] < open[1]` filter removed (the Master takes the
previous bar regardless of its direction).

**Residual, documented in the file:** the Master keeps ONE active OB per side with a
mitigation lifecycle and a reversal-OB path; Visuals keeps the last N boxes and has
neither. **Detection now matches; retention does not.**

---

## F-A09 — EdgeCases' Master citations were stale `MEDIUM` `PRES` *(FIXED in v5)*

This is §4.5 of `AUDIT_PROMPT.md`, and it was the one finding never actioned. All ten
citations have been mechanically re-derived against the current Master and a provenance
banner added stating they must be re-derived whenever the Master changes.

The harness is now re-anchored: a reader can follow any `chk()` back to live Master code.

---

## F-A10 — timeout cost discarded, and cost subtracted in the wrong units `HIGH` `STAT` *(FIXED in v7)*

Found by the expression-drift pass that §4.5 asks for — checking that EdgeCases'
transcribed expressions still match the Master, not merely that the line numbers do.

**The Master's claim.** The D-001 note states: *"a timed-out trade is still ENTERED and
EXITED and still pays spread + commission, but oc == 0 was charged nothing… **Cost now
applies to all three outcome codes.**"*

**What the code does.** `frAdj = fr - _costATR` does run for every analog. But for
`oc == 0` the result is then **discarded**:

- `absFrAdj` is read only inside the `if oc == 1` / `else if oc == -1` branches.
- `_pnlPct` is `0.0` on the timeout branch.
- `wt` and `mt` **do** count timeouts (there is an explicit `else if oc == 0` branch
  incrementing both).

So `_cEvVal = wr*avgW − lr*avgL`, with timeouts in the **denominator** contributing
**zero to the numerator** — instead of the round trip they actually paid.

**Failure scenario.** In chop, compression or low-ADX regimes — exactly where timeouts
cluster and where a negative-expectancy read should bind hardest — analog EV is
optimistic by the full transaction cost of every timed-out analog. The displayed EV is
biased upward precisely where it most needs to be pessimistic. **This is the original
D-001 defect, still live**, with a comment asserting it was fixed.

**Severity is bounded by wiring, not by correctness.** `oEvVal`/`oEvLabel` are
**display-only** — consumed once for the dashboard EV cell. The gating expectancy is
`planExpectancy`, a different quantity (§4.1). Nothing is gated on this.

### A second, larger defect found while fixing this

Implementing the R-unit conversion surfaced that **the existing cost subtraction was
already mis-united**. `fr = array.get(hRet, i)`, and Q7.0 redefined `hRet` as **realised
R**. But `_costATR` divided cost by `adaptiveATR`, giving **ATR units**. So
`frAdj = fr - _costATR` subtracted an ATR-unit quantity from an R-unit one — wrong
whenever the SL multiple is not 1.0, and `regSLMult` defaults to **1.5**. Every
cost-adjusted win and loss was mis-scaled by that factor, not only the timeouts.

### Fixed in v7, in four parts

1. **Units.** Cost is now divided by the analog's own R unit — the risk distance in points
   it was normalised by — putting `_costR` on the same scale as `fr`, `avgW` and `avgL`.
   That R unit (`_oR`) is local to the outcome-recording loop, so it is now persisted
   per analog in a new `hRUnit` history array and read at the expectancy site.
2. **The timeout is charged.** A new accumulator sums each timed-out analog's *signed*
   cost-adjusted realised R. Signed, not magnitude: a timeout can end either side of
   entry, and forcing a magnitude would fabricate a loss. `mr_`/`wr_` already carried the
   timeout rate, so only the sum was missing.
3. **The equity curve too.** `_pnlPct`'s timeout branch was `0.0`, reproducing the same
   defect in `_cumEq`/`_maxDD`. It now contributes like any other outcome. **This feeds
   `oMaxDD` → `_ddForBreaker`, so it can move the drawdown breaker when `useDDBreaker` is
   ON — it defaults OFF.**
4. **EV.** `_cEvVal = (wr × avgW) − (lr × avgL) + (tr × avgT)`. Added rather than
   subtracted because `avgT` carries its own sign, unlike `avgW`/`avgL` which are
   magnitudes with the sign written into the formula. The three terms now partition every
   analog, so EV is a true expected R per matched state.

Verified that `st` and `mr_` see the same population — same loop iteration, same nesting,
no intervening `continue` or `_isOos` guard — so `avgT = st / mr_` is sound.

**Expect analog EV to fall**, most in chop, compression and low-ADX regimes where timeouts
cluster. That is the correction working, not a regression.

---

## F-A11 — "Mobile Layout" was a font-size toggle, not a layout `HIGH` `PRES` *(FIXED)*

**Found from a mobile screenshot of the live dashboard**, then confirmed in code.

**What the screenshot showed.** Every cell overflowing into its neighbour, both edges
clipped off-screen: `4406.46` rendered as `406.46`, `CHoCH— MH4510/PDL4` running into
`V 4373.17` running into `(Y≈ R33 10Y`, and the DECISION column truncated mid-word.

**What the code did.**

- `_respCols := 9` and `_respRows := 4` were set **unconditionally** — mobile or not.
- All nine logical columns 0–8 were written regardless of mode.
- `_mobUI` (the only thing "Mobile Layout" drove) changed `_hdSize`/`_seSize` to `tiny`
  and moved the table's corner. **That is the entire mobile path.**

Nine columns do not fit a phone at any font size. The toggle made the text smaller and
the overlap worse.

**Second defect in the same block.** `dashMode` offers `"Auto"`, which resolves to
`"Desktop"` — Pine cannot detect viewport size, so `Auto` is a promise the platform cannot
keep, and it is the **default**. A phone user on defaults gets the desktop table.

**Fixed.**

- `_dashMobile` drops the four *context* columns (STRUCTURE, LIQUIDITY, PRICE, MACRO) and
  keeps the five that answer *what do I do*: MARKET, BIAS, SIGNAL, RISK, DECISION.
  Table is created with 5 columns; mobile widths sum to exactly 100, weighted toward
  SIGNAL / RISK / DECISION.
- `_dashPort` additionally drops the two dense sub-rows on portrait; landscape keeps them.
- A logical→physical column map guards `tc`/`tcb` in **one place**, so all ~30 call sites
  are unchanged. Returning −1 skips the cell.
- The `Auto` tooltip now states plainly that Pine cannot detect screen size.

**Bounds invariant, verified mechanically** — this is the class of bug that only appears at
runtime (`"Row 70 is out of table bounds"`, EdgeCases L250): logical columns written are
`{0..8}`; kept on mobile `{0,1,2,7,8}` → physical `{0,1,2,3,4}`, max **4**, against
`_respCols = 5` → valid `0..4`. Confirmed the only two `table.cell(tblA, …)` sites are the
guarded ones, so nothing can bypass the map.

**Master only.** The strategy arms define `tc`/`tcb` but never create `tblA` and never call
them — the dashboard was stripped from the backtest twins — so the A/B diff is untouched.

**Not addressed:** the price-axis label crowding also visible in the screenshot. Those are
chart labels from the Visuals tag registry, which already does collision avoidance; on a
narrow viewport there are simply too many. Existing knobs: raise `tagGapATR`, lower
`srCount`, lower `srMaxDistATR`, or turn off `showTags` groups. Changing those defaults
would alter every chart, so it is left as a user setting.

---

## F-A12 — the per-trade probability the export promised was never emitted `HIGH` `BUG` *(FIXED)*

Found while writing the data-collection runbook — i.e. by asking "what will actually be in
the file the operator sends back?"

**The promise.** `Strategy.pine` states that the entry comment exists because *"validate.py's
calibration test needs a `prob` and `tq` per trade, and those are internal engine values
absent from the standard export… Format `"TQ<n>|P<pct>"` parses trivially into the two
columns."* It also states, correctly, that this **must precede the baseline run**, because
`alert()` fires only forward in real time and can never backfill a backtest.

**What was emitted.** `TQ<n>|CG<n>|B<n>V<n>|D<n>` — trade quality, calibration grade, schema
build, feature version, bar-data status. **No probability field at all.**

**Failure scenario.** The operator runs a full backtest, exports the List of Trades, and
discovers the one field a calibration test requires is the one field missing. By the code's
own reasoning that costs a **second complete backtest**, since no alert can backfill it. The
defect hid behind a comment describing the *intended* format rather than the real one.

**Fixed** in both arms, and deliberately before any baseline run. `|P<pct>` is appended, and
it is the **directional** probability — `_calibratedProb` for longs, `1 − _calibratedProb`
for shorts — i.e. P(*this trade* wins) rather than P(bullish). A reliability curve needs the
former; using the latter would invert every short.

Emitted format is now `TQ<n>|CG<n>|B<n>V<n>|D<n>|P<pct>`, and the comment describes what the
code does. Applied identically to both arms, so the A/B diff is unchanged.

---

## F-A13 — `Undeclared identifier "OUTCOME_N"` — it never compiled `CRITICAL` `BUG` *(FIXED)*

**The first finding from an actual compiler.** Reported by the operator with the exact
error, from all three files.

```
Error at 2815:168   Undeclared identifier "OUTCOME_N"     (Master)
Error at 2712:168   Undeclared identifier "OUTCOME_N"     (both twins)
```

`f_tradePlan()`'s `planReason` string calls `str.tostring(OUTCOME_N)`, but `OUTCOME_N` was
declared **12 lines below the function**. Pine requires declaration before use.

**This was present in the originally audited v1 build** — `OUTCOME_N` used at v1 L2767,
declared at v1 L2779. So **§8.1 is closed as a fact: the Master had never compiled.** Every
"still not compiled" caveat in this audit was pointing at something real.

**The previous fix attempt was incomplete, and said so.** A note at the old site records
hitting this same error before: *"Q7.3 FIX: this block reads OUTCOME_N, so it must sit BELOW
that declaration. Moving it above f_tradePlan in Q7.1 also moved it above OUTCOME_N →
Undeclared identifier."* That moved a **different** block below the declaration — fixing
that reader and leaving `f_tradePlan` broken, because the function sits above either way.

**Fixed** by moving the `tfSec` / `HIST_MAX` / `OUTCOME_N` block **above** `f_tradePlan`
instead. `chartTFSeconds` is declared at L686, far earlier, so nothing the block needs is
out of reach, and declaring earlier cannot break a later reader. Verified: one declaration
each (no duplicates), `OUTCOME_N` L2658 < `f_tradePlan` L2660 < first use L2834, and the
A/B diff is unchanged.

### My checker missed it — that gap is now closed

`undeclared.py` asked only whether a name was bound **anywhere** in the file. `OUTCOME_N`
is, so it passed. The rule Pine actually enforces is **declaration before use**: a use
inside a function may reach that function's params/locals, or a global declared before the
**function definition line**.

`audit/tools/order.py` implements that rule. Run against the broken build it reported
**exactly the compiler's three lines** — Master L2815, twins L2712 — and nothing else, so
this class is clean across all five files.

That is the second checker gap this session, and the third time a static pass gave false
confidence. Worth stating plainly: these tools narrow the search, they do not replace the
compiler.

---

## F-A15 — calibration map applied to the wrong variable `P0` `BUG`+`STAT` *(FIXED v12)*

**Found from a live 15M screenshot**, then confirmed arithmetically.

`hPred` stores **`bullScore`** at both write sites, so the Platt fit is a map
**`bullScore → P(bull resolution)`**. The bear branch fed **`bearScore`** into that same
fitted map and took the complement.

**A map fitted on one variable, evaluated on another.** Nothing establishes symmetry between
the two scores, and the three-way normalisation (`bull + bear + range ≈ 100`) means they are
not on a comparable scale — a *dominant* score sits routinely in the 40s, i.e. **below** the
sigmoid's 50 centre, so the dominant direction mapped to a **low** probability.

**Observed symptom.** Live 15M: `L 31 / S 42 / R 26` — bear dominant, `BIAS BEAR-ISH`, plan
`SHORT` — and the panel printed **`mP=73%`**, which reads bullish. The dashboard contradicted
its own bias and its own trade plan on the same row.

**Why it was not cosmetic.** Since the F-A02 wiring, `_calibratedProb` **gates entries**:

| | short directional prob | gate @ 0.50 |
|---|---:|---|
| v10 — `1 − sigmoid(bearScore=42)` → 0.69 | **0.31** | **VETO** |
| v12 — `1 − sigmoid(bullScore=31)` → 0.13 | **0.87** | **PASS** |

Same bar, same data, opposite decision.

**Fix.** Evaluate the map on `bullScore` always — `_calP` already *is*
`clamp(sigmoid(bullScore))`. Direction is applied at the gate, which already reads
`_calibratedProb` for longs and `1 − _calibratedProb` for shorts. The range-dominant branch is
kept (0.5 = no directional opinion; it misuses no map). `_pBear` removed — **0 executable
occurrences** in any file.

**Expected behaviour change:** the rule becomes symmetric in `bullScore` — longs need it
above ~50, shorts below ~50. **Fewer longs, more shorts** than v10. `useCalGate = false`
holds the previous behaviour.

---

## F-A14 — F-037's suppression was incomplete `P2` `PRES` *(FIXED v13)*

Recorded in `FORENSIC_AUDIT_Q5.md` §50. F-037 suppressed `oOosCI` because a ±x% interval is
the notation for a fixed independent holdout, and the population it sat on is a rolling,
continuously re-drawn one. A **second** interval, `_wrCI95 → wrCIStr`, still rendered
`+/-x%` in the dashboard risk cell over `oMatch`, the same rolling population, so the claim
F-037 set out to remove stayed on screen as `WR 74%+/-4%`.

**Fix (Master only).** The render drops `wrCIStr`; the cell now reads `WR nn% ROLL …`. The
formula is unchanged and still computed. As with `oOosCI`, the variable is **deliberately
write-only** (1 declaration, 1 assignment, 0 reads, verified by search), feeds no gate,
probability, risk term or alert, and is annotated so an orphan sweep does not delete it. It
is restored when a genuine frozen holdout exists (F-037B). Two header comments that claimed
the interval was displayed are corrected.

**Not changed:** the strategy twins have no dashboard. Their `wrCIStr` was already
write-only, so they are untouched and the A/B diff stays at five hunks. The `~touch …%±x`
credible interval on the plan panel is a different construction (Beta-Binomial on analog
hit rates, Q6.8) and was not part of this finding.

---

## F-A16 — short probability inherits the timeout rate `P2` `STAT` *(FIXED v14)*

**v14 resolution.** The bear map *could* be fitted after all. The race label `hOut` is
symmetric (+1 = up first, −1 = down first, 0 = timeout), so P(bear resolution | bullScore)
comes from the same bins and the same x as the bull fit, just with `oc == −1` as the
target. v14 adds that fit (`gCalFitBear`, negative slope required, bounds mirroring the
bull fit's).

The gate then compares like with like. With three outcomes, 0.50 is the right boundary
only for the probability **conditional on resolution**, P(win)/(P(win)+P(loss)).
Comparing the *unconditional* P(win) with 0.50 vetoes by the timeout rate, and that rate
depends on timeframe: in a fair market with a 3-bar horizon only ~70% of races resolve, so
P(win) ≈ 0.35 (`audit/tools/race_model_check.py`). Each direction now uses its own fit,
conditioned. Until the bear map fits, the v12 behaviour holds exactly. The TQ history term
uses the published OOS bear rate instead of `100 − oOosWr`.

*Original finding, kept for the record:*

The calibration counts `oc == 1` as a win against a denominator that also contains timeouts
(`oc == 0`). So `sigmoid(bullScore)` is P(bull resolution) over **all** outcomes, and its
complement — what a short now uses — covers **"bear OR timeout"**. Short probabilities are
therefore **optimistic by the timeout rate**.

Not fixable from the bull fit: it needs a calibration fitted on **bear** outcomes, which does
not exist. Recorded rather than guessed at.

---

## F-A17 — plan probabilities read in the wrong unit `P1` `BUG` *(FIXED v14)*

`_gHit` measures MFE/MAE in units of **1.5 × ATR** (`_rU`). The plan looked it up with
`tpRR = distance / tpDist`, in units of the **plan's structural stop** (0.6 ATR … 1.6 ×
regime ATR), so every `~touch` figure was read at the wrong point whenever
`tpDist ≠ 1.5 ATR`. `pSLhit` was always the **1-unit** touch rate, whatever the stop, and
below 1 unit the interpolation returned the 1-unit value. Tight stops were therefore
credited with the much lower touch rate of a wide one. That fed `planExpectancy`, and so
the veto.

Fixed: distances are converted into the histogram's unit. The SL touch uses the adverse
ladder (long: MAE slots 4–6; short: MFE slots 0–2), and the grid has an explicit anchor at
0 units.

## F-A18 — calibrated probability could exceed 1 `P2` `BUG` *(FIXED v14)*

`_calibratedProb := 0.5 + (p − 0.5) × _regAdj` with `_regAdj ∈ [0.67, 1.5]`. At p = 0.95
that gives **1.175**, and the short complement is **−0.175**. Now clamped to the fitted
map's own [0.05, 0.95]. The bear map is deliberately not regime-adjusted: `_regAdj` is
built from bull win rates only, and using it on the bear side would repeat F-A15's error.

## F-A19 — the veto quantity was not an expectancy `P0` `STAT` *(FIXED v14)*

This was the forensic audit's verdict reason #2. `planExpectancy = pTP1 − pSLhit` is a
difference of two **marginal** touch rates over one population (F-038): not mutually
exclusive, not a race, and with no payoff in it. It still vetoed trades via `tqVeto`.

**Measured on synthetic data where the truth is known** (`race_model_check.py`,
driftless price, true E[R] = 0 at every RR): the old estimator reads **−0.27 at RR 2 and
−0.34 to −0.46 at RR 3**, so it systematically vetoed well-structured trades in a fair
market. The v14 estimator reads within about ±0.03 R at every RR and both horizons. That
residue is the simulation's own fill-overshoot artefact.

**v14 estimator.** A chronological first-touch label `hRace` for six races (long and
short, TP at 1R/2R/3R against a 1R stop, stop first on a same-bar tie), plus the horizon
mark-to-market `hTerm` for races still open at the horizon:

    E[R] = P(TP1 first)·RR1 − P(SL first) + E[timeout MTM] − cost_R

The MTM term is what keeps it horizon-robust. For a bracket held past the horizon, MTM is
the optimal-stopping-unbiased estimate of its eventual P&L when price is driftless;
counting timeouts as 0 while charging cost would have biased E[R] negative wherever the
horizon is short (F-035).

**Approximation, stated:** the grid's stop is 1 regime-R and the plan's is structural.
Reading RR1 off the grid assumes the race is scale-free in stop distance, which is exact
only when the plan uses its regime-ATR fallback.

**Model check ≠ Pine test.** The simulator re-implements the maths; it does not execute
the `.pine`. `SCHEMA_BUILD` 2 → 3 so exported trades from the two definitions never pool.

## F-A20 — EdgeCases asserted a fixed defect and passed `MEDIUM` `PRES` *(FIXED v14)*

C3 "timeout charged ZERO cost" and C5 encoded the pre-F-A10 behaviour. The Master has
charged timeouts since v7 (`st += frAdj`). They passed because the harness tests its own
transcription of the Master, not the Master. They are corrected, all citations are
re-derived against v14, and GROUP K adds 20 assertions for the v14 maths (92 total).

---

## F-A21 … F-A26 — the v16 traceability and formula pass *(FIXED v16)*

**Wiring.** `audit/tools/deadcode.py` checks every symbol in all five files for four
failure classes: never read, read only by its own update (`x += …`), write-only arrays,
and functions never called. It iterates, because removing one dead symbol can orphan
another. After v16 the result is **0 dead** in every file. What remains is structural and
documented in the tool: the stats-engine tuple slots in the twins (Pine requires every
element to be named; the Master reads them all), `ta.dmi`'s unused slots in Visuals, and
the three inputs each strategy arm computes only because the *other* arm's gate reads them
(this is what keeps the arms identical apart from the gate). Pruning a symbol that was dead
in only one arm broke the A/B identity (7 hunks). So the pruning was redone to remove only
symbols dead in **both** arms, and the diff is back to 5.

**Formulas.** Checked against textbook definitions:
- Verified correct: raw-moment skewness and kurtosis; the A–S 26.2.23 normal quantile
  (constants checked); the correlation critical value r = t/√(df+t²) with Bonferroni over
  18 tests; the Wilson bound; binary Kelly; Laplace smoothing; the Beta-posterior interval.
- Five deviations, fixed and checked numerically (`audit/tools/formula_check.py`):

| | Old | Correct | Evidence |
|---|---|---|---|
| F-A22 | forward CF q(x) on an observed x | w with q(w) = x (Newton, 6 steps) | 99th pct: true 2.33, inverse 2.29, forward 6.64 |
| F-A23 | (p b − (1−p))/b, bull p for shorts | (p b − q)/(b(p+q)), direction's own p | p .35, q .30, b 1: optimum 7.7%, old −30% |
| F-A24 | WLS weight n | n p(1−p) (Berkson min-logit χ²) | Var logit(p̂) ≈ 1/(n p(1−p)) |
| F-A25 | smoothed o_k, N≥30 bins | raw o_k, all bins | identity exact to 1e-10; old off by 0.0035 |
| F-A26 | 2nd Fisher term at corrected z | both terms at original z | textbook form; effect ~1e-5 |

**Behaviour.** F-A22 changes `mrComposite`, and through it the stored analog feature `cM`.
F-A24 changes the fitted calibration maps. Both change which trades fire, so
`SCHEMA_BUILD` goes 3 → 4. F-A23 changes the *size guidance*, not the gate. It can
recommend a **larger** size than v15 whenever timeouts are common, because v15 counted
every timeout as a loss.

---

## v17 — features restored, not deleted (operator instruction)

v15 and v16 removed six **features** from the Master: v15 to get under the compiled-token
limit, v16 as dead code. The operator's rule is to wire features, never delete them.
Measured: the Master has about 1,430 lexical tokens of headroom, and restoring and wiring all
six costs about 1,300–1,500, so they cannot all fit back safely. Converting the engine's
repeated code into arrays was measured too, and it *adds* tokens: each `x += y` becomes an
`array.set(…array.get…)` call. So they live in `Diagnostics.pine`, which runs the
Treatment twin's engine verbatim and draws them in a panel:

| Feature | v14 state | v17 |
|---|---|---|
| Forecast cone + clean/professional hide switches | shown | shown, restored verbatim |
| V1/V2 schema shadow audit | shown (default OFF) | shown, default ON |
| Rolling reliability buckets + base rate + Brier | shown (default OFF) | shown; observed = raw frequency, as in the v16 Brier |
| What-if scenarios (PDH/PDL continuation, VWAP hold/fail) | **computed, never shown** | **wired**, with the [10, 90] clamp the R5.1 note promised but never applied |
| Rolling 95% intervals (WR, OOS) | suppressed (F-037/F-A14) | shown only under the panel's "ROLL, NOT A HOLDOUT" heading |
| Data-source census (`hDataStatus`) | **write-only** | **wired**: % of stored observations where GC / OI contributed |

**v18 — the non-features restored too (operator instruction).** The dashboard code in the
strategy twins, `calBrier`, the two complements (`oPdl1stPct`, `oBosFail`, with their engine
outputs and tuple slots) and the two trimmed request-tuple slots are all back. The twins are
their v15 text plus exactly the v16 formula corrections: each formula block is byte-identical
to the Master's. The Master's restored lines sit exactly where v15 had them (checked
neighbour by neighbour; one statement-order slip was corrected). None of this code has a
reader, so it cannot change any output. `deadcode.py` lists it as RETAINED
(`audit/tools/retained.txt`, 64 names, each verified absent from v16) instead of dead; any
dead symbol not on that list still fails.

`diag_parity.py` fails if the Diagnostics engine differs from the Treatment engine by one
code line (verified by injecting a one-character change).

---

## F-A27 … F-A29 — from the operator's first full chart run *(FIXED v20)*

The first v19 run established that all six scripts compile. The Master is under the token
limit: it renders v14+ fields (`EVrace … n885`). The strategy arms show only warnings. It
also exposed three defects:

- **F-A29 (P0).** Both arms took **0 trades** (Jan 2025 – Sep 2026, 1H). Both pre-filters
  require `recentBars = bar_index > last_bar_index - recentBarsLen` (default 120). That is a
  live-display filter present since the audited v1, and in a strategy it confines every entry
  to the last ~5 days of the chart. It is kept, not removed: a new input *Backtest all bars*
  (default ON in the arms) makes it switchable. The Master keeps its live behaviour.
  Whatever else binds, the Diagnostics **gate funnel** now shows it, stage by stage, over the
  whole history. Diagnose, don't tune.
- **F-A28.** The Diagnostics panel read `WR 80%` beside `base 20%`. For a bearish bias the
  WR cell showed 1 − P(bull), which counts every timeout as a bear win (the F-A16 error in a
  display). It now shows the engine's bear-resolution share, `oBear`, in the Master, both arms
  and Diagnostics.
- **F-A27.** EdgeCases `3 FAIL / 97`. A3 (39.51) and A6 (69.51) still expected the ROUNDED
  categories that F-021 removed; the engine is right. Fixed, and failing rows now render
  first at a readable size, because the third failure was below the visible part of the
  screenshot and is still unidentified.

---

## F-A30, F-A31 and the v21 wiring pass *(FIXED v21)*

**F-A30 (P0), the chart and the decision disagreed.** In the Master (and the engine copies)
`showOB`, `showFVG`, `showDisplacement`, `showSMT` and `showClimax` gate **detection**, not
drawing, and all default OFF. That has been so since v1: the comment claiming "detection still
runs and feeds the decision path" was untrue at defaults. Consequences:
- displacement, half of the entry trigger (`bullStructActive or displacementUp`), never fired;
- no order block ever formed (its onset is a displacement), so none reached the SL/TP
  candidates, trade quality or the analog zone feature;
- FVGs were ignored.

Meanwhile Visuals draws OBs and FVGs by default, with the same definitions. The toggles are
now engine inputs defaulting ON, with the same definitions as Visuals (checked: OB onset,
displacement thresholds, FVG size). `SCHEMA_BUILD` 4 → 5.

**Checked identical, Master vs Visuals:** the NY-17:00 day roll behind PDH/PDL (28 code lines,
0 differences); daily/weekly/monthly VWAP; BB(20) basis; monthly high/low request.

**F-A31, alerts for manual MT5 execution.** Details in `RUNBOOK.md` Step 2c.

**Wiring pass.** Every name retained in v18 is now wired:
- Master: `oPdl1stPct` and `oBosFail` shown beside their partners; `calBrier` becomes the
  n-weighted RMS calibration error in the calibration detail (engine, all copies).
- Strategy twins: the dashboard builder, table helpers, display strings, layout inputs and
  drawing handles are wired through Diagnostics, which runs the same engine verbatim. That
  gives a dashboard mirror, an MT5 plan table, cross-check rows, and an engine-zones overlay
  (OB/FVG handles, and S/R containers filled with the engine's scored liquidity pools).
- The twins' dashboard builder was brought in line with the Master's (the v16 Kelly fix and
  the history-gate hint).
- The what-if factors are published by the engine instead of recomputed by the panel.

`deadcode.py` now counts drawing handles redrawn via delete/new as live. It also treats a twin
symbol read by Diagnostics as wired through the companion. Result: 0 dead, 0 retained in all
six files; `retained.txt` is empty.

---

## F-A32 … F-A34 — from the v21–v23 chart run *(F-A32, F-A33 FIXED v24; F-A34 OPEN)*

**F-A32 (P0), Master over the token ceiling.** The save reported 100,820 against 100,256. The
estimate was ~98,850 because the ratio measured on v14 (2.466) no longer held; v23 gives
2.515. A block-level backward slice from every `alert`, `alertcondition` and `plot` in the
Master found the auction layer (`f_auctionIntel`, `aucBias`; ~1,330 lexical) outside it. It
feeds only the dashboard text.

Diagnostics already carries the identical function on the Treatment engine. The layer moved
there; its "Auction" row now shows by default. `climaxUp/Down` lost their only Master reader,
so they are now displayed (`CLIMAX▲/▼`) instead of dropped.

Result: the Master drops to 38,759 lexical, ~97,480 compiled at 2.515. The B5a list
(`CONCURRENCY_AND_MIGRATION.md`) was not used: its items are small, and `liqReachScore` now
feeds the forecast and the MobileBrief card.

**F-A33 (P3), Diagnostics.** A `ta.*` call inside a ternary does not run on the bars the other
branch is taken, so its window is not the last 100 bars. The call is hoisted. `_v` → `_dsv`.
The twins' two `barstate.islast` warnings are benign: they run on bar close only, where the
last bar is both `islast` and `isconfirmed`.

**F-A34 (P1, OPEN), the score does not discriminate.** Diagnostics reliability, 1H, 2,624
resolved observations:

| Bucket | N | Predicted | Observed |
|---|---:|---:|---:|
| 0 | 534 | 21% | 18% |
| 1 | 506 | 29% | 24% |
| 2 | 513 | 34% | 18% |
| 3 | 439 | 41% | 22% |
| 4 | 632 | 54% | 19% |

Base rate 20%, Brier 0.202. The Platt map therefore pulls the calibrated probability toward
the base rate, which is the honest output, and the calibration gate blocks accordingly. The
Treatment backtest agrees: 90 trades, 44% winners, PF 0.989.

This is a statement about the *signal*, not the code. Per §9 nothing is re-weighted against
it; the only valid test is data collected after a parameter freeze.

---

## F-A35 — engine sequence audit *(FIXED v26)*

`audit/tools/sequence.py` lists every read of a global that runs **before a later write of it
on the same bar**, with function bodies placed at their call site. Master v25: 65 hits,
triaged by hand.

- **Defect (fixed).** `bullScore/bearScore/rangeScore` pass through four stages: evidence
  (L~2446), analog blend (L~4465), forecast (L~4537), normalisation (L~4542).
  - `biasLabel` was computed after stage 1.
  - All its readers come after stage 4: the DECISION box BIAS row, the Mobile TREND row and
    the BUY/SELL alert text. They print it beside the final scores, so "BEAR-ISH" could
    appear next to "B55/S40".
  - The WAIT reason `_blkWhy` chose its side from stage 1 too. After the label moved, it
    could have explained the bull side under a bearish label.
  - Both now run after stage 4, with the same formula and thresholds. They feed no gate.
    The twins do not carry them, so the A/B is untouched.
- **Intended, verified.**
  - The forecast reads the blended score, and normalisation reads the forecast.
  - The calibration record stores the stage-1 score, then R5.3-M3 overwrites it with the
    final one.
  - Every `var` hit is a state machine that reads last bar's state, then updates it:
    structure breaks, order-block arrays, FVG, calibration quantiles, the risk tracker.
  - The risk tracker reads `tqVeto` before the lock is folded in, but checks `riskLock`
    itself.
  - `pdh/pdlReachScore` is a paired clamp.
- **Accepted lag.** The trade plan (L~2636) reads `gRaceProb`/`gHitProb` written by the stats
  engine (L~3201), so the plan's hit probabilities and race EV are from the previous refresh.
  - The engine refreshes periodically anyway (every `_rb` bars or on the last bar).
  - Each refresh aggregates hundreds of outcomes, so one refresh moves the numbers
    negligibly.
  - Re-ordering would move the 7,000-token engine in all four engine copies.
  - Not changed.

---

## F-A36 — "WAIT while the market moved $30–50" *(operator report; MEASURED v27, OPEN)*

The gate funnel from the operator's Diagnostics screenshot (1H, 10,269 confirmed bars,
Treatment engine = the Master's gate):

| Stage | Bars left | Share of the previous stage |
|---|---:|---:|
| trend (EMA stack) | 7,436 | 72% |
| + HTF not opposed | 5,838 | 79% |
| + session ≥ 30, no news, no DD breach | 3,377 | 58% |
| + trigger: structure break (8-bar life) or displacement | **481** | **14%** |
| − vetoes (TQ 162, EV<0 230, P<min 149; they overlap) | **152** | 32% |

So DECISION reads BUY/SELL on 1.5% of bars and WAIT on the rest. That is the design: DECISION
answers "enter now?", and the trigger is an EVENT, so inside a trend it is false between
structure breaks. A sustained $30–50 leg can pass through with no new break, or with its only
break rejected by a veto.

**Why it is not loosened here.**
- The trades the chain DOES take break even: 90 trades, PF 0.989 (F-A34).
- Opening the trigger or lowering the veto floors on this history is exactly the §9
  prohibition. It would add trades whose value is unknown, chosen by looking at the moves.

**What v27 adds instead.** A *Missed moves* row in Diagnostics.
- It counts every move episode of at least `dgMoveUSD` (default 30) within `dgMoveBars`
  (default 12) bars.
- For each episode it records the furthest the entry chain got in that direction.
- That turns the complaint into a count per gate, measured on the operator's own chart.
- A change to that gate can then be pre-registered and tested on data collected AFTER it is
  frozen. That is the only test that would show it helps.
- **v31:** done: hypothesis H1 (fast trend gate) is pre-registered in `PREREGISTRATION.md` as the
  Challenger arm, and will be judged on the holdout from 2026-09-28 only.

**Measured (operator's chart, 1H, v27, 2026-09-27).**
Row text: `moves >=30 in 12 bars: up 544 / down 512  ENTRY 22 | stopped at: trend 632 HTF 93
sess/news/DD 77 trigger 202 TQ 20 EV 7 P 3 risk 0`. The stages sum to 1,056 = 544 + 512.

| Furthest stage reached in the move's direction | Episodes | Share |
|---|---:|---:|
| trend score below threshold on every start bar | 632 | 60% |
| HTF opposed | 93 | 9% |
| session / news / DD | 77 | 7% |
| no trigger (structure break or displacement) | 202 | 19% |
| TQ / EV / P vetoes | 30 | 3% |
| ENTRY signalled while the move was ahead | 22 | 2% |

**Reading.** The vetoes are NOT what misses the big moves; **the trend filter is**.
- It is an EMA20/100/200 and ADX score (≥ 60 of 100), so it lags by construction.
- A $30 leg that starts as a reversal begins while the score still points the old way.
- The trigger is the second cause.
- This is a diagnosis. A different trend definition would be a new, pre-registered hypothesis,
  to be frozen and judged only on bars after the freeze (§9). It would not be a fix measured
  on these 1,056 episodes.

Pre-v21 note: before F-A30 (v21), displacement detection was OFF by default, so half the trigger
never fired. Experience from those builds overstates today's WAIT rate.

---

## F-A38, F-A39 — found by executing the formulas as written *(v32; FIXED v33)*

`formula_trace.py` reads each probability or statistics block out of the .pine and runs it in
Python (`pine_exec.py`) against a first-principles reference, on every engine copy.

| Block | Result |
|---|---|
| Wilson lower bound + Kelly f* (sizing) | PASS (1e-13); the form is the log-growth optimum |
| race-grid interpolation | PASS (exact) |
| race expectancy E[R] | PASS (exact) |
| Murphy decomposition | PASS (= Brier of bin-mean forecasts, to the 3-dp display rounding) |
| tanh squash (trade quality) | PASS |
| plan-probability ± (`f_ciHalf`) | PASS as a formula. It is a **90%** interval (z = 1.645) on the effective N, printed as a bare "±" — a label to fix with the next Master change |
| inverse Cornish-Fisher, monotone domain | PASS (≤ 4e-4 σ) |
| **inverse Cornish-Fisher, outside the domain** | **FAIL → F-A39** |
| **Platt/WLS calibration fit** | **FAIL → F-A38** |

**F-A38, calibration.** The defensible estimator is Berkson-weighted WLS of logit(bin rate) on
the bin score, with the slope constrained to the monotone direction by projection. The Pine
departs from it in four ways:
1. a slope ≤ 0 is rejected, and the PREVIOUS fit stays in use indefinitely;
2. a positive slope below 0.02 is raised to 0.02;
3. the intercept is computed from the unclamped slope, so the line misses the weighted
   centroid;
4. the intercept is clamped to ±1, i.e. P(score 50) ∈ [26.9%, 73.1%], which binds whenever the
   base rate is under 27%. The 1H and 15M base rates (20–23%) both bind.

Replayed on the operator's own bins:
- 1H: K = −0.0007 (z = −0.17), so the fit is rejected and a stale fit is kept.
- 15M: K = +0.0029 (z = +0.36) is floored to 0.02. At score 70 the probability is shown as
  31.8%; the data gives 24.9%.

The calibrated probability therefore shows resolution the history does not contain, and the
calibration gate acts on it.

**F-A39, Cornish-Fisher.** q(w) is monotone only for K > 4S²/3 with a negative discriminant
(Maillard 2012). In the gated range (|S| < 1.5, |K| < 7, clamped to S ∈ [−1, 1], K ∈ [−1, 3])
about 23% of random (S, K) pairs fall outside it. There no inverse exists, and the Newton with
its 0.1 step floor diverges. `mrComposite` clamps the result to ±100, but on those bars the
mean-reversion evidence, the regime feature and the analog distance are pinned to an extreme.

**Fix (`audit/tools/pending_fix_v33.py`):**
- F-A38: project the slope onto [0, 0.25] (bear: [−0.25, 0]), always update, re-solve the
  intercept for the slope used, and keep ±5 as a numerical guard only.
- F-A39: apply the transform only inside the monotone domain; outside it, keep the observed z.

Neither fix introduces a value chosen on the history. Both change signals. **Applied in v33 on the operator's decision (2026-10-02)**, with the forward test
restarted (PREREGISTRATION amendment A1). `formula_trace.py` now passes every block in all five engine
copies (Master 10/10, the arms and Diagnostics 9/9 + 1 Master-only skip), against 8/10 before.

**Consequence to know before applying F-A38.** With the bins showing no resolution, the fitted
slope becomes 0, and each calibrated probability becomes its base rate. The 0.50 calibration gate
then stops depending on the score and acts as a fixed long/short filter by the bull vs bear base
rates. That is the honest output of the calibration, and it shows the gate carries no
score-dependent information on this history (consistent with F-A34).

**Diagnostics v32** adds a *Math probes* row to answer three questions on the chart:
- the historical vs realtime lag of daily `close[1]` requests;
- the share of bars outside the Cornish-Fisher domain, and the largest |z|;
- the calibration fit currently in use.

---

## Confirmed clean

| Check | Result |
|---|---|
| Inputs consumed | **95 / 95**, zero orphans (Master) |
| Treatment-arm entry gates vs Master | **Identical** (L2426–2431 vs L2544–2549) — the A/B validly isolates the gate change |
| `EdgeCases.pine` unread symbols | **0** |
| `Visuals.pine` unread symbols | **0** |
| Plan direction vs signal direction | **Cannot conflict** — `_bullSide` is diagnostic-only |
| SL/TP candidate sources other than volume profile | All present and assigned in **both** Master and arms |

**Three symbols flagged by the analyzer, confirmed intentional — not defects:**

- `oOosCI` (L4215) — deliberately write-only, dormant pending a genuine frozen holdout (L4210–4214). Must not be swept as dead code.
- `oBosFail` (L3089) — exact complement of `oBosCont` (`100 - x`, L4096); intentionally not printed twice.
- `oPdl1stPct` (L3086) — exact complement of `oPdh1stPct` (`100 - x`, L3930); L4779 documents showing only one.

---

## Recommendations (not applied)

Ordered by ratio of decision-impact to risk. **None of these were performed** — F-A02 and F-A05 in particular change trading behaviour and are the operator's call.

1. **F-A01 — port the volume-profile block into both arms.** Pure parity fix: copy `Master.pine` L1904–1956 into each arm unchanged. This makes the backtest's trade plan match the live file's. Do it to **both** arms in one change, or the A/B breaks.
2. **F-A03 — rewrite the Decision Log against L2544's actual terms.** Display-only, zero decision risk, and it restores the diagnostic surface.
3. **F-A04 — decide: wire or delete.** Either pass the volume percentile into the `Visuals` zone labels, or drop the three variables and correct L246. Leaving a false wiring claim in the header is the worst of the three.
4. **F-A06 — correct L4723's citation to L4096.**
5. **F-A02 — the real question.** Connecting `_calibratedProb` to `tqVeto` is a one-line change and would be a mistake to make casually: it is currently untestable. Per `AUDIT_PROMPT.md` §8, the compiler baseline is unmeasured and the 72-assertion harness result is unrecorded; per §4.2, the calibration is fitted on a development-contaminated window behind a sliding IS/OOS boundary. Wiring a calibrated probability into the gate on that basis would be tuning against a contaminated sample — precisely what §9 forbids. **The prerequisite is a genuine frozen holdout, not a code change.**

---

## The two questions, kept apart

**Question A — is the code correct?** Largely yes, with four genuine wiring defects (F-A01, F-A03, F-A04, F-A06). The engines that are wired are constructed carefully: guards are present, `na` handling is deliberate, clamps are explicit, inputs are fully consumed. F-A01 is the one that changes numbers.

**Question B — are the statistics valid?** **Still not established, and v4 changed the
shape of the risk rather than removing it.**

Before v4 the calibration layer was disconnected: the engine applied an uncalibrated
weighted heuristic, vetoed by the sign of a marginal-frequency difference, and the
Platt fit could have been perfect or rejected with no trade changing. After v4 the
calibrated probability gates entries through `tqVeto`.

That closes the *wiring* defect. It does **not** close the *validity* one. `ROLL` is
still a sliding boundary, the history is still development-contaminated, and no frozen
holdout exists — so how well that probability is calibrated remains unmeasured. The
engine has moved from **ignoring** an unvalidated statistic to **acting on** it.

Whether that is an improvement depends entirely on whether the calibration is any good,
which is precisely the thing not established. The change is defensible — a calibrated
probability is the right quantity to gate on, and 0.50 is the right boundary — but it
should be read as a wiring correction taken with the defect documented, not as evidence
the numbers are now trustworthy.

Neither answer follows from the other, and B is still not improved by fixing A.
