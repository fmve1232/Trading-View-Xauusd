"""Run quantum.pipeline with every network call refused (a store COPY only; no alert topic set, so nothing is sent)."""
import os, sys
os.environ["TWELVEDATA_API_KEY"] = "offline-render"
for k in list(os.environ):
    if any(t in k for t in ("NTFY", "TOPIC", "TOKEN", "WEBHOOK")):
        del os.environ[k]
import requests
def _off(*a, **k):
    raise requests.ConnectionError("offline render: network disabled")
requests.Session.request = lambda self, *a, **k: _off()
requests.get = _off
requests.post = _off
import urllib.request
urllib.request.urlopen = _off
from quantum import pipeline
sys.argv = ["pipeline"] + sys.argv[1:]
raise SystemExit(pipeline.main())
