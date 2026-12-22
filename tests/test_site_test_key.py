"""The site run's unit-test key (quantum-site.yml): the full suite gates every new commit and every trading day, and the
day changes at gold's daily close (17:00 New York), so the slow run falls while gold is shut (audit follow-up, 22 Dec 2026).
The workflow's own shell lines are executed here."""
import datetime as dt
import os
import re
import subprocess
import textwrap

import pytest

WF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github", "workflows", "quantum-site.yml")


def _steps() -> list[str]:
    """The workflow's steps as text (the production requirements have no YAML parser)."""
    with open(WF) as f:
        return re.split(r"\n(?=      - )", f.read())


def _step(mark: str) -> str:
    hit = [x for x in _steps() if mark in x]
    assert len(hit) == 1, (mark, len(hit))
    return hit[0]


def _script(step: str) -> str:
    body = step.split("        run: |\n", 1)[1]
    return textwrap.dedent("\n".join(x for x in body.split("\n") if x.startswith("          ")))


def _key(tmp_path, when, **env):
    out = tmp_path / "out"
    out.write_text("")
    e = {"PATH": os.environ["PATH"], "GITHUB_OUTPUT": str(out), "GITHUB_SHA": "abc", "LOCK": "0123456789abcdef99", "PYV": "3.11.18", "ImageOS": "ubuntu24",
         "ImageVersion": "1", "T": str(int(dt.datetime.fromisoformat(when + "+00:00").timestamp())), **env}
    subprocess.run(["bash", "-eo", "pipefail", "-c", _script(_step("        id: tkey\n"))], env=e, check=True)
    return out.read_text().strip().removeprefix("key=")


@pytest.mark.parametrize("when, day", [
    ("2026-12-21T21:46", "2026-12-21"), ("2026-12-21T22:01", "2026-12-22"),        # Monday: before and after the 22:00 UTC close (winter)
    ("2026-12-22T00:01", "2026-12-22"), ("2026-12-22T21:59", "2026-12-22"),        # midnight UTC changes nothing any more
    ("2026-12-18T21:59", "2026-12-18"), ("2026-12-18T22:01", "2026-12-21"),        # Friday's close starts Monday
    ("2026-12-19T12:00", "2026-12-21"), ("2026-12-20T12:00", "2026-12-21"), ("2026-12-20T23:01", "2026-12-21"),   # weekend, Sunday reopening
    ("2026-07-15T20:59", "2026-07-15"), ("2026-07-15T21:01", "2026-07-16")])       # summer: the close is 21:00 UTC
def test_the_key_day_is_the_trading_day(tmp_path, when, day):
    assert _key(tmp_path, when) == f"unit-tests-passed-abc-0123456789abcdef-py3.11.18-ubuntu24-1-{day}"


def test_a_new_commit_lock_python_or_image_still_runs_the_suite(tmp_path):
    base = _key(tmp_path, "2026-12-22T10:00")
    for k, v in (("GITHUB_SHA", "abd"), ("LOCK", "1123456789abcdef99"), ("PYV", "3.11.19"), ("ImageVersion", "2")):
        assert _key(tmp_path, "2026-12-22T10:00", **{k: v}) != base


def test_only_a_recorded_pass_with_this_key_skips_the_suite():
    s = _steps()
    run, look = _step("        run: python -m pytest -q tests"), _step("        id: tested\n")
    assert "        if: steps.tested.outputs.cache-hit != 'true'\n" in run
    assert "          key: ${{ steps.tkey.outputs.key }}" in look and "restore-keys" not in look
    assert s.index(_step("        id: tkey\n")) < s.index(look) < s.index(run)
