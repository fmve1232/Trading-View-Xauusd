"""The GitHub job that sends the fast alerts ntfy refused from Cloudflare (.github/workflows/fast-send.yml), run as it is.

The job's own script and the `test` step of fast-lane.yml are taken out of the workflow files and run against the real Lane
(fastlane/worker.js behind HTTP, tests/fast_send_server.mjs) with a fake ntfy. The lane's side is in tests/fastlane.test.mjs.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import urllib.request

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
WF = os.path.join(HERE, "..", ".github", "workflows")
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _read(name: str) -> str:
    with open(os.path.join(WF, name), encoding="utf-8") as fh:
        return fh.read()


def _script() -> str:
    return textwrap.dedent(re.search(r"python3 - <<'PY'\n(.*?)\n +PY\n", _read("fast-send.yml"), re.S).group(1))


class Server:
    def __init__(self, **cfg):
        self.p = subprocess.Popen([NODE, os.path.join(HERE, "fast_send_server.mjs"), json.dumps(cfg)], stdout=subprocess.PIPE, text=True)
        self.url = f"http://127.0.0.1:{int(self.p.stdout.readline())}"

    def call(self, path: str, method: str = "GET") -> dict:
        rq = urllib.request.Request(f"{self.url}/{path}", method=method, headers={"Authorization": "Bearer tok"},
                                    data=b"" if method == "POST" else None)
        with urllib.request.urlopen(rq, timeout=10) as r:
            return json.loads(r.read())

    def job(self, **env) -> str:
        e = {**os.environ, "LANE": self.url + "/", "TOKEN": "tok", "TOPIC": "fast-topic", "NTFY_BASE": self.url + "/ntfy", "PAUSE": "0.05", **env}
        r = subprocess.run([sys.executable, "-c", _script()], env=e, capture_output=True, text=True, timeout=60, check=False)
        assert r.returncode == 0, r.stderr
        return r.stdout


@pytest.fixture
def server():
    made = []

    def make(**cfg):
        made.append(Server(**cfg))
        return made[-1]
    yield make
    for s in made:
        s.p.kill()
        s.p.wait()
        s.p.stdout.close()


def test_a_refused_message_is_claimed_sent_and_reported(server):
    s = server(cf=[429], busy=0)
    key = s.call("test?path=direct", "POST")["key"]
    st = s.call("state")
    assert (len(st["cf"]), st["starts"], st["recs"][0]["ready"]["state"]) == (1, 1, "RETRY_PENDING")
    out = s.job()
    st = s.call("state")
    assert [m["url"] for m in st["gh"]] == ["/ntfy/fast-topic"]
    m, first = st["gh"][0], st["cf"][0]
    assert m["body"] == first["body"]
    assert (m["title"], m["priority"], m["tags"], m["actions"]) == tuple(first["headers"][k] for k in ("Title", "Priority", "Tags", "Actions"))
    o = st["recs"][0]["ready"]
    assert (o["state"], o["via"], len(o["gh_sends"])) == ("SERVER_ACCEPTED", "github", 1)
    assert key in out and "HTTP 200" in out
    assert first["body"] not in out and "fast-topic" not in out and "ack?" not in out, "the public log shows no message, topic or button address"
    assert "0 message(s) waiting" in s.job()                    # a second run has nothing to send
    assert len(s.call("state")["gh"]) == 1


def test_one_more_try_then_back_to_the_lane(server):
    s = server(gh=[429, 200])
    s.call("test?path=github", "POST")
    s.job()
    st = s.call("state")
    assert [x[1] for x in st["recs"][0]["ready"]["gh_sends"][0]["tries"]] == [429, 200]
    assert st["recs"][0]["ready"]["state"] == "SERVER_ACCEPTED"
    s = server(gh=[429, 429, 200])
    s.call("test?path=github", "POST")
    assert "::warning" in s.job()
    st = s.call("state")
    assert len(st["gh"]) == 2, "two tries a job, no more"
    assert st["recs"][0]["ready"]["state"] == "RETRY_PENDING"


def test_the_job_waits_while_a_tick_runs_and_does_nothing_unconfigured(server):
    s = server()
    s.call("test?path=github", "POST")
    s2 = server(busy=0)
    assert "nothing sent" in s2.job(TOPIC="")
    assert s2.call("state")["gh"] == []
    s3 = server(busy=3)                                        # the job's first three requests get 409
    s3.call("test?path=github", "POST")
    assert "1 message(s) waiting" in s3.job()
    assert len(s3.call("state")["gh"]) == 1
    assert "HTTP 401" in s.job(TOKEN="wrong")
    assert s.call("state")["gh"] == []


def test_the_workflows_test_action_reports_both_ways(server, tmp_path):
    step = re.search(r"- name: Test both ways.*?run: \|\n(.*)\Z", _read("fast-lane.yml"), re.S).group(1)
    sh = textwrap.dedent(step).replace("sleep 2", "sleep 0.1").replace("seq 1 45", "seq 1 5")
    s = server()
    env = {**os.environ, "URL": s.url + "/", "TOKEN": "tok", "GITHUB_STEP_SUMMARY": str(tmp_path / "sum")}
    r = subprocess.run(["bash", "-e", "-c", sh], env=env, capture_output=True, text=True, timeout=60, check=False)
    assert r.returncode == 1, "no GitHub job runs here: the GitHub path is not accepted, and the step says so"
    lines = r.stdout.splitlines()
    assert lines[0].startswith("github: RETRY_PENDING, not accepted by ntfy yet")
    assert lines[1].startswith("direct: SERVER_ACCEPTED, accepted by ntfy after ") and "via the fast lane" in lines[1]
    assert (tmp_path / "sum").read_text() == r.stdout
    s.job()                                                       # the job it started, now run
    assert s.call("state")["recs"][0]["ready"]["via"] == "github"


def test_the_workflow_files_are_wired():
    send, lane = _read("fast-send.yml"), _read("fast-lane.yml")
    with open(os.path.join(HERE, "..", "fastlane", "wrangler.toml"), encoding="utf-8") as fh:
        toml = fh.read()
    assert 'WORKFLOW = "fast-send.yml"' in toml
    with open(os.path.join(HERE, "..", "scheduler", "wrangler.toml"), encoding="utf-8") as fh:
        sched = fh.read()
    for k in ("REPO", "REF"):                                     # the same repository and branch as the scheduler
        pick = lambda t, k=k: re.search(rf'^{k} = "([^"]+)"', t, re.M).group(1)  # noqa: E731
        assert pick(toml) == pick(sched)
    assert "workflow_dispatch:" in send and "permissions: {}" in send and "actions/checkout" not in send
    for k in ("vars.FAST_LANE_URL", "secrets.FAST_EXPORT_TOKEN", "secrets.FAST_NTFY_TOPIC"):
        assert k in send
    assert 'put GH_DISPATCH_TOKEN "$GH_DISPATCH_TOKEN"' in lane and "FAST_EXPORT_TOKEN GH_DISPATCH_TOKEN" in lane
