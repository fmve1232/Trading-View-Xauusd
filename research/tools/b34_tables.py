"""Markdown tables from research/results/b34_<date>.json (arithmetic and formatting only; reads nothing else).

  python3 research/tools/b34_tables.py research/results/b34_2026-12-02.json > research/B34_TABLES.md
"""
import json
import sys

PARTS = ("development", "validation", "oos", "fresh")


def pct(x, d=1):
    return "—" if x is None else f"{100 * x:.{d}f}%"


def num(x, f="+.3f"):
    return "—" if x is None else format(x, f)


def ci(d, f="+.3f", k=1.0):
    if not d or "ci95" not in d:
        return "—"
    return f"{format(d['ci95'][0] * k, f)} to {format(d['ci95'][1] * k, f)}"


def unit_rows(r, keys, title):
    print(f"\n### {title}\n")
    print("| Unit | Part | Trades / month | Decided | TP-first (Wilson 95%) | SL-first | Neither | Matched random | TP-first − random, pts [95%] | p | Holm p | Net R [95%] | Net $ / trade | PF | MFE / MAE $ | Max DD $ | Verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k in keys:
        u = r["units"][k]
        for p in PARTS:
            x = u.get(p) or {}
            if not x.get("n"):
                print(f"| {k} | {p} | 0 | | | | | | | | | | | | | | |")
                continue
            w = x.get("wilson95") or [None, None]
            mr = x.get("minus_random") or {}
            nu = x.get("net_usd") or {}
            print(f"| {k} | {p} | {x['n']} ({x.get('per_month')}) | {x.get('decided')} | {pct(x.get('tp_first'))} ({pct(w[0], 0)}–{pct(w[1], 0)}) | "
                  f"{pct(x.get('sl_first'))} | {pct(x.get('neither_pct'), 2)} | {pct(x.get('random_rate'))} | "
                  f"{num((mr.get('mean') or 0) * 100 if mr else None, '+.1f')} [{ci(mr, '+.1f', 100)}] | {num(mr.get('p_le_0'), '.3f')} | "
                  f"{num(x.get('holm_p'), '.2f')} | {num((x.get('net_r') or {}).get('mean'))} [{ci(x.get('net_r'))}] | "
                  f"{num(nu.get('mean'), '+.0f')} | {num(nu.get('profit_factor'), '.2f')} | "
                  f"{num(x.get('mfe_mean_usd_oz'), '.2f')} / {num(x.get('mae_mean_usd_oz'), '.2f')} | {num(nu.get('max_dd'), '.0f')} | "
                  f"{r['verdicts'][k] if p == 'oos' else ''} |")


def main(path):
    r = json.load(open(path))
    print(f"data hash {r['data_hash']}, {r['bars']:,} bars {r['first']} .. {r['last']}; TP +$10 x s before SL -$13 x s; "
          f"geometric no-edge rate {r['geometry']['geometric_rate']:.4f}\n")
    prim = [k for k in r["units"] if "+" not in k]
    unit_rows(r, prim, "B. Primary units: mechanism x decision timeframe")
    unit_rows(r, [k for k in r["units"] if "+" in k], "B. Filtered units (M = 1h / 4h / daily trend agreement, O = news-proxy exclusion)")
    print("\n### 5m entries confirmed by their 15m bar (delayed entry) vs the same 5m signals entered at once\n")
    print("The immediate column takes only the signals whose 15m bar LATER closed in their direction: that selection uses "
          "information after the entry and is not tradable. It measures how much of the 15m bar's information is spent "
          "during the wait; the tradable comparison is the confirmed entry against the primary 5m unit.\n")
    print("| Mechanism | Confirmed oos: decided, TP-first, random, diff, net R | Immediate (hindsight subset) oos: same | Mean delay min | $ / oz given up |")
    print("|---|---|---|---|---|")
    for m, v in r["mtf_5m_with_15m"].items():
        f = lambda x: f"{x.get('decided')}, {pct(x.get('tp_first'))}, {pct(x.get('random_rate'))}, {num(((x.get('minus_random') or {}).get('mean') or 0) * 100, '+.1f')} pts, {num((x.get('net_r') or {}).get('mean'))}"
        print(f"| {m} | {f(v['confirmed']['oos'])} | {f(v['immediate_same_signals']['oos'])} | {num(v['delay_min_mean'], '.1f')} | {num(v['price_given_up_usd_oz_mean'], '+.2f')} |")
    M = r["models"]
    print(f"\n### C. Models (rows {M['rows']}, timeouts excluded {M['timeouts_excluded']}, scikit-learn {M['sklearn']})\n")
    print("| Model | Calibration | Partition | n | Brier | Brier, geometric constant | Skill [95%] | AUC | Calibration slope | ECE |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for nm, m in M["models"].items():
        for cal in ("raw", "platt", "isotonic"):
            for p in ("validation", "oos", "fresh"):
                e = m[cal].get(p) or {}
                if "geometric" not in e:
                    continue
                g = e["geometric"]
                print(f"| {nm} | {cal} | {p} | {e['n']} | {g['brier']:.4f} | {g['brier_ref']:.4f} | {g['skill']:+.4f} [{g['skill_ci95'][0]:+.4f}, {g['skill_ci95'][1]:+.4f}] | "
                      f"{num(e.get('auc'), '.3f')} | {num(e['calibration']['slope'], '.2f')} | {e['reliability']['ece']:.4f} |")
        dt = m["decision"]
        o = dt.get("oos") or {}
        print(f"| {nm} | decision | threshold {dt.get('threshold')} (validation net R {num(dt.get('validation_net_r'))}, n {dt.get('validation_n')}) | "
              f"oos n {o.get('n')} | TP-first {pct(o.get('tp_first'))} | random {pct(o.get('random_rate'))} | "
              f"diff {num(((o.get('minus_random') or {}).get('mean') or 0) * 100, '+.1f')} pts [{ci(o.get('minus_random'), '+.1f', 100)}] | net R {num((o.get('net_r') or {}).get('mean'))} [{ci(o.get('net_r'))}] | | {m['verdict']} |")
    print("\nWalk-forward (expanding window, Brier skill against the geometric constant):\n")
    print("| Test year | Train n | Test n | Test rate | Logistic skill [95%], AUC | Gradient boosting skill [95%], AUC |")
    print("|---|---|---|---|---|---|")
    for y, e in M["walk_forward"].items():
        f = lambda v: f"{v['skill']:+.4f} [{v['skill_ci95'][0]:+.4f}, {v['skill_ci95'][1]:+.4f}], {num(v.get('auc'), '.3f')}"
        print(f"| {y} | {e['train_n']} | {e['test_n']} | {pct(e['test_rate'])} | {f(e['logistic'])} | {f(e['gbm'])} |")
    print("\n### D. The Time Machine method on gold\n")
    print("| Entries | n decided | Realised TP-first | Mean P_TM | Brier | Brier, geometric | Skill [95%] | AUC | Slope / intercept | Verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for k, v in r["time_machine"].items():
        if not isinstance(v, dict) or "geometric" not in v:
            continue
        g = v["geometric"]
        print(f"| {k} | {v['n']} | {pct(v['rate'])} | {pct(v['mean_p_tm'])} | {g['brier']:.4f} | {g['brier_ref']:.4f} | {g['skill']:+.4f} [{g['skill_ci95'][0]:+.4f}, {g['skill_ci95'][1]:+.4f}] | "
              f"{num(v.get('auc'), '.3f')} | {v['calibration']['slope']:.2f} / {v['calibration']['intercept']:.2f} | {v['verdict']} |")
    for k, v in r["time_machine"].items():
        if isinstance(v, dict) and v.get("reliability"):
            print(f"\nReliability, {k}: " + "; ".join(f"{x['bin']}: n {x['n']}, mean P {x['mean_p']:.3f}, realised {x['freq']:.3f}" for x in v["reliability"]["rows"]))
    print("\n### E. The production engine's signals (store rebuild at web.10, decisions from 2026-09-10; descriptive)\n")
    print("| Timeframe | Trades | TP-first (Wilson 95%) | Matched random | Diff, pts [95%] | Net R [95%] | Net $ / trade |")
    print("|---|---|---|---|---|---|---|")
    for tf, v in (r.get("engine_signals") or {}).items():
        w = v.get("wilson95") or [None, None]
        mr = v.get("minus_random") or {}
        print(f"| {tf} | {v.get('n')} | {pct(v.get('tp_first'))} ({pct(w[0], 0)}–{pct(w[1], 0)}) | {pct(v.get('random_rate'))} | "
              f"{num((mr.get('mean') or 0) * 100, '+.1f')} [{ci(mr, '+.1f', 100)}] | {num((v.get('net_r') or {}).get('mean'))} [{ci(v.get('net_r'))}] | {num((v.get('net_usd') or {}).get('mean'), '+.0f')} |")


if __name__ == "__main__":
    main(sys.argv[1])
