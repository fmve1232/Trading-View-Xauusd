"""Does the forward ledger ever lose a record? (GA-03 / GA-45; read-only)

  python audit/tools/ledger_durability.py [--ref origin/forward-ledger] [--commits 200 | --all] [--state alerts_state.json]
                                          [--recover-setups FILE]

It walks the ledger branch commit by commit and compares every changed file with its version one commit earlier:
  *.jsonl            the older bytes must be a prefix of the newer bytes (append-only), and the file must not vanish
  holdout/*.json     every closed trade must still be there, in the live file or in holdout/archive/ (an ended freeze
                     key moves its trades to the archive)
  SETUP-LIVE.json    keeps the newest 500 setups only, so records leave it by design: counted, and reported as not durable
                     here; `quantum/outcomes.py` writes every setup to outcomes/ once this branch is merged
--recover-setups FILE writes every setup ever committed (the union over the branch's history, by id) as JSON lines.
A clone without the full history checks only the part it has (`git fetch --unshallow origin forward-ledger` gets the rest).
With --state it also checks that every version in the monitor's current state is in the log (quantum/outcomes.py
verify). Exit 1 when a record was lost."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
NULL, CHUNK = "0" * 40, 40
SETUP = "research_forward/SETUP-LIVE.json"
# rewrites that were traced and lost no event: (commit, file) -> what happened
EXPLAINED = {("92093521fc01e3e6902420a152dc859f986be703", "research_forward/CONFIRM-EVENTS.jsonl"):
             "site run 4039 saved the ledger but its price-store save failed (25 Nov 2026, 16:04 UTC), so the next run logged the same setup event again, "
             "with another panel number, over the last line. This file is copied into the ledger, not merged (GA-50)"}


def git(*a: str, cwd: str = ROOT, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *a], cwd=cwd, input=data, capture_output=True, check=True).stdout


def blobs(shas: list[str], cwd: str = ROOT) -> dict[str, bytes]:
    raw = git("cat-file", "--batch", cwd=cwd, data="".join(s + "\n" for s in shas).encode())
    out, i = {}, 0
    for s in shas:
        j = raw.index(b"\n", i)
        n = int(raw[i:j].split()[2])
        out[s] = raw[j + 1:j + 1 + n]
        i = j + 1 + n + 1
    return out


def changes(ref: str, limit: int | None, cwd: str = ROOT) -> list[tuple[str, str, list[tuple[str, str, str]]]]:
    """Oldest first: (commit, time, [(path, old blob, new blob)]) for each commit against its first parent."""
    a = ["log", "--first-parent", "--raw", "--no-abbrev", "--no-renames", "--format=@%H %cI"] + ([f"-{limit}"] if limit else []) + [ref]
    out: list = []
    for line in git(*a, cwd=cwd).decode().splitlines():
        if line.startswith("@"):
            sha, t = line[1:].split()
            out.append((sha, t, []))
        elif line.startswith(":"):
            meta, path = line.split("\t", 1)
            _, _, old, new, _ = meta.split()
            out[-1][2].append((path, old, new))
    return out[::-1]


def trades(raw: bytes) -> set[tuple]:
    """Closed trades only: an open one is rewritten until it closes."""
    return {(t.get("freeze_key"), t.get("entry_time"), t.get("dir")) for t in json.loads(raw or b"[]") if not t.get("open")}


def walk(ref: str, limit: int | None, cwd: str = ROOT) -> dict:
    log = changes(ref, limit, cwd)
    lost, explained, setups_gone, appended, moved, jsonl, b = [], [], 0, 0, 0, set(), {}
    for i, (sha, t, ch) in enumerate(log):
        if i % CHUNK == 0:                                     # the files of a few commits at a time: the whole history does not fit in memory
            b = blobs(sorted({s for _, _, c in log[i:i + CHUNK] for p, o, n in c if p.endswith(".jsonl") or (p.startswith("holdout/") and p.endswith(".json")) or p == SETUP
                              for s in (o, n) if s != NULL}), cwd)
        gone, came = defaultdict(set), defaultdict(set)
        for path, old, new in ch:
            if path.endswith(".jsonl"):
                jsonl.add(path)
                o, n = b.get(old, b""), b.get(new, b"")
                if not n.startswith(o) and (sha, path) in EXPLAINED:
                    explained.append(f"{sha[:9]} {t} {path}: {EXPLAINED[sha, path]}")
                elif not n.startswith(o):
                    lost.append(f"{sha[:9]} {t} {path}: older lines changed or removed")
                appended += n[len(o):].count(b"\n") if n.startswith(o) else 0
            elif path.startswith("holdout/") and path.endswith(".json") and "manifest" not in path:
                name = os.path.basename(path)
                o, n = trades(b.get(old, b"")), trades(b.get(new, b""))
                gone[name] |= o - n
                came[name] |= n - o
            elif path == SETUP and old != NULL and new != NULL:
                o, n = ({s["id"] for s in json.loads(b[x])["setups"]} for x in (old, new))
                setups_gone += len(o - n)
        for name, g in gone.items():
            moved += len(g & came[name])
            for k in sorted(g - came[name], key=str):
                lost.append(f"{sha[:9]} {t} holdout/{name}: closed trade {k} is in neither the live file nor the archive")
    return {"ref": ref, "commits": len(log), "first": log[0][1] if log else None, "last": log[-1][1] if log else None, "last_sha": log[-1][0] if log else None,
            "jsonl_files": len(jsonl), "lines_appended": appended, "trades_moved_to_archive": moved, "lost": lost, "explained": explained, "setups_dropped_by_the_500_cap": setups_gone}


def recover_setups(ref: str, cwd: str = ROOT) -> list[dict]:
    """Every setup in any committed version of SETUP-LIVE.json: its last committed form, and the commits that first and last held it."""
    log = [(sha, t, n) for sha, t, ch in changes(ref, None, cwd) for p, _, n in ch if p == SETUP and n != NULL]
    out: dict[int, dict] = {}
    for i in range(0, len(log), 100):
        b = blobs(sorted({n for _, _, n in log[i:i + 100]}), cwd)
        for sha, t, n in log[i:i + 100]:
            for s in json.loads(b[n])["setups"]:
                e = out.setdefault(s["id"], {"id": s["id"], "first_commit": sha[:9], "first_utc": t, "versions": 0, "record": None})
                if e["record"] != s:
                    e["versions"], e["record"] = e["versions"] + 1, s
                e["last_commit"] = sha[:9]
    return [out[k] for k in sorted(out)]


def state_check(ref: str, state: str, cwd: str = ROOT) -> dict:
    """Every record version in the monitor's state is in the log (a run between the two reads can add a few)."""
    from quantum import outcomes
    with tempfile.TemporaryDirectory() as d:
        for p in git("ls-tree", "-r", "--name-only", ref, "outcomes/", cwd=cwd).decode().split():
            with open(os.path.join(d, os.path.basename(p)), "wb") as f:
                f.write(git("show", f"{ref}:{p}", cwd=cwd))
        return outcomes.verify(d, state)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", default="origin/forward-ledger")
    ap.add_argument("--repo", default=ROOT)
    ap.add_argument("--commits", type=int, default=200)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--state")
    ap.add_argument("--recover-setups", metavar="FILE")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.recover_setups:
        s = recover_setups(a.ref, a.repo)
        with open(a.recover_setups, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in s)
        ids = [x["id"] for x in s]
        print(f"{len(s)} setups, ids {min(ids)} to {max(ids)}, {len(set(range(min(ids), max(ids) + 1)) - set(ids))} ids missing in between, "
              f"{sum(x['versions'] > 1 for x in s)} rewritten after they were logged")
        return 0
    r = walk(a.ref, None if a.all else a.commits, a.repo)
    if a.state:
        v = state_check(a.ref, a.state, a.repo)
        dropped = [x for x in v["state_versions_not_logged"] if not x.startswith("setup|")]
        r["state"] = {"records": v["state_records"], "versions_not_logged": len(dropped), "setups_not_logged": len(v["state_versions_not_logged"]) - len(dropped),
                      "log_problems": [p for p in v["problems"] if "current version not in the log" not in p]}
        r["lost"] += [f"{x}: in the state, not in the log" for x in dropped]
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        print(f"{r['commits']} consecutive ledger commits, {r['first']} -> {r['last']} ({(r['last_sha'] or '')[:9]})")
        print(f"append-only files: {r['jsonl_files']}; lines appended: {r['lines_appended']:,}; closed trades moved to the archive: {r['trades_moved_to_archive']}")
        if a.state:
            print(f"monitor state: {r['state']['records']} records, {r['state']['versions_not_logged']} sweep or breakout versions not in the log; "
                  f"{len(r['state']['log_problems'])} log problems")
            for p in r["state"]["log_problems"][:10]:
                print("  ", p)
        print(f"setups dropped from SETUP-LIVE.json by its 500 limit in these commits: {r['setups_dropped_by_the_500_cap']}")
        for x in r["explained"]:
            print("one line rewritten, explained:", x)
        print(f"records lost: {len(r['lost'])}")
        for x in r["lost"][:20]:
            print("  ", x)
    return 1 if r["lost"] else 0


if __name__ == "__main__":
    sys.exit(main())
