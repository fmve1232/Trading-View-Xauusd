"""Hourly check of the cloud live-tick source against independent prices (operator 2026-12-16: "please ensure that we
have an independent and cloud source of live tick data before implementation"; then "Yes, build the hourly live-tick
check and open the PR"). Read only: it never changes the relay, the engine, the alerts or the site.

For one complete hour H (by default the hour that ended at least 60 minutes before the run, so that every source has
published it and the relay still holds it: the relay keeps 4 hours of minute bars):
  relay  GET <relay>/tape: the cloud stream's per-minute gold bars (OANDA's price via Finnhub) and 5-minute tick candles
  td     Twelve Data XAU/USD 1-minute bars: spot, a different vendor, the engine's own source (1 call an hour)
  gc     Yahoo GC=F 1-minute bars: COMEX gold futures, a different market, no key; the hour's median futures premium is
         removed before the prices are compared
  duka   Dukascopy XAUUSD ticks for the hour: spot from a Swiss bank's feed; one request, its refusals are recorded and
         never got round (docs/qpee/DUKASCOPY_TERMS.md)
  ct     the operator's cTrader DEMO account's gold mid, per minute, streamed by the same relay (relay/ctrader.js, operator
         2026-12-18), when it is set up: the relay's OANDA minutes against cTrader's, and cTrader's against Twelve Data's.
         Shown, never judged: the pass rule stays as stated before the first check
and per hour: coverage (the reference's trading minutes that the relay also has), price agreement (|close difference| per
minute: median, 95th percentile, maximum, and a histogram), the relay's own state (stream open, budget paused, the day's
messages, the age of its last tick) and a verdict. One JSON line per hour goes to the log: counts and differences only,
never a price or a tick. `report` reads the log and applies the pass rule stated before the first check
(docs/data/TICK_SOURCE_CHECK.md).

  python3 audit/tools/tick_source_check.py check  --relay wss://host/stream --log tickcheck.jsonl [--hour H --force]
  python3 audit/tools/tick_source_check.py report --log tickcheck.jsonl [--days 14]

Standard library only. The Twelve Data key is read from TWELVEDATA_API_KEY and never printed."""
from __future__ import annotations

import argparse
import json
import lzma
import os
import re
import statistics
import struct
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
UA = {"User-Agent": "xauusd-tick-source-check/1 (read-only, hourly)", "Cache-Control": "no-cache"}

# per-hour verdict thresholds and the 14-day pass rule (docs/data/TICK_SOURCE_CHECK.md; stated before the first check)
MIN_MARKET_MINUTES = 30        # an hour with fewer trading minutes is "closed" and gets no verdict
HOUR_COVERAGE = 0.98           # the relay must have >= 98 % of the reference's minutes in the hour
HOUR_MEDIAN = 0.50             # $: median |1-minute close difference| against Twelve Data
HOUR_P95 = 1.50                # $: 95th percentile of the same
PASS = {"reach": 0.99, "coverage": 0.99, "median": 0.50, "p95": 1.50, "reference": 0.95, "min_hours": 200}
BIN = 0.05                     # $ width of the |difference| histogram; the last bin holds everything above 5.00
NBINS = 101


def redact(text: str) -> str:
    text = re.sub(r"(?i)(api_?key|token|key)=[^&\s'\")]+", r"\1=***", str(text))
    v = os.environ.get("TWELVEDATA_API_KEY", "").strip()
    return text.replace(v, "***") if len(v) >= 8 else text


def gold_shut(t: datetime) -> bool:
    """quantum.data.sources.gold_shut for one minute: Friday 17:00 -> Sunday 18:00 New York and the daily break
    17:00-18:00 New York (Monday-Thursday), on New York wall-clock time (tests/test_tick_source_check.py compares them)."""
    ny = t.astimezone(NY)
    wd, hr = ny.weekday(), ny.hour
    return wd == 5 or (wd == 4 and hr >= 17) or (wd == 6 and hr < 18) or (wd <= 3 and hr == 17)


def target_hour(now: datetime) -> datetime:
    """The complete hour that ended at least 60 minutes before `now`."""
    return (now - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)


# ---------------------------------------------------------------- parsing (pure)
def relay_minutes(tape: dict, h0: datetime) -> dict[int, tuple]:
    """{minute start (s): (o, h, l, c)} of the relay's minute bars inside [h0, h0 + 1 h)."""
    a, b = int(h0.timestamp()), int(h0.timestamp()) + 3600
    out = {}
    for x in tape.get("minutes") or []:
        t = int(x[0] // 1000)
        if a <= t < b and all(isinstance(v, (int, float)) for v in x[1:5]):
            out[t] = (float(x[1]), float(x[2]), float(x[3]), float(x[4]))
    return out


def relay_candles(tape: dict, h0: datetime) -> list[dict]:
    a = int(h0.timestamp())
    return [c for c in tape.get("candles") or [] if a <= int(c.get("t", -1)) < a + 3600]


def td_minutes(j: dict, h0: datetime) -> dict[int, tuple]:
    """Twelve Data time_series (timezone=UTC) -> {minute start (s): (o, h, l, c)} inside the hour."""
    a = int(h0.timestamp())
    out = {}
    for v in j.get("values") or []:
        t = int(datetime.strptime(v["datetime"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp())
        if a <= t < a + 3600:
            try:
                out[t] = tuple(float(v[k]) for k in ("open", "high", "low", "close"))
            except (KeyError, TypeError, ValueError):
                continue
    return out


def yahoo_minutes(j: dict, h0: datetime) -> dict[int, tuple]:
    """Yahoo chart API (interval=1m) -> {minute start (s): (o, h, l, c)} inside the hour; null bars dropped."""
    res = ((j.get("chart") or {}).get("result") or [None])[0] or {}
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    a = int(h0.timestamp())
    out = {}
    for i, t in enumerate(ts):
        t = int(t) - int(t) % 60
        vals = [(q.get(k) or [None] * len(ts))[i] for k in ("open", "high", "low", "close")]
        if a <= t < a + 3600 and all(isinstance(v, (int, float)) for v in vals):
            out[t] = tuple(float(v) for v in vals)
    return out


def duka_ticks(raw: bytes, h0: datetime, ref_level: float | None) -> list[tuple[int, float]]:
    """Dukascopy .bi5 (LZMA alone; records >IIIff: ms, ask, bid, ask volume, bid volume) -> [(ms since epoch, mid)].
    The point size is chosen so that the mid lands nearest the relay's level (as xcheck_dukascopy.detect_divisor)."""
    if not raw:
        return []
    buf = lzma.decompress(raw, format=lzma.FORMAT_ALONE)
    recs = [struct.unpack(">IIIff", buf[i:i + 20]) for i in range(0, len(buf) - len(buf) % 20, 20)]
    if not recs:
        return []
    mids = [(r[1] + r[2]) / 2 for r in recs]
    div = 1000.0
    if ref_level:
        mid0 = statistics.median(mids)
        div = min((1000.0, 100.0, 10.0, 100000.0), key=lambda d: abs(mid0 / d - ref_level))
    base = int(h0.timestamp() * 1000)
    return [(base + r[0], m / div) for r, m in zip(recs, mids)]


# ---------------------------------------------------------------- comparison (pure)
def quant(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def hist(xs: list[float]) -> list[int]:
    h = [0] * NBINS
    for x in xs:
        h[min(int(x / BIN + 1e-9), NBINS - 1)] += 1
    return h


def compare(relay: dict[int, tuple], ref: dict[int, tuple], market: set[int], basis: bool = False) -> dict:
    """Coverage and agreement of the relay's minutes against a reference's, on the reference's trading minutes.
    With basis=True (futures) the median close premium is removed first and the 1-minute return correlation added."""
    refm = sorted(t for t in ref if t in market)
    both = [t for t in refm if t in relay]
    out = {"ok": True, "minutes": len(refm), "both": len(both), "missing_in_relay": len(refm) - len(both),
           "coverage": round(len(both) / len(refm), 4) if refm else None}
    if not both:
        return {**out, "close_abs": None, "hl_abs": None, "hist": hist([])}
    prem = statistics.median(ref[t][3] - relay[t][3] for t in both) if basis else 0.0
    d = [abs(relay[t][3] - (ref[t][3] - prem)) for t in both]
    hl = [abs(relay[t][1] - (ref[t][1] - prem)) for t in both] + [abs(relay[t][2] - (ref[t][2] - prem)) for t in both]
    st = lambda xs: {"median": round(statistics.median(xs), 3), "p95": round(quant(xs, 0.95), 3), "max": round(max(xs), 3)}
    out.update(close_abs=st(d), hl_abs=st(hl), hist=hist(d))
    if not basis:                                       # a steady offset (bid against mid, say) shows here, not as noise
        out["bias"] = round(statistics.median(relay[t][3] - ref[t][3] for t in both), 3)
    if basis:
        out["basis"] = round(prem, 2)
        r1 = [(relay[b][3] - relay[a][3], ref[b][3] - ref[a][3]) for a, b in zip(both, both[1:]) if b - a == 60]
        out["ret_corr"] = round(_corr([x for x, _ in r1], [y for _, y in r1]), 3) if len(r1) >= 10 else None
    return out


def _corr(x: list[float], y: list[float]) -> float:
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def compare_duka(relay: dict[int, tuple], ticks: list[tuple[int, float]], market: set[int]) -> dict:
    """Relay minutes against Dukascopy ticks folded into minutes: coverage, |close difference|, and ticks per hour."""
    ref: dict[int, list] = {}
    for ms, p in ticks:
        t = ms // 1000 - (ms // 1000) % 60
        b = ref.setdefault(t, [p, p, p, p])
        b[1], b[2], b[3] = max(b[1], p), min(b[2], p), p
    r = compare(relay, {t: tuple(v) for t, v in ref.items()}, market)
    return {**r, "ticks": len(ticks)}


def no_trade(rec: dict) -> bool:
    """A holiday hour on the weekday calendar (Christmas, New Year): Twelve Data answered with no minute in the hour, and
    every other source that answered (the relay, the futures, Dukascopy, at least one of them) has none either."""
    td, rl, gc, du = (rec.get(k) or {} for k in ("td", "relay", "gc", "duka"))
    if not (td.get("ok") and td.get("minutes") == 0):
        return False
    others = [(rl.get("ok"), rl.get("minutes_in_market")), (gc.get("ok"), gc.get("minutes")), (du.get("ok"), du.get("ticks"))]
    return any(ok for ok, _ in others) and not any(ok and n for ok, n in others)


def verdict(rec: dict) -> str:
    if rec["market_minutes"] < MIN_MARKET_MINUTES:
        return "CLOSED"
    if no_trade(rec):
        return "NO_TRADE"
    rl = rec["relay"]
    if not rl.get("ok"):
        return "RELAY_DOWN"
    if rl.get("paused"):
        return "PAUSED"
    td = rec.get("td") or {}
    if not td.get("ok") or not td.get("minutes"):
        return "NO_REFERENCE"
    if td["coverage"] is None or td["coverage"] < HOUR_COVERAGE:
        return "GAPS"
    ca = td.get("close_abs") or {}
    if ca.get("median") is None or ca["median"] > HOUR_MEDIAN or ca["p95"] > HOUR_P95:
        return "DIVERGENT"
    return "OK"


def build_record(h0: datetime, checked: datetime, tape: dict | None, relay_err: str | None,
                 td: dict | None, td_err: str | None, gc: dict | None, gc_err: str | None,
                 duka_raw: bytes | None, duka_err: str | None) -> dict:
    """One hour's record from what each source returned (None + an error string where it failed)."""
    a = int(h0.timestamp())
    market = {t for t in range(a, a + 3600, 60) if not gold_shut(datetime.fromtimestamp(t, UTC))}
    rec = {"v": 1, "hour": h0.strftime("%Y-%m-%dT%H:%MZ"), "checked": checked.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "market_minutes": len(market)}
    if tape is None:
        rec["relay"] = {"ok": False, "why": relay_err}
        rm = {}
    else:
        m = tape.get("meta") or {}
        rm = relay_minutes(tape, h0)
        cs = relay_candles(tape, h0)
        seen = m.get("seen")
        rec["relay"] = {"ok": True, "status": tape.get("status"), "stream_open": m.get("open"), "market_open": m.get("market_open"),
                        "paused": bool(m.get("paused")), "always_on": m.get("always_on"), "msgs_today": m.get("msgs_today"),
                        "last_tick_age_s": round((checked.timestamp() * 1000 - seen) / 1000) if isinstance(seen, (int, float)) else None,
                        "minutes": len(rm), "minutes_in_market": len([t for t in rm if t in market]),
                        "candles": len(cs), "ticks": sum(int(c.get("n") or 0) for c in cs)}
        if relay_err:
            rec["relay"]["first_try"] = relay_err           # answered on the retry
    rec["td"] = compare(rm, td_minutes(td, h0), market) if td is not None else {"ok": False, "why": td_err}
    rec["gc"] = compare(rm, yahoo_minutes(gc, h0), market, basis=True) if gc is not None else {"ok": False, "why": gc_err}
    ct = (tape or {}).get("ct") or {}
    if (ct.get("meta") or {}).get("configured"):
        ctm = relay_minutes({"minutes": ct.get("minutes")}, h0)
        cm = ct.get("meta") or {}
        rec["ct"] = {**compare(rm, ctm, market), "status": str(cm.get("status") or "")[:40], "minutes_in_market": len([t for t in ctm if t in market])}
        rec["ct_td"] = compare(ctm, td_minutes(td, h0), market) if td is not None else {"ok": False, "why": td_err}
    if duka_raw is not None:
        lvl = statistics.median(v[3] for v in rm.values()) if rm else None
        try:
            rec["duka"] = compare_duka(rm, duka_ticks(duka_raw, h0, lvl), market)
        except (lzma.LZMAError, struct.error) as e:
            rec["duka"] = {"ok": False, "why": f"unreadable file: {type(e).__name__}"}
    else:
        rec["duka"] = {"ok": False, "why": duka_err}
    rec["verdict"] = verdict(rec)
    return rec


# ---------------------------------------------------------------- the 14-day report (pure)
def pooled_quantile(h: list[int], q: float) -> float | None:
    n = sum(h)
    if not n:
        return None
    k, acc = q * (n - 1), 0
    for i, c in enumerate(h):
        acc += c
        if acc > k:
            return round((i + 0.5) * BIN, 3) if i < NBINS - 1 else None   # the open top bin has no upper edge
    return None


def report(records: list[dict], days: int = 14, end: datetime | None = None) -> dict:
    end = end or datetime.now(UTC)
    start = end - timedelta(days=days)
    rs = {}
    for r in records:                                   # one record per hour: the latest check wins
        t = datetime.strptime(r["hour"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
        if start <= t < end:
            rs[r["hour"]] = r
    rs = list(rs.values())
    mk = [r for r in rs if r["verdict"] not in ("CLOSED", "NO_TRADE")]
    reached = [r for r in mk if r["relay"].get("ok")]
    with_ref = [r for r in mk if (r.get("td") or {}).get("ok") and (r["td"].get("minutes") or 0) > 0]
    ref_min = sum(r["td"]["minutes"] for r in with_ref)
    both = sum(r["td"]["both"] for r in with_ref)
    h = [0] * NBINS
    for r in with_ref:
        h = [a + b for a, b in zip(h, r["td"].get("hist") or [0] * NBINS)]
    med, p95 = pooled_quantile(h, 0.5), pooled_quantile(h, 0.95)
    last = target_hour(end) + timedelta(hours=1)          # hours a run at `end` could have checked
    cal, t = 0, start.replace(minute=0, second=0, microsecond=0)
    while t < min(end, last):
        a = int(t.timestamp())
        cal += t >= start and sum(not gold_shut(datetime.fromtimestamp(x, UTC)) for x in range(a, a + 3600, 60)) >= MIN_MARKET_MINUTES
        t += timedelta(hours=1)
    bias = [r["td"]["bias"] for r in with_ref if r["td"].get("bias") is not None]
    ctr = [r for r in mk if (r.get("ct") or {}).get("close_abs")]                # shown, never judged
    ctd = [r for r in mk if (r.get("ct_td") or {}).get("close_abs")]
    counts = {}
    for r in rs:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    m = {"hours_logged": len(rs), "market_hours": len(mk), "calendar_hours": cal, "verdicts": counts,
         "bias": round(statistics.median(bias), 3) if bias else None,
         "ct_hours": len(ctr), "ct_median": round(statistics.median(r["ct"]["close_abs"]["median"] for r in ctr), 3) if ctr else None,
         "ct_td_median": round(statistics.median(r["ct_td"]["close_abs"]["median"] for r in ctd), 3) if ctd else None,
         "reach": round(len(reached) / len(mk), 4) if mk else None,
         "reference": round(len(with_ref) / len(mk), 4) if mk else None,
         "coverage": round(both / ref_min, 4) if ref_min else None, "median": med, "p95": p95,
         "paused_hours": sum(1 for r in mk if r["relay"].get("paused"))}
    fails = []
    if len(mk) < PASS["min_hours"] or m["reference"] is None or m["reference"] < PASS["reference"]:
        m["verdict"] = "NOT ENOUGH DATA"
    else:
        if m["reach"] < PASS["reach"]:
            fails.append(f"relay answered {m['reach']:.1%} of market hours (needs {PASS['reach']:.0%})")
        if m["coverage"] is None or m["coverage"] < PASS["coverage"] or m["paused_hours"]:
            fails.append(f"minute coverage {m['coverage']} with {m['paused_hours']} paused hours (needs {PASS['coverage']:.0%} and none paused)")
        if med is None or med > PASS["median"] or p95 is None or p95 > PASS["p95"]:
            fails.append(f"median / 95th percentile |close difference| {med} / {p95} (needs <= {PASS['median']} / {PASS['p95']})")
        m["verdict"] = "PASS" if not fails else "FAIL"
    m["fails"] = fails
    m["window"] = [start.strftime("%Y-%m-%d %H:%MZ"), end.strftime("%Y-%m-%d %H:%MZ")]
    return m


def report_md(m: dict, last: dict | None) -> str:
    lines = [f"### Live tick source check: {m['verdict']}", "",
             f"Window {m['window'][0]} to {m['window'][1]} · {m['hours_logged']} hours logged, {m['market_hours']} with gold trading · verdicts {m['verdicts']}", "",
             "| Measure | Value | Pass rule |", "|---|---|---|",
             f"| Relay answered | {m['reach']} | >= {PASS['reach']} |",
             f"| Twelve Data reference available | {m['reference']} | >= {PASS['reference']} |",
             f"| Minute coverage (relay minutes / reference minutes) | {m['coverage']} | >= {PASS['coverage']}, no paused hour ({m['paused_hours']}) |",
             f"| Median \\|1-minute close difference\\| ($) | {m['median']} | <= {PASS['median']} |",
             f"| 95th percentile ($) | {m['p95']} | <= {PASS['p95']} |",
             f"| Market hours checked (of {m['calendar_hours']} on the weekday calendar; holidays: {m['verdicts'].get('NO_TRADE', 0)}) | {m['market_hours']} | >= {PASS['min_hours']} |",
             f"| Median hourly offset, relay minus Twelve Data ($; shown, not a pass rule) | {m['bias']} | |",
             f"| cTrader demo: hours compared; median hourly median \\|OANDA − cTrader\\| and \\|cTrader − Twelve Data\\| ($; shown, not a pass rule) | {m['ct_hours']}; {m['ct_median']}; {m['ct_td_median']} | |"]
    if m["fails"]:
        lines += ["", "Failing: " + "; ".join(m["fails"])]
    if last:
        lines += ["", f"Last hour checked: {last['hour']} · {last['verdict']} · relay {json.dumps(last['relay'])}"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- network (thin)
def _get(url: str, timeout: int = 30) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def https_base(relay: str) -> str:
    return re.sub(r"/stream/?$", "", re.sub(r"^ws", "http", relay.strip())).rstrip("/")


def fetch_all(relay: str, h0: datetime, get=_get, sleep=time.sleep) -> tuple:
    """Each source once, in turn; a failure is recorded (redacted), never retried round a refusal."""
    out, tape, first = [], None, None
    for wait in (0, 15):                                  # the relay is ours: one retry after a network error or a 5xx
        if wait:
            sleep(wait)
        try:
            tape = json.loads(get(https_base(relay) + "/tape"))
            break
        except urllib.error.HTTPError as e:
            first = first or f"HTTP {e.code}"
            if e.code < 500:
                break
        except Exception as e:
            first = first or redact(f"{type(e).__name__}: {e}")
    out += [tape, first]                                  # with a tape, the error is the first try's (kept as first_try)
    key = os.environ.get("TWELVEDATA_API_KEY", "").strip()
    if key:
        try:
            j = json.loads(get("https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=1min&outputsize=200"
                               f"&timezone=UTC&order=ASC&apikey={key}"))
            out += ([j, None] if j.get("status") == "ok" else [None, redact(f"twelvedata: {j.get('message', j.get('status'))}")])
        except Exception as e:
            out += [None, redact(f"{type(e).__name__}: {e}")]
    else:
        out += [None, "no TWELVEDATA_API_KEY"]
    try:
        out += [json.loads(get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1m&range=2d&includePrePost=true")), None]
    except Exception as e:
        out += [None, redact(f"{type(e).__name__}: {e}")]
    url = (f"https://datafeed.dukascopy.com/datafeed/XAUUSD/{h0.year}/{h0.month - 1:02d}/{h0.day:02d}/{h0.hour:02d}h_ticks.bi5")
    raw, why = None, None
    for wait in (0, 30):                                  # one retry after a pause, as the QPEE downloader; never more
        if wait:
            sleep(wait)
        try:
            raw = get(url, timeout=40)
            break
        except urllib.error.HTTPError as e:
            why = f"HTTP {e.code}"
            if e.code != 429:
                break
        except Exception as e:
            why = f"{type(e).__name__}"
    out += [raw, None if raw is not None else why]
    return tuple(out)


# ---------------------------------------------------------------- command line
def read_log(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--relay", required=True, help="the relay's stream address (wss://host/stream) or its https base")
    c.add_argument("--log", required=True)
    c.add_argument("--hour", help="the hour to check, YYYY-MM-DDTHH:00Z (default: the hour that ended >= 60 min ago)")
    c.add_argument("--force", action="store_true", help="check the hour even when the log already has it (the latest record wins)")
    r = sub.add_parser("report")
    r.add_argument("--log", required=True)
    r.add_argument("--days", type=int, default=14)
    a = ap.parse_args(argv)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if a.cmd == "check":
        now = datetime.now(UTC)
        h0 = datetime.strptime(a.hour, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC) if a.hour else target_hour(now)
        if h0.minute or h0 + timedelta(hours=1) > now:
            print(f"{h0:%Y-%m-%dT%H:%MZ} is not a complete hour yet (or not on the hour): nothing checked, nothing logged")
            return 2
        log = read_log(a.log)
        if not a.force and any(r.get("hour") == h0.strftime("%Y-%m-%dT%H:%MZ") for r in log):
            print(f"{h0:%Y-%m-%dT%H:%MZ} is already in the log: nothing fetched, nothing written")
            return 0
        a0 = int(h0.timestamp())
        if all(gold_shut(datetime.fromtimestamp(t, UTC)) for t in range(a0, a0 + 3600, 60)):
            rec = build_record(h0, now, None, "not fetched: gold does not trade in this hour", None, "not fetched",
                               None, "not fetched", None, "not fetched")     # no call spent on a shut hour
        else:
            rec = build_record(h0, now, *fetch_all(a.relay, h0))
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        print(json.dumps({k: rec[k] for k in ("hour", "verdict", "market_minutes")}), json.dumps(rec["relay"]))
        log.append(rec)
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(report_md(report(log), rec))
        return 0
    m = report(read_log(a.log), a.days)
    print(report_md(m, None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
