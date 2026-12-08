"""B36 and B37 are closed (operator decision 2026-12-08, docs/DECISION_LOG.md): their registrations, code, tests, results,
reports, evidence, tools and trial-log lines stay byte-for-byte as recorded in docs/multibot/evidence/B36_B37_MANIFEST.sha256."""
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")
MANIFEST = os.path.join(ROOT, "docs", "multibot", "evidence", "B36_B37_MANIFEST.sha256")


def _entries():
    for line in open(MANIFEST):
        digest, path = line.rstrip("\n").split("  ", 1)
        yield digest, path


def test_every_b36_b37_record_is_unchanged():
    entries = list(_entries())
    assert len(entries) >= 33
    for digest, path in entries:
        if path.startswith("research/trials.jsonl#"):
            lines = [x for x in open(os.path.join(ROOT, "research", "trials.jsonl")) if json.loads(x).get("registration") in ("B36", "B37")]
            assert len(lines) == 30
            assert hashlib.sha256("".join(lines).encode()).hexdigest() == digest, "B36 / B37 trial-log lines changed"
        else:
            assert hashlib.sha256(open(os.path.join(ROOT, path), "rb").read()).hexdigest() == digest, path


def test_method_e_stays_rejected_in_the_record():
    rej = open(os.path.join(ROOT, "research", "REJECTIONS.md")).read()
    log = open(os.path.join(ROOT, "docs", "DECISION_LOG.md")).read()
    assert "Method E" in rej and "REJECTED" in rej
    assert "NO VALIDATED EDGE = NO TRADE" in log and "8dd8f592" in log
