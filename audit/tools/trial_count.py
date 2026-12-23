"""N, the number of rules this project has tried, from the merged ledger (audit gap GA-02; read-only).

  python audit/tools/trial_count.py            the counts, per class and per study
  python audit/tools/trial_count.py --json

N counts every ledger line of class `test`: one rule, model or configuration scored on outcomes on one partition
(audit/tools/trial_merge.py says what each class means). Re-runs after a code fix, re-analyses of the same rule on the
same data, descriptive maps and lines that read no outcome are listed but not counted.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trial_merge as TM  # noqa: E402


def count(lines: list[dict]) -> dict:
    by_class = collections.Counter(x["class"] for x in lines)
    tests = [x for x in lines if x["class"] == "test"]
    per = collections.OrderedDict()
    for x in lines:
        d = per.setdefault(x["study"], {"first_utc": x["utc"], "tests": 0, "other": 0, "with_z": 0, "partitions": []})
        d["first_utc"] = min(d["first_utc"], x["utc"])
        d["tests" if x["class"] == "test" else "other"] += 1
        d["with_z"] += int(x["class"] == "test" and (x["z_net"] is not None or x["z_random"] is not None))
        if x["partition"] not in d["partitions"]:
            d["partitions"].append(x["partition"])
    return {"lines": len(lines), "distinct_log_records": len({x["src"] for x in lines if not str(x["src"]).startswith("file:")}),
            "N": len(tests), "distinct_rules": len({(x["study"], x["mechanism"]) for x in tests}),
            "never_logged": sum(1 for x in tests if x["split_from"] == "result file, never logged"),
            "by_class": dict(sorted(by_class.items())), "studies": per, "last_utc": max((x["utc"] for x in lines), default=None)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ledger", default=TM.OUT)
    a = ap.parse_args()
    c = count(TM.read(a.ledger))
    if not c["lines"]:
        print("the merged ledger is empty or missing: run audit/tools/trial_merge.py")
        return 1
    if a.json:
        print(json.dumps(c, indent=1, ensure_ascii=False))
        return 0
    print(f"N = {c['N']:,} tests ({c['distinct_rules']:,} distinct rules, some scored on more than one partition)")
    print(f"ledger: {c['lines']:,} lines from {c['distinct_log_records']:,} distinct log records; {c['never_logged']} tests were scored but never logged by their study")
    print("by class: " + ", ".join(f"{k} {v:,}" for k, v in c["by_class"].items()))
    print(f"last record: {c['last_utc'][:16]} UTC")
    print(f"{'study':<14}{'tests':>7}{'other':>7}  partitions")
    for s, d in c["studies"].items():
        print(f"{s:<14}{d['tests']:>7}{d['other']:>7}  {', '.join(d['partitions'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
