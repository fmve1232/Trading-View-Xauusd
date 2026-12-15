# Quantum design layer (15 Dec 2026)

**Request (operator, 15 Dec 2026):** "Improve website without compromising on features", with the "Quantum Hi-Tech" brief:
- zero feature loss;
- a deep dark quantum palette (cyan / violet / emerald / rose / amber);
- visual hierarchy, a card system and a decision status component;
- modern tabs, micro-interactions and loading skeletons;
- accessibility and performance.

**What was built:** one block of CSS at the end of `site/style.css`, the "Quantum layer". It restyles what is already on the page:
- no element is added, removed or hidden;
- no text changes;
- no JavaScript changes (`site/app.js` and `site/bbg.js` are untouched).

It is display only:
- no value, signal, score, alert, engine file or freeze key changes;
- the Pine files are untouched.

**Constraints kept from earlier operator decisions:**

| Decision | What the layer does |
|---|---|
| 1 Dec / 9 Dec: the chart pane, the TradingView table and the TradingView-style right panel keep their look | It never touches `.tv-pane`, `.tvdash`, `.tvplan`, `#subchart` or `.rpanel` internals. The terminal only gets a frame (radius, border colour, shadow). |
| 15 Dec: phones keep the PC's 1600 px web layout | It keeps every width rule in web-view form (`audit/tools/webview_css.py --check`). It changes no size the phone layout depends on. Every phone gesture measures the same as before. |
| The chart reads its colours from `<html>` (`site/app.js` `css()`) | `--bull`, `--bear`, `--text`, `--muted`, `--dim`, `--line`, `--grid`, `--card`, `--card-2`, `--accent` and `--tv-bg` are unchanged at the root. |

**Layout:** this is a restyle, not a restructure. The layout stays as the operator set it on 14 and 15 Dec: the phone web layout, and the space audit of 15 Dec (`docs/audit/SPACE_AUDIT_2026-12-15.md`, PR #177). The brief's first rule is zero feature loss, so no block moves.

## 1. Design tokens

### New tokens

All new tokens are prefixed `--q-`. They live in the layer's `:root` blocks.

| Token | Dark | Light | Use |
|---|---|---|---|
| `--q-bg` | `#070a10` deep navy | `#edf1f6` | the page backdrop |
| `--q-surface` | `rgba(16,22,33,.78)` | `rgba(255,255,255,.90)` | card body, tab bar, macro tiles |
| `--q-surface-2` | `rgba(24,31,46,.86)` | `#f7f9fc` | card top, open tab, table head, hover |
| `--q-border` / `--q-border-hi` | slate at 13 % / 26 % | ink at 10 % / 20 % | hairlines; the hover hairline |
| `--q-cyan` | `#38d6f5` | `#0284c7` | the quantum accent: card markers, open tab, focus ring, neutral decision |
| `--q-violet` | `#a78bfa` | `#7c3aed` | the second accent: research cards (H2, H3, H5) and gradients |
| `--q-grad` | cyan → violet | same | header hairline, card markers |
| `--q-glow-a` / `--q-glow-b` | cyan 7 % / violet 6 % | 6 % / 5 % | the two faint light sources on the backdrop |
| `--q-radius` / `--q-radius-sm` | 10 px / 7 px | same | cards and terminal / band and cells |
| `--q-shadow` | inset highlight + one soft drop | lighter | every raised surface |
| `--q-ease` | `cubic-bezier(.2,.7,.2,1)` | same | every transition |

### State colours

The emerald / rose / amber of the brief are the site's existing state tokens, kept as they are:

| State | Token | Shown as |
|---|---|---|
| BUY | `--bull` | emerald |
| SELL | `--bear` | rose |
| WAIT / NO TRADE / RISK | `--warn` | amber |

The gold brand accent `--accent` is kept.

### Contrast lift

Inside the cards below the terminal (`.layout`, `#tabs`, `.tab`, `footer`), two tokens are lifted just enough to clear WCAG AA:

| Theme | Token | Root value | Value in the cards |
|---|---|---|---|
| Dark | `--dim` | `#737d8f` | `#7d879a` |
| Light | `--dim` | `#6b7484` | `#687182` |
| Light | `--accent` | `#9a6d00` | `#946900` |

The chart, the terminal and the right panel keep the root values.

## 2. Type and spacing

- The font families are unchanged: `--sans` and `--mono`.
- The decision label is the page's one large word: 36 px, weight 800, letter-spacing 0.06 em.
- Card titles keep their size, with letter-spacing raised to 0.12 em.
- Every other font size is unchanged, including the 14 Dec phone sizes under `?view=phone`.
- Spacing is unchanged, except the tab bar's new 4 px inner padding. Its margins stay 18 px above and 12 px below.

## 3. Components (before → after)

| Component | Before | After |
|---|---|---|
| Backdrop | flat graphite with one gold glow | deep navy with a faint cyan glow (top left) and a violet one (top right). It is still the body's own fixed background (§6). |
| Header | near-opaque card colour, gold underline | glass (82 % backdrop, 12 px blur), a cyan → violet hairline under it, glow on the logo, pill-shaped chips |
| Terminal band (`#bbg`) | the decision word in a thin outlined box with 2 px corners | a **status beacon**: a pill tinted by the engine's state, with a steady glowing dot. Amber = wait / no trade, green = buy, red = sell. |
| Chart terminal | square card | the same insides, framed: 10 px radius, hairline, soft shadow, a 6 % cyan ring |
| Cards | flat card colour | glass gradient (surface-2 → surface), hairline border that brightens on hover, one soft shadow. The title marker is a cyan → violet bar (violet for the research cards). |
| Decision (side column) | card with a 4 px state bar on the left, tinted by state | the **state hero**: a gradient border and glow in the state colour (cyan when neutral), a 2 px state rail on top, the 36 px label with a soft state-coloured glow. The label's own colour is unchanged. |
| Section tabs | text buttons on a hairline; the open one underlined in gold | one segmented glass bar. The open tab is raised, with a cyan baseline. Hover tints cyan. |
| Tables, pills, plan cells, meters, macro tiles, event lists (below the terminal) | card-coloured lines | hairline borders, rounded pills, cyan row hover, tiles that lift on hover |
| Loading (cards below the terminal) | spinning ring | shimmering skeleton line. It disappears when the data arrives. The right panel keeps its ring. |
| Keyboard focus (outside the terminal) | browser default | 2 px cyan ring, 2 px offset |
| Scrollbars (page and the sections below the terminal) | thin, line colour | thin, in the quantum border tone |

Before / after screenshots (same data, 2 Dec 2026 22:31 UTC, 1600 × 1000, dark and light) were sent to the operator with the pull request. The repository keeps no screenshots.

## 4. Verification (measured)

### Rendered parity

Tool: `audit/tools/site_parity.mjs`, old copy of `site/` against new, same data.

| Item | Result |
|---|---|
| Page text (dark, light) | identical, 102,158 characters |
| Element ids | 128 = 128; none lost, none new, none hidden or shown |
| Elements | 6,778 = 6,778; visible 4,451 = 4,451 |
| The 7 tabs' text after opening each | identical |
| Chart terminal: every element's visual computed style (chart pane, TradingView table, plan strip, footprint, right panel) | 694 elements, 0 differing, dark and light |
| Heights above the chart | identical; `--chart-top` 111 px in both |
| Phone upright (412 × 915) and sideways (915 × 412): layout, gauge place, swipe up / sideways on the chart, pinch on / off the chart | identical numbers |

Result: **PARITY: every item is the same** (exit 0). The tool can fail: run against an intermediate build that had a transparent body, it reported the phone gesture difference (exit 1).

### Tests

- `tests/test_site_quantum.py`: 6 tests. They check:
  - the layer stays out of the terminal and the right panel;
  - root chart tokens are unchanged;
  - token lifts are scoped;
  - the body keeps its fixed background;
  - no endless animation runs except the skeleton, and reduced motion turns it off;
  - text contrast is at least 4.5:1;
  - cyan is never used as text.
- `audit/tools/quantum_mutation.py`: breaks each of those promises on a scratch copy. 14 of 14 mutants are killed.
- `audit/tools/webview_css.py --check`: OK.
- Full suite: see the pull request.

### Three faults found during verification and fixed before the PR

1. **The phone pinch outside the chart.**
   - Cause: an early build replaced the body's background with `transparent` to show a fixed glow layer. That also dropped the old `background-attachment: fixed`.
   - Effect: on an emulated phone, a pinch outside the chart then reached page zoom 0.557 instead of 0.913.
   - Isolation: the 56 rules of the layer were bisected down to that one rule, and the cause was confirmed both ways:
     - the old site with a scroll attachment gives 0.557;
     - the new site with the fixed attachment gives 0.913.
   - Fix: the glows are now the body's own fixed background layers. Every gesture measures as before.
2. **A pulsing beacon.**
   - An endless "breathing" dot kept the main thread busy: 8–10 ms of style recalculation in a 60-step scroll, against 0 before.
   - The band redraws its HTML up to once a second while ticks stream, so the pulse would also restart mid-cycle and jerk.
   - Fix: the dot is steady.
3. **A price flash inside the right panel.**
   - It broke the layer's own rule (the right panel keeps its look).
   - It left the colour on until the next tick, so it was not a flash.
   - Fix: removed. `site/app.js` is unchanged.

## 5. Accessibility

### Contrast

WCAG ratio on the card surfaces, composited on the backdrop. Small text needs 4.5:1; borders, markers and focus indicators need 3:1.

| Surface | text | muted | dim* | bull | bear | warn | accent* | info | cyan (non-text) |
|---|---|---|---|---|---|---|---|---|---|
| dark surface | 15.5 | 6.1 | 5.1 | 6.5 | 5.6 | 8.6 | 9.5 | 5.9 | 10.7 |
| dark surface-2 | 14.3 | 5.6 | 4.7 | 5.9 | 5.1 | 7.9 | 8.8 | 5.4 | 9.8 |
| light surface | 17.7 | 5.7 | 4.9 | 5.3 | 4.9 | 5.3 | 4.8 | 4.8 | 4.0 |
| light surface-2 | 17.0 | 5.5 | 4.7 | 5.0 | 4.7 | 5.0 | 4.7 | 4.6 | 3.9 |

\* the lifted values inside the cards (§1).

For comparison, on the old cards the dark `--dim` was 4.28 on `--card` and 3.94 on `--card-2`.

### Other accessibility points

- **Colour is never the only signal.** The beacon and the hero carry the state word (WAIT, NO TRADE, BUY, SELL). The colour repeats it.
- **Cyan and violet are never text** (enforced by the test).
- **Focus:** every control outside the terminal shows a 2 px cyan ring on `:focus-visible`. The terminal keeps its gold.
- **Motion:** `prefers-reduced-motion: reduce` stops the skeleton shimmer and every transition. Nothing else moves.
- **Unchanged:** no ARIA, role or label changed; the DOM is identical.

## 6. Performance

Measured in Chromium at 1600 × 1000: the median of 5 runs, after a 6 s settle; main-thread time from CDP `Performance.getMetrics`.

| | Before | After |
|---|---|---|
| Load: style recalculation | 60 ms | 70 ms |
| Load: layout | 142 ms | 126 ms |
| Load: all main-thread tasks | 681 ms | 691 ms |
| 60-step scroll: style recalculation | 1 ms | 1 ms |
| 60-step scroll: all main-thread tasks | 245 ms | 258 ms (≈ 0.2 ms more a step, within run-to-run noise) |
| `style.css` | 86,063 B (18,848 B gzip -9) | 97,626 B (21,807 B gzip -9): +2.9 KB over the wire |

Design choices behind these numbers:
- One `backdrop-filter`, on the sticky header only.
- No endless animation outside a loading state.
- Transitions only on colour, background and shadow: no layout properties, so no reflow.
- The body background kept its fixed attachment, as before (§4, fault 1).

## 7. Files

| File | Change |
|---|---|
| `site/style.css` | the Quantum layer, inserted before the phone sizes block. `?view=phone` still wins where it sets a size. |
| `tests/test_site_quantum.py` | the layer's promises, statically |
| `audit/tools/site_parity.mjs` | rendered parity, old vs new copy of `site/` (features, terminal styles, heights, phone gestures) |
| `audit/tools/quantum_mutation.py` | mutation test of `tests/test_site_quantum.py` |
| `docs/design/QUANTUM_DESIGN_SYSTEM.md` | this document |
| `docs/DECISION_LOG.md`, `docs/PLATFORM.md`, `CLAUDE.md` | the record |

**Unchanged:**
- `site/app.js`, `site/bbg.js`, `site/index.html`;
- every engine file, the freeze key, the Pine artefacts, the relay, the fast lane;
- alerts.
