"""Mutation test of the hourly live-tick source check, audit/tools/tick_source_check.py (operator 2026-12-16: "please
ensure that we have an independent and cloud source of live tick data before implementation"): each mutant breaks one
promise of the check on a scratch copy (a threshold, a retry rule, a redaction layer, the holiday rule, the pass rule, the
aggregates-only record), and tests/test_tick_source_check.py must fail on it. A mutant that survives means that promise is
not really tested.

  python3 audit/tools/tick_check_mutation.py

Standard library and pytest only. Each scratch copy is made in a fresh temporary directory carrying a marker file, and
only a directory with that marker is ever deleted. Exit code 0 when every mutant is killed.

Left out as equivalent: "an hour counts on the calendar with >= 30 open minutes" against "> 0": New York's shut
boundaries (17:00, 18:00) fall on whole UTC hours, so every hour is wholly open or wholly shut and both count the same."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARK = ".tick_check_mutation_scratch"
src = open(os.path.join(ROOT, "audit", "tools", "tick_source_check.py"), encoding="utf-8").read()
M = [("HOUR_COVERAGE = 0.98", "HOUR_COVERAGE = 0.90", "coverage threshold loosened"),
     ("HOUR_MEDIAN = 0.50", "HOUR_MEDIAN = 1.00", "median threshold loosened"),
     ('    return text.replace(v, "***") if len(v) >= 8 else text', '    return str(text)', "key no longer redacted"),
     ("    text = re.sub(", "    text = str(text) or re.sub(", "url key pattern no longer redacted"),
     ("for wait in (0, 30):", "for wait in (0, 30, 60):", "a second Dukascopy retry"),
     ("            if e.code != 429:\n                break", "            pass", "retries on any refusal"),
     ("prem = statistics.median(ref[t][3] - relay[t][3] for t in both) if basis else 0.0", "prem = 0.0", "futures premium kept"),
     ("        if all(gold_shut(datetime.fromtimestamp(t, UTC)) for t in range(a0, a0 + 3600, 60)):", "        if False:", "calls spent on a shut hour"),
     ("    if rl.get(\"paused\"):\n        return \"PAUSED\"\n", "", "paused hour not flagged"),
     ("or m[\"paused_hours\"]:", ":", "paused hours ignored by the pass rule"),
     ("h[min(int(x / BIN + 1e-9), NBINS - 1)] += 1", "h[min(int(x / BIN + 1e-9) + 1, NBINS - 1)] += 1", "histogram off by one bin"),
     ("        div = min((1000.0, 100.0, 10.0, 100000.0), key=lambda d: abs(mid0 / d - ref_level))", "        div = 100.0", "fixed Dukascopy point size"),
     ("(wd <= 3 and hr == 17)", "(wd <= 3 and hr == 16)", "wrong daily break"),
     ("if len(mk) < PASS[\"min_hours\"] or", "if", "no minimum number of hours"),
     ("return (now - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)", "return now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)", "hour checked too early"),
     ("    return any(ok for ok, _ in others) and not any(ok and n for ok, n in others)", "    return False", "holiday hours counted as market hours"),
     ("    return any(ok for ok, _ in others) and not", "    return not", "a holiday without a second source"),
     ("(du.get(\"ok\"), du.get(\"ticks\"))]", "]", "Dukascopy ticks ignored by the holiday rule"),
     ("    mk = [r for r in rs if r[\"verdict\"] not in (\"CLOSED\", \"NO_TRADE\")]", "    mk = [r for r in rs if r[\"verdict\"] != \"CLOSED\"]", "holidays fail the pass rule"),
     ("    for wait in (0, 15):", "    for wait in (0,):", "no relay retry"),
     ("            if e.code < 500:", "            if e.code < 400:", "relay retried on a 4xx"),
     ("            rec[\"relay\"][\"first_try\"] = relay_err", "            pass", "relay retry not recorded"),
     ("statistics.median(relay[t][3] - ref[t][3] for t in both)", "statistics.median(ref[t][3] - relay[t][3] for t in both)", "bias sign flipped"),
     ("cal += t >= start and sum(not gold_shut(", "cal += t >= start and sum(gold_shut(", "calendar counts shut hours"),
     ("    while t < min(end, last):", "    while t < end:", "calendar counts uncheckable hours"),
     ("range=2d", "range=1d", "futures answer too short at the session change"),
     ("    if (ct.get(\"meta\") or {}).get(\"configured\"):", "    if False:", "cTrader never compared"),
     ("rec[\"ct_td\"] = compare(ctm, td_minutes(td, h0), market)", "rec[\"ct_td\"] = compare(td_minutes(td, h0), ctm, market)", "cTrader vs Twelve Data reversed"),
     ("        if h0.minute or h0 + timedelta(hours=1) > now:", "        if False:", "an unfinished hour logged"),
     ("        if not a.force and any(", "        if False and any(", "an hour checked again on every site run"),
     ("        if not a.force and any(", "        if any(", "a named re-check refused"),
     ("\"last_tick_age_s\": round", "\"last_price\": (m.get(\"last\") or 4300.5), \"last_tick_age_s\": round", "a price stored in the record")]


def run(a: str, b: str) -> bool:
    """True when the tests fail on the mutant (killed)."""
    t = tempfile.mkdtemp(prefix="tickmut_")
    open(os.path.join(t, MARK), "w").close()
    try:
        os.makedirs(os.path.join(t, "audit", "tools"))
        os.makedirs(os.path.join(t, "tests"))
        with open(os.path.join(t, "audit", "tools", "tick_source_check.py"), "w", encoding="utf-8") as f:
            f.write(src.replace(a, b))
        shutil.copy(os.path.join(ROOT, "tests", "test_tick_source_check.py"), os.path.join(t, "tests"))
        shutil.copytree(os.path.join(ROOT, "quantum"), os.path.join(t, "quantum"), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(ROOT, ".github", "workflows"), os.path.join(t, ".github", "workflows"))     # one test reads the workflow
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", os.path.join(t, "tests", "test_tick_source_check.py")],
                           capture_output=True, text=True, cwd=t)
        return r.returncode != 0
    finally:
        if os.path.exists(os.path.join(t, MARK)):
            shutil.rmtree(t)


def main() -> int:
    killed = 0
    for a, b, name in M:
        if src.count(a) != 1:
            print(f"MISAIMED {name}: the original text occurs {src.count(a)} times")
            return 2
        k = run(a, b)
        killed += k
        print("KILLED  " if k else "SURVIVED", name)
    print(f"{killed} of {len(M)} mutants killed")
    return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
