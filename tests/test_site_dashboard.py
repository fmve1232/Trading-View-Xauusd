"""The chart terminal's dashboard (site/app.js renderDash / renderPlanStrip, operator 27 Nov 2026): the RECORD verdict
and the ROOM lookup run in Node with stubs and are checked against hand-worked numbers; the rest are template checks
that the honesty labels survived the redesign (IA-02 NOT CALIBRATED, IA-13 fixed risk, IA-04 / IA-07 reference plan)."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _src():
    with open(os.path.join(ROOT, "site", "app.js"), encoding="utf-8") as f:
        return f.read()


def _run(expr, start="const t975 = ", end="const ROOM_USD = "):
    s = _src()
    js = f"const isNum = Number.isFinite;\n{s[s.index(start):s.index(end)]}\nconsole.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


@node
def test_the_record_verdict_follows_the_visuals_rule_by_hand():
    # 15m H4 forward record of 26 Nov: 158 trades, mean -0.0854 R, t -1.3567, PF 0.86
    # se = 0.0854 / 1.3567 = 0.06295; t(0.975, 157) = 1.9752; interval -0.2097 .. +0.0389: spans 0
    v = _run('recordVerdict({n: 158, avg_r: -0.0854, t_stat: -1.3567, profit_factor: 0.8605})')
    assert v["txt"] == "NO EDGE SHOWN · interval spans 0" and v["lv"] == 0
    assert v["lo"] == pytest.approx(-0.2097, abs=5e-4) and v["hi"] == pytest.approx(0.0389, abs=5e-4)
    # n 60, mean +0.30, t 3.0: se 0.1, t(0.975, 59) = 2.0010, lo = +0.0999 > 0
    assert _run('recordVerdict({n: 60, avg_r: 0.3, t_stat: 3.0, profit_factor: 1.5})')["txt"] == "EDGE SHOWN"
    assert _run('recordVerdict({n: 60, avg_r: 0.3, t_stat: 3.0, profit_factor: 1.1})')["txt"] == "NO EDGE SHOWN · PF < 1.2"
    assert _run('recordVerdict({n: 60, avg_r: -0.3, t_stat: -3.0, profit_factor: 0.6})')["txt"] == "NO EDGE · interval below 0"
    assert _run('recordVerdict({n: 49, avg_r: 0.5, t_stat: 5, profit_factor: 3})')["txt"] == "UNDECIDED · N < 50"
    assert _run('recordVerdict(null)')["txt"] == "no closed trades yet"
    assert _run("t975(59)") == pytest.approx(2.000995, abs=2e-5) and _run("t975(157)") == pytest.approx(1.975180, abs=2e-5)


@node
def test_room_uses_the_nearest_tagged_level_on_each_side():
    D = {"dashboard": {"liquidity": {"pools": {"PDH": 3606.46, "PDL": 3546.21, "PWH": 3901.18, "PWL": 3503.98, "PMH": 4225.62,
                                               "PML": 3871.19, "EQH": 3679.0}, "cdh": 3684.87, "cdl": 3556.04}}}
    g = _run(f"glNear({json.dumps(D)}, 3678.60)", start="function glNear(")
    # above: today's high; below: yesterday's HIGH, which price has already cleared (either side counts, as in Pine);
    # EQH 3679 is nearer above but is not one of the tagged levels (Visuals f_glNear)
    assert g["up"] == ["CDH", 3684.87] and g["dn"] == ["PDH", 3606.46]


def test_the_dashboard_keeps_the_honesty_labels():
    s = _src()
    dash = s[s.index("function renderDash("):s.index("function updDashPrice(")]
    assert "NOT CALIBRATED" in dash and "score L " in dash and "% S " not in dash       # scores, never "L 52% S 28%"
    assert "kelly_pct" not in dash and "fixedLots(acct, perLotD)" in dash             # IA-13: fixed risk only
    assert "UNTESTED hypothesis (context, never a signal)" in dash
    strip = s[s.index("function renderPlanStrip("):s.index("const DASH_WIDE")]
    assert "reference only · decision ${esc(dec)} · not a signal" in strip and "NOT CALIBRATED" in strip
    assert "analog frequency" in strip


def test_the_terminal_comes_first_on_the_page():
    with open(os.path.join(ROOT, "site", "index.html"), encoding="utf-8") as f:
        html = f.read()
    main = html[html.index("<main>"):]
    assert main.index('id="terminal"') < main.index('id="brief"') < main.index('class="layout"') < main.index('id="tabs"')
    for el in ('id="tvdash"', 'id="chart"', 'id="tvplan"', 'id="subchart"', 'id="toolbar"', 'id="legend"'):
        assert main.index('id="terminal"') < main.index(el) < main.index('id="brief"'), el


@node
def test_risk_cost_is_a_share_of_the_stop_distance_as_in_the_master():
    # Master: _costToTargetPct = live cost / tpDist * 100, tpDist = |entry - SL| (Master 2692 / 5499). TradingView on
    # 2026-12-02 09:45 UTC: cost 0.77, entry 3622.93, SL 3614.97 -> 0.77 / 7.96 = 9.67% ("Cst 9.7%"); the website had
    # divided by the TP1 distance (0.77 / 25.42 = 3.0%).
    s = _src()
    blk = s[s.index("  const slD = "):s.index("  const rk1 = ")]
    def cst(p, cost):
        js = f"const isNum = Number.isFinite; const p = {json.dumps(p)}; const costPts = {cost};\n{blk}\nconsole.log(JSON.stringify(cst));"
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert cst({"entry": 3622.93, "sl": 3614.97, "tp1": 3646.92}, 0.77) == pytest.approx(9.673, abs=1e-3)
    assert cst({"entry": 3624.58, "sl": 3614.79, "tp1": 3650.0}, 0.77) == pytest.approx(7.865, abs=1e-3)
    assert cst({"entry": 3624.58, "sl": 3634.37, "tp1": 3600.0}, 0.77) == pytest.approx(7.865, abs=1e-3)   # a short plan
    assert cst({"entry": 3624.58, "sl": None, "tp1": 3650.0}, 0.77) is None
    assert cst({"entry": 3624.58, "sl": 3624.58, "tp1": 3650.0}, 0.77) is None


# ---- audit 2026-12-02: the dashboard cells as the Master prints them ----
def _js(body, expr):
    js = f"const isNum = Number.isFinite;\n{body}\nconsole.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


@node
def test_truncation_is_pines_int_without_binary_noise():
    s = _src()
    ti = s[s.index("const ti = "):s.index("\n", s.index("const ti = "))]
    assert _js(ti, "[ti(49.9), ti(52.0), ti(29.7562), ti(-11.4), ti(29 / 100 * 100), ti(30), ti(-0.2), ti(null)]") == \
        ["49", "52", "29", "-11", "29", "30", "0", "—"]


@node
def test_the_market_change_is_against_the_previous_bar_as_in_the_master():
    s = _src()
    fn = s[s.index("function prevBarClose("):s.index("function dashPxHtml(")]
    ch = {"c": [3620.0, 3624.39, 3624.58]}
    def run(live, forming):
        return _js(f"const livePrice = () => {json.dumps(live)};\n{fn}",
                   f"prevBarClose({{chart: {json.dumps(ch)}, meta: {{forming: {json.dumps(forming)}}}}})")
    assert run(None, None) == 3624.39                                    # the last closed bar against the one before
    assert run(3622.78, None) == 3624.58                                 # a live tick is the bar after the last closed
    assert run(None, {"t": 1, "c": 3623.0}) == 3624.58                   # so is the run's forming bar


@node
def test_last_sweep_is_the_newest_of_the_pool_and_the_15m_monitor():
    s = _src()
    deps = s[s.index("const SWEEP_NAMES = "):s.index("/* ---------- Workstream 7: M15 / M30 / H1 / H4 breakout")]
    fn = s[s.index("function lastSweepAny("):s.index("function nextLevels(")]
    T = 1796127300
    D = {"meta": {"tf_sec": 900}}
    pool = f"const lastSweep = () => ({{dir: 1, px: 3587.0, lvl: 3588.6, pool: 'PDL', t: {T - 9000}}}); const lvl = (x) => x;"
    sw = {"events": [{"t": T - 900, "t_close": T, "dir": -1, "ref": 3626.47, "ref_kind": "SWH", "ref_tf": "15m", "wick": 3627.0},
                     {"t": T - 4500, "t_close": T - 3600, "dir": 1, "ref": 3600.0, "ref_kind": "ASL", "ref_tf": "15m", "wick": 3599.0}]}
    r = _js(f"{deps}\n{pool}\n{fn}", f"lastSweepAny({json.dumps(D)}, {json.dumps(sw)})")
    assert (r["dir"], r["lvl"], r["name"], r["src"]) == (-1, 3626.47, "M15 swing high", "15m sweep monitor (phone)")
    old = {"events": [{**sw["events"][1], "t": T - 18000, "t_close": T - 17100}]}
    r = _js(f"{deps}\n{pool}\n{fn}", f"lastSweepAny({json.dumps(D)}, {json.dumps(old)})")
    assert (r["lvl"], r["src"]) == (3588.6, "engine pool sweep")             # the pool sweep is newer
    assert _js(f"{deps}\nconst lastSweep = () => null; const lvl = (x) => x;\n{fn}", f"lastSweepAny({json.dumps(D)}, null)") is None


def test_the_signal_risk_and_market_cells_follow_the_master():
    s = _src()
    dash = s[s.index("function renderDash("):s.index("function prevBarClose(")]
    assert "score L ${ti(d.bull_score)} S ${ti(d.bear_score)} R ${ti(d.range_score)}" in dash          # int(fBullScore)
    assert "const evOn = a.ev_label === 1 || a.ev_label === -1 || a.ev_label === 0;" in dash             # oEvLabel set
    assert 'd.cal_prob_str === "mP unfit" ? "mP unfit"' in dash                                          # calProbStr
    assert "const wrDir = d.bear_bias > d.bull_bias ? a.bear : a.wr;" in dash and "a.match >= 30" in dash  # wrStr
    assert "ROLL ${d.oos_neff >= 10 && isNum(a.oos_wr) ? `${ti(a.oos_wr)}%" in dash                       # _oosFixed
    assert 'si.ny ? "NY" : si.london ? "LDN" : si.asian ? "ASN" : "CLS"' in dash                          # _sessTicks
    assert "Exp${ti(se.exp_pct)}%" in dash and "reach ${ti(lq.reach)}" in dash
    assert "pctN(a.wr, a.match)" not in dash and "prevDayClose" not in dash


def _css():
    with open(os.path.join(ROOT, "site", "style.css"), encoding="utf-8") as f:
        return f.read()


def test_the_table_is_drawn_as_the_tradingview_line_draws_it():
    """Operator 2026-12-09: the dashboard identical to TradingView's. The Master v110 table (bgcolor #0d0d1a at 40 %
    transparency, border_width 0, frame_width 0, column widths _w0.._w8) and the Visuals strip (headers #7D8FA3 on
    #131A24 at 20 %); the Bloomberg palette cBloomBull / Bear / Warn / Neut; the DECISION box solid on _dirBg."""
    css = _css()
    blk = css[css.index(".tvd-cols, .tvd-strip {"):]
    blk = blk[:blk.index("}")]
    assert "gap: 0" in blk and "border: 0" in blk and "background: none" in blk                 # no cell borders
    assert "grid-template-columns: 10fr 10fr 12fr 11fr 13fr 10fr 11fr 11fr 13fr" in blk           # Pine _w0 .. _w8
    for tok in ("--tvt-bg: rgba(13, 13, 26, 0.60)", "--tvt-sh: rgba(19, 26, 36, 0.80)", "--tvt-bull: #00C853",
                "--tvt-bear: #FF5252", "--tvt-warn: #FFC107", "--tvt-neut: #9E9E9E", "--tvk-key: #7D8FA3",
                "--tvk-up: #26A69A", "--tvk-dn: #EF5350", '"Trebuchet MS"'):
        assert tok in css, tok
    assert ".tvd-col > .p.dec { color: #ffffff; background: var(--tvt-neut); }" in css
    assert "rgba(255, 193, 7, .15)" in css and "rgba(255, 193, 7, .12)" in css and "rgba(0, 200, 83, .45)" in css


def test_each_cell_takes_the_masters_colour_rule():
    s = _src()
    dash = s[s.index("function renderDash("):s.index("function prevBarClose(")]
    # MACRO: row 1 tint by the verdict (_macroBg), row 2 tint by correlation health (_crCol), texts by the two votes
    assert 'mlab === "BULL" ? "bull" : mlab === "BEAR" ? "bear" : mlab === "N/A" ? "neut" : "warn"' in dash
    assert 'cr >= 60 ? "bull" : cr >= 40 ? "warn" : "bear"' in dash
    assert "const m2v = gd(mac.EURUSD) + xg - gd(mac.SPX) + gd(mac.TIPS);" in dash                # _macro2Vote
    # DECISION: BUY green, SELL red, every other state grey (_dirBg)
    assert 'const decCls = dec === "BUY" ? "buy" : dec === "SELL" ? "sell" : "";' in dash
    # STRUCTURE: the MSS first, then the CHoCH, then the BOS (_structActiveCol / _structActiveBg)
    assert "st.mss_bull || st.mss_bear ? tvV(st.mss_bull, st.mss_bear) : st.choch_bull || st.choch_bear" in dash
    # MARKET row 2: MTF agreement beyond +-20, session tint (LONDON / NY green, ASIAN amber)
    assert 'mcs > 20 ? 1 : mcs < -20 ? -1 : 0' in dash and 'sl === "LONDON" || sl === "NY" ? "bull" : sl === "ASIAN" ? "warn"' in dash
    # RISK: volatility percentile (_volCol) and the analog profit factor (pfCol)
    assert 'atp > 75 ? "c-warn" : atp < 25 ? "c-bull" : "c-neut"' in dash
    assert 'pf >= 1.5 ? "c-evup" : pf >= 1.0 ? "c-pfmid" : "c-evdn"' in dash
    px = s[s.index("function dashPxHtml("):s.index("function updDashPrice(")]
    assert 'c >= 0 ? "c-bull" : "c-bear"' in px                                                    # _chgCol: >= 0 green
