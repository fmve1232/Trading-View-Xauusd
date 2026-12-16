"""The terminal layer, Bloomberg style, in site/style.css (operator 2026-12-16: "make it more professional, more ultra
modern, Bloomberg style with the latest visuals so that it should not look like messy, but don't compromise on any
feature").

The layer restyles what is already on the page and nothing else. These tests hold the promises it makes:
- it stays out of the chart pane, the TradingView table, the plan strip, the sub-chart and the right panel (operator
  2026-12-09 / 2026-12-01: they keep their TradingView look); the terminal itself only gets a frame;
- the colour tokens the chart reads stay unchanged at the root (the chart reads them there through getComputedStyle on
  <html>); the only token lifts are scoped to the panels below the terminal;
- it is flat: no glow, no glass, no text shadow, square corners (one 2 px radius token);
- the body keeps a fixed background image, the same mechanism as the site had before, so page painting and touch
  handling work as they did (on one machine a scroll attachment changed a synthetic pinch outside the chart; on another
  that measurement varies run to run on both versions, so the parity tool compares gestures by behaviour);
- no endless animation runs except the loading skeleton (which disappears with the data), and reduced motion turns it off;
- every text token clears WCAG AA 4.5:1 on the panel, its title bar and the hover surface in both themes, and so do the
  gold function key (the open tab) and the band's solid decision block;
- the side column's values read left to right.
Display only. The rendered parity (text, ids, visibility, tabs, the terminal's computed styles, heights, phone gestures)
is checked in Chromium by audit/tools/site_parity.mjs, recorded in docs/design/TERMINAL_DESIGN_SYSTEM.md."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "/* ═══ Terminal layer"
END = "/* ═══ Phone sizes inside the web view"
CHART_TOKENS = ("--bull", "--bear", "--text", "--muted", "--dim", "--line", "--grid", "--card", "--card-2", "--accent", "--tv-bg")
SCOPE = ":is(.layout, #tabs, .tab, footer)"
TEXT = ("--text", "--muted", "--dim", "--bull", "--bear", "--warn", "--accent", "--info")


def _css():
    with open(os.path.join(ROOT, "site", "style.css"), encoding="utf-8") as f:
        return f.read()


def _layer():
    s = _css()
    i, j = s.index(START), s.index(END)
    assert i < j, "the layer sits before the phone sizes, so ?view=phone still wins where it sets a size"
    return s[i:j]


def _rules(css):
    """(selector, body) for every rule, flattening @media blocks; comments removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, start, sel = [], 0, []
    for k, ch in enumerate(css):
        if ch == "{":
            sel.append(css[start:k].strip())
            start = k + 1
        elif ch == "}":
            out.append((sel.pop() if sel else "", css[start:k].strip()))
            start = k + 1
    return [(s, b) for s, b in out if not s.startswith("@") and b]


def _block(css, head):
    i = css.index(head)
    return css[i:css.index("}", i)]


def _tok(block, name):
    m = re.search(r"(?<![\w-])" + re.escape(name) + r":\s*([^;]+);", block)
    return m.group(1).strip() if m else None


def _rgb(v):
    v = v.strip()
    return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))


def _lum(c):
    def lin(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def _ratio(a, b):
    la, lb = _lum(_rgb(a)), _lum(_rgb(b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _themes():
    """(name, root tokens, layer tokens, lifted tokens) for dark and light."""
    s, layer = _css(), _layer()
    return (("dark", _block(s, ":root {"), _block(layer, ":root {"), _block(layer, SCOPE + " {")),
            ("light", _block(s, ':root[data-theme="light"] {'), _block(layer, ':root[data-theme="light"] {'),
             _block(layer, ':root[data-theme="light"] ' + SCOPE + " {")))


def test_layer_stays_out_of_the_terminal_and_the_right_panel():
    banned = re.compile(r"tv-pane|tvdash|tvplan|subchart|rpanel|#rp-|\.rp-|#brief|#chart\b|#toolbar|#legend|fpstrip|\.terminal\s+\S")
    for sel, _ in _rules(_layer()):
        assert not banned.search(sel), f"the layer reaches inside the terminal or the right panel: {sel}"
    frame = [b for s, b in _rules(_layer()) if s == ".terminal"]
    assert frame and all(set(re.findall(r"([a-z-]+)\s*:", b)) <= {"border-radius", "border-color", "box-shadow"} for b in frame)


def test_chart_tokens_unchanged_at_the_root():
    for sel, body in _rules(_layer()):
        names = re.findall(r"(--[a-z0-9-]+)\s*:", body)
        if re.fullmatch(r":root(\[data-theme=\"(light|dark)\"\])?|:root:not\(\[data-theme=\"dark\"\]\)", sel):
            assert all(n.startswith("--bb-") for n in names), f"{sel} redefines a chart token: {names}"
        lifted = [n for n in names if n in CHART_TOKENS]
        if lifted:
            assert sel.endswith(SCOPE), f"{sel} lifts {lifted} outside the panels below the terminal"
            assert set(lifted) <= {"--dim", "--accent"}


def test_flat_no_glow_no_glass_square_corners():
    for sel, body in _rules(_layer()):
        assert "backdrop-filter" not in body, f"{sel}: no glass"
        assert "text-shadow" not in body, f"{sel}: no glow on text"
        for v in re.findall(r"(?:^|;)\s*box-shadow\s*:\s*([^;]+)", body):
            assert v.strip() == "none", f"{sel}: box-shadow {v} (the layer only removes shadows)"
        for v in re.findall(r"(?:^|;)\s*border-radius\s*:\s*([^;]+)", body):
            assert v.strip() in ("0", "var(--bb-radius)"), f"{sel}: border-radius {v}"
    for _, _, q, _ in _themes():
        if _tok(q, "--bb-radius"):
            assert _tok(q, "--bb-radius") == "2px"


def test_body_keeps_a_fixed_background_image():
    body = [b for s, b in _rules(_layer()) if s == "body"]
    assert body, "the layer sets the backdrop on the body"
    assert all("background-attachment: fixed" in b and "gradient(" in b for b in body), \
        "keep the old site's fixed background image (page painting and touch handling as before)"
    assert not [s for s, _ in _rules(_layer()) if s.startswith("body::")], "no fixed pseudo-element layer over the page"


def test_no_endless_animation_but_the_loading_skeleton():
    anim = [(s, b) for s, b in _rules(_layer())
            if any(v.strip() != "none" for v in re.findall(r"(?:^|;)\s*animation\s*:\s*([^;]+)", b))]
    assert [s for s, _ in anim] == [".layout .spinner"], anim
    layer = _layer()
    m = layer.index("@media (prefers-reduced-motion: reduce)")
    assert ".layout .spinner { animation: none; }" in layer[m:]


def test_text_contrast_on_panel_bar_and_hover():
    for name, root, q, lift in _themes():
        for surf in ("--bb-panel", "--bb-bar", "--bb-hover"):
            bg = _tok(q, surf)
            for t in TEXT:
                v = _tok(lift, t) or _tok(root, t)
                r = _ratio(v, bg)
                assert r >= 4.5, f"{name}: {t} {v} is {r:.2f}:1 on {surf} {bg}"
            # the header uses the root tokens on the panel colour
            for t in ("--muted", "--dim"):
                assert _ratio(_tok(root, t), _tok(q, "--bb-panel")) >= 4.5, f"{name}: header {t}"
        # the open tab: the gold function key
        key = _tok(lift, "--accent") or _tok(root, "--accent")
        assert _ratio(_tok(root, "--accent-ink"), key) >= 4.5, f"{name}: the open tab's text on gold"
    rules = dict(_rules(_layer()))
    assert "color: var(--accent-ink)" in rules[".tabs button.active"] and "background: var(--accent)" in rules[".tabs button.active"]
    for sel in ("header.top", "footer"):
        assert "background: var(--bb-panel)" in rules[sel], f"{sel} sits on the panel colour (its text is checked there)"


def test_band_decision_block_contrast():
    band = _block(_css(), ".bbg {")
    for state in ("--t-amb", "--t-bull", "--t-bear"):
        assert _ratio(_tok(band, "--t-bg"), _tok(band, state)) >= 4.5, state
    layer = _layer()
    for c, state in (("nt", "--t-amb"), ("amb", "--t-amb"), ("bull", "--t-bull"), ("bear", "--t-bear")):
        rule = [b for s, b in _rules(layer) if f".bbg-final.{c}" in s]
        assert rule and f"background: var({state})" in rule[0] and "color: var(--t-bg)" in rule[0], c


def test_light_system_setting_matches_the_toggle():
    layer = _layer()
    toggle = _block(layer, ':root[data-theme="light"] {')
    m = layer.index("@media (prefers-color-scheme: light)")
    system = _block(layer[m:], ':root:not([data-theme="dark"]) {')
    for n in re.findall(r"(--bb-[a-z0-9-]+)\s*:", toggle):
        assert _tok(system, n) == _tok(toggle, n), n
    lift_toggle = _block(layer, ':root[data-theme="light"] ' + SCOPE + " {")
    m2 = layer.index("@media (prefers-color-scheme: light)", layer.index(lift_toggle))
    lift_system = _block(layer[m2:], ':root:not([data-theme="dark"]) ' + SCOPE + " {")
    for n in ("--dim", "--accent"):
        assert _tok(lift_system, n) == _tok(lift_toggle, n), n


def test_side_values_read_left_to_right():
    assert any(s == ".side .kv > div:nth-child(even)" and "text-align: left" in b for s, b in _rules(_layer()))
