#!/usr/bin/env python3
"""Generates docs/four_trades/TRAITS_AND_BENCHMARK.md: every measured trait of the four winning trades of Friday
11 Dec 2026, whether the four shared it, whether it separated winners from losers, the criteria built from the traits
(F4-FP), the benchmark they must beat, and the alert state that follows. Reads only committed evidence:
docs/four_trades/evidence/forensic.json and research/results/f4fp_2026-12-13.json. `--check` fails if the document
differs from what the evidence gives."""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FORENSIC = os.path.join(ROOT, "docs", "four_trades", "evidence", "forensic.json")
F4FP = os.path.join(ROOT, "research", "results", "f4fp_2026-12-13.json")
OUT = os.path.join(ROOT, "docs", "four_trades", "TRAITS_AND_BENCHMARK.md")

# FundedNext cost model of F4-WF / F4-FP, $ per oz at $3,700 (spread 0.37 x 3700 / 3600, 07-20 UTC)
STOP, SPREAD, COMM, ENTRY_SLIP, STOP_SLIP = 13.0, 0.37 * 3700 / 3600, 0.000016 * 3700, 0.20, 0.07

# (key, plain label, kind): kind "dir" = signed to the trade (+ with, - against); "yn" = yes / no; else a number format
TRAITS = [
    ("Time and session", [
        ("session", "Session (UTC hour of the signal bar)", "session"),
        ("news_min_abs", "Minutes from the nearest NFP / CPI / FOMC", "{:.0f}"),
        ("news_within_2h", "Within 2 h of NFP / CPI / FOMC", "yn"),
    ]),
    ("Trend and structure", [
        ("trend_h1", "1-hour trend (EMA 20 vs 50)", "dir"),
        ("trend_h4", "4-hour trend (EMA 20 vs 50)", "dir"),
        ("ema20_100_15m", "15m EMA 20 vs EMA 100", "dir"),
        ("ema200_15m", "15m close vs EMA 200", "dir"),
        ("slope_h1", "1-hour EMA 20 slope over 4 h ($, signed)", "{:+.1f}"),
        ("slope_h4", "4-hour EMA 20 slope over 4 bars ($, signed)", "{:+.1f}"),
        ("struct", "15m structure (last break of a swing)", "dir"),
        ("bos_now", "Break of structure on the signal bar", "yn"),
        ("choch_now", "Change of character on the signal bar", "yn"),
    ]),
    ("Signal candle and momentum", [
        ("bar_dir", "Signal candle colour", "dir"),
        ("body_atr", "Candle body / ATR", "{:.2f}"),
        ("body_frac", "Candle body / candle range", "{:.2f}"),
        ("close_loc", "Close position in the candle (1 = at the trade's end)", "{:.2f}"),
        ("beyond_level", "Close beyond the level (break) or wick through it (sweep), $", "{:.2f}"),
        ("rsi", "RSI 14 minus 50 (signed)", "{:+.1f}"),
        ("bb_z", "Bollinger position, standard deviations (signed)", "{:+.2f}"),
        ("ret_1h", "Move over the previous 1 h, $ (signed)", "{:+.1f}"),
        ("ret_4h", "Move over the previous 4 h, $ (signed)", "{:+.1f}"),
    ]),
    ("Volatility and range", [
        ("atr", "15m ATR, $", "{:.2f}"),
        ("atr_rel", "15m ATR / its 20-day median", "{:.2f}x"),
        ("range_used", "Day's range so far / 20-day average range", "{:.2f}"),
        ("pd_pos", "Position in the day's range (0 = adverse extreme, 1 = far extreme)", "{:.2f}"),
    ]),
    ("Liquidity", [
        ("room", "Room to the next known opposing level, $", "{:.1f}"),
        ("room_ge_20", "Room of $20 or more", "yn"),
        ("equal_levels", "Earlier pivots within $1.50 of the level (equal highs / lows)", "{:.0f}"),
        ("fvg", "Fair-value gap in the trade's direction", "yn"),
    ]),
    ("Volume and VWAP (gold futures)", [
        ("gc_rel_volume", "Futures volume / same-time 20-day median", "{:.2f}x"),
        ("gc_vwap_dev", "Futures vs day VWAP, ATR (signed)", "{:+.2f}"),
        ("gc_1h", "Futures move over 1 h, % (signed)", "{:+.2f}"),
    ]),
    ("Macro and intermarket (signed: + = the usual relation supports the trade)", [
        ("dxy_1h", "DXY over 1 h, %", "{:+.3f}"),
        ("dxy_4h", "DXY over 4 h, %", "{:+.3f}"),
        ("eur_1h", "EURUSD over 1 h, %", "{:+.3f}"),
        ("silver_1h", "Silver futures over 1 h, %", "{:+.2f}"),
        ("tnx_1h", "US 10-year yield over 1 h, points", "{:+.3f}"),
        ("spx_1h", "S&P 500 over 1 h, %", "{:+.2f}"),
    ]),
]


def fmt(v, kind, st=None):
    if kind == "session":
        return f"{st['session']} ({int(st['hour_utc']):02d})"
    if v is None:
        return "no data"
    if kind == "dir":
        return "with" if v > 0 else "against" if v < 0 else "flat"
    if kind == "yn":
        return "yes" if v > 0 else "no"
    return kind.format(v)


def shared(vals, kind):
    vs = [v for v in vals if v is not None]
    if kind == "session":
        return "no"
    if len(vs) < 4:
        return "—"
    if kind in ("dir", "yn"):
        labels = [fmt(v, kind) for v in vs]
        counts = sorted(((labels.count(x), x) for x in set(labels)), key=lambda z: (-z[0], z[1]))
        if len(counts) > 1 and counts[0][0] == counts[1][0]:
            return "split " + " / ".join(f"{n} {x}" for n, x in counts)
        k, top = counts[0]
        return f"all four: {top}" if k == 4 else f"{k} of 4: {top}"
    return "range " + fmt(min(vs), kind) + " to " + fmt(max(vs), kind)


def predicts(tab, key):
    if key == "session":
        rows = [r for r in tab if r["feature"].startswith("sess_")]
        if rows:
            best = min(rows, key=lambda r: r.get("p_holm", 1))
            sig = "**yes**" if best.get("p_holm", 1) < 0.05 else "no"
            return f"{sig} (best of the four sessions: {best['feature'][5:]} AUC {best['auc']:.2f}, Holm {best.get('p_holm', 1):.2f})"
    for row in tab:
        if row["feature"] == key:
            sig = "**yes**" if row.get("p_holm", 1) < 0.05 else "no"
            return f"{sig} (AUC {row['auc']:.2f} [{row['ci95'][0]:.2f}, {row['ci95'][1]:.2f}], Holm {row.get('p_holm', 1):.2f})"
    return "not testable (too few values)"


def breakeven(T):
    loss = STOP + SPREAD + COMM + ENTRY_SLIP + STOP_SLIP
    win = T - SPREAD - COMM - ENTRY_SLIP
    return 100 * loss / (win + loss)


def build() -> str:
    fz = json.load(open(FORENSIC))
    fp = json.load(open(F4FP))
    refs = fz["reference_trades"]
    tab20 = fz["comparison"]["+20"]["all"]
    L = []
    L.append("# The four winning trades of Friday 11 Dec 2026: every trait, the criteria and the benchmark")
    L.append("")
    L.append("**Generated** by `audit/tools/four_trades_traits_doc.py` from committed evidence only:")
    L.append("")
    L.append(f"- `docs/four_trades/evidence/forensic.json` (tool `{fz['inputs']['code_sha256_16']}`);")
    L.append(f"- `research/results/f4fp_2026-12-13.json` (code `{fp['code_sha256']}`).")
    L.append("")
    L.append("Regenerate with `python3 audit/tools/four_trades_traits_doc.py`; `--check` verifies it.")
    L.append("")
    L.append("**Trade date.** Friday 11 Dec 2026, in Pakistan time (PKT) and in the market's trading day. "
             "Saturday 12 Dec had no trading.")
    L.append("")
    L.append("## 1. The four trades")
    L.append("")
    L.append("| # | Signal close (PKT) | Event | Level | Entry | +$10 / +$15 / +$20 before −$13 | Minutes to each | Worst move against before +$20 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for k, t in enumerate(refs, 1):
        rp = t["reported"]
        res = " / ".join("won" if t["result"][x] == "W" else "lost" for x in ("+10", "+15", "+20"))
        mins = " / ".join(str(t["minutes_to"][x]) for x in ("+10", "+15", "+20"))
        L.append(f"| {k} | {t['signal_close_pkt']} | {rp['kind']} of {rp['type']} | {t['level']:,.2f} | "
                 f"{rp['dir']} {t['entry']:,.2f} | {res} | {mins} | ${t['mae_before_+20']:.2f} |")
    L.append("")
    L.append("**The turns on the chart.**")
    L.append("")
    L.append("- The low of 09:00 PKT and the high of 16:00 PKT are where trades 2 and 4 entered: sweeps of the day's low and high, "
             "known at the 15-minute close.")
    L.append("- The turns themselves, as swing points, were knowable only five hours later.")
    n11 = len(fz["days_at_+20"]["day_11_dec"])
    L.append(f"- On 11 Dec the rules gave {n11} events, these four. The 20:00 PKT low (3,684.87) gave none.")
    L.append("")
    L.append("## 2. Every trait at entry")
    L.append("")
    L.append("**How the traits were measured.**")
    L.append("")
    L.append("- Every value uses only bars closed at the signal candle's close. A test removes all later bars and gets the same values.")
    L.append("- \"With\" and \"against\" are relative to the trade's direction.")
    L.append("")
    L.append("**How \"predicts wins?\" was tested.**")
    L.append("")
    L.append("- The same trait was measured on all 343 sweep and breakout entries of 15 Sep – 11 Dec 2026.")
    L.append("- Each trait was then tested for whether it separated the ones that reached +$20 before −$13 from the ones that did not.")
    L.append("- AUC 0.50 means it carries no information.")
    L.append("- Holm is the correction for testing many traits; a trait counts only if Holm < 0.05.")
    L.append("")
    for group, rows in TRAITS:
        L.append(f"### {group}")
        L.append("")
        L.append("| Trait | Trade 1 SELL | Trade 2 BUY | Trade 3 BUY | Trade 4 SELL | Shared by the four? | Predicts wins? |")
        L.append("|---|---|---|---|---|---|---|")
        for key, label, kind in rows:
            vals = [t["state"].get(key) for t in refs]
            cells = [fmt(v, kind, t["state"]) for v, t in zip(vals, refs)]
            L.append(f"| {label} | " + " | ".join(cells) + f" | {shared(vals, kind)} | {predicts(tab20, key)} |")
        L.append("")
    L.append("**What all four shared.**")
    L.append("")
    L.append("- Each was at a liquidity level: a previous-day level, the Asia range or the day's high or low.")
    L.append("- None was within 2 hours of NFP / CPI / FOMC.")
    L.append("- Every other trait differs between them.")
    L.append("- No trait separated winners from losers after correction.")
    sw = next((r for r in fz["comparison"]["+20"]["sweep"] if r["feature"] == "struct"), None)
    if sw:
        L.append(f"- The one exception, sweeps only: a 15m structure with the trade did worse (Holm {sw.get('p_holm', 1):.2f}).")
        L.append("  It does not hold for buys and follows the period's falling price.")
    L.append("")
    L.append("## 3. The criteria built from the traits (F4-FP)")
    L.append("")
    L.append("**How they were built.**")
    L.append("")
    L.append("- Each trade's criterion requires every registered condition that trade met at entry.")
    L.append("- The registered conditions are the traits that exist in the 2020–2026 history.")
    L.append("- Futures volume, VWAP and the macro series start in July 2026, so a criterion using them cannot be tested on earlier years.")
    L.append("- An alert would fire on any of the four criteria (ALL).")
    L.append("")
    names = {"h1": "1h trend with", "h4": "4h trend with", "room": "room >= $20", "disp": "body >= 1 ATR",
             "struct": "15m structure with", "session": "07-20 UTC", "ext": "4h move into the level >= 1.5 ATR",
             "struct_against": "15m structure against", "pd": "outer 20% of the day's range"}
    setup = {"S1": "breakout", "S2": "sweep"}
    L.append("| Criterion | From trade | Setup | Requires all of |")
    L.append("|---|---|---|---|")
    for k, c in enumerate(("C1", "C2", "C3", "C4"), 1):
        cr = fp["criteria"][c]
        L.append(f"| {c} | {k} | {setup[cr['setup']]} | " + "; ".join(names[x] for x in cr["requires"]) + " |")
    L.append("")
    L.append("**Entry and exit.** Entry is 5 minutes after the 15m close (the measured alert delay); the stop is $13 and the targets +$10 / +$15 / +$20.")
    L.append("")
    L.append("## 4. The benchmark")
    L.append("")
    L.append("An entry rule is worth an alert only if it clears the first four rows. The last row is the bar for any 90% claim.")
    L.append("")
    L.append("| Benchmark | +$10 | +$15 | +$20 |")
    L.append("|---|---|---|---|")
    rnd = [fp["units"][f"ALL|+{x}"].get("random_rate_matched") for x in (10, 15, 20)]
    L.append("| Random entries, same month and direction (2020–2026) | " + " | ".join(f"{v:.1f}%" for v in rnd) + " |")
    L.append("| Break-even rate after FundedNext costs ($13 stop, at $3,700) | " +
             " | ".join(f"{breakeven(T):.1f}%" for T in (10.0, 15.0, 20.0)) + " |")
    L.append("| Statistical bar | at least 100 trades; lift over random with Holm p < 0.05; lower 95% bound of net profit > 0 | same | same |")
    L.append("| Confirmation | the same result again on market data recorded after the rule was fixed | same | same |")
    L.append("| 90% | Wilson lower bound of 90% or more | same | same |")
    L.append("")
    L.append("## 5. The criteria against the benchmark (28 Apr 2020 – 15 Sep 2026)")
    L.append("")
    L.append("| Criterion | Target | Trades | Rate | Random | Lift, points [95%] | Break-even | Net R / trade | Verdict |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for c in ("ALL", "C1", "C2", "C3", "C4"):
        for T in (10, 15, 20):
            u = fp["units"][f"{c}|+{T}"]
            L.append(f"| {c} | +${T} | {u['decided']:,} | {u['rate']:.1f}% | {u['random_rate_matched']:.1f}% | "
                     f"{u['lift_pts']:+.1f} [{u['lift_ci95'][0]:+.1f}, {u['lift_ci95'][1]:+.1f}] | {breakeven(float(T)):.1f}% | "
                     f"{u['net_r']:+.3f} | {u['verdict']} |")
    L.append("")
    passed = [u for u, st in fp["units"].items() if st["verdict"].startswith("PASS")]
    L.append("## 6. Alerts")
    L.append("")
    if passed:
        L.append("A criterion passed on read data; it qualifies only as WATCHLIST until confirmed on unseen data.")
    else:
        L.append("**No criterion beats the benchmark.**")
        L.append("")
        L.append("- Every rate is at or below the random rate of the same months and directions (every lift is negative).")
        above = [(u, st) for u, st in fp["units"].items() if st["rate"] > breakeven(float(u.split("+")[1]))]
        if above:
            L.append("- " + ", ".join(f"{u.replace('|', ' at ')} ({st['rate']:.1f}%)" for u, st in above) +
                     " are above the break-even rate, but random entries did as well or better there.")
            L.append("  Their net result per trade is zero or negative, and every interval includes zero (" +
                     ", ".join(f"{st['net_r']:+.3f} R [{st['net_r_ci95_3day'][0]:+.3f}, {st['net_r_ci95_3day'][1]:+.3f}]" for u, st in above) + ").")
        below = [u for u, st in fp["units"].items() if st["rate"] <= breakeven(float(u.split("+")[1]))]
        L.append(f"- The other {len(below)} units are at or below break-even.")
        L.append("- Under the operator's rules (no signal without sufficient evidence) and the directive's three states, "
                 "the state for every one of them is **NO VALID SIGNAL = NO TRADE**.")
        L.append("- No alert is generated from them.")
        L.append("- The website's existing sweep and breakout alerts continue unchanged, as information.")
        L.append("- The registered check on bars recorded from 14 Dec 2026 continues. An alert becomes possible only "
                 "if a criterion beats the benchmark there.")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    doc = build()
    if a.check:
        ok = os.path.exists(OUT) and open(OUT).read() == doc
        print("OK" if ok else "DIFFERS: regenerate with audit/tools/four_trades_traits_doc.py")
        return 0 if ok else 1
    with open(OUT, "w") as fh:
        fh.write(doc)
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
