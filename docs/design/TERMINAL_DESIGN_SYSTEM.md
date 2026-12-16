# Terminal design layer, Bloomberg style (16 Dec 2026)

**Request (operator, 16 Dec 2026):** "make it more professional, more ultra modern, Bloomberg style with the latest visuals so that it should not look like messy, but don't compromise on any feature."

It replaces the quantum layer of 15 Dec. That layer was never merged; it was built on this branch and is superseded by this request.

## What was built

One block of CSS in `site/style.css`, the "Terminal layer". It restyles what is already on the page:
- no element is added, removed or hidden;
- no text changes;
- no JavaScript changes (`site/app.js`, `site/bbg.js` and `site/index.html` are untouched).

It is display only: no value, signal, score, alert, engine file, Pine file or freeze key changes.

## Constraints kept from earlier operator decisions

| Decision | What the layer does |
|---|---|
| 1 Dec / 9 Dec: the chart pane, the TradingView table and the TradingView-style right panel keep their look | It never touches `.tv-pane`, `.tvdash`, `.tvplan`, `#subchart` or `.rpanel` internals. The terminal only gets a frame (square corners, hairline, no shadow). |
| 15 Dec: phones keep the PC's 1600 px web layout | Every width rule stays in web-view form (`audit/tools/webview_css.py --check`). The heights above the chart are unchanged. Every phone gesture behaves as before. |
| The chart reads its colours from `<html>` (`site/app.js` `css()`) | `--bull`, `--bear`, `--text`, `--muted`, `--dim`, `--line`, `--grid`, `--card`, `--card-2`, `--accent` and `--tv-bg` are unchanged at the root. |

## Why it looked busy, and what changed

Measured on the page as it was:

| Busy before | Terminal layer |
|---|---|
| Every block had its own style: gradients, glows, rounded pills, tinted borders, shadows | One system: flat panels on the chart's own surface (`#0e1117`), one hairline per edge, 2 px corners, no shadows, glows, gradients or glass |
| Panel titles in grey with a gold bar beside them | A Bloomberg title bar: gold capitals on a darker strip |
| Long sentences in the side column right-aligned in a code font, wrapping raggedly against the right edge | The side column's values start on one line and read left to right |
| Sub-headings in the side column as bold white 13 px sentences | Small capitals on a hairline, one style everywhere |
| The side column's tables (`table.yt`) with browser-default bold centred headers and no row lines | The same table style as everywhere else: small capital headers on the title-bar strip, hairline rows, the row under the pointer lifted |
| Tabs as underlined text | One row of function keys; the open one is a solid gold key |
| The decision in the top strip as an outlined word | A solid state block (amber wait / no trade, green buy, red sell), at exactly the same size |
| Gutters of 12 px | 8 px: a tighter, even terminal grid |

## Design tokens

New tokens are prefixed `--bb-`. The terminal band's own `--t-*` palette is reused where it applies.

| Token | Dark | Light | Use |
|---|---|---|---|
| `--bb-bg` | `#07090d` | `#e9ecf0` | the page |
| `--bb-top` | `#0b0e14` | `#f3f5f8` | the faint lift at the top of the page |
| `--bb-panel` | `#0e1117` (the chart's surface) | `#ffffff` | panels, header, footer, tab bar |
| `--bb-bar` | `#131823` | `#f7f8fa` | title bars, table heads, plan cells |
| `--bb-line` / `--bb-line-2` | `#1f2632` / `#2b3341` | `#dde1e7` / `#c9d0db` | hairlines / stronger hairlines |
| `--bb-hover` | `#151b26` | `#f7f8fa` | the row or tile under the pointer |
| `--bb-radius` | 2 px | 2 px | every corner |

**Accent.** The accent is the site's existing gold (`--accent`), the same as the header's timeframe buttons, the chart toolbar and the terminal band. Adding a second, slightly different orange would have been the kind of mismatch that looks messy.

**State colours** are unchanged: green buy, red sell, amber wait.

**Contrast lift.** Inside the panels below the terminal, two tokens are lifted just enough to clear WCAG AA:

| Theme | Token | Root value | Value in the panels |
|---|---|---|---|
| Dark | `--dim` | `#737d8f` | `#7d879a` |
| Light | `--dim` | `#6b7484` | `#687182` |
| Light | `--accent` | `#9a6d00` | `#946900` |

## Type

- The fonts are unchanged: Inter and JetBrains Mono.
- Panel titles are 11 px, weight 700, capitals, letter-spacing 0.12 em, in gold.
- Section headings are 10.5 px, weight 700, capitals, on a hairline.
- Table heads are 10.5 px, weight 600, capitals, grey.
- The decision word is 34 px, weight 800, letter-spacing 0.05 em, in its state colour, with no glow.
- Every other size is unchanged, including the 14 Dec phone sizes under `?view=phone`.

## Verification (measured)

### Rendered parity

Tool: `audit/tools/site_parity.mjs`, old `main` (f57bf2405) against the new copy of `site/`, same data, 1600 px.

| Item | Result |
|---|---|
| Page text (dark, light) | identical, 102,158 characters |
| Element ids | 128 = 128; none lost, none new, none hidden or shown |
| Elements | 6,778 = 6,778; visible 4,451 = 4,451 |
| The 7 tabs' text after opening each | identical |
| Chart terminal: every element's visual computed style (chart pane, TradingView table, plan strip, footprint, right panel) | 694 elements, 0 differing, dark and light |
| Heights above the chart | identical; `--chart-top` 111 px in both |
| Phone upright and sideways: layout, gauge place | identical |
| Phone: vertical swipe on the chart scrolls the page, not the chart | both |
| Phone: sideways swipe moves the chart, not the page | both |
| Phone: pinch on the chart zooms the chart, not the page | both |
| Phone: pinch outside the chart zooms the page | both |

Result: **PARITY: every item is the same** (exit 0).

### A correction to the quantum layer's record (15 Dec)

That record said a transparent body background changed the phone pinch outside the chart, from page zoom 0.913 to 0.557.

- In that container the number was stable for each version, and the difference followed the background attachment.
- In this container the same synthetic pinch varies from run to run on **both** the old and the new site: 0.557, 0.67, 0.712 and 0.913 were all measured on each.

So the exact zoom a synthetic pinch reaches is timing noise from the simulated touch events, not something the CSS controls. What a person experiences, that a pinch outside the chart zooms the page, held in every run.

`site_parity.mjs` now compares the gestures by behaviour and still prints the raw numbers. The body keeps the old site's fixed background image anyway, the same mechanism as before, so page painting and touch handling work as they did.

### Tests

- `tests/test_site_terminal.py`: 9 tests. They check:
  - the layer stays out of the terminal and the right panel;
  - root chart tokens are unchanged and lifts are scoped;
  - the layer is flat: no glow, glass or shadow, 2 px corners;
  - the body keeps its fixed background image;
  - no endless animation runs except the loading skeleton, and reduced motion stops it;
  - every text token clears 4.5:1 on the panel, the title bar and the hover surface in both themes; the header and footer sit on the panel;
  - the open tab's text on gold, and the band's solid blocks, clear 4.5:1;
  - the light system setting matches the toggle;
  - the side column reads left to right.
- `audit/tools/terminal_mutation.py`: breaks each promise on a scratch copy. 25 of 25 mutants are killed.
- `audit/tools/webview_css.py --check`: OK.
- Full suite and the protected-files check: see the pull request.

## Accessibility

### Contrast

WCAG ratio; small text needs 4.5:1.

| Surface | text | muted | dim* | bull | bear | warn | accent* | info |
|---|---|---|---|---|---|---|---|---|
| dark panel `#0e1117` | 15.8 | 6.3 | 5.2 | 6.6 | 5.7 | 8.8 | 9.7 | 6.0 |
| dark title bar `#131823` | 14.9 | 5.9 | 4.9 | 6.2 | 5.4 | 8.2 | 9.1 | 5.6 |
| dark hover `#151b26` | — | 5.7 | 4.8 | — | 5.2 | — | — | 5.5 |
| light panel `#ffffff` | 17.9 | 5.8 | 4.9 | 5.3 | 5.0 | 5.3 | 4.9 | 4.9 |
| light title bar / hover `#f7f8fa` | 16.8 | 5.5 | 4.6 | 5.0 | 4.7 | 5.0 | 4.6 | 4.6 |

\* the lifted values inside the panels. The test checks every cell of this grid, including the hover cells marked —.

### Other contrast checks

| Element | Ratio |
|---|---|
| The open tab, dark: `#1b1405` on gold `#e0b44c` | 9.4 |
| The open tab, light: white on `#946900` | 4.9 |
| The band's solid blocks: `#07090d` on amber | 10.3 |
| The band's solid blocks: on green | 9.2 |
| The band's solid blocks: on red | 6.6 |
| The header's dim text on the dark panel | 4.55 (it was 4.28 on the old header) |

### Other accessibility points

- Colour is never the only signal: every state carries its word (WAIT, NO TRADE, BUY, SELL).
- Keyboard focus outside the terminal: a 2 px gold ring.
- `prefers-reduced-motion` stops the skeleton shimmer and the transitions.
- No ARIA, role or label changed.

## Performance

Measured in Chromium at 1600 × 1000: the median of 5 runs, after a 6 s settle; main-thread time from CDP `Performance.getMetrics`.

| | Before (`main`) | After |
|---|---|---|
| Load: style recalculation | 70 ms | 71 ms |
| Load: layout | 149 ms | 137 ms |
| Load: all main-thread tasks | 753 ms | 684 ms |
| 60-step scroll: style recalculation | 1 ms | 1 ms |
| 60-step scroll: all main-thread tasks | 382 ms | 347 ms |
| `style.css` | 86,063 B (18,848 B gzip -9) | 95,766 B (21,486 B gzip -9): +2.6 KB over the wire |

Load and scroll are the same within run-to-run noise.

Design choices behind these numbers:
- No `backdrop-filter`, shadow, glow or gradient on any panel.
- No endless animation outside a loading state.
- Transitions only on colour and background, so no reflow.

## Files

| File | Change |
|---|---|
| `site/style.css` | the Terminal layer, inserted before the phone sizes block. `?view=phone` still wins where it sets a size. |
| `tests/test_site_terminal.py` | the layer's promises, statically |
| `audit/tools/terminal_mutation.py` | mutation test of `tests/test_site_terminal.py` |
| `audit/tools/site_parity.mjs` | rendered parity, old vs new copy of `site/`; gestures compared by behaviour |
| `docs/design/TERMINAL_DESIGN_SYSTEM.md` | this document |
| `docs/DECISION_LOG.md`, `docs/PLATFORM.md`, `CLAUDE.md` | the record |
| `tests/test_site_quantum.py`, `audit/tools/quantum_mutation.py`, `docs/design/QUANTUM_DESIGN_SYSTEM.md` | removed with the superseded quantum layer (never merged) |

**Unchanged:**
- `site/app.js`, `site/bbg.js`, `site/index.html`;
- every engine file, the freeze key, the Pine artefacts, the relay, the fast lane;
- alerts.

## Second step: sideways phone, Focus, macro rows, decision card, folds (16 Dec 2026)

**Request (operator, 16 Dec 2026):** "further slim the right panel and enhance the size of chart for more better view on mobile screen while showing it horizontal ... change the shape of indicators of macro". After the review of the editor's advice, the operator said: "Yes, build them and send the pictures".

It is display only:
- no value is computed, no element is removed, and no probability is added;
- the engine, the alerts, the freeze key and the Pine files are untouched.

The new rules sit in their own block after the phone sizes in `site/style.css`, so the terminal layer's own promises above still hold, including "never touches `.rpanel` internals".

### What changed

| # | Item | Where it applies | What it does |
|---|---|---|---|
| 1 | Slimmer right panel, header scrolls away | touch screen held sideways only (`hover: none`, `pointer: coarse`, landscape); the PC and `?view=phone` are unchanged | Right panel 300 → **230 px**, with every column kept and tighter rows. The narrowest column keeps at least 3.6 px (about 8 %) spare width, measured with Inter. The header scrolls away instead of staying pinned, and the chart grows by its height. |
| 2 | **Focus** button in the toolbar | everywhere | Hides the right panel and the top strip; the chart takes the full width. One tap restores both. The choice is remembered with the other toolbar toggles, and the Watchlist toggle keeps its own state underneath. |
| 3 | Macro drivers as rows | everywhere | One row per instrument, as a TradingView watchlist: name and source, value and change, the 2-day line, a "supports gold ▲ / ▼" chip, and r vs gold. Ordered by \|r\| (strongest first), then the daily series, then the instruments without data. Every value of the former tiles stays. |
| 4 | Decision card | everywhere | Bias / Trigger / Invalidation / Why, from values the page already publishes. **With no signal**, the trigger is the plan card's if-then levels and says "levels to watch, not a signal"; the invalidation is the stop distance the plan card states. **With a signal**, they are the entry and the engine stop. The Why row holds the first line of the reasoning; the 7 conditions are one tap away ("Full reasoning"). |
| 5 | Folding sections | everywhere | Macro drivers, Calendar & news and the right panel's Performance fold on a tap. They are open by default, and the choice is remembered on the device. |

### Measured

The same test data was used for the old and the new version.

**Phone held sideways (Android, 915 × 412):**

| | Before | After |
|---|---|---|
| Chart | 1,286 × 609 px | 1,356 × 644 px (+5 % wide, +6 % tall), reaching the bottom edge |
| Chart with Focus | — | 1,586 × 669 px (+23 % wide) |
| Right panel | 300 px | 230 px (0 with Focus) |

**PC:**

| | Before | After |
|---|---|---|
| Macro block | 543 px | 357 px (−34 %); about 383 px (−29 %) when all 11 feeds are live, at 28 px a row |
| Decision card, ranging market | 314 px | 403 px (+89: the Trigger and Invalidation rows) |
| Decision card, WAIT missing two conditions | 513 px | 413 px (−100) |
| Decision card, BUY signal | 457 px | 341 px (−116) |
| Right panel | 300 px | 300 px (unchanged) |

**Information parity:** `audit/tools/site_content_parity.mjs`, old main (c80af942f) against new, every tab opened.

| Check | Result |
|---|---|
| Words and numbers of the old page still present | all 25,197 |
| Element ids | 128 = 128; none lost or hidden |
| Chart terminal computed styles | 4 differences, all intended: the Focus button (which shifts the Fit button's position) and the Performance fold arrow |

Result: **CONTENT PARITY passed.**

**Rendered parity:** `audit/tools/site_parity.mjs`.
- Same: the 7 tabs, the heights above the chart on the PC, and every phone gesture's behaviour, upright and sideways.
- Different, as intended: the page text (+201 characters: the card's labels and values, Focus and the fold arrows) and the toolbar's new button.

**Decision card in states the test data does not hold**, checked by patching the data in the browser:

| State | Trigger | Invalidation | Why | Behind "Full reasoning" |
|---|---|---|---|---|
| WAIT missing two conditions | the if-then levels | the stop distance | "A long still needs: London or New York hours; A trigger candle …" | the 7 conditions |
| BUY signal | "▲ BUY · entry 3660.29" | "SL 3656.42 · engine stop · Swing" | "7 of 7 met" | the 7 conditions |

No script errors in either state.

**Tests:**
- `tests/test_site_sideways.py`: 5 tests (sideways rules, Focus, the macro order, the decision card's sources, the folds).
- A mutation run of those tests killed 14 of 14 mutants, including "the card adds a probability" and "the sideways rule leaks to `?view=phone`".
- `tests/test_site_phone.py`: its phone-block test now reads the phone block only, up to the next section marker.
