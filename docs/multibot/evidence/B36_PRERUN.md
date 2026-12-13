# B36 before the run: tests, planted mutants, implementation decisions (2026-12-07)

**Order of work** (registration `research/registrations/B36.json`, commit d880f825):
- (1) the registration, pushed before any code;
- (2) this commit, the code and tests, pushed before the run;
- (3) one run.

Nothing below changes a registered value. It records how registered text was implemented where the text was silent or ambiguous. Every decision was fixed **before any B36 outcome was computed on real data**.

## Registered pre-run tests

All 13 tests in `tests/test_research_b36.py` pass, along with tests/test_research_b35.py, tests/test_integrity.py and tests/test_inventory.py: 40 passed.

| Registered test | Test function |
|---|---|
| truncation: features | `test_no_look_ahead_every_bot_feature_before_the_cut_is_unchanged`, cuts at 60 and 300 grid points after the warm-up and at 80% |
| truncation: every p (bots, aggregators, ensemble, calibrated) and every veto | `test_no_look_ahead_every_probability_and_veto_before_the_cut_is_unchanged` |
| replay | `test_replay_is_deterministic` |
| driftless walk: no bot, aggregator or entry method passes | `test_driftless_walk_no_bot_aggregator_or_entry_method_passes` (see the note below) |
| planted trend: trend bot and ensemble | `test_a_planted_trend_is_found_by_the_trend_bot` (both bots, both scored partitions) |
| fill model | the `limit`, `stop_entry`, gap-through-stop and `missed` tests |
| ambiguity | `test_a_bar_touching_both_levels_is_ambiguous_and_counts_as_the_stop` |
| veto | `test_the_veto_removes_rows_whatever_the_bots_say` |
| cost | `test_commission_once_and_swap_only_past_the_rollover_tripled_on_wednesday` |

**Note on the driftless test.**
- With costs, a limit order can beat a market order on a driftless walk for a real reason: it pays no entry slippage, and a missed order costs nothing.
- So the test checks two things:
  - with costs, no method has a positive net R per signal on both partitions;
  - without costs, where every entry is a fair bet, no method beats market entry on the registered P2 criterion.
- A pass in the second case could only come from the simulator.

## Planted mutants (each applied alone; the test file must fail)

```
M1 look-ahead: 5m EMA read 12 bars ahead: CAUGHT (1 failed in 1.05s)
M2 limit filled on a touch: CAUGHT (1 failed, 5 passed in 17.30s)
M3 missed order dropped from the accounting: CAUGHT (1 failed, 3 passed in 15.13s)
M4 look-ahead: ATR warm-up from the first 200 points: CAUGHT (1 failed in 0.97s)
M5 stop entry filled half a spread late (old bug): CAUGHT (1 failed, 6 passed in 16.75s)
M6 gap through the stop exits at the stop (old bug): CAUGHT (1 failed, 7 passed in 17.38s)
M7 ambiguous bar counted as the target: CAUGHT (1 failed, 9 passed in 17.76s)
M8 commission charged twice: CAUGHT (1 failed, 10 passed in 17.92s)
M9 veto ignored by arm 4: CAUGHT (1 failed, 11 passed in 18.73s)
M10 look-ahead: bot p from a fit that includes validation: CAUGHT (1 failed, 1 passed in 4.21s)
```

M1–M3 are the registered mutants. M4–M10 cover the defects found in the pre-run review below, and the ambiguity, commission, veto and fitting paths.

## Defects found by the pre-run review against the registration (fixed before the run)

| # | Defect | Fix |
|---|---|---|
| 1 | ATR warm-up filled from the median of the first 200 points (look-ahead within the first 14 hours) | as-of expanding mean of the true range (mutant M4) |
| 2 | stop-entry triggered on the mid and filled at the level plus half a spread; registered: triggered by the ask, fill max(level, open ask) + $0.20 | as registered (M5) |
| 3 | a fill on the wrong side of the stop (a gap through limit and stop) was booked at the stop, i.e. as a profit | closed at once at the fill bar's open exit price minus the stop slippage (M6) |
| 4 | V5 round-trip cost counted the entry slippage twice | spread + entry slippage + commission |
| 5 | the retest feature and method F read the last 5 breaks instead of every break of the last 10 points | every break of the last 10 points |
| 6 | the failed-breakout tie rule depended on the order of the scan | both directions → 0, as the equal-level sweep |
| 7 | missing registered outputs: TP15 / TP20-first, SL-first, MAE, MFE and holding time per method; the relative-level secondary; the spread ×1.5 / ×2 and slippage $0 / $0.40 sensitivities; per-aggregator arms; ablation tests with Holm; the 1.5× cost checks inside the P2 and edge verdicts | added |
| 8 | a positive verdict could pass with a scored partition missing | positive only when both validation and oos are scored |

## Implementation decisions where the registration is silent or ambiguous

1. **Purge.** "24 h purge" is stated twice. The partition text also says "horizon reaches past 2023-01-23 02:00", which would mean 48 h. The code fits on rows with decision time before 2023-01-23 02:00 (24 h before validation).
2. **P2 candidates** are the non-market methods B–G. A5 and A15 are delayed market orders. The secondary family keeps the registered 8: A5, A15, B–G, each against A.
3. **"The best single bot"** in the ensemble rule is taken per partition, at its strictest:
   - the bot with the best Brier skill for the Brier margin;
   - the bot with the best selected net R for the net R margin.
4. **"1.5× cost"** multiplies the spread, both slippages and the commission. Swap stays at its documented value.
5. **Sizing.**
   - Size comes from each fill's own stop distance (registered).
   - It is capped at the documented maximum of 50 lots.
   - A fill on the wrong side of the stop is sized at the order's planned price.
6. **Method D** is placed only below (for a long) the decision close: a limit above the market is not a pullback.
7. **Limit methods** are not placed within 0.5 s of the anchored stop.
8. **Rule arms have no probability**, so no Brier skill or AUC is reported for them. This covers the K-rule, the trend baseline, random, and arm 4 (arm 4's probability is arm 3's).
9. **MFE and MAE** run from the fill bar to the TP10 exit, on the exit side (bid for a long). For a limit fill they include the part of the fill bar before the fill (descriptive only).
10. **Sensitivities** change one input at a time. They are reported as means for arm 4, random, and every method on S2 and S1.
