"""Mutation test of site/sw.js (the installable app's service worker): each mutant breaks one rule on a scratch copy of
the repository, and tests/pwa.test.mjs must fail on it. A mutant that survives means the rule is not really tested.

  python3 audit/tools/pwa_mutation.py [--out evidence.json]

Standard library and node only. The scratch copy is made in a fresh temporary directory carrying a marker file, and only
a directory with that marker is ever deleted."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".pwa_mutation_scratch"
SW = "site/sw.js"

MUTANTS = [
    ("data/ answered by the worker", 'startsWith("data/")', 'startsWith("no-such-dir/")'),
    ("other sites answered by the worker", "if (url.origin !== self.location.origin) return true;", ""),
    ("non-GET answered by the worker", 'if (req.method !== "GET") return true;', ""),
    ("paths outside the app answered", "if (!url.pathname.startsWith(scopePath)) return true;", ""),
    ("cache first instead of network first", "    fetch(req)\n      .then((res) => {",
     "    caches.match(req).then((h) => h || fetch(req))\n      .then((res) => {"),
    ("error pages stored over the good copy", "if (res.ok && res.type === \"basic\")", "if (res.type === \"basic\")"),
    ("offline fallback removed", ".catch(() => offline(req, scope))", ".catch(() => Response.error())"),
    ("navigation fallback removed", 'req.mode === "navigate"', 'req.mode === "never"'),
    ("old caches kept on activate", "keys.filter((k) => k !== SHELL)", "keys.filter(() => false)"),
    ("install precache removed", 'c.add(new Request("./", { cache: "reload" }))', "undefined"),
]


def run_tests(root: str) -> bool:
    r = subprocess.run(["node", "--test", os.path.join(root, "tests", "pwa.test.mjs")], capture_output=True, text=True,
                       timeout=120, check=False)
    return r.returncode == 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if shutil.which("node") is None:
        print("NOT RUN: node is not installed")
        return 2
    base = tempfile.mkdtemp(prefix="pwa-mut-")
    open(os.path.join(base, MARK), "w").close()
    try:
        work = os.path.join(base, "repo")
        os.makedirs(os.path.join(work, "site"))
        os.makedirs(os.path.join(work, "tests"))
        shutil.copy(os.path.join(ROOT, SW), os.path.join(work, SW))
        shutil.copy(os.path.join(ROOT, "tests", "pwa.test.mjs"), os.path.join(work, "tests", "pwa.test.mjs"))
        with open(os.path.join(ROOT, SW), encoding="utf-8") as f:
            orig = f.read()
        rows = [{"mutant": "none (original)", "tests_pass": run_tests(work)}]
        for name, old, new in MUTANTS:
            if orig.count(old) != 1:
                rows.append({"mutant": name, "error": "pattern not found exactly once"})
                continue
            with open(os.path.join(work, SW), "w", encoding="utf-8") as f:
                f.write(orig.replace(old, new))
            rows.append({"mutant": name, "killed": not run_tests(work)})
        with open(os.path.join(work, SW), "w", encoding="utf-8") as f:
            f.write(orig)
    finally:
        if os.path.isfile(os.path.join(base, MARK)) and os.path.realpath(base).startswith(os.path.realpath(tempfile.gettempdir())):
            shutil.rmtree(base)
    killed = sum(1 for r in rows if r.get("killed"))
    n = len(MUTANTS)
    out = {"tool": "audit/tools/pwa_mutation.py", "target": SW, "original_passes": rows[0]["tests_pass"],
           "killed": killed, "mutants": n, "rows": rows}
    txt = json.dumps(out, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(txt + "\n")
    print(txt)
    return 0 if rows[0]["tests_pass"] and killed == n else 1


if __name__ == "__main__":
    sys.exit(main())
