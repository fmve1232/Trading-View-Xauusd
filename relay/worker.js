// XAU/USD tick relay -- Cloudflare Worker + one Durable Object hub. DISPLAY ONLY.
//
// Browsers connect to wss://<worker>/stream. The hub keeps ONE upstream WebSocket to Finnhub
// (opened while at least one viewer is connected, closed when the last one leaves), and fans the
// ticks out, throttled to at most 4 messages a second per hub: {type:"tick", p, t, h, l, n}
// = last price, its time (ms), high / low / count since the previous message.
// The macro panel's instruments (MACRO_SYMBOLS: the six DXY currency pairs, USD/JPY, WTI, the
// US 10Y T-note and Bitcoin) ride on the same upstream connection and go out once a second as
// {type:"macro", q:{symbol:{p,t}}} -- only the symbols that changed.
//
// Per-minute OHLC of the gold symbol (4 hours, while anyone is watching) goes to each new browser in its hello as
// bars: [[minute ms, open, high, low, close], ...], so a page opened or reloaded mid-bar rebuilds the candles the engine
// has not closed yet (a spike included) instead of showing the last run's partial bar (operator 2026-12-01).
//
// The Finnhub key lives only in the Worker secret FINNHUB_KEY; it never reaches a browser.
// ALLOWED_ORIGINS (comma-separated) limits which sites may connect, so nobody else can spend
// the key's quota. Messages from browsers are ignored. Nothing here feeds the engine.

const MAX_CLIENTS = 200;
const SEND_EVERY_MS = 250;
const MACRO_EVERY_MS = 1000;
const HIST_MS = 3 * 3600e3;          // per-minute history kept for HIST_SYMBOLS (the live 10Y yield estimate's anchor)
const BARS_MS = 4 * 3600e3;          // per-minute OHLC kept for the gold symbol (the page's provisional candles)
export const histSymbols = (env) => String((env && env.HIST_SYMBOLS) || "").split(",").map((s) => s.trim()).filter(Boolean);
export const macroSymbols = (env) => String((env && env.MACRO_SYMBOLS) || "").split(",").map((s) => s.trim()).filter(Boolean);

// Finnhub trade message -> the newest valid price per macro symbol in the batch.
export function pickMacro(msg, symbols) {
  if (!msg || msg.type !== "trade" || !Array.isArray(msg.data)) return null;
  const out = {};
  for (const x of msg.data) {
    if (!x || !symbols.includes(x.s) || !Number.isFinite(x.p) || x.p <= 0 || !Number.isFinite(x.t)) continue;
    if (!out[x.s] || x.t >= out[x.s].t) out[x.s] = { p: x.p, t: x.t };
  }
  return Object.keys(out).length ? out : null;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === "/health") {
      return new Response(JSON.stringify({ ok: true, symbol: env.SYMBOL || "OANDA:XAU_USD", macro: macroSymbols(env), key: Boolean(env.FINNHUB_KEY) }),
        { headers: { "content-type": "application/json" } });
    }
    if (url.pathname !== "/stream") return new Response("not found", { status: 404 });
    if ((req.headers.get("Upgrade") || "").toLowerCase() !== "websocket") return new Response("expected a WebSocket", { status: 426 });
    if (!originAllowed(req.headers.get("Origin") || "", env.ALLOWED_ORIGINS)) return new Response("origin not allowed", { status: 403 });
    return env.HUB.get(env.HUB.idFromName("xau")).fetch(req);
  },
};

export function originAllowed(origin, list) {
  const allowed = String(list || "").split(",").map((s) => s.trim()).filter(Boolean);
  return allowed.length === 0 || allowed.includes(origin);
}

// One trade folded into per-minute OHLC bars [minute ms, o, h, l, c], oldest first; bars older than keepMs are dropped.
// A late trade for an earlier minute widens that minute's range only (its close stays the last in time order).
export function foldMinute(a, t, p, keepMs = BARS_MS) {
  const m = Math.floor(t / 60000) * 60000, last = a[a.length - 1];
  if (last && last[0] === m) { last[2] = Math.max(last[2], p); last[3] = Math.min(last[3], p); last[4] = p; }
  else if (!last || m > last[0]) a.push([m, p, p, p, p]);
  else { const b = a.find((x) => x[0] === m); if (b) { b[2] = Math.max(b[2], p); b[3] = Math.min(b[3], p); } }
  const newest = a.length ? a[a.length - 1][0] : m;
  while (a.length && a[0][0] < newest - keepMs) a.shift();
  return a;
}

// Finnhub trade message -> every valid trade of `symbol`, in message order.
export function tradesOf(msg, symbol) {
  if (!msg || msg.type !== "trade" || !Array.isArray(msg.data)) return [];
  return msg.data.filter((x) => x && x.s === symbol && Number.isFinite(x.p) && x.p > 0 && Number.isFinite(x.t));
}

// Finnhub trade message -> the newest valid tick for `symbol` plus the batch's high/low/count.
export function pickTicks(msg, symbol) {
  if (!msg || msg.type !== "trade" || !Array.isArray(msg.data)) return null;
  const ok = msg.data.filter((x) => x && x.s === symbol && Number.isFinite(x.p) && x.p > 0 && Number.isFinite(x.t));
  if (!ok.length) return null;
  let last = ok[0], h = -Infinity, l = Infinity;
  for (const x of ok) { if (x.t >= last.t) last = x; h = Math.max(h, x.p); l = Math.min(l, x.p); }
  return { p: last.p, t: last.t, h, l, n: ok.length };
}

export class Hub {
  constructor(state, env) {
    this.state = state; this.env = env;
    this.clients = new Set(); this.up = null; this.status = "idle"; this.backoff = 1000;
    this.last = null; this.batch = null; this.timer = null; this.lastSent = 0;
    this.mlast = {}; this.mpend = {}; this.mtimer = null;
    this.mhist = {}; this.histSaved = 0; this.gbars = []; this.barsSaved = 0;
    if (state && state.storage && state.blockConcurrencyWhile) {
      state.blockConcurrencyWhile(async () => { this.mhist = (await state.storage.get("mhist")) || {}; this.gbars = (await state.storage.get("gbars")) || []; });
    }
  }
  // last price per minute (by trade time) for HIST_SYMBOLS, 3 hours; saved at most once a minute
  record(q, now = Date.now()) {
    let changed = false;
    for (const s of histSymbols(this.env)) {
      const x = q[s]; if (!x) continue;
      const m = Math.floor(x.t / 60000) * 60000, a = (this.mhist[s] = this.mhist[s] || []);
      if (a.length && a[a.length - 1][0] === m) a[a.length - 1][1] = x.p;
      else if (!a.length || m > a[a.length - 1][0]) a.push([m, x.p]);
      while (a.length && a[0][0] < m - HIST_MS) a.shift();
      changed = true;
    }
    if (changed && this.state && this.state.storage && now - this.histSaved > 60000) {
      this.histSaved = now; this.state.storage.put("mhist", this.mhist).catch(() => {});
    }
  }
  // the gold symbol's trades into per-minute OHLC; saved at most once a minute
  recordBars(trades, now = Date.now()) {
    for (const x of [...trades].sort((u, v) => u.t - v.t)) foldMinute(this.gbars, x.t, x.p);
    if (trades.length && this.state && this.state.storage && now - this.barsSaved > 60000) {
      this.barsSaved = now; this.state.storage.put("gbars", this.gbars).catch(() => {});
    }
  }
  sym() { return this.env.SYMBOL || "OANDA:XAU_USD"; }

  async fetch() {
    if (this.clients.size >= MAX_CLIENTS) return new Response("too many viewers", { status: 503 });
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    server.accept();
    this.clients.add(server);
    const bye = () => { this.clients.delete(server); if (this.clients.size === 0) this.closeUpstream(); };
    server.addEventListener("close", bye);
    server.addEventListener("error", bye);
    server.send(JSON.stringify({ type: "hello", symbol: this.sym(), status: this.status, last: this.last, macro: this.mlast, mhist: this.mhist, bars: this.gbars }));
    if (!this.up) this.openUpstream();
    return new Response(null, { status: 101, webSocket: client });
  }

  broadcast(obj) {
    const s = JSON.stringify(obj);
    for (const c of this.clients) { try { c.send(s); } catch (e) { this.clients.delete(c); } }
  }
  setStatus(status) { this.status = status; this.broadcast({ type: "status", status }); }

  async openUpstream() {
    if (this.up || this.clients.size === 0) return;
    if (!this.env.FINNHUB_KEY) { this.setStatus("no Finnhub key configured"); return; }
    this.setStatus("connecting");
    try {
      const resp = await fetch("https://ws.finnhub.io?token=" + encodeURIComponent(this.env.FINNHUB_KEY), { headers: { Upgrade: "websocket" } });
      const ws = resp.webSocket;
      if (!ws) throw new Error("upstream refused (HTTP " + resp.status + ")");
      ws.accept();
      this.up = ws;
      ws.send(JSON.stringify({ type: "subscribe", symbol: this.sym() }));
      for (const m of macroSymbols(this.env)) ws.send(JSON.stringify({ type: "subscribe", symbol: m }));
      this.backoff = 1000;
      this.setStatus("live");
      ws.addEventListener("message", (ev) => this.onUpstream(ev.data));
      const lost = () => { if (this.up === ws) { this.up = null; this.setStatus("reconnecting"); this.retry(); } };
      ws.addEventListener("close", lost);
      ws.addEventListener("error", lost);
    } catch (e) {
      this.up = null;
      this.setStatus("error: " + String((e && e.message) || e).replace(/token=[^&\s]+/g, "token=***").slice(0, 120));
      this.retry();
    }
  }
  retry() {
    if (this.clients.size === 0) return;
    const d = this.backoff; this.backoff = Math.min(this.backoff * 2, 60000);
    setTimeout(() => this.openUpstream(), d);
  }
  closeUpstream() {
    if (this.up) { try { this.up.close(1000, "no viewers"); } catch (e) { /* already closed */ } }
    this.up = null; this.status = "idle";
  }

  onUpstream(data) {
    let m; try { m = JSON.parse(data); } catch (e) { return; }
    if (m.type === "error") { this.setStatus("upstream: " + String(m.msg || "error").slice(0, 120)); return; }
    const mq = pickMacro(m, macroSymbols(this.env));
    if (mq) { Object.assign(this.mpend, mq); this.macroSoon(); }
    const k = pickTicks(m, this.sym());
    if (!k) return;
    this.recordBars(tradesOf(m, this.sym()));
    this.batch = this.batch ? { p: k.t >= this.batch.t ? k.p : this.batch.p, t: Math.max(k.t, this.batch.t),
      h: Math.max(this.batch.h, k.h), l: Math.min(this.batch.l, k.l), n: this.batch.n + k.n } : k;
    this.flushSoon();
  }
  macroSoon() {
    if (this.mtimer) return;
    this.mtimer = setTimeout(() => {
      this.mtimer = null;
      if (!Object.keys(this.mpend).length) return;
      Object.assign(this.mlast, this.mpend); this.record(this.mpend);
      this.broadcast({ type: "macro", q: this.mpend }); this.mpend = {};
    }, MACRO_EVERY_MS);
  }
  flushSoon(now = Date.now()) {
    if (this.timer) return;
    const wait = Math.max(0, this.lastSent + SEND_EVERY_MS - now);
    this.timer = setTimeout(() => {
      this.timer = null;
      if (!this.batch) return;
      this.last = this.batch; this.batch = null; this.lastSent = Date.now();
      this.broadcast({ type: "tick", ...this.last });
    }, wait);
  }
}
