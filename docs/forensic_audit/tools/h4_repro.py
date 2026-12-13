"""Independent recomputation of the audit pack's H4 forward figures from the archived ledger entries (read-only)."""
import json, math, sys
import numpy as np
from collections import defaultdict
KEY = "1f88aad357497da4:4440d52587f5cc6b"
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z*z/n; c = (p + z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return c - h, c + h
def boot(r, rng, B=10000):
    idx = rng.integers(0, len(r), (B, len(r))); m = r[idx].mean(1); return np.percentile(m, [2.5, 97.5])
def day_boot(r, days, rng, B=10000):
    u = sorted(set(days)); g = defaultdict(list)
    for x, d in zip(r, days): g[d].append(x)
    S = np.array([sum(g[d]) for d in u]); N = np.array([len(g[d]) for d in u])
    idx = rng.integers(0, len(u), (B, len(u))); m = S[idx].sum(1) / N[idx].sum(1); return np.percentile(m, [2.5, 97.5])
for path, label in ((sys.argv[1], "5m H4"), (sys.argv[2], "1h H4")):
    a = json.load(open(path))
    for cut, name in (("2026-11-26T07:33:59", "pack cut 26 Nov 07:33"), ("9999", "whole life of the key")):
        t = [x for x in a if str(x.get("freeze_key", "")).startswith(KEY) and not x.get("open") and x["recorded_utc"] <= cut]
        r = np.array([x["r"] for x in t], float); days = [x["entry_time"][:10] for x in t]
        k = int((r > 0).sum()); lo, hi = wilson(k, len(r)); rng = np.random.default_rng(7)
        b = boot(r, rng); db = day_boot(r, days, np.random.default_rng(7))
        print(f"{label} | {name}: n {len(r)}, win {k} = {100*k/len(r):.1f}% [{100*lo:.1f}, {100*hi:.1f}], mean R {r.mean():+.3f} "
              f"trade-boot [{b[0]:+.3f}, {b[1]:+.3f}] day-boot [{db[0]:+.3f}, {db[1]:+.3f}] ({len(set(days))} days), sum R {r.sum():+.2f}, "
              f"recorded {t[0]['recorded_utc'][:16]} .. {t[-1]['recorded_utc'][:16]}")
