"""The tick footprint Expert Advisor (mt5/XAU_Footprint_Sender.mq5; operator 2026-12-13: "Go ahead with the PC Expert
Advisor option"). There is no MetaTrader compiler here, so the MQL5 file is NOT compiled or run by these tests; the
operator compiles it in MetaEditor. What they check:

  * on the source itself: it calls no trading function and reads no account field; the JSON keys it writes are the
    ones the relay reads; its limits (5-minute grid, steps, key length, levels, chunk size) equal the relay's;
  * on a line-by-line Python copy of its BuildBars(): the up- / down-ticks per level equal quantum/mt5.py
    footprint() on the same ticks (the tick rule the repository already uses), and the relay accepts what it writes.
The copy tests the algorithm and the format, not the MQL5 compiler's reading of the file."""
import json
import math
import os
import random
import re
import shutil
import subprocess
from datetime import datetime, timezone

import pytest

from quantum import mt5

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EA = os.path.join(ROOT, "mt5", "XAU_Footprint_Sender.mq5")
RELAY = os.path.join(ROOT, "relay", "worker.js")
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _code(src: str) -> str:
    """The source without comments and with string literals emptied, so words in comments or messages do not count."""
    out, i, n = [], 0, len(src)
    while i < n:
        if src.startswith("//", i):
            i = src.find("\n", i)
            i = n if i < 0 else i
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif src[i] in "\"'":
            q, j = src[i], i + 1
            while j < n and src[j] != q:
                j += 2 if src[j] == "\\" else 1
            out.append(q + q)
            i = j + 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def test_the_ea_never_trades_and_never_reads_the_account():
    code = _code(_read(EA))
    for word in ("OrderSend", "OrderSendAsync", "OrderModify", "OrderDelete", "PositionOpen", "PositionClose", "PositionModify",
                 "CTrade", "Trade.mqh", "OrderCalcMargin", "OrderCheck", "AccountInfoInteger", "AccountInfoDouble",
                 "AccountInfoString", "ACCOUNT_LOGIN", "ACCOUNT_SERVER", "ACCOUNT_NAME", "ACCOUNT_COMPANY", "TerminalInfoString",
                 "FileOpen", "FileWrite", "SendMail", "SendNotification", "SendFTP"):
        assert word not in code, word
    assert len(re.findall(r"\bWebRequest\s*\(", code)) == 1, "one network call, to InpUrl only"
    assert re.search(r'WebRequest\("POST", InpUrl,', _read(EA))
    assert "COPY_TICKS_INFO" in code


def test_json_keys_and_limits_match_the_relay():
    ea, relay = _read(EA), _read(RELAY)
    keys = set(re.findall(r'\\"(\w+)\\":', ea))
    assert keys == {"v", "sym", "tf", "step", "off", "sent", "bars", "t", "o", "h", "l", "c", "n", "up", "dn", "sp", "lv"}
    # the relay reads exactly these from a post and a candle
    assert set(re.findall(r"\bb\.(\w+)", relay[relay.index("export function fpParse"):relay.index("export function fpMerge")])) == \
        {"v", "tf", "step", "sym", "off", "bars", "sent"}
    fb = relay[relay.index("export function fpBar"):relay.index("export function fpParse")]
    assert set(re.findall(r"\bx\.(\w+)", fb)) == {"t", "o", "h", "l", "c", "n", "up", "dn", "sp", "lv"}

    def define(name):
        return int(re.search(rf"#define {name}\s+(\d+)", ea).group(1))

    def const(name):
        return re.search(rf"export const {name} = ([^;]+);", relay).group(1)

    assert define("FP_TF") == int(const("FP_TF")) == 300
    assert define("FP_MAX_LEVELS") == int(const("FP_MAX_LEVELS"))
    assert define("FP_CHUNK") <= int(const("FP_MAX_BARS")) and define("FP_RECENT") <= int(const("FP_MAX_BARS"))
    assert "StringLen(InpToken) < " + const("FP_MIN_TOKEN") in ea
    steps = [float(x) for x in const("FP_STEPS").strip("[]").split(",")]
    ea_steps = sorted(float(x) for x in re.findall(r"MathAbs\(s - ([\d.]+)\) < 1e-9", ea))
    assert ea_steps == steps
    assert re.search(r"\[A-Za-z0-9\._#\+-\]|\[A-Za-z0-9._#\+-\]", relay), "the relay's symbol characters"
    for ch in "._#+-":
        assert f"ch == '{ch}'" in ea, ch


# ---------- a line-by-line copy of BuildBars() ----------
def ea_build_bars(ticks, frm, to, off, step, digits=3):
    """ticks: (time_msc in server time, bid, ask) in time order, as CopyTicksRange returns them for [a, b]."""
    nb = (to - frm) // 300
    a, b = (frm + off) * 1000 - 60000, (to + off) * 1000 - 1
    ticks = [x for x in ticks if a <= x[0] <= b]
    o, h, l, c, sp = [0.0] * nb, [0.0] * nb, [0.0] * nb, [0.0] * nb, [0.0] * nb
    cnt, up, dn, lo, hi = [0] * nb, [0] * nb, [0] * nb, [0] * nb, [0] * nb
    for ms, bid, ask in ticks:                                      # pass 1
        if bid <= 0 or ask <= 0:
            continue
        t = ms // 1000 - off
        if t < frm or t >= to:
            continue
        k = (t - frm) // 300
        mid = (bid + ask) / 2.0
        idx = math.floor(mid / step + 1e-7)
        if cnt[k] == 0:
            o[k] = h[k] = l[k] = mid
            lo[k] = hi[k] = idx
        h[k], l[k], c[k] = max(h[k], mid), min(l[k], mid), mid
        lo[k], hi[k] = min(lo[k], idx), max(hi[k], idx)
        sp[k] += ask - bid
        cnt[k] += 1
    lv = [dict() for _ in range(nb)]
    have, prev, last = False, 0.0, 0
    for ms, bid, ask in ticks:                                      # pass 2: the tick rule on the mid
        if bid <= 0 or ask <= 0:
            continue
        mid = (bid + ask) / 2.0
        if not have:
            prev, have = mid, True
            continue
        d = 1 if mid > prev else -1 if mid < prev else last
        last, prev = d, mid
        if d == 0:
            continue
        t = ms // 1000 - off
        if t < frm or t >= to:
            continue
        k = (t - frm) // 300
        if cnt[k] == 0 or hi[k] - lo[k] + 1 > 600:
            continue
        idx = math.floor(mid / step + 1e-7)
        e = lv[k].setdefault(idx, [0, 0])
        e[0 if d > 0 else 1] += 1
        if d > 0:
            up[k] += 1
        else:
            dn[k] += 1
    out = []
    for k in range(nb):
        if cnt[k] == 0 or hi[k] - lo[k] + 1 > 600:
            continue
        levels = ",".join(f"[{i * step:.2f},{e[0]},{e[1]}]" for i, e in sorted(lv[k].items(), reverse=True) if e[0] or e[1])
        out.append(f'{{"t":{frm + k * 300},"o":{o[k]:.{digits}f},"h":{h[k]:.{digits}f},"l":{l[k]:.{digits}f},"c":{c[k]:.{digits}f},'
                   f'"n":{cnt[k]},"up":{up[k]},"dn":{dn[k]},"sp":{sp[k] / cnt[k]:.3f},"lv":[{levels}]}}')
    return out


def _ticks(seed, frm_server_ms, minutes, start=4300.0):
    rnd, px, out, ms = random.Random(seed), start, [], frm_server_ms
    while ms < frm_server_ms + minutes * 60000:
        px = round(px + rnd.choice([-0.12, -0.05, 0.0, 0.03, 0.07, 0.11]), 2)
        spread = rnd.choice([0.12, 0.16, 0.2, 0.24])
        out.append((ms, round(px, 2), round(px + spread, 2)))
        ms += rnd.randint(150, 2500)
    return out


OFF = 7200                                   # a UTC+2 server
FRM = 1797000000 - 1797000000 % 300          # a candle start, UTC seconds


def test_per_level_counts_equal_quantum_mt5_footprint_on_the_same_ticks():
    ticks = _ticks(11, (FRM + OFF) * 1000 - 60000, 6)             # the minute before the candle, then the candle
    bars = [json.loads(x) for x in ea_build_bars(ticks, FRM, FRM + 300, OFF, 0.5)]
    assert len(bars) == 1
    got = {p: [u, d] for p, u, d in bars[0]["lv"]}
    assert len(got) >= 3 and bars[0]["up"] > 0 and bars[0]["dn"] > 0
    assert sum(u for u, _ in got.values()) == bars[0]["up"] and sum(d for _, d in got.values()) == bars[0]["dn"]
    start = (FRM + OFF) * 1000
    assert bars[0]["n"] == len([x for x in ticks if start <= x[0] < start + 300000])

    def iso(ms):
        return datetime.fromtimestamp((ms // 1000 - OFF), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + f".{ms % 1000:03d}Z"

    def fp(rows):
        r = mt5.footprint([{"time": iso(ms), "bid": b, "ask": a} for ms, b, a in rows], step=0.5)
        assert r["method"] == "TICK_RULE_PROXY"
        return {x["price"]: [int(x["buy"]), int(x["sell"])] for x in r["levels"]}

    # the EA runs the tick rule from the minute before the candle and counts the candle's ticks only; mt5.py over that
    # minute and the candle, minus mt5.py over the minute alone, is the same count
    both, minute = fp([x for x in ticks if x[0] < start + 300000]), fp([x for x in ticks if x[0] < start])
    for p, (u, d) in minute.items():
        both[p][0] -= u
        both[p][1] -= d
    assert {p: v for p, v in both.items() if v[0] or v[1]} == got


@node
def test_the_relay_accepts_what_the_ea_writes_and_refuses_a_tampered_copy():
    ticks = _ticks(5, (FRM + OFF) * 1000 - 60000, 61, start=4321.5)
    bars = ea_build_bars(ticks, FRM, FRM + 12 * 300, OFF, 0.5)
    assert len(bars) == 12
    body = '{"v":1,"sym":"XAUUSD","tf":300,"step":0.50,"off":7200,"sent":%d,"bars":[%s]}' % ((FRM + 3600) * 1000, ",".join(bars))
    bad = body.replace('"up":', '"up":1', 1)
    js = (f"import {{ fpParse }} from {json.dumps(RELAY)};\n"
          f"const now = {(FRM + 3600) * 1000};\n"
          f"const a = fpParse({json.dumps(body)}, now), b = fpParse({json.dumps(bad)}, now);\n"
          "console.log(JSON.stringify({ ok: a.ok, why: a.why || null, n: a.ok ? a.bars.length : 0, badOk: b.ok, badWhy: b.why || null }));")
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True)
    out = json.loads(r.stdout)
    assert out["ok"], out["why"]
    assert out["n"] == 12
    assert not out["badOk"] and re.search("tick counts|add up", out["badWhy"])
    for step in (0.1, 0.25, 1.0):
        bs = ea_build_bars(ticks, FRM, FRM + 600, OFF, step)
        body = '{"v":1,"sym":"XAUUSD","tf":300,"step":%s,"off":7200,"sent":0,"bars":[%s]}' % (f"{step:.2f}", ",".join(bs))
        js = f"import {{ fpParse }} from {json.dumps(RELAY)};\nconsole.log(JSON.stringify(fpParse({json.dumps(body)}, {(FRM + 3600) * 1000})));"
        res = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, check=True).stdout)
        assert res["ok"], (step, res.get("why"))
