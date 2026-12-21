"""Mutation test of quantum/research/qpee_sq1.py (QPEE-SQ1, the day's sequence): each mutation is applied to a scratch
copy of the repository and tests/test_qpee_sq1.py must fail on it. The repository itself is never edited. RESEARCH ONLY.

  python3 audit/tools/mutation_qpee_sq1.py [scratch dir]          # 31 of 31 killed at commit time (21 Dec 2026)

Not mutated, with the reason: the reset of a session run on a bar outside it (the next run's start resets it anyway,
so removing it changes nothing); the 2009 'month_not_covered' exclusion (exercised only by a run on 2009 ticks).
"""
import os
import shutil
import subprocess
import sys
import tempfile

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
M = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.mkdtemp(), "sq1mut")
PY = sys.executable
MUTS = [
 ("middle half widened", "MID = (0.25, 0.75)", "MID = (0.2, 0.8)"),
 ("middle half bounds excluded", "return MID[0] <= p <= MID[1], p", "return MID[0] < p < MID[1], p"),
 ("beyond both counted as a touch", 'if up and dn:\n            return "both", int(i), 0', 'if False:\n            return "both", int(i), 0'),
 ("at the level is a sweep", '("break" if x > 0 else "sweep" if x < 0 else "at")', '("break" if x > 0 else "sweep")'),
 ("low side ignored", "up, dn = h[i] > hi, l[i] < lo", "up, dn = h[i] > hi, False"),
 ("chain continues after an untyped S1", 's1_typed = s1 is not None and s1[0] in ("sweep", "break")', 's1_typed = s1 is not None'),
 ("Asia cut-off strict", "s1_asia = s1_typed and end_ms[s1[1]] <= day_07", "s1_asia = s1_typed and end_ms[s1[1]] < day_07"),
 ("Asia from 21 UTC", "asia = idx[(hr[idx] >= 22) | (hr[idx] < ASIA_END_H)]", "asia = idx[(hr[idx] >= 21) | (hr[idx] < ASIA_END_H)]"),
 ("London from 08 UTC", "ASIA_END_H, LON, NY = 7, (7, 12), (12, 20)", "ASIA_END_H, LON, NY = 7, (8, 12), (12, 20)"),
 ("London ends at 11 UTC", "ASIA_END_H, LON, NY = 7, (7, 12), (12, 20)", "ASIA_END_H, LON, NY = 7, (7, 11), (12, 20)"),
 ("New York from 13 UTC", "ASIA_END_H, LON, NY = 7, (7, 12), (12, 20)", "ASIA_END_H, LON, NY = 7, (7, 12), (13, 20)"),
 ("New York to 21 UTC", "ASIA_END_H, LON, NY = 7, (7, 12), (12, 20)", "ASIA_END_H, LON, NY = 7, (7, 12), (12, 21)"),
 ("S1 ignores C1", 'out.append(event(i, side, st, pdh if side == 1 else pdl, "PDH" if side == 1 else "PDL", "S1", c1, c1, p))',
  'out.append(event(i, side, st, pdh if side == 1 else pdl, "PDH" if side == 1 else "PDL", "S1", True, c1, p))'),
 ("S2 without the S1-in-Asia rule", "s2_cond = s2_typed and c1 and s1_asia", "s2_cond = s2_typed and c1"),
 ("S3 conditioned on C1 only", 'out.append(event(i, side, st, lvl, "LOH" if side == 1 else "LOL", "S3", s2_cond, c1, p))',
  'out.append(event(i, side, st, lvl, "LOH" if side == 1 else "LOL", "S3", c1, c1, p))'),
 ("Asia low read as high", 'lvl = float(h[asia].max()) if side == 1 else float(l[asia].min())',
  'lvl = float(h[asia].max()) if side == 1 else float(h[asia].max())'),
 ("sweeps entered as breakouts", 'ENTRY = {"sweep": "R1", "break": "E0"}', 'ENTRY = {"sweep": "E0", "break": "E0"}'),
 ("breakout stop 12 s", "sl = px - d * L.SL_S * s", "sl = px - d * 12.0 * s"),
 ("excluded events traded", 'if not ev["excluded"] and years[0] <= ev["t_bar"].year <= years[1]', 'if years[0] <= ev["t_bar"].year <= years[1]'),
 ("no Holm", "for key, p in zip(keys, Q.holm(ps)):", "for key, p in zip(keys, ps):"),
 ("development minimum 30", 'MIN_DECIDED = {"development": 100, "test": 30}', 'MIN_DECIDED = {"development": 30, "test": 30}'),
 ("net R bound ignored", "and lo is not None and lo > 0", ""),
 ("test reads every candidate", "        if only is not None and key not in only:\n            continue\n", ""),
 ("decides at +15", "DECIDE_T = 10.0", "DECIDE_T = 15.0"),
 ("sequence effect reversed", 'out[name] = Q.boot_diff(ya[ma], a["day"].to_numpy()[ma], yb[mb], b["day"].to_numpy()[mb], seed=SEED)',
  'out[name] = Q.boot_diff(yb[mb], b["day"].to_numpy()[mb], ya[ma], a["day"].to_numpy()[ma], seed=SEED)'),
 ("2009 opens without a development pass", '        if not only:\n            raise LockedError("no candidate passed', '        if False:\n            raise LockedError("no candidate passed'),
 ("2009 opens without the gate", '        if not g.get("pass"):', '        if False:'),
 ("crossed quotes allowed", '"ok": len(t) > 0 and crossed == 0', '"ok": len(t) > 0'),
 ("winter clock check loosened", 'dst.get("ny_winter") == 22', 'dst.get("ny_winter") in (21, 22)'),
 ("coverage line 95%", "months = sorted(m for m, v in cov.items() if v >= 0.99)", "months = sorted(m for m, v in cov.items() if v >= 0.95)"),
 ("read-once lock removed", 'if a.cmd in ("develop", "test") and os.path.exists(a.out):', 'if False:'),
]
src = open(os.path.join(W, "quantum/research/qpee_sq1.py")).read()
shutil.rmtree(M, ignore_errors=True)
shutil.copytree(W, M, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx"))
tgt = os.path.join(M, "quantum/research/qpee_sq1.py")


def run():
    return subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_qpee_sq1.py"], cwd=M,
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
