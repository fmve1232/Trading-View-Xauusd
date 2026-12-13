"""The chart's right panel (operator 2026-12-09: "Add the right panel with chart box just like TradingView ... and add
gauge here as well"): watchlist, gold details, news, performance, the gold sentiment gauge. The panel's functions run in
Node with stubs and are checked against hand-worked numbers; the rest are template checks. Display only."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def _run(expr):
    s = _read("site", "app.js")
    body = s[s.index("const RP_WATCH = "):s.index("/* ---------- quote header")]
    stubs = """
const isNum = Number.isFinite;
const esc = (x) => String(x);
const fs = (x, d = 2) => (isNum(x) ? (x > 0 ? "+" : "") + x.toFixed(d) : "—");
const S = { macroPanel: null, toggles: {} };
let QUOTE = { p: 3752.88, chg: -6.34, pct: -0.168, closed: false, live: false };
const goldQuote = () => QUOTE;
const liveMacro = () => null;
"""
    js = stubs + body + f"\nconsole.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def test_the_panel_sits_beside_the_chart_in_the_terminal():
    html = _read("site", "index.html")
    term = html[html.index('<section class="terminal"'):html.index('<div class="layout">')]      # the panel nests sections
    assert term.index('class="tv-body"') < term.index('class="tv-main"') < term.index('id="tv-pane"') < term.index('id="rpanel"')
    # operator 2026-12-09 (marked-up screenshot): the market brief and the gold sentiment sit in the panel, after its own
    # part; the gauge card under the chart is gone, its gauge and details are the panel's (moved, nothing dropped)
    panel = term[term.index('id="rpanel"'):]
    assert panel.index('id="rp-top"') < panel.index('id="brief"') < panel.index('id="gold-arrows"')
    assert html.count('id="brief"') == 1 and html.count('id="gold-arrows"') == 1 and "ga-card" not in html
    css = _read("site", "style.css")
    assert ".tv-body { grid-template-columns: minmax(0, 1fr) 300px; }" in css                 # wide: beside the chart
    assert ".rp-in { position: absolute; inset: 0; overflow-y: auto;" in css                 # scrolls; never stretches it
    assert ".terminal.no-rpanel .rpanel { display: none; }" in css


def test_the_watchlist_is_tradingviews_and_gold_uses_the_headers_numbers():
    s = _read("site", "app.js")
    assert 'const RP_WATCH = [["GC1", "GC1!"], ["JPYUSD", "JPYUSD"], ["EURUSD", "EURUSD"], ["US10Y", "US10Y"], ["DXY", "DXY"], ["NAS100", "NAS100"]];' in s
    assert 'const RP_PERF = ["1W", "1M", "3M", "6M", "YTD", "1Y"];' in s
    assert '["panel", "Watchlist"]' in s and "if (S.toggles.panel === undefined) S.toggles.panel = true;" in s
    q = s[s.index("function renderQuote("):s.index("function renderHeader(")]
    assert "goldQuote(D)" in q and "updRPanelGold();" in q          # the header and the panel share one quote
    r = s[s.index("function renderRPanel("):s.index("/* ---------- quote header")]
    assert 'rel="noopener noreferrer nofollow"' in r and "/^https?:\\/\\//.test(u" in r      # publisher links only
    assert 'href="#cal-card"' in r and 'const el = $("#rp-top")' in r      # the panel's own part; brief and gauge follow


@node
def test_performance_tiles_by_hand():
    # price 3752.88; 1W against 3606.78 = +4.05 %; 1M against 4068.69 = -7.76 %; a missing reference reads "—"
    out = _run("""(() => { S.macroPanel = { gold: { perf: { refs: { "1W": { date: "2026-12-01", close: 3606.78 },
      "1M": { date: "2026-11-06", close: 4068.69 }, "3M": null } } } }; return rpPerfHtml({}); })()""")
    assert '<b>+4.05%</b><span>1W</span>' in out and 'class="rp-pf bull"' in out
    assert '<b>-7.76%</b><span>1M</span>' in out and 'class="rp-pf bear"' in out
    for k in ("3M", "6M", "YTD", "1Y"):
        assert f"<b>—</b><span>{k}</span>" in out


@node
def test_volume_and_number_formats():
    assert _run("[kfmt(32149), kfmt(169634), kfmt(1500000), kfmt(512), kfmt(null)]") == ["32.15K", "169.63K", "1.50M", "512", "—"]
    assert _run("[nfmt(3752.88, 2), nfmt(1.085784, 5), nfmt(null, 2)]") == ["3,752.88", "1.08578", "—"]


@node
def test_watchlist_rows_never_fill_a_gap():
    out = _run("""(() => { S.macroPanel = { items: [
      { key: "EURUSD", label: "EUR / USD", symbol: "EURUSD=X", ok: true, last: 1.08578, ref: 1.08743, change: -0.00165, dec: 5 },
      { key: "NAS100", label: "Nasdaq 100 futures", symbol: "NQ=F", ok: false, dec: 2 } ] }; return rpWatchHtml({}); })()""")
    rows = out.split('<div class="rp-row')[1:]
    assert [r.split('<span class="s">')[1].split("<")[0] for r in rows] == ["XAUUSD", "GC1!", "JPYUSD", "EURUSD", "US10Y", "DXY", "NAS100"]
    assert "3,752.88" in rows[0] and "-6.34" in rows[0] and "-0.17%" in rows[0] and " sel" in rows[0].split(">")[0]
    assert "1.08578" in rows[3] and "-0.00165" in rows[3] and "-0.15%" in rows[3]        # no prev_close: the 24 h change
    for r in (rows[1], rows[2], rows[4], rows[5], rows[6]):                               # not published / failed: dashes
        assert r.count(">—<") == 3


@node
def test_change_is_from_the_last_daily_close_like_tradingview():
    # DXY 104.74 now, 104.85 at the last 17:00 New York close (and 104.60 24 h ago): -0.11, -0.10 %
    out = _run("""(() => { S.macroPanel = { items: [
      { key: "DXY", label: "US Dollar Index", symbol: "DX-Y.NYB", ok: true, last: 104.74, ref: 104.60, change: 0.14,
        prev_close: 104.85, prev_close_t: 1, dec: 2 },
      { key: "GC1", label: "Gold futures (COMEX)", symbol: "GC=F", ok: true, last: 3776.70, ref: 3770, change: 6.7,
        prev_close: 3764.40, prev_close_t: 1, dec: 2 } ] };
      return [rpWatchHtml({}), rpFutHtml({})]; })()""")
    rows = out[0].split('<div class="rp-row')[1:]
    assert "104.74" in rows[5] and "-0.11" in rows[5] and "-0.10%" in rows[5] and "the last daily close" in rows[5]
    assert "3,776.70" in rows[1] and "+12.30" in rows[1] and "+0.33%" in rows[1]           # 3776.70 - 3764.40
    assert "<b>3,776.70</b>" in out[1] and "+$23.82 over spot" in out[1]                    # 3776.70 - 3752.88


def test_a_side_file_that_failed_to_load_is_fetched_again():
    """Operator's phone, 2026-12-09 12:01 UTC: the watchlist, volume, performance and news were empty although the build
    had published macro_panel.json and events.json; one failed request kept them empty until the next engine run."""
    s = _read("site", "app.js")
    loop = s[s.index('const ix = await getJSON("data/index.json");'):s.index("}, 20000);")]
    assert "if (S.data && !S.macroPanel) loadMacroPanel();" in loop and "if (S.data && !S.events) loadEvents();" in loop
