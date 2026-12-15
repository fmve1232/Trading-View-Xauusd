"""Mutation test of quantum/research/qpee_tf1.py (QPEE-TF1): each mutation is applied to a scratch copy of the
repository and tests/test_qpee_tf1.py must fail on it. The repository itself is never edited. RESEARCH ONLY.

  python3 audit/tools/mutation_qpee_tf1.py [scratch dir]          # 29 of 29 killed at commit time (14 Dec 2026)

An equivalent mutant tried first and replaced: `rule.fillna(True)` in keep(), because a comparison with NaN is already
False in pandas, so a MISSING feature says NO with or without that fillna.
"""
import os
import shutil
import subprocess
import sys
import tempfile

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
M = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.mkdtemp(), "tf1mut")
PY = sys.executable
MUTS = [
 ("zero tick loses direction", "s[1:] = np.sign(np.diff(mid)).astype(np.int8)\n    pos = np.where(s != 0, np.arange(n), -1)", "s[1:] = np.sign(np.diff(mid)).astype(np.int8)\n    return s\n    pos = np.where(s != 0, np.arange(n), -1)"),
 ("unclassed ticks counted up", "return np.where(last >= 0, s[np.maximum(last, 0)], 0).astype(np.int8)", "return np.where(last >= 0, s[np.maximum(last, 0)], 1).astype(np.int8)"),
 ("mid not rounded", "return np.round((np.asarray(bid, float) + np.asarray(ask, float)) / 2, 4)", "return (np.asarray(bid, float) + np.asarray(ask, float)) / 2"),
 ("look-ahead one minute", 'hi = int(np.searchsorted(t, t0 - BAR_MS, "left")), int(np.searchsorted(t, t0, "left"))', 'hi = int(np.searchsorted(t, t0 - BAR_MS, "left")), int(np.searchsorted(t, t0 + 60000, "left"))'),
 ("bar minimum 19", "MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 5, 5", "MIN_BAR, MIN_BEYOND, MIN_LAST = 19, 5, 5"),
 ("beyond minimum 4", "MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 5, 5", "MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 4, 5"),
 ("last minimum 4", "MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 5, 5", "MIN_BAR, MIN_BEYOND, MIN_LAST = 20, 5, 4"),
 ("Fw sign", "Fw=-d * (ub - nb) / (ub + nb)", "Fw=d * (ub - nb) / (ub + nb)"),
 ("Fd sign", '"Fd": d * (up - dn) / (up + dn)', '"Fd": (up - dn) / (up + dn)'),
 ("Fl sign", "Fl=d * (ul - nl) / (ul + nl)", "Fl=-d * (ul - nl) / (ul + nl)"),
 ("at the level counts as beyond", "_flow(db, side * (mb - round(float(level), 4)) > 0)", "_flow(db, side * (mb - round(float(level), 4)) >= 0)"),
 ("last window = whole bar", "_flow(db, tb >= t0 - LAST_MS)", "_flow(db, tb >= t0 - BAR_MS)"),
 ("N window 21", "N_WINDOW, N_MIN_DAYS = 20, 10", "N_WINDOW, N_MIN_DAYS = 21, 10"),
 ("N minimum 9 days", "N_WINDOW, N_MIN_DAYS = 20, 10", "N_WINDOW, N_MIN_DAYS = 20, 9"),
 ("N includes the event day", 'prev = days[max(0, i - N_WINDOW):i]', 'prev = days[max(0, i - N_WINDOW + 1):i + 1]'),
 ("N counts days without ticks", 'v = [classed[td][f["slot"]] for td in prev if ticks[td][f["slot"]] > 0]', 'v = [classed[td][f["slot"]] for td in prev]'),
 ("N from all ticks", 'f["N"] = f["bar_classed"] / med if med else None', 'f["N"] = f.get("bar_ticks", f["bar_classed"] + 1) / med if med else None'),
 ("slot on UTC clock", 'return int(pd.Timestamp(int(t_ms), unit="ms", tz="UTC").tz_convert(S.NY).utcoffset().total_seconds() * 1000)', 'return 0'),
 ("day starts at 18:00", "s = (d - pd.Timedelta(hours=7)).tz_localize(S.NY).tz_convert(\"UTC\")", "s = (d - pd.Timedelta(hours=6)).tz_localize(S.NY).tz_convert(\"UTC\")"),
 ("missing read as positive", 'fd, fw, fl, nn = (pd.to_numeric(g[c], errors="coerce") for c in FEATS)', 'fd, fw, fl, nn = (pd.to_numeric(g[c], errors="coerce").fillna(1.5) for c in FEATS)'),
 ("TF-B2 or", '"TF-B2": (fd > 0) & (nn > 1)', '"TF-B2": (fd > 0) | (nn > 1)'),
 ("TF-S1 reads Fl", '"TF-S1": fw > 0', '"TF-S1": fl > 0'),
 ("no Holm", "for name, p in zip(FILTERS, Q.holm(ps)):", "for name, p in zip(FILTERS, ps):"),
 ("300 -> 30", "MIN_DECIDED_PASS = 300", "MIN_DECIDED_PASS = 30"),
 ("net R bound ignored", "and lo is not None and lo > 0", ""),
 ("kept and dropped swapped", "return Q.boot_diff(a[\"win\"].to_numpy(float), a[\"day\"].to_numpy(), b[\"win\"].to_numpy(float), b[\"day\"].to_numpy(),", "return Q.boot_diff(b[\"win\"].to_numpy(float), b[\"day\"].to_numpy(), a[\"win\"].to_numpy(float), a[\"day\"].to_numpy(),"),
 ("excluded events kept", 'if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]:\n            by_day', 'if years[0] <= ev["t_bar"].year <= years[1]:\n            by_day'),
 ("decides at +15", "T_DECIDE = 10.0", "T_DECIDE = 15.0"),
 ("read-once lock removed", "    if os.path.exists(a.out):\n        raise LockedError", "    if False:\n        raise LockedError"),
]
src = open(os.path.join(W, "quantum/research/qpee_tf1.py")).read()
shutil.rmtree(M, ignore_errors=True)
shutil.copytree(W, M, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx"))
tgt = os.path.join(M, "quantum/research/qpee_tf1.py")
def run():
    return subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_qpee_tf1.py"], cwd=M,
                          capture_output=True, text=True, timeout=900).returncode
open(tgt, "w").write(src); print("baseline rc", run(), flush=True)
killed = 0
for name, a, b in MUTS:
    assert src.count(a) == 1, name
    open(tgt, "w").write(src.replace(a, b)); rc = run()
    killed += rc != 0; print(("KILLED  " if rc else "SURVIVED"), name, flush=True)
open(tgt, "w").write(src)
print(f"{killed} of {len(MUTS)} killed")
sys.exit(0 if killed == len(MUTS) else 1)
