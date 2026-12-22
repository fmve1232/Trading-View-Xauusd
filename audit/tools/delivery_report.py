"""Phone delivery by day: sent, accepted by ntfy, confirmed on the phone, failed, retried (audit decision D-04; read-only).

  python audit/tools/delivery_report.py [--dir <notifications> | --ref origin/forward-ledger] [--write | --json]
  python audit/tools/delivery_report.py --trace 2026-11-22T23:52     every attempt of that minute and what followed

Source: forward-ledger/notifications, one JSON line per attempt, append-only. A MESSAGE is one (notif_key, t_run); its attempts are lines
of that message, so one lost message with two attempts is one loss, not two.
  sent        an HTTP request was made
  accepted    ntfy's server answered 2xx. This is NOT delivery to the device
  confirmed   a person saw it on the phone (research/lineage/device_confirmations.json). Nothing reports this automatically
  lost        no attempt was accepted
  retried     a second request was made; `saved` when it was accepted
The fast lane sends from Cloudflare and keeps its own status; only the messages the website took over from it are in this log."""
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
DOC = os.path.join(ROOT, "docs", "DELIVERY_REPORT.md")
SEEN = os.path.join(ROOT, "research", "lineage", "device_confirmations.json")
WARN = "DELIVERY WARNING"


def utc(t: float, f: str = "%Y-%m-%d %H:%M") -> str:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(f)


def read(d: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
        with open(f, encoding="utf-8") as fh:
            out += [json.loads(x) for x in fh if x.strip()]
    return out


def messages(rows: list[dict]) -> list[dict]:
    by: dict = collections.OrderedDict()
    for r in rows:
        by.setdefault((r["notif_key"], r["t_run"]), []).append(r)
    out = []
    for (key, t), a in by.items():
        parts: dict = {}
        for r in a:
            p = (r.get("channel"), r.get("part"))
            parts[p] = parts.get(p, False) or bool(r.get("ok"))
        retry = [r for r in a if r.get("attempt") == 2 and r.get("request", True)]
        out.append({"key": key, "t": t, "stream": a[0].get("stream"), "channel": a[0].get("channel"), "attempts": sum(bool(r.get("request", True)) for r in a),
                    "accepted": all(parts.values()), "partly": any(parts.values()) and not all(parts.values()), "retried": bool(retry),
                    "saved": bool(retry) and any(r.get("ok") for r in retry), "http": sorted({str(r.get("http") or "no answer") for r in a if not r.get("ok")}),
                    "events": a[0].get("event_keys") or [], "first": a[0].get("first"), "rows": a})
    return out


def duplicates(ms: list[dict]) -> list[str]:
    """An event accepted in two different messages, or one message key accepted in two runs: the idempotency key failed."""
    ev, keys = collections.defaultdict(set), collections.defaultdict(set)
    for m in ms:
        if m["accepted"]:
            keys[(m["channel"], m["key"])].add(m["t"])
            for e in m["events"]:
                ev[(m["channel"], e)].add(m["key"])
    return [f"key {k[1]} accepted in {len(v)} runs" for k, v in keys.items() if len(v) > 1] + [f"event {k[1]} in {len(v)} messages" for k, v in ev.items() if len(v) > 1]


def by_day(ms: list[dict], seen: list[dict]) -> list[dict]:
    d: dict = collections.OrderedDict()
    for m in ms:
        x = d.setdefault(utc(m["t"], "%Y-%m-%d"), collections.Counter())
        x["messages"] += 1
        x["attempts"] += m["attempts"]
        x["accepted"] += m["accepted"]
        x["lost"] += not m["accepted"]
        x["retried"] += m["retried"]
        x["saved"] += m["saved"]
    tests = collections.Counter()
    for s in seen:
        tests[s["sent_utc"][:10]] += s["alerts"]
    return [{"day": k, **{f: v[f] for f in ("messages", "attempts", "accepted", "lost", "retried", "saved")}, "tests_confirmed": tests.get(k, 0)} for k, v in sorted(d.items())]


def followed(ms: list[dict], lost: dict) -> dict | None:
    """The next accepted message: it carries a warning line that names the loss."""
    return next((m for m in ms if m["t"] > lost["t"] and m["accepted"] and any(WARN in (r.get("text") or "") for r in m["rows"])), None)


def report(rows: list[dict], seen: list[dict]) -> dict:
    ms = messages(rows)
    lost = [m for m in ms if not m["accepted"]]
    bursts = collections.OrderedDict()
    for m in lost:
        bursts.setdefault(m["t"], []).append(m)
    return {"messages": len(ms), "attempts": sum(m["attempts"] for m in ms), "accepted": sum(m["accepted"] for m in ms), "lost": len(lost), "retried": sum(m["retried"] for m in ms),
            "saved": sum(m["saved"] for m in ms), "duplicates": duplicates(ms), "days": by_day(ms, seen),
            "losses": [{"t": utc(t), "messages": len(v), "events": [e for m in v for e in m["events"]], "attempts": sum(m["attempts"] for m in v), "http": sorted({h for m in v for h in m["http"]}),
                        "warned": utc(w["t"]) if (w := followed(ms, v[0])) else None} for t, v in bursts.items()],
            "tests_confirmed": sum(s["alerts"] for s in seen), "first": utc(ms[0]["t"]) if ms else None, "last": utc(ms[-1]["t"]) if ms else None}


def trace(rows: list[dict], minute: str) -> list[str]:
    ms, out = messages(rows), []
    for m in [m for m in ms if utc(m["t"], "%Y-%m-%dT%H:%M") == minute]:
        out.append(f"message {m['key']} ({m['stream']}): {', '.join(m['events'])}")
        for r in m["rows"]:
            out.append(f"  attempt {r['attempt']} at {utc(r['t_start'] / 1000 if r.get('t_start') else r['t'], '%H:%M:%S')}: HTTP {r.get('http')}, {r['state']}")
        if not m["accepted"]:
            f = followed(ms, m)
            out.append(f"  outcome: LOST. The phone was told at {utc(f['t'])} UTC, inside the next message: \"{f['rows'][0]['text'].splitlines()[0]}\"" if f else "  outcome: LOST; no later warning found")
        else:
            out.append("  outcome: accepted by ntfy")
    return out or [f"no message was sent at {minute} UTC"]


def pc(a: int, b: int) -> str:
    return "—" if not b else f"{100 * a / b:.1f}%"


def doc(r: dict, src: str, tr: list[str]) -> str:
    L = ["# Phone delivery report", "", f"Generated by `audit/tools/delivery_report.py --write` from {src}. All counts are MEASURED from the recorded attempts.", "",
         "**\"Accepted by ntfy\" is not \"delivered to the phone\".** ntfy reports only that its server took the message. Nothing reports what the phone showed.",
         f"The only proof of delivery is a person who saw the alert: {r['tests_confirmed']} test alerts on 22 December 2026 (`research/lineage/device_confirmations.json`).", "",
         "## Total", "", "| Measure | Count | Rate |", "|---|---|---|",
         f"| Messages, {r['first']} to {r['last']} UTC | {r['messages']:,} | |",
         f"| Accepted by ntfy | {r['accepted']:,} | {pc(r['accepted'], r['messages'])} |",
         f"| Lost: no attempt accepted | {r['lost']} | {pc(r['lost'], r['messages'])} |",
         f"| Retried after a failed first attempt | {r['retried']} | {pc(r['retried'], r['messages'])} |",
         f"| Retries that were accepted | {r['saved']} | {pc(r['saved'], r['retried'])} of the retries |",
         f"| The same event accepted twice | {len(r['duplicates'])} | |",
         "| Confirmed on the phone, ordinary alerts | not measurable | |", "",
         "## Every loss", "", "| When (UTC) | Alerts lost | Attempts | Server answer | Phone warned at |", "|---|---|---|---|---|"]
    L += [f"| {x['t']} | {x['messages']} | {x['attempts']} | {', '.join('HTTP ' + h if h.isdigit() else h for h in x['http'])} | {x['warned'] or 'no warning found'} |" for x in r["losses"]]
    L += ["", "HTTP 429 means too many requests: ntfy limits senders by address, and GitHub's machines share theirs. After a run's first refused message the later ones get one attempt each.", "",
          "## The loss of 22 November 2026, 23:52 UTC", "", "```", *tr, "```", "",
          "Earlier audit packs counted this as two lost alerts. It was **one alert with two refused attempts**.", "",
          "## How a message is protected", "",
          "- **Idempotency key.** Each message carries a key made from its events. Before a second attempt the system asks ntfy whether the first one arrived.",
          "- **Retry.** One second attempt, 30 seconds after a 429 and 5 seconds after other errors.",
          "- **Notice.** A loss is named in the next message that gets through.",
          "- **Fast alerts** go out from Cloudflare first. A refused one is sent from GitHub at once (since 22 December 2026) and by the website's run after that. The lane keeps its own status, so only the website's part is in this log.", "",
          "## By day", "", "| Day | Messages | Attempts | Accepted by ntfy | Lost | Retried | Saved by retry | Test alerts confirmed on the phone |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {d['day']} | {d['messages']} | {d['attempts']} | {d['accepted']} ({pc(d['accepted'], d['messages'])}) | {d['lost']} | {d['retried']} | {d['saved']} | {d['tests_confirmed'] or '—'} |" for d in r["days"]]
    return "\n".join(L) + "\n"


def source(a) -> tuple[str, str]:
    if a.dir:
        return a.dir, a.dir
    d = tempfile.mkdtemp(prefix="notif-")
    raw = subprocess.run(["git", "archive", a.ref, "notifications"], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", d], input=raw, check=True)
    sha, t = subprocess.run(["git", "log", "-1", "--format=%h %cI", a.ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return os.path.join(d, "notifications"), f"{a.ref} at {sha} ({t[:16].replace('T', ' ')} UTC)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir")
    ap.add_argument("--ref", default="origin/forward-ledger")
    ap.add_argument("--trace", metavar="YYYY-MM-DDTHH:MM")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d, src = source(a)
    rows = read(d)
    if a.trace:
        print("\n".join(trace(rows, a.trace)))
        return 0
    with open(SEEN, encoding="utf-8") as f:
        r = report(rows, json.load(f)["confirmations"])
    if a.write:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(doc(r, src, trace(rows, "2026-11-22T23:52")))
        print(f"wrote {os.path.relpath(DOC, ROOT)}")
    elif a.json:
        print(json.dumps(r, indent=1))
    else:
        print(f"{src}\n{r['messages']:,} messages, {r['first']} to {r['last']} UTC: {r['accepted']:,} accepted by ntfy ({pc(r['accepted'], r['messages'])}), {r['lost']} lost; "
              f"{r['retried']} retried, {r['saved']} saved; {len(r['duplicates'])} duplicates; ordinary alerts confirmed on the phone: not measurable ({r['tests_confirmed']} test alerts confirmed)")
        for x in r["days"]:
            print(f"{x['day']}  messages {x['messages']:>4}  accepted {pc(x['accepted'], x['messages']):>6}  lost {x['lost']:>2}  retried {x['retried']:>2}  saved {x['saved']:>2}")
    return 1 if r["duplicates"] else 0


if __name__ == "__main__":
    sys.exit(main())
