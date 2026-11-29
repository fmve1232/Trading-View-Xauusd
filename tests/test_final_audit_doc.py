"""docs/final_audit/FINAL_AUDIT_2026-11-28.md is generated from its evidence files (audit/tools/final_audit_doc.py); the
committed document must be exactly what the evidence gives, so no number in it can be typed in or left stale."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import final_audit_doc


def test_the_final_audit_matches_its_evidence():
    assert final_audit_doc.main(["--check"]) == 0


def test_a_suite_log_without_skip_reasons_is_not_reported_as_having_none():
    d = {"suites": {"suite_x.txt": "..\n1 passed, 2 skipped in 1.0s\n", "suite_y.txt": "SKIPPED [1] t.py:3: no lib\n1 passed, 1 skipped in 1s\n",
                    "suite_z.txt": "3 passed in 1s\n"}}
    L = []
    final_audit_doc.item6(L, d)
    txt = "\n".join(L)
    assert "2 skipped; reasons not printed" in txt and "t.py:3: no lib" in txt and "| none |" in txt
