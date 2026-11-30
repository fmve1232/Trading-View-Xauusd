// site/sw.js, executed for real in a sandbox with a mocked network and cache (run by tests/test_site_pwa.py).
// The rule under test: market data (data/) and other sites are never answered by the service worker, so the installed
// app can never show a cached price, signal or plan; the app shell is network-first and falls back only when offline.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const SRC = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "site", "sw.js"), "utf8");
const SCOPE = "https://owner.github.io/Trading-View-Xauusd/";

class Res {
  constructor(body, { status = 200, type = "basic" } = {}) { this.body = body; this.status = status; this.ok = status >= 200 && status < 300; this.type = type; }
  clone() { return new Res(this.body, { status: this.status, type: this.type }); }
  static error() { return new Res(null, { status: 0, type: "error" }); }
}

function worker({ online = true, net = {} } = {}) {
  const listeners = {};
  const store = new Map();          // cache key (URL) -> response
  const puts = [];
  const keyOf = (r) => (typeof r === "string" ? r : r.url);
  const cache = {
    put: async (req, res) => { puts.push(keyOf(req)); store.set(keyOf(req), res); },
    add: async (req) => { const u = new URL(keyOf(req), SCOPE).href; puts.push(u); store.set(u, new Res("precached " + u)); },
  };
  const caches = {
    open: async () => cache,
    keys: async () => ["xq-shell-v0", "xq-shell-v1"],
    delete: async (k) => { caches.deleted.push(k); return true; },
    deleted: [],
    match: async (req, opt = {}) => {
      let k = keyOf(req);
      if (opt.ignoreSearch) k = k.split("?")[0];
      for (const [sk, v] of store) if ((opt.ignoreSearch ? sk.split("?")[0] : sk) === k) return v;
      return undefined;
    },
  };
  const fetched = [];
  const sandbox = {
    self: {
      location: new URL(SCOPE),
      registration: { scope: SCOPE },
      addEventListener: (t, fn) => { listeners[t] = fn; },
      skipWaiting: () => undefined,
      clients: { claim: async () => undefined },
    },
    caches,
    URL,
    Request: class { constructor(u, o) { this.url = new URL(u, SCOPE).href; this.opts = o; } },
    Response: Res,
    Promise,
    fetch: async (req) => {
      fetched.push(req.url);
      if (!online) throw new TypeError("Failed to fetch");
      return net[req.url] || new Res("net " + req.url);
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(SRC, sandbox);
  async function request(url, { method = "GET", mode = "cors" } = {}) {
    let responded = null;
    const waits = [];
    const ev = {
      request: { url: new URL(url, SCOPE).href, method, mode },
      respondWith: (p) => { responded = p; },
      waitUntil: (p) => waits.push(p),
    };
    listeners.fetch(ev);
    const res = responded ? await responded : null;
    await Promise.all(waits);
    return { handled: responded !== null, res };
  }
  return { listeners, request, puts, store, caches, fetched, setOnline: (v) => { online = v; } };
}

test("market data under data/ is never handled, online or offline", async () => {
  for (const online of [true, false]) {
    const w = worker({ online });
    for (const u of ["data/index.json?v=1764432000000", "data/15m.json", "data/reference.json", "data/stream.json"]) {
      const r = await w.request(u);
      assert.equal(r.handled, false, u);
    }
    assert.equal(w.puts.length, 0);
    assert.equal(w.fetched.length, 0);
  }
});

test("other sites, other paths and non-GET requests are never handled", async () => {
  const w = worker();
  for (const u of ["https://api.gold-api.com/price/XAU", "https://fonts.googleapis.com/css2?family=Inter",
    "https://owner.github.io/other-repo/index.html",
    // another site with the same path: only the origin check keeps it out
    "https://relay.example.workers.dev/Trading-View-Xauusd/app.js"]) {
    assert.equal((await w.request(u)).handled, false, u);
  }
  assert.equal((await w.request("index.html", { method: "POST" })).handled, false);
  assert.equal(w.puts.length, 0);
});

test("the app shell is fetched from the network first and the fresh copy is what the page gets", async () => {
  const w = worker({ net: { [SCOPE + "app.js"]: new Res("v2 app") } });
  w.store.set(SCOPE + "app.js", new Res("v1 app (old copy)"));
  const r = await w.request("app.js");
  assert.equal(r.handled, true);
  assert.equal(r.res.body, "v2 app");
  assert.deepEqual(w.fetched, [SCOPE + "app.js"]);
  assert.equal(w.store.get(SCOPE + "app.js").body, "v2 app");
});

test("an error page from the server is passed on and not stored over the good copy", async () => {
  const w = worker({ net: { [SCOPE + "style.css"]: new Res("not found", { status: 404 }) } });
  w.store.set(SCOPE + "style.css", new Res("good css"));
  const r = await w.request("style.css");
  assert.equal(r.res.status, 404);
  assert.equal(w.store.get(SCOPE + "style.css").body, "good css");
});

test("offline: the last shell copy is used; an opened app falls back to the start page", async () => {
  const w = worker();
  await w.request("pwa.js");
  w.setOnline(false);
  assert.equal((await w.request("pwa.js?x=1")).res.body, "net " + SCOPE + "pwa.js");
  w.store.set(SCOPE, new Res("start page"));
  assert.equal((await w.request("index.html?utm=1", { mode: "navigate" })).res.body, "start page");
  const miss = await w.request("never-seen.js");
  assert.equal(miss.res.type, "error");
});

test("install precaches only the start page; activate removes old shell caches", async () => {
  const w = worker();
  const waits = [];
  w.listeners.install({ waitUntil: (p) => waits.push(p) });
  w.listeners.activate({ waitUntil: (p) => waits.push(p) });
  await Promise.all(waits);
  assert.deepEqual(w.puts, [SCOPE]);
  assert.deepEqual(w.caches.deleted, ["xq-shell-v0"]);
});
