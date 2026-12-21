"""Mutation test of quantum/research/qpee_cf1_gaps.py (QPEE-CF1 Part A data diagnosis after r1, counts only) and of its
document generator quantum/research/qpee_cf1_gaps_report.py (the bound): each mutation is applied to a scratch copy of
the repository and the module's test file (tests/test_qpee_cf1_gaps.py, tests/test_qpee_cf1_gaps_report.py) must fail
on it. The repository
itself is never edited. RESEARCH ONLY.

  python3 audit/tools/mutation_qpee_cf1_gaps.py [scratch dir]          # 27 of 27 killed (21 Dec 2026): the diagnosis 15 of 15 when committed before its run (a first pass killed 14; the gap was closed by a test), the bound 12 of 12 (a first pass reported 10: one same-size mutant read a stale .pyc, now prevented; the net R line had no test, now added)
"""
import os
import shutil
import subprocess
import sys
import tempfile

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
M = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.mkdtemp(), "cf1gapmut")
PY = sys.executable
MUTS = [
 ("an empty hour file counts as ticks", "os.path.exists(p) and os.path.getsize(p) > 0", "os.path.exists(p)"),
 ("hours with ticks counted as missing", 'no = g.index[~g["ticks"].to_numpy()]', 'no = g.index[g["ticks"].to_numpy()]'),
 ("share of all hours not of the month", '"share": round(float(g["ticks"].mean()), 4)', '"share": round(float(ht["ticks"].mean()), 4)'),
 ("horizon 12 h", "HORIZON_H = 24", "HORIZON_H = 12"),
 ("window from the next hour", "lo = t_close.floor(\"h\")", "lo = t_close.ceil(\"h\")"),
 ("gap hours counted as ticks", 'return int((~g["ticks"].to_numpy()).sum())', 'return int((g["ticks"].to_numpy()).sum())'),
 ("bucket 2 merged into 3-5", 'return str(n) if n <= 2 else ("3-5" if n <= 5 else "6+")', 'return str(n) if n <= 1 else ("3-5" if n <= 5 else "6+")'),
 ("excluded events counted as included", '            if e["excluded"]:\n                m["excluded_by_reason"]', '            if False:\n                m["excluded_by_reason"]'),
 ("gap measured from the bar's open", 'pd.Timestamp(e["t_bar"]) + pd.Timedelta(minutes=15)', 'pd.Timestamp(e["t_bar"])'),
 ("gate months ignored", '    C.mark_out_of_scope(events, set(g["months_kept"]))\n', ""),
 ("warm-up year dropped", "years = [C.WARM] + list(range(C.YEARS_A[0], C.YEARS_A[1] + 1))", "years = list(range(C.YEARS_A[0], C.YEARS_A[1] + 1))"),
 ("input hash not compared", '"input_sha256": res["input_sha256"] == pa.get("input_sha256")', '"input_sha256": True'),
 ("Part A included count from all events", '[res["events"][r]["included"], ev[r]["events"] - ev[r]["excluded"]]',
  '[res["events"][r]["included"], ev[r]["events"]]'),
 ("mismatch not reported", "        return 4\n", "        return 0\n"),
 ("cache inside the repository allowed", 'raise SystemExit("the tick cache must stay OUTSIDE the repository")', "pass"),
]
MUTS_R = [                                    # quantum/research/qpee_cf1_gaps_report.py: the bound and the document
 ("short line at 95%", "SHORT = 0.88", "SHORT = 0.95"),
 ("2 hours counted as near", 'NEAR = ("3-5", "6+")', 'NEAR = ("2", "3-5", "6+")'),
 ("near events never added", "            k += sum(", "            k += 0 * sum("),
 ("wins removed first", "r, w = min(k, lo_y), k - min(k, lo_y)", "w, r = min(k, d_y - lo_y), k - min(k, d_y - lo_y)"),
 ("a removed loss not added back", "r_sum += r * 1.0 - w * (T / SL_S)", "r_sum += -w * (T / SL_S)"),
 ("lift not moved by the removed events", "l_sum += r * c - w * (1 - c)", "l_sum += 0.0"),
 ("intervals not widened", "se_l2, se_r2 = se_l * math.sqrt(l_n / n_l), se_r * math.sqrt(r_n / n_r)", "se_l2, se_r2 = se_l, se_r"),
 ("no Holm", "run = max(run, min(1.0, p * (len(ps) - i)))", "run = p"),
 ("net R bound ignored", ' and b["net_r_lo"] > 0', ""),
 ("removed not capped at the year's trades", "        k = min(k, d_y)\n", ""),
 ("decided count not reduced", "n_l, n_r, n_d = l_n - k_tot, r_n - k_tot, D - k_tot", "n_l, n_r, n_d = l_n - k_tot, r_n - k_tot, D"),
 ("a mismatch with Part A hidden", "{'' if x['equal'] else ', DIFFERENT'}", "{''}"),
]
shutil.rmtree(M, ignore_errors=True)
shutil.copytree(W, M, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx"))
killed = total = 0
for rel, test, muts in (("quantum/research/qpee_cf1_gaps.py", "tests/test_qpee_cf1_gaps.py", MUTS),
                        ("quantum/research/qpee_cf1_gaps_report.py", "tests/test_qpee_cf1_gaps_report.py", MUTS_R)):
    src = open(os.path.join(W, rel)).read()
    tgt = os.path.join(M, rel)

    def run():
        return subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", test], cwd=M,
                              capture_output=True, text=True, timeout=900,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")).returncode   # no stale .pyc of a same-size mutant

    open(tgt, "w").write(src)
    print(rel, "baseline rc", run(), flush=True)
    for name, a, b in muts:
        assert src.count(a) == 1, name
        open(tgt, "w").write(src.replace(a, b))
        rc = run()
        killed += rc != 0
        total += 1
        print(("KILLED  " if rc else "SURVIVED"), name, flush=True)
    open(tgt, "w").write(src)
print(f"{killed} of {total} killed")
sys.exit(0 if killed == total else 1)
