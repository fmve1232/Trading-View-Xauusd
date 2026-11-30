// Installability check of the site in Chromium (operator 2026-11-29: the site must install as an app, not a shortcut).
//
//   node audit/tools/pwa_check.mjs --site site [--data DIR] [--out evidence.json] [--shots DIR]
//
// Serves a copy of site/ on localhost under the project path GitHub Pages uses (/Trading-View-Xauusd/), opens it in the
// pre-installed Chromium with a normal (non-incognito) profile, and records:
//   1. Chromium's own verdict: DevTools Page.getInstallabilityErrors (empty = the browser offers "Install app") and the
//      manifest it parsed (Page.getAppManifest);
//   2. that the service worker is active with the app's scope;
//   3. which requests the service worker answered: market data (data/*.json) must never be one of them;
//   4. offline: the shell still opens and the page reports that the data could not be loaded (no cached price shown).
// --data DIR serves a local payload folder as data/ (a LOCAL RENDER; without it the page has no data at all).
// It reads no production record and sends nothing anywhere: the server binds 127.0.0.1 only.
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const SITE = path.resolve(arg("--site", "site"));
const DATA = arg("--data", null);
const OUT = arg("--out", null);
const SHOTS = arg("--shots", null);
const BASE = "/Trading-View-Xauusd/";
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".webmanifest": "application/manifest+json", ".png": "image/png", ".txt": "text/plain" };

function serve() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const u = new URL(req.url, "http://127.0.0.1");
      if (!u.pathname.startsWith(BASE)) { res.writeHead(404); res.end(); return; }
      let rel = decodeURIComponent(u.pathname.slice(BASE.length)) || "index.html";
      const root = rel.startsWith("data/") && DATA ? path.resolve(DATA) : SITE;
      if (rel.startsWith("data/") && DATA) rel = rel.slice(5);
      const f = path.resolve(root, rel);
      if (!f.startsWith(root + path.sep) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream", "Cache-Control": "no-cache" });
      fs.createReadStream(f).pipe(res);
    });
    srv.listen(0, "127.0.0.1", () => resolve(srv));
  });
}

const srv = await serve();
const origin = `http://localhost:${srv.address().port}`;   // localhost is a secure context, as https is
const url = origin + BASE;
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "pwa-check-"));
const ctx = await chromium.launchPersistentContext(profile, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2,
  isMobile: true, hasTouch: true });
const out = { tool: "audit/tools/pwa_check.mjs", url_path: BASE, local_render: Boolean(DATA), chromium: ctx.browser()?.version() || null };
try {
  const page = ctx.pages()[0] || await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto(url, { waitUntil: "load" });
  out.sw_scope = await page.evaluate(() => navigator.serviceWorker.ready.then((r) => r.scope));
  out.sw_scope_ok = out.sw_scope === url;

  // Reload under the active worker and record who answered each request.
  const seen = [];
  page.on("response", (r) => { if (r.url().startsWith(origin)) seen.push({ path: new URL(r.url()).pathname.slice(BASE.length), sw: r.fromServiceWorker(), status: r.status() }); });
  await page.reload({ waitUntil: "load" });
  await page.waitForTimeout(1500);
  out.requests = seen;
  out.data_requests = seen.filter((s) => s.path.startsWith("data/")).length;
  out.data_answered_by_sw = seen.filter((s) => s.path.startsWith("data/") && s.sw).map((s) => s.path);
  out.shell_answered_by_sw = seen.filter((s) => !s.path.startsWith("data/") && s.sw).map((s) => s.path).sort();

  const cdp = await ctx.newCDPSession(page);
  const man = await cdp.send("Page.getAppManifest");
  out.manifest_url = man.url.replace(origin, "");
  out.manifest_errors = man.errors;
  const parsed = JSON.parse(man.data || "{}");
  out.manifest_display = parsed.display;
  out.manifest_icons = (parsed.icons || []).map((i) => `${i.sizes} ${i.purpose || "any"}`);
  const inst = await cdp.send("Page.getInstallabilityErrors");
  out.installability_errors = inst.installabilityErrors;
  out.installable = inst.installabilityErrors.length === 0 && man.errors.length === 0;

  out.install_button_visible = await page.isVisible("#install-app");
  if (SHOTS) {
    await page.click("#install-app");
    await page.waitForTimeout(300);
    out.install_help_text = (await page.textContent("#install-help")).trim();
    await page.screenshot({ path: path.join(SHOTS, "pwa_phone_install_help.png") });
    await page.click("#install-app");
  }

  // Offline: the shell opens from the worker's copy; data cannot load and the page says so.
  await ctx.setOffline(true);
  await page.reload({ waitUntil: "load" }).catch((e) => { out.offline_reload_error = String(e); });
  await page.waitForTimeout(800);
  out.offline_shell_opened = await page.isVisible("header.top");
  out.offline_banner = ((await page.textContent("#banners").catch(() => "")) || "").trim().slice(0, 160);
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, "pwa_phone_offline.png") });
  await ctx.setOffline(false);

  // iPhone: iOS has no install prompt, so the button must show the Share -> Add to Home Screen steps. (Chromium with an
  // iPhone user agent: this checks the page's branch for iOS, not Safari itself.)
  const b2 = await chromium.launch();
  const ictx = await b2.newContext({ userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const ip = await ictx.newPage();
  await ip.goto(url, { waitUntil: "load" });
  out.ios_install_button_visible = await ip.isVisible("#install-app");
  await ip.click("#install-app");
  out.ios_help_text = (await ip.textContent("#install-help")).trim();
  await b2.close();

  out.page_errors = errors;
  out.pass = out.installable && out.sw_scope_ok && out.data_answered_by_sw.length === 0 && out.data_requests > 0
    && out.offline_shell_opened && /No data/.test(out.offline_banner) && out.install_button_visible
    && out.ios_install_button_visible && /Add to Home Screen/.test(out.ios_help_text) && errors.length === 0;
} finally {
  await ctx.close();
  srv.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
const txt = JSON.stringify(out, null, 1);
if (OUT) fs.writeFileSync(OUT, txt + "\n");
console.log(txt);
process.exit(out.pass ? 0 : 1);
