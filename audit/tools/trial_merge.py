"""Merge every branch's trial log into one ledger, one mechanism per line (audit gap GA-02; read-only on every branch).

  python audit/tools/trial_merge.py                 append what research/trials_merged.jsonl does not hold yet
  python audit/tools/trial_merge.py --check         write nothing; exit 1 when a branch holds a record the ledger lacks

Sources: research/trials.jsonl on every branch of origin, through `git show`. No branch is changed.
  * A record is one distinct line (SHA-1 of the stripped line); a line held by many branches is ONE record, with its branches.
  * Seven studies logged one line for many mechanisms (B31b-W3, W4, W5, W7, W8, W12, W13). Those lines are split with the
    committed result file of the same run (same registration and code hash; the counts are checked against the line).
  * Nothing is re-run, re-scored or dropped. Each line says what it is (`class`), and audit/tools/trial_count.py counts N from it.

  * B34 logged its 74 plain units and 4 models but not the 222 filtered units it also scored (+M, +O, +MO). They are added from its
    committed result file, marked split_from "result file, never logged": N must count what was tried, not what was logged.

Line: {seq, study, mechanism, partition, utc, code, data, class, n, mean, unit, z_net, z_from, z_random, src, branches, split_from}
  mean      net result per trade as the study logged it (unit R or usd_per_oz)
  z_net     one-sided z of "net result above zero"; z_from says where it comes from: the study's own t, its 95% interval of the net
            result, or its 95% interval of the success rate times stop + target (a two-outcome trade; B23, B25 - B29)
  z_random  one-sided z of "better than matched random entries", where the study logged one
  class  test         a rule, model or configuration scored on outcomes: counts towards N
         reanalysis   the same rule scored again on the same data (W13's tables of W3-W12 rules, CF-VALIDATION, B25 / B19 repeats)
         rerun        the same rules run again after a code fix (B27-fix, B29-fix, "not a new trial" notes)
         descriptive  a map, baseline or benchmark that selects nothing (QPEE-A / B, B26, random benchmarks)
         no_outcome   no outcome was read (amendments, detector and funnel counts)
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from statistics import NormalDist

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "research", "trials_merged.jsonl")
W = "claude/session-01fdjaothuvhxscxtl7ysa-y3n4w4-"
# study -> (branch, result file, function of the parsed file -> [(mechanism, block, class)])
SPLIT = {
    "B31b-W3": (W + "w3-liquidity", "b31b_w3_development_2026-11-18.json", lambda j: [(k, v["summary"], "test") for k, v in j["variants"].items()]),
    "B31b-W4": (W + "w4-research", "b31b_w4_development_2026-11-19.json", lambda j: [(k, v, "test") for k, v in j["methods"].items()]),
    "B31b-W5": (W + "w5-entry", "b31b_w5_development_2026-11-19.json",
                lambda j: [(k, v, "descriptive" if k == "B_rand" else "test") for k, v in j["methods"].items()]),
    "B31b-W7": (W + "w7-study", "b31b_w7_development_2026-11-19.json", lambda j: [(k, v, "test") for k, v in j["variants"].items()]),
    "B31b-W8": (W + "w8-quality", "b31b_w8_development_2026-11-25.json", lambda j: [(k, v, "test") for k, v in j["candidates"].items()]),
    "B31b-W12": (W + "w12-session-sweeps", "b31b_w12_development_2026-11-25.json", lambda j: [(k, v, "test") for k, v in j["candidates"].items()]),
    "B31b-W13": (W + "w13-entry-precision", "b31b_w13_development_2026-11-25.json",
                 lambda j: [(k, v, "reanalysis") for fam in j["families"].values() for k, v in fam.items()]),
}
# how many mechanisms each split line itself says it holds (None: the line gives no count)
SAYS = {"B31b-W4": "methods", "B31b-W7": "tests", "B31b-W8": "tests", "B31b-W12": "tests", "B31b-W13": "mechanisms"}


def git(*a: str) -> str:
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, check=False)
    return r.stdout if r.returncode == 0 else ""


def short(b: str) -> str:
    return b.replace("refs/remotes/origin/", "").replace("origin/", "").replace(W, "…")


def study(r: dict) -> str:
    return str(r.get("study") or r.get("phase") or r.get("registration") or r.get("reg") or (r.get("id") or "?").split("-")[0])


def partition(r: dict) -> str:
    return str(r.get("part") or r.get("partition") or "all periods (see the registration)")


def mechanism(r: dict) -> str:
    """The rule a line scored, from the fields its study used to name it."""
    if r.get("reg") == "G5-SENS":
        return f"{r.get('tf')} {r.get('arm')} {r.get('group')} {r.get('param')}={r.get('value')}"
    if r.get("reg") == "G6-EXPOSURE":
        return " ".join(str(r.get(k)) for k in ("family", "a", "b", "scope") if r.get(k) is not None)
    for k in ("signal", "id", "key", "unit"):
        if r.get(k):
            extra = [str(r[x]) for x in ("target", "stop", "k", "h") if r.get(x) is not None and k == "unit" and str(r[x]) not in str(r[k])]
            return " ".join([str(r[k]), *extra])
    return "?"


def klass(s: str, r: dict) -> str:
    note, verdict = str(r.get("note") or ""), str(r.get("verdict") or "")
    if s in ("B24-A1", "B24-A2", "B31b-W1", "B31b-W2"):
        return "no_outcome"
    if s.endswith("-fix") or "not a new trial" in note:
        return "rerun"
    if s in ("CF-VALIDATION", "B19-month") or note.startswith("re-analysis"):
        return "reanalysis"
    if s in ("QPEE-A", "QPEE-B", "B26", "G6-EXPOSURE", "PR90-audit") or r.get("kind") == "descriptive" or "DESCRIPTIVE" in verdict or verdict == "BENCHMARK":
        return "descriptive"
    return "test"


def num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def ci_z(mean, ci) -> float | None:
    """z of mean > 0 from its 95% interval (normal approximation)."""
    if mean is None or not isinstance(ci, (list, tuple)) or len(ci) != 2 or num(ci[0]) is None or num(ci[1]) is None or ci[1] <= ci[0]:
        return None
    return mean / ((ci[1] - ci[0]) / 3.919928)


def span(s: str, m: str) -> float | None:
    """Stop + target in $ of a two-outcome trade, read from the rule's own name."""
    x = re.search(r"TP(\d+)/SL(\d+)", m)
    if x:
        return float(x[1]) + float(x[2])
    if s.startswith(("B26", "B27", "B28")):
        return 30.0                                               # the symmetric +$15 / -$15 studies
    x = re.search(r"T(\d+)|\+\$(\d+)", m)
    return float(x[1] or x[2]) + 13.0 if x and s in ("B23", "B25", "PR90-audit") else None


def p_to_z(p) -> float | None:
    p = num(p)
    return None if p is None else NormalDist().inv_cdf(1 - min(max(p, 1e-12), 1 - 1e-12))


def stats(s: str, r: dict, m: str) -> dict:
    """n, the mean net result with its unit, and the z values, from what the line holds. Missing stays None."""
    n = next((num(r[k]) for k in ("n", "trades", "decided") if num(r.get(k)) is not None), None)
    mean, unit = None, None
    for k, u in (("net_r", "R"), ("mean_net_r", "R"), ("net_r_mean", "R"), ("mean_r", "R"), ("net_usd_per_oz", "usd_per_oz"),
                 ("mean_net_usd_per_oz", "usd_per_oz"), ("mean_net_usd_per_oz_at_4000", "usd_per_oz")):
        if num(r.get(k)) is not None:
            mean, unit = num(r[k]), u
            break
    z, src = num(r.get("t")), "the study's t"
    if z is None:
        z, src = ci_z(mean, r.get("net_r_ci95")), "95% interval of the net result"
    if z is None and num(r.get("success")) is not None and span(s, m) and isinstance(r.get("ci95"), list) and mean is not None:
        lo, hi = num(r["ci95"][0]), num(r["ci95"][1])
        if lo is not None and hi is not None and hi > lo:
            z, src = mean / (span(s, m) * (hi - lo) / 3.919928), "95% interval of the success rate"
    if z is None and s == "G5-SENS":
        z, src = p_to_z(r.get("p_one_sided")), "the study's one-sided p"
    zr = num(r.get("z_vs_random"))
    if zr is None:
        zr = num(r.get("z"))
    return {"n": n, "mean": mean, "unit": unit, "z_net": z, "z_from": src if z is not None else None, "z_random": zr}


def block_stats(b: dict) -> dict:
    """The same from a split study's result block (the +$10 target, each study's primary)."""
    t10 = b.get("tp10") if isinstance(b.get("tp10"), dict) else {}
    n = num(b.get("n") if b.get("n") is not None else b.get("trades"))
    mean, ci = (num(b.get("net_r")), b.get("net_r_day95")) if num(b.get("net_r")) is not None else \
               (num(t10.get("mean_net_r")), t10.get("mean_net_r_day95") or t10.get("mean_net_r_boot95"))
    z = ci_z(mean, ci)
    zr = num(t10["random"].get("z")) if isinstance(t10.get("random"), dict) else None
    return {"n": n, "mean": mean, "unit": "R" if mean is not None else None, "z_net": z,
            "z_from": "95% interval of the net result" if z is not None else None, "z_random": zr}


def result_file(name: str) -> tuple[dict, str]:
    f = os.path.join(ROOT, "research", "results", name)
    if not os.path.exists(f):
        return {}, ""
    with open(f, encoding="utf-8") as fh:
        raw = fh.read()
    return json.loads(raw), "file:" + hashlib.sha1(raw.encode()).hexdigest()


def oos_stats(parts: dict) -> dict:
    """B33 / B34 logged a verdict only: the numbers of a unit's out-of-sample block, the study's decision partition, from its result file."""
    b = parts.get("oos") or {}
    nr, mr = b.get("net_r") or {}, b.get("minus_random") or {}
    mean = num(nr.get("mean"))
    z = ci_z(mean, nr.get("ci95"))
    return {"n": num(b.get("n") if b.get("n") is not None else b.get("n_filled")), "mean": mean, "unit": "R" if mean is not None else None, "z_net": z,
            "z_from": "95% interval of the net result" if z is not None else None, "z_random": ci_z(num(mr.get("mean")), mr.get("ci95"))}


def b34_unlogged(line: dict) -> list[dict]:
    """The filtered units of B34, from its committed result file."""
    j, src = result_file("b34_2026-12-02.json")
    return [{**line, "mechanism": f"{m} +$10 fixed 13", "class": "test", **oos_stats(parts), "src": src, "split_from": "result file, never logged"}
            for m, parts in j.get("units", {}).items() if "+" in m]


def collect(branches: list[str] | None = None) -> list[dict]:
    blobs = collections.defaultdict(list)
    for b in branches or git("for-each-ref", "--format=%(refname)", "refs/remotes/origin").split():
        h = git("rev-parse", "-q", "--verify", f"{b}:research/trials.jsonl").strip()
        if h:
            blobs[h].append(short(b))
    recs = {}
    for h, bs in blobs.items():
        for line in git("cat-file", "blob", h).splitlines():
            if line.strip():
                k = hashlib.sha1(line.strip().encode()).hexdigest()
                recs.setdefault(k, (json.loads(line), set()))[1].update(bs)
    out = []
    for src, (r, bs) in recs.items():
        s = study(r)
        base = {"study": s, "partition": partition(r), "utc": r["utc"], "code": str(r.get("code_sha256") or "")[:16] or None,
                "data": str(r.get("data_hash") or r.get("data_hash_15m") or r.get("input_sha256") or "")[:16] or None}
        tail = {"src": src, "branches": sorted(bs)}
        c = klass(s, r)
        if s in SPLIT and partition(r) == "development":
            br, f, parts = SPLIT[s]
            j = json.loads(git("show", f"origin/{br}:research/results/{f}") or "{}")
            if j and str(j.get("code_sha256") or (j.get("meta") or {}).get("code_sha256") or "")[:16] == base["code"]:
                ms = parts(j)
                want = r.get(SAYS.get(s, ""))
                if want is not None and int(want) != len(ms):
                    raise SystemExit(f"{s}: the line says {want} mechanisms, its result file holds {len(ms)}")
                out += [{**base, "mechanism": m, "class": k, **block_stats(b), **tail, "split_from": len(ms)} for m, b, k in ms]
                continue
            c = "rerun"                                            # another run of the same rules; the committed file is the split one's
        elif s == "B31b-W3":
            c = "descriptive"                                     # the 'recent' run describes events; it scores no rule
        out.append({**base, "mechanism": mechanism(r), "class": c, **stats(s, r, mechanism(r)), **tail, "split_from": None})
    for s, f in (("B33", "b33_2026-12-02.json"), ("B34", "b34_2026-12-02.json")):
        units = result_file(f)[0].get("units", {})
        for x in out:
            if x["study"] == s and x["mechanism"].split(" ")[0] in units:
                x.update(oos_stats(units[x["mechanism"].split(" ")[0]]))
    b34 = [x for x in out if x["study"] == "B34"]
    if b34:
        out += b34_unlogged({k: b34[0][k] for k in ("study", "partition", "utc", "code", "data", "branches")})
    out.sort(key=lambda x: (x["utc"], x["study"], x["mechanism"], x["partition"], x["src"]))
    seen = set()
    for x in out:                                                 # the same rule on the same data logged twice by its own study
        k = (x["study"], x["mechanism"], x["partition"], x["data"], x["n"], x["mean"])
        if x["class"] == "test" and k in seen:
            x["class"] = "reanalysis"
        seen.add(k)
    return out


def key(x: dict) -> tuple:
    return x["src"], x["mechanism"], x["partition"]


def read(path: str = OUT) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    have = read(a.out)
    held = {key(x) for x in have}
    new = [x for x in collect() if key(x) not in held]
    if a.check:
        print(f"{len(have)} lines in the ledger; {len(new)} on the branches that it does not hold")
        for x in new[:10]:
            print("  missing:", x["study"], x["mechanism"], x["partition"], x["src"][:10])
        return int(bool(new))
    with open(a.out, "a", encoding="utf-8") as fh:
        for i, x in enumerate(new, len(have) + 1):
            fh.write(json.dumps({"seq": i, **x}, ensure_ascii=False) + "\n")
    print(f"{len(new)} lines appended; {len(have) + len(new)} in {os.path.relpath(a.out, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
