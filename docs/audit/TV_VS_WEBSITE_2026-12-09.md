# TradingView vs website dashboard, 9 Dec 2026: why the macro and micro cells differ

The operator sent three screenshots on 9 Dec 2026 and asked why the macro and micro readings are not aligned:

- the website at the 10:45 bar (your time, UTC+5; 05:45 UTC);
- TradingView at 11:09 and 11:14 (06:09 and 06:14 UTC).

Everything below was measured on the website's own market-data store (`market-data` branch, saved 06:19 UTC). The engine was rebuilt offline from a copy of that store, with no network calls, no alerts and no writes. The rebuild was checked against the screenshot first. With the store cut to what existed at 06:02 UTC, it reproduces the website screenshot: score L 37 S 40 R 22, TQ 36, Macro bull +80, CR 66 %, DXY RSI 49, WR 30 %, n 651.

TradingView's own inputs cannot be run from here, so its causes come from its source code (branch `claude/xauusd-developed-files-tmnk9g`, v110). Each is marked as verified or not.

## The six causes

| # | Cause | Evidence | Status |
|---|---|---|---|
| 1 | **Different bar.** The website shows the last *closed* 15-minute bar. TradingView shows the bar *still forming*. In the screenshots, the website was on the 10:45 bar and TradingView on the 11:00 bar. The macro cell reads each asset's previous close, so TradingView was reading one bar later. | The website's bar is "Bar Dec 09, 11:00" (its close); its OHLC equals the store's 05:45 UTC bar exactly. TradingView's clock reads 11:09 and 11:14. | verified |
| 2 | **One asset carries the macro score.** The weights follow each asset's correlation with gold. Silver's correlation is 0.78; the dollar's is 0.06, the 10-year's 0.01, and the S&P 500's is not counted (see 3). So silver holds 76 % of the weight. Its 15m close moved from $0.036 above its 20-bar average to below it. | 10:45 bar: silver +76.5, 10-year +4.0 = **+80**. 11:00 bar: silver −64.4, 10-year +8.2 = **−56**. That is the same engine on the same store, rebuilt for each bar. DXY RSI 49 → 54 (TradingView R54). | verified |
| 3 | **The S&P 500 overnight.** TradingView's line still counts the S&P 500 at its last US-session close: `request.security` returns the old value and its stale counter only counts `na`. Since 3 Dec (Amendment I, D-19), the website counts a macro series only while it is current. So TradingView adds "SPX▲" and its weight; the website shows "SPX—". | `^GSPC` last bar 2026-12-08 21:00 UTC; `spx_valid` False on the website. TradingView v110 Master lines 1030–1066. | verified on the website; TradingView from its source |
| 4 | **Different data feeds.** Website: Twelve Data XAU/USD for gold, Yahoo for the macro series (SI=F silver futures, DX-Y.NYB, ZN=F inverted, ^GSPC, EURUSD=X), COMEX futures volume. TradingView: OANDA XAUUSD, OANDA:XAGUSD, TVC:DXY, TVC:US10Y, SP:SPX, OANDA tick volume. | PDH 3,798.81 vs 3,801.34 (+$2.53); PWH 3,793.19 vs 3,796.83 (+$3.64); VWAP 3,761.90 vs 3,759.14; last sweep 3,772.16 vs 3,772.47. | verified (prices); volume source from code |
| 5 | **History length.** TradingView's Master computes on the last 1,000 bars (`calc_bars_count=1000`) and its Visuals on 1,500. That is about 10–15 trading days of 15m bars. The website uses up to 16,000 bars. With fewer bars TradingView is in WARMUP ("4/10eff"), has 152 analogs to the website's 651, and its weekday shares rest on one or two days each ("Th100"). | TradingView v110 `indicator(...)` declarations; website payload `bars` 8,216. | verified from code; TradingView's run not reproducible here |
| 6 | **Same names, different things.** TradingView's "H2" is the website's **H3**. The website's H2 is the Amendment 5 research arm. Risk is 1.0 % ($250) on TradingView and 2.6 % ($650) on the website: different settings. | `reference/pine-v73/README.md`; the TradingView dock header "H2 SWEEP → VALUE · = website H3". | verified |

**DAILY REGIME (website SHORT, TradingView FLAT).** On the website both inputs point down:

- the 12-month return is −14.28 % (November month-end 3,626.65 vs 4,230.63 a year earlier);
- the last day closed at 3,759.22, below its 200-day average of 4,319.16.

TradingView shows FLAT whenever either input is missing. With 1,500 chart bars the 200-day average and the 13-month close are probably not available there (cause 5). **NOT VERIFIED**: the TradingView tile's tooltip shows both inputs.

**TREND 1H·4H·1D.** At 11:00 your time a 4-hour bar closed, and the website's 4H score went from 40 to 60, so its TREND turned UP at that bar. TradingView showed DOWN at 11:14. Its 4H score comes from its own feed and its shorter history (causes 4 and 5).

## Which one counts

Only the website counts: it is the system of record (`audit/PREREGISTRATION.md` Amendment 6). The TradingView line is display only, and its readings are not evidence. Neither version has a validated edge. The operating state is still **NO VALIDATED EDGE = NO TRADE** (`docs/DECISION_LOG.md`).

## The design change made with this note

The website's table is now drawn as the TradingView line draws it (display only; no value, signal or rule changes):

- **Background and borders:** one translucent background (#0d0d1a at 40 % transparency) and no cell borders.
- **Text:** the TradingView chart font; Pine's text sizes; regular weight.
- **Cell colours:** one colour per cell by the Master v110 rules:
  - MACRO row 1 tinted by the macro verdict and row 2 by correlation health;
  - DECISION solid green / red / grey;
  - STRUCTURE by MSS → CHoCH → BOS;
  - RISK by the volatility percentile and the analog profit factor;
  - LIQUIDITY by the draw;
  - SIGNAL by the expected value.
- **Strip:** colours from the Visuals palette.
- **Column widths:** Pine's 10 / 10 / 12 / 11 / 13 / 10 / 11 / 11 / 13 %.

The honesty labels (NOT CALIBRATED, analog in-sample, trend votes not odds) stay. Tests: `tests/test_site_dashboard.py` (two new tests; five mutants caught).
