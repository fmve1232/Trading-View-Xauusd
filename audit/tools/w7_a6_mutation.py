"""Mutation test of W7 amendment A6 (audit of 21 Dec 2026: record keeping of the sweep / breakout monitors, settled bars in
the per-trade diagnostics, the range reason in the daily report) against tests/test_w7_a6.py. Each mutation is applied to a
scratch copy (four at a time, one copy each); the repository itself is never edited.

  python3 audit/tools/w7_a6_mutation.py [scratch dir]
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from queue import Queue

W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
M = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.mkdtemp(), "a6mut")
MUTS = [
    ("quantum/breakouts.py", "limit 6 days", "RECORD_MAX_AGE_SEC = 5 * 86400", "RECORD_MAX_AGE_SEC = 6 * 86400"),
    ("quantum/breakouts.py", "limit 4 days", "RECORD_MAX_AGE_SEC = 5 * 86400", "RECORD_MAX_AGE_SEC = 4 * 86400"),
    ("quantum/breakouts.py", "breakouts have no age limit", 'if eid not in bk["events"] and t_now - ev["t_close"] > RECORD_MAX_AGE_SEC:', "if False:"),
    ("quantum/breakouts.py", "kept breakouts dropped too", 'if eid not in bk["events"] and t_now - ev["t_close"] > RECORD_MAX_AGE_SEC:', 'if t_now - ev["t_close"] > RECORD_MAX_AGE_SEC and not bk["events"].pop(eid, None):'),
    ("quantum/breakouts.py", "boundary second excluded", 't_now - ev["t_close"] > RECORD_MAX_AGE_SEC', 't_now - ev["t_close"] >= RECORD_MAX_AGE_SEC'),
    ("quantum/sweeps.py", "sweeps have no age limit", 'if rec is None and t_now - ev["t_close"] > B.RECORD_MAX_AGE_SEC:', "if False:"),
    ("quantum/sweeps.py", "known sweeps no longer followed", 'if rec is None and t_now - ev["t_close"] > B.RECORD_MAX_AGE_SEC:', 'if t_now - ev["t_close"] > B.RECORD_MAX_AGE_SEC:'),
    ("quantum/sweeps.py", "sweep boundary second excluded", 't_now - ev["t_close"] > B.RECORD_MAX_AGE_SEC', 't_now - ev["t_close"] >= B.RECORD_MAX_AGE_SEC'),
    ("quantum/sweeps.py", "late sweeps counted", '.get("SWEEP") != "LATE"}', '.get("SWEEP") != "NEVER"}'),
    ("quantum/sweeps.py", "only sent sweeps counted", '.get("SWEEP") != "LATE"}', '.get("SWEEP") == "SENT"}'),
    ("quantum/sweeps.py", "any late stage drops the sweep", '(r.get("phone") or {}).get("SWEEP") != "LATE"}', '"LATE" not in (r.get("phone") or {}).values()}'),
    ("quantum/trade_diag.py", "just-closed bars read", "now - SETTLE_SEC)", "now)"),
    ("quantum/trade_diag.py", "settle 10 minutes", "SETTLE_SEC = 900", "SETTLE_SEC = 600"),
    ("quantum/notify.py", "range still unclear", '("Range" if ranging else "?")', '"?"'),
    ("quantum/notify.py", "every unknown is a range", '("Range" if ranging else "?")', '"Range"'),
    ("quantum/notify.py", "range overrides known reasons", '("Range" if ranging else "?") if not gs', '("Range" if ranging else "?") if ranging or not gs'),
]


def run(d: str) -> int:
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", f"--basetemp={d}_tmp", "tests/test_w7_a6.py"],
                          cwd=d, capture_output=True, text=True, timeout=600, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")).returncode


def main() -> int:
    free: Queue = Queue()
    for k in range(4):
        d = f"{M}{k}"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(W, d, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "*.xlsx", "results"))
        free.put(d)
    d = free.get()
    base = run(d)
    free.put(d)
    print("baseline rc", base, flush=True)

    def one(m):
        rel, name, a, b = m
        d = free.get()
        p = os.path.join(d, rel)
        src = open(p).read()
        assert src.count(a) == 1, (name, src.count(a))
        try:
            open(p, "w").write(src.replace(a, b))
            return name, run(d) != 0
        finally:
            open(p, "w").write(src)
            free.put(d)

    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, MUTS))
    for name, k in res:
        print("KILLED  " if k else "SURVIVED", name)
    n = sum(k for _, k in res)
    print(f"{n} of {len(MUTS)} killed")
    return 0 if base == 0 and n == len(MUTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
