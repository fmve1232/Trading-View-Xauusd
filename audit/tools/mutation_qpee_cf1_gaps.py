"""Mutation test of quantum/research/qpee_cf1_gaps.py (QPEE-CF1 Part A data diagnosis after r1, counts only): each
mutation is applied to a scratch copy of the repository and tests/test_qpee_cf1_gaps.py must fail on it. The repository
itself is never edited. RESEARCH ONLY.

  python3 audit/tools/mutation_qpee_cf1_gaps.py [scratch dir]          # 15 of 15 killed at commit time (21 Dec 2026; a first pass killed 14, and the gap it found was closed by a test before this count)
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
src = open(os.path.join(W, "quantum/research/qpee_cf1_gaps.py")).read()
shutil.rmtree(M, ignore_errors=True)
shutil.copytree(W, M, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx"))
tgt = os.path.join(M, "quantum/research/qpee_cf1_gaps.py")


def run():
    return subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_qpee_cf1_gaps.py"], cwd=M,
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
