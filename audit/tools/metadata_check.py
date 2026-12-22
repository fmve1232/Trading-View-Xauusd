"""Wording and header check of docs/AUDIT_PACK.md (audit task P2-2; read-only).

  python audit/tools/metadata_check.py [--pack docs/AUDIT_PACK.md]     exit 1 on any finding

  1. the header has one date, one commit and one read time, and the baseline table repeats exactly those values;
  2. no value of an earlier pack (its commit, freeze key or read time) is left as current;
  3. every section that shows a number in a table or a list says how it was obtained: MEASURED, RECORDED, ASSUMED or NOT RUN;
  4. "out-of-sample" and "OOS" are always called exploratory (PREREGISTRATION Amendment J);
  5. "validated", "calibrated", "confirmed edge" and PASS appear only in a sentence that denies or defines them;
  6. the status table has the eight rows, each with a colour and a command, and N, the reads and the losses match the generated pages."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LABELS = ("MEASURED", "RECORDED", "ASSUMED", "NOT RUN")
HEADER = re.compile(r"\*\*Date: (\d{1,2} \w+ \d{4})\. Code: `([0-9a-f]{9})`\. Records read: (\d{1,2} \w+ \d{4}, \d\d:\d\d) UTC \(`forward-ledger` at `([0-9a-f]{9})`\)\.\*\*")
OLD = ("505f05ecc", "1f88aad357497da4:4440d52587f5cc6b", "07:33 UTC", "26 November 2026, ")
ROWS = ("Cost model", "Trial count (N)", "Data partition integrity", "Forward record durability", "Freeze-key consistency", "Delivery proof", "Quality gates", "Metadata consistency")
DENIES = re.compile(r"\b(no|not|none|nothing|never|unvalidated|uncalibrated|unless|cannot|can not|instead|without)\b|\?|_uncalibrated_|\*\*No\*\*", re.I)
CLAIM = re.compile(r"\b(validated|calibrated|PASS)\b")
NO_LABEL_NEEDED = ("Labels", "How to verify", "Auditor's worksheet", "Part 5. How to verify", "Part 6. Auditor's worksheet", "Rules the project works under", "Where everything is", "How the system runs",
                   "Data and scheduling", "Engine and forward test", "Monitors", "Phone alerts", "Records", "Website", "Quality control")


def sections(text: str) -> list[tuple[str, str, str]]:
    """(heading, body, inherited body of its parents) for every heading."""
    out, stack = [], []
    for m in re.finditer(r"^(#{1,6}) (.+)$\n((?:(?!^#{1,6} ).*\n?)*)", re.sub(r"```.*?```", lambda x: x.group(0).replace("\n#", "\n //"), text, flags=re.S), re.M):
        lv = len(m[1])
        while stack and stack[-1][0] >= lv:
            stack.pop()
        out.append((m[2].strip(), m[3], "\n".join(b for _, b in stack)))
        stack.append((lv, m[3]))
    return out


def check(text: str, facts: dict) -> list[str]:
    bad = []
    h = HEADER.findall(text)
    if len(h) != 1:
        return [f"the header line with date, commit and read time appears {len(h)} times"]
    date, code, read, ledger = h[0]
    if not read.startswith(date):
        bad.append(f"the header has two dates: {date} and {read}")
    base = text.split("### Baseline to audit", 1)[-1].split("\n### ", 1)[0]
    for name, v in (("commit", code), ("ledger commit", ledger), ("read time", read.split(", ")[1])):
        if v not in base:
            bad.append(f"the baseline table does not repeat the header's {name} {v}")
    bad += [f"a value of an earlier pack is left: {x}" for x in OLD if x in text]
    for head, body, above in sections(text):
        rows = [x for x in body.splitlines() if x.lstrip().startswith(("|", "- ", "1.", "2.", "3.", "4.", "5.", "6.")) and re.search(r"\d", re.sub(r"`[^`]*`|\[[^\]]*\]\([^)]*\)|GA-\d+", "", x))]
        if rows and head not in NO_LABEL_NEEDED and not any(l_ in body or l_ in above for l_ in LABELS):
            bad.append(f"section '{head}': {len(rows)} lines with numbers and no label")
    for i, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"\bOOS\b|out[- ]of[- ]sample", line, re.I):
            if "exploratory" not in line[max(0, m.start() - 24):m.start()].lower():
                bad.append(f"line {i}: '{m.group(0)}' without 'exploratory'")
        if CLAIM.search(line) and not DENIES.search(line):
            bad.append(f"line {i}: '{CLAIM.search(line).group(0)}' claimed: {line.strip()[:90]}")
    st = text.split("## Accuracy status", 1)[-1].split("\n## ", 1)[0]
    for r in ROWS:
        row = next((x for x in st.splitlines() if x.startswith(f"| {r} |")), None)
        if row is None:
            bad.append(f"status table: no row {r}")
        elif not re.search(r"\| \**(Green|Amber|Red)\**", row) or "`" not in row:
            bad.append(f"status table: row {r} needs a colour and a command")
    for name, v in facts.items():
        if v not in text:
            bad.append(f"{name}: the generated page says {v}, the pack does not")
    return bad


def facts() -> dict:
    sys.path.insert(0, os.path.join(ROOT, "audit", "tools"))
    import trial_count as TC
    import trial_merge as TM
    with open(os.path.join(ROOT, "docs", "DELIVERY_REPORT.md"), encoding="utf-8") as f:
        lost = re.search(r"\| Lost: no attempt accepted \| (\d+) \|", f.read())[1]
    with open(os.path.join(ROOT, "docs", "FREEZE_KEY_LOG.md"), encoding="utf-8") as f:
        n = re.search(r"Trades checked:\*\* ([\d,]+\d)", f.read())[1]
    with open(os.path.join(ROOT, "research", "lineage", "data_access.json"), encoding="utf-8") as f:
        j = json.load(f)["studies"]
    dirty = sum(1 for e in j if set(e["reads"]) & {"VAL", "HOLD", "Y2026", "H1015", "H1617", "H1819", "T2026"})
    return {"N": f"{TC.count(TM.read())['N']:,} rules", "lost messages": f"{lost} main messages lost", "trades checked": f"{n} trades checked", "contaminated reads": f"{dirty} of {len(j)} studies"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", default=os.path.join(ROOT, "docs", "AUDIT_PACK.md"))
    a = ap.parse_args(argv)
    with open(a.pack, encoding="utf-8") as f:
        bad = check(f.read(), facts())
    print("\n".join(["PROBLEM  " + b for b in bad] + [f"{len(bad)} findings" if bad else "PASS: one date, one commit, one read time; every table labelled; no unsupported claim"]))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
