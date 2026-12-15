"""Mutation test of the quantum design layer in site/style.css (operator 2026-12-15: "Improve website without compromising
on features"): each mutant breaks one promise of the layer on a scratch copy, and tests/test_site_quantum.py must fail on
it. A mutant that survives means that promise is not really tested.

  python3 audit/tools/quantum_mutation.py

Standard library and pytest only. Each scratch copy is made in a fresh temporary directory carrying a marker file, and
only a directory with that marker is ever deleted. Exit code 0 when every mutant is killed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".quantum_mutation_scratch"
css = open(os.path.join(ROOT, "site", "style.css"), encoding="utf-8").read()
L = "/* ═══ Phone sizes inside the web view"
M = [
    ("body attachment scroll", "background-attachment: fixed; }", "background-attachment: scroll; }"),
    ("rule inside the right panel", L, ".rpanel .x { color: red; }\n" + L),
    ("rule inside the terminal", L, ".terminal .toolbar { color: red; }\n" + L),
    ("terminal frame gets padding", ".terminal { border-radius:", ".terminal { padding: 2px; border-radius:"),
    ("endless pulse back", "  box-shadow: 0 0 8px currentColor; }", "  box-shadow: 0 0 8px currentColor; animation: q-breathe 2.4s ease-in-out infinite; }\n@keyframes q-breathe { 50% { opacity: .35; } }"),
    ("reduced motion drops skeleton", "  .layout .spinner { animation: none; }\n", ""),
    ("dark dim back to root value", ":is(.layout, #tabs, .tab, footer) { --dim: #7d879a; }", ":is(.layout, #tabs, .tab, footer) { --dim: #737d8f; }"),
    ("light accent not lifted", ':root[data-theme="light"] :is(.layout, #tabs, .tab, footer) { --dim: #687182; --accent: #946900; }', ':root[data-theme="light"] :is(.layout, #tabs, .tab, footer) { --dim: #687182; --accent: #9a6d00; }'),
    ("system light differs", '  :root:not([data-theme="dark"]) :is(.layout, #tabs, .tab, footer) { --dim: #687182; --accent: #946900; }', '  :root:not([data-theme="dark"]) :is(.layout, #tabs, .tab, footer) { --dim: #6b7484; --accent: #946900; }'),
    ("root chart token redefined", "  --q-bg: #070a10;", "  --q-bg: #070a10; --bull: #00ff00;"),
    ("token lift outside scope", L, "html { --dim: #7d879a; }\n" + L),
    ("cyan text", L, ".layout .k { color: var(--q-cyan); }\n" + L),
    ("fixed pseudo layer back", L, "body::before { content: ''; position: fixed; inset: 0; }\n" + L),
    ("light surface too pale for dim", "--q-surface-2: #f7f9fc; --q-border: rgba(15, 23, 42, 0.1);\n  --q-border-hi", "--q-surface-2: #e9edf3; --q-border: rgba(15, 23, 42, 0.1);\n  --q-border-hi"),
]


def main() -> int:
    killed = 0
    for name, a, b in M:
        if css.count(a) < 1:
            print("MISSING ", name, "(the text it mutates is no longer in style.css)")
            continue
        t = tempfile.mkdtemp(prefix="quantum_mut_")
        try:
            open(os.path.join(t, MARK), "w").close()
            os.makedirs(os.path.join(t, "site")); os.makedirs(os.path.join(t, "tests"))
            with open(os.path.join(t, "site", "style.css"), "w", encoding="utf-8") as f:
                f.write(css.replace(a, b, 1))
            shutil.copy(os.path.join(ROOT, "tests", "test_site_quantum.py"), os.path.join(t, "tests"))
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                os.path.join(t, "tests", "test_site_quantum.py")], capture_output=True, text=True)
            dead = r.returncode != 0
            killed += dead
            print("KILLED  " if dead else "SURVIVED", name)
        finally:
            if os.path.exists(os.path.join(t, MARK)):
                shutil.rmtree(t)
    print(f"{killed} of {len(M)} mutants killed")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
