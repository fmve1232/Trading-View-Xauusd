"""audit/tools/spot_source_audit.py: the code facts it reports are true of this repository, and it finds every recorded
source however deep it sits. The run-by-run verdict needs the record branches, so it is in the evidence file
(docs/final_audit/evidence/spot_source_audit_2026-11-29.json), not here."""
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "audit", "tools"))
import spot_source_audit as A


def test_spot_is_tried_first_and_futures_last():
    f = A.code_facts()
    order = f["price_source_order"]
    assert order[0] == '"twelvedata:XAU/USD"' and "gc" in order[-1] and len(order) == 3
    assert f["spot_has_no_volume_gc_volume_used"] and f["website_data_quality_blocks_futures_price"]
    assert f["c1_alert_prints_source"]


def test_every_recorded_source_is_counted():
    acc = collections.Counter()
    A.sources_in({"c1": {"open": [{"src": "twelvedata:XAU/USD"}], "done": [{"x": {"price_source": "yahoo:GC=F"}}]},
                  "other": [[{"src": "twelvedata:XAU/USD"}]], "src": 5}, acc)
    assert acc == {"twelvedata:XAU/USD": 2, "yahoo:GC=F": 1}
