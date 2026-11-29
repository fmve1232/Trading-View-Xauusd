"""Entry-price accuracy of the phone entry alerts under ENTRY-ACC-1 (research/registrations/ENTRY-ACC-1.json). Read-only.

  python3 audit/tools/entry_accuracy.py --state alerts_state.json --notifications DIR --bars5 XAU_USD_5m.csv [--out evidence.json]

  --state          market-data branch: alerts_state.json (the C1 setups: confirming close, alert time, live price then, plan)
  --notifications  forward-ledger branch: notifications/ (every phone send, with its server-acceptance time)
  --bars5          market-data branch: one month of Twelve Data 5-minute bars (the drift study)

Reports, without changing anything:
  1. Every C1 setup that reached CONFIRMED: deviation of the live price at alert time from the entry, against the registered
     tolerance (0.30 x stop, both sides; the one-sided production LATE rule alongside). Grade PROXY: the live price is the
     Twelve Data mid, not the MT5 bid / ask, so none of it counts toward acceptance.
  2. Signal-to-alert latency: C1 (confirming close -> alert) and the engine's entry alerts (signal close -> server
     acceptance), read from the delivery log.
  3. The ceiling the current delay puts on any strategy: how often gold stays within the tolerance 5, 10 and 15 minutes after
     a bar close (active bars only: weekdays, range >= $0.60).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import sys
from datetime import datetime, timedelta

LATE_FRAC = 0.30          # alerts.plans.late_frac, the existing production LATE rule (declared 2026-11-03)
TF_SEC = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400}


def wilson(k: int, n: int, z: float = 1.96) -> list:
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def pct(a: list, q: float):
    if not a:
        return None
    s = sorted(a)
    return round(s[round(q * (len(s) - 1))], 2)


ACCEPTED = ("SERVER_ACCEPTED", "RETRY_SUCCEEDED")   # quantum/notify.py ACCEPTED


def c1_delivery(notif_dir: str | None) -> dict:
    """alert time -> delivery state of the C1 confirmation message (event key CONTENT:confirm_entry:<t_alert>:<hash>).
    An accepted state wins over a failed attempt for the same alert."""
    out: dict = {}
    if not notif_dir:
        return out
    for f in sorted(glob.glob(os.path.join(notif_dir, "*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                r = json.loads(line)
                for k in r.get("event_keys") or []:
                    p = k.split(":")
                    if len(p) > 2 and p[0] == "CONTENT" and p[1] == "confirm_entry" and p[2].isdigit():
                        t = int(p[2])
                        if out.get(t) not in ACCEPTED:
                            out[t] = r.get("state")
    return out


def c1_rows(state: dict, delivery: dict | None = None) -> list[dict]:
    """ENTRY-ACC-1: every C1 setup that reached CONFIRMED is eligible. When the delivery log is given, a confirmation whose
    message the server did not accept (or that is not in the log) counts as a failure, as registered ("lost alerts count
    as failures")."""
    c1 = state.get("c1") or {}
    out = []
    for s in list(c1.get("log") or []) + list(c1.get("open") or []):
        cf, pl = s.get("conf") or {}, s.get("plan") or {}
        if not cf or not pl:
            continue
        now = cf.get("now") or {}
        stop = abs(pl["sl"] - pl["entry"])
        tol = LATE_FRAC * stop
        sign = 1 if s["dir"] > 0 else -1
        dev = None if now.get("px") is None else round((now["px"] - pl["entry"]) * sign, 2)  # + = already moved its way
        t_alert = cf.get("t_alert")
        sent = None if delivery is None else delivery.get(t_alert, "NOT IN LOG")
        lost = sent is not None and sent not in ACCEPTED
        out.append({"id": s["id"], "dir": "BUY" if sign > 0 else "SELL", "entry": pl["entry"], "stop": round(stop, 2),
                    "tolerance": round(tol, 2), "price_at_alert": now.get("px"), "deviation": dev,
                    "within_both_sides": not lost and dev is not None and abs(dev) <= tol + 1e-9,
                    "within_late_rule": not lost and dev is not None and dev <= tol + 1e-9,
                    "delivery": sent, "lost": lost,
                    "latency_sec": (t_alert - cf["t"]) if t_alert else None, "status": s.get("status"), "grade": "PROXY",
                    # the price was read this long BEFORE the send; the operator acts later still, so the deviation at
                    # the action time is unmeasured and may be larger
                    "read_before_send_sec": (t_alert - now["t_px"]) if (t_alert and now.get("t_px")) else None,
                    "t_confirm": cf["t"], "t_done": s.get("t_done")})
    return sorted(out, key=lambda r: r["id"])


def bands(rows: list[dict]) -> dict:
    """ENTRY-ACC-1 A1: the share within $1, $2 and the tolerance (both sides); lost or unpriced setups are outside all."""
    n = len(rows)
    ok = [r for r in rows if not r.get("lost") and r["deviation"] is not None]
    out = {}
    for name, lim in (("within_1usd", 1.0), ("within_2usd", 2.0)):
        k = sum(abs(r["deviation"]) <= lim + 1e-9 for r in ok)
        out[name] = {"k": k, "n": n, "wilson95": wilson(k, n)}
    k = sum(r["within_both_sides"] for r in rows)
    out["within_tolerance"] = {"k": k, "n": n, "wilson95": wilson(k, n)}
    out["outside_tolerance"] = n - k
    return out


CLUSTER_SEC, CLUSTER_USD = 4 * 3600, 15.0   # A1: the production one-idea rule (same side, within 4 h and $15 of an open setup)


def clusters(rows: list[dict]) -> list[list[int]]:
    """ENTRY-ACC-1 A1 independence: a setup joins the cluster of an earlier same-side setup that was still open when it
    confirmed (t_done after its confirmation, or not done) and confirmed within 4 h and $15 of it."""
    out: list[list[int]] = []
    seen: list[tuple[dict, int]] = []
    for r in sorted(rows, key=lambda x: x["t_confirm"]):
        home = None
        for q, ci in seen:
            still_open = q.get("t_done") is None or q["t_done"] > r["t_confirm"]
            if (q["dir"] == r["dir"] and still_open and r["t_confirm"] - q["t_confirm"] <= CLUSTER_SEC
                    and abs(r["entry"] - q["entry"]) <= CLUSTER_USD):
                home = ci
                break
        if home is None:
            out.append([r["id"]])
            home = len(out) - 1
        else:
            out[home].append(r["id"])
        seen.append((r, home))
    return out


def engine_latency(notif_dir: str, kinds: tuple = ("OPEN", "REPEAT")) -> list[float]:
    """Signal close -> server acceptance for the engine's signal alerts (event keys OPEN / REPEAT:<tf>:<bar open>:<dir>).
    OPEN is a new idea; REPEAT is the same idea signalled again (one idea, one setup), so the two are also reported apart."""
    out = []
    for f in sorted(glob.glob(os.path.join(notif_dir, "*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                r = json.loads(line)
                if r.get("state") not in ("SERVER_ACCEPTED", "RETRY_SUCCEEDED"):
                    continue
                for k in r.get("event_keys") or []:
                    p = k.split(":")
                    if p[0] in kinds and len(p) > 2 and p[1] in TF_SEC:
                        out.append(r["t_end"] / 1000 - (int(p[2]) + TF_SEC[p[1]]))
                        break
    return out


def delivery_counts(notif_dir: str) -> dict:
    states = {}
    for f in sorted(glob.glob(os.path.join(notif_dir, "*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                s = json.loads(line).get("state")
                states[s] = states.get(s, 0) + 1
    return states


def drift(bars5: str, tol: float) -> dict:
    rows = []
    with open(bars5) as fh:
        for r in csv.reader(fh):
            if not r or not r[0][:1].isdigit():
                continue
            t = datetime.fromisoformat(r[0])
            _o, h, lo, c = (float(x) for x in r[1:5])
            if t.weekday() < 5 and h - lo >= 0.6:
                rows.append((t, c))
    px = dict(rows)
    out = {}
    for m in (5, 10, 15):
        d = [abs(px[t + timedelta(minutes=m)] - c) for t, c in rows if t + timedelta(minutes=m) in px]
        out[f"{m}min"] = {"n": len(d), "median": pct(d, .5), "p90": pct(d, .9), "p95": pct(d, .95),
                          "share_within_tolerance": round(sum(x <= tol for x in d) / len(d), 3) if d else None}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--notifications", required=True)
    ap.add_argument("--bars5", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    with open(a.state) as fh:
        rows = c1_rows(json.load(fh), c1_delivery(a.notifications))
    n = len(rows)
    k2 = sum(r["within_both_sides"] for r in rows)
    k1 = sum(r["within_late_rule"] for r in rows)
    lat = engine_latency(a.notifications)
    lat_open, lat_rep = engine_latency(a.notifications, ("OPEN",)), engine_latency(a.notifications, ("REPEAT",))
    tols = sorted({r["tolerance"] for r in rows}) or [round(LATE_FRAC * 13.0, 2)]
    tol = tols[0]   # every C1 plan so far has the $13 stop; a second tolerance would be reported below
    res = {
        "tool": "audit/tools/entry_accuracy.py", "registration": "ENTRY-ACC-1", "grade": "PROXY (Twelve Data mid at alert time)",
        "c1_eligible": n, "c1_rows": rows,
        "accuracy_both_sides": {"k": k2, "n": n, "rate": round(k2 / n, 3) if n else None, "wilson95": wilson(k2, n)},
        "accuracy_late_rule_one_side": {"k": k1, "n": n, "rate": round(k1 / n, 3) if n else None, "wilson95": wilson(k1, n)},
        "sample_needed": 100,
        "c1_lost": sum(r["lost"] for r in rows),
        "bands_a1": bands(rows),
        "clusters_a1": {"clusters": clusters(rows), "n_clusters": len(clusters(rows)), "n_setups": n,
                        # A1: when clusters < setups, the cluster bootstrap lower bound is used if it is below Wilson
                        "cluster_bootstrap_needed": len(clusters(rows)) < n},
        "latency_c1_sec": [r["latency_sec"] for r in rows],
        "price_read_before_send_sec": [r["read_before_send_sec"] for r in rows],
        "latency_engine_open_sec": {"n": len(lat_open), "p50": pct(lat_open, .5), "max": round(max(lat_open), 1) if lat_open else None},
        "latency_engine_repeat_sec": {"n": len(lat_rep), "p50": pct(lat_rep, .5), "max": round(max(lat_rep), 1) if lat_rep else None},
        "tolerances_seen": tols,
        "latency_engine_alerts_sec": {"n": len(lat), "p50": pct(lat, .5), "p90": pct(lat, .9), "p95": pct(lat, .95),
                                      "max": round(max(lat), 1) if lat else None},
        "delivery_states": delivery_counts(a.notifications),
        "drift_ceiling": {"tolerance": tol, **drift(a.bars5, tol)},
    }
    txt = json.dumps(res, indent=1)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(txt + "\n")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
