"""Mutation test of the fast lane's GitHub path (fastlane/worker.js, .github/workflows/fast-send.yml; operator 2026-12-22).

Each mutant changes one line of a scratch copy; tests/fastlane.test.mjs and tests/test_fast_send.py must fail on it.
    python audit/tools/fast_send_mutation.py        exit 1 when a mutant survives or a pattern no longer matches once
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W, S = "fastlane/worker.js", ".github/workflows/fast-send.yml"
MUTANTS = [
    (W, "tNow - o.t_claim > CLAIM_SEC));", "tNow - o.t_claim >= CLAIM_SEC));"),
    (W, 'o.state === "CLAIMED" && tNow - o.t_claim > CLAIM_SEC));', 'o.state === "CLAIMED"));'),
    (W, 'if (!this.env.GH_DISPATCH_TOKEN || !this.env.REPO) return', "if (false) return"),
    (W, '&& r[w].last_tick === tNow\n', '\n'),
    (W, "&& r[w].gh_tick !== tNow && !stale(r, w, tNow)", "&& !stale(r, w, tNow)"),
    (W, "if (!refused.length) return", "if (false) return"),
    (W, 'if (!o || !msg || stale(r, which, tNow)) continue;', "if (!o || !msg) continue;"),
    (W, 'if (o.state !== "RETRY_PENDING" && !(o.state === "CLAIMED" && due(o, tNow))) continue;', 'if (o.state !== "RETRY_PENDING" && o.state !== "CLAIMED") continue;'),
    (W, 'if (o.state !== "RETRY_PENDING" && !(o.state === "CLAIMED" && due(o, tNow))) continue;', 'if (o.state !== "RETRY_PENDING") continue;'),
    (W, '        o.state = "CLAIMED";\n', ""),
    (W, "if (items.length) await this.storage.put(\"recs\", recs);", ""),
    (W, "headers: this.headers(r, which, msg), body: msg.body });", "headers: { Title: msg.title }, body: msg.body });"),
    (W, "!(o.claims || []).includes(it.claim)", "false"),
    (W, 'if (ok && ["CLAIMED", "RETRY_PENDING", "SEND_FAILED"].includes(o.state)) {', "if (ok) {"),
    (W, "} else if (!ok && it.done && o.state", "} else if (!ok && o.state"),
    (W, 'o.state === "CLAIMED" && o.claim === it.claim) {', 'o.state === "CLAIMED") {'),
    (W, 't_server_ack: ok[0], via: "github"', 't_server_ack: 0, via: "github"'),
    (W, '["RETRY_PENDING", "CLAIMED"].includes(r.ready.state)', 'r.ready.state === "RETRY_PENDING"'),
    (W, "return held(r) && !due(r.ready, tNow); })) return { busy: true };", "return false; })) return { busy: true };"),
    (W, 'const before = held(r) ? "RETRY_PENDING" : r && r.ready', "const before = r && r.ready"),
    (W, 'if (r.kind === "TEST") continue;', ""),
    (W, "    out.did.push(await this.viaGitHub(tNow));                             // before", "    // before"),
    (W, 'which === "ready" ? "zap" : "x" };', '"zap" };'),
    (S, "if st not in (0, 409) and st < 500:", "if st not in (0,) and st < 500:"),
    (S, "for turn in (1, 2):", "for turn in (1,):"),
    (S, "for turn in (1, 2):", "for turn in (1, 2, 3):"),
    (S, 'rep[i]["done"] = turn == 2 or 200 <= st < 300', 'rep[i]["done"] = False'),
    (S, 'print(f"{len(items)} message(s) waiting")', "print(items)"),
    (S, 'lane("sent", {"items": [rep[i] for i in left]})', "pass"),
    (S, "if not (LANE and TOKEN and TOPIC):", "if not (LANE and TOKEN):"),
]


def run(i: int) -> str | None:
    path, old, new = MUTANTS[i]
    with tempfile.TemporaryDirectory() as d:
        for sub in ("fastlane", "scheduler", ".github/workflows"):
            shutil.copytree(os.path.join(ROOT, sub), os.path.join(d, sub))
        os.makedirs(os.path.join(d, "tests"))
        for f in ("fastlane.test.mjs", "fast_send_server.mjs", "test_fast_send.py"):
            shutil.copy(os.path.join(ROOT, "tests", f), os.path.join(d, "tests", f))
        p = os.path.join(d, path)
        with open(p, encoding="utf-8") as fh:
            s = fh.read()
        if s.count(old) != 1:
            return f"PATTERN x{s.count(old)}: {old[:70]}"
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(s.replace(old, new))
        a = subprocess.run(["node", "--test", "tests/fastlane.test.mjs"], cwd=d, capture_output=True, check=False)
        if a.returncode:
            return None
        b = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_fast_send.py"], cwd=d, capture_output=True, check=False)
        return None if b.returncode else f"SURVIVED: {path}: {old[:80]!r} -> {new[:60]!r}"


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        bad = [x for x in ex.map(run, range(len(MUTANTS))) if x]
    print("\n".join(bad + [f"{len(MUTANTS) - len(bad)} of {len(MUTANTS)} mutants killed"]))
    sys.exit(bool(bad))
