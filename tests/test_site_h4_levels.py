"""The last complete 4-hour candle's high and low on the website's chart, as bold yellow dots (operator 2026-12-17:
"highlight the 4 hours market level, 4 hour high and 4 hour low, with the bold dotted yellow line, so that I can see
the support and resistance level ... while assessing the market"). Display only.

site/app.js builds the level from the chart's own closed bars on the site's 4h grid. These tests run its block in Node
and compare it, at every bar of synthetic 15m / 1h / 5m data across both 2026 DST changes, the daily break and a
weekend, with the 4h candles the pipeline itself builds (quantum.data.sources.resample_ny_session) and with the 4h
chart's own bars; then check the wiring: a toggle on by default, yellow in both themes, drawn on top, its own line next
to a level at the same price, its value on the price axis, and never moved by live ticks."""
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


def _block():
    s = _src("site", "app.js")
    return s[s.index("// h4-level-start"):s.index("// h4-level-end")]


def _node(expr: str, data: dict):
    js = f"{_block()}\nconst DATA = {json.dumps(data)};\nconst out = (() => {{ {expr} }})();\nconsole.log(JSON.stringify(out));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def _bars(start: str, end: str, tf_min: int, seed: int):
    """A random walk of tf_min-minute bars while gold trades (the pipeline's gold_shut hours left out)."""
    pd = pytest.importorskip("pandas")
    np = pytest.importorskip("numpy")
    from quantum.data.sources import gold_shut
    idx = pd.date_range(start, end, freq=f"{tf_min}min", tz="UTC", inclusive="left")
    idx = idx[~np.asarray(gold_shut(idx))]
    rng = np.random.default_rng(seed)
    c = 4300 + np.cumsum(rng.normal(0, 1.5, len(idx)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0, 2, len(idx))
    lo = np.minimum(o, c) - rng.uniform(0, 2, len(idx))
    df = pd.DataFrame({"open": o, "high": np.round(h, 2), "low": np.round(lo, 2), "close": c, "volume": 1.0}, index=idx)
    return df


def _expected(df, tf_sec: int):
    """Per prefix ending at bar i: the newest pipeline 4h candle that has closed by the time the next bar opens (its end
    on New York wall-clock time, label + 4 h), or None when the bars do not hold the whole candle."""
    pd = pytest.importorskip("pandas")
    from quantum.data.sources import resample_ny_session
    h4 = resample_ny_session(df, 4)
    ny = h4.index.tz_convert("America/New_York").tz_localize(None)
    ends = [(w + pd.Timedelta(hours=4)).tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward")
            .tz_convert("UTC").timestamp() for w in ny]
    starts = [int(x.timestamp()) for x in h4.index]
    t = [int(x.timestamp()) for x in df.index]
    out = []
    for i in range(len(t)):
        now = t[i] + tf_sec
        k = max((j for j in range(len(starts)) if ends[j] <= now), default=None)
        if k is None or starts[k] < t[0] or (k == 0):
            out.append(None)
            continue
        out.append([float(h4["high"].iloc[k]), float(h4["low"].iloc[k]), ends[k] - (ends[k - 1] if k else 0)])
    return out


def _js_all(df, tf_sec: int):
    t = [int(x.timestamp()) for x in df.index]
    data = {"t": t, "h": [float(x) for x in df["high"]], "l": [float(x) for x in df["low"]]}
    return _node(f"return DATA.t.map((_, i) => {{ const q = last4h(DATA.t.slice(0, i + 1), DATA.h, DATA.l, {tf_sec}); "
                 "return q ? [q.h, q.l, q.th, q.tl, q.t0] : null; });", data), data


@node
@pytest.mark.parametrize("start,end,tf,seed", [
    ("2026-03-05 12:00", "2026-03-10 12:00", 15, 1),     # US DST starts Sunday 8 March; a weekend and three daily breaks
    ("2026-10-29 12:00", "2026-11-03 12:00", 15, 2),     # US DST ends Sunday 1 November (EU ended 25 October)
    ("2026-03-04 00:00", "2026-03-11 00:00", 60, 3),
    ("2026-12-14 08:00", "2026-12-15 20:00", 5, 4),
])
def test_matches_the_pipelines_4h_candles_at_every_bar(start, end, tf, seed):
    df = _bars(start, end, tf, seed)
    exp = _expected(df, tf * 60)
    got, data = _js_all(df, tf * 60)
    compared = 0
    for i, (g, e) in enumerate(zip(got, exp)):
        if e is None:
            continue                                       # the first candle may start before the bars: not compared
        assert g is not None, f"bar {i}: a complete 4h candle exists but none was returned"
        assert (g[0], g[1]) == (e[0], e[1]), f"bar {i} {df.index[i]}: {g[:2]} vs the pipeline's {e[:2]}"
        first = min(x for x in data["t"] if x >= g[4] - 1)
        assert g[4] == first and g[4] <= g[2] and g[4] <= g[3], "the lines start at the candle's first bar"
        k = data["t"].index(g[2])
        assert data["h"][k] == g[0], "the line starts at the bar where the high was made"
        assert data["l"][data["t"].index(g[3])] == g[1]
        compared += 1
    assert compared > len(df) * 0.8


@node
def test_on_the_4h_chart_it_is_the_last_closed_bar():
    pytest.importorskip("pandas")
    from quantum.data.sources import resample_ny_session
    h4 = resample_ny_session(_bars("2026-10-26 00:00", "2026-11-06 00:00", 15, 5), 4)
    t = [int(x.timestamp()) for x in h4.index]
    data = {"t": t, "h": [float(x) for x in h4["high"]], "l": [float(x) for x in h4["low"]]}
    got = _node("return DATA.t.map((_, i) => { const q = last4h(DATA.t.slice(0, i + 1), DATA.h, DATA.l, 14400); "
                "return q ? [q.h, q.l] : null; });", data)
    assert got[0] is None, "a single bar might be partial at its start: no level"
    assert got[1:] == [[data["h"][i], data["l"][i]] for i in range(1, len(t))]


@node
def test_weekend_daily_break_and_the_forming_candle():
    import datetime as dt
    ny = __import__("zoneinfo").ZoneInfo("America/New_York")
    ts = lambda *a: int(dt.datetime(*a, tzinfo=ny).timestamp())

    def run(t, h, l, tf):
        return _node(f"const q = last4h(DATA.t, DATA.h, DATA.l, {tf}); return q && [q.h, q.l];", {"t": t, "h": h, "l": l})

    # Friday 11 Dec, 15m bars from 08:00 New York (the 05:00 candle's last hour) to 16:45: the 09:00 and 13:00 candles
    t = [ts(2026, 12, 11, 8) + 900 * k for k in range(36)]
    h = [4300.0 + k for k in range(36)]
    l = [4290.0 - k for k in range(36)]
    c13, c09 = slice(20, 36), slice(4, 20)                # 13:00-16:45 and 09:00-12:45
    assert run(t, h, l, 900) == [max(h[c13]), min(l[c13])], "the week's last candle (13:00-17:00) is complete at 17:00 Friday"
    assert run(t[:-1], h[:-1], l[:-1], 900) == [max(h[c09]), min(l[c09])], "while 13:00-17:00 forms, 09:00-13:00 is the last complete"
    # Monday 14 Dec 13:00-17:00 complete, then the 17:00-18:00 break: the next bar opens at 18:00 in the 17:00 candle
    t2 = [ts(2026, 12, 14, 12, 45) + 900 * k for k in range(17)]       # 12:45 (the 09:00 candle), then 13:00 .. 16:45
    assert run(t2, [4500.0] + [4400.0] * 15 + [4410.0], [4100.0] + [4390.0] * 16, 900) == [4410.0, 4390.0]
    # equal highs: the line starts at the FIRST bar that made it
    t4 = [ts(2026, 12, 14, 8, 45)] + [ts(2026, 12, 14, 9) + 900 * k for k in range(17)]
    hh = [4000.0] + [4350.0, 4360.0, 4360.0] + [4300.0] * 13 + [4300.0]
    q = _node("const q = last4h(DATA.t, DATA.h, DATA.l, 900); return [q.h, q.th];", {"t": t4, "h": hh, "l": [4200.0] * 18})
    assert q == [4360.0, t4[2]]
    # only the forming candle's bars: nothing complete yet
    assert run([ts(2026, 12, 14, 13, 15), ts(2026, 12, 14, 13, 30)], [1.0, 2.0], [0.5, 0.4], 900) is None
    # the bars start inside a candle (10:00 in the 09:00 candle): that candle may be partial, so no level from it
    t3 = [ts(2026, 12, 14, 10) + 900 * k for k in range(16)]          # 10:00 .. 13:45
    assert run(t3, [4300.0] * 16, [4290.0] * 16, 900) is None


def test_wiring_toggle_colour_drawing_axis_and_live_ticks():
    s = _src("site", "app.js")
    assert '["h4lv", "4H H/L"]' in s and "if (S.toggles.h4lv === undefined) S.toggles.h4lv = true;" in s
    assert 'h4lv: [["--lvl-4h", "dotb"]]' in s, "the toggle is also the chart key: a bold yellow dotted swatch"
    # pushed after every other level (drawn on top), as their own segments (not through seg(), which drops a duplicate)
    draw = s[s.index("const q4 = T.h4lv ? last4h(t, ch.h, ch.l, D.meta.tf_sec) : null;"):]
    draw = draw[:draw.index("\n  // overlay lines named at their last point")]
    assert 'segs.push({ price, t0: q4.t0, name, color: css("--lvl-4h"), dash: 3, w: 4, solid: false, alt: null, h4: true });' in draw
    assert s.index("const q4 = T.h4lv") > s.index('dn.forEach((r, k) => seg(r.price, s0, `S${k + 1}'), "after the S/R lines"
    # style 3 = round dots
    assert 'g.dash === 3 ? [0.01 * hr, 8 * hr] : []' in s and 'ctx.lineCap = g.dash === 3 ? "round" : "butt";' in s
    assert 'ctx.setLineDash([]); ctx.lineCap = "butt";' in s, "the cap is reset for everything drawn after"
    # the axis: another level's label never lands on a 4h line; a 4h value gets its own yellow label unless taken
    assert "segs.find((s) => !s.h4 && Math.abs(s.price - price) < 0.005)" in s
    assert "if (!s.h4 || axP.some((p) => Math.abs(p - s.price) < 0.005)) continue;" in s
    # live ticks move only CDH / CDL, matched at the end of the name: a 4h line's name never matches
    live = s[s.index("function liveIndicators(b)"):s.index("// Bars the engine has not closed yet")]
    assert "/(^|\\s)CDH$/.test(g.name)" in live and "/(^|\\s)CDL$/.test(g.name)" in live
    assert live.count(".test(g.name)") == 2 and "4H" not in live
    assert not any(re.search(r"(^|\s)CD[HL]$", n) for n in ("4H H", "4H L"))


def test_yellow_in_both_themes():
    css = _src("site", "style.css")
    assert "--lvl-4h: #ffd600;" in css, "bright yellow on the dark chart"
    assert css.count("--lvl-4h: #8f7200;") == 2, "a darker yellow in both light-theme blocks, readable on white"
    assert ".sw.dotb { border-top-style: dotted; border-top-width: 3px; }" in css


def _lum(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def test_the_labels_are_readable():
    css = _src("site", "style.css")
    bgs = re.findall(r"--tv-bg:\s*(#[0-9a-fA-F]{6})", css)
    assert bgs[:2] == ["#0e1117", "#ffffff"], "the chart's own backgrounds, dark then light"
    pairs = [("#ffd600", bgs[0]), ("#8f7200", bgs[1])]
    for fg, bg in pairs:
        a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
        assert (a + 0.05) / (b + 0.05) >= 4.5, f"{fg} on {bg}"
