"""QPEE-SQ1's tables are generated from its result files (quantum/research/qpee_sq1_report.py), never typed by hand:
an end-to-end development result on synthetic ticks renders every candidate and cell, and the 2009 section says why it
was not run."""
import contextlib
import io
import json

from quantum.research import qpee_sq1 as Q1
from quantum.research import qpee_sq1_report as R
from quantum.research import qpee_sw1 as M
from tests.test_qpee_sq1 import synthetic_cache


def test_tables_are_generated_from_the_result_files(tmp_path):
    res = Q1.run("develop", synthetic_cache(tmp_path))
    d = tmp_path / "r"
    d.mkdir()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(d)]) == 1                    # nothing to render before the run
    json.dump(res, open(d / "qpee_sq1_development.json", "w"), default=M._json)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(d)]) == 0
    md = buf.getvalue()
    assert "## Development 2010" in md and md.count("**INSUFFICIENT**") + md.count("**FAIL**") + md.count("**PASS**") == 6
    assert md.count("| +10 s |") == 18 and "2009 stays sealed" in md and "90%" in md
    (d / "qpee_sq1_gate2009.json").write_text(json.dumps({"pass": False, "checks": {"utc_dst": {"ok": False}}}))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        R.main(["--results", str(d)])
    assert "data gate did not pass" in buf.getvalue()
