"""Mutation test of B31b-W7 amendment A5 (operator 2026-12-20: alerts on every sweep or breakout of the previous / current
day, session, week and month highs and lows; "also consider the session low and high as well"): each mutant breaks one
promise of the A5 code in quantum/breakouts.py or quantum/sweeps.py on a scratch copy (complete months only, the month
rollover, the previous month's key, the 4-hour / 1-hour current-day rule, the first-reaching bar, the partial first run,
session levels only in their session and only up to 1h, the original reference kept, the room check on original levels,
the rank below the originals, the a5 tag, the split sweep record), and tests/test_breakouts_a5.py must fail on it. A
mutant that survives means that promise is not really tested.

  python3 audit/tools/a5_levels_mutation.py

Standard library and the repository's Python environment (pytest, numpy, pandas). Each scratch copy is made in a fresh
temporary directory carrying a marker file, and only a directory with that marker is ever deleted. Exit code 0 when
every mutant is killed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".a5_levels_mutation_scratch"
FILES = ("breakouts.py", "sweeps.py")
SRC = {f: open(os.path.join(ROOT, "quantum", f), encoding="utf-8").read() for f in FILES}
M = [("breakouts.py", "    for k in keys[1:-1]:", "    for k in keys[:-1]:", "a partial first month counted"),
     ("breakouts.py", "    for k in keys[1:-1]:", "    for k in keys[1:]:", "an unfinished month counted"),
     ("breakouts.py", "    td = pd.DatetimeIndex(cal[\"trading_date\"])\n    mk = np.asarray(td.year * 100 + td.month, np.int64)\n    keys",
      "    td = pd.DatetimeIndex(pd.to_datetime(np.asarray(b[\"t\"], np.int64), unit=\"s\", utc=True)).tz_localize(None)\n    mk = np.asarray(td.year * 100 + td.month, np.int64)\n    keys",
      "month by UTC date, not the New York 17:00 trading date"),
     ("breakouts.py", "    prev = np.where(mk % 100 == 1, mk - 100 + 11, mk - 1)", "    prev = mk", "the current month used as the previous one"),
     ("breakouts.py", "CD_DAY_SEC, SO_FAR_AGE_SEC = 4 * 3600, 3600", "CD_DAY_SEC, SO_FAR_AGE_SEC = 3 * 3600, 3600", "3 h of the day instead of 4"),
     ("breakouts.py", "CD_DAY_SEC, SO_FAR_AGE_SEC = 4 * 3600, 3600", "CD_DAY_SEC, SO_FAR_AGE_SEC = 4 * 3600, 2700", "extreme 45 min old instead of 1 h"),
     ("breakouts.py", "        if np.isfinite(h[i]) and (xh is None or h[i] > xh[0]):", "        if np.isfinite(h[i]) and (xh is None or h[i] >= xh[0]):",
      "the last bar reaching the high, not the first"),
     ("breakouts.py", "            start, xh, xl = (None if i == 0 else int(t[i])), None, None", "            start, xh, xl = int(t[i]), None, None",
      "a run cut by the first bar treated as complete"),
     ("breakouts.py", "        if i == 0 or not member[i - 1] or group[i] != group[i - 1]:", "        if i == 0 or not member[i - 1]:",
      "the day so far not reset at the New York 17:00 rollover"),
     ("breakouts.py", "        if sec <= SESSION_TF_MAX:", "        if True:", "session-so-far levels on 4h bars"),
     ("breakouts.py", "            ref = min(orig or crossed, key=", "            ref = min(crossed, key=", "an added level takes the reference"),
     ("breakouts.py", "            beyond = sorted({round(x[1], 2) for x in cand if x[2] not in used and x[0] not in A5",
      "            beyond = sorted({round(x[1], 2) for x in cand if x[2] not in used", "the room check reads added levels"),
     ("breakouts.py", "\"SW\": 2, \"PM\": 1, \"CD\": 1,", "\"SW\": 2, \"PM\": 8, \"CD\": 1,", "previous month ranked above the originals"),
     ("breakouts.py", "\"beyond\": beyond[:BEYOND_KEEP], \"a5\": not orig})", "\"beyond\": beyond[:BEYOND_KEEP], \"a5\": False})", "added events not tagged"),
     ("sweeps.py", "\"a5\": all(x[1] in B.A5 for x in hits)})", "\"a5\": any(x[1] in B.A5 for x in hits)})", "original sweeps tagged as added"),
     ("sweeps.py", "        rows = [r for r in recs.values() if bool(r.get(\"a5\")) == (tf == \"A5\") and tf in (\"ALL\", \"A5\", r[\"ref_tf\"])]",
      "        rows = [r for r in recs.values() if tf in (\"ALL\", \"A5\", r[\"ref_tf\"])]", "the record mixes added levels into the originals")]


def run(f: str, a: str, b: str) -> bool:
    """True when the tests fail on the mutant (killed)."""
    t = tempfile.mkdtemp(prefix="a5mut_")
    open(os.path.join(t, MARK), "w").close()
    try:
        shutil.copytree(os.path.join(ROOT, "quantum"), os.path.join(t, "quantum"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(t, "tests"))
        shutil.copy(os.path.join(ROOT, "tests", "test_breakouts_a5.py"), os.path.join(t, "tests"))
        with open(os.path.join(t, "quantum", f), "w", encoding="utf-8") as fh:
            fh.write(SRC[f].replace(a, b, 1))
        env = {**os.environ, "PYTHONPATH": t}
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                            os.path.join(t, "tests", "test_breakouts_a5.py")], capture_output=True, text=True, timeout=600,
                           cwd=t, env=env)
        return r.returncode != 0
    finally:
        if os.path.exists(os.path.join(t, MARK)):
            shutil.rmtree(t)


def main() -> int:
    killed = 0
    for f, a, b, name in M:
        if a not in SRC[f]:
            print(f"MISAIMED {name}: the original text is not in quantum/{f}")
            return 2
        k = run(f, a, b)
        killed += k
        print("KILLED  " if k else "SURVIVED", name)
    print(f"{killed} of {len(M)} mutants killed")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
