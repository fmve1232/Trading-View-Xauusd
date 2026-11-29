"""Which gold price the production engine ran on (operator 2026-11-29: "make sure that we are working on XAUUSD spot rate
and all other indicators are for validation and cross check"). Read-only.

  python3 audit/tools/spot_source_audit.py [--ledger-ref origin/forward-ledger] [--data-ref origin/market-data]
                                           [--out evidence.json]

The run manifests do not store the price source, so it is established from what each run wrote:
  - quantum/data/market.py tries Twelve Data XAU/USD spot first, then Yahoo XAUUSD=X spot, then Yahoo GC=F futures; a
    source's bars are written to the market-data store only when that source answered (store.save after a live fetch).
  - So a run whose manifest lists XAU_USD_<interval> files as changed fetched Twelve Data spot live in that run; a run
    that fell back to Yahoo spot would have written XAUUSD_X_<interval> files, which no run ever did.
  - GC=F files are written in every run by design: futures volume and the GC confirmation layer, never the price.
  - Every C1 setup records its source (alerts_state.json -> c1); every value is listed.
  - Both record branches' full histories are searched (git pickaxe) for any fallback source name.
The engine's use of the other series is read from the code: they enter its filters and votes, not its price.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INTERVALS = ("5m", "15m", "30m", "60m", "1d")


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def manifests(ref: str) -> list[dict]:
    names = [n for n in git("ls-tree", "--name-only", f"{ref}:manifests").split() if re.fullmatch(r"runs-\d{4}-\d{2}\.jsonl", n)]
    rows = []
    for n in sorted(names):
        rows += [json.loads(line) for line in git("show", f"{ref}:manifests/{n}").splitlines() if line.strip()]
    return rows


def sources_in(obj, acc: collections.Counter) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("src", "price_source") and isinstance(v, str):
                acc[v] += 1
            sources_in(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            sources_in(v, acc)


def code_facts() -> dict:
    with open(os.path.join(ROOT, "quantum", "data", "market.py"), encoding="utf-8") as f:
        mk = f.read()
    with open(os.path.join(ROOT, "quantum", "confirm.py"), encoding="utf-8") as f:
        cf = f.read()
    with open(os.path.join(ROOT, "quantum", "notify.py"), encoding="utf-8") as f:
        nt = f.read()
    with open(os.path.join(ROOT, "quantum", "confirm_entry.py"), encoding="utf-8") as f:
        ce = f.read()
    order = re.findall(r'candidates\.append\(\((f?"[^"]+")', mk)
    return {
        "price_source_order": order,
        "spot_has_no_volume_gc_volume_used": "yahoo:GC=F futures volume on spot bars" in mk,
        "website_data_quality_blocks_futures_price": 'add("source", False, "block", f"fallback to {src}: gold FUTURES' in cf,
        "phone_zone_watch_label_hardcoded_twelve_data": '"source": "Twelve Data mid, "' in nt,
        "c1_alert_prints_source": "DATA: {s.get('src') or 'price source not recorded'}" in ce,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger-ref", default="origin/forward-ledger")
    ap.add_argument("--data-ref", default="origin/market-data")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows = manifests(a.ledger_ref)
    per = {}
    for iv in INTERVALS:
        per[iv] = {"xau_usd_spot_written": sum(any(p.startswith(f"XAU_USD_{iv}/") for p in r["changed"]) for r in rows),
                   "yahoo_spot_written": sum(any(p.startswith(f"XAUUSD_X_{iv}/") for p in r["changed"]) for r in rows),
                   "gc_futures_written": sum(any(p.startswith(f"GC_F_{iv}/") for p in r["changed"]) for r in rows)}
    dirs = sorted({p.split("/")[0] for r in rows for p in r["changed"]})
    c1 = collections.Counter()
    sources_in(json.loads(git("show", f"{a.data_ref}:alerts_state.json")), c1)
    pick = {}
    for pat in ("yahoo:GC=F", "yahoo:XAUUSD=X"):
        for ref in (a.ledger_ref, a.data_ref):
            out = git("log", "--format=%H", f"-S{pat}", ref, "--", ".", ":!*.csv")
            pick[f"{pat} in {ref}"] = len(out.split())
    freeze = collections.Counter(r.get("freeze_key") for r in rows)
    out = {
        "tool": "audit/tools/spot_source_audit.py",
        "refs": {a.ledger_ref: git("rev-parse", a.ledger_ref).strip(), a.data_ref: git("rev-parse", a.data_ref).strip()},
        "runs": len(rows), "first_run_utc": rows[0]["run_utc"], "last_run_utc": rows[-1]["run_utc"],
        "freeze_keys": dict(freeze),
        "per_interval": per,
        "store_dirs_ever_written": dirs,
        "yahoo_spot_store_ever_written": any(d.startswith("XAUUSD_X") for d in dirs),
        "c1_setup_sources": dict(c1),
        "fallback_name_in_record_history": pick,
        "code": code_facts(),
    }
    need = ("5m", "15m", "60m", "1d")
    out["verdict"] = ("SPOT IN EVERY RUN" if all(per[i]["xau_usd_spot_written"] == len(rows) for i in need)
                      and not out["yahoo_spot_store_ever_written"] and set(c1) <= {"twelvedata:XAU/USD"}
                      and not any(pick.values()) else "CHECK BY HAND")
    txt = json.dumps(out, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(txt + "\n")
    print(txt)
    return 0 if out["verdict"] == "SPOT IN EVERY RUN" else 1


if __name__ == "__main__":
    sys.exit(main())
