"""Web view on every device (operator 2026-12-09: "make the Web view default for mobile and web or any other type as
I'll zoom in or out in mobile if required"). A phone in Chrome's "Desktop site" mode lays the page out about 980 px wide
and can override the page's viewport, so the page itself forces the 1600 px layout: <html class="web-view">, a body at
least 1600 px wide, and every width @media rule in the form audit/tools/webview_css.py writes. Display only."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
import webview_css as wv  # noqa: E402


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def test_page_is_in_web_view():
    html = _read("site", "index.html")
    assert re.search(r'<html lang="en" class="web-view">', html)
    assert '<meta name="viewport" content="width=1600">' in html
    css = _read("site", "style.css")
    assert re.search(r"html\.web-view body \{ min-width: 1600px; \}", css)


def test_style_css_every_width_rule_in_web_view_form():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "audit", "tools", "webview_css.py"),
                        os.path.join(ROOT, "site", "style.css"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    css = _read("site", "style.css")
    assert wv.transform(css) == css                  # already rewritten; the rewrite changes nothing
    kinds = [wv.kind(wv.width_terms(p)) for _, _, _, p in wv.blocks(css) if wv.width_terms(p) is not None]
    assert kinds.count("wide") >= 4 and kinds.count("narrow") >= 30   # the rules the layout depends on are covered


def test_dashboard_overlay_follows_web_view():
    js = _read("site", "app.js")
    # a phone stacks the dashboard above the chart (operator 2026-12-14; tests/test_site_phone.py); elsewhere it floats over it
    assert 'const dashWide = () => !PHONE && (document.documentElement.classList.contains("web-view") || DASH_WIDE.matches);' in js
    body = js[js.index("function placeDash"):js.index("DASH_WIDE.addEventListener")]
    assert "DASH_WIDE.matches" not in body
    assert body.count("dashWide()") == 2


SAMPLE = """a { color: red; }
@media (max-width: 1100px) { .x, :root .y { display: none; } html .z { top: 0; } }
@media (min-width: 1360px) {
  .w { width: 3px;
    height: 4px; }
}
@media (max-width: 4000px) { .k { left: 0; } }
@media (prefers-reduced-motion: reduce) { .m { animation: none; } }
@media (min-width: 700px) and (max-width: 1359px) { .n { gap: 1px; } }
b { color: blue; }
"""


def test_transform_by_hand():
    t = wv.transform(SAMPLE)
    # narrow: every selector gets the NOT prefix, nothing deleted
    assert "html:not(.web-view) .x, :root:not(.web-view) .y { display: none; }" in t
    assert "html:not(.web-view) .z { top: 0; }" in t
    assert "@media (min-width: 700px) and (max-width: 1359px) { html:not(.web-view) .n { gap: 1px; } }" in t
    # wide: original kept without web view, and an unconditional web-view copy right after it, on one line
    assert "html:not(.web-view) .w { width: 3px;" in t
    assert "}\n/* web-view copy */ html.web-view .w { width: 3px; height: 4px; }\n" in t
    # holds at every width up to 1600, and non-width queries: untouched
    assert "@media (max-width: 4000px) { .k { left: 0; } }" in t
    assert "@media (prefers-reduced-motion: reduce) { .m { animation: none; } }" in t
    assert t.startswith("a { color: red; }") and t.endswith("b { color: blue; }\n")
    assert wv.problems(t) == [] and wv.problems(SAMPLE) != []
    assert wv.transform(t) == t                      # idempotent


def test_check_catches_stale_or_missing_copy_and_unprefixed_rule():
    t = wv.transform(SAMPLE)
    stale = t.replace("html:not(.web-view) .w { width: 3px;", "html:not(.web-view) .w { width: 5px;")
    assert any("differs" in p for p in wv.problems(stale))
    assert wv.problems(wv.transform(stale)) == []    # a rewrite brings the copy up to date
    assert "html.web-view .w { width: 5px; height: 4px; }" in wv.transform(stale)
    missing = t.replace("/* web-view copy */ html.web-view .w { width: 3px; height: 4px; }", "")
    assert any("no web-view copy" in p for p in wv.problems(missing))
    bare = t.replace("html:not(.web-view) .z { top: 0; }", "html .z { top: 0; }")
    assert any("html .z applies in web view" in p for p in wv.problems(bare))


def test_kind_by_hand():
    assert wv.kind(wv.width_terms("(max-width: 1100px)")) == "narrow"
    assert wv.kind(wv.width_terms("(max-width: 1599px)")) == "narrow"
    assert wv.kind(wv.width_terms("(max-width: 1600px)")) == "keep"
    assert wv.kind(wv.width_terms("(min-width: 1360px)")) == "wide"
    assert wv.kind(wv.width_terms("(min-width: 1601px)")) == "narrow"
    assert wv.kind(wv.width_terms("(min-width: 700px) and (max-width: 1359px)")) == "narrow"
    assert wv.kind(wv.width_terms("(max-width: 500px), (min-width: 1500px)")) == "wide"
    assert wv.width_terms("(prefers-color-scheme: light)") is None
