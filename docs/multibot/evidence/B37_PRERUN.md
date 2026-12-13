# B37 before the run: tests and planted mutants (2026-12-08)

**Order of work** (registration `research/registrations/B37.json`, commit 37b0cf82):
- (1) the registration, pushed before any code;
- (2) this commit, the code and tests, pushed before the run;
- (3) one run.

## Tests

`tests/test_research_b37.py` has 8 tests, all passing. With tests/test_research_b36.py, tests/test_integrity.py and tests/test_inventory.py: 40 passed.

| Test | What it proves |
|---|---|
| `test_the_independent_simulator_equals_b36_on_every_row` | The separately written simulator (`Ind`) gives the same outcome and R as `b36.Sim` on every row, for A (three targets) and E. This holds at 1×, 1.5×, spread ×2 and slippage $0. The independent placement condition equals B36's `sweep_any`. |
| `test_the_previous_day_sweep_matches_b35_and_has_no_look_ahead` | The independent sweep equals B35's, and is unchanged when the data after a cut is removed. |
| `test_the_decomposition_is_an_exact_identity_and_the_family_is_holm_adjusted` | fill term + abstention term = E − A exactly; the six-test family is Holm-adjusted. |
| `test_the_independent_statistics_agree_with_b35` | AUC (with ties), matched expectation and Holm agree to 1e-12; the day-clustered intervals agree within 20% of the width. |
| `test_a_planted_selection_effect_is_found_and_noise_is_not` | E4a / E4b detect a planted selection effect and stay silent on noise. |
| `test_a_driftless_walk_gives_no_claim` | No A, B, D or selective-framework claim on a driftless walk. |
| `test_the_verification_reproduces_a_synthetic_b36_run_item_by_item` | Every verification item (more than 100) is REPRODUCED against a B36 run on the same synthetic data. |
| `test_a_fill_bar_that_also_touches_the_target_is_ambiguous_and_counted_as_the_stop` | The fill-bar ambiguity rule, in both simulators. |

## Planted mutants (each applied alone; the test file must fail)

```
M1 stop-entry triggered on the mid, not the ask: CAUGHT (1 failed in 0.84s)
M2 abstention term with the wrong sign: CAUGHT (1 failed, 2 passed in 2.82s)
M3 matched expectation from the placed rows only: CAUGHT (1 failed, 4 passed in 2.70s)
M4 look-ahead: sweep of the current trading day: CAUGHT (1 failed in 0.62s)
M5 bootstrap resamples rows, not days: CAUGHT (1 failed, 3 passed in 2.76s)
M6 commission charged twice: CAUGHT (1 failed in 0.65s)
M7 fill-bar ambiguity ignored: CAUGHT (1 failed, 7 passed in 8.96s)
M8 Holm replaced by raw p: CAUGHT (1 failed, 2 passed in 2.56s)
```

The first pass of M7 survived: the synthetic walk produced no fill bar that also touched the target. The last test above was added for that case, and M7 is now caught.
