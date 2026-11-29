"""The site installs as an app, not a shortcut (operator 2026-11-29). site/manifest.webmanifest, site/sw.js and
site/pwa.js; the service-worker rules are executed in tests/pwa.test.mjs (run here). Installability itself was checked
in Chromium (audit/tools/pwa_check.mjs; evidence in docs/final_audit/evidence/pwa_check_2026-11-29.json)."""
import json
import os
import re
import shutil
import struct
import subprocess

import pytest

from quantum import smoke

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def _read(*p, mode="r"):
    with open(os.path.join(ROOT, *p), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def _png_size(rel):
    b = _read("site", rel, mode="rb")
    assert b[:8] == b"\x89PNG\r\n\x1a\n", rel
    return struct.unpack(">II", b[16:24])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_service_worker_rules_node_suite():
    r = subprocess.run(["node", "--test", os.path.join(ROOT, "tests", "pwa.test.mjs")], capture_output=True, text=True,
                       timeout=120, check=False)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]


def test_manifest_meets_the_install_criteria():
    m = json.loads(_read("site", "manifest.webmanifest"))
    assert m["name"] and m["short_name"] and len(m["short_name"]) <= 12
    # relative, so the app works under the project path GitHub Pages serves it from
    assert m["start_url"] == "./" and m["scope"] == "./" and m["id"] == "./"
    assert m["display"] == "standalone"
    assert re.fullmatch(r"#[0-9a-f]{6}", m["theme_color"]) and re.fullmatch(r"#[0-9a-f]{6}", m["background_color"])
    sizes = {}
    for ic in m["icons"]:
        assert ic["type"] == "image/png"
        w, h = _png_size(ic["src"])
        assert f"{w}x{h}" == ic["sizes"], ic
        sizes.setdefault(ic["purpose"], set()).add(ic["sizes"])
    assert {"192x192", "512x512"} <= sizes["any"]
    assert "512x512" in sizes["maskable"]
    assert _png_size("icons/apple-touch-icon.png") == (180, 180)


def test_the_page_links_the_manifest_and_registers_the_worker():
    html = _read("site", "index.html")
    assert '<link rel="manifest" href="manifest.webmanifest">' in html
    assert '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">' in html
    assert '<script src="pwa.js" defer></script>' in html
    assert 'id="install-app"' in html and 'id="install-help"' in html
    js = _read("site", "pwa.js")
    assert 'navigator.serviceWorker.register("sw.js", { scope: "./" })' in js
    assert "beforeinstallprompt" in js and "display-mode: standalone" in js


def test_the_worker_names_data_as_never_cached():
    sw = _read("site", "sw.js")
    assert 'startsWith("data/")' in sw
    # it never opens a cache for anything it did not first decide to handle
    assert sw.index("passThrough(req, scope.pathname)) return;") < sw.index("e.respondWith(")


def test_the_deploy_smoke_test_checks_every_app_file():
    for rel in ("pwa.js", "sw.js", "manifest.webmanifest", "icons/icon-192.png", "icons/icon-512.png",
                "icons/icon-maskable-512.png", "icons/apple-touch-icon.png"):
        assert rel in smoke.PAGES, rel
        assert os.path.exists(os.path.join(SITE, rel)), rel
    assert set(smoke.PAGES) <= set(smoke.built_files(SITE)) | {"index.html"}
