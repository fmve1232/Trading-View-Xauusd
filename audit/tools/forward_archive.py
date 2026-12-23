"""Run the forward-record tools and keep their output (audit decision G-07; the weekly `forward-archive` workflow).

  python audit/tools/forward_archive.py <ledger dir> <market-data store dir> <out dir>

It runs ledger_check, forward_stats, exec_sensitivity and h4_outcome_audit, plus the durability, freeze-key, reachability and
delivery checks, writes each one's output to <out dir>/<name>.txt (and .json where the tool makes one) and a summary.json with
the exit code, the seconds and the SHA-256 of every file. Read only: nothing is judged, tuned or sent."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def commands(ledger: str, store: str, out: str) -> dict[str, list[str]]:
    with open(os.path.join(ledger, "holdout_manifest.json"), encoding="utf-8") as f:
        key = json.load(f)["freeze_key"]
    c = {"ledger_check": [ledger], "forward_stats": [ledger, key], "ledger_durability": [], "freeze_key_audit": ["--ledger", ledger],
         "forward_reachability": ["--ledger", ledger], "delivery_report": ["--dir", os.path.join(ledger, "notifications")]}
    cmd = {k: [k, *v] for k, v in c.items()}
    for tf in ("5m", "15m", "1h"):
        cmd[f"exec_sensitivity_{tf}"] = ["exec_sensitivity", store, tf, os.path.join(out, f"exec_sensitivity_{tf}.json")]
    for tf in ("5m", "15m", "30m", "1h", "4h"):
        cmd[f"h4_outcome_audit_{tf}"] = ["h4_outcome_audit", store, tf, os.path.join(out, f"h4_outcome_audit_{tf}.json")]
    return cmd


def run(name: str, args: list[str], out: str) -> dict:
    t0 = time.time()
    env = {**os.environ, "PYTHONPATH": ROOT, "TWELVEDATA_API_KEY": "offline", "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([sys.executable, os.path.join(ROOT, "audit", "tools", args[0] + ".py"), *args[1:]], cwd=ROOT, capture_output=True, text=True, env=env, timeout=1500, check=False)
    with open(os.path.join(out, name + ".txt"), "w", encoding="utf-8") as f:
        f.write(r.stdout + (("\n--- stderr\n" + r.stderr) if r.returncode else ""))
    return {"name": name, "exit": r.returncode, "seconds": round(time.time() - t0)}


def main(argv: list[str]) -> int:
    ledger, store, out = (os.path.abspath(x) for x in argv)
    os.makedirs(out, exist_ok=True)
    cmd = commands(ledger, store, out)
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        res = list(ex.map(lambda k: run(k, cmd[k], out), cmd))
    files = {}
    for f in sorted(os.listdir(out)):
        if f != "summary.json":
            with open(os.path.join(out, f), "rb") as fh:
                files[f] = hashlib.sha256(fh.read()).hexdigest()
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "code": os.environ.get("GITHUB_SHA", ""), "run": os.environ.get("GITHUB_RUN_ID", ""), "tools": res, "sha256": files}, f, indent=1)
    for r in res:
        print(f"{'OK  ' if r['exit'] == 0 else 'FAIL'}  {r['name']:<24}{r['seconds']:>5} s")
    return int(any(r["exit"] for r in res))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:4]))
