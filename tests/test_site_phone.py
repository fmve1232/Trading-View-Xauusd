"""Phones get the same web layout as the PC (operator 2026-12-15, with screenshots of the phone: "make the layout similar
to the web layout, as I will zoom in if required, or use horizontal as per my requirement"), 1600 px wide; the gold
sentiment gauge sits with the live price ("move the gauge along with the live price").

The phone sizes of 2026-12-14 (operator: "The layout is ok so please dont revert it back to mobile"; "Sqeez right columns
and give necessary information only, slim the width and add the size in main chart & header with optimised cell & text
size") are kept, on request only (?view=phone): the page drawn 1200 px wide, larger header, dashboard and chart text, a slim
right panel (the brief moves under the chart), the dashboard stacked above the chart. On every touch screen a finger
scrolls the page up and down over the chart and moves or pinches the chart. Display only.
The header script is run in Node here; the layout on an emulated phone upright and sideways, the swipe, the pinch on and
off the chart and the gauge's place were checked in Chromium (docs/DECISION_LOG.md 2026-12-15)."""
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
def test_every_device_gets_the_1600_px_web_layout_and_the_phone_sizes_only_on_request():
    phone = {"cls": ["phone", "web-view"], "content": "width=1200"}
    desk = {"cls": ["web-view"], "content": "width=1600"}
    assert _run(True, 412, 915) == desk                       # a phone held upright: the PC's layout
    assert _run(True, 915, 412) == desk                       # the same phone sideways (the operator's view)
    assert _run(False, 1600, 900) == desk                     # a PC with a mouse
    assert _run(True, 800, 1280) == desk                      # a tablet
    assert _run(True, 412, 915, "?view=desktop") == desk
    assert _run(True, 412, 915, "?view=phone") == phone       # the phone sizes of 2026-12-14, asked for
    assert _run(True, 412, 915, "?x=1&view=phone") == phone
    assert _run(False, 1600, 900, "?view=phone") == phone
    assert _run(True, 412, 915, "?view=phones") == desk


def test_the_web_view_stays_on_every_device():
    html = _read("site", "index.html")
    assert '<html lang="en" class="web-view">' in html and '<meta name="viewport" content="width=1600">' in html
    css = _read("site", "style.css")
    assert "html.web-view body { min-width: 1600px; }" in css
    assert "html.web-view.phone body { min-width: 1200px; }" in css


def test_phone_rules_slim_panel_larger_text_stacked_dashboard_free_scrolling():
    css = _read("site", "style.css")
    i = css.index("/* ═══ Phone sizes inside the web view")
    block = css[i:css.find("/* ═══", i + 1) if css.find("/* ═══", i + 1) > 0 else len(css)]   # the phone block only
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
    # the phone sizes (?view=phone) move the brief whole to the top of the column under the chart; the gauge stays with
    # the live price
    mv = js[js.index("(function moveBriefOnPhone() {"):]
    mv = mv[:mv.index("})();")]
    assert "if (!PHONE) return;" in mv and "box.append(brief);" in mv and "col.prepend(box);" in mv and "gsw" not in mv
    # the lines the slim panel hides stay in the hover titles
    assert 'title="Gold and macro, display only. Change from the last daily close (17:00 New York)' in js
    assert '<div class="rp-sym" title="Commodity · Spot">' in js


def test_the_gauge_sits_with_the_live_price():
    js = _read("site", "app.js")
    rp = js[js.index("function renderRPanel() {"):]
    rp = rp[:rp.index("\n}\n") + 3]
    # its slot follows the price, the change and the market status, before the futures line and everything else
    i_px, i_chg, i_mkt = rp.index('<span id="rp-px"'), rp.index('<div id="rp-chg"'), rp.index('<div id="rp-mkt"')
    i_slot, i_fut, i_vol = rp.index('<div id="rp-gs-slot"></div>'), rp.index('<div id="rp-fut"'), rp.index("${vol}")
    assert i_px < i_chg < i_mkt < i_slot < i_fut < i_vol
    # the same node is lifted out before the panel's HTML is rewritten and put into the slot after: its renderer
    # (renderGoldArrows, by id) and its open details stay
    assert rp.index("if (gsw && el.contains(gsw)) gsw.remove();") < rp.index("el.innerHTML = ") < rp.index("if (slot && gsw) slot.replaceWith(gsw);")
    html = _read("site", "index.html")
    assert html.count('class="rp-gsw"') == 1 and html.count('id="gold-arrows"') == 1
    css = _read("site", "style.css")
    assert "#rp-top .rp-gsw .gs-overall { flex-direction: row;" in css and "#rp-top .rp-gsw .gs-gauge { width: 118px; }" in css


@node
def test_the_macro_key_fills_the_last_row_of_tiles():
    js = _read("site", "app.js")
    f = js[js.index("function mpKeyFill() {"):]
    f = f[:f.index("\n}\n") + 2]
    assert "mpKeyFill();\n  updRPanelWatch();" in js and 'id="mp-key"' in js
    out = []
    for cols, n in ((3, 11), (3, 12), (3, 10), (2, 11), (3, 0)):
        run = f"""
const k = {{ style: {{}}, classList: {{ on: null, toggle(c, v) {{ this.on = v; }} }} }};
const el = {{ querySelectorAll: () => ({{ length: {n} }}) }};
const $ = (s) => (s === "#macro-panel" ? el : k);
const getComputedStyle = () => ({{ gridTemplateColumns: {json.dumps(" ".join(["100px"] * cols))} }});
{f}
mpKeyFill(); console.log(JSON.stringify([k.style.gridColumn, k.classList.on]));"""
        out.append(json.loads(subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True).stdout))
    assert out == [["span 1", True], ["span 3", False], ["span 2", True], ["span 1", True], ["span 3", False]]


def test_space_audit_side_column_and_key_value_lists():
    css = _read("site", "style.css")
    # 440 px (was 360): 42,000 px of side content measured wrapped in 360 px, 21 % less at 440 (DECISION_LOG 2026-12-15)
    assert ".layout { display: grid; grid-template-columns: minmax(0, 1fr) 440px;" in css
    assert ".side .kv { grid-template-columns: fit-content(40%) minmax(0, 1fr); }" in css
