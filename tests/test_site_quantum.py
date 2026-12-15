"""The quantum design layer in site/style.css (operator 2026-12-15: "Improve website without compromising on features").

The layer restyles what is already on the page and nothing else. These tests hold the promises it makes:
- it stays out of the chart pane, the TradingView table, the plan strip, the sub-chart and the right panel (operator
  2026-12-09 / 2026-12-01: they keep their TradingView look);
- the colour tokens the chart reads stay unchanged at the root (the chart reads them there through getComputedStyle on
  <html>); the only token lifts are scoped to the cards below the terminal;
- the body keeps its fixed background: the attachment decides how a phone's pinch outside the chart is handled (measured
  with audit/tools/site_parity.mjs: a scroll attachment changes the zoom a pinch reaches);
- no endless animation runs except the loading skeleton (which disappears with the data), and reduced motion turns it off;
- every text token clears WCAG AA 4.5:1 on both card surfaces in both themes, and the quantum cyan, used only for
  borders, markers and the focus ring, clears 3:1.
Display only. The rendered parity (text, ids, visibility, tabs, the terminal's computed styles, heights, phone gestures)
is checked in Chromium by audit/tools/site_parity.mjs, recorded in docs/design/QUANTUM_DESIGN_SYSTEM.md."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "/* ═══ Quantum layer"
END = "/* ═══ Phone sizes inside the web view"
CHART_TOKENS = ("--bull", "--bear", "--text", "--muted", "--dim", "--line", "--grid", "--card", "--card-2", "--accent", "--tv-bg")
SCOPE = ":is(.layout, #tabs, .tab, footer)"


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
    out, depth, start, sel = [], 0, 0, []
    for k, ch in enumerate(css):
        if ch == "{":
            sel.append(css[start:k].strip())
            depth += 1
            start = k + 1
        elif ch == "}":
            depth -= 1
            out.append((sel.pop() if sel else "", css[start:k].strip()))
            start = k + 1
    return [(s, b) for s, b in out if not s.startswith("@") and b]


def _block(css, head):
    i = css.index(head)
    return css[i:css.index("}", i)]


def _tok(block, name):
    m = re.search(re.escape(name) + r":\s*([^;]+);", block)
    return m.group(1).strip() if m else None


def _rgb(v):
    v = v.strip()
    if v.startswith("#"):
        return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)), 1.0
    m = re.match(r"rgba?\(([^)]+)\)", v)
    p = [float(x) for x in m.group(1).split(",")]
    return tuple(p[:3]), (p[3] if len(p) > 3 else 1.0)


def _over(fg, a, bg):
    return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3))


def _lum(c):
    def lin(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_layer_stays_out_of_the_terminal_and_the_right_panel():
    banned = re.compile(r"tv-pane|tvdash|tvplan|subchart|rpanel|#rp-|\.rp-|#brief|#chart\b|#toolbar|#legend|fpstrip|\.terminal\s+\S")
    for sel, _ in _rules(_layer()):
        assert not banned.search(sel), f"the layer reaches inside the terminal or the right panel: {sel}"
    # the terminal itself is only framed (its own box), never its insides
    frame = [b for s, b in _rules(_layer()) if s == ".terminal"]
    assert frame and all(set(re.findall(r"([a-z-]+)\s*:", b)) <= {"border-radius", "border-color", "box-shadow"} for b in frame)


def test_chart_tokens_unchanged_at_the_root():
    for sel, body in _rules(_layer()):
        names = re.findall(r"(--[a-z0-9-]+)\s*:", body)
        if re.fullmatch(r":root(\[data-theme=\"(light|dark)\"\])?|:root:not\(\[data-theme=\"dark\"\]\)", sel):
            assert all(n.startswith("--q-") for n in names), f"{sel} redefines a chart token: {names}"
        lifted = [n for n in names if n in CHART_TOKENS]
        if lifted:
            assert sel.endswith(SCOPE), f"{sel} lifts {lifted} outside the cards below the terminal"
            assert set(lifted) <= {"--dim", "--accent"}


def test_body_keeps_its_fixed_background():
    body = [b for s, b in _rules(_layer()) if s == "body"]
    assert body, "the layer sets the backdrop on the body"
    assert all("background-attachment: fixed" in b for b in body), "a scroll attachment changes the phone pinch outside the chart"
    assert not [s for s, _ in _rules(_layer()) if s.startswith("body::")], "no fixed pseudo-element layer over the page"


def test_no_endless_animation_but_the_loading_skeleton():
    anim = [(s, b) for s, b in _rules(_layer())
            if any(v.strip() != "none" for v in re.findall(r"(?:^|;)\s*animation\s*:\s*([^;]+)", b))]
    assert [s for s, _ in anim] == [".layout .spinner"], anim
    layer = _layer()
    m = layer.index("@media (prefers-reduced-motion: reduce)")
    assert ".layout .spinner { animation: none; }" in layer[m:]
    assert "@keyframes q-breathe" not in layer, "the band redraws every second; a pulse would restart mid-cycle"


def test_text_contrast_on_the_card_surfaces():
    s, layer = _css(), _layer()
    dark_root, light_root = _block(s, ":root {"), _block(s, ':root[data-theme="light"] {')
    q_dark, q_light = _block(layer, ":root {"), _block(layer, ':root[data-theme="light"] {')
    lifted_dark = _block(layer, SCOPE + " {")
    lifted_light = _block(layer, ':root[data-theme="light"] ' + SCOPE + " {")
    for root, q, lift, cyan_min in ((dark_root, q_dark, lifted_dark, 3.0), (light_root, q_light, lifted_light, 3.0)):
        bg, _ = _rgb(_tok(q, "--q-bg"))
        surfaces = []
        for name in ("--q-surface", "--q-surface-2"):
            c, a = _rgb(_tok(q, name))
            surfaces.append(_over(c, a, bg))
        for t in ("--text", "--muted", "--dim", "--bull", "--bear", "--warn", "--accent", "--info"):
            v = _tok(lift, t) or _tok(root, t)
            for surf in surfaces:
                r = _ratio(_rgb(v)[0], surf)
                assert r >= 4.5, f"{t} {v} is {r:.2f}:1 on a card surface"
        for surf in surfaces:
            assert _ratio(_rgb(_tok(q, "--q-cyan"))[0], surf) >= cyan_min
    # the light override is the same whether chosen by the toggle or by the system setting
    sys_light = layer[layer.index("@media (prefers-color-scheme: light)", layer.index(SCOPE)):]
    assert "--dim: #687182; --accent: #946900;" in sys_light.split("}")[0]


def test_cyan_is_never_a_text_colour():
    for sel, body in _rules(_layer()):
        assert not re.search(r"(^|;)\s*color\s*:\s*var\(--q-(cyan|violet)\)", body), f"{sel}: cyan / violet text is under 4.5:1 in light"
