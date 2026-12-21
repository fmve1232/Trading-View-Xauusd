"""Alerts for newly CONFIRMED events (all optional, all free):
  NTFY_TOPIC            ntfy.sh topic -> phone push via the free ntfy app, no account
  TELEGRAM_BOT_TOKEN +  TELEGRAM_CHAT_ID
  DISCORD_WEBHOOK_URL

Only events on bars that closed since the previous run are sent (state kept in the data
store), so a re-run never repeats an alert. Prices are shown with the MT5 offset from the
MT5_PRICE_OFFSET variable (display only, like the Pine input).

YOUR PLAN (operator, 2026-11-01): under every SIGNAL alert, the operator's own trade on that signal. Fixed money
stop and target at a fixed lot, priced from the signal's entry; then ONE follow-up alert when that TP or SL is hit
(TP first = the trade closes in profit). Variables: PLAN_LOT (0.5), PLAN_SL_USD (650), PLAN_TP_USD (650),
PLAN_COST_PER_LOT ($26 round trip: commission ~$6.5 + ~$0.20 spread x 100 oz); PLAN=0 turns it off. Display only:
the engine, its plan and the forward test are unchanged. The TP-first figure is geometry, SL / (TP + SL), measured
within 0.3 points on 139,754 entries 2020-2022 (research/B5 and B6 found no signal that beats it).
TWO TARGETS (operator, 2026-11-06: "TP1 +$13, TP2 +$20"): PLAN_TP2_USD ($1,000 = $20 at 0.5 lot; 0 = one TP). The
trade is two half positions with the same SL: one closes at TP1 (PLAN_TP_USD), then the other's SL moves to the fill
(break-even) and it runs to TP2. Results: SL (both halves), TP1 then BE, or TP1 then TP2. With no edge its expected
value equals one TP at TP1 (the rest reaches TP2 before the fill TP1 / TP2 of the time), so break-even is unchanged.
After TP1 a 5m bar touching TP2 and the fill counts as break-even unless it opened beyond TP2.
Plans are resolved on the 5-minute path when the same feed's 5m bars cover the signal's close (the trade_race and
B9 rules: a 5m bar touching both levels is a loss unless it opened beyond the TP); otherwise on the signal's own
timeframe. On 1h / 4h a whole bar can span both levels, and its close came up to 4 h after the touch (audit
2026-11-05). LADDER: the driftless odds of +$10 / +$13 / +$15 / +$20 before the plan's stop (B13-0: within 0.5 points
of S / (T + S) on 2020-2022 and on the live window), and whether two stops in one day fit a daily loss limit
(ACCOUNT_USD 25,000, DAILY_LIMIT_PCT 5).

Structure / sweep alerts (Pine line v49): one line per closed bar on which the engine's BOS, CHoCH, MSS
or a PDH/PDL/PWH/PWL/PMH/PML sweep first appears, plus the separately registered H2 / H3 / H4 setups. They are
information, not entries; the DECISION is unchanged. ALERT_STRUCTURE=0 turns them off.

MT5 vs the site (operator, 2026-11-03): the broker's prices differ from the site's feed by a variable amount, and an
alert arrives minutes after the bar closed (a run every 15 min; median 6-7 min, a 5m signal up to ~17 min). So every
SIGNAL alert also carries:
  ON MT5   SL and TP as distances from YOUR fill ($650 / $650 = $13.00 at 0.5 lot), right at any broker price;
  TIMING   the bar close in UTC, MT5 server time and local time, the alert's delay, and the price move since the
           signal (the 5m forming bar of the same download, else the last close);
  LATE     when that move is >= PLAN_LATE_FRAC (0.30) of the stop: the alert's levels are stale (a discipline rule,
           not a measured edge: no tested signal beats SL / (TP + SL), so neither does skipping).
STALE-SIGNAL PROTECTION (operator, 2026-11-11, after the 2026-11-10 outage): every new trade alert is FRESH (<= 15 min
after the close: unchanged), DELAYED (15-60 min: only after a fresh live-price check, labelled) or NOT ACTIONABLE
(> 60 min or the check failed: no plan, one summary line, results website-only). See freshness(); records unchanged.
MT5 server time = New York + 7 h (UTC+2 in the northern winter, UTC+3 in summer: most prop-firm brokers);
MT5_SERVER_UTC_OFFSET (hours) fixes another offset. Local time: ALERT_LOCAL_TZ (Asia/Karachi). A TP / SL follow-up
decided by less than FEED_MARGIN ($0.50) on the site's prices says to confirm it in MT5.

LIQUIDITY (operator, 2026-11-03), once per pool per trading day (ALERT_LIQUIDITY=0 turns them off):
  NEAR   the live price within LIQ_NEAR_USD ($5) of a pool on the side it has not reached and not traded through
         today: previous day / week / month high or low, equal highs / lows (the 15m dashboard's pools);
  GRAB   the engine's own SWEEP on a closed bar (wick through, close back), per timeframe;
  BREAK  a closed bar beyond a previous day / week high or low it had not closed beyond the bar before.
Information, not trade signals (sweeps and breaks did not beat break-even on 2020-2022 data, research B2 / B3). They
replace the per-bar SWEEP tags of the structure line, which fired on every bar near the same pool.

DELIVERY INTEGRITY (P-0, operator 2026-11-14, after plan #12's opening alert was lost on 13 Nov): every phone message
carries a tag (ntfy Tags "xq-<key>", the key derived from its events), is retried once after a retryable failure
(ntfy's cache is checked first, so a message that did arrive is not sent twice; a resend says RESENT), is recorded per
attempt with its full text (<store>/notifications/<YYYY-MM-DD>.jsonl, copied to the forward ledger) and ends
DELIVERY_UNCONFIRMED when a server accepted it: nothing confirms the phone showed it. When a plan's opening alert
failed on every channel, every later message of that plan (REPEAT, TP / SL follow-up) repeats the plan's own levels and
says the original was not delivered, and the next accepted message opens with a DELIVERY WARNING. Plans, levels,
results and records are unchanged by any of this. DELIVERY_RETRY=0 turns the retry and the cache checks off.
Server acceptance is never called delivery (operator decision B, 2026-11-26): each message's records carry the separate
statuses SENT_TO_NTFY, PHONE_DELIVERY, PHONE_DISPLAY, SEND_FAILED and RETRY_ATTEMPTED (delivery_status); the two in
the middle are NOT_VERIFIABLE, because no configured channel reports them.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import confirm_entry as C1
from . import breakouts, entry_intel, keyzones, shadow, sweeps
from .data.sources import redact as _src_redact
from .data.sources import requests

STATE = "alerts_state.json"
PLAN_TRACK_SEC = 3 * 86400          # a plan with no TP / SL after 3 days gets one "still open" alert and is dropped
PLAN_MAX_OPEN = 60
PLAN_LOG = 30                       # closed plans kept for the website
VALIDATION = "plan_validation.json"   # every closed plan, kept in the data store for the daily / weekly validation
VALIDATION_MAX = 5000
MIN_N = 30                            # a group is called WEAK / STRONG only with at least this many results ...
NY = ZoneInfo("America/New_York")     # ... and a 95% interval that excludes break-even
TF_SEC = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}
SESSIONS = ((0, 7, "Asia"), (7, 12, "London"), (12, 16, "London+NY"), (16, 21, "New York"), (21, 24, "Rollover"))
LATE_FRAC = 0.30     # a move since the signal of 30% of the stop marks the alert LATE (declared 2026-11-03, before use)
FEED_MARGIN = 0.50   # $ of price: a TP / SL decided by less than this on the site's feed may differ on the broker's


def channels() -> list[str]:
    """Which phone / chat channels are configured (names only, never the values)."""
    out = []
    if os.environ.get("NTFY_TOPIC", "").strip():
        out.append("ntfy")
    if os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() and os.environ.get("TELEGRAM_CHAT_ID", "").strip():
        out.append("telegram")
    if os.environ.get("DISCORD_WEBHOOK_URL", "").strip():
        out.append("discord")
    return out


def _fmt(x, off=0.0):
    return "—" if x is None else f"{x + off:.2f}"


# ---------------- MT5 vs the site: clocks, the price now, and how late an alert is ----------------
def json_safe(x):
    """A copy with every NaN / infinite float replaced by None. index.json carries this report, and the browser's JSON.parse
    rejects NaN: the validation block's empty "today" / "this week" (rate = NaN when nothing was decided) made the whole
    alerts block unreadable on most days (found 2026-11-07). The state file keeps its own values."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: json_safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [json_safe(v) for v in x]
    return x


def _env_float(k: str, d: float) -> float:
    try:
        v = float(os.environ.get(k, "") or d)
    except ValueError:
        return d
    return v if math.isfinite(v) else d


def mt5_clock(t: int) -> datetime:
    """Wall-clock time on the MT5 server: New York + 7 h unless MT5_SERVER_UTC_OFFSET (hours) is set."""
    v = os.environ.get("MT5_SERVER_UTC_OFFSET", "").strip()
    if v:
        try:
            h = float(v)
            if -14 <= h <= 14:
                return datetime.fromtimestamp(t, timezone(timedelta(hours=h)))
        except ValueError:
            pass
    return datetime.fromtimestamp(t, NY) + timedelta(hours=7)


def local_clock(t: int) -> datetime:
    try:
        tz = ZoneInfo(os.environ.get("ALERT_LOCAL_TZ", "").strip() or "Asia/Karachi")
    except (ValueError, KeyError, OSError):
        tz = ZoneInfo("Asia/Karachi")
    return datetime.fromtimestamp(t, tz)


def clocks(t: int) -> str:
    """'06:30 UTC = 08:30 MT5 = 11:30 PKT' for one instant."""
    loc = local_clock(t)
    return f"{datetime.fromtimestamp(t, timezone.utc):%H:%M} UTC = {mt5_clock(t):%H:%M} MT5 = {loc:%H:%M} {loc.tzname()}"


def price_now(payloads: dict, tf: str) -> dict | None:
    """The newest price of this run's download: the 5m forming bar (then this timeframe's), else the last closed bar.
    {'px', 't' (when it was read, or the bar's close), 'live' (forming bar or not)}. The 5m price is used only when
    it comes from the same source as the signal (futures trade $10-30 over spot: a mixed pair would fake a move)."""
    own, m5 = payloads.get(tf), payloads.get("5m")
    if not own or own["meta"].get("synthetic"):
        return None
    same = m5 and not m5["meta"].get("synthetic") and m5["meta"].get("price_source") == own["meta"].get("price_source")
    order = [m5, own] if same else [own]
    for p in order:
        fb = p["meta"].get("forming") or {}
        if fb.get("c") is not None and p["meta"].get("generated_utc"):
            return {"px": float(fb["c"]), "t": int(datetime.fromisoformat(p["meta"]["generated_utc"]).timestamp()), "live": True}
    for p in order:
        ch = p.get("chart") or {}
        c, t = ch.get("c") or [], ch.get("t") or []
        k = next((i for i in range(len(c) - 1, -1, -1) if c[i] is not None), None)
        if k is not None and k < len(t):
            return {"px": float(c[k]), "t": int(t[k]) + TF_SEC.get(p["meta"].get("tf"), 0), "live": False}
    return None


def alert_timing(m: dict, tf: str, now: dict | None, pl: dict | None) -> dict | None:
    """How late this SIGNAL alert is and how far price has moved since the signal close (+ = toward TP)."""
    if not now or now.get("t") is None or m.get("px") is None:
        return None
    t_close = int(m["t"]) + TF_SEC.get(tf, 0)
    stop = pl["sl_px"] if pl else abs(m["px"] - m["sl"]) if m.get("sl") is not None else None
    frac = _env_float("PLAN_LATE_FRAC", LATE_FRAC)
    out = {"t_close": t_close, "t_alert": int(now["t"]), "delay_min": max(0, round((now["t"] - t_close) / 60)),
           "px_now": None, "t_px": None, "live": None, "move": None, "limit": None, "late": False}
    if now.get("px") is not None:
        mv = (now["px"] - m["px"]) * m["dir"]
        out.update(px_now=now["px"], t_px=now.get("t_px"), live=now.get("live"), move=round(mv, 2))
        if stop:
            out["limit"] = round(frac * stop, 2)
            out["late"] = abs(mv) >= frac * stop
    return out


# ---------------- stale-signal protection (operator, 2026-11-11: "Historical signals recovered after an outage must never be
# presented as fresh actionable trading opportunities"; "Require fresh market-price validation before issuing any
# recovered or delayed trading plan") ----------------
# Every new trade alert (engine signal plan, SETUP, 4h breakout, grab test trade) is classified by its delay after the
# bar close, BEFORE it is presented; records are written exactly as before (the registered tests count signals from
# their close, not from the alert), only the phone presentation changes:
#   FRESH           delay <= FRESH_SEC: unchanged (normal in-session alerts measured 2.2-7.8 min after the close, 41 of
#                   41, 2026-11-03..11; a run every 15 min)
#   DELAYED         FRESH_SEC < delay <= RECOVERY_SEC: issued only after a fresh market-price check (a live quote read
#                   at most PRICE_FRESH_SEC before the alert; the move since the signal inside the LATE limit; the stop
#                   and the first target not yet traded), and labelled DELAYED
#   NOT ACTIONABLE  delay > RECOVERY_SEC, or the price check fails: no plan, no MT5 line; one summary line says so, and
#                   its later results stay off the phone (website only, prefixed RECORD_ONLY)
FRESH_SEC = 900           # one scheduler cycle
RECOVERY_SEC = 3600       # beyond an hour after the close the signal is history (e.g. recovered after an outage)
PRICE_FRESH_SEC = 300     # the re-check price must come from this run's download (the 5m forming bar)
RECORD_ONLY = "RECORD ONLY (its alert was not actionable) "
GATE_KEEP = 300
GATE_HOLD_SEC = 14 * 86400  # a NOT ACTIONABLE decision is kept this long: longer than any plan (3 days), setup (7) or
                            # grab test trade (5) is tracked, so pruning never lets a still-tracked result reach the phone


def _traded(bars: list, t_close: int, d: int, entry: float, sl_px: float, tp_px: float) -> str | None:
    """'SL' / 'TP' if a bar that opened at or after the signal's close traded the stop / the first target (a forming
    bar's high / low counts when the payload has them), else None."""
    for p in bars:
        if not p:
            continue
        ch, fb = p.get("chart") or {}, (p.get("meta") or {}).get("forming") or {}
        rows = list(zip(ch.get("t") or [], ch.get("h") or [], ch.get("l") or [], strict=False))
        if fb.get("t") is not None and fb.get("h") is not None and fb.get("l") is not None:
            rows.append((fb["t"], fb["h"], fb["l"]))
        for t, h, lo in rows:
            if t is None or h is None or lo is None or int(t) < t_close:
                continue
            stop = lo <= entry - sl_px if d == 1 else h >= entry + sl_px
            tgt = h >= entry + tp_px if d == 1 else lo <= entry - tp_px
            if stop or tgt:
                return "SL" if stop else "TP"
    return None


def freshness(t_close: int, d: int, entry: float, sl_px: float, tp_px: float, now: dict | None, bars: list) -> dict:
    """FRESH / DELAYED / NOT ACTIONABLE for a trade alert about to be presented (see the block comment above)."""
    t_now = int((now or {}).get("t") or 0)
    age = t_now - int(t_close)
    out = {"t_close": int(t_close), "t_alert": t_now, "age_min": round(age / 60, 1)}
    if age <= FRESH_SEC:
        return {**out, "state": "FRESH"}
    if age > RECOVERY_SEC:
        return {**out, "state": "NOT ACTIONABLE", "why": f"{age // 60} min after the close (limit {RECOVERY_SEC // 60})"}
    if entry is None:                                      # a signal without a price cannot be re-checked
        return {**out, "state": "NOT ACTIONABLE", "why": "no signal price to re-check it"}
    px, t_px = (now or {}).get("px"), (now or {}).get("t_px")
    if px is None or not now.get("live") or t_px is None or t_now - int(t_px) > PRICE_FRESH_SEC:
        return {**out, "state": "NOT ACTIONABLE", "why": "no live price to re-check it"}
    mv = (float(px) - entry) * d
    lim = _env_float("PLAN_LATE_FRAC", LATE_FRAC) * sl_px
    out.update(px_now=float(px), t_px=int(t_px), move=round(mv, 2), limit=round(lim, 2))
    if abs(mv) >= lim:
        return {**out, "state": "NOT ACTIONABLE", "why": f"price moved ${abs(mv):.2f} since the signal (limit ${lim:.2f})"}
    hit = _traded(bars, int(t_close), d, entry, sl_px, tp_px)
    if hit:
        return {**out, "state": "NOT ACTIONABLE", "why": f"its {'stop' if hit == 'SL' else 'first target'} was already traded"}
    return {**out, "state": "DELAYED"}


def delayed_line(fz: dict, off: float = 0.0) -> str:
    at = datetime.fromtimestamp(fz["t_px"], timezone.utc).strftime("%H:%M UTC")
    where = "toward TP" if fz["move"] > 0 else "toward SL" if fz["move"] < 0 else "unchanged"
    return (f"DELAYED ALERT: sent {fz['age_min']:.0f} min after the bar closed (normal: under {FRESH_SEC // 60}). Re-checked at the "
            f"live price {_fmt(fz['px_now'], off)} ({at}): ${abs(fz['move']):.2f} {where} since the signal, inside the "
            f"${fz['limit']:.2f} limit; stop and first target not yet traded. Valid only at the re-checked price")


def stale_line(what: str, items: list[str]) -> str:
    """One line for every alert of a kind that was not actionable in this run (no plan, no MT5 line)."""
    shown = "; ".join(items[:6]) + (f"; +{len(items) - 6} more" if len(items) > 6 else "")
    return (f"XAUUSD NOT ACTIONABLE: {len(items)} {what} recovered late -- no plan, do not trade "
            f"{'it' if len(items) == 1 else 'them'} (recorded for the tests only): {shown}")


def stale_item(side: str, label: str, t_close: int, px: float, fz: dict, off: float = 0.0) -> str:
    return (f"{label} {side} at {_fmt(px, off)}, bar closed {datetime.fromtimestamp(t_close, timezone.utc).strftime('%d %b %H:%M UTC')} "
            f"({fz.get('why')})")


def gate_note(state: dict, key: str, fz: dict) -> None:
    """Remember a non-FRESH decision (website + follow-up filter); bounded."""
    g = state.setdefault("fresh_gate", {})
    g[key] = {k: fz[k] for k in ("state", "age_min", "t_close", "t_alert", "why", "px_now", "move") if k in fz}
    if len(g) > GATE_KEEP:                                 # oldest first: DELAYED ones (they never quiet anything), then
        t_new = int(fz.get("t_alert") or 0)                # NOT ACTIONABLE ones past GATE_HOLD_SEC; never a newer one
        drop = [k for k, v in g.items() if v.get("state") != "NOT ACTIONABLE"] + \
               [k for k, v in g.items() if v.get("state") == "NOT ACTIONABLE" and t_new - int(v.get("t_alert") or 0) > GATE_HOLD_SEC]
        for k in drop:
            if len(g) <= GATE_KEEP:
                break
            if k != key:
                g.pop(k, None)


def gate_quiet(state: dict, kind: str) -> set:
    return {int(k.split(":", 1)[1]) for k, v in (state.get("fresh_gate") or {}).items()
            if k.startswith(kind + ":") and v.get("state") == "NOT ACTIONABLE"}


def phone_only(lines: list[str]) -> list[str]:
    """What may reach the phone: never a RECORD_ONLY line."""
    return [x for x in lines if not x.startswith(RECORD_ONLY)]


# Operator, 2026-11-13 (approved wording): every phone trading alert and follow-up opens with this disclaimer. Wording
# only: it is added to the phone text after every gate and filter, never to the website's alert lines, the plans, the
# plan validation or any research record, so no scoring and no historical record changes.
TRADE_DISCLAIMER = ("RECORD \u2014 NOT A VALIDATED SIGNAL \u2014 NO TRADE",
                    "This is a research-engine alert, not a trading recommendation. The strategy has not yet demonstrated "
                    "a validated live trading edge.")


def trade_msg(lines: list[str]) -> list[str]:
    """A phone trading alert or follow-up with the disclaimer on top; nothing at all when there is nothing to send
    (a disclaimer is never sent on its own)."""
    return [*TRADE_DISCLAIMER, *lines] if lines else []


def without_disclaimer(lines: list[str]) -> list[str]:
    """The alert's own lines, without the disclaimer (the delivery log names the alert by its first own line)."""
    return [x for x in lines if x not in TRADE_DISCLAIMER]


# IA-07 (audit 2026-11-14): every trading alert opens with "NOT A VALIDATED SIGNAL — NO TRADE" (TRADE_DISCLAIMER), so the
# order mapping is a condition, never an instruction: it says how to place the plan IF the operator takes it anyway.
MT5_PREFIX = "ON MT5, ONLY IF YOU TAKE IT ANYWAY (not a validated signal):"


def mt5_line(d: int, pl: dict) -> str:
    s, side = ("+", "-") if d == -1 else ("-", "+")
    if pl.get("tp2_px"):
        half = round(pl["lot"] / 2, 2)
        return (f"{MT5_PREFIX} {'BUY' if d == 1 else 'SELL'} 2 x {half:g} lot at market; SL on both = your fill {s} {pl['sl_px']:.2f}; "
                f"TP = your fill {side} {pl['tp_px']:.2f} on one and {side} {pl['tp2_px']:.2f} on the other; when the first "
                f"closes at TP, move the other's SL to your fill (= -${pl['sl_usd']:,.0f} total / +${pl['tp_usd'] / 2:,.0f} "
                f"then +${pl['tp2_usd'] / 2:,.0f}, at any broker price)")
    return (f"{MT5_PREFIX} {'BUY' if d == 1 else 'SELL'} at market, then SL = your fill {s} {pl['sl_px']:.2f}, "
            f"TP = your fill {side} {pl['tp_px']:.2f} (= -${pl['sl_usd']:,.0f} / +${pl['tp_usd']:,.0f} at {pl['lot']:g} lot, "
            "at any broker price)")


LADDER_USD = (10.0, 13.0, 15.0, 20.0)       # the operator's range of moves (2026-11-05: "$10 to $20, $15 ideal")
# Decision D (2026-11-26): these odds come from the stop and target sizes alone (a driftless price: stop / (stop +
# target)); they are not measured and not a forecast. Was "no signal beats these" / "measured" (the latter was wrong).
NO_EDGE_NOTE = "no-edge odds from the stop and target sizes, not a forecast; no signal has been shown to beat them"


def ladder_line(pl: dict) -> str:
    """The driftless chance of each move before the plan's stop, its value at the plan's lot, and the daily-limit check."""
    oz, sl = pl["lot"] * 100.0, pl["sl_px"]
    steps = " | ".join(f"+${a:g} {sl / (a + sl):.0%} (${a * oz:,.0f})" for a in LADDER_USD)
    acct, lim = _env_float("ACCOUNT_USD", 25000.0), _env_float("DAILY_LIMIT_PCT", 5.0)
    two = 2 * (pl["sl_usd"] + pl["cost_usd"])
    fits = two <= acct * lim / 100.0
    day = (f"2 stops in a day = -${two:,.0f} ({100 * two / acct:.1f}% of ${acct:,.0f}): "
           + ("inside" if fits else "OVER") + f" a {lim:g}% daily limit"
           + ("" if fits else f" -- only one loss a day fits at {pl['lot']:g} lot"))
    return f"LADDER before -${sl:.2f} ({NO_EDGE_NOTE}): {steps} | {day}"


def timing_lines(tm: dict | None, off: float = 0.0) -> tuple[str | None, str | None]:
    """(LATE warning or None, TIMING line or None)."""
    if not tm:
        return None, None
    s = f"TIMING: bar closed {clocks(tm['t_close'])} | alert {tm['delay_min']} min after the close"
    late = None
    if tm["move"] is not None:
        where = "toward TP" if tm["move"] > 0 else "toward SL" if tm["move"] < 0 else "unchanged"
        what = "price" if tm["live"] else "last close"
        at = datetime.fromtimestamp(tm["t_px"], timezone.utc).strftime("%H:%M UTC") if tm["t_px"] else "?"
        s += f" | {what} {_fmt(tm['px_now'], off)} at {at}: ${abs(tm['move']):.2f} {where} since the signal"
        if tm["late"]:
            late = (f"LATE: price already moved ${abs(tm['move']):.2f} {where} since the signal (limit ${tm['limit']:.2f} = "
                    f"{_env_float('PLAN_LATE_FRAC', LATE_FRAC):.0%} of the stop). The alert's levels are stale: skip it")
    return late, s


# ---------------- part A of the 2026-11-05 signal audit (operator: "approve A without daily loss guard") ----------------
REPEAT_SEC = 4 * 3600      # A1: a same-direction signal within 4 hours ...
REPEAT_USD = 15.0          # ... and $15 of an OPEN plan (any timeframe) is the same idea: no new plan (declared 2026-11-05)
TURN_MIN_TFS = 2           # A2: same-direction BREAKs on 2+ timeframes in one trading day ...
TURN_KEEP = 20
_HTF_LAYERS = (("15", "15m", 900), ("60", "1h", 3600), ("240", "4h", 14400), ("D", "1D", 86400))
_TF_ORDER = ("5m", "15m", "30m", "1h", "4h")


def repeat_of(m: dict, tf: str, plans: list[dict]) -> dict | None:
    """A1: the open plan this SIGNAL repeats (same direction, decision within REPEAT_SEC, entry within REPEAT_USD)."""
    t_dec = int(m["t"]) + TF_SEC.get(tf, 0)
    hits = [p for p in plans if p.get("dir") == m.get("dir") and abs(t_dec - _decision_t(p)) <= REPEAT_SEC
            and m.get("px") is not None and abs(float(m["px"]) - float(p["entry"])) <= REPEAT_USD]
    return min(hits, key=_decision_t) if hits else None


def repeat_line(m: dict, tf: str, rp: dict, off: float = 0.0, quiet: bool = False) -> str:
    side = "BUY" if m["dir"] == 1 else "SELL"
    when = datetime.fromtimestamp(_decision_t(rp), timezone.utc).strftime("%H:%M UTC")
    if quiet:                                              # its plan was never offered: say so, do not imply a position
        return (f"REPEAT of #{rp.get('id', '?')} ({rp['tf']} {side} from {_fmt(rp['entry'], off)} at {when}), which was NOT "
                f"ACTIONABLE (sent late, no plan): the same idea -- no plan from this repeat either")
    return (f"REPEAT of #{rp.get('id', '?')} ({rp['tf']} {side} from {_fmt(rp['entry'], off)} at {when}, still open): "
            f"the same idea -- don't add a trade (no new plan)")


def _breaks_today(liq_log: list[dict], day: str) -> list[dict]:
    return [r for r in liq_log if r.get("kind") == "BREAK" and r.get("tf") in TF_SEC
            and trading_day(int(r["t"]) + TF_SEC[r["tf"]]) == day]


def context_line(payload: dict, d: int, breaks: list[dict]) -> str | None:
    """A3: the higher timeframes, regime and session at this run, and a warning when the signal goes against today's
    latest previous day / week high or low break."""
    db = payload.get("dashboard") or {}
    sc = (db.get("mtf") or {}).get("scores") or {}
    tf_sec = TF_SEC.get(payload["meta"]["tf"], 0)
    parts, agree, against = [], 0, 0
    for k, lbl, sec in _HTF_LAYERS:
        v = sc.get(k)
        if sec <= tf_sec or v is None:
            continue
        a = 1 if v >= 60 else -1 if v <= 40 else 0
        parts.append(f"{lbl} {'▲' if a == 1 else '▼' if a == -1 else '='}")
        agree += a == d
        against += a == -d
    if not parts and not db:
        return None
    reg, sess = (db.get("regime") or {}).get("label"), (db.get("session") or {}).get("label")
    s = (f"CONTEXT (now): higher timeframes {' '.join(parts) or 'n/a'} ({agree} agree, {against} against) | "
         f"regime {reg or '—'} | session {sess or '—'}")
    if breaks:
        last = max(breaks, key=lambda r: int(r["t"]) + TF_SEC[r["tf"]])
        bd = 1 if last["name"] in _HIGHS else -1
        if bd == -d:
            hhmm = datetime.fromtimestamp(int(last["t"]) + TF_SEC[last["tf"]], timezone.utc).strftime("%H:%M UTC")
            s += f" | ⚠ against today's {last['name']} {last['px']:.2f} break ({last['tf']}, {hhmm})"
    return s


def turn_lines(state: dict, payloads: dict, tfs: list[str], liq_log: list[dict], plans_today: list[dict], t_send: int,
               off: float = 0.0) -> list[str]:
    """A2: same-direction BREAKs of PDH / PWH (or PDL / PWL) on TURN_MIN_TFS+ timeframes today, while the engine's
    higher-timeframe gate blocks that side (align >= 2 of the layers above the chart) or today's alerted signals were
    the other way: one warning per direction per trading day. Information, not a signal."""
    day = trading_day(t_send)
    brk = _breaks_today(liq_log, day)
    sent = state.setdefault("turn_sent", {})
    ref = next((payloads[x] for x in ["15m", *tfs] if payloads.get(x) and not payloads[x]["meta"].get("synthetic")), None)
    mtf = ((ref or {}).get("dashboard") or {}).get("mtf") or {}
    out = []
    for direction in (1, -1):
        mine = [r for r in brk if (1 if r["name"] in _HIGHS else -1) == direction]
        tfs_dir = sorted({r["tf"] for r in mine}, key=_TF_ORDER.index)
        key = f"{day}|{direction}"
        if len(tfs_dir) < TURN_MIN_TFS or key in sent:
            continue
        n_block = int(mtf.get("align_short" if direction == 1 else "align_long") or 0)
        opp = [p for p in plans_today if p.get("dir") == -direction]
        if n_block < 2 and not opp:
            continue
        up = direction == 1
        pools = ", ".join(sorted({f"{r['name']} {_fmt(r['px'], off)}" for r in mine}))
        why = []
        if n_block >= 2:
            why.append(f"the engine's higher-timeframe gate still blocks {'BUY' if up else 'SELL'} signals "
                       f"({n_block} higher timeframes read {'down' if up else 'up'}; it lags)")
        if opp:
            why.append(f"today's {len(opp)} alerted signal(s) were {'SELL' if up else 'BUY'}")
        out.append(f"XAUUSD TREND-CHANGE WARNING: price closed {'above' if up else 'below'} {pools} on {', '.join(tfs_dir)} today "
                   f"({'buy' if up else 'sell'}-side liquidity taken, holding beyond) -- {'; '.join(why)}. "
                   f"Don't {'SELL' if up else 'BUY'} into it; the engine may stay silent on this move | info, not a trade signal")
        sent[key] = t_send
        state["turn_log"] = (state.get("turn_log", []) + [{"t": t_send, "dir": direction, "tfs": tfs_dir, "pools": pools,
                                                           "blocked": n_block, "opposite_signals": len(opp)}])[-TURN_KEEP:]
    keep_from = trading_day(t_send - 3 * 86400)
    state["turn_sent"] = {k: v for k, v in sent.items() if k.split("|")[0] >= keep_from}
    return out


ENGINE_REF = "engine reference only"


def signal_head(m: dict, tf: str, d: str, pl: dict | None, off: float = 0.0) -> str:
    """The SIGNAL alert's first line (operator approval 2026-11-13, audit F-06). The engine's own SL / TP1-3 are
    reference levels: the plan the alert offers trades the fixed money stop, $13 from the entry by default, while the
    engine's stop is often far wider (12 Nov 15:00: $39). So the line names the plan stop first, the stop YOUR PLAN
    uses, and labels the engine's levels as reference, not the plan. pl is None when no plan is offered (a REPEAT of an
    open idea, or no plan configured): the engine's levels are then still labelled reference, and no stop is named.
    Wording only: the levels themselves, the plan and every record are unchanged."""
    head = f"XAUUSD {tf} {d} (confirmed close) | entry {_fmt(m['px'], off)}"
    ref = ENGINE_REF
    if pl and m.get("px") is not None:
        sl, _ = plan_levels(m["px"], m["dir"], pl)
        head += f" | plan stop SL {_fmt(sl, off)} (-${pl['sl_usd']:,.0f})"
        ref += ", not the plan"
    return (f"{head} | {ref}: SL {_fmt(m['sl'], off)} TP1 {_fmt(m['tp1'], off)} TP2 {_fmt(m['tp2'], off)} "
            f"TP3 {_fmt(m['tp3'], off)} | TQ {m['tq']}")


def messages(payload: dict, since_t: int | None, now: dict | None = None, ctx: dict | None = None,
             signals_only: bool = False, refs: list | None = None) -> list[str]:
    """Alert lines for bars closed after since_t. `now` ({'t' send time, 'px', 't_px', 'live'}) adds the MT5 and
    timing lines to each SIGNAL; `ctx` ({'repeats': {bar t: plan}, 'breaks': today's BREAKs}) the REPEAT and CONTEXT
    lines (part A, 2026-11-05). signals_only: the SIGNAL alerts alone (the phone in sixty mode). refs (P-0, delivery
    only): when given, receives (line index, kind, marker) for every line a SIGNAL produced, kind HEAD (its headline),
    REPEAT (its REPEAT line), BODY (the rest) or STALE (the NOT ACTIONABLE summary line); the lines are unchanged."""
    tf = payload["meta"]["tf"]
    off = float(os.environ.get("MT5_PRICE_OFFSET", "0") or 0)
    out, stale, stale_at, stale_ms = [], [], None, []

    def mark(i0: int, m: dict, repeat: bool = False) -> None:
        if refs is not None:
            refs.extend((i, "HEAD" if i == i0 else "REPEAT" if repeat and i == len(out) - 1 else "BODY", m)
                        for i in range(i0, len(out)))
    for m in payload["markers"]:
        if since_t is not None and m["t"] <= since_t:
            continue
        if m["type"] == "SIGNAL":
            d = "BUY" if m["dir"] == 1 else "SELL"
            fz = ((ctx or {}).get("fresh") or {}).get(m["t"])      # stale-signal protection (None = FRESH, as before)
            if fz and fz["state"] == "NOT ACTIONABLE":
                stale_at = len(out) if stale_at is None else stale_at
                stale.append(stale_item(d, f"{tf} signal", int(m["t"]) + TF_SEC.get(tf, 0), m["px"], fz, off))
                stale_ms.append(m)
                continue
            i0 = len(out)                                  # P-0: where this signal's lines start
            rp = ((ctx or {}).get("repeats") or {}).get(m["t"])
            pl = plan_cfg()
            c1 = C1.on() and m.get("px") is not None       # C1: a SETUP, not an entry, until confirmed
            c1s = ((ctx or {}).get("c1") or {}).get(m["t"]) if c1 else None    # the setup this signal opened or joined
            if c1 and rp is None and c1s is not None and (c1s["t"], c1s["tf"]) != (int(m["t"]), tf):
                out += C1.joined_lines(m, tf, c1s, off)    # the same idea as an open setup: that setup's levels, no new ones
                mark(i0, m)
                continue
            out.append((C1.setup_head(m, tf, off, c1s["id"] if c1s else None) if rp is None else C1.repeat_head(m, tf, off)) if c1
                       else signal_head(m, tf, d, pl if rp is None else None, off))
            if fz and fz["state"] == "DELAYED":
                out.append(delayed_line(fz, off))                  # second line: visible in the phone's preview
            if rp is not None:
                out.append(repeat_line(m, tf, rp, off, quiet=rp.get("id") in ((ctx or {}).get("quiet") or ())))
                mark(i0, m, repeat=True)
                continue
            late, timing = timing_lines(alert_timing(m, tf, now, pl), off)
            if late:
                out.append(late)                           # second line: visible in the phone's preview
            if c1:                                         # a REPEAT returned above: only a new idea gets these lines
                out += C1.setup_lines(m, off, c1s)
            elif pl and m.get("px") is not None:
                out.append(plan_line(m["px"], m["dir"], pl, off))
                out.append(sizing_line(pl))
                out.append(mt5_line(m["dir"], pl))
                out.append(ladder_line(pl))
            if timing:
                out.append(timing)
            cl = context_line(payload, m["dir"], (ctx or {}).get("breaks") or []) if ctx is not None else None
            if cl:
                out.append(cl)
            if sixty() and tf in SIGNAL_RECORD_TFS:
                out.append(signal_record_line((ctx or {}).get("eng"), (ctx or {}).get("eng_old")))
            mark(i0, m)
        elif signals_only:
            continue
        elif m["type"] == "TRACK_EXIT":
            out.append(f"XAUUSD {tf} tracked plan {'STOPPED' if (m.get('r') or 0) < 0 else 'reached TP1'} at {_fmt(m['px'], off)} = {m.get('r')}R")
        elif m["type"] == "RISK_LOCK":
            out.append(f"XAUUSD {tf} RISK LOCK engaged -- new entries blocked")
    if stale:
        out.insert(stale_at, stale_line("engine signal" + ("s" if len(stale) > 1 else ""), stale))
        if refs is not None:                               # the summary line pushed every later line down by one
            refs[:] = [(i + (i >= stale_at), k, m) for i, k, m in refs] + [(stale_at, "STALE", m) for m in stale_ms]
    if signals_only:
        return out
    if os.environ.get("ALERT_STRUCTURE", "1").strip() != "0" and not quality():
        out += structure_lines(payload, since_t, off, sweeps=not liq_on(), rec=(ctx or {}).get("h_records"))
    for d in payload["decisions"]:
        if since_t is not None and d["t"] <= since_t:
            continue
        if d["to"] in ("BUY", "SELL"):
            continue  # already covered by the SIGNAL message
        out.append(f"XAUUSD {tf} DECISION {d['from']} -> {d['to']}")
    return out


_TAG = {("BOS", 1): "BOS▲", ("BOS", -1): "BOS▼", ("CHoCH", 1): "CHoCH▲", ("CHoCH", -1): "CHoCH▼",
        ("MSS", 1): "MSS▲", ("MSS", -1): "MSS▼", ("SWEEP", 1): "SWEEP-LOW", ("SWEEP", -1): "SWEEP-HIGH"}


def structure_lines(payload: dict, since_t: int | None, off: float = 0.0, sweeps: bool = True,
                    rec: dict | None = None) -> list[str]:
    """One line per newly closed bar: its structure / sweep events and any H2 / H3 setup on it. sweeps=False leaves
    the sweeps to the LIQUIDITY alerts (one per pool per day instead of one per bar). rec: each setup's forward record
    on this timeframe (h_records), shown on its line so an unproven setup is not read as a trade call."""
    tf = payload["meta"]["tf"]
    by_t: dict = {}
    for m in payload["markers"]:
        if m["type"] == "SWEEP" and not sweeps:
            continue
        tag = _TAG.get((m["type"], m.get("dir")))
        if tag and m["type"] == "SWEEP" and m.get("lvl"):       # name the swept pool and its price (Pine v84)
            tag += " " + " ".join(f"{x['name']} {_fmt(x['px'], off)}" for x in m["lvl"])
        if tag and (since_t is None or m["t"] > since_t) and tag not in by_t.setdefault(m["t"], []):
            by_t[m["t"]].append(tag)
    for arm in ("h2", "h3", "h4", "h5", "h6"):
        for g in (payload.get(arm) or {}).get("signals") or []:
            if since_t is None or g["t"] > since_t:
                r = (rec or {}).get(arm)
                tail = (f" [forward record: {r['n']} trades, {r['won']} won, {r['pts']:+.1f} pts]" if r and r["n"] else "")
                by_t.setdefault(g["t"], []).append(f"{arm.upper()} {'BUY' if g['dir'] == 'LONG' else 'SELL'} entry {_fmt(g['entry'], off)} "
                                                   f"SL {_fmt(g['sl'], off)} TP1 {_fmt(g['tp1'], off)} TP2 {_fmt(g['tp2'], off)}{tail}")
    return [f"XAUUSD {tf} {' '.join(v)} | info, not a DECISION" for _, v in sorted(by_t.items())]


# ---------------- liquidity alerts (operator, 2026-11-03): price near a pool, a pool grabbed, a pool broken ----------------
LIQ_NEAR_USD = 5.0     # NEAR = within $5 of a pool not yet traded through today (declared 2026-11-03, before use)
_HIGHS = ("PDH", "PWH", "PMH", "EQH")
_LIQ_LOG = 40


def liq_on() -> bool:
    return os.environ.get("ALERT_LIQUIDITY", "1").strip() != "0"


def _liq_side(name: str) -> str:
    return "buy-side liquidity above" if name in _HIGHS else "sell-side liquidity below"


def _first_today(seen: dict, key: tuple, t: int) -> bool:
    """True the first time `key` happens on this trading day (and remembers it)."""
    k, day = "|".join(str(x) for x in key), trading_day(t)
    if seen.get(k) == day:
        return False
    seen[k] = day
    return True


def liquidity_events(payload: dict, since_t: int | None, seen: dict) -> list[dict]:
    """GRAB: the engine's own SWEEP (wick through a previous day / week / month high or low, close back), once per
    pool per day per timeframe. BREAK: a bar closed beyond a previous day / week high or low it had not closed beyond
    on the bar before, once per pool per day per timeframe. Bars closed after since_t only."""
    tf, ch = payload["meta"]["tf"], payload.get("chart") or {}
    t, c = ch.get("t") or [], ch.get("c") or []
    at = {tt: k for k, tt in enumerate(t)}
    out = []
    for m in payload["markers"]:
        if m["type"] != "SWEEP" or (since_t is not None and m["t"] <= since_t):
            continue
        k = at.get(m["t"])
        close = c[k] if k is not None and k < len(c) else None
        for x in m.get("lvl") or []:
            if x.get("px") is not None and _first_today(seen, (tf, "GRAB", x["name"], f"{x['px']:.2f}"), m["t"]):
                out.append({"kind": "GRAB", "tf": tf, "t": int(m["t"]), "name": x["name"], "px": x["px"],
                            "wick": m.get("px"), "close": close})
    for k in range(1, min(len(t), len(c))):
        if (since_t is not None and t[k] <= since_t) or c[k] is None or c[k - 1] is None:
            continue
        for name, key in (("PDH", "pdh"), ("PWH", "pwh"), ("PDL", "pdl"), ("PWL", "pwl")):
            lv = (ch.get(key) or [None] * len(t))[k]
            if lv is None:
                continue
            hi = name in _HIGHS
            crossed = (c[k] > lv >= c[k - 1]) if hi else (c[k] < lv <= c[k - 1])
            if crossed and _first_today(seen, (tf, "BREAK", name, f"{lv:.2f}"), t[k]):
                out.append({"kind": "BREAK", "tf": tf, "t": int(t[k]), "name": name, "px": lv, "close": c[k]})
    return sorted(out, key=lambda r: r["t"])


def _taken_today(p: dict, lv: float, hi: bool) -> bool:
    """Has price already traded through this level on the current trading day (closed bars and the forming one)?"""
    ch, fb = p.get("chart") or {}, p["meta"].get("forming") or {}
    t, h, l = ch.get("t") or [], ch.get("h") or [], ch.get("l") or []
    if not t:
        return False
    day = trading_day(int(fb["t"]) if fb.get("t") else int(t[-1]))
    ext = [x for k, x in enumerate(h if hi else l) if k < len(t) and x is not None and trading_day(int(t[k])) == day]
    if fb.get("h" if hi else "l") is not None:
        ext.append(fb["h" if hi else "l"])
    return any(x >= lv for x in ext) if hi else any(x <= lv for x in ext)


def liquidity_near(payloads: dict, tfs: list[str], seen: dict, t_now: int) -> list[dict]:
    """NEAR: the price now within LIQ_NEAR_USD of a pool (the 15m dashboard's: previous day / week / month highs and
    lows, equal highs / lows) on the side it has not reached, and not traded through today; once per pool per day."""
    src = next((payloads[x] for x in ["15m", *tfs] if payloads.get(x) and not payloads[x]["meta"].get("synthetic")), None)
    if src is None:
        return []
    pn = price_now(payloads, src["meta"]["tf"])
    pools = ((src.get("dashboard") or {}).get("liquidity") or {}).get("pools") or {}
    if not pn or not pn.get("live"):                   # only on a live price: a stale close is not "near now"
        return []
    near = _env_float("LIQ_NEAR_USD", LIQ_NEAR_USD)
    out = []
    for name, lv in pools.items():
        if lv is None:
            continue
        hi = name in _HIGHS
        dist = (lv - pn["px"]) if hi else (pn["px"] - lv)
        if 0 < dist <= near and not _taken_today(src, lv, hi) and _first_today(seen, ("NEAR", name, f"{lv:.2f}"), t_now):
            out.append({"kind": "NEAR", "tf": "", "t": int(pn["t"]), "name": name, "px": round(float(lv), 2),
                        "price": pn["px"], "dist": round(dist, 2)})
    return out


LIQ_HIST = {"GRAB": (0.494, 913), "BREAK": (0.503, 895)}   # B10 development 2020-22, 15m, +13 / -13, all regimes


def _liq_hist(kind: str) -> str:
    rate, n = LIQ_HIST[kind]
    return f"2020-22: +$13 before -$13 after a {kind} {rate:.0%} of {n:,} (random 50%)"


def liq_text(r: dict, off: float = 0.0) -> str:
    nm, lv, side = r["name"], _fmt(r["px"], off), _liq_side(r["name"])
    also = "".join(f" + {a} {_fmt(x, off)}" for a, x in r.get("also") or [])
    if r["kind"] == "NEAR":
        where = "below" if r["name"] in _HIGHS else "above"
        return (f"XAUUSD LIQUIDITY NEAR: price {_fmt(r['price'], off)} is ${r['dist']:.2f} {where} {nm} {lv} ({side}) | "
                f"{clocks(r['t'])} | watch for a grab (wick through, close back) or a break | info, not a trade signal")
    bar, side = f"{r['tf']} bar {clocks(r['t'])}", side.rsplit(" ", 1)[0]       # "buy-side liquidity"
    if r["kind"] == "GRAB":
        lows = r["name"] not in _HIGHS
        return (f"XAUUSD {r['tf']} LIQUIDITY GRAB: {nm} {lv}{also} swept -- {'low' if lows else 'high'} {_fmt(r.get('wick'), off)}, "
                f"closed back {'above' if lows else 'below'} at {_fmt(r.get('close'), off)} ({side} taken, then rejected) | "
                f"{bar} | {_liq_hist('GRAB')} | info, not a trade signal")
    hi = r["name"] in _HIGHS
    return (f"XAUUSD {r['tf']} LIQUIDITY BREAK: {nm} {lv}{also} broken -- closed {'above' if hi else 'below'} at "
            f"{_fmt(r.get('close'), off)} ({side} taken, price holding beyond) | {bar} | {_liq_hist('BREAK')} | info, not a trade signal")


def liq_lines(ev: list[dict], seen: dict, off: float = 0.0) -> list[str]:
    """Phone lines for GRAB / BREAK events: one per pool per trading day ACROSS timeframes (the first timeframe that
    shows it; the others stay in the log for the site and the A2 warning), and pools taken on the same bar in the same
    direction in one line (audit 2026-11-06: 27 alerts for 6 market events). Marks each event sent / not sent."""
    groups: dict = {}
    for r in ev:
        r["sent"] = _first_today(seen, ("SENT", r["kind"], r["name"], f"{r['px']:.2f}"), r["t"])
        if r["sent"]:
            groups.setdefault((r["t"], r["kind"], r["name"] in _HIGHS), []).append(r)
    return [liq_text({**rs[0], "also": [(x["name"], x["px"]) for x in rs[1:]]}, off) for _, rs in sorted(groups.items())]


# ---------------- B9-GRAB-FWD: the registered live test of the liquidity GRAB (research/registrations/B9-GRAB-FWD.json) ----
GRAB_ID = "B9-GRAB-FWD"
GRAB_DIR, GRAB_FILE = "research_forward", "B9-GRAB-FWD.json"   # in the store; copied to forward-ledger (git history)
GRAB_TFS = ("15m", "30m", "1h", "4h")    # registered timeframes, in this order within a run
GRAB_TP = GRAB_SL = 13.0                 # price $: +$650 / -$650 at 0.5 lot
GRAB_H = 288                             # five-minute bars: one trading day
GRAB_WAIT = 3 * 86400                    # the first path bar more than 3 days after the close is a data hole (GAP)
GRAB_STALE = 5 * 86400                   # an open test trade not resolvable for 5 days (missing path) is GAP
GRAB_BE = (13.0 + 0.26) / 26.0           # break-even 51.0%
GRAB_LOOKS = tuple(range(30, 101, 10))   # the verdict is checked only at these numbers of decided results
GRAB_DEADLINE = "2027-03-31"


def grab_new(payload: dict, since_t: int | None, started: int, seen: dict) -> list[dict]:
    """New test trades on this timeframe's bars closed after since_t: one per pool per trading day (the first
    timeframe that shows it wins: `seen` is shared by the four timeframes); one trade per bar."""
    tf, ch = payload["meta"]["tf"], payload.get("chart") or {}
    t, c = ch.get("t") or [], ch.get("c") or []
    at = {tt: k for k, tt in enumerate(t)}
    out = []
    for m in payload["markers"]:
        if m["type"] != "SWEEP" or m.get("dir") not in (1, -1) or (since_t is not None and m["t"] <= since_t):
            continue
        t_close = int(m["t"]) + TF_SEC.get(tf, 0)
        k = at.get(m["t"])
        if t_close <= started or k is None or k >= len(c) or c[k] is None:
            continue
        pools = [x for x in m.get("lvl") or [] if x.get("px") is not None]
        fresh = [x for x in pools if _first_today(seen, ("GRAB", x["name"], f"{x['px']:.2f}"), t_close)]
        if not fresh:
            continue
        d, e = int(m["dir"]), float(c[k])
        out.append({"tf": tf, "t": int(m["t"]), "t_close": t_close, "dir": d, "pools": [x["name"] for x in fresh],
                    "levels": [x["px"] for x in fresh], "wick": m.get("px"), "entry": e,
                    "tp": round(e + d * GRAB_TP, 2), "sl": round(e - d * GRAB_SL, 2),
                    "src": payload["meta"].get("price_source"), "status": "OPEN", "mfe": 0.0, "mae": 0.0})
    return out


def grab_resolve(tr: dict, p5: dict | None, now_t: int) -> dict:
    """The test trade's status on the 5-minute path (quantum/trade_race.py rules): TP / SL / NONE / GAP, or OPEN."""
    if p5 is None or p5["meta"].get("synthetic") or p5["meta"].get("price_source") != tr.get("src"):
        return {**tr, "status": "GAP", "t_res": now_t} if now_t - tr["t_close"] > GRAB_STALE else tr
    ch = p5.get("chart") or {}
    t, o, h, l = ch.get("t") or [], ch.get("o") or [], ch.get("h") or [], ch.get("l") or []
    j = next((i for i, x in enumerate(t) if x >= tr["t_close"]), None)
    if j is None:
        return {**tr, "status": "GAP", "t_res": now_t} if now_t - tr["t_close"] > GRAB_STALE else tr
    if (j == 0 and t[0] > tr["t_close"]) or t[j] - tr["t_close"] > GRAB_WAIT:
        return {**tr, "status": "GAP", "t_res": now_t}      # the path's start is not in the data
    d, e, mfe, mae = tr["dir"], tr["entry"], 0.0, 0.0
    end = min(j + GRAB_H, len(t))
    for k in range(j, end):
        if h[k] is None or l[k] is None:
            continue
        fav, adv = ((h[k] - e), (e - l[k])) if d == 1 else ((e - l[k]), (h[k] - e))
        mfe, mae = max(mfe, fav), max(mae, adv)
        hit_tp, hit_sl = fav >= GRAB_TP - 1e-9, adv >= GRAB_SL - 1e-9
        if hit_tp or hit_sl:
            win = hit_tp and (not hit_sl or (o[k] is not None and (o[k] - e) * d >= GRAB_TP - 1e-9))
            return {**tr, "status": "TP" if win else "SL", "t_res": int(t[k]), "bars": k - j + 1,
                    "mfe": round(mfe, 2), "mae": round(mae, 2)}
    if j + GRAB_H <= len(t):
        return {**tr, "status": "NONE", "t_res": int(t[j + GRAB_H - 1]), "bars": GRAB_H, "mfe": round(mfe, 2), "mae": round(mae, 2)}
    return {**tr, "mfe": round(mfe, 2), "mae": round(mae, 2)}


def grab_verdict(trades: list[dict], book: dict, now_t: int) -> dict:
    """Checks only at 30, 40 ... 100 decided results, in the order they were decided; PROVEN when the Wilson 95%
    lower bound is above break-even at a check; NOT PROVEN at 100 or after the deadline. A verdict is final."""
    dec = sorted((x for x in trades if x["status"] in ("TP", "SL")), key=lambda x: (x["t_res"], x["id"]))
    checks = list(book.get("checks") or [])
    verdict = book.get("verdict")
    if verdict is None:
        for look in GRAB_LOOKS:
            if len(dec) < look or any(ch["n"] == look for ch in checks):
                continue
            k = sum(x["status"] == "TP" for x in dec[:look])
            lo, hi = _wilson(k, look)
            checks.append({"n": look, "tp": k, "wilson": [lo, hi], "utc": now_t, "proven": lo > GRAB_BE})
            if lo > GRAB_BE:
                verdict = {"verdict": "PROVEN", "at_n": look, "utc": now_t}
                break
        if verdict is None and (len(dec) >= GRAB_LOOKS[-1] or
                                datetime.fromtimestamp(now_t, timezone.utc).date() > date.fromisoformat(GRAB_DEADLINE)):
            verdict = {"verdict": "NOT PROVEN", "at_n": len(dec), "utc": now_t}
    n, k = len(dec), sum(x["status"] == "TP" for x in dec)
    lo, hi = _wilson(k, n)
    nxt = next((x for x in GRAB_LOOKS if x > n), None)
    status = (f"{verdict['verdict']} at {verdict['at_n']} results" if verdict else
              f"COLLECTING: {n} results, {k / n:.0%} TP first; first check at {GRAB_LOOKS[0]}" if n and n < GRAB_LOOKS[0] else
              f"COLLECTING: {n} results, {k / n:.0%} TP first; next check at {nxt}" if n else
              f"COLLECTING: no result yet; first check at {GRAB_LOOKS[0]}")
    return {"checks": checks, "verdict": verdict, "n": n, "tp": k, "sl": n - k, "rate": k / n if n else None,
            "wilson": [lo, hi] if n else None, "next_check": None if verdict else nxt, "status": status}


# ---------------- SETUP: the operator's level rules (research/registrations/B16.json; operator, 2026-11-06) ----------------
SETUP_TOL_USD = 3.0                              # zone tolerance, $ of price (scaled by price / 4000 in the research test)
SETUP_HI = ("PDH", "PWH", "PMH", "TDH", "4HH", "1HH")
SETUP_LO = ("PDL", "PWL", "PML", "TDL", "4HL", "1HL")
SETUP_NAMES = {"PDH": "previous day high", "PWH": "previous week high", "PMH": "previous month high", "TDH": "today's high",
               "4HH": "last 4h high", "1HH": "last 1h high", "PDL": "previous day low", "PWL": "previous week low",
               "PML": "previous month low", "TDL": "today's low", "4HL": "last 4h low", "1HL": "last 1h low"}


def _prev_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def setup_levels(t: list, h: list, lo_: list, h1: dict, h4: dict) -> dict:
    """Per trigger bar (bar open times t): today's high / low from the bars BEFORE it in the same New York trading day,
    the high / low of the last 1h and 4h bars that closed at or before its open, and the previous trading month's
    high / low (from the 1h bars). None where unknown."""
    n = len(t)
    out = {k: [None] * n for k in ("TDH", "TDL", "1HH", "1HL", "4HH", "4HL", "PMH", "PML")}
    day, dh, dl = None, None, None
    for i in range(n):
        d = trading_day(int(t[i]))
        if d != day:
            day, dh, dl = d, None, None
        out["TDH"][i], out["TDL"][i] = dh, dl
        if h[i] is not None:
            dh = h[i] if dh is None else max(dh, h[i])
        if lo_[i] is not None:
            dl = lo_[i] if dl is None else min(dl, lo_[i])
    for key, ch, sec in (("1H", h1, 3600), ("4H", h4, 14400)):
        ct, chh, cll = (ch or {}).get("t") or [], (ch or {}).get("h") or [], (ch or {}).get("l") or []
        j = -1
        for i in range(n):
            while j + 1 < len(ct) and ct[j + 1] + sec <= t[i]:
                j += 1
            if j >= 0:
                out[key + "H"][i], out[key + "L"][i] = chh[j], cll[j]
    ct, chh, cll = (h1 or {}).get("t") or [], (h1 or {}).get("h") or [], (h1 or {}).get("l") or []
    mon: dict = {}
    for k in range(len(ct)):
        if chh[k] is None or cll[k] is None:
            continue
        ym = trading_day(int(ct[k]))[:7]
        a = mon.setdefault(ym, [chh[k], cll[k]])
        a[0], a[1] = max(a[0], chh[k]), min(a[1], cll[k])
    first = min(mon) if mon else None
    for i in range(n):
        pm = _prev_month(trading_day(int(t[i]))[:7])
        if pm in mon and pm != first:                 # the first month in the data may be partial
            out["PMH"][i], out["PML"][i] = mon[pm]
    return out


def _setup_zone(L: float, side: int, zb: tuple, tol: float) -> str | None:
    """The zone a swept level sits in: the active order block on the trade's side, the value-area edge, or the POC."""
    bl, bh, sl_, sh, vah, val, poc = zb
    if side > 0 and bl is not None and bh is not None and bl - tol <= L <= bh + tol:
        return f"bull order block {bl:.2f}-{bh:.2f}"
    if side < 0 and sl_ is not None and sh is not None and sl_ - tol <= L <= sh + tol:
        return f"bear order block {sl_:.2f}-{sh:.2f}"
    va = val if side > 0 else vah
    if va is not None and abs(L - va) <= tol:
        return f"value-area {'low' if side > 0 else 'high'} {va:.2f}"
    if poc is not None and abs(L - poc) <= tol:
        return f"POC {poc:.2f} ({SETUP_POC_KIND})"
    return None


def setup_events(t: list, h: list, lo_: list, c: list, lv: dict, z: dict, rows, seen: dict, scale: bool = False) -> list[dict]:
    """The registered rules on each bar in rows. lv: level name -> per-bar values (SETUP_HI / SETUP_LO); z: per-bar
    ob_bull_lo / ob_bull_hi / ob_bear_lo / ob_bear_hi / vah / val / vpoc. One event per setup and direction per bar; a
    level counts once per setup, direction and trading day (seen)."""
    def g(k, i):
        a = z.get(k)
        x = a[i] if a is not None and i < len(a) else None
        return None if x is None or (isinstance(x, float) and math.isnan(x)) else x

    out = []
    for i in rows:
        if i < 1 or c[i] is None or c[i - 1] is None or h[i] is None or lo_[i] is None:
            continue
        tol = SETUP_TOL_USD * (c[i] / 4000.0 if scale else 1.0)
        bl, bh, sl_, sh = g("ob_bull_lo", i), g("ob_bull_hi", i), g("ob_bear_lo", i), g("ob_bear_hi", i)
        vah, val, poc = g("vah", i), g("val", i), g("vpoc", i)
        zb = (bl, bh, sl_, sh, vah, val, poc)
        cand = []
        for name in SETUP_LO:                                      # SWEEP BUY: low through a low-side level, close back above
            L = (lv.get(name) or [None] * (i + 1))[i]
            if L is not None and lo_[i] < L < c[i]:
                zn = _setup_zone(L, 1, zb, tol)
                if zn:
                    cand.append(("SWEEP", 1, name, L, zn))
        for name in SETUP_HI:                                      # SWEEP SELL: the mirror
            L = (lv.get(name) or [None] * (i + 1))[i]
            if L is not None and c[i] < L < h[i]:
                zn = _setup_zone(L, -1, zb, tol)
                if zn:
                    cand.append(("SWEEP", -1, name, L, zn))
        in_bear = sl_ is not None and sh is not None and sl_ <= c[i] <= sh
        in_bull = bl is not None and bh is not None and bl <= c[i] <= bh
        for name in SETUP_HI:                                      # BREAKOUT BUY: close above a high-side level, above value
            L = (lv.get(name) or [None] * (i + 1))[i]
            if L is not None and c[i] > L >= c[i - 1] and vah is not None and c[i] > vah and not in_bear:
                cand.append(("BREAKOUT", 1, name, L, f"above value-area high {vah:.2f}"))
        for name in SETUP_LO:                                      # BREAKOUT SELL: the mirror
            L = (lv.get(name) or [None] * (i + 1))[i]
            if L is not None and c[i] < L <= c[i - 1] and val is not None and c[i] < val and not in_bull:
                cand.append(("BREAKOUT", -1, name, L, f"below value-area low {val:.2f}"))
        groups: dict = {}
        for kind, d, name, L, zn in cand:
            if _first_today(seen, ("SETUP", kind, d, name, f"{L:.2f}"), int(t[i])):
                groups.setdefault((i, kind, d), []).append((name, L, zn))
        for (ii, kind, d), lst in groups.items():
            out.append({"i": ii, "t": int(t[ii]), "kind": kind, "dir": d, "close": c[ii], "levels": [(a, b) for a, b, _ in lst],
                        "zones": sorted({x for _, _, x in lst}), "low": lo_[ii], "high": h[ii]})
    return out


SETUP_ZKEYS = ("ob_bull_lo", "ob_bull_hi", "ob_bear_lo", "ob_bear_hi", "vah", "val", "vpoc")
SETUP_POC_KIND = "15m engine profile, last 100 bars, GC futures volume"   # decision D (GA-11): the POC named by its type
SETUP_TP_PX, SETUP_SL_PX = 15.0, 13.0           # the registered outcome: +$15 before -$13 (B16)
SETUP_TRACK_SEC = 86400                          # one trading day OF BARS, as in the test (B16-B18: 96 15m bars)
SETUP_STALE_SEC = 7 * 86400                      # clock limit if the feed stops (a weekend is not trading time)
SETUP_FILE = "SETUP-LIVE.json"                   # <store>/research_forward/: every alerted setup and its result
SETUP_HIST = {"SWEEP": (0.466, 5918, 0.462, "not an edge"),        # B16 development 2020-22 (research/B16_RESULTS.md):
              "BREAKOUT": (0.461, 6729, 0.463, "not an edge")}     # +$15 before -$13, rate, n, random same mix, verdict
SETUP_MAJOR = ("PDH", "PDL", "PWH", "PWL", "PMH", "PML")         # SETUP_LEVELS=major: day / week / month levels only
SETUP_HIST_CONFIRMED: tuple | None = (0.516, 184, 0.463, "not proven (p 0.07)")   # B17 development result, all 4


def _ema(xs: list, n: int) -> list:
    out, e, a = [], None, 2.0 / (n + 1)
    for x in xs:
        if x is not None:
            e = x if e is None else e + a * (x - e)
        out.append(e)
    return out


def trend_votes(t: list, h1: dict | None, h4: dict | None) -> list:
    """Per bar (open times t), the sum of the three B12 trend votes, each +1 (up) or -1 (down): the last completed
    trading day's close against its 20-day average (days from the 1h bars), and the last completed 4h and 1h bars'
    EMA20 against EMA50. None until all three are known."""
    def ema_side(ch):
        ct, cc = (ch or {}).get("t") or [], (ch or {}).get("c") or []
        e20, e50 = _ema(cc, 20), _ema(cc, 50)
        return ct, [None if a is None or b is None else (1 if a > b else -1) for a, b in zip(e20, e50)]
    t1, v1 = ema_side(h1)
    t4, v4 = ema_side(h4)
    days: list = []                                       # (trading day, last close)
    for tt, cc in zip((h1 or {}).get("t") or [], (h1 or {}).get("c") or []):
        if cc is None:
            continue
        d = trading_day(int(tt))
        if days and days[-1][0] == d:
            days[-1] = (d, cc)
        else:
            days.append((d, cc))
    vd = {}
    for k in range(19, len(days)):
        sma = sum(x for _, x in days[k - 19:k + 1]) / 20.0
        vd[days[k][0]] = 1 if days[k][1] > sma else -1
    order = [d for d, _ in days]
    out, j1, j4, kd = [], -1, -1, -1
    for x in t:
        while j1 + 1 < len(t1) and t1[j1 + 1] + 3600 <= x:
            j1 += 1
        while j4 + 1 < len(t4) and t4[j4 + 1] + 14400 <= x:
            j4 += 1
        today = trading_day(int(x))
        while kd + 1 < len(order) and order[kd + 1] < today:   # t is in time order: the last day before today
            kd += 1
        prev = order[kd] if kd >= 0 else None
        a = v1[j1] if j1 >= 0 else None
        b = v4[j4] if j4 >= 0 else None
        c_ = vd.get(prev) if prev else None
        out.append(None if a is None or b is None or c_ is None else a + b + c_)
    return out


SETUP_SESSIONS = ("London", "London+NY", "New York")


def setup_checks(e: dict, votes: list, bull: list, bear: list) -> dict:
    """B17's four confirmations of a B16 setup (research/registrations/B17.json)."""
    i, d = e["i"], e["dir"]
    v = votes[i] if i < len(votes) else None
    bu = bull[i] if i < len(bull) else None
    be = bear[i] if i < len(bear) else None
    return {"major": any(nm in SETUP_MAJOR for nm, _ in e["levels"]),
            "trend": v is not None and v == 3 * d,
            "bias": bu is not None and be is not None and ((bu >= be) if d > 0 else (be >= bu)),
            "session": session_of(e["t"] + 900) in SETUP_SESSIONS}


def h4_events(t4: list, h4: list, l4: list, c4: list, bull4: list, bear4: list, lv4: dict, votes4: list, rows) -> list[dict]:
    """B18 (research/registrations/B18.json) on closed 4h candles (open times t4): a close above the previous 4h high
    (BUY) or below its low (SELL), with the four confirmations: beyond a previous day / week / month level in that
    direction, all three trend votes at the close (votes4), the engine's own bias on the candle, a London / New York
    close. One event per breakout candle."""
    out = []
    for i in rows:
        if i < 1 or c4[i] is None or h4[i - 1] is None or l4[i - 1] is None:
            continue
        d = 1 if c4[i] > h4[i - 1] else -1 if c4[i] < l4[i - 1] else 0
        if d == 0:
            continue
        names = ("PDH", "PWH", "PMH") if d > 0 else ("PDL", "PWL", "PML")
        beyond = []
        for nm in names:
            x = (lv4.get(nm) or [None] * (i + 1))[i]
            if x is not None and (c4[i] - x) * d > 0:
                beyond.append((nm, x))
        bu, be = bull4[i] if i < len(bull4) else None, bear4[i] if i < len(bear4) else None
        v = votes4[i] if i < len(votes4) else None
        checks = {"major": bool(beyond), "trend": v is not None and v == 3 * d,
                  "bias": bu is not None and be is not None and ((bu >= be) if d > 0 else (be >= bu)),
                  "session": session_of(int(t4[i]) + 14400) in SETUP_SESSIONS}
        out.append({"i": i, "t": int(t4[i]), "t_close": int(t4[i]) + 14400, "dir": d, "close": c4[i], "kind": "4H BREAKOUT",
                    "prev_high": h4[i - 1], "prev_low": l4[i - 1], "beyond": beyond, "checks": checks,
                    "confirmed": all(checks.values())})
    return out


PHONE_TFS_SIXTY = ("15m",)
# Operator, 2026-11-06: "ALERTS WITH MORE THAN 60% SUCCESSFUL TRADES ONLY". The 15m engine signals were chosen because,
# counted once per SIGNAL, they did 64.3% of 70 at +$13 (B10, 2020-22) and 61.4% of 44 (B13-1, 2023-24). Counted once per
# trade IDEA (the live REPEAT rule: same direction within 4 hours and $15), the research corrected these to 52.2% of 23
# (research/B10_DEVELOPMENT_RESULTS.md) and 45.8% of 24, 15m-4h pooled (research/B13_RESULTS.md): no stream is above 60%.
# Audit 2026-11-14 (IA-01): the phone's RECORD line is built from those per-idea counts and the live registered test
# (B15-ENGINE-FWD), each with its Wilson 95% interval, never from fixed rate text.
SIGNAL_RECORD_TFS = ("15m",)
SIGNAL_RECORD_HIST = (("2020-22 15m", 12, 23), ("2023-24 15m-4h", 11, 24))   # (period, TP1 first, ideas) at +/-$13


def eng_snapshot(store_dir: str | None, tid: str = "B15-ENGINE-FWD") -> dict | None:
    """A registered engine test's decided results so far (B15-ENGINE-FWD or B15b-ENGINE-FWD, as saved by the last
    run): n, TP1 first, verdict, whether it has ended. None when the record does not exist yet."""
    path = os.path.join(store_dir, GRAB_DIR, ENG_TESTS[tid][0]) if store_dir else None
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            book = json.load(f)
    except (OSError, ValueError):
        return None
    dec = [x for x in book.get("trades") or [] if x.get("status") in ("TP", "SL")]
    st = book.get("started_utc")
    d0 = datetime.fromtimestamp(int(st), timezone.utc) if st else None
    return {"n": len(dec), "tp": sum(1 for x in dec if x["status"] == "TP"), "verdict": book.get("verdict"),
            "since": f"{d0.day} {d0:%b}" if d0 else None, "label": tid.split("-")[0], "ended": book.get("ended_utc") is not None,
            "ended_by": ENG_ENDED_BY.get(tid) if book.get("ended_utc") is not None else None}


def signal_record_line(eng: dict | None, old: dict | None = None) -> str:
    """The RECORD line under each 15m engine signal (sixty mode): history counted once per trade idea, the live test,
    each with its Wilson 95% interval, against no edge (50%) and break-even. `eng` is the live test (B15e since
    Amendment I); `old`, when given and ended, is the previous test's final record of the engine before the change (B15d,
    ended at Amendment I), shown apart and never pooled with the live one."""
    def part(label: str, k: int, n: int) -> str:
        lo, hi = _wilson(k, n)
        return f"{label} {k} of {n} = {k / n:.0%} (95% {lo:.0%}-{hi:.0%})"
    hist = " | ".join(part(*h) for h in SIGNAL_RECORD_HIST)
    lab = (eng or {}).get("label") or "B15e"                 # the live test since Amendment I
    v = (eng or {}).get("verdict")
    if eng and eng.get("n"):
        live = part(f"live {lab}{' since ' + eng['since'] if eng.get('since') else ''}, 15m-4h", int(eng["tp"]), int(eng["n"]))
    else:
        live = f"live {lab}: no result yet"
    if old and old.get("ended") and old.get("n"):
        live += " | " + part(f"{old.get('label') or 'B15d'}, engine before {old.get('ended_by') or 'Amendment I'} (ended)",
                             int(old["tp"]), int(old["n"]))
    status = (f"{lab} {v['verdict']} at {v['at_n']} results" if v else f"{lab} collecting, no verdict") + \
        ("" if v and v.get("verdict") == "PROVEN" else "; no edge shown")
    return (f"RECORD of engine signals, one count per trade idea, TP1 +$13 before SL -$13 (no edge 50%, break-even "
            f"{ENG_BE:.0%}): {hist} | {live} | {status}")


def alert_mode() -> str:
    """ALERT_MODE: sixty (default since 2026-11-06), quality or all; unset or empty = sixty."""
    return (os.environ.get("ALERT_MODE") or "").strip().lower() or "sixty"


def sixty() -> bool:
    """sixty (operator, 2026-11-06, "ALERTS WITH MORE THAN 60% SUCCESSFUL TRADES ONLY"): quality mode, and the phone
    gets only the engine's 15m signals with their plan follow-ups (PHONE_TFS_SIXTY), the registered engine test's checks,
    the daily report and news. Every other stream (30m / 1h / 4h signals, setups, 4h breakouts, the grab test's trades,
    the trend-change warning, DECISION / RISK LOCK lines) stays on the website. Plans still open and are scored on every
    alerted timeframe, so B15-ENGINE-FWD and B9-GRAB-FWD record exactly as before."""
    return alert_mode() not in ("all", "quality")


def quality() -> bool:
    """ALERT_MODE (operator, 2026-11-06: "quality rather than the quantity"): quality (default) sends only engine
    signals with their follow-ups, setups with all four B17 confirmations, the trend-change warning, the registered
    tests' checks and the reports; liquidity, structure and H-setup lines and unconfirmed setups stay on the website.
    Since B18 (operator, 2026-11-06: "confirm movement of market at every 4 h candle") the 4h candle breakouts with all
    four confirmations reach the phone too; the operator then asked (2026-11-06, "Yes please") for the 15m setups with all
    four confirmations back on the phone beside them. Unconfirmed setups stay on the website and in the records.
    all = every alert as before. sixty (the default) narrows quality further: see sixty()."""
    return alert_mode() != "all"


def setups_on() -> bool:
    return os.environ.get("ALERT_SETUPS", "1").strip() != "0"


def setups_major() -> bool:
    """SETUP_LEVELS=major keeps only the previous day / week / month levels (about 1-2 alerts a day instead of ~18)."""
    return os.environ.get("SETUP_LEVELS", "all").strip().lower() == "major"


def setup_scan(payloads: dict, since: int | None, seen: dict) -> list[dict]:
    """The registered rules on the site's 15m bars closed after since; levels and zones from the 15m, 1h and 4h
    payloads (the engine's order blocks and volume profile on GC futures volume)."""
    p = payloads.get("15m")
    if not p or (p.get("meta") or {}).get("synthetic"):
        return []
    ch = p.get("chart") or {}
    t, h, lo_, c = ch.get("t") or [], ch.get("h") or [], ch.get("l") or [], ch.get("c") or []
    n = min(len(t), len(h), len(lo_), len(c))
    if n < 2:
        return []
    t, h, lo_, c = t[:n], h[:n], lo_[:n], c[:n]
    lv = setup_levels(t, h, lo_, (payloads.get("1h") or {}).get("chart"), (payloads.get("4h") or {}).get("chart"))
    for k in ("pdh", "pdl", "pwh", "pwl"):
        lv[k.upper()] = (ch.get(k) or [None] * n)[:n]
    if setups_major():
        lv = {k: (v if k in SETUP_MAJOR else [None] * n) for k, v in lv.items()}
    z = {k: (ch.get(k) or [None] * n)[:n] for k in SETUP_ZKEYS}
    rows = [i for i in range(n) if since is None or t[i] > since]
    ev = setup_events(t, h, lo_, c, lv, z, rows, seen)
    if ev:
        votes = trend_votes(t, (payloads.get("1h") or {}).get("chart"), (payloads.get("4h") or {}).get("chart"))
        bull, bear = (ch.get("bull") or [None] * n)[:n], (ch.get("bear") or [None] * n)[:n]
        for e in ev:
            e["checks"] = setup_checks(e, votes, bull, bear)
            e["confirmed"] = all(e["checks"].values())
    return ev


H4_HIST = (0.458, 319, 0.462, "not an edge")   # B18 development 2020-22: +$15 before -$13, n, random, verdict


def h4_scan(payloads: dict, since: int | None) -> list[dict]:
    """B18 on the site's 4h candles closed after since (levels from the 4h payload, PMH / PML and trend from the 1h)."""
    p = payloads.get("4h")
    if not p or (p.get("meta") or {}).get("synthetic"):
        return []
    ch = p.get("chart") or {}
    t, h, lo_, c = ch.get("t") or [], ch.get("h") or [], ch.get("l") or [], ch.get("c") or []
    n = min(len(t), len(h), len(lo_), len(c))
    if n < 2:
        return []
    t, h, lo_, c = t[:n], h[:n], lo_[:n], c[:n]
    h1 = (payloads.get("1h") or {}).get("chart")
    lv = setup_levels(t, h, lo_, h1, {"t": t, "h": h, "l": lo_})
    for k in ("pdh", "pdl", "pwh", "pwl"):
        lv[k.upper()] = (ch.get(k) or [None] * n)[:n]
    votes = trend_votes([x + 14400 for x in t], h1, {"t": t, "c": c})
    rows = [i for i in range(n) if since is None or t[i] > since]
    return h4_events(t, h, lo_, c, (ch.get("bull") or [None] * n)[:n], (ch.get("bear") or [None] * n)[:n], lv, votes, rows)


def h4_lines(e: dict, sid: int, pl: dict | None, now: dict | None, off: float, live: dict) -> list[str]:
    d, side = e["dir"], "BUY" if e["dir"] == 1 else "SELL"
    x = e["close"]
    lot = pl["lot"] if pl else 0.5
    oz = lot * 100.0
    prev = e["prev_high"] if d == 1 else e["prev_low"]
    beyond = " + ".join(f"{SETUP_NAMES[nm]} {_fmt(v, off)}" for nm, v in e["beyond"]) or "no day / week / month level"
    head = (f"XAUUSD 4h CANDLE BREAKOUT #{sid} {side} (your rule) -- the 4h candle closed {'above' if d == 1 else 'below'} the "
            f"previous 4h {'high' if d == 1 else 'low'} {_fmt(prev, off)} at {_fmt(x, off)} | beyond {beyond} | "
            f"candle closed {clocks(e['t_close'])}")
    out = [head]
    tm = alert_timing({"t": e["t"], "px": x, "dir": d, "sl": x - d * SETUP_SL_PX}, "4h", now, {"sl_px": SETUP_SL_PX})
    late, timing = timing_lines(tm, off)
    if late:
        out.append(late)
    ck = e["checks"]
    out.append("CONFIRMATIONS: " + " | ".join(f"{nm} {'YES' if ck.get(k) else 'no'}" for k, nm in (
        ("major", "beyond a day/week/month level"), ("trend", "trend 3 of 3"), ("bias", "engine bias"), ("session", "London/NY")))
        + (" -> ALL 4" if e["confirmed"] else ""))
    out.append(f"ENTRY {_fmt(x, off)} | SL {_fmt(x - d * SETUP_SL_PX, off)} (-${SETUP_SL_PX * oz:,.0f}) | TP1 {_fmt(x + d * 13, off)} "
               f"(close half, SL to entry) | +$15 at {_fmt(x + d * SETUP_TP_PX, off)} | TP2 {_fmt(x + d * 20, off)} | at {lot:g} lot")
    if pl:
        out.append(mt5_line(d, pl))
    g = live.get("4H CONFIRMED") or [0, 0]
    out.append(f"3-year record of this rule with all 4 (B18), 2020-22: +$15 before -$13 {H4_HIST[0]:.0%} of {H4_HIST[1]:,} "
               f"(random {H4_HIST[2]:.0%}): {H4_HIST[3]}" + (f" | live so far {g[1]}/{g[0]}" if g[0] else "")
               + " | information, not a confirmed signal")
    if timing:
        out.append(timing)
    return out


def setup_lines(e: dict, sid: int, pl: dict | None, now: dict | None, off: float, live: dict) -> list[str]:
    d, side = e["dir"], "BUY" if e["dir"] == 1 else "SELL"
    lv = " + ".join(f"{SETUP_NAMES[nm]} {_fmt(x, off)}" for nm, x in e["levels"])
    t_close = e["t"] + 900
    if e["kind"] == "SWEEP":
        what = (f"liquidity sweep: {lv} swept ({'low' if d == 1 else 'high'} {_fmt(e['low'] if d == 1 else e['high'], off)}), "
                f"closed back {'above' if d == 1 else 'below'} at {_fmt(e['close'], off)}")
    else:
        what = f"breakout: closed {'above' if d == 1 else 'below'} {lv} at {_fmt(e['close'], off)}"
    x = e["close"]
    lot = pl["lot"] if pl else 0.5
    oz = lot * 100.0
    out = [f"XAUUSD 15m SETUP #{sid} {side} (your rules) -- {what} | at {', '.join(e['zones'])} | bar closed {clocks(t_close)}"]
    tm = alert_timing({"t": e["t"], "px": x, "dir": d, "sl": x - d * SETUP_SL_PX}, "15m", now, {"sl_px": SETUP_SL_PX})
    late, timing = timing_lines(tm, off)
    if late:
        out.append(late)
    out.append(f"ENTRY {_fmt(x, off)} | SL {_fmt(x - d * SETUP_SL_PX, off)} (-${SETUP_SL_PX * oz:,.0f}) | TP1 {_fmt(x + d * 13, off)} "
               f"(close half, SL to entry) | +$15 at {_fmt(x + d * SETUP_TP_PX, off)} | TP2 {_fmt(x + d * 20, off)} | at {lot:g} lot")
    if pl:
        out.append(mt5_line(d, pl))
    ck = e.get("checks") or {}
    if ck:
        out.append("CONFIRMATIONS: " + " | ".join(f"{nm} {'YES' if ck.get(k) else 'no'}" for k, nm in (
            ("major", "day/week/month level"), ("trend", "trend 3 of 3"), ("bias", "engine bias"), ("session", "London/NY")))
            + (" -> ALL 4" if e.get("confirmed") else ""))
    hist = SETUP_HIST_CONFIRMED if e.get("confirmed") and SETUP_HIST_CONFIRMED else SETUP_HIST.get(e["kind"])
    which = "with all 4 confirmations (B17)" if e.get("confirmed") and SETUP_HIST_CONFIRMED else "(B16)"
    rec = (f"3-year record of this rule {which}, 2020-22: +$15 before -$13 {hist[0]:.0%} of {hist[1]:,} (random {hist[2]:.0%}): "
           f"{hist[3]}" if hist else "3-year record: being measured")
    lv_ = live.get(e["kind"]) or [0, 0]
    out.append(rec + (f" | live so far {lv_[1]}/{lv_[0]} reached +$15 first" if lv_[0] else "") +
               " | information, not a confirmed signal")
    if timing:
        out.append(timing)
    return out


def setup_track(setups: list[dict], chart: dict, p5: dict | None, now_t: int, off: float) -> tuple[list[str], list[dict], list[dict]]:
    """Each open setup's result: +$15 before -$13 on the same feed's 5m path (else the 15m bars); one line when it is
    decided; no result within a trading day = EXPIRED (not counted)."""
    lines, keep, closed = [], [], []
    for s in setups:
        p5path = plan_path5(s, p5)
        path = p5path or plan_path(s, chart)
        side = "BUY" if s["dir"] == 1 else "SELL"
        what = "4h CANDLE BREAKOUT" if s.get("kind") == "4H BREAKOUT" else "15m SETUP"   # the alert's own label
        head = f"XAUUSD {what} #{s['id']} {side} from {_fmt(s['entry'], off)}"
        if path["result"] is None:
            traded = path["bars"] * (300 if p5path else 900)      # trading time covered by bars, so a weekend does not count
            if traded >= SETUP_TRACK_SEC or now_t - s["t_dec"] > SETUP_STALE_SEC:
                closed.append({**s, **path, "result": "EXPIRED", "t_res": now_t})
                lines.append(f"{head}: neither +$15 nor -$13 within a trading day (not counted)")
            else:
                keep.append(s)
            continue
        closed.append({**s, **path})
        lines.append(f"{head}: " + {"TP": f"+$15 reached first ({_fmt(s['tp'], off)})", "SL": f"SL -$13 first ({_fmt(s['sl'], off)})",
                                     "BOTH": "+$15 and -$13 inside one bar (counted as SL)"}[path["result"]])
    return lines, keep, closed


def setup_record(store_dir: str | None, log: list[dict], now_t: int) -> dict:
    """The live record of every alerted setup (descriptive; the registered test is B16 on history). Saved to
    <store>/research_forward/ so the workflow copies it to forward-ledger."""
    path = os.path.join(store_dir, GRAB_DIR, SETUP_FILE) if store_dir else None
    started = now_t
    if path and os.path.exists(path):
        with open(path) as f:
            started = int(json.load(f).get("started_utc") or now_t)
    live: dict = {}
    for r in log:
        if r.get("result") in ("TP", "SL", "BOTH"):
            ck = "4H CONFIRMED" if r["kind"] == "4H BREAKOUT" else "CONFIRMED"
            for key in (r["kind"], ck) if r.get("confirmed") else (r["kind"],):
                g = live.setdefault(key, [0, 0])
                g[0] += 1
                g[1] += r["result"] == "TP"
    rec = {"rules": "research/registrations/B16.json", "started_utc": started, "setups": log, "live": live}
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(rec, f, indent=1)
    return rec


# ---------------- B15-ENGINE-FWD: the registered live test of the engine's own signal alerts ----------------
ENG_ID, ENG_FILE = "B15-ENGINE-FWD", "B15-ENGINE-FWD.json"   # in <store>/research_forward/, copied to forward-ledger
# Amendment F (audit/PREREGISTRATION.md, 2026-11-15): B15 measured the engine before F1-F4 and ends where the amended
# engine starts; B15b applies B15's rule unchanged to the amended engine. The switch is B15b's start: the first site run
# carrying this code, which is also the first run of the amended engine (both ship in the same merge).
ENG_B_ID, ENG_B_FILE = "B15b-ENGINE-FWD", "B15b-ENGINE-FWD.json"
# Amendment G (2026-11-30): the 10-year yield input changed, so B15b (the engine with key 1f88aad357497da4:4440d52587f5cc6b)
# ends where the Amendment G engine starts; B15c applies B15's rule unchanged to it. The switch is B15c's start.
ENG_C_ID, ENG_C_FILE = "B15c-ENGINE-FWD", "B15c-ENGINE-FWD.json"
# Amendment H (2026-12-02): the daily bars became New York sessions (D-18), so B15c (the engine with key
# 0302b60eab39b86c:944ec2fd008cdde7) ends where the Amendment H engine starts; B15d applies B15's rule unchanged to it.
ENG_D_ID, ENG_D_FILE = "B15d-ENGINE-FWD", "B15d-ENGINE-FWD.json"
# Amendment I (2026-12-03): the broker's costs, current macro values only and the 2-year yield without look-ahead, so B15d
# (the engine with key 0302b60eab39b86c:478383aa922bb788) ends where the Amendment I engine starts; B15e applies B15's
# rule unchanged to it.
ENG_E_ID, ENG_E_FILE = "B15e-ENGINE-FWD", "B15e-ENGINE-FWD.json"
ENG_TESTS = {ENG_ID: (ENG_FILE, "research/registrations/B15-ENGINE-FWD.json"),
             ENG_B_ID: (ENG_B_FILE, "research/registrations/B15b-ENGINE-FWD.json"),
             ENG_C_ID: (ENG_C_FILE, "research/registrations/B15c-ENGINE-FWD.json"),
             ENG_D_ID: (ENG_D_FILE, "research/registrations/B15d-ENGINE-FWD.json"),
             ENG_E_ID: (ENG_E_FILE, "research/registrations/B15e-ENGINE-FWD.json")}
ENG_ENDED_BY = {ENG_ID: "Amendment F", ENG_B_ID: "Amendment G", ENG_C_ID: "Amendment H",
                ENG_D_ID: "Amendment I"}                                                  # the amendment that ended each test
ENG_NEXT = {ENG_ID: "B15b", ENG_B_ID: "B15c", ENG_C_ID: "B15d", ENG_D_ID: "B15e"}         # the test that took over at that change
ENG_LOOKS = (30, 40, 50, 60, 70, 80, 90, 100)
ENG_PX = 13.0                            # TP1 and SL in price $ (registered)
ENG_BE = (13.0 + 0.26) / 26.0            # 51.0%
ENG_DEADLINE = "2027-06-30"


def eng_trades(vlog: list[dict], started: int, ended: int | None = None) -> tuple[list[dict], int]:
    """The test's trades: closed alert plans whose signal closed at / after the start (and before the end, for a test
    that has ended), with TP1 and SL $13 of price. TP1 first = TP; SL or both-in-one-bar = SL; no result in 3 days =
    EXPIRED (not counted). Returns (trades, excluded)."""
    out, excluded = [], 0
    for r in vlog:
        if _decision_t(r) < started or (ended is not None and _decision_t(r) >= ended) or \
                r.get("result") not in ("TP", "SL", "BOTH", "EXPIRED"):
            continue
        if abs(abs(r["tp"] - r["entry"]) - ENG_PX) > 0.011 or abs(abs(r["entry"] - r["sl"]) - ENG_PX) > 0.011:
            excluded += 1
            continue
        out.append({"id": r.get("id"), "tf": r["tf"], "dir": r["dir"], "entry": r["entry"], "t_dec": _decision_t(r),
                    "status": "TP" if r["result"] == "TP" else "EXPIRED" if r["result"] == "EXPIRED" else "SL",
                    "result": r["result"], "t_res": int(r.get("t_res") or 0), "tp2_result": r.get("tp2_result"),
                    "path": r.get("path"), "late": r.get("late"), "move_alert": r.get("move_alert"),
                    "session": r.get("session") or session_of(_decision_t(r))})
    return out, excluded


def eng_verdict(trades: list[dict], book: dict, now_t: int, ended: int | None = None, ended_by: str = "Amendment F") -> dict:
    """The registered rule (that of B9-GRAB-FWD): checks only at 30, 40 ... 100 decided results in the order they
    resolved; PROVEN when the Wilson 95% lower bound is above 51.0% at a check; NOT PROVEN at 100 or after the
    deadline. A verdict is final. A test ended by an amendment (B15 at Amendment F) still applies its checks to the
    trades it took, but the deadline gives it no verdict: it stopped collecting, it was not refuted."""
    dec = sorted((x for x in trades if x["status"] in ("TP", "SL")), key=lambda x: (x["t_res"], x["t_dec"]))
    checks = list(book.get("checks") or [])
    verdict = book.get("verdict")
    if verdict is None:
        for look in ENG_LOOKS:
            if len(dec) < look or any(ch["n"] == look for ch in checks):
                continue
            k = sum(x["status"] == "TP" for x in dec[:look])
            lo, hi = _wilson(k, look)
            checks.append({"n": look, "tp": k, "wilson": [lo, hi], "utc": now_t, "proven": lo > ENG_BE})
            if lo > ENG_BE:
                verdict = {"verdict": "PROVEN", "at_n": look, "utc": now_t}
                break
        if verdict is None and (len(dec) >= ENG_LOOKS[-1] or (ended is None and
                                datetime.fromtimestamp(now_t, timezone.utc).date() > date.fromisoformat(ENG_DEADLINE))):
            verdict = {"verdict": "NOT PROVEN", "at_n": len(dec), "utc": now_t}
    n, k = len(dec), sum(x["status"] == "TP" for x in dec)
    lo, hi = _wilson(k, n)
    nxt = next((x for x in ENG_LOOKS if x > n), None)
    status = (f"{verdict['verdict']} at {verdict['at_n']} results" if verdict else
              f"ENDED at the engine change ({ended_by}): {n} results, {k}/{n} TP1 first; no verdict" if ended is not None and n else
              f"ENDED at the engine change ({ended_by}): no result; no verdict" if ended is not None else
              f"COLLECTING: {n} results, {k / n:.0%} TP1 first; {'first' if n < ENG_LOOKS[0] else 'next'} check at {nxt}" if n else
              f"COLLECTING: no result yet; first check at {ENG_LOOKS[0]}")
    return {"checks": checks, "verdict": verdict, "n": n, "tp": k, "sl": n - k, "rate": k / n if n else None,
            "wilson": [lo, hi] if n else None, "next_check": None if verdict or ended is not None else nxt, "status": status}


def eng_run(store_dir: str | None, vlog: list[dict], plans: list[dict], now_t: int, tid: str = ENG_ID,
            ended: int | None = None) -> tuple[list[str], dict]:
    """Every run: rebuild the test's trades from the plan log, apply the rule, save the record (every trade and every
    check) to <store>/research_forward/, and return a phone line for each new check and for the verdict.
    `tid` names the test (B15 or B15b, ENG_TESTS); `ended`, once given, ends it: signals from then on are not its
    trades. The end is saved with the record and never moved afterwards."""
    fname, reg = ENG_TESTS[tid]
    path = os.path.join(store_dir, GRAB_DIR, fname) if store_dir else None
    book: dict = {}
    if path and os.path.exists(path):
        with open(path) as f:
            book = json.load(f)
    started = int(book.get("started_utc") or now_t)
    end = book.get("ended_utc")
    end = int(end) if end is not None else (None if ended is None else int(ended))
    trades, excluded = eng_trades(vlog, started, end)
    v = eng_verdict(trades, book, now_t, end, ENG_ENDED_BY.get(tid, "the engine change"))
    old = {c["n"] for c in book.get("checks") or []}
    lines = []
    for c in v["checks"]:
        if c["n"] not in old:
            lines.append(f"ENGINE TEST ({tid}) CHECK at {c['n']} results: TP1 first {c['tp']}/{c['n']} = {c['tp'] / c['n']:.0%} "
                         f"(95% {c['wilson'][0]:.0%}-{c['wilson'][1]:.0%}; break-even {ENG_BE:.0%}) -> "
                         + ("PROVEN" if c["proven"] else "not proven yet"))
    if v["verdict"] and not book.get("verdict"):
        lines.append(f"ENGINE TEST ({tid}): {v['verdict']['verdict']} at {v['verdict']['at_n']} results. "
                     + ("The engine's signal alerts beat break-even on new data; an average, not a guarantee for one trade."
                        if v["verdict"]["verdict"] == "PROVEN" else "Not confirmed: treat the engine's alerts as unproven."))
    rec = {"id": tid, "registration": reg, "started_utc": started, **({"ended_utc": end} if end is not None else {}),
           "trades": trades, "excluded": excluded, "checks": v["checks"], "verdict": v["verdict"]}
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(rec, f, indent=1)
    by_tf: dict = {}
    for x in trades:
        if x["status"] in ("TP", "SL"):
            g = by_tf.setdefault(x["tf"], [0, 0])
            g[0] += 1
            g[1] += x["status"] == "TP"
    tp1 = [x for x in trades if x["status"] == "TP" and x.get("tp2_result")]
    block = {"id": tid, "registration": reg, "started_utc": started, "ended_utc": end, "break_even": ENG_BE,
             "ended_by": ENG_ENDED_BY.get(tid) if end is not None else None, "next_id": ENG_NEXT.get(tid) if end is not None else None,
             "looks": list(ENG_LOOKS), "deadline": ENG_DEADLINE,
             **{k: v[k] for k in ("n", "tp", "sl", "rate", "wilson", "status", "next_check", "verdict", "checks")},
             "open": sum(1 for p in plans if _decision_t(p) >= started and (end is None or _decision_t(p) < end)),
             "excluded": excluded,
             "expired": sum(1 for x in trades if x["status"] == "EXPIRED"),
             "by_tf": {k: {"n": a, "tp": b} for k, (a, b) in sorted(by_tf.items())},
             "tp2": {"of_tp1": len(tp1), "hit": sum(1 for x in tp1 if x["tp2_result"] == "TP2")},
             "recent": trades[::-1][:10]}
    return lines, block


def grab_lines_new(tr: dict, now: dict | None, off: float = 0.0) -> list[str]:
    side, d = ("BUY", 1) if tr["dir"] == 1 else ("SELL", -1)
    back = "above" if d == 1 else "below"
    pools = " + ".join(f"{nm} {_fmt(px, off)}" for nm, px in zip(tr["pools"], tr["levels"]))
    s1, s2 = ("-", "+") if d == 1 else ("+", "-")
    late, timing = timing_lines(alert_timing({"t": tr["t"], "px": tr["entry"], "dir": d, "sl": tr["sl"]}, tr["tf"], now,
                                             {"sl_px": GRAB_SL}), off)
    out = [f"XAUUSD {tr['tf']} GRAB FORWARD TEST #{tr['id']}: {side} after {pools} swept, closed back {back} at {_fmt(tr['entry'], off)}"]
    if late:
        out.append(late)
    out.append(f"TEST TRADE: entry {_fmt(tr['entry'], off)} TP {_fmt(tr['tp'], off)} (+$650) SL {_fmt(tr['sl'], off)} (-$650) | "
               f"{MT5_PREFIX} {side} at market, then SL = your fill {s1} {GRAB_SL:.2f}, TP = your fill {s2} {GRAB_TP:.2f}")
    if timing:
        out.append(timing)
    return out


def grab_line_done(tr: dict, status: str, off: float = 0.0) -> str:
    side = "BUY" if tr["dir"] == 1 else "SELL"
    head = f"XAUUSD GRAB TEST #{tr['id']} {side} from {_fmt(tr['entry'], off)}"
    when = datetime.fromtimestamp(tr["t_res"], timezone.utc).strftime("%d %b %H:%M UTC") + f" = {mt5_clock(tr['t_res']):%H:%M} MT5"
    what = {"TP": f"TP {_fmt(tr['tp'], off)} HIT +$650 ({when} 5m bar)", "SL": f"SL {_fmt(tr['sl'], off)} HIT -$650 ({when} 5m bar)",
            "NONE": "no TP or SL within one trading day (not counted)", "GAP": "price data missing for its path (not counted)"}
    return f"{head}: {what[tr['status']]} | test {status}"


def grab_run(store_dir: str | None, state: dict, payloads: dict, t_send: int, off: float = 0.0) -> tuple[list[str], dict]:
    """One run of B9-GRAB-FWD: resolve open test trades, open new ones, check the verdict. Returns the alert lines and
    the website block. The record (every trade and every check) is kept in <store>/research_forward/."""
    g = state.setdefault("grab", {})
    path = os.path.join(store_dir, GRAB_DIR, GRAB_FILE) if store_dir else None
    book = {"id": GRAB_ID, "trades": [], "checks": [], "verdict": None}
    if path and os.path.exists(path):
        with open(path) as f:
            book = json.load(f)
    if g.get("started_utc") is None:                        # the first run with this code: start, replay nothing
        g["started_utc"] = book.get("started_utc") or t_send
    book["started_utc"] = g["started_utc"]
    pos, seen, trades = g.setdefault("pos", {}), g.setdefault("seen", {}), book["trades"]
    p5 = payloads.get("5m")
    lines, done = [], []
    for i, tr in enumerate(trades):                         # results first
        if tr["status"] == "OPEN":
            trades[i] = grab_resolve(tr, p5, t_send)
            if trades[i]["status"] != "OPEN":
                done.append(trades[i])
    new, fzs = [], {}
    for tf in GRAB_TFS:                                     # then new test trades, 15m before 30m before 1h before 4h
        p = payloads.get(tf)
        if not p or p["meta"].get("synthetic") or not (p.get("chart") or {}).get("t"):
            continue
        last_t = p["chart"]["t"][-1]
        same5 = p5 if p5 is not None and (p5.get("meta") or {}).get("price_source") == p["meta"].get("price_source") else None
        if tf in pos:
            for tr in grab_new(p, pos[tf], g["started_utc"], seen):
                tr["id"] = len(trades) + 1
                pn = price_now(payloads, tf)
                tr["alert"] = {"t": t_send, **({"px": pn["px"], "t_px": pn["t"], "live": pn["live"]} if pn else {})}
                trades.append(tr)
                new.append(tr)
                fzs[tr["id"]] = freshness(int(tr["t"]) + TF_SEC.get(tf, 0), tr["dir"], tr["entry"], GRAB_SL, GRAB_TP,
                                          tr["alert"], [p, same5])   # stale-signal protection; the record is untouched
                if fzs[tr["id"]]["state"] != "FRESH":
                    gate_note(state, f"grab:{tr['id']}", fzs[tr["id"]])
        pos[tf] = last_t
    sm = grab_verdict(trades, book, t_send)
    book["checks"], book["verdict"] = sm["checks"], sm["verdict"]
    quiet = gate_quiet(state, "grab")
    for tr in done:
        ln = grab_line_done(tr, sm["status"], off)
        lines.append(RECORD_ONLY + ln if tr.get("id") in quiet else ln)
    stale_g = []
    for tr in new:
        fz = fzs.get(tr["id"]) or {"state": "FRESH"}
        nl = grab_lines_new(tr, tr["alert"], off)
        if fz["state"] == "NOT ACTIONABLE":
            stale_g.append(stale_item("BUY" if tr["dir"] == 1 else "SELL", f"{tr['tf']} GRAB TEST #{tr['id']}",
                                      int(tr["t"]) + TF_SEC.get(tr["tf"], 0), tr["entry"], fz, off))
            lines += [RECORD_ONLY + x for x in nl]
            continue
        lines += nl[:1] + ([delayed_line(fz, off)] if fz["state"] == "DELAYED" else []) + nl[1:]
    if stale_g:
        lines.append(stale_line("grab test trade" + ("s" if len(stale_g) > 1 else ""), stale_g))
    if new:
        lines.append(f"Registered test {GRAB_ID}, not a proven signal: {sm['status']} (break-even {GRAB_BE:.0%})")
    keep_from = trading_day(t_send - 3 * 86400)
    g["seen"] = {k: v for k, v in seen.items() if v >= keep_from}
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(book, f, indent=1)
    by = {}
    for dim, fn in (("timeframe", lambda x: x["tf"]), ("side", lambda x: "BUY" if x["dir"] == 1 else "SELL"),
                    ("pool", lambda x: {"D": "day", "W": "week", "M": "month"}.get(x["pools"][0][1:2], "?") if x["pools"] else "?")):
        grp: dict = {}
        for x in trades:
            if x["status"] in ("TP", "SL"):
                a = grp.setdefault(fn(x), [0, 0])
                a[0] += 1
                a[1] += x["status"] == "TP"
        by[dim] = {k: {"n": v[0], "tp": v[1], "rate": v[1] / v[0]} for k, v in sorted(grp.items())}
    counts = {s: sum(x["status"] == s for x in trades) for s in ("OPEN", "TP", "SL", "NONE", "GAP")}
    block = {"id": GRAB_ID, "started_utc": g["started_utc"], "tp_px": GRAB_TP, "sl_px": GRAB_SL, "break_even": GRAB_BE,
             "looks": list(GRAB_LOOKS), "deadline": GRAB_DEADLINE, "counts": counts, **sm, "by": by,
             "open": [x for x in trades if x["status"] == "OPEN"][-20:],
             "recent": [x for x in trades if x["status"] != "OPEN"][::-1][:15]}
    return lines, block


PLAN_TP2_DEFAULT_PX = 20.0            # TP2 in price $ (the operator's choice, 2026-11-06): $1,000 at 0.5 lot


# IA-06 (audit 2026-11-14): two cost figures are in use and neither is broker-verified: the operator's plan cost
# (PLAN_COST_PER_LOT, default $26 per lot = $0.26/oz round trip) and the research cost model (session spread + 2 x $0.20
# slippage + $7 per lot = $0.77-0.97/oz). One definition of each, here; every plan break-even on the phone and the site
# shows both. The registered tests (B15 ENG_BE, B9 GRAB_BE, B24) keep the constants they were registered with.
PLAN_COST_PER_LOT_DEFAULT = 26.0
COST_MODEL_OZ = (0.77, 0.97)
# The upper bound's parts, $ per oz round trip (research/harness.cost_pts): the off-session spread, 2 x $0.20 slippage,
# $7 commission per 100-oz lot. The feed has no bid / ask, so this is a model, not the broker's live spread.
COST_MODEL_PARTS = {"spread": 0.50, "slippage": 0.40, "commission": 0.07}


def cost_parts(cost_oz: float) -> dict | None:
    """The spread / slippage / commission split of the sizing cost when it is the research model's upper bound; None
    when the operator's own cost is the higher one (one figure, no split)."""
    return dict(COST_MODEL_PARTS) if abs(cost_oz - COST_MODEL_OZ[1]) < 1e-9 else None


def break_even_at(pl: dict, cost_oz: float) -> float:
    """P(TP1 first) at which the plan breaks even with a round-trip cost of cost_oz $ per oz."""
    return (pl["sl_usd"] + cost_oz * pl["lot"] * 100.0) / (pl["sl_usd"] + pl["tp_usd"])


def cost_note(pl: dict) -> str:
    lo, hi = (break_even_at(pl, c) for c in COST_MODEL_OZ)
    return (f"at your ${pl['cost_usd'] / (pl['lot'] * 100.0):.2f}/oz cost ({lo:.0%}-{hi:.0%} at the research cost model "
            f"${COST_MODEL_OZ[0]:.2f}-{COST_MODEL_OZ[1]:.2f}/oz; neither broker-verified)")


PLAN_RISK_PCT_DEFAULT = 2.6            # operator, 2026-11-14: "Use 2.6% of $25,000" ($650 risk budget per trade)
PLAN_ACCOUNT_DEFAULT = 25000.0         # ACCOUNT_USD (the same account the daily-limit check uses)
PLAN_LOT_MAX_DEFAULT = 50.0            # PLAN_LOT_MAX: the broker's maximum volume is UNVERIFIED (audit D1); a cap, not a target


def plan_cfg() -> dict | None:
    """The operator's plan from the environment; None when PLAN=0.

    GEOMETRY (price distances) as before: SL = PLAN_SL_USD / (PLAN_LOT x 100 oz), TP1 = PLAN_TP_USD / (PLAN_LOT x 100),
    TP2 = PLAN_TP2_USD the same way (defaults $650 / $650 at 0.5 lot = $13 / $13, TP2 $20). B15-ENGINE-FWD and
    B9-GRAB-FWD count plans by these $ of price, so sizing never changes them.

    SIZE (remediation N1, operator 2026-11-14): lot = the largest volume step whose loss at the stop INCLUDING the
    round-trip cost stays within the risk budget ACCOUNT_USD x PLAN_RISK_PCT / 100 (defaults $25,000 x 2.6% = $650).
    The cost used for sizing is the HIGHER of the operator's cost (PLAN_COST_PER_LOT) and the research cost model,
    because neither is broker-verified (IA-06). With two targets the lot is a multiple of 0.02 so it splits into two
    equal halves. A lot below the minimum (0.01, or 0.02 with two targets) is flagged over_budget (the alert says NO
    TRADE for this size); a lot above PLAN_LOT_MAX is capped. PLAN_SIZING=fixed restores the fixed PLAN_LOT."""
    if os.environ.get("PLAN", "1").strip() == "0":
        return None

    def num(k: str, d: float) -> float:
        try:
            v = float(os.environ.get(k, "") or d)
        except ValueError:
            return d
        return v if v > 0 else d
    ref_lot, sl, tp, cpl = num("PLAN_LOT", 0.5), num("PLAN_SL_USD", 650.0), num("PLAN_TP_USD", 650.0), num("PLAN_COST_PER_LOT", PLAN_COST_PER_LOT_DEFAULT)
    ref_oz = ref_lot * 100.0
    raw = os.environ.get("PLAN_TP2_USD", "").strip()
    try:
        tp2 = float(raw) if raw else PLAN_TP2_DEFAULT_PX * ref_oz
    except ValueError:
        tp2 = PLAN_TP2_DEFAULT_PX * ref_oz
    tp2 = tp2 if tp2 > tp else 0.0                      # 0 (or not beyond TP1): one TP
    sl_px, tp_px, tp2_px = sl / ref_oz, tp / ref_oz, (tp2 / ref_oz if tp2 else None)
    acct, risk_pct = num("ACCOUNT_USD", PLAN_ACCOUNT_DEFAULT), num("PLAN_RISK_PCT", PLAN_RISK_PCT_DEFAULT)
    budget = acct * risk_pct / 100.0
    size_cost = max(cpl / 100.0, COST_MODEL_OZ[1])
    step = 0.02 if tp2_px else 0.01
    lot_max = num("PLAN_LOT_MAX", PLAN_LOT_MAX_DEFAULT)
    if os.environ.get("PLAN_SIZING", "").strip().lower() == "fixed":
        lot, sizing = ref_lot, "fixed"
    else:
        sizing = "risk"
        k = math.floor(budget / ((sl_px + size_cost) * 100.0) / step + 1e-9)
        lot = round(k * step, 2)
        if lot < step:                                  # below the minimum: the smallest lot, flagged over_budget below
            lot = step
        lot = min(lot, lot_max)
    oz = lot * 100.0
    loss_max = oz * (sl_px + size_cost)
    return {"lot": lot, "sl_usd": sl_px * oz, "tp_usd": tp_px * oz, "cost_usd": cpl * lot, "sl_px": sl_px, "tp_px": tp_px,
            "tp2_usd": tp2_px * oz if tp2_px else 0.0, "tp2_px": tp2_px, "sizing": sizing, "account": acct,
            "risk_pct": risk_pct, "budget": budget, "size_cost_oz": size_cost, "cost_parts": cost_parts(size_cost),
            "loss_at_stop_max": loss_max, "lot_step": step, "lot_max": lot_max,
            "risk_pct_actual": 100.0 * loss_max / acct, "over_budget": loss_max > budget + 1e-6}


def sizing_line(pl: dict) -> str:
    """How the lot was chosen, and NO TRADE when even the minimum lot exceeds the budget (N1)."""
    if pl.get("sizing") != "risk":
        return (f"SIZE: fixed {pl['lot']:g} lot (PLAN_SIZING=fixed): loss at the stop up to ${pl['loss_at_stop_max']:,.0f} = "
                f"{pl['risk_pct_actual']:.2f}% of ${pl['account']:,.0f}")
    head = (f"SIZE: {pl['lot']:g} lot = risk budget {pl['risk_pct']:g}% of ${pl['account']:,.0f} (${pl['budget']:,.0f}); loss at the "
            f"stop incl. cost up to ${pl['loss_at_stop_max']:,.0f} = {pl['risk_pct_actual']:.2f}% (sized at ${pl['size_cost_oz']:.2f}/oz, "
            f"the higher of your cost and the research model)")
    return ("NO TRADE at this size: " + head + " -- the minimum lot exceeds the budget") if pl.get("over_budget") else head


def plan_levels(entry: float, d: int, pl: dict) -> tuple[float, float]:
    """(SL, TP) prices of the plan for a signal at `entry` in direction d (+1 BUY, -1 SELL)."""
    return entry - d * pl["sl_px"], entry + d * pl["tp_px"]


def plan_line(entry: float, d: int, pl: dict, off: float = 0.0) -> str:
    sl, tp = plan_levels(entry, d, pl)
    first = pl["sl_px"] / (pl["sl_px"] + pl["tp_px"])
    be = (pl["sl_usd"] + pl["cost_usd"]) / (pl["sl_usd"] + pl["tp_usd"])
    if pl.get("tp2_px"):
        tp2, p2 = entry + d * pl["tp2_px"], pl["tp_px"] / pl["tp2_px"]
        return (f"YOUR PLAN {pl['lot']:g} lot: SL {_fmt(sl, off)} (-${pl['sl_usd']:,.0f}) | TP1 {_fmt(tp, off)}: close half "
                f"(+${pl['tp_usd'] / 2:,.0f}), move SL to entry | TP2 {_fmt(tp2, off)}: the rest (+${pl['tp2_usd'] / 2:,.0f}) | "
                f"odds with no edge: SL {1 - first:.0%} · TP1 then entry {first * (1 - p2):.0%} · TP2 {first * p2:.0%} "
                f"({NO_EDGE_NOTE}) | break-even {be:.0%} TP1 first {cost_note(pl)}")
    return (f"YOUR PLAN {pl['lot']:g} lot: SL {_fmt(sl, off)} (-${pl['sl_usd']:,.0f}) TP {_fmt(tp, off)} (+${pl['tp_usd']:,.0f}) | "
            f"TP first ~{first:.0%} ({NO_EDGE_NOTE}) | break-even {be:.0%} {cost_note(pl)}")


def plan_path(plan: dict, chart: dict) -> dict:
    """The plan's path on the bars AFTER its signal bar: result ('TP' | 'SL' | 'BOTH' | None while open), the bar it
    happened on, how far price went for (mfe) and against (mae) the trade in $ of price, and the bars it took."""
    t, h, l = chart.get("t") or [], chart.get("h") or [], chart.get("l") or []
    d, sl, tp, e = plan["dir"], plan["sl"], plan["tp"], plan["entry"]
    mfe = mae = 0.0
    bars = 0
    for k in range(len(t)):
        if t[k] <= plan["t"] or h[k] is None or l[k] is None:
            continue
        bars += 1
        mfe = max(mfe, (h[k] - e) if d == 1 else (e - l[k]))
        mae = max(mae, (e - l[k]) if d == 1 else (h[k] - e))
        hit_tp = h[k] >= tp if d == 1 else l[k] <= tp
        hit_sl = l[k] <= sl if d == 1 else h[k] >= sl
        what = "BOTH" if hit_tp and hit_sl else "TP" if hit_tp else "SL" if hit_sl else None
        if what:
            return {"result": what, "t_res": t[k], "mfe": mfe, "mae": mae, "bars": bars}
    return {"result": None, "t_res": None, "mfe": mfe, "mae": mae, "bars": bars}


def plan_path5(plan: dict, p5: dict | None) -> dict | None:
    """The plan's path on the 5-minute bars opening at / after its signal's close, with the trade_race tie rule (a bar
    touching both levels is a loss, 'BOTH', unless it opened beyond the TP). None when the 5m bars do not cover that
    close (the caller then uses the signal's own timeframe)."""
    if not p5 or (p5.get("meta") or {}).get("synthetic"):
        return None
    ch = p5.get("chart") or {}
    t, o, h, lo_ = ch.get("t") or [], ch.get("o") or [], ch.get("h") or [], ch.get("l") or []
    t_dec = _decision_t(plan)
    if not t or t[0] > t_dec:
        return None
    d, sl, tp, e = plan["dir"], plan["sl"], plan["tp"], plan["entry"]
    mfe = mae = 0.0
    bars = 0
    for k in range(len(t)):
        if t[k] < t_dec or h[k] is None or lo_[k] is None:
            continue
        bars += 1
        mfe = max(mfe, (h[k] - e) if d == 1 else (e - lo_[k]))
        mae = max(mae, (e - lo_[k]) if d == 1 else (h[k] - e))
        hit_tp = h[k] >= tp if d == 1 else lo_[k] <= tp
        hit_sl = lo_[k] <= sl if d == 1 else h[k] >= sl
        if hit_tp and hit_sl:
            beyond = o[k] is not None and (o[k] - tp) * d >= 0
            what = "TP" if beyond else "BOTH"
        else:
            what = "TP" if hit_tp else "SL" if hit_sl else None
        if what:
            return {"result": what, "t_res": t[k], "mfe": mfe, "mae": mae, "bars": bars, "path": "5m"}
    return {"result": None, "t_res": None, "mfe": mfe, "mae": mae, "bars": bars, "path": "5m"}


def plan_stage2(plan: dict, chart: dict, t_from: int) -> dict:
    """After TP1 (on the bar opening at t_from): the rest's TP2 against the SL moved to the entry, on the bars opening
    after that bar. A bar touching both counts as break-even (BE) unless it opened beyond TP2."""
    t, h, lo_ = chart.get("t") or [], chart.get("h") or [], chart.get("l") or []
    o = chart.get("o") or [None] * len(t)
    d, e, tp2 = plan["dir"], plan["entry"], plan["tp2"]
    for k in range(len(t)):
        if t[k] <= t_from or h[k] is None or lo_[k] is None:
            continue
        hit2 = h[k] >= tp2 if d == 1 else lo_[k] <= tp2
        hit_be = lo_[k] <= e if d == 1 else h[k] >= e
        if hit2 and hit_be:
            return {"result": "TP2" if (o[k] is not None and (o[k] - tp2) * d >= 0) else "BE", "t_res": t[k]}
        if hit2 or hit_be:
            return {"result": "TP2" if hit2 else "BE", "t_res": t[k]}
    return {"result": None, "t_res": None}


def plan_updates(plans: list[dict], tf: str, chart: dict, now_t: int, off: float = 0.0,
                 p5: dict | None = None, quiet: set | None = None,
                 refs: list | None = None) -> tuple[list[str], list[dict], list[dict]]:
    """Follow-up alerts for this timeframe's open plans, the plans still open afterwards, and the ones that closed.
    p5: the same feed's 5m payload; plans are resolved on it when it covers their signal's close. quiet: ids of plans
    whose alert was NOT ACTIONABLE (stale-signal protection): their lines start with RECORD_ONLY (website only).
    refs (P-0, delivery only): when given, receives (line index, plan id, event key) for every line returned, the event
    one of EXPIRED / TP1 / TP2 / BE / TP / SL / BOTH; lines, plans and results are unchanged."""
    lines, keep, closed = [], [], []
    for pl in plans:
        if pl["tf"] != tf:
            keep.append(pl)
            continue
        side = "BUY" if pl["dir"] == 1 else "SELL"

        def ref(ev: str, pl=pl, side=side) -> None:        # the event the NEXT line carries
            if refs is not None:
                refs.append((len(lines), pl.get("id"), event_key(ev, tf, pl["t"], side)))
        head = f"XAUUSD {tf} YOUR PLAN {side} from {_fmt(pl['entry'], off)}"
        if quiet and pl.get("id") in quiet:
            head = RECORD_ONLY + head
        path = plan_path5(pl, p5) or plan_path(pl, chart)
        if path["result"] is None:
            if now_t - pl["t"] > PLAN_TRACK_SEC:
                ref("EXPIRED")
                lines.append(f"{head}: no TP or SL after 3 days on the site's prices -- check the trade in MT5 (tracking stopped)")
                closed.append({**pl, **path, "result": "EXPIRED", "t_res": now_t})
            else:
                keep.append(pl)
            continue
        what, bt = path["result"], path["t_res"]

        def clock(x, path=path):
            return (datetime.fromtimestamp(x, timezone.utc).strftime("%d %b %H:%M UTC") + f" = {mt5_clock(x):%H:%M} MT5"
                    + (" 5m" if path.get("path") == "5m" else ""))
        hhmm = clock(bt)
        to_tp, to_sl = abs(pl["tp"] - pl["entry"]), abs(pl["entry"] - pl["sl"])
        two = what == "TP" and pl.get("tp2") is not None
        if two:                                            # TP1 hit: half closed, the rest runs to TP2 or the entry
            if not pl.get("tp1_sent"):
                s = (f"{head}: TP1 {_fmt(pl['tp'], off)} HIT +${pl['tp_usd'] / 2:,.0f} on half -- close half, move the other "
                     f"half's SL to your fill (break-even); it runs to TP2 {_fmt(pl['tp2'], off)} (+${pl['tp2_usd'] / 2:,.0f}) "
                     f"({hhmm} bar)")
                if path["mfe"] - to_tp < FEED_MARGIN:
                    s += f" | only ${path['mfe'] - to_tp:.2f} past TP1 on the site's prices: confirm in MT5 (broker prices differ)"
                ref("TP1")
                lines.append(s)
                pl = {**pl, "tp1_sent": True, "t_tp1": bt}
            ch2 = (p5 or {}).get("chart") if path.get("path") == "5m" else chart
            s2 = plan_stage2(pl, ch2 or {}, bt)
            banked = pl["tp_usd"] / 2
            if s2["result"] is None:
                if now_t - pl["t"] > PLAN_TRACK_SEC:
                    ref("EXPIRED")
                    lines.append(f"{head}: no TP2 or break-even after 3 days on the site's prices -- check MT5 (tracking "
                                 f"stopped); +${banked:,.0f} banked at TP1")
                    closed.append({**pl, **path, "tp2_result": "EXPIRED", "t_tp2": now_t})
                else:
                    keep.append(pl)
                continue
            if s2["result"] == "TP2":
                ref("TP2")
                lines.append(f"{head}: TP2 {_fmt(pl['tp2'], off)} HIT -- trade closed: +${banked + pl['tp2_usd'] / 2:,.0f} "
                             f"total ({clock(s2['t_res'])} bar)")
            else:
                ref("BE")
                lines.append(f"{head}: back at entry {_fmt(pl['entry'], off)} after TP1 -- the rest closed at break-even: "
                             f"+${banked:,.0f} total ({clock(s2['t_res'])} bar)")
            closed.append({**pl, **path, "tp2_result": s2["result"], "t_tp2": s2["t_res"]})
            continue
        closed.append({**pl, **path})
        if what == "TP":
            s = f"{head}: TP {_fmt(pl['tp'], off)} HIT +${pl['tp_usd']:,.0f} -- trade closed in profit ({hhmm} bar)"
            past = path["mfe"] - to_tp
            if past < FEED_MARGIN:
                s += f" | only ${past:.2f} past TP on the site's prices: confirm in MT5 (broker prices differ)"
            ref("TP")
            lines.append(s)
        elif what == "SL":
            s = f"{head}: SL {_fmt(pl['sl'], off)} HIT -${pl['sl_usd']:,.0f} -- trade closed at the stop ({hhmm} bar)"
            past, short = path["mae"] - to_sl, to_tp - path["mfe"]
            if past < FEED_MARGIN:
                s += f" | only ${past:.2f} past SL on the site's prices: confirm in MT5 (broker prices differ)"
            if short < FEED_MARGIN:
                s += f" | price came within ${max(short, 0):.2f} of TP: check MT5, your TP may have filled"
            ref("SL")
            lines.append(s)
        else:
            ref("BOTH")
            lines.append(f"{head}: TP and SL both inside the {hhmm} bar -- order unknown, check MT5 (counted as SL)")
    return lines, keep, closed


# ---------------- validation: how the market answered every alerted signal ----------------
def session_of(t: int) -> str:
    h = (int(t) % 86400) // 3600
    return next(nm for a, b, nm in SESSIONS if a <= h < b)


def trading_day(t: int) -> str:
    """The New York trading day of an instant: a day runs from 17:00 to 17:00 New York (gold's daily close)."""
    return (datetime.fromtimestamp(int(t), NY) + timedelta(hours=7)).strftime("%Y-%m-%d")


def trading_week(t: int) -> str:
    """ISO week of the trading day; the weekend belongs to the coming week, so a week ends at Friday's close."""
    d = date.fromisoformat(trading_day(t))
    if d.weekday() >= 5:
        d += timedelta(days=7 - d.weekday())
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    hw = z * math.sqrt(max(p * (1 - p) / n + z * z / (4 * n * n), 0.0)) / d
    return (max(0.0, c - hw), min(1.0, c + hw))


def _decision_t(r: dict) -> int:
    return int(r.get("t_dec") or (r["t"] + TF_SEC.get(r["tf"], 0)))


def summarize(recs: list[dict], cost_per_lot: float) -> dict:
    """Validation of closed plans: TP-first rate against target, geometry and break-even, money, near misses, and
    the same per timeframe, session, side and weekday. Groups are flagged only when the evidence is clear."""
    dec = [r for r in recs if r.get("result") in ("TP", "SL", "BOTH")]
    n, tp = len(dec), sum(r["result"] == "TP" for r in dec)

    def cost(r):
        return cost_per_lot * float(r.get("lot") or 0.5)
    exp = sum(r["sl_usd"] / (r["sl_usd"] + r["tp_usd"]) for r in dec) / n if n else math.nan
    be = sum((r["sl_usd"] + cost(r)) / (r["sl_usd"] + r["tp_usd"]) for r in dec) / n if n else math.nan
    def won(r):                                          # two targets: half at TP1, the rest at TP2 or the entry
        if r.get("tp2_result") and r.get("tp2_usd"):
            return r["tp_usd"] / 2 + (r["tp2_usd"] / 2 if r["tp2_result"] == "TP2" else 0.0)
        return r["tp_usd"]
    net = sum((won(r) if r["result"] == "TP" else -r["sl_usd"]) - cost(r) for r in dec)
    oz = [float(r.get("lot") or 0.5) * 100.0 for r in dec]
    stops = [r for r in dec if r["result"] != "TP"]
    wins = [r for r in dec if r["result"] == "TP"]
    near = sum(1 for r in stops if r.get("mfe", 0) >= 0.8 * abs(r["tp"] - r["entry"]))
    close_call = sum(1 for r in wins if r.get("mae", 0) >= 0.8 * abs(r["entry"] - r["sl"]))
    lo, hi = _wilson(tp, n)
    out = {"n": n, "tp": tp, "sl": n - tp, "expired": sum(r.get("result") == "EXPIRED" for r in recs),
           "tp2": sum(1 for r in dec if r.get("tp2_result") == "TP2"), "be_after_tp1": sum(1 for r in dec if r.get("tp2_result") == "BE"),
           "rate": tp / n if n else math.nan, "wilson": [lo, hi], "target": 0.90, "expected": exp, "break_even": be,
           "net_usd": net, "near_misses": near, "close_calls": close_call,
           "avg_mfe_usd": sum(r.get("mfe", 0) * o for r, o in zip(dec, oz)) / n if n else math.nan,
           "avg_mae_usd": sum(r.get("mae", 0) * o for r, o in zip(dec, oz)) / n if n else math.nan, "by": {}}
    keys = {"timeframe": lambda r: r["tf"], "session": lambda r: r.get("session") or session_of(_decision_t(r)),
            "side": lambda r: "BUY" if r["dir"] == 1 else "SELL",
            "weekday": lambda r: r.get("dow") or date.fromisoformat(trading_day(_decision_t(r))).strftime("%a")}
    for dim, fn in keys.items():
        grp: dict = {}
        for r in dec:
            g = grp.setdefault(fn(r), [0, 0])
            g[0] += 1
            g[1] += r["result"] == "TP"
        out["by"][dim] = {}
        for key, (gn, gk) in sorted(grp.items()):
            glo, ghi = _wilson(gk, gn)
            flag = ("WEAK" if ghi < be else "STRONG" if glo > be else "") if gn >= MIN_N and math.isfinite(be) else ""
            out["by"][dim][key] = {"n": gn, "tp": gk, "rate": gk / gn, "wilson": [glo, ghi], "flag": flag}
    out["advice"] = advice(out)
    return out


def advice(sm: dict) -> list[str]:
    """Plain-language findings from a summary. Only clear evidence becomes an instruction."""
    if not sm["n"]:
        return ["No validated signals yet: results appear as each alerted signal reaches its TP or SL."]
    a = [(f"TP hit first {sm['tp']} of {sm['n']} = {sm['rate']:.0%} against your 90% target "
          f"({100 * (sm['rate'] - 0.9):+.0f} points). Your SL / TP sizes predict {sm['expected']:.0%}; break-even is {sm['break_even']:.0%}.")]
    if sm["n"] < MIN_N:
        a.append(f"Only {sm['n']} results: too few to tell skill from luck. A group is judged after {MIN_N} results.")
    for dim, groups in sm["by"].items():
        for key, g in groups.items():
            if g["flag"] == "WEAK":
                a.append(f"WEAK - {dim} {key}: {g['tp']}/{g['n']} TP first (95% range {g['wilson'][0]:.0%}-{g['wilson'][1]:.0%}), "
                         f"below break-even. Stop taking these signals.")
            elif g["flag"] == "STRONG":
                a.append(f"STRONG - {dim} {key}: {g['tp']}/{g['n']} TP first (95% range {g['wilson'][0]:.0%}-{g['wilson'][1]:.0%}), "
                         f"above break-even. Keep them; confirm on more trades before sizing up.")
    if sm["sl"] >= 5 and sm["near_misses"] / sm["sl"] >= 0.25:
        a.append(f"{sm['near_misses']} of {sm['sl']} stopped trades first went 80%+ of the way to TP: price often turns just "
                 f"before TP. A closer TP would win more of these but pays less per win.")
    if sm["tp"] >= 5 and sm["close_calls"] / sm["tp"] >= 0.25:
        a.append(f"{sm['close_calls']} of {sm['tp']} winners first came within 20% of the SL: the stop barely survived.")
    return a


def report_lines(kind: str, label: str, sm: dict, open_n: int = 0) -> list[str]:
    """The daily / weekly phone summary."""
    if not sm["n"] and not open_n:
        return [f"XAUUSD {kind} VALIDATION {label}: no alerted signal closed (and none open)."]
    tfs = " ".join(f"{k} {g['tp']}/{g['n']}" for k, g in sm["by"].get("timeframe", {}).items())
    head = (f"XAUUSD {kind} VALIDATION {label}: {sm['n']} signals closed, TP first {sm['tp']}/{sm['n']}"
            + (f" = {sm['rate']:.0%}" if sm["n"] else "")
            + f" (target 90%, expected {sm['expected']:.0%}, break-even {sm['break_even']:.0%}) | net ${sm['net_usd']:+,.0f} at your plan"
            if sm["n"] else f"XAUUSD {kind} VALIDATION {label}: no signal closed yet")
    head += (f" | by timeframe {tfs}" if tfs else "") + (f" | near misses {sm['near_misses']}" if sm["n"] else "") + (f" | still open {open_n}" if open_n else "")
    return [head] + [x for x in sm["advice"][1:3]] + ["Details: website > Your plan alerts > Validation."]


def period_report_lines(kind: str, label: str, recs: list[dict], open_plans: list[dict], cost_per_lot: float) -> list[str]:
    """The daily / weekly phone summary, split by where the alerts go (operator approval 2026-11-13, audit F-05).

    In sixty mode (production) only the 15m engine alerts reach the phone; the 30m / 1h / 4h plans are opened and scored
    on the website only. The summary then reports the phone's timeframe first and the website-only records on their own
    line, so the headline count is no longer mixed with plans the phone was never sent. The 15m count is by timeframe:
    a 15m signal held back by the stale-signal gate (NOT ACTIONABLE, record only) is still a 15m record, as before. In
    the other modes every alerted timeframe reaches the phone and the summary is unchanged. Wording only: the records
    and the website's validation block are computed exactly as before."""
    if not sixty():
        return report_lines(kind, label, summarize(recs, cost_per_lot), len(open_plans))
    phone = [r for r in recs if r.get("tf") in PHONE_TFS_SIXTY]
    web = [r for r in recs if r.get("tf") not in PHONE_TFS_SIXTY]
    p_open = sum(1 for p in open_plans if p.get("tf") in PHONE_TFS_SIXTY)
    w_open = len(open_plans) - p_open
    out = report_lines(kind, f"{label} \u2014 {', '.join(PHONE_TFS_SIXTY)} (your phone's timeframe)", summarize(phone, cost_per_lot),
                       p_open)
    if web or w_open:
        sw = summarize(web, cost_per_lot)
        tfs = sorted({r.get("tf") for r in web} | {p.get("tf") for p in open_plans if p.get("tf") not in PHONE_TFS_SIXTY},
                     key=lambda x: TF_SEC.get(x, 0))
        line = (f"WEBSITE ONLY ({', '.join(tfs)}; not sent to your phone): "
                + (f"{sw['n']} closed, TP first {sw['tp']}/{sw['n']} = {sw['rate']:.0%}" if sw["n"] else "none closed")
                + (f" | still open {w_open}" if w_open else ""))
        out.insert(1, line)
    return out


def validation_block(log: list[dict], plans: list[dict], now_t: int, cost_per_lot: float) -> dict:
    """Today / this week / all time, for the website."""
    day, week = trading_day(now_t), trading_week(now_t)
    today = [r for r in log if trading_day(_decision_t(r)) == day]
    wk = [r for r in log if trading_week(_decision_t(r)) == week]
    return {"day": day, "week": week, "today": summarize(today, cost_per_lot), "this_week": summarize(wk, cost_per_lot),
            "all": summarize(log, cost_per_lot),
            "open_today": sum(1 for p in plans if trading_day(_decision_t(p)) == day),
            "open_week": sum(1 for p in plans if trading_week(_decision_t(p)) == week)}


def news_lines(news: dict | None, now_t: int, last_alerted: int | None) -> tuple[list[str], int | None]:
    """One alert per dated NFP / CPI / FOMC window, sent on the first run inside it (Pine Visuals v86 alertOnNews).
    Display only: the engine neither blocks nor re-costs news. Returns the lines and the event time now alerted."""
    if not news or os.environ.get("ALERT_NEWS", "1").strip() == "0":
        return [], last_alerted
    b, a = news["before_min"] * 60, news["after_min"] * 60
    for e in news["events"]:
        if e["t"] - b <= now_t <= e["t"] + a and (last_alerted is None or e["t"] > last_alerted):
            utc = datetime.fromtimestamp(e["t"], timezone.utc).strftime("%H:%M")
            return [f"XAUUSD NEWS WINDOW: {e['name']} {e['ny'][5:]} New York ({utc} UTC), window -{news['before_min']}/+{news['after_min']} min. "
                    f"Spreads widen and stops can be skipped. Display only: the DECISION is the engine's."], e["t"]
    return [], last_alerted


# ---------------- P-0 delivery integrity (operator, 2026-11-14; docs/deploy/P0_NOTIFICATION_INTEGRITY_SPEC.md) ----------
# How a phone message is sent, retried, de-duplicated, recorded and explained. Nothing here changes a signal, a plan, a
# level, a result or a record: plans are created before, and independently of, any send.
# States: SIGNAL_GENERATED (the event exists) -> SEND_ATTEMPTED (each HTTP request) -> SERVER_ACCEPTED (2xx on attempt
# 1; or an earlier run's acceptance, from ntfy's cache or this store's own record) | SEND_FAILED (attempt 1 failed) ->
# RETRY_SUCCEEDED (2xx on attempt 2; or ntfy's cache shows attempt 1 had arrived) | RETRY_FAILED. An accepted message
# ends DELIVERY_UNCONFIRMED: a server holds it; the system has no acknowledgement that the phone showed it.
DELIVERY = "alerts_delivery.json"     # every attempt (no secret, no full text): the website's window of the records
DELIVERY_MAX = 1000
NOTIFY_STATE = "alerts_notify.json"   # undelivered plan openings and pending delivery warnings (state, not a record)
NOTIF_DIR = "notifications"           # <store>/notifications/<YYYY-MM-DD>.jsonl (the run's UTC day): every attempt WITH its
                                      # full text (decision D1); one small file changes per run; the workflow merges them
                                      # into the forward ledger (git history, never forced)
SEND_TIMEOUT = (5, 10)                # connect, read (s); was one 15 s value
RETRY_PAUSE_SEC = 5                   # before attempt 2 (and before the cache check that precedes it)
RETRY_429_PAUSE_SEC = 30              # GA-07: after HTTP 429 (rate limited). On 22 Nov 23:52 UTC attempt 2 came 5 s after a
                                      # 429 and was refused again; ntfy.sh limits anonymous senders by IP, which GitHub's
                                      # runners share. At most once per channel per run: a second failure marks it down.
CACHE_RETRY_SINCE = "15m"             # before attempt 2: did attempt 1 reach ntfy after all?
CACHE_RUN_SINCE, CACHE_RUN_SEC = "6h", 6 * 3600   # once per run: what earlier runs already had accepted (ntfy keeps 12 h)
RETRY_HTTP = (429, 500, 502, 503, 504)
PART_LIMIT = {"ntfy": (4096, True), "telegram": (4096, False), "discord": (2000, False)}   # each channel's hard limit
RESENT_MAX, REF_MAX, MARK_MAX = 110, 22, 10   # the longest RESENT line, "ref xq-<key>-<n>" line and "(i/n) " mark: a
                                              # body is split only if it could exceed the limit once marked as a resend
DELIVERY_BUDGET_SEC = 120             # once a run has spent this long in requests and cache reads: no more retries or
                                      # cache reads in that run (one attempt per message), so hanging channels cannot
                                      # eat the job's 20-minute limit
UNDELIVERED_KEEP_SEC = 3 * 86400      # an undelivered plan's entry is dropped this long after the plan closed
PENDING_MAX = 50
ACCEPTED = ("SERVER_ACCEPTED", "RETRY_SUCCEEDED")
FINAL_OK = "DELIVERY_UNCONFIRMED"     # never "delivered": nothing confirms the phone
# Operator decision B (2026-11-26): server acceptance is never called delivery. Every message's records also carry
# five separate statuses (delivery_status): SENT_TO_NTFY (YES / PARTLY / NO / NOT_CONFIGURED), PHONE_DELIVERY and
# PHONE_DISPLAY (NOT_VERIFIABLE: ntfy, Telegram and Discord report only that their server accepted a message),
# SEND_FAILED (an attempt failed) and RETRY_ATTEMPTED (a second request was sent). They describe; they decide nothing.
STATUS_NAMES = ("SENT_TO_NTFY", "PHONE_DELIVERY", "PHONE_DISPLAY", "SEND_FAILED", "RETRY_ATTEMPTED")
NOT_VERIFIABLE = "NOT_VERIFIABLE"
_DELIVERIES: list[dict] = []
_EVENTS: dict | None = None           # set by _say() just before each send(): stream, event keys, plan ids; cleared after
_RUN: dict | None = None              # this run's delivery context (store, notify state, caches, channels down)
_sleep = time.sleep                   # the retry pause (tests replace it)


def retry_on() -> bool:
    """DELIVERY_RETRY=0 (repository variable) turns the retry and every cache / record check off without a revert."""
    return os.environ.get("DELIVERY_RETRY", "1").strip() != "0"


def _sha(text: str, n: int = 16) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:n]


def event_key(kind: str, tf: str, bar, side) -> str:
    """An event's idempotency key: deterministic and independent of the alert state (the same after a lost save)."""
    sd = side if isinstance(side, str) else ("BUY" if side == 1 else "SELL")
    return f"{kind}:{tf}:{int(bar)}:{sd}"


def notif_key(events: list[str]) -> str:
    """A message's key: the first 10 hex digits of SHA-256 over its sorted event keys (its ntfy tag is xq-<key>)."""
    return _sha("\n".join(sorted(set(events))), 10)


def _secret_values() -> list[str]:
    vals = [os.environ.get(k, "").strip() for k in ("NTFY_TOPIC", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "DISCORD_WEBHOOK_URL",
                                                     "FAST_NTFY_TOPIC", "FAST_EXPORT_TOKEN")]
    hook = vals[3]
    if hook:                                               # an error can quote the webhook's path alone
        path = hook.split("://", 1)[-1].partition("/")[2]
        vals += ["/" + path, path.rsplit("/", 1)[-1]] if path else []
    return sorted({v for v in vals if len(v) >= 4}, key=len, reverse=True)


def _redact(text) -> str:
    out = _src_redact(str(text))
    for v in _secret_values():
        out = out.replace(v, "***")
    return out[:160]                                       # cut after the secrets are gone, never before


def _channels_cfg() -> list[tuple]:
    """The configured channels as (name, post(text, tag)); the values never leave this function."""
    out = []
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if topic:
        out.append(("ntfy", lambda text, tag: requests.post(f"https://ntfy.sh/{topic}", data=text.encode(), timeout=SEND_TIMEOUT,
                                                           headers={"Title": "XAUUSD Quantum", "Tags": tag})))
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tok and chat:
        out.append(("telegram", lambda text, tag: requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                                                               json={"chat_id": chat, "text": text}, timeout=SEND_TIMEOUT)))
    hook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if hook:
        out.append(("discord", lambda text, tag: requests.post(hook, json={"content": text}, timeout=SEND_TIMEOUT)))
    return out


def _classify(e: BaseException) -> tuple[bool, bool]:
    """(retryable, uncertain) for an exception; uncertain = the server may have received the request. Recorded only:
    the policy does not depend on it (the cache check before attempt 2 decides)."""
    rq = getattr(requests, "exceptions", None)
    if rq is not None:
        if isinstance(e, rq.ConnectTimeout):
            return True, False                             # never connected
        if isinstance(e, (rq.ReadTimeout, rq.ChunkedEncodingError)):
            return True, True                              # the request was written; the answer was lost
        if isinstance(e, rq.ConnectionError):
            msg = str(e)
            never = any(x in msg for x in ("NewConnectionError", "NameResolutionError", "Failed to resolve", "Connection refused",
                                           "Name or service not known", "Temporary failure in name resolution"))
            return True, not never
        if isinstance(e, rq.Timeout):
            return True, True
        if isinstance(e, rq.RequestException):
            return False, False                            # bad URL / schema / header: configuration, not the network
    if isinstance(e, ConnectionRefusedError):
        return True, False
    if isinstance(e, OSError):
        return True, True
    return False, False


def _attempt(name: str, post, text: str, tag: str) -> dict:
    """One HTTP request on one channel. ok only on HTTP 2xx (before 2026-11-11 any answer counted)."""
    t0 = time.time()
    rec = {"channel": name, "http": None, "id": None, "t_start": int(t0 * 1000), "exception": None, "request": True}
    try:
        r = post(text, tag)
        code = getattr(r, "status_code", None)
        rec["http"] = code if isinstance(code, int) else None
        ok = rec["http"] is not None and 200 <= rec["http"] < 300
        if ok and name == "ntfy":
            try:
                rec["id"] = (r.json() or {}).get("id")
            except Exception:  # noqa: BLE001  (an id is a nicety; the status decides)
                rec["id"] = None
        rec["retryable"], rec["uncertain"] = rec["http"] in RETRY_HTTP, rec["http"] in (502, 504)
    except Exception as e:  # noqa: BLE001  (a channel failure must never stop the alerts)
        ok = False
        rec["retryable"], rec["uncertain"] = _classify(e)
        rec["error"] = rec["exception"] = type(e).__name__
        rec["error_detail"] = _redact(e)
    rec["t_end"], rec["ok"] = int(time.time() * 1000), ok
    return rec


def _why(rec: dict) -> str:
    return rec.get("exception") or f"HTTP {rec.get('http')}"


def _poll_tags(since: str) -> tuple[set | None, str | None]:
    """The tags of the messages ntfy's cache holds for the topic (the request outage_notice.py makes); (None, why)
    when it cannot be read -- the caller then sends (fails open: a lost alert costs more than a marked duplicate)."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic or requests is None:
        return None, "no ntfy topic"
    try:
        r = requests.get(f"https://ntfy.sh/{topic}/json?poll=1&since={since}", timeout=SEND_TIMEOUT)
        if getattr(r, "status_code", None) != 200:
            return None, f"HTTP {getattr(r, 'status_code', None)}"
        tags = set()
        for ln in (getattr(r, "text", "") or "").splitlines():
            try:
                m = json.loads(ln)
            except ValueError:
                continue
            if isinstance(m, dict) and m.get("event") == "message":
                tags.update(t for t in (m.get("tags") or []) if isinstance(t, str))
        return tags, None
    except Exception as e:  # noqa: BLE001  (an unreadable cache never stops a send)
        return None, type(e).__name__


def _new_ctx(store_dir: str | None, t_run: int, nstate: dict | None = None) -> dict:
    return {"store": store_dir, "t_run": int(t_run), "state": nstate or {"open": {}, "pending_warnings": []},
            "polled": False, "seen": None, "seen_why": None, "local": None, "down": set(), "reconciled": False, "spent": 0.0}


def _over_budget(R: dict) -> bool:
    return R.get("spent", 0.0) >= DELIVERY_BUDGET_SEC


def _timed(R: dict, fn, *a):
    t0 = time.monotonic()
    try:
        return fn(*a)
    finally:
        R["spent"] = R.get("spent", 0.0) + time.monotonic() - t0


def _ctx() -> dict:
    """This run's delivery context; a send outside run() (a test, a tool) gets a throwaway one."""
    return _RUN if _RUN is not None else _new_ctx(None, int(time.time()))


def _run_cache(R: dict) -> set | None:
    """ntfy's cache over the last 6 h, read once per run (before this run's first ntfy message)."""
    if not R["polled"]:
        R["polled"] = True
        R["seen"], R["seen_why"] = (None, "delivery time budget used up") if _over_budget(R) else _timed(R, _poll_tags, CACHE_RUN_SINCE)
    return R["seen"]


def _day(t: int) -> str:
    return datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d")


def _day_files(store_dir: str, t: int) -> list[str]:
    """The record files that can hold the last 6 h of runs (today's and, before 06:00 UTC, yesterday's)."""
    d = os.path.join(store_dir, NOTIF_DIR)
    return [os.path.join(d, f"{n}.jsonl") for n in sorted({_day(t), _day(t - CACHE_RUN_SEC)})]


def _local(R: dict) -> dict:
    """This store's own record of what EARLIER runs (last 6 h) did with each (tag, channel): accepted, or failed
    and why. It survives a crash before the alert state is written (each message's records are appended at once)."""
    if R["local"] is None:
        R["local"] = {}
        if R["store"]:
            for path in _day_files(R["store"], R["t_run"]):
                try:
                    with open(path) as f:
                        rows = [json.loads(x) for x in f if x.strip()]
                except (OSError, ValueError):
                    continue
                for r in rows:
                    tr = r.get("t_run")
                    if not isinstance(tr, int) or not R["t_run"] - CACHE_RUN_SEC <= tr < R["t_run"]:
                        continue                           # another run's records only, from the last 6 h
                    if not r.get("request") and r.get("state") not in ACCEPTED:
                        continue                           # "no channel configured": nothing was tried
                    k = (r.get("tag"), r.get("channel"))
                    if r.get("state") in ACCEPTED:
                        R["local"][k] = {"accepted": True}
                    elif not R["local"].get(k, {}).get("accepted"):
                        R["local"][k] = {"accepted": False, "why": _why(r)}
    return R["local"]


def _prior(R: dict, name: str, tag: str) -> dict | None:
    """What an earlier run already did with this exact message on this channel (None = nothing known, or checks off)."""
    if not retry_on():
        return None
    loc = _local(R).get((tag, name))
    if loc and loc["accepted"]:
        return {"accepted": True, "where": "record"}
    if name == "ntfy":
        seen = _run_cache(R)
        if seen is not None and tag in seen:
            return {"accepted": True, "where": "cache"}
    return {"accepted": False, "why": loc["why"]} if loc else None


def _marked(lines: list[str], notes: list[str], name: str, tag: str) -> list[str]:
    """A resend: RESENT first, the same tag (ntfy) or a ref line (Telegram / Discord, which carry no tag)."""
    if not notes:
        return lines
    top = len(TRADE_DISCLAIMER) if tuple(lines[:len(TRADE_DISCLAIMER)]) == TRADE_DISCLAIMER else 0   # #101: stays first
    return lines[:top] + [f"RESENT ({'; '.join(notes)})"[:RESENT_MAX]] + lines[top:] + ([] if name == "ntfy" else [f"ref {tag}"[:REF_MAX]])


def _body(text: str) -> dict:
    return {"text": text, "body_sha16": _sha(text), "bytes": len(text.encode()), "body_lines": text.count("\n") + 1}


def _deliver(R: dict, name: str, post, lines: list[str], tag: str) -> tuple[str, list[dict], list[str]]:
    """One message part on one channel: attempt 1; then, when it failed with a retryable error (retry on, the channel
    not already down this run), a 5 s pause, ntfy's cache check, and attempt 2. (channel state, records, trail)."""
    trail = ["SIGNAL_GENERATED"]
    pr = _prior(R, name, tag)
    if pr and pr["accepted"]:
        trail.append("SERVER_ACCEPTED")
        rec = {"channel": name, "tag": tag, "attempt": 0, "http": None, "id": None, "exception": None, "ok": True,
               "t_start": int(time.time() * 1000), "t_end": int(time.time() * 1000), "resent": False, "request": False,
               "cache_check": "hit" if pr["where"] == "cache" else "none", "found_in": pr["where"],
               "state": "SERVER_ACCEPTED", "note": "already accepted by an earlier run: not sent again"}
        rec.update(_body("\n".join(lines)))
        return "SERVER_ACCEPTED", [rec], trail
    notes = [f"an earlier run's attempt failed: {pr['why']}"] if pr else []
    text = "\n".join(_marked(lines, notes, name, tag))
    trail.append("SEND_ATTEMPTED")
    a1 = _timed(R, _attempt, name, post, text, tag)
    a1.update(attempt=1, tag=tag, resent=bool(notes), cache_check="none", **_body(text))
    if a1["ok"]:
        a1["state"] = "SERVER_ACCEPTED"
        trail.append("SERVER_ACCEPTED")
        return "SERVER_ACCEPTED", [a1], trail
    a1["state"] = "SEND_FAILED"
    trail.append("SEND_FAILED")
    skip = ("retry off (DELIVERY_RETRY=0)" if not retry_on() else "not retryable" if not a1["retryable"]
            else "channel failed twice earlier in this run" if name in R["down"]
            else "delivery time budget of this run used up" if _over_budget(R) else None)
    if skip:
        a1["no_retry"] = skip
        return "SEND_FAILED", [a1], trail
    _sleep(RETRY_429_PAUSE_SEC if a1.get("http") == 429 else RETRY_PAUSE_SEC)
    cache = "none"
    if name == "ntfy":
        t0 = time.time()
        tags, why = _timed(R, _poll_tags, CACHE_RETRY_SINCE)
        if tags is not None and tag in tags:               # attempt 1 had arrived: nothing is sent twice
            trail.append("RETRY_SUCCEEDED")
            a2 = {"channel": name, "tag": tag, "attempt": 2, "http": None, "id": None, "exception": None, "ok": True,
                  "t_start": int(t0 * 1000), "t_end": int(time.time() * 1000), "resent": False, "cache_check": "hit",
                  "request": False, "state": "RETRY_SUCCEEDED", "note": "attempt 1 had reached ntfy (found in its cache): not resent"}
            a2.update(_body(text))
            return "RETRY_SUCCEEDED", [a1, a2], trail
        cache = "miss" if tags is not None else "unavailable"
    text2 = "\n".join(_marked(lines, notes + [f"first attempt failed: {_why(a1)}"], name, tag))
    trail.append("SEND_ATTEMPTED")
    a2 = _timed(R, _attempt, name, post, text2, tag)
    a2.update(attempt=2, tag=tag, resent=True, cache_check=cache, **_body(text2))
    a2["state"] = "RETRY_SUCCEEDED" if a2["ok"] else "RETRY_FAILED"
    trail.append(a2["state"])
    if not a2["ok"]:
        R["down"].add(name)                                # per-run budget: one attempt for its later messages
    return a2["state"], [a1, a2], trail


def split_parts(lines: list[str], channel: str) -> list[list[str]]:
    """A message too long for the channel as parts marked (1/n) ... (n/n), in order: nothing is ever cut off (ntfy turns
    a body over 4,096 bytes into a file attachment; Discord took 1,900 characters and silently dropped the rest). A
    message is split only when it could pass the channel's hard limit (ntfy 4,096 bytes, Telegram 4,096 / Discord
    2,000 characters) once a RESENT line (and on Telegram / Discord a ref line) is added, so a message that is shown in
    full today stays one message. The warning and undelivered-plan lines come first, so they are in part 1."""
    lim, in_bytes = PART_LIMIT.get(channel, (4096, True))
    mark = RESENT_MAX + 1 + (0 if channel == "ntfy" else REF_MAX + 1)

    def size(x: str) -> int:
        return len(x.encode()) if in_bytes else len(x)
    if size("\n".join(lines)) <= lim - mark:
        return [list(lines)]
    room = lim - mark - MARK_MAX
    pieces = []
    for ln in lines:                                       # a single line longer than a part is split, not cut
        while size(ln) > room:
            k = room
            while k > 1 and size(ln[:k]) > room:
                k -= 1
            pieces.append(ln[:k])
            ln = ln[k:]
        pieces.append(ln)
    parts, cur, n = [], [], 0
    for pc in pieces:
        add = size(pc) + (1 if cur else 0)
        if cur and n + add > room:
            parts.append(cur)
            cur, n, add = [], 0, size(pc)
        cur.append(pc)
        n += add
    parts.append(cur)
    return [[f"({i}/{len(parts)}) {p[0]}"] + p[1:] for i, p in enumerate(parts, 1)]


def _hm(t: int, ref_t: int, date_always: bool = False) -> str:
    d = datetime.fromtimestamp(int(t), timezone.utc)
    same = d.date() == datetime.fromtimestamp(int(ref_t), timezone.utc).date()
    return d.strftime("%H:%M UTC" if same and not date_always else "%d %b %H:%M UTC")


def _warning_lines(R: dict, key: str | None = None) -> tuple[list[str], list[str]]:
    """The DELIVERY WARNING that opens the next accepted message (any stream), and the ids it carries; never a
    warning about the message being sent (key: a message regenerated after a crash)."""
    pw = [w for w in (R["state"].get("pending_warnings") or []) if w.get("notif_key") != key]
    if not pw:
        return [], []
    n = len(pw)
    items = [f"{_hm(w['t'], R['t_run'], True)}, {w['desc']}, {w['attempts']} attempt{'' if w['attempts'] == 1 else 's'}, "
             f"{w['why']}" for w in pw[-5:]]
    more = f"; and {n - 5} earlier" if n > 5 else ""
    plan = any(w.get("open_plan") for w in pw)
    tail = (" Its levels follow where it matters." if n == 1 else " Their levels follow where it matters.") if plan else ""
    return [f"DELIVERY WARNING: {n} alert{'s were' if n > 1 else ' was'} NOT delivered ({'; '.join(items)}{more}).{tail}"], \
        [w["id"] for w in pw]


def _actions_warning(msg: str) -> None:
    """A GitHub Actions annotation (parsed from the pipeline's output) and a line in the run's summary."""
    m = msg.replace("%", "%25").replace("\r", " ").replace("\n", " ")[:400]
    print(f"::warning title=phone alert not delivered::{m}", flush=True)
    p = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if p:
        try:
            with open(p, "a") as f:
                f.write(f"- phone alert not delivered: {m}\n")
        except OSError:
            pass


def _record(R: dict, recs: list[dict]) -> None:
    """Every attempt: to the run's buffer (alerts_delivery.json, without the text) and, with the full text, appended at
    once to <store>/notifications/<YYYY-MM-DD>.jsonl (so a crash later in the run cannot lose it)."""
    for r in recs:
        _DELIVERIES.append({k: v for k, v in r.items() if k != "text"})
    if not R["store"] or not recs:
        return
    try:
        os.makedirs(os.path.join(R["store"], NOTIF_DIR), exist_ok=True)
        by = {}
        for r in recs:
            by.setdefault(_day(r.get("t_run") or r["t"]), []).append(r)
        for day, rs in by.items():
            with open(os.path.join(R["store"], NOTIF_DIR, f"{day}.jsonl"), "a") as f:
                f.write("".join(json.dumps(json_safe(r), sort_keys=True) + "\n" for r in rs))
    except OSError as e:                                   # the buffer still has them; say so, never stop the alerts
        _actions_warning(f"notification record not written ({type(e).__name__})")


def _arrived(seen: set, key: str, parts: int) -> bool:
    if parts <= 1:
        return f"xq-{key}" in seen
    return all(f"xq-{key}-{i}" in seen for i in range(1, parts + 1))


def _reconcile(R: dict) -> None:
    """Once per run, before its first message: an earlier failure whose tag ntfy's cache now holds DID arrive (an
    uncertain error: e.g. a timeout after the server had it). Its undelivered-plan entry and its pending warning are
    removed, so no message claims it was not delivered; the finding is recorded."""
    if R["reconciled"]:
        return
    R["reconciled"] = True
    ns = R["state"]
    if not retry_on() or not (ns["open"] or ns["pending_warnings"]) or not os.environ.get("NTFY_TOPIC", "").strip():
        return
    seen = _run_cache(R)
    if not seen:
        return
    found = {}
    for pid, u in list(ns["open"].items()):
        if _arrived(seen, u["notif_key"], u.get("parts", 1)):
            found[u["notif_key"]] = u.get("stream", "plan")
            del ns["open"][pid]
    keep = []
    for w in ns["pending_warnings"]:
        if _arrived(seen, w["notif_key"], w.get("parts", 1)):
            found.setdefault(w["notif_key"], w.get("stream", "?"))
        else:
            keep.append(w)
    ns["pending_warnings"] = keep
    now = int(time.time())
    _record(R, [{"t": now, "t_run": R["t_run"], "channel": "ntfy", "tag": f"xq-{k}", "notif_key": k, "stream": st, "attempt": 0,
                 "http": None, "id": None, "exception": None, "ok": True, "t_start": now * 1000, "t_end": now * 1000,
                 "request": False, "cache_check": "hit", "state": "SERVER_ACCEPTED", "final_state": FINAL_OK, "rid": f"xq-{k}:reconcile:{R['t_run']}",
                 "note": "recorded as failed by an earlier run, but found in ntfy's cache: it had arrived"}
                for k, st in sorted(found.items())])


def send(lines: list[str]) -> list[str]:
    """Send one phone message on every configured channel; returns the channels whose server accepted it (accepted:
    DELIVERY_UNCONFIRMED -- not proof that the phone showed it). The events it carries come from _EVENTS (set by
    _say() in run()), which is cleared whatever happens, so a later send never inherits them."""
    global _EVENTS
    ctx, _EVENTS = (_EVENTS or {}), None
    try:
        return _send(list(lines or []), ctx)
    finally:
        _EVENTS = None


def _send(lines: list[str], ctx: dict) -> list[str]:
    if not lines:
        return []
    R = _ctx()
    stream = ctx.get("stream") or "unlabelled"
    base = "\n".join(lines)
    events = sorted(set(ctx.get("events") or [f"CONTENT:{stream}:{R['t_run']}:{_sha(base, 10)}"]))   # unique to this run
    key = notif_key(events)
    _reconcile(R)
    warn, wids = _warning_lines(R, key)
    top = len(TRADE_DISCLAIMER) if tuple(lines[:len(TRADE_DISCLAIMER)]) == TRADE_DISCLAIMER else 0
    body = lines[:top] + warn + lines[top:]                # the disclaimer (#101), when present, stays first
    meta = {"t": int(time.time()), "t_run": R["t_run"], "sha16": _sha(base), "lines": len(lines),
            "first": (without_disclaimer(lines) or lines)[0][:80],
            "notif_key": key, "event_keys": events, "plan_ids": list(ctx.get("plan_ids") or []), "stream": stream,
            "warnings_carried": len(wids), "retry_on": retry_on()}
    chans = _channels_cfg() if requests is not None else []
    recs, states, parts_n = [], {}, 1
    if not chans:
        why = "no channel configured" if requests is not None else "requests not installed"
        r = {"channel": None, "tag": f"xq-{key}", "attempt": 0, "http": None, "id": None, "ok": False, "exception": why,
             "state": "SEND_FAILED", "trail": ["SIGNAL_GENERATED", "SEND_FAILED"], "cache_check": "none", "resent": False,
             "request": False, "t_start": None, "t_end": None, "part": "1/1"}
        r.update(_body("\n".join(body)))
        recs.append(r)
        final = "SEND_FAILED"
        _actions_warning(f"{stream}: nothing sent ({why})")
    else:
        for name, post in chans:
            parts = split_parts(body, name)
            parts_n = max(parts_n, len(parts)) if name == "ntfy" else parts_n
            got = []
            for i, part in enumerate(parts, 1):
                tag = f"xq-{key}" if len(parts) == 1 else f"xq-{key}-{i}"
                st, rr, tr = _deliver(R, name, post, part, tag)
                tr = tr + ([FINAL_OK] if st in ACCEPTED else [])
                for r in rr:
                    r.update(part=f"{i}/{len(parts)}", trail=tr)
                recs += rr
                got.append(st)
            states[name] = FINAL_OK if all(x in ACCEPTED for x in got) else "RETRY_FAILED" if "RETRY_FAILED" in got else "SEND_FAILED"
        final = FINAL_OK if FINAL_OK in states.values() else "RETRY_FAILED" if "RETRY_FAILED" in states.values() else "SEND_FAILED"
    status = delivery_status(recs)
    for r in recs:
        r.update(meta)
        r["final_state"], r["channel_final"] = final, states.get(r["channel"], final)
        r["status"] = status
        r["rid"] = f"{r['tag']}:{r['channel']}:{r['attempt']}:{r.get('t_start') or r['t']}:{R['t_run']}"
    _record(R, recs)
    fails = [r for r in recs if not r["ok"]]
    http_n = max([sum(1 for r in recs if r["channel"] == c and r.get("request")) for c in states] or [0])   # requests made
    why = _whys(fails)
    ctx["outcome"] = {"notif_key": key, "final_state": final, "status": status, "attempts": http_n, "why": why, "no_channel": not chans,
                      "t": R["t_run"], "parts": parts_n, "channels": dict(states),
                      "accepted_texts": [r["text"] for r in recs if r["ok"]]}   # this run's or an earlier run's acceptance
    ns = R["state"]
    shown = any(r["ok"] and r["attempt"] >= 1 and str(r.get("part", "")).startswith("1/") for r in recs)
    if final == FINAL_OK:
        gone = set(wids) if shown else set()               # a warning counts as shown only if part 1 went out THIS run
        ns["pending_warnings"] = [w for w in ns["pending_warnings"] if w["id"] not in gone and w.get("notif_key") != key]
        for c, st in states.items():
            if st != FINAL_OK:
                _actions_warning(f"{stream} on {c}: {st} ({_whys(fails, c)}{_hint(fails, c)}); accepted on "
                                 f"{', '.join(x for x, y in states.items() if y == FINAL_OK)}")
    elif chans:                                            # no channel at all: Actions warning only (no phone to tell)
        partly = any(r["ok"] for r in recs)
        ns["pending_warnings"] = (ns["pending_warnings"] + [{
            "id": f"{key}:{R['t_run']}", "t": R["t_run"], "stream": stream,
            "desc": (ctx.get("desc") or stream) + (" (only partly accepted by the server)" if partly else ""),
            "attempts": ctx["outcome"]["attempts"], "why": why, "notif_key": key, "parts": parts_n,
            "open_plan": bool(ctx.get("open_plan_ids")), "events": events}])[-PENDING_MAX:]
        _actions_warning(f"{stream} {' '.join(events)[:200]}: {final} ({why}{_hint(fails, None)})")
    return [c for c, st in states.items() if st == FINAL_OK]


def delivery_status(recs: list[dict]) -> dict:
    """Decision B: the five statuses of one message from its attempt records (this run's, or old records read back).
    SENT_TO_NTFY: YES when ntfy's server accepted every part (this run, or an earlier run: not sent again), PARTLY when
    it accepted some, NO when it accepted none, NOT_CONFIGURED when no ntfy attempt exists. PHONE_DELIVERY and
    PHONE_DISPLAY: always NOT_VERIFIABLE (no channel reports them). SEND_FAILED: YES when any attempt on any
    channel failed. RETRY_ATTEMPTED: YES when a second request was sent (a cache check that found attempt 1 had
    arrived sends nothing, so it is NO)."""
    parts: dict = {}
    for r in recs:
        if r.get("channel") == "ntfy":
            parts.setdefault(str(r.get("part") or "1/1"), []).append(bool(r.get("ok")))
    got = [any(v) for v in parts.values()]
    sent = "NOT_CONFIGURED" if not got else "YES" if all(got) else "PARTLY" if any(got) else "NO"
    failed = "YES" if any(not r.get("ok") for r in recs) else "NO"
    retried = "YES" if any(r.get("attempt") == 2 and r.get("request") for r in recs) else "NO"
    return dict(zip(STATUS_NAMES, (sent, NOT_VERIFIABLE, NOT_VERIFIABLE, failed, retried), strict=True))


def _whys(fails: list[dict], channel=None) -> str:
    out = []
    for r in fails:
        if (channel is None or r["channel"] == channel) and _why(r) not in out:
            out.append(_why(r))
    return ", then ".join(out) or "-"


def _hint(fails: list[dict], channel=None) -> str:
    codes = {r.get("http") for r in fails if channel is None or r["channel"] == channel}
    return "; credentials or topic rejected" if codes & {401, 403, 404} else ""


def _say(stream: str, lines: list[str], events: list[str] | None = None, desc: str | None = None,
         plan_ids: list | None = None, open_plan_ids: list | None = None, out: dict | None = None) -> list[str]:
    """send(lines) with the events the message carries (P-0). The module-level context is cleared after the call even
    when send() is replaced (tests) or fails; `out` receives the delivery outcome (absent when send() was replaced)."""
    global _EVENTS
    ctx = {"stream": stream, "events": list(events or []), "desc": desc, "plan_ids": list(plan_ids or []),
           "open_plan_ids": list(open_plan_ids or [])}
    _EVENTS = ctx
    try:
        return send(lines)
    finally:
        _EVENTS = None
        if out is not None and ctx.get("outcome"):
            out.update(ctx["outcome"])


# ---------------- the fast topic's fallback (operator 2026-12-13: "I want all the quality alerts to be received there") ----------------
# The fast lane (fastlane/) sends sweeps and C1 ENTRY READY to its own topic seconds after the close, from Cloudflare.
# ntfy refused 10 of its 38 sweeps of 4-11 Dec 2026 (HTTP 429 on all 5 attempts; this run's GitHub sends: 16 of 1,000).
# For each such alert this run also sends, the lane is asked (POST <lane>/handoff, the export token): LANE_ACCEPTED = its own
# send was accepted, nothing more; HANDED_OFF = the lane will never send it, and this run sends it to the fast topic,
# marked "Sent by the website". When the lane cannot be asked, the alert is sent too, marked as a possible repeat (fail
# open, as _poll_tags: a lost alert costs more than a marked duplicate). Same retry, records and earlier-run check as
# every other message (_deliver), on its own channel name. Alert content and conditions are unchanged.
FAST_CHANNEL, FAST_STREAM = "ntfy-fast", "fast-fallback"
FAST_HANDOFF_TRIES, FAST_HANDOFF_PAUSE_SEC = 6, 5      # 409 = a lane tick is running: ask again, for up to ~25 s


def fast_cfg() -> dict | None:
    """The fallback's configuration; None (off) when a value is missing or the fast topic is the production topic."""
    topic = os.environ.get("FAST_NTFY_TOPIC", "").strip()
    url = os.environ.get("FAST_LANE_URL", "").strip()
    tok = os.environ.get("FAST_EXPORT_TOKEN", "").strip()
    if requests is None or not (topic and url and tok) or topic == os.environ.get("NTFY_TOPIC", "").strip():
        return None
    return {"topic": topic, "url": url.rstrip("/"), "token": tok}


def fast_handoff(cfg: dict, items: list[dict]) -> dict:
    """POST <lane>/handoff -> {"results": {key: {state, lane, attempts}}}, or {"error": why} when it cannot answer."""
    for i in range(FAST_HANDOFF_TRIES):
        try:
            r = requests.post(f"{cfg['url']}/handoff", json={"items": items}, timeout=SEND_TIMEOUT,
                              headers={"Authorization": f"Bearer {cfg['token']}"})
        except Exception as e:  # noqa: BLE001  (an unreachable lane never stops an alert)
            return {"error": type(e).__name__}
        code = getattr(r, "status_code", None)
        if code == 409:
            if i < FAST_HANDOFF_TRIES - 1:
                _sleep(FAST_HANDOFF_PAUSE_SEC)
            continue
        if code != 200:
            return {"error": f"HTTP {code}"}
        try:
            res = (r.json() or {}).get("results")
        except ValueError:
            return {"error": "unreadable answer"}
        return {"results": res if isinstance(res, dict) else {}}
    return {"error": f"the lane stayed busy for {FAST_HANDOFF_TRIES} tries"}


def fast_note(res: dict, err: str | None) -> str:
    """The first line of a fallback message: why the website sends it."""
    if err:
        return f"Sent by the website: the fast lane could not be asked ({err}); if its alert already arrived, this is a repeat."
    n = int(res.get("attempts") or 0)
    if res.get("lane") in ("SEND_FAILED", "RETRY_PENDING", "SEND_FAILED_STALE"):
        return f"Sent by the website: ntfy refused the fast lane's {n} attempt{'' if n == 1 else 's'}."
    return "Sent by the website: the fast lane did not send this alert."


def _send_fast(R: dict, cfg: dict, it: dict, lines: list[str]) -> str:
    topic, title = cfg["topic"], it["title"].encode("ascii", "replace").decode()[:120]
    post = lambda text, tag: requests.post(f"https://ntfy.sh/{topic}", data=text.encode(), timeout=SEND_TIMEOUT,  # noqa: E731
                                           headers={"Title": title, "Priority": "high", "Tags": tag})
    events = [f"FAST:{it['event']}"]
    key = notif_key(events)
    st, recs, trail = _deliver(R, FAST_CHANNEL, post, lines, f"xf-{key}")
    final = FINAL_OK if st in ACCEPTED else "RETRY_FAILED" if st == "RETRY_FAILED" else "SEND_FAILED"
    meta = {"t": int(time.time()), "t_run": R["t_run"], "sha16": _sha("\n".join(lines)), "lines": len(lines), "first": lines[0][:80],
            "notif_key": key, "event_keys": events, "plan_ids": [], "stream": FAST_STREAM, "warnings_carried": 0,
            "retry_on": retry_on()}
    status = delivery_status([{**r, "channel": "ntfy"} for r in recs])     # the five statuses, for this topic
    for r in recs:
        r.update(meta)
        r.update(part="1/1", trail=trail + ([FINAL_OK] if st in ACCEPTED else []), final_state=final, channel_final=final,
                 status=status)
        r["rid"] = f"{r['tag']}:{r['channel']}:{r['attempt']}:{r.get('t_start') or r['t']}:{R['t_run']}"
    _record(R, recs)
    if final != FINAL_OK:
        _actions_warning(f"{FAST_STREAM} {it['event']}: {final} ({_whys([r for r in recs if not r['ok']])})")
    return "SENT" if final == FINAL_OK else final


def fast_fallback(items: list[dict]) -> dict:
    """items: [{key, kind ('SWEEP' | 'READY'), t_bar_close, event, title, lines}], alerts this run sends that the fast
    lane also sends. Returns {key: 'LANE' (ntfy accepted the lane's own send) | 'SENT' | 'RETRY_FAILED' | 'SEND_FAILED'}; {} when off."""
    cfg = fast_cfg()
    if not cfg or not items:
        return {}
    R = _ctx()
    ans = fast_handoff(cfg, [{"key": it["key"], "kind": it["kind"], "t_bar_close": it.get("t_bar_close")} for it in items])
    err, res = ans.get("error"), ans.get("results") or {}
    if err == "HTTP 404":                                  # a lane without /handoff (before its redeploy): ntfy may
        _actions_warning(f"{FAST_STREAM}: the fast lane has no /handoff yet; nothing sent")   # have its send: never a duplicate
        return {it["key"]: "LANE_NO_HANDOFF" for it in items}
    out = {}
    for it in items:
        r = res.get(it["key"]) or {}
        if not err and r.get("state") == "LANE_ACCEPTED":
            out[it["key"]] = "LANE"
            continue
        why = err or (None if r.get("state") == "HANDED_OFF" else "no answer for this alert")
        out[it["key"]] = _send_fast(R, cfg, it, [fast_note(r, why), *it["lines"]])
    return out


# ---------------- P-0: plans whose opening alert was not delivered ----------------
UNDELIVERED_PREFIX = "UNDELIVERED PLAN #{pid} (its alert never reached you; if you did not enter it, there is nothing to manage): "


def undelivered_block(u: dict, off: float, t_now: int) -> list[str]:
    """The two lines that precede every later message of a plan whose opening alert failed on every channel. The
    levels are the plan record's own (copied when it opened), never recomputed from the current configuration."""
    n = u["attempts"]
    fail = "failed twice" if n == 2 else "failed" if n <= 1 else f"failed {n} times"
    l1 = (f"ORIGINAL ALERT NOT DELIVERED — plan #{u['id']}: {u['tf']} {u['side']}, bar closed {_hm(u['t_dec'], t_now)}; "
          f"the {_hm(u['first_attempt_t'], t_now)} alert {fail} ({u['why']})")
    if u.get("tp2") is not None:
        l2 = (f"PLAN #{u['id']} LEVELS: entry {_fmt(u['entry'], off)} | SL {_fmt(u['sl'], off)} (-${u['sl_usd']:,.0f}) | "
              f"TP1 {_fmt(u['tp'], off)} (+${u['tp_usd'] / 2:,.0f} on half, then SL to entry) | "
              f"TP2 {_fmt(u['tp2'], off)} (+${(u.get('tp2_usd') or 0) / 2:,.0f})")
    else:
        l2 = (f"PLAN #{u['id']} LEVELS: entry {_fmt(u['entry'], off)} | SL {_fmt(u['sl'], off)} (-${u['sl_usd']:,.0f}) | "
              f"TP {_fmt(u['tp'], off)} (+${u['tp_usd']:,.0f})")
    return [l1, l2]


def _say_tf(tf: str, phone_lines: list[str], upd_refs: list, msg_refs: list, n_upd: int, opened: dict, repeats: dict,
            plans: list[dict], off: float, last_t: int) -> list[str]:
    """The timeframe's phone message (plan follow-ups + its signals) with its events. A plan whose opening alert was
    not delivered gets the undelivered block before its first line here and the UNDELIVERED PLAN prefix on its REPEAT /
    follow-up lines; a new plan's opening that fails on every channel is registered. Lines are otherwise unchanged."""
    R = _ctx()
    if phone_lines:
        _reconcile(R)                                      # before any block is written: it may show one is not needed
    ref: dict[int, list] = {}
    for i, pid, ek in upd_refs:
        ref.setdefault(i, []).append(("FOLLOW", pid, ek))
    for i, kind, m in msg_refs:
        side = "BUY" if m["dir"] == 1 else "SELL"
        rp = repeats.get(m["t"])
        if kind == "STALE":
            ref.setdefault(i + n_upd, []).append(("STALE", (rp or {}).get("id") if rp else opened.get(m["t"]),
                                                  event_key("STALE", tf, m["t"], side)))
        elif rp is not None:
            ref.setdefault(i + n_upd, []).append(("REPEAT" if kind == "REPEAT" else "REPEAT_BODY", rp.get("id"),
                                                  event_key("REPEAT", tf, m["t"], side)))
        elif m["t"] in opened:
            ref.setdefault(i + n_upd, []).append(("OPEN" if kind == "HEAD" else "OPEN_BODY", opened[m["t"]],
                                                  event_key("OPEN", tf, m["t"], side)))
        else:
            ref.setdefault(i + n_upd, []).append(("SIGNAL", None, event_key("SIGNAL", tf, m["t"], side)))
    allowed, j, pairs = phone_only(phone_lines), 0, []     # phone_only stays the one rule; refs follow the lines it keeps
    for i, ln in enumerate(phone_lines):
        if j < len(allowed) and allowed[j] == ln:
            pairs.append((ln, ref.get(i, [])))
            j += 1
    if not pairs:
        return _say(tf, [])
    events = {ek for _, rs in pairs for _, _, ek in rs}
    loose = [ln for ln, rs in pairs if not rs]             # DECISION / structure / liquidity lines (not in sixty mode)
    if loose:                                          # no event of their own: a key unique to this run (no cross-run
        events.add(f"CONTENT:LINES:{tf}:{R['t_run']}:{_sha(chr(10).join(loose), 10)}")   # de-duplication, as before)
    und = R["state"]["open"]
    out, blocked = [], []
    for ln, rs in pairs:
        for kind, pid, _ in rs:                            # a later message of that plan (never its own opening)
            if kind not in ("OPEN", "OPEN_BODY", "SIGNAL") and pid is not None and str(pid) in und and pid not in blocked:
                out += undelivered_block(und[str(pid)], off, R["t_run"])
                blocked.append(pid)
        hit = next((pid for kind, pid, _ in rs if kind in ("REPEAT", "FOLLOW") and pid is not None and str(pid) in und), None)
        out.append(UNDELIVERED_PREFIX.format(pid=hit) + ln if hit is not None else ln)
    opens = [(pid, ek) for _, rs in pairs for kind, pid, ek in rs if kind == "OPEN"]
    pids = sorted({pid for _, rs in pairs for _, pid, _ in rs if pid is not None})
    desc = " + ".join(_event_desc(ek, pid) for ek, pid in sorted({ek: pid for _, rs in pairs for _, pid, ek in rs}.items())[:3]) \
        or f"{tf} alert"
    oc: dict = {}
    sent = _say(tf, trade_msg(out), sorted(events), desc, pids, [p for p, _ in opens], out=oc)   # #101: disclaimer first
    if oc.get("final_state") in ("SEND_FAILED", "RETRY_FAILED") and not oc.get("no_channel"):
        by_id = {p.get("id"): p for p in plans}
        heads = {pid: ln for ln, rs in pairs for kind, pid, _ in rs if kind == "OPEN"}   # never decorated: sent as is
        for pid, ek in opens:                              # the plan opened, its alert did not reach any server
            pl = by_id.get(pid)
            if pl is None or any(heads.get(pid, "\0") in t for t in oc.get("accepted_texts") or []):
                continue                                   # (a split message whose opening part did arrive counts)
            und[str(pid)] = {"id": pid, "open_key": ek, "notif_key": oc["notif_key"], "parts": oc.get("parts", 1), "tf": tf,
                             "bar": pl["t"], "t_dec": pl.get("t_dec", int(pl["t"]) + TF_SEC.get(tf, 0)),
                             "side": "BUY" if pl["dir"] == 1 else "SELL", "entry": pl["entry"], "sl": pl["sl"], "tp": pl["tp"],
                             "tp2": pl.get("tp2"), "sl_usd": pl.get("sl_usd"), "tp_usd": pl.get("tp_usd"), "tp2_usd": pl.get("tp2_usd"),
                             "first_attempt_t": oc["t"], "first_attempt_utc": datetime.fromtimestamp(oc["t"], timezone.utc).isoformat(),
                             "final_state": oc["final_state"], "attempts": oc["attempts"], "why": oc["why"],
                             "levels_accepted_utc": None, "closed_t": None}
    elif oc.get("final_state") == FINAL_OK:
        for pid, _ in opens:                               # an opening sent again (a crash before the state was saved)
            und.pop(str(pid), None)
        for pid in blocked:                                # its levels reached a server at last (the block stays: D3)
            u = und.get(str(pid))                          # "redelivered_utc": the same field before decision B
            if u is not None and not (u.get("levels_accepted_utc") or u.get("redelivered_utc")):
                u["levels_accepted_utc"] = datetime.fromtimestamp(R["t_run"], timezone.utc).isoformat()
    return sent


def _event_desc(ek: str, pid) -> str:
    kind, tf, _, side = (ek.split(":") + ["", "", "", ""])[:4]
    if kind == "OPEN":
        return f"{tf} {side} plan #{pid}"
    if kind == "REPEAT":
        return f"{tf} {side} REPEAT of plan #{pid}"
    if kind in ("TP1", "TP2", "BE", "TP", "SL", "BOTH", "EXPIRED"):
        return f"plan #{pid} {kind}"
    if kind == "STALE":
        return f"{tf} not-actionable notice"
    if kind == "SIGNAL":
        return f"{tf} {side} signal"
    return f"{tf} alert lines"


def _close_undelivered(open_plans: list[dict], t_now: int) -> None:
    """An undelivered plan's entry lives until its plan closes (the block is in every message until then), then three
    more days (the record of what happened); plans themselves are untouched."""
    und = (_ctx()["state"]).get("open") or {}
    ids = {str(p.get("id")) for p in open_plans}
    for pid, u in list(und.items()):
        if pid in ids:
            continue
        if not u.get("closed_t"):
            u["closed_t"] = int(t_now)
        elif t_now - u["closed_t"] > UNDELIVERED_KEEP_SEC:
            del und[pid]


def load_notify(store_dir: str | None) -> dict:
    path = os.path.join(store_dir, NOTIFY_STATE) if store_dir else None
    if path and os.path.exists(path):
        try:
            with open(path) as f:
                st = json.load(f)
            if isinstance(st, dict):
                return {"open": dict(st.get("open") or {}), "pending_warnings": list(st.get("pending_warnings") or [])}
        except (OSError, ValueError):
            _actions_warning("alerts_notify.json unreadable: undelivered-plan entries and pending warnings were lost")
    return {"open": {}, "pending_warnings": []}


def save_notify(store_dir: str | None, st: dict) -> None:
    """Written only when there is something to keep (or a file to update): a run with no failure adds no file."""
    path = os.path.join(store_dir, NOTIFY_STATE) if store_dir else None
    if not path or (not st["open"] and not st["pending_warnings"] and not os.path.exists(path)):
        return
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(json_safe(st), f, indent=0, sort_keys=True)
    os.replace(tmp, path)


def save_deliveries(store_dir: str | None) -> list[dict]:
    """Append this run's send attempts to <store>/alerts_delivery.json (bounded) and clear the buffer."""
    got = list(_DELIVERIES)
    _DELIVERIES.clear()
    if not store_dir or not got:
        return got
    path = os.path.join(store_dir, DELIVERY)
    old = []
    if os.path.exists(path):
        try:
            with open(path) as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = []
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump((old + got)[-DELIVERY_MAX:], f, indent=0)
    os.replace(tmp, path)
    return got


def merge_ledger(src: str, dst: str) -> int:
    """The store's notification records merged into the forward ledger's (the workflow's ledger step): a union by
    record id, appended in order, so a store that went back (a lost save) never removes a record the ledger holds.
    Returns the number of records added."""
    os.makedirs(dst, exist_ok=True)
    added = 0
    for nm in sorted(os.listdir(src)):
        if not nm.endswith(".jsonl"):
            continue
        dp = os.path.join(dst, nm)
        have = set()
        if os.path.exists(dp):
            with open(dp) as f:
                for ln in f:
                    if ln.strip():
                        have.add(_rid(ln.rstrip("\n")))
        new = []
        with open(os.path.join(src, nm)) as f:
            for ln in f:
                ln = ln.rstrip("\n")
                if ln.strip() and _rid(ln) not in have:
                    have.add(_rid(ln))
                    new.append(ln)
        if new:
            with open(dp, "a") as f:
                f.write("".join(x + "\n" for x in new))
            added += len(new)
    return added


def _rid(line: str) -> str:
    try:
        r = json.loads(line)
        return str(r.get("rid") or line) if isinstance(r, dict) else line
    except ValueError:
        return line


GATE_NAMES = {"Trend": "trend", "HTF": "higher-timeframe gate", "Sess": "session", "Trig": "no trigger", "Recent": "old bar",
              "News": "news", "DD": "drawdown", "all passed": "all gates passed (vetoed or already in a trade)",
              "Range": "range market, no directional edge",      # the engine's own log for that bar: "RANGE n/130 [no dir. edge]"
              "?": "reason unclear"}   # '?': the engine's log for that bar could not be split into BUY / SELL reasons


def h_records(store_dir: str | None, tf: str) -> dict:
    """Each H-setup's forward record on this timeframe (store/holdout/<tf>_<arm>.json): trades, winners, net points."""
    out = {}
    for arm in ("h2", "h3", "h4", "h5", "h6"):
        path = os.path.join(store_dir, "holdout", f"{tf}_{arm}.json") if store_dir else None
        if not path or not os.path.exists(path):
            continue
        try:
            with open(path) as f:
                tr = json.load(f)
        except (OSError, ValueError):
            continue
        pts = [float(x.get("pts") or 0.0) for x in tr if isinstance(x, dict)]
        out[arm] = {"n": len(pts), "won": sum(1 for x in pts if x > 0), "pts": round(sum(pts), 1)}
    return out


def gate_tally(state: dict, payload: dict, tf: str) -> None:
    """Count, once per closed bar, the first entry gate that blocked each side (the dashboard's gate_sides, rebuilt
    from the engine's own log), per trading day and timeframe; kept for six days."""
    lb = (payload.get("meta") or {}).get("last_bar_open")
    if not lb:
        return
    seen = state.setdefault("gates_seen", {})
    if seen.get(tf) == lb:
        return
    seen[tf] = lb
    t = int(datetime.fromisoformat(lb).timestamp())
    dash = payload.get("dashboard") or {}
    gs, ranging = dash.get("gate_sides"), str(dash.get("decision_log") or "").startswith("RANGE ")
    g = state.setdefault("gates", {}).setdefault(trading_day(t), {}).setdefault(tf, {"bars": 0, "signals": 0, "long": {}, "short": {}})
    g["bars"] += 1
    for side in ("long", "short"):
        f = (gs or {}).get(side)
        key = ("Range" if ranging else "?") if not gs else (f[0] if f else "all passed")
        g[side][key] = g[side].get(key, 0) + 1
    keep = trading_day(t - 6 * 86400)
    state["gates"] = {d: v for d, v in state["gates"].items() if d >= keep}


def engine_line(state: dict, day: str, tfs: list[str], last: dict | None) -> str | None:
    """The day's engine status for the daily report: signals per timeframe and what blocked each side most often."""
    g = (state.get("gates") or {}).get(day) or {}
    parts = []
    for tf in tfs:
        x = g.get(tf)
        if not x or not x["bars"]:
            continue

        def top(side, x=x):
            items = sorted(x[side].items(), key=lambda kv: -kv[1])[:2]
            return ", ".join(f"{GATE_NAMES.get(k, k)} {100 * v / x['bars']:.0f}%" for k, v in items)
        parts.append(f"{tf} {x['signals']} signal{'' if x['signals'] == 1 else 's'} in {x['bars']} bars "
                     f"(BUY blocked by {top('long')}; SELL by {top('short')})")
    if not parts:
        return None
    ls = (f"last signal {last['tf']} {'BUY' if last['dir'] == 1 else 'SELL'} "
          f"{datetime.fromtimestamp(int(last['t_dec']), timezone.utc):%a %d %b %H:%M} UTC" if last else "no signal recorded yet")
    return (f"XAUUSD ENGINE {date.fromisoformat(day):%a %d %b}: " + " | ".join(parts) + f" | {ls} | "
            "no signal = no trade by the engine's rules (by design, not a fault)")


def run(store_dir: str | None, payloads: dict, tfs: list[str], sent_t: int | None = None) -> dict:
    """sent_t: the send time (tests); None = the clock when the alerts go out. The delivery context (P-0: undelivered
    plans, pending warnings, this run's caches) lives for the run and is saved even if the run fails half-way."""
    global _RUN
    t_send = int(sent_t if sent_t is not None else datetime.now(timezone.utc).timestamp())
    _RUN = _new_ctx(store_dir, t_send, load_notify(store_dir))
    try:
        return _run(store_dir, payloads, tfs, t_send)
    finally:
        try:
            save_notify(store_dir, _RUN["state"])
        finally:
            _RUN = None


# ---------------- Workstream 4: key zones (monitoring only) ----------------
def zones_mode() -> str:
    """ALERT_ZONES: unset / 'phone' = zone watch messages to the phone (at most keyzones.WATCH_DAY_CAP a day); 'site' =
    the website only; '0' / 'off' = no zone watch (the website still shows the zones)."""
    v = (os.environ.get("ALERT_ZONES") or "").strip().lower()
    return "off" if v in ("0", "off", "no", "false") else ("site" if v == "site" else "phone")


def zones_run(state: dict, payloads: dict, t_send: int, off: float) -> tuple[dict, list[str], list[str]]:
    """The zones for the website, and this run's zone-watch message (fresh bars only, capped per day). Returns (report
    block, phone lines, event ids)."""
    pn = price_now(payloads, "15m")
    price = ({"px": pn["px"], "t": pn["t"], "source": "Twelve Data mid, " + ("live 5m bar" if pn["live"] else "last closed bar")
              + "; not an executable bid / ask"} if pn else None)
    zb = keyzones.build(payloads, t_send, price)
    if not zb.get("ok"):
        return zb, [], []
    mode = zones_mode()
    st = state.setdefault("zone_watch", {})
    evs = keyzones.watch(st, zb, keyzones.bars(payloads.get("15m")), t_send) if mode != "off" else []
    fresh = [e for e in evs if e["fresh"]]
    lines, ids = [], []
    if fresh and mode == "phone" and not zb["stale"]:
        if st.get("n", 0) < keyzones.WATCH_DAY_CAP:
            lines = keyzones.watch_lines(fresh, zb, lambda x: _fmt(x, off), clocks)
            ids = [f"ZONE:{e['zone']['id']}:{e['kind']}:{e['bar_t']}" for e in fresh[:2]]
            st["n"] = st.get("n", 0) + 1
        else:
            st["capped"] = st.get("capped", 0) + 1
    zb["watch"] = {"mode": mode, "cap": keyzones.WATCH_DAY_CAP, "today": st.get("n", 0), "day": st.get("day"),
                   "log": st.get("log", [])[::-1][:10]}
    zb["mt5_offset"] = off
    return zb, lines, ids


# ---------------- Workstream 7: M15 / M30 breakout monitoring ----------------
def short_clock(t: int) -> str:
    """'05:00 MT5 / 08:00 PKT' for the short breakout messages."""
    loc = local_clock(t)
    return f"{mt5_clock(t):%H:%M} MT5 / {loc:%H:%M} {loc.tzname()}"


def breakouts_run(state: dict, payloads: dict, t_send: int, off: float, pl: dict | None) -> tuple[dict, list[dict]]:
    """ALERT_BREAKOUTS (unset = phone, site = website only, 0 = off). Returns the website block and the phone messages
    sent in this run; each stage's phone result is recorded on its event (SENT, SEND_FAILED, SITE, LATE)."""
    m = breakouts.mode()
    if m == "off":
        return {"id": breakouts.ID, "on": False}, []
    due = breakouts.scan(state, payloads, t_send, pl["budget"] if pl else 650.0)
    evs = state["brk"]["events"]
    if m == "site":
        for d in due:
            evs[d["id"]]["phone"][d["stage"]] = "SITE"
        return {**breakouts.snapshot(state, t_send), "ok": True}, []
    msgs = [breakouts.message(d["ev"], d["tf"], d["stage"], d["bar"], lambda x: _fmt(x, off), short_clock) for d in due]
    keys = [f"{d['id']}:{d['stage']}" for d in due]
    sent = []
    groups = breakouts.bundle(msgs)
    for gi, lines in enumerate(groups):
        part = list(range(len(due))) if len(groups) < len(msgs) else [gi]
        ok = _say("breakouts", lines, [keys[k] for k in part],
                  desc="breakout" if len(part) == 1 else f"{len(part)} breakout updates")
        for k in part:
            evs[due[k]["id"]]["phone"][due[k]["stage"]] = "SENT" if ok else "SEND_FAILED"
        sent.append({"lines": lines, "sent": ok, "events": [keys[k] for k in part]})
    return {**breakouts.snapshot(state, t_send), "ok": True}, sent


def sweeps_run(state: dict, payloads: dict, t_send: int, off: float, store_dir: str | None = None) -> tuple[dict, list[dict]]:
    """ALERT_SWEEPS (W7 amendment A3; unset = phone, site = website only, 0 = off): every 15m sweep, then MOVE +$10 /
    +$15 / +$20 or FAILED. Returns the website block and the phone messages sent; each stage's phone result is recorded
    on its sweep (SENT, SEND_FAILED, SITE, LATE)."""
    m = sweeps.mode()
    if m == "off":
        return {"id": sweeps.ID, "on": False}, []
    due = sweeps.scan(state, payloads, t_send, sweeps.macro_from_store(store_dir))
    recs = state["brk"]["sw"] if due else {}
    try:   # the fast lane's next-bar levels (fastlane/sweep.js); a failure here never stops the sweep alerts
        wt = sweeps.watch(payloads, t_send, off, short_clock)
    except Exception as e:  # noqa: BLE001
        wt = {"error": type(e).__name__}
    if m == "site":
        for d in due:
            recs[d["id"]]["phone"][d["stage"]] = "SITE"
        return {**sweeps.snapshot(state, t_send), "watch": wt, "ok": True}, []
    msgs = [sweeps.message(d["ev"], d["stage"], d["t_close"], lambda x: _fmt(x, off), short_clock) for d in due]
    keys = [f"{d['id']}:{d['stage']}" for d in due]
    sent = []
    groups = breakouts.bundle(msgs)
    for gi, lines in enumerate(groups):
        part = list(range(len(due))) if len(groups) < len(msgs) else [gi]
        ok = _say("sweeps", lines, [keys[k] for k in part], desc="sweep" if len(part) == 1 else f"{len(part)} sweep updates")
        for k in part:
            recs[due[k]["id"]]["phone"][due[k]["stage"]] = "SENT" if ok else "SEND_FAILED"
        sent.append({"lines": lines, "sent": ok, "events": [keys[k] for k in part]})
    fast = [{"key": d["id"], "kind": "SWEEP", "t_bar_close": d["t_close"], "event": d["id"], "lines": msgs[k],
             "title": f"FAST GOLD SWEEP (sent by the website): {'BUY' if d['ev']['dir'] == 1 else 'SELL'} side, "
                      f"wick {_fmt(d['ev']['wick'], off)}"}
            for k, d in enumerate(due) if d["stage"] == "SWEEP" and not recs[d["id"]].get("fast")]
    try:   # the fast topic's copy when the fast lane could not deliver it; a failure here never stops the sweep alerts
        for key, v in fast_fallback(fast).items():
            recs[key]["fast"] = v
    except Exception as e:  # noqa: BLE001
        _actions_warning(f"{FAST_STREAM}: {type(e).__name__}")
    return {**sweeps.snapshot(state, t_send), "watch": wt, "ok": True}, sent


def _run(store_dir: str | None, payloads: dict, tfs: list[str], sent_t: int | None = None) -> dict:
    path = os.path.join(store_dir, STATE) if store_dir else None
    state = {}
    if path and os.path.exists(path):
        with open(path) as f:
            state = json.load(f)
    report = {}
    off = float(os.environ.get("MT5_PRICE_OFFSET", "0") or 0)
    pl_cfg = plan_cfg()
    plans = state.get("plans", []) if pl_cfg else []
    log, tally = state.get("plan_log", []), dict(state.get("plan_tally", {}))
    vpath = os.path.join(store_dir, VALIDATION) if store_dir else None
    vlog: list = []
    seen, liq_log, alerted = dict(state.get("liq_seen", {})), list(state.get("liq_log", [])), False
    t_send = int(sent_t if sent_t is not None else datetime.now(timezone.utc).timestamp())
    if vpath and os.path.exists(vpath):
        with open(vpath) as f:
            vlog = json.load(f)
    eng_snap = eng_snapshot(store_dir, ENG_E_ID)           # IA-01: the RECORD line's live part (last saved B15e record)
    eng_old = eng_snapshot(store_dir, ENG_D_ID)            # B15d, ended at Amendment I: shown apart, never pooled
    for tf in tfs:
        p = payloads.get(tf)
        if not p or p["meta"]["synthetic"]:
            continue
        last_t = p["chart"]["t"][-1]
        since = state.get(tf)
        if since is None:
            state[tf] = last_t   # first run: remember the position, do not replay history
            continue
        alerted = True
        gate_tally(state, p, tf)
        pn = price_now(payloads, tf)
        now = {"t": t_send, **({"px": pn["px"], "t_px": pn["t"], "live": pn["live"]} if pn else {})}
        ev = liquidity_events(p, since, seen) if liq_on() else []   # liquidity grabs / breaks on this timeframe's new bars
        liq_log += ev
        upd, repeats, upd_refs, opened = [], {}, [], {}      # refs / opened: which plan each phone line belongs to (P-0)
        p5g = payloads.get("5m")
        p5g = p5g if p5g is not None and (p5g.get("meta") or {}).get("price_source") == p["meta"].get("price_source") else None
        fresh = {}                                         # stale-signal protection: each new signal, before it is shown
        for m in p["markers"]:                             # priced or not: an unpriced one is never DELAYED
            if m["type"] == "SIGNAL" and m["t"] > since:
                px_m = m.get("px")
                slp = (pl_cfg["sl_px"] if pl_cfg else abs(px_m - m["sl"]) if px_m is not None and m.get("sl") is not None
                       else ENG_PX)
                tpp = (pl_cfg["tp_px"] if pl_cfg else abs(m["tp1"] - px_m) if px_m is not None and m.get("tp1") is not None
                       else ENG_PX)
                fresh[m["t"]] = freshness(int(m["t"]) + TF_SEC.get(tf, 0), m["dir"], px_m, slp, tpp, now, [p, p5g])
        if pl_cfg:                                         # the operator's plan: results of earlier signals, then new ones
            p5 = payloads.get("5m")
            same = p5 is not None and (p5.get("meta") or {}).get("price_source") == p["meta"].get("price_source")
            upd, plans, done = plan_updates(plans, tf, p["chart"], last_t, off, p5 if same else None,
                                            quiet=gate_quiet(state, "plan"), refs=upd_refs)
            for c in done:
                tally[c["result"]] = tally.get(c["result"], 0) + 1
            log = (log + done)[-PLAN_LOG:]
            vlog = (vlog + done)[-VALIDATION_MAX:]
            sigs = sorted((m for m in p["markers"] if m["type"] == "SIGNAL" and m["t"] > since and m.get("px") is not None),
                          key=lambda m: m["t"])
            for m in sigs:
                td_m = int(m["t"]) + TF_SEC.get(tf, 0)
                gday = state.setdefault("gates", {}).setdefault(trading_day(td_m), {}).setdefault(
                    tf, {"bars": 0, "signals": 0, "long": {}, "short": {}})
                gday["signals"] += 1
                state["last_signal"] = {"tf": tf, "dir": m["dir"], "t_dec": td_m, "px": m["px"]}
                rp = repeat_of(m, tf, plans)               # A1: one idea, one plan
                if rp is not None:
                    repeats[m["t"]] = rp
                    fz_rp = fresh.get(m["t"])
                    if fz_rp and fz_rp["state"] != "FRESH" and rp.get("id") in gate_quiet(state, "plan"):
                        fresh[m["t"]] = {**fz_rp, "state": "NOT ACTIONABLE",   # the idea it repeats was not actionable
                                         "why": f"repeat of plan #{rp.get('id')}, which was not actionable"}
                    state["plan_repeats"] = (state.get("plan_repeats", []) + [
                        {"tf": tf, "t": m["t"], "t_dec": int(m["t"]) + TF_SEC.get(tf, 0), "dir": m["dir"], "entry": m["px"],
                         "of_id": rp.get("id"), "of_tf": rp["tf"], "of_entry": rp["entry"], "t_alert": t_send}])[-PLAN_LOG:]
                    continue
                sl, tp = plan_levels(m["px"], m["dir"], pl_cfg)
                t_dec = int(m["t"]) + TF_SEC.get(tf, 0)
                tm = alert_timing(m, tf, now, pl_cfg) or {}
                state["plan_seq"] = int(state.get("plan_seq", 0)) + 1
                tp2 = round(m["px"] + m["dir"] * pl_cfg["tp2_px"], 2) if pl_cfg.get("tp2_px") else None
                plans.append({"id": state["plan_seq"], "tf": tf, "t": m["t"], "dir": m["dir"], "entry": m["px"], "sl": sl, "tp": tp,
                              "tp2": tp2, "tp2_usd": pl_cfg["tp2_usd"] if tp2 is not None else None,
                              "sl_usd": pl_cfg["sl_usd"], "tp_usd": pl_cfg["tp_usd"], "lot": pl_cfg["lot"], "t_dec": t_dec,
                              "session": session_of(t_dec), "dow": date.fromisoformat(trading_day(t_dec)).strftime("%a"),
                              "tq": m.get("tq"), "t_alert": tm.get("t_alert"), "px_alert": tm.get("px_now"),
                              "move_alert": tm.get("move"), "late": tm.get("late")})
                opened[m["t"]] = state["plan_seq"]
                if fresh.get(m["t"], {}).get("state", "FRESH") != "FRESH":
                    gate_note(state, f"plan:{state['plan_seq']}", fresh[m["t"]])
        c1_of = {}                                         # C1: bar time -> the setup that signal opened or joined
        if C1.on():                                        # C1: B15's plans still open at the signal close (unchanged record)
            upd = [C1.b15_line(x) for x in upd]           # but their follow-ups are the engine's record, not your entry
            if not sixty() or tf in PHONE_TFS_SIXTY:      # only signals the phone announces as a SETUP
                skip = set(repeats) | {t_ for t_, fz in fresh.items() if fz["state"] == "NOT ACTIONABLE"}
                C1.open_from(state, p, since, skip=skip)
                for m_ in p["markers"]:                    # so the alert names its setup (id, expiry, source), and a signal
                    if m_["type"] == "SIGNAL" and m_["t"] > since:                            # joining an open setup says so
                        s_ = C1.same_idea(state, m_, tf)
                        if s_ is not None:
                            c1_of[m_["t"]] = s_
        ctx = {"repeats": repeats, "breaks": _breaks_today(liq_log, trading_day(t_send)), "h_records": h_records(store_dir, tf),
               "fresh": fresh, "quiet": gate_quiet(state, "plan"), "eng": eng_snap,
               "eng_old": eng_old, "c1": c1_of}
        ll = liq_lines(ev, seen, off)                     # always marks the pools seen; sent unless quality mode
        msg_refs = []
        lines = upd + messages(p, since, now, ctx, refs=None if sixty() else msg_refs) + ([] if quality() else ll)
        if sixty():                                        # the phone: 15m signals and their plan follow-ups only
            phone_lines = upd + messages(p, since, now, ctx, signals_only=True, refs=msg_refs) if tf in PHONE_TFS_SIXTY else []
        else:
            phone_lines = lines
        report[tf] = {"lines": lines, "sent": _say_tf(tf, phone_lines, upd_refs, msg_refs, len(upd), opened, repeats, plans,
                                                      off, last_t)}
        if tf == "15m" and C1.on():                        # C1: confirmation, eligibility, the recalculated plan, results
            c1_lines = C1.advance_all(state, p, t_send, pl_cfg, off, now)
            if c1_lines:
                report["confirm_entry"] = {"lines": c1_lines, "sent": _say("confirm_entry", trade_msg(c1_lines),
                                                                         desc="confirmation alerts")}
                bk = C1.book(state)                        # entries confirmed in this run: the fast lane's READY
                ready = [x for x in bk["open"] + bk["log"] if (x.get("conf") or {}).get("t_alert") == int(t_send)]
                fast = [{"key": f"{x['id']}:{x['conf']['t'] - 900}", "kind": "READY", "t_bar_close": x["conf"]["t"],
                         "event": f"C1:{x['id']}:{x['conf']['t']}", "lines": trade_msg(c1_lines),
                         "title": f"FAST {'BUY' if x['dir'] == 1 else 'SELL'} XAUUSD #{x['id']} (sent by the website)"}
                        for x in ready]
                try:   # the fast topic's copy when the fast lane could not deliver it
                    report["confirm_entry"]["fast"] = fast_fallback(fast)
                except Exception as e:  # noqa: BLE001
                    _actions_warning(f"{FAST_STREAM}: {type(e).__name__}")
        if tf == "15m" and setups_on():                    # SETUP alerts: the operator's level rules (B16)
            p5s = payloads.get("5m")
            p5s = p5s if p5s is not None and (p5s.get("meta") or {}).get("price_source") == p["meta"].get("price_source") else None
            s_upd, s_open, s_done = setup_track(state.get("setups", []), p["chart"], p5s, t_send, off)
            s_log = (list(state.get("setup_log", [])) + s_done)[-500:]
            sseen = dict(state.get("setup_seen", {}))
            live = setup_record(None, s_log, t_send)["live"]
            stale_s = []
            for e in setup_scan(payloads, since, sseen):
                state["setup_seq"] = int(state.get("setup_seq", 0)) + 1
                sid, d, x = state["setup_seq"], e["dir"], e["close"]
                conf = bool(e.get("confirmed"))
                s_open.append({"id": sid, "tf": "15m", "t": e["t"], "t_dec": e["t"] + 900, "dir": d, "entry": x, "kind": e["kind"],
                               "levels": e["levels"], "zones": e["zones"], "sl": round(x - d * SETUP_SL_PX, 2),
                               "tp": round(x + d * SETUP_TP_PX, 2), "checks": e.get("checks"), "confirmed": conf,
                               "phone": (conf and not sixty()) or not quality(), "t_alert": t_send})
                fz = freshness(e["t"] + 900, d, x, SETUP_SL_PX, ENG_PX, now, [p, p5s])   # TP1 +$13 is the first target
                sl_ = setup_lines(e, sid, pl_cfg, now, off, live)
                if fz["state"] != "FRESH":
                    gate_note(state, f"setup:{sid}", fz)
                if fz["state"] == "NOT ACTIONABLE":
                    if s_open[-1]["phone"]:
                        stale_s.append(stale_item("BUY" if d == 1 else "SELL", f"15m SETUP #{sid}", e["t"] + 900, x, fz, off))
                    report.setdefault("setup_alerts", []).append({"lines": [RECORD_ONLY + x_ for x_ in sl_], "sent": []})
                    continue
                if fz["state"] == "DELAYED":
                    sl_ = sl_[:1] + [delayed_line(fz, off)] + sl_[1:]
                report.setdefault("setup_alerts", []).append({"lines": sl_, "sent": _say(
                    "setup", trade_msg(sl_), [f"SETUP:{sid}:15m:{int(e['t'])}:{'BUY' if d == 1 else 'SELL'}:{e['kind']}"], f"15m SETUP #{sid}")
                    if s_open[-1]["phone"] else []})
            if stale_s:
                ls_ = [stale_line("setup alert" + ("s" if len(stale_s) > 1 else ""), stale_s)]
                report["setup_stale"] = {"lines": ls_, "sent": _say("setup_stale", trade_msg(ls_), desc="setup not-actionable notice")}
            if s_upd:                                      # results only for setups that reached the phone
                shown = {c_["id"] for c_ in s_done if c_.get("phone", True)} - gate_quiet(state, "setup")
                s_upd = [x for x in s_upd if any(f" #{k} " in x for k in shown)]
                if s_upd:
                    report["setup_updates"] = {"lines": s_upd, "sent": _say("setup_updates", trade_msg(s_upd), desc="setup results")}
            state["setups"], state["setup_log"] = s_open[-60:], s_log
            keep_s = trading_day(t_send - 3 * 86400)
            state["setup_seen"] = {k: v for k, v in sseen.items() if v >= keep_s}
        if tf == "4h" and setups_on():                     # B18: the operator's 4h candle breakout with all four confirmations
            live = setup_record(None, state.get("setup_log", []), t_send)["live"]
            s_open = list(state.get("setups", []))
            stale_h = []
            p15h = payloads.get("15m")
            p5h = payloads.get("5m")
            p5h = p5h if p5h is not None and p15h is not None and (p5h.get("meta") or {}).get("price_source") == \
                (p15h.get("meta") or {}).get("price_source") else None
            for e in h4_scan(payloads, since):
                state["setup_seq"] = int(state.get("setup_seq", 0)) + 1
                sid, d, x = state["setup_seq"], e["dir"], e["close"]
                phone = (e["confirmed"] and not sixty()) or not quality()
                s_open.append({"id": sid, "tf": "15m", "t": e["t_close"] - 900, "t_dec": e["t_close"], "dir": d, "entry": x,
                               "kind": "4H BREAKOUT", "levels": e["beyond"], "zones": [], "sl": round(x - d * SETUP_SL_PX, 2),
                               "tp": round(x + d * SETUP_TP_PX, 2), "checks": e["checks"], "confirmed": e["confirmed"],
                               "phone": phone, "t_alert": t_send})
                fz = freshness(e["t_close"], d, x, SETUP_SL_PX, ENG_PX, now, [p, p15h, p5h])
                hl = h4_lines(e, sid, pl_cfg, now, off, live)
                if fz["state"] != "FRESH":
                    gate_note(state, f"setup:{sid}", fz)
                if fz["state"] == "NOT ACTIONABLE":
                    if phone:
                        stale_h.append(stale_item("BUY" if d == 1 else "SELL", f"4h CANDLE BREAKOUT #{sid}", e["t_close"], x, fz, off))
                    report.setdefault("h4_alerts", []).append({"lines": [RECORD_ONLY + x_ for x_ in hl], "sent": []})
                    continue
                if fz["state"] == "DELAYED":
                    hl = hl[:1] + [delayed_line(fz, off)] + hl[1:]
                report.setdefault("h4_alerts", []).append({"lines": hl, "sent": _say(
                    "h4", trade_msg(hl), [f"H4:{sid}:4h:{int(e['t_close'])}:{'BUY' if d == 1 else 'SELL'}"], f"4h CANDLE BREAKOUT #{sid}")
                    if phone else []})
            if stale_h:
                lh_ = [stale_line("4h breakout alert" + ("s" if len(stale_h) > 1 else ""), stale_h)]
                report["h4_stale"] = {"lines": lh_, "sent": _say("h4_stale", trade_msg(lh_), desc="4h not-actionable notice")}
            state["setups"] = s_open[-60:]
        state[tf] = last_t
    if pl_cfg:
        state["plans"], state["plan_log"], state["plan_tally"] = plans[-PLAN_MAX_OPEN:], log, tally
        # for the website's "Your plan alerts" card (index.json -> alerts.plans): the plan, open trades, results, channels
        # risk_pct / account / budget: the website's RISK cell sizes a signal to the same budget as the phone plan
        # (operator 2026-11-14: 2.6% of $25,000 = $650 including costs); it defaulted to the Master's 1% (audit 2026-12-02)
        report["plans"] = {"cfg": {k: pl_cfg[k] for k in ("lot", "sl_usd", "tp_usd", "cost_usd", "tp2_usd", "risk_pct", "account", "budget")},
                           "tp_first": pl_cfg["sl_px"] / (pl_cfg["sl_px"] + pl_cfg["tp_px"]),
                           "break_even": (pl_cfg["sl_usd"] + pl_cfg["cost_usd"]) / (pl_cfg["sl_usd"] + pl_cfg["tp_usd"]),
                           "cost_oz": pl_cfg["cost_usd"] / (pl_cfg["lot"] * 100.0), "cost_model_oz": list(COST_MODEL_OZ),
                           "break_even_model": [break_even_at(pl_cfg, c) for c in COST_MODEL_OZ],
                           "open": state["plans"], "recent": log[::-1], "tally": tally, "tfs": list(tfs),
                           "late_frac": _env_float("PLAN_LATE_FRAC", LATE_FRAC),
                           "repeats": state.get("plan_repeats", [])[::-1][:10], "repeat_rule": {"sec": REPEAT_SEC, "usd": REPEAT_USD},
                           "mode": alert_mode(), "phone_tfs": [x for x in tfs if x in PHONE_TFS_SIXTY] if sixty() else list(tfs)}
    if C1.on():                                            # index.json -> alerts.c1: the website shows the phone's decision
        report["c1"] = C1.snapshot(state, t_send, off, pl_cfg, payloads.get("15m"))
        try:   # W5 Entry Price Intelligence: arithmetic and records for C1's setups; sends nothing, never breaks this run
            report["entry_intel"] = entry_intel.run(state, payloads.get("15m"), pl_cfg, price_now(payloads, "15m"), t_send)
        except Exception as e:  # noqa: BLE001 - a display record must never stop the alerts
            report["entry_intel"] = {"id": entry_intel.ID, "on": True, "ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    if liq_on() and alerted:                               # A2: trend-change warning, once per direction per trading day
        today = trading_day(t_send)
        tl = turn_lines(state, payloads, tfs, liq_log, [x for x in plans + log if trading_day(_decision_t(x)) == today],
                        t_send, off)
        if tl:
            report["turn_warning"] = {"lines": tl, "sent": [] if sixty() else _say("turn_warning", tl, desc="trend-change warning")}
    report["turn_log"] = state.get("turn_log", [])[::-1][:10]
    glines, report["grab_test"] = grab_run(store_dir, state, payloads, t_send, off)   # B9-GRAB-FWD, every run
    try:   # B31b-SHADOW-FWD: forward shadow test of B31's modules; records only, sends nothing, never breaks this run
        report["shadow"] = shadow.run(store_dir, payloads, t_send)
    except Exception as e:  # noqa: BLE001 - a research record must never stop the alerts
        report["shadow"] = {"id": shadow.ID, "error": f"{type(e).__name__}: {e}"[:200]}
    try:   # Workstream 4: key zones and structure; NON-DIRECTIONAL monitoring, never breaks this run
        zrep, zl, zev = zones_run(state, payloads, t_send, off)
        report["zones"] = zrep
        if zl:
            report["zones_alert"] = {"lines": zl, "sent": _say("zones", zl, zev, desc="key zone watch")}
    except Exception as e:  # noqa: BLE001 - monitoring must never stop the alerts
        report["zones"] = {"ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    try:   # Workstream 7: M15 / M30 / H1 / H4 breakout monitoring (every session, both directions); never breaks this run
        report["breakouts"], report["breakout_alerts"] = breakouts_run(state, payloads, t_send, off, pl_cfg)
    except Exception as e:  # noqa: BLE001 - monitoring must never stop the alerts
        report["breakouts"] = {"id": breakouts.ID, "on": True, "ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    try:   # W7 amendment A3: every 15m sweep of the M15 / M30 / H1 / H4 levels; never breaks this run
        report["sweeps"], report["sweep_alerts"] = sweeps_run(state, payloads, t_send, off, store_dir)
    except Exception as e:  # noqa: BLE001 - monitoring must never stop the alerts
        report["sweeps"] = {"id": sweeps.ID, "on": True, "ok": False, "error": f"{type(e).__name__}: {e}"[:200]}
    if glines:
        report["grab_test_alert"] = {"lines": glines, "sent": [] if sixty() else _say("grab_test", trade_msg(phone_only(glines)),
                                                                                      desc="grab test")}   # trades and results
    if setups_on():                                        # the live SETUP record (descriptive) and the site block
        srec = setup_record(store_dir, state.get("setup_log", []), t_send)
        report["setups"] = {"on": True, "quality": quality(), "sixty": sixty(), "hist_confirmed": list(SETUP_HIST_CONFIRMED) if SETUP_HIST_CONFIRMED else None,
                            "hist_4h": list(H4_HIST),
                            "started_utc": srec["started_utc"], "live": srec["live"], "open": state.get("setups", []),
                            "recent": state.get("setup_log", [])[::-1][:12], "hist": {k: list(v) for k, v in SETUP_HIST.items()},
                            "rule": "research/registrations/B16.json", "tp_px": SETUP_TP_PX, "sl_px": SETUP_SL_PX}
    if pl_cfg:                                             # B15e; B15d (ended at I); B15c (H); B15b (G); B15 (F)
        xlines, report["engine_test_e"] = eng_run(store_dir, vlog, plans, t_send, ENG_E_ID)
        dlines, report["engine_test_d"] = eng_run(store_dir, vlog, plans, t_send, ENG_D_ID,
                                                  ended=report["engine_test_e"]["started_utc"])
        clines, report["engine_test_c"] = eng_run(store_dir, vlog, plans, t_send, ENG_C_ID,
                                                  ended=report["engine_test_d"]["started_utc"])
        blines, report["engine_test_b"] = eng_run(store_dir, vlog, plans, t_send, ENG_B_ID,
                                                  ended=report["engine_test_c"]["started_utc"])
        elines, report["engine_test"] = eng_run(store_dir, vlog, plans, t_send, ENG_ID,
                                                ended=report["engine_test_b"]["started_utc"])
        elines = xlines + dlines + clines + blines + elines
        if elines:
            report["engine_test_alert"] = {"lines": elines, "sent": _say("engine_test", elines, desc="engine test check")}
    if liq_on() and alerted:                               # price near a pool: once per run, not per timeframe
        ev = liquidity_near(payloads, tfs, seen, t_send)
        if ev:
            lines = [liq_text(r, off) for r in ev]
            report["liquidity_near"] = {"lines": lines, "sent": [] if quality() else _say("liquidity_near", lines,
                                                                                          desc="liquidity alert")}
            liq_log += ev
    keep_from = trading_day(t_send - 3 * 86400)
    state["liq_seen"] = {k: v for k, v in seen.items() if v >= keep_from}
    state["liq_log"] = liq_log[-_LIQ_LOG:]
    report["liquidity"] = {"on": liq_on(), "near_usd": _env_float("LIQ_NEAR_USD", LIQ_NEAR_USD), "recent": state["liq_log"][::-1]}
    report["engine_status"] = {"gates": state.get("gates", {}), "last_signal": state.get("last_signal")}
    report["channels"] = channels()
    report["fresh_gate"] = {"fresh_sec": FRESH_SEC, "recovery_sec": RECOVERY_SEC, "price_fresh_sec": PRICE_FRESH_SEC,
                            "recent": [{"key": k, **v} for k, v in list((state.get("fresh_gate") or {}).items())[::-1][:20]]}
    from . import confirm_panel  # the confirmation panel: website only, never sent
    if confirm_panel.on():
        try:
            report["confirm"] = confirm_panel.panel(payloads, state, t_send, store_dir=store_dir)
        except Exception as e:  # noqa: BLE001  (a panel failure must never stop the alerts)
            report["confirm"] = {"on": True, "error": f"{type(e).__name__}: {e}"}
    from . import fwd_b24  # B24-CONFIRM-FWD: records only, never sent
    try:                                                 # A2: a start the operator declared void is moved aside, once
        v = fwd_b24.void_premature(state, store_dir, t_send)
        if v:
            report["b24_void"] = v
    except Exception as e:  # noqa: BLE001  (a recorder failure must never stop the alerts)
        report["b24_void"] = {"error": f"{type(e).__name__}: {e}"}
    if fwd_b24.on():
        try:
            report["b24"] = fwd_b24.run(payloads, state, t_send, store_dir)
        except Exception as e:  # noqa: BLE001  (a recorder failure must never stop the alerts)
            report["b24"] = {"id": fwd_b24.ID, "error": f"{type(e).__name__}: {e}"}
    first = next((payloads[tf] for tf in tfs if payloads.get(tf) and not payloads[tf]["meta"]["synthetic"]), None)
    if first is not None and pl_cfg:                       # validation: daily at the New York close, weekly at Friday's
        now_t = int(datetime.fromisoformat(first["meta"]["generated_utc"]).timestamp())
        cpl = pl_cfg["cost_usd"] / pl_cfg["lot"]
        report["plans"]["validation"] = validation_block(vlog, plans, now_t, cpl)
        day, week = trading_day(now_t), trading_week(now_t)
        lines = []
        if state.get("report_day") and state["report_day"] != day:
            prev = state["report_day"]
            recs = [r for r in vlog if trading_day(_decision_t(r)) == prev]
            open_d = [p for p in plans if trading_day(_decision_t(p)) == prev]
            if recs or open_d:                             # a day without alerted signals (weekends) sends nothing
                lines += period_report_lines("DAILY", date.fromisoformat(prev).strftime("%a %d %b"), recs, open_d, cpl)
            last = state.get("last_signal") or next(({"tf": r["tf"], "dir": r["dir"], "t_dec": _decision_t(r)} for r in vlog[::-1]), None)
            el = engine_line(state, prev, tfs, last)       # also on a silent weekday: why there was no signal
            if el:
                lines.append(el)
        if state.get("report_week") and state["report_week"] != week:
            prev = state["report_week"]
            recs = [r for r in vlog if trading_week(_decision_t(r)) == prev]
            open_w = [p for p in plans if trading_week(_decision_t(p)) == prev]
            if recs or open_w:
                lines += period_report_lines("WEEKLY", prev, recs, open_w, cpl)
        gt = report["grab_test"]
        g_prev = [x for x in gt["recent"] + gt["open"]
                  if state.get("report_day") and state["report_day"] != day and trading_day(x["t_close"]) == state["report_day"]]
        if lines or g_prev:                                # the registered GRAB test's state rides with the daily report
            lines.append(f"GRAB TEST ({GRAB_ID}): {gt['status']} | break-even {GRAB_BE:.0%}")
        su = report.get("setups")
        if lines and su and state.get("report_day") and state["report_day"] != day:
            prev_d = state["report_day"]
            dd_ = [r for r in state.get("setup_log", []) if trading_day(_decision_t(r)) == prev_d and r.get("result") in ("TP", "SL", "BOTH")]
            tot = sum(v[0] for v in su["live"].values())
            won = sum(v[1] for v in su["live"].values())
            lines.append(f"SETUPS (your rules) {date.fromisoformat(prev_d):%a %d %b}: {len(dd_)} decided, "
                         f"{sum(r['result'] == 'TP' for r in dd_)} reached +$15 first | since start {won}/{tot}")
        for key in ("engine_test_e", "engine_test_d", "engine_test_c", "engine_test_b", "engine_test"):   # B15e; the rest ended
            et = report.get(key)
            if lines and et:
                lines.append(f"ENGINE TEST ({et['id']}): {et['status']} | open {et['open']} | break-even {ENG_BE:.0%}")
        rkey = f"REPORT:{state.get('report_day')}>{day}:{state.get('report_week')}>{week}"   # once per day change
        state["report_day"], state["report_week"] = day, week
        if lines:
            report["validation_report"] = {"lines": lines, "sent": _say("report", lines, [rkey], "daily / weekly report")}
    if first is not None:                                  # news is per release, not per timeframe: once per event
        now_t = int(datetime.fromisoformat(first["meta"]["generated_utc"]).timestamp())
        lines, state["news"] = news_lines(first.get("news"), now_t, state.get("news"))
        if lines:
            report["news"] = {"lines": lines, "sent": _say("news", lines, [f"NEWS:{state['news']}"], "news window")}
    _close_undelivered(state.get("plans", []) if pl_cfg else [], t_send)   # P-0: entries end with their plan (+3 days)
    if path:
        with open(path, "w") as f:
            json.dump(state, f)
    dl = save_deliveries(store_dir)                        # proof of server acceptance (status codes, ntfy ids), no secrets
    if dl:
        report["delivery"] = dl
    if vpath and pl_cfg:
        with open(vpath, "w") as f:
            json.dump(vlog, f)
    return json_safe(report)


if __name__ == "__main__":       # the workflow's ledger step: python -m quantum.notify --merge-ledger <store dir> <ledger dir>
    if sys.argv[1:2] != ["--merge-ledger"] or len(sys.argv) != 4:
        sys.exit("usage: python -m quantum.notify --merge-ledger <store>/notifications <ledger>/notifications")
    print(f"notification records added to the ledger: {merge_ledger(sys.argv[2], sys.argv[3])}")
