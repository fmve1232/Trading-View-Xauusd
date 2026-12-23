"""When does each forward record reach its registered sample size? (GA-03; read-only, counts only, no outcome is judged)

  python audit/tools/forward_reachability.py [--ledger DIR | --ref origin/forward-ledger] [--write | --json]

Registered sizes (research/registrations/B31b-W7.json, quantum/sweeps.py, B31b-SHADOW-FWD.json, B15e-ENGINE-FWD.json,
audit/PREREGISTRATION.md section 5):
  sweeps      100 decided sweeps per level timeframe
  breakouts   100 decided shadow trades per variant (E1, E2); shown per timeframe as well, as A2 records each on its own
  shadow      100 decided timely trades per module, by 2027-06-30
  engine      100 decided results, by 2027-06-30
  arms        50 closed trades per arm, by 2027-03-31; the audit task also asked for the date of 100

What counts (the registered rules, applied to the durable log):
- a record is its first final line; later copies are ignored (amendment A6);
- a sweep whose alert was LATE, or a record first seen more than 5 days after its bar closed, does not count (A6);
- levels added by amendment A5 (20 Dec) are counted apart, as on the site;
- a breakout entry counts when it was ready (it passed its own checks), was filled and its +$10 race was decided.

Projection: decided results arrive at a constant rate per trading day (Monday to Friday). The rate has a Jeffreys Gamma
posterior; the time to the missing results is drawn from the predictive distribution (fixed seed). It assumes the market,
the levels and the code stay as they are, so it is a planning number, not a promise. Below 3 decided results no date is
given.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
DOC = os.path.join(ROOT, "docs", "FORWARD_REACHABILITY.md")
TFS, BOTH = ("15m", "30m", "1h", "4h"), "1h and 4h together"
MAX_AGE = 5 * 86400
DEADLINE, ARM_DEADLINE = "2027-06-30", "2027-03-31"
# the monitors' own start times: alerts_state.json -> brk.since_tf and brk.since_sw (branch market-data, 2026-12-22)
STARTS = {"sweep": {tf: 1795418691 for tf in TFS}, "breakout": {"15m": 1795090935, "30m": 1795090935, "1h": 1795378446, "4h": 1795378446}}
SEED, DRAWS, MIN_K = 20261222, 200_000, 3


def epoch(s: str) -> int:
    return calendar.timegm(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))


def iso(t: float) -> str:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d")


def trading_days(a: float, b: float) -> float:
    """Monday-to-Friday time between two instants, in days."""
    if b <= a:
        return 0.0
    day, out, t = 86400, 0.0, a
    while t < b:
        end = min(b, (t // day + 1) * day)
        if dt.datetime.fromtimestamp(t, dt.timezone.utc).weekday() < 5:
            out += end - t
        t = end
    return out / day


def add_trading_days(t: float, n: float) -> float:
    if not np.isfinite(n) or n > 52 * 5 * 60:
        return float("inf")
    weeks, rest = divmod(n, 5)
    t += weeks * 7 * 86400
    while rest > 1e-9:
        if dt.datetime.fromtimestamp(t, dt.timezone.utc).weekday() < 5:
            step = min(rest, 1 - (t % 86400) / 86400)
            rest -= step
            t += step * 86400
        else:
            t = (t // 86400 + 1) * 86400
    return t


def project(k: int, days: float, target: int, now: float) -> dict:
    """k decided in `days` trading days -> the date of the target: median and 90% predictive interval."""
    if k >= target:
        return {"k": k, "days": round(days, 1), "need": 0, "median": now, "lo": now, "hi": now}
    rng = np.random.default_rng([SEED, k, int(days * 10), target])
    t = rng.gamma(target - k, size=DRAWS) / (rng.gamma(k + 0.5, size=DRAWS) / max(days, 1e-9))
    q = np.quantile(t, [0.05, 0.5, 0.95])
    return {"k": k, "days": round(days, 1), "need": target - k, "lo": add_trading_days(now, q[0]), "median": add_trading_days(now, q[1]), "hi": add_trading_days(now, q[2])}


def firsts(ledger: str) -> list[dict]:
    """Each record once: its first final line, else its latest line; with the time it was first seen."""
    rows: dict[str, list[dict]] = {}
    for f in sorted(glob.glob(os.path.join(ledger, "outcomes", "*.jsonl"))):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    rows.setdefault(r["rid"], []).append(r)
    return [{**(next((x for x in v if x["final"]), None) or v[-1]), "first_seen_utc": v[0]["first_seen_utc"]} for v in rows.values()]


def counts(ledger: str) -> dict:
    c: dict = {}

    def add(key, n=1):
        c[key] = c.get(key, 0) + n
    for r in firsts(ledger):
        rec, kind = r["record"], r["kind"]
        if kind not in ("sweep", "breakout"):
            continue
        if epoch(r["first_seen_utc"]) - r["t_close"] > MAX_AGE or (kind == "sweep" and (rec.get("phone") or {}).get("SWEEP") == "LATE"):
            add((kind, "excluded", r["tf"]))
            continue
        fam = "A5" if rec.get("a5") else "W7"
        if kind == "sweep":
            if (rec.get("res") or {}).get("10"):
                add(("sweep", fam, r["tf"]))
        else:
            for v in ("E1", "E2"):
                x = (rec.get("shadow") or {}).get(v) or {}
                if x.get("ready") and (x.get("res") or {}).get("10"):
                    add((v, fam, r["tf"]))
    return c


def rows(ledger: str, now: float) -> list[dict]:
    c, out = counts(ledger), []

    def row(group, name, k, start, target, deadline):
        out.append({"group": group, "name": name, "target": target, "deadline": deadline, **project(k, trading_days(start, now), target, now)})
    for tf in TFS:
        row("sweep", tf, c.get(("sweep", "W7", tf), 0), STARTS["sweep"][tf], 100, DEADLINE)
    row("sweep", BOTH, sum(c.get(("sweep", "W7", tf), 0) for tf in ("1h", "4h")), STARTS["sweep"]["4h"], 100, DEADLINE)
    for v in ("E1", "E2"):
        ks = {tf: c.get((v, "W7", tf), 0) for tf in TFS}
        for tf in TFS:
            row(f"breakout {v}", tf, ks[tf], STARTS["breakout"][tf], 100, DEADLINE)
        row(f"breakout {v}", BOTH, ks["1h"] + ks["4h"], STARTS["breakout"]["4h"], 100, DEADLINE)
        row(f"breakout {v}", "all timeframes", sum(ks.values()), min(STARTS["breakout"].values()), 100, DEADLINE)
    p = os.path.join(ledger, "research_forward", "B31b-SHADOW-FWD.json")
    if os.path.exists(p):
        with open(p) as f:
            j = json.load(f)
        from quantum import shadow
        for m in shadow.UNITS:
            row("shadow module", "all together" if m == "ALL" else m, len(shadow.unit_trades(j, m)), j["started_utc"], 100, DEADLINE)
    p = os.path.join(ledger, "research_forward", "B15e-ENGINE-FWD.json")
    if os.path.exists(p):
        with open(p) as f:
            j = json.load(f)
        row("engine signals", "B15e", sum(1 for t in j["trades"] if t.get("result") in ("TP", "SL", "BOTH")), j["started_utc"], 100, DEADLINE)
    for arm, label in (("treatment", "Treatment"), ("challenger", "H1 Challenger"), ("h4", "H4 Playbook")):
        man = os.path.join(ledger, "holdout_manifest.json" if arm != "h4" else "holdout/manifest_h4.json")
        if not os.path.exists(man):
            continue
        with open(man) as f:
            m = json.load(f)
        for tf in ("5m", *TFS):
            f_ = os.path.join(ledger, "holdout", f"{tf}_{arm}.json")
            if os.path.exists(f_):
                with open(f_) as f:
                    k = sum(1 for t in json.load(f) if not t.get("open") and t.get("freeze_key") == m["freeze_key"])
                for target, deadline in ((50, ARM_DEADLINE), (100, None)):
                    row(f"arm {label}", tf, k, epoch(m["freeze_utc"]), target, deadline)
    return out


def status(r: dict) -> str:
    if r["need"] == 0:
        return "reached"
    if not r["deadline"]:
        return ""
    end = epoch(r["deadline"] + "T23:59:59")
    return "in time" if r["hi"] <= end else "at risk" if r["median"] <= end else "NOT in time"


def date(t: float) -> str:
    return "over 60 years" if not np.isfinite(t) else iso(t)


def dates(r: dict) -> tuple[str, str]:
    """(expected date, 90% range) as text."""
    if r["need"] == 0:
        return "reached", "—"
    if r["k"] < MIN_K:
        return "too few to project", "—"
    return date(r["median"]), f"{date(r['lo'])} to {date(r['hi'])}"


def ledger_dir(a) -> tuple[str, str]:
    """(directory, source text); the ref is extracted read-only into a temporary folder."""
    if a.ledger:
        return a.ledger, a.ledger
    d = tempfile.mkdtemp(prefix="ledger-")
    raw = subprocess.run(["git", "archive", a.ref, "outcomes", "holdout", "research_forward", "holdout_manifest.json"], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", d], input=raw, check=True)
    sha, t = subprocess.run(["git", "log", "-1", "--format=%h %cI", a.ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return d, f"{a.ref} at {sha} ({t[:16].replace('T', ' ')} UTC)"


def as_of(d: str) -> float:
    """The newest line of the outcome log: the projection's own clock, so the same ledger always gives the same dates."""
    f = sorted(glob.glob(os.path.join(d, "outcomes", "*.jsonl")))[-1]
    with open(f) as fh:
        return float(max(epoch(json.loads(x)["logged_utc"]) for x in fh if x.strip()))


def table(rs: list[dict], first: str) -> list[str]:
    out = [f"| {first} | Decided so far | Trading days | Target | Expected date | 90% range | Deadline | Status |", "|---|---|---|---|---|---|---|---|"]
    for r in rs:
        name = r["name"] if first != "Arm and timeframe" else f"{r['group'][4:]}, {r['name']}"
        name = f"{r['group'].split()[1]}, {name}" if r["group"].startswith("breakout") else name
        when, rng = dates(r)
        out.append(f"| {name} | {r['k']} | {r['days']} | {r['target']} | {when} | {rng} | {r['deadline'] or '—'} | {status(r) or '—'} |")
    return out


def doc(rs: list[dict], source: str, now: float) -> str:
    g = lambda p: [r for r in rs if r["group"].startswith(p)]  # noqa: E731
    slow = [r for r in g("sweep") + g("breakout") if r["name"] in ("1h", "4h")]
    late, risk = ([r for r in slow if status(r) == s] for s in ("NOT in time", "at risk"))
    names = lambda x: "; ".join(f"{r['group']} {r['name']} ({dates(r)[0]})" for r in x) or "none"  # noqa: E731
    main_ = next((r for r in g("arm Treatment") if r["name"] == "1h" and r["target"] == 50), None)
    lines = [
        "# When do the forward records reach their sample size?", "",
        f"Generated by `audit/tools/forward_reachability.py --write` from {source}. Log read up to {dt.datetime.fromtimestamp(now, dt.timezone.utc):%Y-%m-%d %H:%M} UTC.",
        "Counts only: no win rate or result is read here, so this page cannot influence a verdict.", "",
        "- **Decided so far** is MEASURED (counted from the append-only ledger). **Dates** are projections, not measurements.",
        "- **NOT in time:** the expected date is after the deadline. **At risk:** the expected date is before it, but the late end of the range is not.",
        "- The sweep and breakout monitors have no registered deadline. The other forward tests end on 2027-06-30, so that date is used here to judge whether a sample is practical.", "",
        "## Sweeps: 100 decided per level timeframe (B31b-W7, amendment A3)", "", *table(g("sweep"), "Level timeframe"), "",
        "## Breakouts: 100 decided shadow trades per entry variant (B31b-W7)", "",
        "E1 enters at the confirmation close, E2 at the retest of the broken level. Only entries that passed their own checks count.", "", *table(g("breakout"), "Variant and timeframe"), "",
        "## Forward shadow test B31b: 100 decided timely trades per module", "", *table(g("shadow"), "Module"), "",
        "## Engine signals (B15e): 100 decided results", "", *table(g("engine"), "Test"), "",
        "## Holdout arms: 50 closed trades (PREREGISTRATION section 5), and the date of 100", "",
        "Counted under the current freeze key only.", "", *table(g("arm"), "Arm and timeframe"), "",
        "## Reading", ""]
    if main_:
        lines += [f"- **The primary decision** is the Treatment arm on 1h (Amendment 3): {main_['k']} of 50 trades after {main_['days']} trading days. Expected date of 50: {dates(main_)[0]}. "
                  + ("At this rate it ends as \"insufficient data\" on 2027-03-31, the registered deadline." if status(main_) == "NOT in time" else f"Status: {status(main_)}.")]
    lines += [f"- **1h and 4h samples not expected by {DEADLINE}:** {names(late)}. **At risk:** {names(risk)}.",
              "- Read together, 1h and 4h reach 100 sooner (rows \"1h and 4h together\").",
              "- Amendment K (`docs/PROPOSED_AMENDMENT_K.md`), approved on 23 December 2026, fixes how they are read. It counts from 23 December, 23:00 UTC, so the counts above are history; `audit/tools/amendment_k_read.py` shows the new ones."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger")
    ap.add_argument("--ref", default="origin/forward-ledger")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d, source = ledger_dir(a)
    now = as_of(d)
    rs = rows(d, now)
    if a.write:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(doc(rs, source, now))
        print(f"wrote {os.path.relpath(DOC, ROOT)}")
    elif a.json:
        print(json.dumps(rs, indent=1))
    else:
        print(f"{source}; as of {iso(now)}")
        for r in rs:
            when, rng = dates(r)
            print(f"{r['group']:<20}{r['name']:<20}{r['k']:>5} of {r['target']:<5}{when:>19}  {rng:<28}{status(r)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
