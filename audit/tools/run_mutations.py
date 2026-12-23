"""Run the repository's mutation tests and fail when a mutant survives (audit decisions G-06 and G-07; the `quality-gates` workflow).

  python audit/tools/run_mutations.py [--shard K/N] [--jobs J] [--only NAME ...] [--list] [--json out.json]

Every audit/tools/*mutation*.py is found by name, so a new one is picked up without editing this file. Each works on its own scratch copy;
the repository is never changed, and none can reach the internet (a mutant can point a sender at the real phone service). A tool passes when it exits 0 and its output names no survivor and no mutant that could not be
applied (an unapplied mutant tests nothing). Ten tools run their tests on the unchanged copy themselves; for the others (BASELINE) this file
runs the tool once with its first mutant changed into nothing: if that is "killed", the tests fail anyway and every kill is void. HEAVIEST is the measured order used to balance the shards."""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "audit", "tools")
HEAVIEST = ["mutation_qpee_cf1", "mutation_qpee_sq1", "ctrader_mutation", "mutation_notify_delivery", "mutation_qpee_cf1_gaps", "mutation_qpee_tf1", "mutation_trade_diag", "mutation_gaps"]
# tool -> (its list of mutants, where a mutant holds the old and the new text); "pairs" = a list of (old, new)
BASELINE = {**{f"{k}_mutation": ("M", 1, 2) for k in ("a5_levels", "ctrader", "h4_levels", "terminal")}, "tick_check_mutation": ("M", 0, 1),
            **{f"{k}_mutation": ("MUTANTS", 1, 2) for k in ("fast_send", "pwa", "bbg", "ledger")}, "mutation_outage_notice": ("M", 1, 2),
            **{f"mutation_{k}": ("M", 0, 1) for k in ("gaps", "risk_analytics", "stale_gate", "trade_diag")}, "mutation_notify_delivery": ("M", "pairs", None)}
TIMEOUT = 1500
OFFLINE = {"PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost",
           **{k: "http://127.0.0.1:9" for k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")}}   # a closed port
BAD = (re.compile(r"\bSURVIVED\b"), re.compile(r"survivors: \[[^\]]"), re.compile(r"not applied: \[[^\]]"), re.compile(r"\b(NOT APPLIED|INVALID)\b"), re.compile("BASELINE BROKEN"), re.compile(r"baseline rc [1-9]"))


def tools() -> list[str]:
    return sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(HERE, "*mutation*.py")) if os.path.basename(f) != "run_mutations.py")


def shard(names: list[str], k: int, n: int) -> list[str]:
    """The k-th of n shares (from 1): the heaviest first, dealt out in turn and back."""
    order = [x for x in HEAVIEST if x in names] + [x for x in names if x not in HEAVIEST]
    return [x for i, x in enumerate(order) if ((i % (2 * n)) if (i % (2 * n)) < n else 2 * n - 1 - (i % (2 * n))) == k - 1]


def verdict(code: int, text: str) -> str:
    found = [m.group(0) for r in BAD if (m := r.search(text))]
    return "PASS" if code == 0 and not found else "FAIL"


def arguments(name: str, d: str) -> list[str]:
    """What the tool asks for: nothing, a scratch directory, or (repository, scratch directory, result file)."""
    with open(os.path.join(HERE, name + ".py"), encoding="utf-8") as f:
        src = f.read()
    if "sys.argv[1:4]" in src:
        return [ROOT, os.path.join(d, "new"), os.path.join(d, "out.json")]
    return [os.path.join(d, "w")] if "sys.argv" in src else []


def one_that_changes_nothing(mutants, old, new):
    """The first mutant only, with its new text set to the old one."""
    def same(v):
        if old == "pairs":
            return [(a, a) for a, _ in v]
        v = list(v)
        v[new] = v[old]
        return tuple(v)
    if isinstance(mutants, dict):
        k = next(iter(mutants))
        return {k: same(mutants[k])}
    return [same(mutants[0])]


def baseline(name: str, argv: list[str]) -> None:
    """Run the tool in this process with that single mutant. Called in a child process by run()."""
    path = os.path.join(HERE, name + ".py")
    box, old, new = BASELINE[name]
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    at = max(i for i, n in enumerate(tree.body) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == box for t in n.targets))
    tree.body.insert(at + 1, ast.parse(f"{box} = __one__({box})").body[0])
    sys.argv = [path, *argv]
    sys.path.insert(0, HERE)
    exec(compile(tree, path, "exec"), {"__name__": "__main__", "__file__": path, "__one__": lambda m: one_that_changes_nothing(m, old, new)})   # noqa: S102


def checks_itself(name: str) -> bool:
    with open(os.path.join(HERE, name + ".py"), encoding="utf-8") as f:
        return bool(re.search(r"unmutated|baseline", f.read(), re.I))


def baseline_problem(name: str) -> str | None:
    if name not in BASELINE:
        return None if checks_itself(name) else "it never runs its tests on the unchanged copy: add that, or an entry in BASELINE"
    with tempfile.TemporaryDirectory(prefix=f"base-{name}-") as d:
        os.makedirs(os.path.join(d, "w"), exist_ok=True)
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--baseline", name, *arguments(name, d)], cwd=ROOT, capture_output=True, text=True, timeout=TIMEOUT, env={**os.environ, **OFFLINE}, check=False)
        out = r.stdout + r.stderr
        ok = bool(re.search(r"\b0 of 1\b|\"killed\": 0\b", out))
    return None if ok else "its tests fail on the unchanged copy, so its kills prove nothing: " + " | ".join(out.strip().splitlines()[-2:])[:300]


def run(name: str) -> dict:
    t0 = time.time()
    broken = baseline_problem(name)
    with tempfile.TemporaryDirectory(prefix=f"mut-{name}-") as d:
        cmd = [sys.executable, os.path.join(HERE, name + ".py"), *arguments(name, d)]
        os.makedirs(os.path.join(d, "w"), exist_ok=True)
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=TIMEOUT, env={**os.environ, **OFFLINE}, check=False)
            code, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            code, out = -1, f"timed out after {TIMEOUT} s\n{e.stdout or ''}"
    if broken:
        code, out = 1, f"{out}\nBASELINE BROKEN: {broken}"
    return {"tool": name, "result": verdict(code, out), "exit": code, "seconds": round(time.time() - t0), "tail": "\n".join(out.strip().splitlines()[-6:]),
            "bad_lines": [x for x in out.splitlines() if any(b.search(x) for b in BAD)][:10]}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--baseline"]:
        baseline(argv[1], argv[2:])
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shard", default="1/1")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    k, n = (int(x) for x in a.shard.split("/"))
    names = shard([x for x in tools() if not a.only or x in a.only], k, n)
    if a.list:
        print("\n".join(names))
        return 0
    res = []
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(run, names):
            res.append(r)
            print(f"{r['result']}  {r['tool']:<32}{r['seconds']:>5} s  {r['tail'].splitlines()[-1][:140] if r['tail'] else ''}", flush=True)
            for x in r["bad_lines"] if r["result"] == "FAIL" else []:
                print("      " + x[:200])
            if r["result"] == "FAIL" and not r["bad_lines"]:
                print("      " + r["tail"].replace("\n", "\n      "))
    bad = [r["tool"] for r in res if r["result"] != "PASS"]
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "shard": a.shard, "results": res}, f, indent=1)
    print(f"{len(res) - len(bad)} of {len(res)} mutation tests passed" + (f"; failed: {', '.join(bad)}" if bad else ""))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
