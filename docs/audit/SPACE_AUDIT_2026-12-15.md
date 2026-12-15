# Website space audit, 15 Dec 2026

Operator, 15 Dec 2026, with two screenshots of the site on the phone: "make the layout similar to the web layout, as I
will zoom in if required, or use horizontal as per my requirement, and conduct the audit of all the website to optimize
the spaces. And move the gauge along with the live price."

Display only: no value, signal, alert, engine, Pine or freeze-key change.

## Method

- `audit/tools/space_audit.mjs` renders the page in Chromium at 1600 px, the web layout every device now gets.
- For each major block it measures:
  - the share of the block's area covered by content (text runs, canvases, SVG, images, controls), on a 4 px grid;
  - the tallest empty horizontal band inside the block.
- Data: a copy of the site's published data of 2 Dec 2026 22:27 UTC, with the clock set to match. Some macro tiles say
  "unavailable" in that copy; on the live site they have data. A test calendar file stood in for `events.json`.
- Before = the default branch at e07310ba6. After = this change.
- Whole page at 1600 px: 1600 × 2990 px before, 1600 × 2968 px after.

## What the audit measured (the 22 blocks with the most empty area, before → after)

| Block | Size before (px) | Covered before | Tallest empty band (px) | Size after (px) | Covered after |
|---|---|---|---|---|---|
| #pa-card · Your plan alerts · phone + website | 360 × 28314 | 44 % | 32 | 440 × 22099 | 47 % |
| #cf-card · Two-stage confirmation | 360 × 6597 | 56 % | 28 | 440 × 5434 | 57 % |
| Overview tab (all its cards) | 1588 × 484 | 21 % | 32 | 1588 × 484 | 21 % |
| card · Macro drivers · correlation with gold | 1216 × 569 | 31 % | 20 | 1136 × 547 | 34 % |
| #cal-card · Calendar & news (USD) | 1216 × 423 | 21 % | 24 | 1136 × 423 | 23 % |
| #yt-card · Your trade | 360 × 1896 | 44 % | 20 | 440 × 1422 | 49 % |
| #hc-card · High-confidence confirmation | 360 × 1860 | 48 % | 20 | 440 × 1509 | 49 % |
| terminal (chart, dashboard, right panel) | 1588 × 1115 | 84 % | 4 | 1588 × 1115 | 85 % |
| right panel: market brief | 299 × 1542 | 49 % | 20 | 299 × 1542 | 49 % |
| side column (its 941 px scroll box) | 364 × 941 | 38 % | 36 | 444 × 941 | 40 % |
| right panel (its 1089 px scroll box) | 300 × 1089 | 40 % | 28 | 300 × 1089 | 45 % |
| right panel: watchlist and XAUUSD details | 299 × 906 | 37 % | 24 | 299 × 1091 | 44 % |
| card · Risk & sizing | 360 × 828 | 47 % | 20 | 440 × 648 | 49 % |
| card · Trade plan playbook | 360 × 814 | 54 % | 32 | 440 × 683 | 53 % |
| dashboard table on the chart | 1212 × 150 | 33 % | 4 | 1212 × 150 | 33 % |
| card · Model scores & edge | 360 × 535 | 45 % | 20 | 440 × 411 | 48 % |
| #ref-card · Price sources (validation) | 1216 × 82 | 10 % | 24 | 1136 × 82 | 11 % |
| card · Liquidity draw (engine) | 388 × 264 | 13 % | 112 | 388 × 264 | 13 % |
| #h5-card · High-confidence trades · research model | 360 × 515 | 53 % | 24 | 440 × 453 | 49 % |
| card · Auction | 388 × 264 | 15 % | 88 | 388 × 264 | 15 % |
| card · Macro | 388 × 264 | 15 % | 88 | 388 × 264 | 15 % |
| #decision | 360 × 337 | 41 % | 28 | 440 × 319 | 36 % |

The side column is the largest measured waste.

- **Before:** about 42,000 px of content (the decision, your plan alerts, confirmation, trades, risk) in a 360 px column
  that scrolls inside a 941 px box. Its key / value lists put long values in a narrow right-hand column, so they wrap
  line after line. "Your plan alerts" alone was 28,314 px tall.
- **The gauge:** it sat at the bottom of the right panel, 2,447 px down the panel's own scroll, out of sight.
- **The macro drivers:** 11 tiles left the twelfth slot of their 3-column grid empty.

## What changed

| Change | Measured effect |
|---|---|
| Phones get the same 1600 px web layout as the PC; the phone sizes of 14 Dec stay available with `?view=phone` | On an emulated phone upright (412 × 915) and sideways (915 × 412) every block is where it is on the PC |
| The gold sentiment gauge moves under the live price, change and market status in the right panel, gauge beside its verdict, details folded | 534 px into the panel (was 2,447), on screen without scrolling the panel; block 177 px tall (was 270) |
| The side column is 440 px wide (was 360); its key / value labels take at most 40 % | Side content 33,483 px (was 42,278): 21 % less. "Your plan alerts" 22,099 px (was 28,314), two-stage confirmation 5,434 (was 6,597), your trade 1,422 (was 1,896), risk 648 (was 828) |
| The macro drivers' key fills the rest of the last row of tiles | No empty tile slot; the card is 22 px shorter (569 → 547 px) |

**Unchanged.** Nothing was removed. The chart pane with its dashboard renders byte-identical at 1600 px before and after.

## Measured, not changed

| Block | What was measured | Why it is left as is |
|---|---|---|
| The Overview tab's cards | Cards in a row are stretched to the tallest one, leaving 88–112 px of empty band in the short ones | Not stretching them would not shorten the page: the row is as tall as its tallest card either way |
| Calendar & news | 21 % covered | Short lines in two columns, each a separate event or headline |
| Price sources | 10 % covered in the data copy | It holds the validation table once the reference file is published |
| The dashboard, header and terminal band | Dense by design | They mirror TradingView's table and the header's controls |

## The phone, checked with gestures

These were run on an emulated touch phone at device pixel ratio 2.625, using real touch events.

| Held | Swipe up on the chart | Swipe sideways on the chart | Pinch on the chart | Pinch outside the chart |
|---|---|---|---|---|
| Upright | The page scrolls 525 px; the chart stays | The chart moves 30 bars; the page stays | The chart zooms (105 → 39 bars); the page stays | The page zooms (0.26 → 0.91) |
| Sideways | The page scrolls 236 px | The chart moves 14 bars | The chart zooms (105 → 39 bars) | The page zooms (0.57 → 0.83) |
