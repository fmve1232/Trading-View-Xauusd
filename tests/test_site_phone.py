"""Phone sizes inside the web view (operator 2026-12-14: "The layout is ok so please dont revert it back to mobile";
"Sqeez right columns and give necessary information only, slim the width and add the size in main chart & header with
optimised cell & text size"; scrolling up and down over the chart was difficult and a pinch behaved differently).

A phone keeps the desktop layout, drawn 1200 px wide instead of 1600, with larger header, dashboard and chart text, a slim
right panel (the brief and sentiment move under the chart, whole), the dashboard stacked above the chart, and a finger
that scrolls the page vertically and moves or pinches the chart. The PC keeps its 1600 px sizes. Display only.
The header script is run in Node here; the on-screen sizes, the swipe, the pinch and the unchanged desktop pixels were
checked in Chromium (docs/DECISION_LOG.md 2026-12-14)."""
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def _head_script():
    html = _read("site", "index.html")
    i = html.index('<meta name="viewport" content="width=1600">')
    j = html.index("<script>", i)
    k = html.index("</script>", j)
    assert j < html.index('<link rel="stylesheet" href="style.css">'), "decided before the stylesheet paints"
    return html[j + len("<script>"):k]


def _run(pointer_coarse: bool, w: int, h: int, search: str = ""):
    js = f"""
const cls = new Set(["web-view"]); let content = "width=1600";
globalThis.location = {{ search: {json.dumps(search)} }};
globalThis.screen = {{ width: {w}, height: {h} }};
globalThis.matchMedia = (q) => ({{ matches: q === "(pointer: coarse)" ? {str(pointer_coarse).lower()} : false }});
globalThis.document = {{ documentElement: {{ classList: {{ add: (c) => cls.add(c) }} }},
  querySelector: () => ({{ setAttribute: (k, v) => {{ if (k === "content") content = v; }} }}) }};
{_head_script()}
console.log(JSON.stringify({{ cls: [...cls].sort(), content }}));"""
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


@node
def test_a_phone_gets_the_web_layout_1200_px_wide_and_nothing_else_changes():
    phone = {"cls": ["phone", "web-view"], "content": "width=1200"}
    desk = {"cls": ["web-view"], "content": "width=1600"}
    assert _run(True, 412, 915) == phone                      # a phone held upright
    assert _run(True, 915, 412) == phone                      # the same phone sideways (the operator's view)
    assert _run(False, 1600, 900) == desk                     # a PC with a mouse
    assert _run(True, 800, 1280) == desk                      # a tablet keeps the 1600 px sizes
    assert _run(True, 412, 915, "?view=desktop") == desk      # the phone, asked for the PC sizes
    assert _run(True, 412, 915, "?x=1&view=desktop") == desk


def test_the_web_view_stays_on_every_device():
    html = _read("site", "index.html")
    assert '<html lang="en" class="web-view">' in html and '<meta name="viewport" content="width=1600">' in html
    css = _read("site", "style.css")
    assert "html.web-view body { min-width: 1600px; }" in css
    assert "html.web-view.phone body { min-width: 1200px; }" in css


def test_phone_rules_slim_panel_larger_text_stacked_dashboard_free_scrolling():
    css = _read("site", "style.css")
    block = css[css.index("/* ═══ Phone sizes inside the web view"):]
    for rule in ("html.web-view.phone .tv-body { grid-template-columns: minmax(0, 1fr) 210px; }",      # slim right panel
                 "html.phone .rp-cols > :nth-child(3), html.phone .rp-row > :nth-child(3) { display: none; }",
                 "html.phone .tvdash { --tvt-tiny: 13px; --tvt-small: 14px; --tvt-normal: 16.5px; }",   # was 7.5 / 8.5 / 10
                 "html.phone .tvd-cols, html.phone .tvd-strip { grid-template-columns: repeat(5, minmax(0, 1fr));",
                 "html.phone #chart { height: clamp(480px, calc(100vh - 40px), 900px);",
                 "html.web-view.phone header.top { flex-wrap: wrap; position: static;",
                 "html.phone .rp-in, html.phone aside.side, html.phone .scroll, html.phone .fp-bd { overscroll-behavior: auto; }"):
        assert rule in block, rule
    assert "@media" not in block, "no width rule: webview_css.py stays the only source of width behaviour"
    # every phone rule is scoped to the phone, so the PC's styles are untouched
    for sel in re.findall(r"^([^/\s][^{]*)\{", block, re.M):
        assert all(s.strip().startswith(("html.phone", "html.web-view.phone", ".rp-out")) for s in sel.split(",")), sel


def test_app_js_phone_wiring():
    js = _read("site", "app.js")
    assert 'const PHONE = document.documentElement.classList.contains("phone");' in js
    assert 'matchMedia("(pointer: coarse)").matches' in js
    # a finger: up / down scrolls the page, sideways moves the chart, a pinch zooms it; a mouse keeps every gesture
    assert ("handleScroll: TOUCH ? { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false } : true, "
            "handleScale: true,") in js
    assert "fontSize: PHONE ? 13 : 11" in js
    assert "const LK = PHONE ? 1.2 : 1;" in js and "${px * LK * vr}px" in js
    # the brief and the sentiment move whole to the top of the column under the chart, on a phone only
    mv = js[js.index("(function moveBriefOnPhone() {"):]
    mv = mv[:mv.index("})();")]
    assert "if (!PHONE) return;" in mv and 'box.append(brief, gsw);' in mv and "col.prepend(box);" in mv
    # the lines the slim panel hides stay in the hover titles
    assert 'title="Gold and macro, display only. Change from the last daily close (17:00 New York)' in js
    assert '<div class="rp-sym" title="Commodity · Spot">' in js
