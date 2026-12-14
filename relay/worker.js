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
//
// MT5 tick footprint (operator 2026-12-13, $0): the Expert Advisor mt5/XAU_Footprint_Sender.mq5 in the operator's own
// MT5 terminal POSTs the tick footprint of the latest 5-minute candles to /footprint every 15 s, with
// "Authorization: Bearer <FP_TOKEN>" (a random write key the operator makes; never a broker login or password). The hub
// checks every number, keeps 12 hours (saved at most once a minute), puts them in each hello as fp and sends each update
// to the open pages as {type:"fp", now, meta, bars}. Counts only: no account, login or server name is accepted. Each
// tick is a broker price change classed by the tick rule on the mid, as quantum/mt5.py footprint(): a PROXY, not orders.
// GET /footprint gives the counts and the last receipt time only, for checking the setup from a browser.

const MAX_CLIENTS = 200;
const SEND_EVERY_MS = 250;
const MACRO_EVERY_MS = 1000;
const HIST_MS = 3 * 3600e3;          // per-minute history kept for HIST_SYMBOLS (the live 10Y yield estimate's anchor)
const BARS_MS = 4 * 3600e3;          // per-minute OHLC kept for the gold symbol (the page's provisional candles)
export const FP_TF = 300;                    // 5-minute candles; the site adds them up to the chart's timeframe
export const FP_KEEP_SEC = 12 * 3600;        // kept behind the newest candle
export const FP_MAX_BODY = 262144;           // bytes per POST
export const FP_MAX_BARS = 48;               // candles per POST (the EA sends 12 while catching up, else 2)
export const FP_MAX_LEVELS = 600;            // price levels per candle
export const FP_STEPS = [0.1, 0.25, 0.5, 1]; // allowed level steps ($)
export const FP_MIN_TOKEN = 24;              // characters; a shorter FP_TOKEN counts as not set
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
      return new Response(JSON.stringify({ ok: true, symbol: env.SYMBOL || "OANDA:XAU_USD", macro: macroSymbols(env), key: Boolean(env.FINNHUB_KEY),
        footprint: fpConfigured(env) }),
        { headers: { "content-type": "application/json" } });
    }
    if (url.pathname === "/footprint") return footprintRoute(req, env);
    if (url.pathname !== "/stream") return new Response("not found", { status: 404 });
    if ((req.headers.get("Upgrade") || "").toLowerCase() !== "websocket") return new Response("expected a WebSocket", { status: 426 });
    if (!originAllowed(req.headers.get("Origin") || "", env.ALLOWED_ORIGINS)) return new Response("origin not allowed", { status: 403 });
    return env.HUB.get(env.HUB.idFromName("xau")).fetch(req);
  },
};

const jsonResp = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
export const fpConfigured = (env) => String((env && env.FP_TOKEN) || "").length >= FP_MIN_TOKEN;

// "Bearer <FP_TOKEN>", compared in constant time
export function tokenOk(header, token) {
  const want = "Bearer " + String(token || ""), got = String(header || "");
  if (String(token || "").length < FP_MIN_TOKEN || got.length !== want.length) return false;
  let d = 0;
  for (let i = 0; i < want.length; i++) d |= want.charCodeAt(i) ^ got.charCodeAt(i);
  return d === 0;
}

async function footprintRoute(req, env) {
  const hub = () => env.HUB.get(env.HUB.idFromName("xau"));
  if (req.method === "GET") return hub().fetch(new Request("https://hub/fpstatus"));
  if (req.method !== "POST") return jsonResp({ ok: false, why: "POST or GET only" }, 405);
  if (!fpConfigured(env)) return jsonResp({ ok: false, why: "footprint not configured: the FP_TOKEN secret (24+ characters) is not set" }, 503);
  if (!tokenOk(req.headers.get("Authorization"), env.FP_TOKEN)) return jsonResp({ ok: false, why: "wrong or missing write key" }, 401);
  if (Number(req.headers.get("Content-Length") || 0) > FP_MAX_BODY) return jsonResp({ ok: false, why: "body too large" }, 413);
  const body = await req.text();
  if (body.length > FP_MAX_BODY) return jsonResp({ ok: false, why: "body too large" }, 413);
  return hub().fetch(new Request("https://hub/fp", { method: "POST", body }));
}

const r3 = (x) => Math.round(x * 1000) / 1000;
const count = (v) => Number.isInteger(v) && v >= 0 && v <= 1e7;

// One candle from the EA, checked; {ok:false, why} names the first problem.
export function fpBar(x, step, nowMs) {
  const no = (why) => ({ ok: false, why });
  if (!x || typeof x !== "object" || Array.isArray(x)) return no("candle is not an object");
  const t = x.t;
  if (!Number.isInteger(t) || t % FP_TF !== 0) return no("candle time is not on the 5-minute grid");
  if (t * 1000 > nowMs + 600e3 || t * 1000 < nowMs - 7 * 86400e3) return no("candle time is more than 10 minutes ahead or 7 days old (check the PC clock)");
  const o = x.o, h = x.h, l = x.l, c = x.c;
  if (![o, h, l, c].every((v) => typeof v === "number" && Number.isFinite(v) && v > 100 && v < 100000)) return no("candle prices");
  if (h < Math.max(o, c, l) || l > Math.min(o, c, h) || h - l > 500) return no("candle high / low");
  if (!count(x.n) || !count(x.up) || !count(x.dn) || x.up + x.dn > x.n) return no("candle tick counts");
  if (typeof x.sp !== "number" || !Number.isFinite(x.sp) || x.sp < 0 || x.sp > 50) return no("candle spread");
  if (!Array.isArray(x.lv) || x.lv.length > FP_MAX_LEVELS) return no("candle levels");
  const lv = [], seen = new Set();
  let su = 0, sd = 0;
  for (const e of x.lv) {
    if (!Array.isArray(e) || e.length !== 3) return no("level is not [price, up, down]");
    const [p, u, d] = e;
    if (typeof p !== "number" || !Number.isFinite(p) || !count(u) || !count(d)) return no("level values");
    const k = Math.round(p / step);
    if (Math.abs(k * step - p) > 1e-6) return no("level price is not on the step");
    if (p < l - step - 1e-6 || p > h + 1e-6) return no("level outside the candle's range");
    if (seen.has(k)) return no("level repeated");
    seen.add(k); su += u; sd += d;
    lv.push([Math.round(k * step * 100) / 100, u, d]);
  }
  if (su !== x.up || sd !== x.dn) return no("level counts do not add up to the candle's");
  lv.sort((a, b) => b[0] - a[0]);
  return { ok: true, bar: { t, o: r3(o), h: r3(h), l: r3(l), c: r3(c), n: x.n, up: x.up, dn: x.dn, sp: r3(x.sp), lv } };
}

// A whole POST body; the post is refused if any candle fails (the EA logs the reason).
export function fpParse(text, nowMs = Date.now()) {
  const no = (why) => ({ ok: false, why });
  if (typeof text !== "string" || text.length > FP_MAX_BODY) return no("body too large");
  let b;
  try { b = JSON.parse(text); } catch (e) { return no("body is not JSON"); }
  if (!b || typeof b !== "object" || b.v !== 1) return no("unknown format version");
  if (b.tf !== FP_TF) return no("tf must be 300");
  if (!FP_STEPS.includes(b.step)) return no("step must be one of " + FP_STEPS.join(", "));
  if (typeof b.sym !== "string" || !/^[A-Za-z0-9._#+-]{1,20}$/.test(b.sym)) return no("symbol");
  if (!Number.isInteger(b.off) || Math.abs(b.off) > 14 * 3600) return no("server offset");
  if (!Array.isArray(b.bars) || b.bars.length > FP_MAX_BARS) return no("bars");
  const bars = [];
  for (const x of b.bars) { const r = fpBar(x, b.step, nowMs); if (!r.ok) return r; bars.push(r.bar); }
  const sent = Number.isFinite(b.sent) ? b.sent : null;
  return { ok: true, meta: { sym: b.sym, step: b.step, tf: FP_TF, off: b.off, sent, seen: nowMs }, bars };
}

// Candles into the store (Map t -> candle), replaced by time; older than keepSec behind the newest are dropped.
export function fpMerge(map, bars, keepSec = FP_KEEP_SEC) {
  const changed = [], dropped = [];
  for (const b of bars) { const old = map.get(b.t); if (!old || JSON.stringify(old) !== JSON.stringify(b)) { map.set(b.t, b); changed.push(b); } }
  let newest = -Infinity;
  for (const t of map.keys()) newest = Math.max(newest, t);
  for (const t of [...map.keys()]) if (t < newest - keepSec) { map.delete(t); dropped.push(t); }
  return { changed: changed.filter((b) => map.has(b.t)).sort((u, v) => u.t - v.t), dropped };
}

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
    this.fp = new Map(); this.fpMeta = null; this.fpDirty = new Set(); this.fpDrop = new Set(); this.fpSaved = 0;
    if (state && state.storage && state.blockConcurrencyWhile) {
      state.blockConcurrencyWhile(async () => {
        this.mhist = (await state.storage.get("mhist")) || {}; this.gbars = (await state.storage.get("gbars")) || [];
        this.fpMeta = (await state.storage.get("fpmeta")) || null;
        for (const [k, v] of await state.storage.list({ prefix: "fp:" })) this.fp.set(Number(k.slice(3)), v);
      });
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

  // the footprint store as the hello and the GET carry it
  fpState(now = Date.now()) { return { now, meta: this.fpMeta, bars: [...this.fp.values()].sort((u, v) => u.t - v.t) }; }
  onFootprint(text, now = Date.now()) {
    const r = fpParse(text, now);
    if (!r.ok) return jsonResp({ ok: false, why: r.why }, 400);
    const { changed, dropped } = fpMerge(this.fp, r.bars);
    this.fpMeta = r.meta;
    for (const b of changed) this.fpDirty.add(b.t);
    for (const t of dropped) { this.fpDirty.delete(t); this.fpDrop.add(t); }
    this.fpSave(now);
    this.broadcast({ type: "fp", now, meta: this.fpMeta, bars: changed });   // an empty post is the EA's "still here"
    const ts = [...this.fp.keys()];
    return jsonResp({ ok: true, stored: ts.length, changed: changed.length, oldest: ts.length ? Math.min(...ts) : null, newest: ts.length ? Math.max(...ts) : null });
  }
  // saved at most once a minute: the changed candles as fp:<t>, the receipt meta as fpmeta (128 keys a call at most)
  fpSave(now = Date.now(), force = false) {
    const st = this.state && this.state.storage;
    if (!st || (!force && now - this.fpSaved < 60000)) return;
    this.fpSaved = now;
    const keys = [...this.fpDirty];
    this.fpDirty.clear();
    for (let i = 0; i < keys.length || i === 0; i += 100) {
      const put = i === 0 ? { fpmeta: this.fpMeta } : {};
      for (const t of keys.slice(i, i + 100)) if (this.fp.has(t)) put["fp:" + t] = this.fp.get(t);
      st.put(put).catch(() => {});
    }
    const gone = [...this.fpDrop].map((t) => "fp:" + t);
    this.fpDrop.clear();
    for (let i = 0; i < gone.length; i += 100) st.delete(gone.slice(i, i + 100)).catch(() => {});
  }

  async fetch(req) {
    const path = req && req.url ? new URL(req.url).pathname : "";
    if (path === "/fp") return this.onFootprint(await req.text());
    if (path === "/fpstatus") {
      const ts = [...this.fp.keys()], m = this.fpMeta;
      return jsonResp({ ok: true, stored: ts.length, oldest: ts.length ? Math.min(...ts) : null, newest: ts.length ? Math.max(...ts) : null,
        last_received_ms: m ? m.seen : null, symbol: m ? m.sym : null, step: m ? m.step : null, now: Date.now() });
    }
    if (this.clients.size >= MAX_CLIENTS) return new Response("too many viewers", { status: 503 });
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    server.accept();
    this.clients.add(server);
    const bye = () => { this.clients.delete(server); if (this.clients.size === 0) this.closeUpstream(); };
    server.addEventListener("close", bye);
    server.addEventListener("error", bye);
    server.send(JSON.stringify({ type: "hello", symbol: this.sym(), status: this.status, last: this.last, macro: this.mlast, mhist: this.mhist, bars: this.gbars,
      fp: this.fpState() }));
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
