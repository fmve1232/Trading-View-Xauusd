"""Mutation test of the terminal layer, Bloomberg style, in site/style.css (operator 2026-12-16: "make it more
professional, more ultra modern, Bloomberg style ... but don't compromise on any feature"): each mutant breaks one promise
of the layer on a scratch copy, and tests/test_site_terminal.py must fail on it. A mutant that survives means that promise
is not really tested.

  python3 audit/tools/terminal_mutation.py

Standard library and pytest only. Each scratch copy is made in a fresh temporary directory carrying a marker file, and
only a directory with that marker is ever deleted. Exit code 0 when every mutant is killed."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".terminal_mutation_scratch"
css = open(os.path.join(ROOT, "site", "style.css"), encoding="utf-8").read()
L = "/* ═══ Phone sizes inside the web view"
SC = ":is(.layout, #tabs, .tab, footer)"
M = [
    ("body attachment scroll", "var(--bb-bg); background-attachment: fixed; }", "var(--bb-bg); background-attachment: scroll; }"),
    ("body without an image", "body { background: linear-gradient(180deg, var(--bb-top) 0, var(--bb-bg) 420px), var(--bb-bg);", "body { background: var(--bb-bg);"),
    ("fixed pseudo layer", L, "body::before { content: ''; position: fixed; inset: 0; }\n" + L),
    ("rule inside the right panel", L, ".rpanel .x { color: red; }\n" + L),
    ("rule inside the terminal", L, ".terminal .toolbar { color: red; }\n" + L),
    ("terminal frame gets padding", ".terminal { border-radius:", ".terminal { padding: 2px; border-radius:"),
    ("glow on the decision word", "letter-spacing: 0.05em; }", "letter-spacing: 0.05em; text-shadow: 0 0 20px gold; }"),
    ("glass header", "header.top { background: var(--bb-panel);", "header.top { backdrop-filter: blur(8px); background: var(--bb-panel);"),
    ("rounded panels", ".layout .card, .tab .card { background: var(--bb-panel); border: 1px solid var(--bb-line); border-radius: var(--bb-radius);",
     ".layout .card, .tab .card { background: var(--bb-panel); border: 1px solid var(--bb-line); border-radius: 10px;"),
    ("shadow on panels", "border-radius: var(--bb-radius); box-shadow: none; }\n.layout .card > .hd", "border-radius: var(--bb-radius); box-shadow: 0 8px 20px #000; }\n.layout .card > .hd"),
    ("radius token raised", "  --bb-radius: 2px;", "  --bb-radius: 8px;"),
    ("endless pulse on the band", L, ".bbg-strip .bbg-final { animation: p 2s infinite; }\n" + L),
    ("reduced motion drops skeleton", "  .layout .spinner { animation: none; }\n", ""),
    ("dark dim back to root value", SC + " { --dim: #7d879a; }", SC + " { --dim: #737d8f; }"),
    ("light accent not lifted", ':root[data-theme="light"] ' + SC + " { --dim: #687182; --accent: #946900; }", ':root[data-theme="light"] ' + SC + " { --dim: #687182; --accent: #9a6d00; }"),
    ("system light lift differs", '  :root:not([data-theme="dark"]) ' + SC + " { --dim: #687182; --accent: #946900; }", '  :root:not([data-theme="dark"]) ' + SC + " { --dim: #6b7484; --accent: #946900; }"),
    ("system light token differs", "    --bb-bg: #e9ecf0; --bb-top: #f3f5f8; --bb-panel: #ffffff;", "    --bb-bg: #e9ecf0; --bb-top: #f3f5f8; --bb-panel: #fafafa;"),
    ("root chart token redefined", "  --bb-bg: #07090d;", "  --bb-bg: #07090d; --bull: #00ff00;"),
    ("token lift outside scope", L, "html { --dim: #7d879a; }\n" + L),
    ("light title bar too dark", "--bb-panel: #ffffff; --bb-bar: #f7f8fa; --bb-line: #dde1e7;", "--bb-panel: #ffffff; --bb-bar: #e6e9ee; --bb-line: #dde1e7;"),
    ("dark hover too light", "  --bb-hover: #151b26;", "  --bb-hover: #262e3d;"),
    ("band block text white", ".bbg-strip .bbg-final.bull { background: var(--t-bull); border-color: var(--t-bull); color: var(--t-bg); }",
     ".bbg-strip .bbg-final.bull { background: var(--t-bull); border-color: var(--t-bull); color: #fff; }"),
    ("open tab text not ink", ".tabs button.active { color: var(--accent-ink);", ".tabs button.active { color: var(--text);"),
    ("header back on the page colour", "header.top { background: var(--bb-panel);", "header.top { background: var(--bb-bg);"),
    ("side values right aligned again", ".side .kv > div:nth-child(even) { text-align: left; }", ".side .kv > div:nth-child(even) { text-align: right; }"),
]


def main() -> int:
    killed = 0
    for name, a, b in M:
        if css.count(a) < 1:
            print("MISSING ", name, "(the text it mutates is no longer in style.css)")
            continue
        t = tempfile.mkdtemp(prefix="terminal_mut_")
        try:
            open(os.path.join(t, MARK), "w").close()
            os.makedirs(os.path.join(t, "site")); os.makedirs(os.path.join(t, "tests"))
            with open(os.path.join(t, "site", "style.css"), "w", encoding="utf-8") as f:
                f.write(css.replace(a, b, 1))
            shutil.copy(os.path.join(ROOT, "tests", "test_site_terminal.py"), os.path.join(t, "tests"))
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                os.path.join(t, "tests", "test_site_terminal.py")], capture_output=True, text=True)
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
