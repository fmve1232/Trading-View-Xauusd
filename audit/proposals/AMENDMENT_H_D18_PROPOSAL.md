# Amendment H (D-18): daily bars on the New York session — proposal record (applied)

Status: **approved by the operator on 2026-12-02 and applied as Amendment H** (`audit/PREREGISTRATION.md`, commit `5a06c9cd` before the code, code `569f6852`). In force from the first site run of engine `Q7.2-web.10` (freeze key `0302b60eab39b86c:478383aa922bb788`). This file keeps the proposal as it was put to the operator; the patch it names is now in `quantum/data/market.py`.

## Origin

Operator, 2026-12-02: "recheck each and every value of this code and website … Even if you found an issue in freeze
code area, so please improve with the high accuracy." The defect below was found during that audit by independent
recomputation from raw bars. It is a data-definition correction, not a parameter change: no threshold, weight, window
or input setting changes.

## Defect

The engine's daily (`D`) bars for the Twelve Data feed are **UTC calendar days** (`data/market.py`: "Twelve Data daily
bars are UTC calendar days … so they are left as they are"). The Pine reference reads TradingView's OANDA daily bar,
which is the **New York 17:00 session**: 2 hours apart from the UTC day in winter, 3 hours in summer. The bar content
differs, not only its timestamp. This difference is not listed among the deliberate ones (D-01 … D-17), so under the
platform rule it is a defect.

Measured on the 2026-12-02 store (84 days covered by both):

| Daily bar field | Mean difference, UTC day vs New York session | Largest | Days over $1 |
|---|---|---|---|
| High | $2.30 | $37.00 | 34 |
| Low | $1.48 | $44.87 | 29 |
| Close | $3.34 | $41.88 | 38 |

The daily bars feed:
- the 1D trend score (and through it the higher-timeframe gates and confidence);
- the previous-month high / low (PMH / PML, liquidity pools and plan targets);
- the daily regime tile.

Example: on 2026-10-08 14:45 UTC (15m) the previous month's high was 4511.00 on UTC days and 4514.11 on New York
sessions (September's extreme fell in the hours the two definitions split differently).

## The change

`quantum/data/market.py`: for the Twelve Data feed, every New York session that the hourly store covers is rebuilt
from the 1-hour bars (`sources.daily_ny_session`, the function the engine already uses when no daily series exists).
The UTC days before the hourly store's first whole session stay; they only seed the long averages. The session in
progress stays as before: the engine reads the previous bar's close (`request.security(close[1])`), so nothing looks
ahead. Test: `tests/test_daily_regime.py::test_twelve_data_daily_bars_become_new_york_sessions_where_the_hourly_store_covers_them`.

## Impact replay (reported; selects nothing)

Old and new engine on the same store copy (2 Dec 09:46 UTC), every bar:

| Timeframe | Bars | Signal bars | Buy / sell flags changed | 1D score changed | Signal bars whose entry, SL or TP changed | Reference-plan TP1 changed |
|---|---|---|---|---|---|---|
| 15m | 7,771 | 297 | 0 / 0 | 196 | 21 | 142 |
| 30m | 4,347 | 173 | 0 / 0 | 118 | 35 | 106 |
| 1h | 4,525 | 232 | 0 / 0 | 84 | 52 | 147 |
| 4h | 1,180 | 80 | 0 / 0 | 6 | 14 | 71 |

No signal appears or disappears on any timeframe. The stop or targets of 122 signal bars change, so the trades the
forward test would record differ. **This is a material engine change.**

## What deploying it would do to the records (as Amendments F and G did)

- **Freeze key.** Changes, so the holdout, the §7 arms and H2–H5 restart under the new key. Old-key entries go to
  `holdout/archive/` and the old key to each manifest's `history`.
- **B15c-ENGINE-FWD.** Ends: its stream is the engine with the current key. The operator's earlier instruction for B32
  was "DO NOT restart or interfere with B15c", which is why this needs the operator's explicit approval.
- **B15d-ENGINE-FWD.** Would start with B15's rule unchanged, never pooled with B15c.
- **B9, B31b, ENTRY-ACC-1, C1.** Continue unchanged.

## Not changed

- The pivot tie rule (`pivothigh` on exact equal highs; `docs/PLATFORM.md` "unverified on exact ties"): 1–5 of about
  400 pivots per 3,000 bars depend on it. It can be settled only on TradingView (`EdgeCases.pine`), so it stays as
  documented.
- The Pine artefacts stay frozen.
