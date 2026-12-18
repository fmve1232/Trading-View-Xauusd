"""The MT5 tick footprint strip under the website's chart (operator 2026-12-13: "Go ahead with the PC Expert Advisor
option"). site/app.js adds the 5-minute candles the relay forwards from the operator's MT5 up to the chart's timeframe
and draws one column per candle. Display only: these tests run app.js's own model block in Node on hand-worked candles,
and check the page wiring and the labels that say what the numbers are (a PROXY, not orders)."""
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _src(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def _run(expr: str):
    s = _src("site", "app.js")
    block = s[s.index("// fp-model-start"):s.index("// fp-model-end")]
    js = f"{block}\nconst out = (() => {{ {expr} }})();\nconsole.log(JSON.stringify(out));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


T = 1797000000 - 1797000000 % 3600          # an hour start; 5-minute candles from here
B = [  # three 5-minute candles of one 15-minute candle, then one of the next
    {"t": T, "o": 4300.2, "h": 4301.1, "l": 4299.8, "c": 4300.9, "n": 10, "up": 6, "dn": 3, "sp": 0.2,
     "lv": [[4301.0, 2, 0], [4300.5, 2, 1], [4300.0, 2, 1], [4299.5, 0, 1]]},
    {"t": T + 300, "o": 4300.9, "h": 4302.3, "l": 4300.6, "c": 4302.0, "n": 6, "up": 5, "dn": 1, "sp": 0.4,
     "lv": [[4302.0, 3, 0], [4301.0, 1, 1], [4300.5, 1, 0]]},
    {"t": T + 600, "o": 4302.0, "h": 4302.1, "l": 4299.1, "c": 4299.4, "n": 4, "up": 0, "dn": 4, "sp": 0.3,
     "lv": [[4302.0, 0, 1], [4300.0, 0, 2], [4299.0, 0, 1]]},
    {"t": T + 900, "o": 4299.4, "h": 4299.9, "l": 4298.6, "c": 4298.7, "n": 3, "up": 1, "dn": 2, "sp": 0.5,
     "lv": [[4299.5, 1, 0], [4298.5, 0, 2]]},
]


@node
def test_five_minute_candles_add_up_to_the_chart_timeframe():
    a = _run(f"const r = fpAgg({json.dumps(B)}, 900); return r.map((x) => ({{ ...x, lv: [...x.lv].sort((p, q) => q[0] - p[0]) }}));")
    assert [x["t"] for x in a] == [T, T + 900]
    q = a[0]
    assert (q["o"], q["h"], q["l"], q["c"]) == (4300.2, 4302.3, 4299.1, 4299.4)       # first open, extremes, last close
    assert (q["n"], q["up"], q["dn"], q["parts"], q["expect"]) == (20, 11, 8, 3, 3)
    assert q["sp"] == pytest.approx((0.2 * 10 + 0.4 * 6 + 0.3 * 4) / 20)              # tick-weighted spread
    assert q["lv"] == [[4302.0, [3, 1]], [4301.0, [3, 1]], [4300.5, [3, 1]], [4300.0, [2, 3]], [4299.5, [0, 1]], [4299.0, [0, 1]]]
    assert (a[1]["parts"], a[1]["expect"]) == (1, 3)
    one = _run(f"return fpAgg({json.dumps(B)}, 300).length;")
    assert one == 4, "on the 5m chart each candle is its own column"
    h1 = _run(f"const r = fpAgg({json.dumps(B)}, 3600); return [r.length, r[0].n, r[0].parts, r[0].expect];")
    assert h1 == [1, 23, 4, 12]
    # the cloud feed carries no spread: its candles' null spread stays null, and a mix averages the known ones only
    cloud = [{**b, "sp": None} for b in B]
    assert _run(f"return fpAgg({json.dumps(cloud)}, 900).map((x) => x.sp);") == [None, None]
    mixed = [B[0], {**B[1], "sp": None}, B[2]]
    assert _run(f"return fpAgg({json.dumps(mixed)}, 900)[0].sp;") == pytest.approx((0.2 * 10 + 0.3 * 4) / 14)
    unsorted = _run(f"const r = fpAgg({json.dumps(B[::-1])}, 900); return [r[0].o, r[0].c];")
    assert unsorted == [4300.2, 4299.4], "arrival order does not change open and close"


@node
def test_4h_columns_follow_the_chart_s_own_candle_starts():
    """The site's 4h candles start on the New York session (UTC hour 21 or 22), not on UTC multiples of 4 h."""
    d0 = 1797120000 - 1797120000 % 86400                     # a UTC midnight
    starts = [d0 - 3 * 3600 + 4 * 3600 * k for k in range(6)]  # 21:00, 01:00, 05:00, ... UTC (New York 17:00 in summer)
    bars = [{**B[0], "t": d0 - 3 * 3600}, {**B[0], "t": d0 - 3 * 3600 + 3 * 3600 + 3300},   # both in the 21:00 candle
            {**B[0], "t": d0 + 3600}, {**B[0], "t": d0 + 3600 + 4 * 3600 * 5 + 600}]          # 01:00; past the last start
    got = _run(f"return fpAgg({json.dumps(bars)}, 14400, {json.dumps(starts)}).map((c) => [c.t, c.parts]);")
    assert got == [[d0 - 3 * 3600, 2], [d0 + 3600, 1], [d0 + 3600 + 4 * 3600 * 5, 1]]
    utc = _run(f"return fpAgg({json.dumps(bars)}, 14400, null).map((c) => c.t);")
    assert utc[0] == d0 - 4 * 3600, "without the chart's times: UTC multiples (the fallback)"
    # a gap in the chart (a weekend): the grid continues from the last start before it; before the first start, backwards
    g = _run(f"return [fpStart({starts[2]} + 4 * 14400 + 60, 14400, {json.dumps(starts[:3])}), fpStart({starts[0]} - 1, 14400, {json.dumps(starts)}),"
             f" fpStart({starts[0]} - 14400, 14400, {json.dumps(starts)}), fpStart({starts[3]} + 299, 14400, {json.dumps(starts)})];")
    assert g == [starts[2] + 4 * 14400, starts[0] - 14400, starts[0] - 14400, starts[3]]
    # 15m: the chart's starts and UTC multiples agree
    q = _run(f"return fpAgg({json.dumps(B)}, 900, [{T - 900}, {T}, {T + 900}]).map((c) => c.t);")
    assert q == [T, T + 900]


@node
def test_display_step_shows_a_typical_candle_in_12_rows_and_stays_a_multiple_of_the_sent_step():
    # (sent step, visible span, median candle range) -> display step
    got = _run("return [fpDisplayStep(0.5, 20, 5), fpDisplayStep(0.5, 20, 8), fpDisplayStep(0.5, 90, 8), fpDisplayStep(0.5, 90, 30),"
               " fpDisplayStep(0.25, 3, 2.9), fpDisplayStep(0.5, 400, 8), fpDisplayStep(1, 2, 1), fpDisplayStep(0.5, 5000, 3000)];")
    assert got == [0.5, 1, 1, 2.5, 0.25, 5, 1, 50]
    assert _run("return fpDisplayStep(0.25, 10, 3.1);") == 0.5          # 0.5 is two 0.25 steps
    assert _run("return fpDisplayStep(0.1, 5, 1.2);") == 0.1


@node
def test_model_rebins_cells_finds_the_poc_and_the_shading_scale():
    m = _run(f"const M = fpModel({json.dumps(B)}, 900, 8, 0.5); return {{ rows: M.rows, ds: M.ds, mx: M.mx,"
             " cols: M.cols.map((c) => ({ t: c.t, poc: c.poc, top: c.top, bot: c.bot, b0: c.b0, b1: c.b1, cells: [...c.cells].sort((p, q) => q[0] - p[0]) })) };")
    assert m["ds"] == 0.5
    assert m["rows"][0] == 4302.0 and m["rows"][-1] == 4298.5 and len(m["rows"]) == 8
    c0 = m["cols"][0]
    assert c0["cells"] == [[4302.0, [3, 1]], [4301.0, [3, 1]], [4300.5, [3, 1]], [4300.0, [2, 3]], [4299.5, [0, 1]], [4299.0, [0, 1]]]
    assert c0["poc"] == 4300.0, "4300.00 has 5 ticks (2 up, 3 down); every other level has 4 or fewer"
    assert (c0["top"], c0["bot"], c0["b1"], c0["b0"]) == (4302.0, 4299.0, 4300.0, 4299.0)
    assert m["mx"] == 2
    # a coarser display step adds the 0.5 levels together
    w = _run(f"const M = fpModel({json.dumps(B)}, 900, 8, 0.5); const k = M.key; return [k(4301.4), k(4300.0), k(4299.99)];")
    assert w == [4301.0, 4300.0, 4299.5]
    tie = [{"t": T, "o": 4300.2, "h": 4301.3, "l": 4300.1, "c": 4301.2, "n": 4, "up": 3, "dn": 1, "sp": 0.2,
            "lv": [[4300.0, 2, 0], [4301.0, 1, 1]]}]
    assert _run(f"return fpModel({json.dumps(tie)}, 900, 8, 0.5).cols[0].poc;") == 4301.0, \
        "a tie goes to the higher price, as quantum/mt5.py's max() over levels listed high to low"
    last = _run(f"return fpModel({json.dumps(B)}, 900, 1, 0.5).cols.map((c) => c.t);")
    assert last == [T + 900], "only the newest ncol candles"
    assert _run("return fpModel([], 900, 8, 0.5);") is None


def test_page_wiring_strip_under_the_chart_and_its_labels():
    html = _src("site", "index.html")
    i_sub, i_fp, i_rp = html.index('id="subchart"'), html.index('id="fpstrip"'), html.index('id="rpanel"')
    assert i_sub < i_fp < i_rp, "under the chart's sub pane, inside the chart column"
    js = _src("site", "app.js")
    assert ('if (m.type === "hello") { FP.hello = true; onFp(m.fp || null, true, "pc"); onFp(m.fpc || null, true, "cloud"); '
            'onFp(m.fpt || null, true, "ct"); }') in js
    assert 'else if (m.type === "fp") onFp(m, false, "pc");' in js and 'else if (m.type === "fpc") onFp(m, false, "cloud");' in js
    assert 'else if (m.type === "fpt") onFp(m, false, "ct");' in js, "the cTrader demo feed (operator 2026-12-18)"
    # the cloud stream (24/7, no PC) is the default source; cTrader and the PC's stay one click away
    assert 'const FP_SRCS = ["cloud", "ct", "pc"];' in js
    assert 'src: FP_SRCS.includes(store.get("fp_src", "cloud")) ? store.get("fp_src", "cloud") : "cloud"' in js
    assert 'FP.src = FP_SRCS.includes(b.dataset.src) ? b.dataset.src : "cloud";' in js, "an unknown stored or clicked source falls back to the cloud"
    for src in ("cloud", "ct", "pc"):
        assert f'<button type="button" data-src="{src}"' in js
    # the cTrader state: not set up, paused with its reason, and LIVE only with a recent quote, showing bid / ask / spread
    assert '["NOT SET UP", "", "add the four CTRADER_* secrets in GitHub and redeploy the relay (relay/README.md)"]' in js
    assert "` · bid ${f(m.bid, 2)} · ask ${f(m.ask, 2)} · spread ${f(m.ask - m.bid, 2)}`" in js
    assert '(src !== "pc" || isNum(x.meta.seen))' in js
    assert "fpHover(prm && prm.time)" in js
    assert "fpModel([...P.bars.values()], tf, ncol, step, starts)" in js and "D.meta.tf_sec === tf" in js
    assert "renderAll();\n  fpSoon();" in js, "redrawn once a timeframe's own candles are loaded"
    assert "b.lv.every((e) => Array.isArray(e) && e.length === 3 && e.every(isNum))" in js, "only numbers reach the cells"
    # what the numbers are, said on the page
    for s in ("PROXY, not orders", "Tick counts are price changes, not traded volume", "display only", "they decide nothing here"):
        assert s in js
    # every state is named; nothing is shown as live without a recent receipt
    for s in ('"UNAVAILABLE"', '"CONNECTING"', '"NOT CONNECTED"', '"NOT SET UP"', '"OFFLINE"', '"STALE"', '"LIVE"', '"MARKET SHUT"', '"WAITING"', '"PAUSED"'):
        assert s in js
    blk = js[js.index("/* ---------- Tick footprint: the relay's 24/7 cloud stream or the operator's MT5 PC"):js.index("/* ---------- upcoming events")]
    # display only: the strip sends nothing anywhere and reads no engine field but the chart's closes for its clock check
    assert "fetch(" not in blk and "WebSocket(" not in blk and "localStorage" not in blk
    assert set(re.findall(r"S\.data\.(\w+)", blk)) == {"chart", "meta"}
    assert "innerHTML" in blk and "esc(P.meta.sym)" in blk, "the free-text fields from the relay are escaped"
    assert "esc(P.meta.broker)" in blk and "esc(P.meta.symbol)" in blk and "esc(why)" in blk
    css = _src("site", "style.css")
    for sel in (".fpstrip", ".fp-t td.fp-poc", ".fp-t col.hl"):
        assert sel in css
