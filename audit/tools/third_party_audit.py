"""Third-party audit of the live system (operator, 21 Dec 2026: "a full audit after merging the PR as a third party ...
right sequence, right direction, right calibration"). Read-only. Nothing is imported from quantum/: each check is written
again here from the published rule, so agreement is evidence and not a tautology. Every command prints its result and
exits 1 when a check fails (messages, values, sequence); the others only measure.

  python3 audit/tools/third_party_audit.py values    --payloads DIR --store DIR     indicators and levels from raw candles
  python3 audit/tools/third_party_audit.py sequence  --payloads DIR --earlier DIR   past values must not change (look-ahead)
  python3 audit/tools/third_party_audit.py messages  --ledger DIR                   every phone message: direction, ladder, clocks
  python3 audit/tools/third_party_audit.py alerts    --ledger DIR                   sweeps / breakouts sent, against no edge
  python3 audit/tools/third_party_audit.py revisions --ledger DIR --store DIR       closed gold candles changed later by the feed
  python3 audit/tools/third_party_audit.py geometry  --store DIR                    +$10 before the stop for entries at any time
  python3 audit/tools/third_party_audit.py ticks     --log FILE                     cloud stream against three price sources

DIR: --payloads / --earlier from audit/tools/offline_payloads.py on store copies (--earlier: the bars cut at a past time),
--store a market-data checkout, --ledger a forward-ledger checkout. Candles and messages stay outside the repository."""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import glob
import json
import math
import re
import statistics
import sys

import numpy as np
import pandas as pd

COST = 0.90          # $ per ounce round trip, the middle of the $0.83-0.97 measured on the operator's broker terms
TFS = (("5m", "5m", 300), ("15m", "15m", 900), ("30m", "30m", 1800), ("60m", "1h", 3600))
TARGETS = (10, 15, 20)


# ---------------------------------------------------------------- bars
def candles(store: str, tf: str) -> pd.DataFrame:
    d = pd.concat([pd.read_csv(f, index_col=0) for f in sorted(glob.glob(f"{store}/XAU_USD_{tf}/*.csv"))])
    d.index = pd.to_datetime(d.index, utc=True)
    d = d[~d.index.duplicated(keep="last")].sort_index()[["open", "high", "low", "close"]].astype(float)
    ny = d.index.tz_convert("America/New_York")
    wd, h = ny.weekday, ny.hour                          # shut: Friday 17:00 - Sunday 18:00 and 17:00-18:00 New York daily
    return d[~((wd == 5) | ((wd == 4) & (h >= 17)) | ((wd == 6) & (h < 18)) | (h == 17))]


def trading_day(ix: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return (ix.tz_convert("America/New_York") + pd.Timedelta(hours=7)).normalize().tz_localize(None)


def reopen_repaired(d: pd.DataFrame, sec: int, m5: pd.DataFrame | None) -> pd.DataFrame:
    """D-09: the first print after a break is the quote carried through it. On 5-minute bars that open becomes the bar's
    close and an extreme only it set is dropped to the bar's close; longer bars are rebuilt from the repaired 5-minute bars."""
    d = d.copy()
    day = trading_day(d.index)
    first = np.r_[True, day[1:] != day[:-1]]
    for t in d.index[first]:
        o, h, l, c = d.loc[t]
        if sec > 300 and m5 is not None and t in m5.index:
            s = m5[(m5.index >= t) & (m5.index < t + pd.Timedelta(seconds=sec))]
            d.loc[t] = [s["open"].iloc[0], max(s["high"].max(), c), min(s["low"].min(), c), c]
        else:
            d.loc[t] = [c, c if h <= o + 1e-9 else h, c if l >= o - 1e-9 else l, c]
    return d


def rma(x, n):
    r, i = np.full(len(x), np.nan), int(np.argmax(np.isfinite(x)))
    r[i + n - 1] = np.mean(x[i:i + n])
    for k in range(i + n, len(x)):
        r[k] = (r[k - 1] * (n - 1) + x[k]) / n
    return r


def ema(x, n):
    r, a = np.full(len(x), np.nan), 2 / (n + 1)
    r[n - 1] = np.mean(x[:n])
    for k in range(n, len(x)):
        r[k] = a * x[k] + (1 - a) * r[k - 1]
    return r


def values(a) -> int:
    m5, bad = reopen_repaired(candles(a.store, "5m"), 300, None), 0
    for tf, key, sec in TFS:
        p = json.load(open(f"{a.payloads}/{key}.json"))
        ch, dash = p["chart"], p["dashboard"]
        d = m5 if tf == "5m" else reopen_repaired(candles(a.store, tf), sec, m5)
        d = d[d.index >= pd.Timestamp(p["meta"]["first_bar"])]
        t = np.array([int(x.timestamp()) for x in d.index])
        d, t = d[t <= ch["t"][-1]], t[t <= ch["t"][-1]]
        o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
        pos = {x: i for i, x in enumerate(t)}
        ix = [(k, pos[x]) for k, x in enumerate(ch["t"]) if x in pos]
        pc = np.r_[np.nan, c[:-1]]
        tr = np.where(np.isnan(pc), h - l, np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc))))
        dl = np.diff(c, prepend=np.nan)
        up, dn = np.where(dl > 0, dl, 0.0), np.where(dl < 0, -dl, 0.0)
        up[0] = dn[0] = np.nan
        uh, dh = np.r_[np.nan, np.diff(h)], np.r_[np.nan, -np.diff(l)]
        pdm, mdm = np.where((uh > dh) & (uh > 0), uh, 0.0), np.where((dh > uh) & (dh > 0), dh, 0.0)
        tr1 = tr.copy()
        pdm[0] = mdm[0] = tr1[0] = np.nan
        s14 = rma(tr1, 14)
        dip, dim = 100 * rma(pdm, 14) / s14, 100 * rma(mdm, 14) / s14
        adx = rma(100 * abs(dip - dim) / np.where(dip + dim == 0, 1, dip + dim), 14)
        s = pd.Series(c)
        mid, sd = s.rolling(20).mean().to_numpy(), s.rolling(20).std(ddof=0).to_numpy()
        day = trading_day(d.index)
        week = day - pd.to_timedelta(day.weekday, unit="D")

        def prev(g, x, f):
            z = pd.Series(x).groupby(np.asarray(g)).agg(f)
            m = dict(zip(z.index[1:], z.to_numpy()[:-1]))
            return np.array([m.get(k, np.nan) for k in np.asarray(g)])
        mine = {"o": o, "h": h, "l": l, "c": c, "ema20": ema(c, 20), "ema100": ema(c, 100), "ema200": ema(c, 200), "atr": rma(tr, 14),
                "rsi": 100 - 100 / (1 + rma(up, 14) / rma(dn, 14)), "adx": adx, "bb_mid": mid, "bb_up": mid + 2 * sd, "bb_lo": mid - 2 * sd,
                "pdh": prev(day, h, "max"), "pdl": prev(day, l, "min"), "pwh": prev(week, h, "max"), "pwl": prev(week, l, "min")}
        n = wrong = 0
        note = []
        for k, v in mine.items():
            if k not in ch:
                continue
            e = np.array([abs(ch[k][i] - v[j]) for i, j in ix if ch[k][i] is not None and np.isfinite(v[j])])
            w = int((e > {"rsi": 0.051, "adx": 0.051, "atr": 0.00051}.get(k, 0.0051)).sum())
            n, wrong = n + len(e), wrong + w
            if w:
                note.append(f"{k}: {w}, worst {e.max():.3f}")
        q = len(c) - 1
        now = max(abs(dash["atr"] - mine["atr"][q]), abs(dash["adx"] - adx[q]), abs(dash["evidence"]["di_plus"] - dip[q]), abs(dash["evidence"]["di_minus"] - dim[q]))
        pl = dash.get("plan") or {}
        sgn = 1 if pl.get("long") else -1
        ok = not pl or (sgn * (pl["entry"] - pl["sl"]) > 0 and sgn * (pl["tp1"] - pl["entry"]) > 0 and sgn * (pl["tp2"] - pl["tp1"]) > 0
                        and abs(abs(pl["entry"] - pl["sl"]) - pl["dist"]) < 2e-3 and all(abs(abs(pl[f"tp{i}"] - pl["entry"]) / pl["dist"] - pl[f"rr{i}"]) < 2e-3 for i in (1, 2, 3)))
        score = abs(dash["bull_score"] + dash["bear_score"] + dash["range_score"] - 100) < 0.05
        print(f"{key:4s} bars {len(ix)} of {len(ch['t'])}; values compared {n}, beyond rounding {wrong} {note}; dashboard ATR / ADX / DI worst "
              f"difference {now:.4f}; plan side, order and ratios {'ok' if ok else 'WRONG'}; scores sum to 100 {'ok' if score else 'WRONG'}")
        bad += wrong + (len(ix) != len(ch["t"])) + (now > 0.0051) + (not ok) + (not score)
    return bad


# ---------------------------------------------------------------- sequence
def sequence(a) -> int:
    bad = 0
    for tf in ("5m", "15m", "30m", "1h", "4h"):
        now, then = (json.load(open(f"{d}/{tf}.json")) for d in (a.payloads, a.earlier))
        x, y = now["chart"], then["chart"]
        at = {t: i for i, t in enumerate(x["t"])}
        ix = [(i, at[t]) for i, t in enumerate(y["t"]) if t in at]
        n, ch = 0, collections.Counter()
        for k, v in y.items():
            if k in ("t", "tv_struct", "anchor") or not isinstance(v, list) or len(v) != len(y["t"]):
                continue
            n += len(ix)
            ch[k] += sum(v[i] != x[k][j] for i, j in ix)
        lo, hi = max(x["t"][0], y["t"][0]), y["t"][-1]

        def marks(p):
            return {(m["t"], m["type"], m.get("dir"), round(m.get("px") or 0, 2)) for m in p["markers"] if lo <= m["t"] <= hi}
        ma, mb = marks(now), marks(then)
        same_window = now["meta"]["first_bar"] == then["meta"]["first_bar"]
        c = sum(ch.values())
        print(f"{tf:4s} past values compared {n}, changed {c} {dict((k, v) for k, v in ch.items() if v)}; markers known then {len(mb)}, gone {len(mb - ma)}, "
              f"added with an earlier time {len(ma - mb)}; window start {'the same' if same_window else 'moved (rolling 16,000 bars)'}")
        bad += len(mb - ma) + len(ma - mb) + (c if same_window else 0)
    return bad


# ---------------------------------------------------------------- phone messages
def rows(pattern: str) -> list[dict]:
    return [json.loads(x) for f in sorted(glob.glob(pattern)) for x in open(f) if x.strip()]


def messages(a) -> int:
    num, good, bad, first = re.compile(r"-?\d+\.\d+"), collections.Counter(), collections.Counter(), {}
    lag, blocks = [], 0

    def chk(name, ok, block):
        (good if ok else bad).update([name])
        if not ok:
            first.setdefault(name, block)
    for r in rows(f"{a.ledger}/notifications/*.jsonl"):
        if r["stream"] not in ("breakouts", "sweeps", "fast-fallback") or r.get("attempt") != 1:
            continue
        for b in re.split(r"\n\s*\n", r["text"]):
            ls = b.split("\n")
            head = next((x for x in ls if "GOLD" in x and any(c in x for c in "🟢🔴⚠")), None)
            if not head or "updates in this run" in head:
                continue
            blocks += 1

            def line(p):
                return next((x for x in ls if x.startswith(p)), "")

            def nums(p):
                return [float(x) for x in num.findall(line(p))]
            d = {"SELL": -1, "BUY": 1}.get((line("Direction: ") or line("Reversal side: ")).split(": ")[-1].strip(), 1 if "🟢" in head else -1 if "🔴" in head else None)
            if "⚠" not in head:
                chk("colour matches the side", d == (1 if "🟢" in head else -1), b)
            if "BREAKOUT" in head or "CONFIRMED" in head:
                chk("price is beyond the level on the trade side", d * (nums("Price:")[0] - nums("Level:")[0]) > 0, b)
            base = nums("Price:")[0] if "CONFIRMED" in head else float(num.findall(line("Wick:"))[1]) if "GOLD SWEEP ·" in head else None
            if base is not None and "at:" in line("+$10 / +$15"):
                t = [float(x) for x in num.findall(line("+$10 / +$15").split("at:")[1])]
                chk("ladder = close +10 / +15 / +20 on the trade side", all(abs(x - (base + d * T)) < 0.011 for x, T in zip(t, TARGETS)), b)
            if "REACHED" in head:
                T = float(re.search(r"\+\$(\d+)", head).group(1))
                u, v = [float(x) for x in num.findall(next(x for x in ls if x.startswith("From the") or "move from" in x))][:2]
                chk("move has the stated size and side", abs((v - u) - d * T) < 0.011, b)
            if "SWEEP ·" in head:
                s, (w, c) = nums("Swept:")[0], nums("Wick:")
                chk("wick beyond the level, close back inside", -d * (w - s) >= -0.011 and -d * (c - s) <= 0.011, b)
                chk("buy-side liquidity = SELL reversal, sell-side = BUY", ("buy-side" in head) == (d == -1), b)
                chk("invalidation is beyond the wick", ("above" in line("Invalid")) == (d == -1), b)
            if "FAILED" in head and line("Reason:"):
                chk("failure is a close back across the level", ("above" in line("Reason:")) == ("SELL" in line("Direction")), b)
            m = re.search(r"Time: (\d+):(\d+) MT5 / (\d+):(\d+) PKT", b)
            if m:
                q = [int(x) for x in m.groups()]
                chk("MT5 and Pakistan clocks 3 hours apart", (q[2] * 60 + q[3] - q[0] * 60 - q[1]) % 1440 == 180, b)
                s = dt.datetime.fromtimestamp(r["t"], dt.UTC)
                lag.append((s.hour * 60 + s.minute + s.second / 60 - (q[0] * 60 + q[1] - 120)) % 1440)
    for k in sorted(good | bad):
        print(f"{'ok   ' if not bad[k] else 'WRONG'} {k}: {good[k]} of {good[k] + bad[k]}")
        if bad[k]:
            print(first[k])
    lag.sort()
    print(f"message blocks {blocks}; checks {sum(good.values()) + sum(bad.values())}, wrong {sum(bad.values())}; minutes from candle close to sending: "
          f"median {statistics.median(lag):.1f}, 90% within {lag[int(0.9 * len(lag))]:.1f}, longest {lag[-1]:.1f}")
    return sum(bad.values())


# ---------------------------------------------------------------- alerts sent
def alerts(a) -> int:
    g = collections.defaultdict(list)
    for d in rows(f"{a.ledger}/outcomes/*.jsonl"):
        g[d["id"]].append(d)
    print(f"logged events {len(g)}, logged more than once {sum(len(v) > 1 for v in g.values())}")
    late = 0
    for v in g.values():
        st = v[0]["record"].get("stages") or {}
        t = [st[k]["t"] for k in ("SWEEP", "DETECTED", "CONFIRMED", "MOVE10", "MOVE15", "MOVE20") if k in st]
        late += t != sorted(t)
    print(f"events whose stages are out of time order: {late}")

    def sent(v, stage):
        return any((x["record"].get("phone") or {}).get(stage) == "SENT" for x in v)

    def table(rs, get, dist, name):
        for T in TARGETS:
            v = [(trading_day(pd.DatetimeIndex([pd.Timestamp(r["t_close"] - 1, unit="s", tz="UTC")]))[0], get(r, T), dist(r)) for r in rs if get(r, T) is not None]
            n, k = len(v), sum(x for _, x, _ in v)
            f = pd.DataFrame([(q, x - s / (s + T)) for q, x, s in v]).groupby(0)[1].agg(["sum", "count"])
            rg = np.random.default_rng(20261221).integers(0, len(f), (10000, len(f)))
            bs = f["sum"].to_numpy()[rg].sum(1) / f["count"].to_numpy()[rg].sum(1)
            no, need = np.mean([s / (s + T) for *_, s in v]), np.mean([(s + COST) / (s + T) for *_, s in v])
            r_net = np.mean([((T - COST) if x else -(s + COST)) / (s + COST) for _, x, s in v])
            print(f"{name} +${T}: {k} of {n} = {100 * k / n:.1f}%; no edge {100 * no:.1f}%; needed after cost {100 * need:.1f}%; difference "
                  f"{100 * (k / n - no):+.1f} points [{100 * np.percentile(bs, 2.5):+.1f}, {100 * np.percentile(bs, 97.5):+.1f}]; {r_net:+.3f} R a trade")
    br = []
    for i, v in g.items():
        if i.startswith("BRK") and sent(v, "CONFIRMED"):           # the first final line: later ones may be re-created copies (A6)
            f = [x["record"] for x in v if x["final"] and x["record"].get("shadow")]
            done = [r for r in f if all((r["shadow"].get(e) or {}).get("done") for e in ("E1", "E2"))]
            if f:
                br.append((done or f)[0])
    print(f"confirmed breakouts sent {len(br)}")
    for e, nm in (("E1", "breakout, entry at the confirmation close"), ("E2", "breakout, limit at the level")):
        table(br, lambda r, T, e=e: (lambda z: None if not z else z[0] == "TP")(((r["shadow"].get(e) or {}).get("res") or {}).get(str(T))),
              lambda r, e=e: r["shadow"][e]["D"], nm)
    sw = [v[-1]["record"] for i, v in g.items() if i.startswith("SWP") and sent(v, "SWEEP")]
    print(f"sweeps sent {len(sw)}")
    table(sw, lambda r, T: (lambda z: None if not z else z[0] == "TP")((r.get("res") or {}).get(str(T))), lambda r: max(abs(r["close"] - r["wick"]), 0.01), "sweep, stop at the wick")
    m = [min(abs(r["wick"] - r["ref"]), abs(r["close"] - r["ref"])) for r in sw]
    print(f"sweep margin (smaller of wick beyond the level and close back inside): median ${statistics.median(m):.2f}; below $0.66 {100 * np.mean(np.array(m) < 0.66):.0f}%; below $2.17 {100 * np.mean(np.array(m) < 2.17):.0f}%")
    return 0


# ---------------------------------------------------------------- feed
def revisions(a) -> int:
    for tf, _, _ in TFS:
        fin = candles(a.store, tf)
        d = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{a.ledger}/revisions/XAU_USD_{tf}/2026-12/*.csv"))])
        d["t"] = pd.to_datetime(d["bar_open"], utc=True)
        d = d[(d["t"] >= a.since) & (d["kind"] == "changed")].drop_duplicates("t").set_index("t")
        fin = fin[fin.index >= a.since]
        j = d.join(fin, how="inner")
        out = [f"{tf:4s} closed candles {len(fin)}, changed later {len(j)} ({100 * len(j) / len(fin):.1f}%)"]
        for c in ("high", "low", "close"):
            e = (j[c] - j["old_" + c]).abs()
            e = e[e > 0.005]
            out.append(f"{c} {len(e)}" + (f" median ${e.median():.2f} largest ${e.max():.2f}" if len(e) else ""))
        out.append(f"highs lowered {int((j['high'] < j['old_high'] - 0.005).sum())}, lows raised {int((j['low'] > j['old_low'] + 0.005).sum())}")
        print("; ".join(out))
    return 0


def ticks(a) -> int:
    L = [x for x in rows(a.log) if x["verdict"] not in ("CLOSED", "NO_TRADE")]
    print(f"market hours checked {len(L)}, verdicts {dict(collections.Counter(x['verdict'] for x in L))}")
    for k, nm in (("td", "Twelve Data (the engine's source)"), ("gc", "COMEX futures, premium removed"), ("duka", "Dukascopy spot")):
        v = [x[k]["close_abs"] for x in L if (x.get(k) or {}).get("ok") and x[k].get("close_abs")]
        print(f"cloud stream (OANDA) against {nm}: {len(v)} hours; median hour: median ${statistics.median(q['median'] for q in v):.3f}, "
              f"95th percentile ${statistics.median(q['p95'] for q in v):.3f}; worst minute ${max(q['max'] for q in v):.2f}")
    return 0


# ---------------------------------------------------------------- the 90% question
def geometry(a) -> int:
    d = candles(a.store, "5m")
    h, l, c, t, n = d["high"].to_numpy(), d["low"].to_numpy(), d["close"].to_numpy(), d.index, len(d)
    day = trading_day(t)

    def race(i, s, S, T, H=2016):
        j = slice(i + 1, min(n, i + 1 + H))
        up, dn = (h[j] >= c[i] + T, l[j] <= c[i] - S) if s == 1 else (l[j] <= c[i] - T, h[j] >= c[i] + S)
        u, v = (int(np.argmax(x)) if x.any() else 10 ** 9 for x in (up, dn))
        return None if u == v == 10 ** 9 else u < v                     # both in one bar = the stop
    for lo, hi in ((a.since, a.until), ("2026-09-28", a.until)):
        ix = np.flatnonzero((t >= lo) & (t < hi))[::3]
        print(f"{lo[:10]} to {hi[:10]}: an entry every 15 minutes, both directions, {2 * len(ix)} entries, +$10 against the stop, cost ${COST:.2f}")
        for S in (10, 13, 20, 30, 50, 75, 100):
            w = [(race(i, s, S, 10.0), day[i]) for i in ix for s in (1, -1)]
            k = pd.DataFrame([(q, float(x)) for x, q in w if x is not None]).groupby(0)[1].agg(["sum", "count"])
            rg = np.random.default_rng(20261221).integers(0, len(k), (4000, len(k)))
            bs = k["sum"].to_numpy()[rg].sum(1) / k["count"].to_numpy()[rg].sum(1)
            p, need = k["sum"].sum() / k["count"].sum(), (S + COST) / (S + 10)
            ev = (p * (10 - COST) - (1 - p) * (S + COST)) / (S + COST)
            print(f"  stop ${S:<3d} reached first {100 * p:.1f}% [{100 * np.percentile(bs, 2.5):.1f}, {100 * np.percentile(bs, 97.5):.1f}]; formula S / (S + 10) = "
                  f"{100 * S / (S + 10):.1f}%; needed {100 * need:.1f}%; {ev:+.3f} R; one loss = {(S + COST) / (10 - COST):.1f} wins; undecided {sum(x is None for x, _ in w)}")
    m, sd = 0.9 * (10 - COST) - 0.1 * (13 + COST), 0.0
    sd = math.sqrt(0.9 * (10 - COST) ** 2 + 0.1 * (13 + COST) ** 2 - m * m)
    print(f"a true 90% at a $13 stop and $10 target: ${m:.2f} a trade, standard deviation ${sd:.2f}, Sharpe {m / sd:.2f} a trade = {m / sd * math.sqrt(252):.1f} a year at one trade a day")
    for k in (13, 30, 60, 100):
        print(f"{k} wins in a row prove a true rate of at least {100 * 0.05 ** (1 / k):.0f}% (95% confidence); a true 90% gives such a run {100 * 0.9 ** k:.1f}% of the time")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("values", "sequence", "messages", "alerts", "revisions", "geometry", "ticks"))
    for x in ("payloads", "earlier", "store", "ledger", "log"):
        ap.add_argument("--" + x)
    ap.add_argument("--since", default="2026-12-04")
    ap.add_argument("--until", default="2026-12-18")
    a = ap.parse_args(argv)
    bad = globals()[a.cmd](a)
    if a.cmd in ("values", "sequence", "messages"):
        print("PASS" if not bad else f"FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
