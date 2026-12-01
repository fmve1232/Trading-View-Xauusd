"""Markdown tables from research/results/b32_<date>.json (arithmetic and formatting only; reads nothing else).

  python3 research/tools/b32_tables.py research/results/b32_2026-11-30.json
"""
import json
import sys


def pct(x):
    return "—" if x is None else f"{100 * x:.1f}%"


def num(x, f="+.3f"):
    return "—" if x is None else format(x, f)


def ci(d, scale=1.0, f="+.3f"):
    if not d or "ci95" not in d:
        return "—"
    return f"{format(d['ci95'][0] * scale, f)} to {format(d['ci95'][1] * scale, f)}"


def unit_row(name, p, x, T):
    t = x.get(f"T{T}")
    if not t or not t.get("decided"):
        return f"| {name} | {p} | {x.get('n_filled', 0)} | — | — | — | — | — | — | — |"
    w = t["wilson95"]
    return (f"| {name} | {p} | {x['n_filled']} ({x.get('per_month')}/mo) | {t['wins']}/{t['decided']} = {pct(t['rate'])} "
            f"({100 * w[0]:.1f}–{100 * w[1]:.1f}) | {pct(t['random_rate'])} | {num(t['minus_random'].get('mean'), '+.3f')} "
            f"[{ci(t['minus_random'])}] p {num(t['minus_random'].get('p_le_0'), '.3f')}"
            f"{' Holm ' + format(t['holm_p'], '.2f') if 'holm_p' in t else ''} | {num(t['gross_r'])} | "
            f"{num(t['net_r'].get('mean'))} [{ci(t['net_r'])}] | {t['max_dd_r']:.1f} | "
            f"{'—' if t['median_min_to_target'] is None else int(t['median_min_to_target'])} |")


def main(path):
    with open(path) as f:
        r = json.load(f)
    print(f"data hash {r['data_hash']}, {r['bars']} bars {r['first']} .. {r['last']}\n")
    for T in (10, 15, 20):
        print(f"\n### Units, +${T} before −$13\n")
        print("| Unit | Period | Fills | TP-first (Wilson 95%) | Matched random | TP-first − random [95%], p | Gross R | Net R [95%] | Max DD (R) | Median min to TP |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for u, uv in r["units"].items():
            for p in ("development", "validation", "oos"):
                print(unit_row(u, p, uv[p], T))
    print("\n### Verdicts\n")
    for k, v in r["verdicts"].items():
        if v != "NOT SUPPORTED":
            print(f"- {k}: {v}")
    print("(all others NOT SUPPORTED)")
    for T in (10, 15, 20):
        L = r["ladders"][f"T{T}"]["P"]
        print(f"\n### Ladder P (fitted probability), +${T}: dev decided {L['n_dev_decided']}, dev base rate {pct(L['base_rate_dev'])}, "
              f"OOF AUC {num(L['oof_auc'], '.3f')}, best OOF precision at n>=30: {L['best_oof_n30']}\n")
        print("| Level | Dev OOF n / precision | Validation n, rate (Wilson), random, net R | OOS n (per month), rate (Wilson), random, net R [95%] | Demonstrated |")
        print("|---|---|---|---|---|")
        for lv, row in L["levels"].items():
            if row.get("status"):
                print(f"| {pct(float(lv))} | {row['status']} | | | no |")
                continue
            v, o = row["validation"], row["oos"]
            def cell(q):
                if not q.get("decided"):
                    return f"{q.get('n_filled', 0)}, —"
                return (f"{q['decided']} ({q.get('per_month')}/mo), {pct(q['rate'])} ({100 * q['wilson95'][0]:.0f}–{100 * q['wilson95'][1]:.0f}), "
                        f"{pct(q['random_rate'])}, {num(q['net_r']['mean'])} [{ci(q['net_r'])}]")
            print(f"| {pct(float(lv))} | {row['dev_oof_n']} / {pct(row['dev_oof_precision'])} | {cell(v)} | {cell(o)} | {'YES' if row['DEMONSTRATED'] else 'no'} |")
        C = r["ladders"][f"T{T}"]["C"]
        print(f"\n### Ladder C (checklist count, no fitting), +${T}\n")
        print("| Count ≥ | Development | Validation | OOS |")
        print("|---|---|---|---|")
        for k, row in C.items():
            def c2(q):
                if not q.get("decided"):
                    return f"{q.get('n_filled', 0)} fills"
                return f"{q['decided']} ({q.get('per_month')}/mo): {pct(q['rate'])} vs {pct(q['random_rate'])} random, net {num(q['net_r']['mean'])}"
            print(f"| {k} | {c2(row['development'])} | {c2(row['validation'])} | {c2(row['oos'])} |")
    print("\n### Funnel (setups after repeats / one position)\n")
    for u, f in r["funnel"].items():
        print(f"- {u}: " + "; ".join(f"{p} {v['FILLED']} filled, {v['NOT FILLED']} unfilled, {v['STRUCTURE']} structure" for p, v in f.items()))


if __name__ == "__main__":
    main(sys.argv[1])
