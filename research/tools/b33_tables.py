"""Markdown tables from research/results/b33_<date>.json (arithmetic and formatting only; reads nothing else).

  python3 research/tools/b33_tables.py research/results/b33_2026-12-02.json
"""
import json
import sys


def pct(x, d=1):
    return "—" if x is None else f"{100 * x:.{d}f}%"


def num(x, f="+.3f"):
    return "—" if x is None else format(x, f)


def ci(d, f="+.3f"):
    return "—" if not d or "ci95" not in d else f"{format(d['ci95'][0], f)} to {format(d['ci95'][1], f)}"


def frontier(r):
    print("### A. No-edge frontier: TP +$10 against each stop, random hourly entries (both directions pooled)\n")
    print("| Stop | Partition | Entries | Decided | TP-first (Wilson 95%) | Geometric S/(T+S) | Timeouts | Gross $/oz | Cost $/oz | Net $/oz | Net break-even | Median min to TP |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = r["frontier"]["rows"]
    stops = sorted({x["stop"] for x in rows})
    for S in stops:
        for p in ("development", "validation", "holdout", "recent", "fresh"):
            rr = [x for x in rows if x["stop"] == S and x["part"] == p]
            if not rr:
                continue
            ent = sum(x["entries"] for x in rr)
            dec = sum(x["decided"] for x in rr)
            win = sum((x["tp_first"] or 0) * x["decided"] for x in rr)
            tmo = sum(x["timeouts"] for x in rr)
            g = sum(x["gross_usd_oz"] * x["entries"] for x in rr) / ent
            c = sum(x["cost_usd_oz"] * x["entries"] for x in rr) / ent
            n = sum(x["net_usd_oz"] * x["entries"] for x in rr) / ent
            be = (S + c) / (10 + S)
            mins = [x["median_min_to_tp"] for x in rr if x["median_min_to_tp"] is not None]
            from math import sqrt
            ph = win / dec if dec else None
            z = 1.959964
            lo = hi = None
            if dec:
                den = 1 + z * z / dec
                ctr = (ph + z * z / (2 * dec)) / den
                hw = z * sqrt(ph * (1 - ph) / dec + z * z / (4 * dec * dec)) / den
                lo, hi = ctr - hw, ctr + hw
            print(f"| ${S:g} | {p} | {ent:,} | {dec:,} | {pct(ph)} ({pct(lo)}–{pct(hi)}) | {pct(S / (10 + S))} | {tmo:,} | "
                  f"{g:+.2f} | {c:.2f} | {n:+.2f} | {pct(be)} | {('%.0f' % (sum(mins) / len(mins))) if mins else '—'} |")
    print("\nBy direction (all partitions):\n")
    print("| Stop | Direction | Decided | TP-first | Geometric |")
    print("|---|---|---|---|---|")
    for S in stops:
        for d in ("BUY", "SELL"):
            rr = [x for x in rows if x["stop"] == S and x["dir"] == d]
            dec = sum(x["decided"] for x in rr)
            win = sum((x["tp_first"] or 0) * x["decided"] for x in rr)
            print(f"| ${S:g} | {d} | {dec:,} | {pct(win / dec if dec else None)} | {pct(S / (10 + S))} |")


def units(r, sfx, title):
    print(f"\n### {title}\n")
    print("| Unit | Partition | Trades (per month) | Decided | TP-first (Wilson 95%) | SL-first | Matched random | TP-first − random [95%], p | Holm p | Net R [95%] | Net $/trade | Max DD $ | Median stop $ | Median lots | Median min to TP |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k, u in r["units"].items():
        is13 = "_13_" in k
        if is13 != (sfx == "_13"):
            continue
        for p in ("development", "validation", "oos", "fresh"):
            x = u.get(p) or {}
            if not x.get("n_filled"):
                print(f"| {k} | {p} | 0 | | | | | | | | | | | | |")
                continue
            w = x.get("wilson95") or [None, None]
            mr = x.get("minus_random") or {}
            nu = x.get("net_usd") or {}
            print(f"| {k} | {p} | {x['n_filled']} ({x.get('per_month')}) | {x.get('decided')} | {pct(x.get('tp_first'))} ({pct(w[0], 0)}–{pct(w[1], 0)}) | "
                  f"{pct(x.get('sl_first'))} | {pct(x.get('random_rate'))} | {num(mr.get('mean'))} [{ci(mr)}], p {num(mr.get('p_le_0'), '.3f')} | "
                  f"{num(x.get('holm_p'), '.2f')} | {num((x.get('net_r') or {}).get('mean'))} [{ci(x.get('net_r'))}] | "
                  f"{num(nu.get('mean'), '+.0f')} | {num(nu.get('max_dd'), '.0f')} | {num(x.get('median_stop_usd'), '.2f')} | "
                  f"{num(x.get('median_lots'), '.2f')} | {num(x.get('median_min_to_tp'), '.0f')} |")


def main(path):
    r = json.load(open(path))
    print(f"data hash {r['data_hash']}, {r['bars']:,} bars {r['first']} .. {r['last']}\n")
    print("### Data integrity\n")
    for k, v in r["integrity"].items():
        print(f"- **{k}**: " + ", ".join(f"{a} {b}" for a, b in v.items()))
    print()
    frontier(r)
    units(r, "", "B. Structural stops (beyond the setup's invalidation + 0.5 × s, $3–30), TP +$10, $650 sizing")
    units(r, "_13", "B2. B32's fixed stop (13 × s, structure check), TP +$10, $650 sizing, on clean data")
    print("\n### Verdicts\n")
    for k, v in r["verdicts"].items():
        print(f"- {k}: {v}")
    print("\n### Funnel\n")
    for k, v in r["funnel"].items():
        print(f"- {k}: " + ", ".join(f"{a} {b}" for a, b in v.items()))


if __name__ == "__main__":
    main(sys.argv[1])
