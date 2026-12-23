"""Is every forward trade under the freeze key that was active when it was entered? (audit gap GA-21; read-only)

  python audit/tools/freeze_key_audit.py [--ledger DIR | --ref origin/forward-ledger]     exit 1 on an unexplained exception
  python audit/tools/freeze_key_audit.py --write     docs/FREEZE_KEY_LOG.md and research/lineage/h6_pre_f_trades.json

Checks: (1) the key windows follow each other without a gap or an overlap; (2) every key has a row with an approval in
research/lineage/freeze_key_log.json; (3) every trade carries a key of its own arm and was entered inside that key's window;
(4) every live ledger holds only the current key, except a closed arm, whose final record is copied to the labelled file and
listed as an explained exception; (5) the arms' manifests restart together with the engine."""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG = os.path.join(ROOT, "research", "lineage", "freeze_key_log.json")
ISOLATED = os.path.join(ROOT, "research", "lineage", "h6_pre_f_trades.json")
DOC = os.path.join(ROOT, "docs", "FREEZE_KEY_LOG.md")
ENGINE_ARMS = ("treatment", "control", "challenger")
OPEN_END = "9999"


def ts(s: str) -> float:
    return float("inf") if s == OPEN_END else dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def jload(p: str):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def windows(man: dict) -> list[dict]:
    return [{"key": h.get("freeze_key"), "version": h.get("engine_version"), "start": h["freeze_utc"], "end": h.get("ended_utc") or OPEN_END} for h in [*(man.get("history") or []), man]]


def trades(d: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(d, "holdout", "*_*.json")) + glob.glob(os.path.join(d, "holdout", "archive", "*_*.json"))):
        name = os.path.basename(f)[:-5]
        if name.startswith("manifest_"):
            continue
        tf, arm = name.split("_", 1)
        out += [{**t, "_tf": tf, "_arm": arm, "_live": os.path.basename(os.path.dirname(f)) != "archive"} for t in jload(f)]
    return out


def audit(d: str, log: dict) -> dict:
    man, bad, explained = jload(os.path.join(d, "holdout_manifest.json")), [], collections.Counter()
    W = windows(man)
    for a, b in zip(W, W[1:]):
        if a["key"] and b["start"] != a["end"]:
            bad.append(f"window of {a['key']} ends {a['end']}, the next starts {b['start']}")
    rows = {r["freeze_key"]: r for r in log["keys"]}
    for w in W:
        r = rows.get(w["key"])
        if r is None:
            bad.append(f"key {w['key']} has no row in freeze_key_log.json")
        elif not str(r.get("approval") or "").strip():
            bad.append(f"key {w['key']} has no approval")
    bad += [f"freeze_key_log.json has a key the ledger does not know: {k}" for k in rows if k not in {w["key"] for w in W}]
    win = {w["key"]: (ts(w["start"]), ts(w["end"])) for w in W if w["key"]}
    arm_keys, closed = {}, log.get("closed_arms", {})
    for f in glob.glob(os.path.join(d, "holdout", "manifest_*.json")):
        arm, m = os.path.basename(f)[9:-5], jload(f)
        arm_keys[arm] = {x["key"]: (ts(x["start"]), ts(x["end"])) for x in windows(m) if x["key"]}
        if arm not in closed and m["freeze_key"].rsplit(":", 1)[0] != man["freeze_key"]:
            bad.append(f"arm {arm}: its key is not the current engine key")
        if arm in closed and ts(m["freeze_utc"]) >= ts(closed[arm]["since"]):
            bad.append(f"arm {arm} is closed but restarted at {m['freeze_utc']}")
    per, isolated = collections.OrderedDict((w["key"], collections.Counter()) for w in W), []
    for t in trades(d):
        k, where = t.get("freeze_key") or "", f"{t['_tf']}_{t['_arm']} {t.get('entry_time')}"
        base = ":".join(k.split(":")[:2])
        own = win if t["_arm"] in ENGINE_ARMS else arm_keys.get(t["_arm"], {})
        if base not in per:
            bad.append(f"{where}: unknown key {k}")
            continue
        per[base]["live" if t["_live"] else "archive"] += 1
        if k not in own:
            bad.append(f"{where}: key {k} is not a key of its arm")
            continue
        a, b = own[k]
        if t["_arm"] in closed:
            b = min(b, ts(closed[t["_arm"]]["since"]))
        at = ts(t["entry_time"])
        if not a <= at < b:
            bad.append(f"{where}: entered {'before its key started' if at < a else 'after its key ended'}")
        if t["_arm"] in closed:
            isolated.append(t)
        if t["_live"] and base != man["freeze_key"]:
            if t["_arm"] in closed:
                explained[f"{t['_arm']}: closed arm, its final record stays in the live file"] += 1
            else:
                bad.append(f"{where}: an old key in a live ledger")
    return {"windows": W, "per_key": per, "problems": bad, "explained": dict(explained), "isolated": isolated, "current": man["freeze_key"], "trades": sum(sum(c.values()) for c in per.values())}


def isolated_file(r: dict, log: dict) -> dict:
    keep = lambda t: {"timeframe": t["_tf"], "file": ("holdout/" if t["_live"] else "holdout/archive/") + f"{t['_tf']}_{t['_arm']}.json", **{k: v for k, v in t.items() if not k.startswith("_")}}  # noqa: E731
    return {"label": "ISOLATED: arm H6 before Amendment F. Never pool these trades with another key or arm.", "why": log["closed_arms"]["h6"]["why"],
            "source": "forward-ledger, copied unchanged; the originals stay there", "trades": [keep(t) for t in sorted(r["isolated"], key=lambda t: (t["entry_time"], t["_tf"]))]}


def day(s: str) -> str:
    return "now" if s == OPEN_END else s[:16].replace("T", " ")


def doc(r: dict, log: dict, src: str) -> str:
    rows = {x["freeze_key"]: x for x in log["keys"]}
    L = ["# Freeze key log", "", f"Generated by `audit/tools/freeze_key_audit.py --write` from {src} and `research/lineage/freeze_key_log.json`. Counts are MEASURED from the ledger; approvals are RECORDED.", "",
         "The freeze key is the fingerprint of the engine's settings and code. A change of either starts a new forward test and archives the old one.", "",
         f"- **Current key:** `{r['current']}`.", f"- **Trades checked:** {r['trades']:,}, each against the window of its own key.",
         f"- **Unexplained exceptions:** {len(r['problems'])}.",
         f"- **Explained exceptions:** {sum(r['explained'].values())} trades of arm H6 stay in the live files under the key before Amendment F, because the arm was closed. "
         f"With its archived trades that makes {len(r['isolated'])}, copied to `research/lineage/h6_pre_f_trades.json`.", "",
         "## Every key", "", "| Key (settings : code) | Version | Start (UTC) | End (UTC) | Days | Trades | Amendment | What changed | Approval |", "|---|---|---|---|---|---|---|---|---|"]
    for w in r["windows"]:
        x = rows.get(w["key"], {})
        days = "running" if w["end"] == OPEN_END else f"{(ts(w['end']) - ts(w['start'])) / 86400:.1f}"
        L.append(f"| {'`' + w['key'] + '`' if w['key'] else 'none'} | {w['version']} | {day(w['start'])} | {day(w['end'])} | {days} | {sum(r['per_key'][w['key']].values()):,} | {x.get('amendment', '—')} | {x.get('change', '—')} | {x.get('approval', '**MISSING**')} |")
    L += ["", "Three early approvals were given in chat and no quote was kept. From Amendment 14 on, the operator's words are quoted.", "",
          "## Pooling", "", "Trades of different keys are different tests. `forward_stats.py`, `forward_report.py` and `forward_matched.py` read one key at a time, and `risk_analytics.py` groups by key, so H6 never enters another arm's figures.", "",
          "## Changing the key", "", "1. Write the amendment in `audit/PREREGISTRATION.md` before any code, with the operator's words.",
          "2. Add the key's row to `research/lineage/freeze_key_log.json`, with the approval.", "3. After the first run on the new key, run this tool. It fails while the row or the approval is missing."]
    return "\n".join(L) + "\n"


def source(a) -> tuple[str, str]:
    if a.ledger:
        return a.ledger, a.ledger
    d = tempfile.mkdtemp(prefix="ledger-")
    raw = subprocess.run(["git", "archive", a.ref, "holdout", "holdout_manifest.json"], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", d], input=raw, check=True)
    sha, t = subprocess.run(["git", "log", "-1", "--format=%h %cI", a.ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return d, f"{a.ref} at {sha} ({t[:16].replace('T', ' ')} UTC)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger")
    ap.add_argument("--ref", default="origin/forward-ledger")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    d, src = source(a)
    log = jload(LOG)
    r = audit(d, log)
    if a.write:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(doc(r, log, src))
        with open(ISOLATED, "w", encoding="utf-8") as f:
            json.dump(isolated_file(r, log), f, indent=1, ensure_ascii=False)
            f.write("\n")
        print(f"wrote {os.path.relpath(DOC, ROOT)} and {os.path.relpath(ISOLATED, ROOT)}")
    print(f"{src}\n{len(r['windows'])} keys, {r['trades']:,} trades checked; current key {r['current']}")
    for k, n in r["explained"].items():
        print(f"explained: {n} trades, {k}")
    print(f"isolated trades of closed arms: {len(r['isolated'])}\nunexplained exceptions: {len(r['problems'])}")
    print("\n".join("  " + p for p in r["problems"][:20]), end="\n" if r["problems"] else "")
    return 1 if r["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
