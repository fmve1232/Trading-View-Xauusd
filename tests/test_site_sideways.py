"""Sideways phone, Focus, macro rows, decision card and collapsible sections (operator 2026-12-16: "further slim the
right panel and enhance the size of chart for more better view on mobile screen while showing it horizontal ... change
the shape of indicators of macro"; then "Yes, build them and send the pictures"). Display only.

What these tests hold:
- a touch screen held sideways gets a 230 px right panel (was 300) with every column kept and a header that scrolls away;
  the PC and ?view=phone keep their own rules; nothing in that block hides anything;
- Focus hides only the right panel and the top strip, is remembered with the other toolbar toggles, and is undone by
  one tap; the Watchlist toggle keeps its own state underneath;
- the macro drivers are one row per instrument, ordered by |r| (strongest first), then daily series, then the ones
  without data; the order is a pure sort (no instrument added or dropped);
- the decision card's Trigger and Invalidation read only values the page already publishes (the signal's entry and
  stop, or the plan card's if-then levels and stop distance) and say "levels to watch, not a signal" when there is no
  signal; the full reasoning is one tap away; no probability is added;
- Macro drivers, Calendar & news and Performance fold on a tap, are open by default and remember their state.
The rendered information parity (no word, number or id lost; the chart terminal unchanged but for the Focus button and
the fold arrow) is checked in Chromium by audit/tools/site_content_parity.mjs (docs/design/TERMINAL_DESIGN_SYSTEM.md)."""
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
SIDEWAYS = "@media (hover: none) and (pointer: coarse) and (orientation: landscape) {"


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def _block(s, head):
    i = s.index(head)
    depth, j = 0, i
    for j in range(i, len(s)):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                break
    return s[i:j + 1]


def test_sideways_phone_slims_the_right_panel_and_frees_the_header():
    css = _read("site", "style.css")
    b = _block(css, SIDEWAYS)
    assert "html.web-view:not(.phone) .tv-body { grid-template-columns: minmax(0, 1fr) 230px; }" in b
    assert "html.web-view:not(.phone) .terminal.no-rpanel .tv-body { grid-template-columns: minmax(0, 1fr); }" in b
    assert "html.web-view:not(.phone) header.top { position: relative; }" in b
    assert "calc(100dvh - var(--chart-top, 112px) + var(--hdr-h, 35px))" in b, "the chart grows by the header it no longer keeps"
    sels = re.findall(r"\n\s*([^{}\n]+?)\s*\{", b)[1:]
    assert sels and all(all(x.strip().startswith("html.web-view:not(.phone)") for x in sel.split(",")) for sel in sels), \
        "the PC and ?view=phone are untouched"
    assert "display: none" not in b and "visibility: hidden" not in b, "slimmer, never hidden: every column stays"
    # the PC's own rules are unchanged
    assert "html.web-view .tv-body { grid-template-columns: minmax(0, 1fr) 300px; }" in css
    assert "html.web-view.phone .tv-body { grid-template-columns: minmax(0, 1fr) 210px; }" in css


def test_focus_hides_only_the_right_panel_and_the_top_strip():
    js, css = _read("site", "app.js"), _read("site", "style.css")
    assert '["panel", "Watchlist"], ["focus", "⛶ Focus"]];' in js
    assert 'function showRPanel() { const t = $("#terminal"); if (t) t.classList.toggle("no-rpanel", S.toggles.panel === false || !!S.toggles.focus); }' in js
    assert 'function applyFocus() { document.documentElement.classList.toggle("focus", !!S.toggles.focus); showRPanel(); }' in js
    assert 'if (k === "focus") { applyFocus(); placeDash(); }\n};\napplyFocus();' in js, "applied on load, as last chosen"
    focus_rules = [m for m in re.findall(r"([^{}\n]*html\.focus[^{}]*)\{([^}]*)\}", css)]
    assert focus_rules == [("html.focus #bbg ", " display: none; ")], focus_rules


@node
def test_macro_rows_are_ordered_by_correlation_strength():
    js = _read("site", "app.js")
    i = js.index("  const rank = (it) =>")
    j = js.index("  el.innerHTML = items.map(", i)
    code = js[i:j]
    items = [
        {"key": "A", "ok": True, "corr": 0.02}, {"key": "B", "ok": False}, {"key": "C", "ok": True, "corr": -0.9},
        {"key": "D", "ok": True, "daily": True}, {"key": "E", "ok": True, "corr": None}, {"key": "F", "ok": True, "corr": 0.69},
        {"key": "G", "ok": False}, {"key": "H", "ok": True, "daily": True},
    ]
    run = f"""const isNum = (x) => typeof x === "number" && isFinite(x); const M = {{ items: {json.dumps(items)} }};
{code}
console.log(JSON.stringify(items.map((x) => x.key)));"""
    out = json.loads(subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True).stdout)
    assert out == ["C", "F", "A", "E", "D", "H", "B", "G"]
    assert sorted(out) == sorted(x["key"] for x in items), "a pure sort: nothing added or dropped"
    css = _read("site", "style.css")
    assert ".layout .mgrid { grid-template-columns: minmax(0, 1fr); }" in css


def test_decision_card_reads_only_published_values():
    js = _read("site", "app.js")
    i = js.index("  const sig0 = dec === \"BUY\" || dec === \"SELL\";")
    j = js.index("  $(\"#decision\").className", i)
    code = js[i:j]
    assert "levels to watch, not a signal" in code
    nums = set(re.findall(r"(?:px|f)\(([^)]*)\)", code))
    assert nums == {"p.entry", "pb0.buy.trigger", "pb0.sell.trigger", "p.sl", "pb0.stopD, 2"}, nums
    assert not re.search(r"probab|confiden|%", code), "no probability or confidence is added to the card"
    assert "playbook(D, isNum(lp0) ? lp0 : d.close)" in code, "the same if-then levels as the plan card"
    k = js.index('$("#decision").innerHTML = `', j)
    tpl = js[k:js.index("lastSignalHtml(D);", k)]
    assert '<details class="dwhy"><summary>Full reasoning · the 7 conditions</summary>${whyFull}</details>' in tpl
    assert "<div>Bias</div>" in tpl and "<div>Trigger</div>" in tpl and "<div>Invalidation</div>" in tpl


def test_sections_fold_open_by_default_and_remember():
    html, js, css = _read("site", "index.html"), _read("site", "app.js"), _read("site", "style.css")
    assert 'class="card macro-card fold-open" data-fold="macro"' in html
    assert 'class="card fold-open" id="cal-card" data-fold="calendar"' in html
    assert 'const foldIsOpen = (k) => { try { return localStorage.getItem(foldKey(k)) !== "0"; } catch (e) { return true; } };' in js
    assert 'class="rp-h rp-fold${foldIsOpen("perf") ? "" : " collapsed"}"' in js
    assert '<div class="rp-perf" id="rp-perf"${foldIsOpen("perf") ? "" : " hidden"}></div>' in js
    assert ".card.fold-open.collapsed > :not(.hd) { display: none; }" in css
