"""Exchange holidays on which gold does not trade although the weekday calendar (data/sources.py gold_shut) says it does.

Why: Twelve Data prints a carried-forward quote with a few cents of jitter while gold is shut. gold_shut removes it at weekends and in
the daily break, not on holidays. After the early close of 24 December 2026 the sweep and breakout monitors took that jitter for real
bars and sent alerts (docs/data/HOLIDAY_GUARD.md). gold_shut itself is part of the frozen engine and is not changed.

Used by breakouts._bars (so also by sweeps and the fast lane's levels), keyzones.bars, the quantum-site gate job (no run while shut) and Amendment K's
reading. scheduler/worker.js HOLIDAYS (scheduler, relay, fast lane) and site/app.js HOLIDAYS are copies;
tests/test_holidays.py keeps the three equal. Standard library only: the gate job runs this file on its own.

  python quantum/holidays.py [--at 2026-12-25T12:00Z]      prints "shut <name>" or "open"

Closures are full days from CME's holiday calendar, from the last close to the next open. An early close is entered only once it is
measured or published (CME fixes the hours about two weeks ahead): 24 December 2026, 18:45 UTC, is where OANDA and the operator's MT5 stopped."""
from __future__ import annotations

import sys
import time
from datetime import datetime, timezone

CLOSED = (("2026-12-24T18:45Z", "2026-12-27T23:00Z", "Christmas"),
          ("2026-12-31T22:00Z", "2027-01-03T23:00Z", "New Year"),
          ("2027-03-25T21:00Z", "2027-03-28T22:00Z", "Good Friday"))


def epoch(iso: str) -> int:
    return int(datetime.strptime(iso, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc).timestamp())


SPANS = tuple((epoch(a), epoch(b), name) for a, b, name in CLOSED)


def shut(t: float) -> str | None:
    """The holiday's name when gold is shut for it at t (seconds, UTC), else None. A bar belongs to it by its opening time."""
    return next((name for a, b, name in SPANS if a <= t < b), None)


def shut_bar(t: float, sec: int) -> str | None:
    """The holiday's name when a whole bar of sec seconds that opens at t lies inside it, else None. The 4-hour bar across the reopening
    opens at 22:00 UTC, inside the closure, but the engine builds it from the hours after 23:00 only: it is a real bar."""
    return shut(t) if shut(t + max(sec, 1) - 1) else None


def no_run(t: float) -> str | None:
    """As shut(), but the slot right after the close still runs: it carries the last real bar (scheduler/worker.js runSlot)."""
    return shut(t) if shut(t - 900) else None


if __name__ == "__main__":
    at = epoch(sys.argv[sys.argv.index("--at") + 1]) if "--at" in sys.argv else time.time()
    name = no_run(at)
    print(f"shut {name}" if name else "open")
