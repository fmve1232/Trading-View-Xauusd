"""Mutation test of the chart's 4-hour high / low lines (operator 2026-12-17: "highlight the 4 hours market level, 4 hour
high and 4 hour low, with the bold dotted yellow line"): each mutant breaks one promise in site/app.js or site/style.css
on a scratch copy (the 4h grid, the complete candle, the first bar, the toggle, the bold dots, the axis labels, the
yellow in both themes), and tests/test_site_h4_levels.py must fail on it. A mutant that survives means that promise is not
really tested.

  python3 audit/tools/h4_levels_mutation.py

Standard library, pytest and node. Each scratch copy is made in a fresh temporary directory carrying a marker file, and
only a directory with that marker is ever deleted. Exit code 0 when every mutant is killed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".h4_levels_mutation_scratch"
SRC = {"app": open(os.path.join(ROOT, "site", "app.js"), encoding="utf-8").read(),
       "css": open(os.path.join(ROOT, "site", "style.css"), encoding="utf-8").read()}
FILE = {"app": "app.js", "css": "style.css"}
M = [("app", "/ 1000 + 7 * 3600) / 14400)", "/ 1000 + 6 * 3600) / 14400)", "grid off by an hour"),
     ("app", 'hourCycle: "h23"', 'hourCycle: "h24"', "midnight read as 24:00"),
     ("app", "if (bk >= open) continue;", "if (bk > open) continue;", "the forming candle counted"),
     ("app", "if (b === null) b = bk; else if (bk !== b) break;", "if (b === null) b = bk;", "candles merged"),
     ("app", "return k >= 0 && hi !== null", "return hi !== null", "a candle that may be partial used"),
     ("app", "(hi === null || h[k] >= hi)", "(hi === null || h[k] > hi)", "the line starts at the last equal high"),
     ("app", "const open = ny4hBucket(t[n - 1] + tfSec);", "const open = ny4hBucket(t[n - 1]);", "the last bar's candle taken as forming"),
     ("app", "if (S.toggles.h4lv === undefined) S.toggles.h4lv = true;", "", "off by default"),
     ("app", 'color: css("--lvl-4h"), dash: 3, w: 4,', 'color: css("--lvl-4h"), dash: 1, w: 1,', "thin small dots"),
     ("app", "    t0 = t[k];\n", "", "no first bar: the line starts off the chart"),
     ("app", "segs.push({ price, t0: q4.t0, name,", "segs.push({ price, t0: q4.th, name,", "the lines start where the extreme was made"),
     ("app", "segs.find((s) => !s.h4 && Math.abs", "segs.find((s) => Math.abs", "another level's label lands on the 4h line"),
     ("app", "if (!s.h4 || axP.some((p) => Math.abs(p - s.price) < 0.005)) continue;", "if (!s.h4) continue;", "two axis labels at one price"),
     ("app", 'ctx.setLineDash([]); ctx.lineCap = "butt";', "ctx.setLineDash([]);", "round caps leak into later drawing"),
     ("app", 'ctx.lineCap = g.dash === 3 ? "round" : "butt";', "", "square dashes, not dots"),
     ("css", "--lvl-4h: #ffd600;", "--lvl-4h: #f0b04a;", "orange like PDH, not yellow"),
     ("css", "--lvl-4h: #8f7200;", "--lvl-4h: #ffd600;", "light theme unreadable"),
     ("app", 'h4lv: [["--lvl-4h", "dotb"]]', 'h4lv: [["--lvl-4h", "dot"]]', "the key shows a thin dotted line")]


def run(f: str, a: str, b: str) -> bool:
    """True when the tests fail on the mutant (killed)."""
    t = tempfile.mkdtemp(prefix="h4mut_")
    open(os.path.join(t, MARK), "w").close()
    try:
        shutil.copytree(os.path.join(ROOT, "site"), os.path.join(t, "site"), ignore=shutil.ignore_patterns("data"))
        shutil.copytree(os.path.join(ROOT, "quantum"), os.path.join(t, "quantum"), ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(t, "tests"))
        shutil.copy(os.path.join(ROOT, "tests", "test_site_h4_levels.py"), os.path.join(t, "tests"))
        with open(os.path.join(t, "site", FILE[f]), "w", encoding="utf-8") as fh:
            fh.write(SRC[f].replace(a, b))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                            os.path.join(t, "tests", "test_site_h4_levels.py")], capture_output=True, text=True, cwd=t)
        return r.returncode != 0
    finally:
        if os.path.exists(os.path.join(t, MARK)):
            shutil.rmtree(t)


def main() -> int:
    killed = 0
    for f, a, b, name in M:
        if a not in SRC[f]:
            print(f"MISAIMED {name}: the original text is not in {FILE[f]}")
            return 2
        k = run(f, a, b)
        killed += k
        print("KILLED  " if k else "SURVIVED", name)
    print(f"{killed} of {len(M)} mutants killed")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
