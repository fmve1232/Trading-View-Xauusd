"""Mutation test of quantum/research/qpee_cf1.py (QPEE-CF1, confirmation of the two leads): each mutation is applied to a
scratch copy of the repository and tests/test_qpee_cf1.py must fail on it. The repository itself is never edited.
RESEARCH ONLY.

  python3 audit/tools/mutation_qpee_cf1.py [scratch dir]          # 30 of 30 killed at commit time (21 Dec 2026; a first pass killed 27, and the three gaps it found were closed by tests before this count)
"""
import os
import shutil
import subprocess
import sys
import tempfile

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
M = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.mkdtemp(), "cf1mut")
PY = sys.executable
MUTS = [
 ("S2 without the sequence", 'if e["step"] == "S2" and k == "break" and e["cond"]]', 'if e["step"] == "S2" and k == "break"]'),
 ("S2 sweeps taken", 'if e["step"] == "S2" and k == "break" and e["cond"]]', 'if e["step"] == "S2" and e["cond"]]'),
 ("LEAD without PWH", 'if k == "break" and "PWH" in e["all_types"]]', 'if k == "break"]'),
 ("LEAD sweeps taken", 'if k == "break" and "PWH" in e["all_types"]]', 'if "PWH" in e["all_types"]]'),
 ("S2 decides at +15", 'RULES = {"S2-BR": 10.0, "LEAD": 15.0}', 'RULES = {"S2-BR": 15.0, "LEAD": 15.0}'),
 ("LEAD decides at +10", 'RULES = {"S2-BR": 10.0, "LEAD": 15.0}', 'RULES = {"S2-BR": 10.0, "LEAD": 10.0}'),
 ("no Holm", "for rule, p in zip(RULES, Q.holm(ps)):", "for rule, p in zip(RULES, ps):"),
 ("20 decided enough", "MIN_DECIDED, MIN_YEARS = 30, 4", "MIN_DECIDED, MIN_YEARS = 20, 4"),
 ("three years enough", "MIN_DECIDED, MIN_YEARS = 30, 4", "MIN_DECIDED, MIN_YEARS = 30, 3"),
 ("net R bound ignored", " and lo is not None and lo > 0", ""),
 ("crossed quotes allowed", '"ok": len(t) > 0 and crossed == 0', '"ok": len(t) > 0'),
 ("coverage line 95%", 'out = {"coverage_by_month": cov, "months_kept": sorted(m for m, v in cov.items() if v >= 0.99)',
  'out = {"coverage_by_month": cov, "months_kept": sorted(m for m, v in cov.items() if v >= 0.95)'),
 ("clock check ignored", 'out["checks"]["utc_dst"] = {"ok": bool(seen) and all(dst[lab] == want for lab, want in seen), **dst}',
  'out["checks"]["utc_dst"] = {"ok": True, **dst}'),
 ("December 2026 included", "YEARS_A, WARM, LAST_MONTH = (2020, 2026), 2019, 202611", "YEARS_A, WARM, LAST_MONTH = (2020, 2026), 2019, 202612"),
 ("uncovered months traded", 'elif f"{ym // 100}-{ym % 100:02d}" not in months:', "elif False:"),
 ("Part A without its gate", 'if not g.get("pass"):\n        raise LockedError("the Part A data gate', 'if False:\n        raise LockedError("the Part A data gate'),
 ("fill at the bar before", 'j = int(np.searchsorted(b5["t"], t_from_ms, side="left"))\n    if j >= len(b5["t"]):',
  'j = max(int(np.searchsorted(b5["t"], t_from_ms, side="left")) - 1, 0)\n    if j >= len(b5["t"]):'),
 ("no spread on the fill", 'return j, int(b5["t"][j]), float(b5["o"][j] + d * half_spread(b5["hour"][j], s))', 'return j, int(b5["t"][j]), float(b5["o"][j])'),
 ("exits read on mid", "hs = -d * half_spread(hr[k], s)", "hs = 0.0"),
 ("both counted as the target", 'if hit_s and hit_t:\n                res = ("AMBIGUOUS", int(t[k]), float(sl))',
  'if hit_s and hit_t:\n                res = ("WIN", int(t[k]), float(tp))'),
 ("gap filled at the stop", 'res = ("LOSS", int(t[k]), float(oo))', 'res = ("LOSS", int(t[k]), float(sl))'),
 ("no 24 h limit", "while k < len(t) and t[k] < t0 + HORIZON_MS:", "while k < len(t):"),
 ("control on the same day", '(b5["week"] == week) & (b5["tdate"] != tdate) & (dt <= span)', '(b5["week"] == week) & (dt <= span)'),
 ("control from any week", '(b5["week"] == week) & (b5["tdate"] != tdate) & (dt <= span)', '(b5["tdate"] != tdate) & (dt <= span)'),
 ("control within three hours", 'for span, status in ((60, "+-60"), (120, "+-120")):', 'for span, status in ((180, "+-60"), (120, "+-120")):'),
 ("weekend bars kept", 'df = df[(S.trading_date(df.index) + 3) % 7 < 5]\n', ""),
 ("read on one rule's count", "return all(counts.get(r, 0) >= MIN_DECIDED for r in RULES) or today >= B_DEADLINE",
  "return any(counts.get(r, 0) >= MIN_DECIDED for r in RULES) or today >= B_DEADLINE"),
 ("no deadline", "return all(counts.get(r, 0) >= MIN_DECIDED for r in RULES) or today >= B_DEADLINE",
  "return all(counts.get(r, 0) >= MIN_DECIDED for r in RULES)"),
 ("forward start ignored", 'return [x for x in rule_events(b15) if x[0]["t_bar"] >= start]', "return rule_events(b15)"),
 ("read-once lock removed", 'if a.cmd in ("part-a", "part-b") and a.out and os.path.exists(a.out):', "if False:"),
]
src = open(os.path.join(W, "quantum/research/qpee_cf1.py")).read()
shutil.rmtree(M, ignore_errors=True)
shutil.copytree(W, M, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx"))
tgt = os.path.join(M, "quantum/research/qpee_cf1.py")


def run():
    return subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_qpee_cf1.py"], cwd=M,
                          capture_output=True, text=True, timeout=900).returncode


open(tgt, "w").write(src)
print("baseline rc", run(), flush=True)
killed = 0
for name, a, b in MUTS:
    assert src.count(a) == 1, name
    open(tgt, "w").write(src.replace(a, b))
    rc = run()
    killed += rc != 0
    print(("KILLED  " if rc else "SURVIVED"), name, flush=True)
open(tgt, "w").write(src)
print(f"{killed} of {len(MUTS)} killed")
sys.exit(0 if killed == len(MUTS) else 1)
