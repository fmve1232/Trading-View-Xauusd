# Data sources investigated for B36 (2026-12-07)

**Access from this session.**
- This session's network policy denies direct access to Dukascopy, HistData, Twelve Data, BLS, the Federal Reserve and the FundingPips site; FRED was denied earlier.
- The web-fetch tool could not resolve `www.bls.gov` or `www.federalreserve.gov`.
- The project's own environment ("Trading-View-Xauusd") cannot be edited from, or switched to by, this session.
- Facts below come from web search results. Each fact is labelled by how certain it is.

## Available and used

| Data | Source | Coverage | Timestamps | Limitations |
|---|---|---|---|---|
| XAU/USD 5-minute bars | Twelve Data, via `research-data` (48fd0f87) | 2020-03 → 2026-11-18, then the production store to the run | bar open, UTC | **mid prices** (no bid / ask); no volume (spot) |
| XAU/USD 15-minute and 1-hour | Twelve Data, `research-data` | 2020-01 → 2026-12 | bar open, UTC | mid; not used by B36 (built from 5m) |
| EUR/USD 15-minute | Twelve Data, `research-data` | 2020-01 → 2026-11-25 | bar open, UTC | the only intraday macro series with development-period history |
| DXY, ^TNX, ZN=F, ^GSPC, SI=F, GC=F 60-minute | Yahoo, production store | 2023-10 / 2024-05 / 2024-07 → now | bar open, UTC | starts after the development period: **forward-only** in B36 |
| 5m / 15m / 30m auxiliaries | Yahoo, production store | 2026-07 → now | | too short |
| VIX daily, GC daily | Yahoo, production store | 2016 → | | daily only |
| Release calendar | `quantum/news_calendar.py` | 38 dated events, 2026-10-28 → 2027-12 | New York time | no history: B36 uses the weekday 08:30 / Wednesday 14:00 New York **proxy** for 2020–26 |

## Investigated and not available in this session (DATA REQUIRED)

| Data | Source found | Availability and coverage (as found) | Status |
|---|---|---|---|
| US release dates (NFP, CPI, FOMC) 2020–2026 | BLS news-release archives (`bls.gov/bls/news-release/empsit.htm`, `.../cpi.htm`); Federal Reserve FOMC calendars (`federalreserve.gov/monetarypolicy/fomccalendars.htm`, historical-year pages) | official and complete, per the operator's authorisation | **Not reachable from this session.** The operator can add `www.bls.gov` and `www.federalreserve.gov` to the project environment's allowed domains; a session there can compile and hash the list. Dates are not reconstructed from memory or rules |
| Gold ticks with bid / ask | Dukascopy (free historical feed; tick to monthly, csv) | earliest year **reported by users as 2005** (forum post; not an official statement); bid and ask per tick supported by community tools (`dukascopy-node`, TickStory) | **not reachable here.** Reachable from GitHub Actions (the existing `xcheck-dukascopy` workflow fetches Dukascopy), but running workflows on production is outside this authorisation. Dukascopy is a Swiss bank's ECN feed, **not the operator's broker**: its spreads approximate, they do not reproduce, the account's |
| Gold 1-minute bars | Twelve Data `1min` (API key; history depth limited by plan); HistData.com (free M1) | not confirmed in this session | not reachable here |
| DXY and US10Y intraday, longer history | Databento: ICE Futures US **DX** (dataset `IFUS.IMPACT`) and CME **ZN** (`GLBX.MDP3`); 1-minute OHLCV and top-of-book schemas listed in its docs | catalog pages exist; **start dates not confirmed**; usage-based pricing (the project used Databento for B5 order flow under a key) | not reachable here; a paid pull needs the operator's approval |
| MGC (micro gold futures) | Databento `GLBX.MDP3` | not checked | not used |

## What this means for B36

- **Bid / ask.** Executable bid / ask is **modelled**, not measured: mid ± half the spread, with the spread by UTC hour taken from the 8 broker readings. Results carry that label and a spread sensitivity of ×1.5 and ×2.
- **Intrabar order.** At 5 minutes, a bar touching both levels is AMBIGUOUS. It is reported separately, counted as the stop in the primary result and as the target in the upper bound.
- **Macro.** In the historical run, macro means EUR/USD plus the release-window proxy. DXY / US10Y / SPX / XAG / GC are forward-only.
- **Fresh data.** None of these sources creates it. Any history obtained later for 2020–2026 has already been examined through the gold series, so it can only reject, never validate (docs/forensic_audit/REPORT_D_STATISTICS.md §3).

**Sources (searched 2026-12-07):**
- [Dukascopy historical data](https://www.dukascopy.com/swiss/english/marketwatch/historical/?mob=1)
- [TickStory forum (start year)](https://support.tickstory.com/viewtopic.php?p=4913)
- [dukascopy-node](https://docsearch.algolia.com/mcp/docs/repo/leo4815162342/dukascopy-node)
- [Databento ICE DX](https://databento.com/catalog/ifus/IFUS.IMPACT/futures/DX)
- [Databento CME ZN](https://databento.com/catalog/cme/GLBX.MDP3/futures/ZN)
- [Databento docs](https://databento.com/docs)
