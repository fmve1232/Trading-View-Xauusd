/* XAUUSD Quantum service worker. It exists so that phones and desktop browsers install the site as an app (its own icon,
   its own window, no browser bar) instead of saving a shortcut. It decides nothing and changes no value.

   MARKET DATA IS NEVER SERVED FROM A CACHE. Requests under data/ (prices, signals, plans, records) and every request to
   another site (the live quote, the relay, fonts) are not handled here at all: the browser fetches them exactly as it
   does without a service worker, so the app shows what the server published, or that it could not load it.

   The app shell (the page, its scripts, styles and icons) is fetched from the network first. The last copy is used only
   when the network fails (the phone is offline), and the page then reports that its data could not be loaded. */
"use strict";

const SHELL = "xq-shell-v1";

self.addEventListener("install", (e) => {
  self.skipWaiting();
  // The start page, so an app opened offline shows the shell and its "could not load" state. Best effort only.
  e.waitUntil(caches.open(SHELL).then((c) => c.add(new Request("./", { cache: "reload" }))).catch(() => undefined));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

/* True when this request is left to the browser: not a GET, another origin, outside this app, or market data. */
function passThrough(req, scopePath) {
  if (req.method !== "GET") return true;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return true;
  if (!url.pathname.startsWith(scopePath)) return true;
  return url.pathname.slice(scopePath.length).startsWith("data/");
}

function offline(req, scope) {
  return caches.match(req, { ignoreSearch: true })
    .then((hit) => hit || (req.mode === "navigate"
      ? caches.match(scope.href, { ignoreSearch: true }).then((h) => h || caches.match(new URL("index.html", scope).href))
      : undefined))
    .then((hit) => hit || Response.error());
}

self.addEventListener("fetch", (e) => {
  const scope = new URL(self.registration.scope);
  const req = e.request;
  if (passThrough(req, scope.pathname)) return;
  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok && res.type === "basic") {
          const copy = res.clone();
          e.waitUntil(caches.open(SHELL).then((c) => c.put(req, copy)));
        }
        return res;
      })
      .catch(() => offline(req, scope)),
  );
});
