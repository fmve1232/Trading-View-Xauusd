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
//
// Cloud footprint, 24/7, no PC (operator 2026-12-14: "I want no dependency on the PC, as my PC can get off at any time,
// but I want the real-time data continuously 24/7"). With ALWAYS_ON = "true" the hub keeps the Finnhub gold stream open
// whenever gold trades (the scheduler's goldShut rule), with or without a viewer, and folds every gold tick into the
// same 5-minute footprint as the Expert Advisor (the tick rule on the feed's price, $0.50 levels), kept 12 hours, in
// each hello as fpc and sent to the open pages as {type:"fpc", now, meta, bars} once a second. The macro symbols
// are subscribed only while someone watches. An alarm every minute and the Worker's 5-minute cron reopen the stream
// after a restart.
// Safety budget: a Durable Object held open all day uses about 11,060 of the free plan's 13,000 GB-s a day, and how
// the stream's incoming messages count against the 100,000 requests a day is not documented. A free limit that runs
// out makes every Durable Object operation on the account fail until 00:00 UTC, the fast lane's included. So the
// always-on stream stops for the rest of the UTC day once it has received TAPE_MAX_MSGS messages (default 1,000,000),
// and while the market is shut; a page that is open still streams as before. /health and GET /footprint show the day's
// count. Measured 15 Dec 2026 (stream-relay run 49486379457): 235,361 messages from 00:00 to 07:16 UTC (9.0 a second)
// with every Durable Object call still answering, so the messages do not count one request each; a full day at that
// rate is about 778,000 (operator 2026-12-15: "Yes please" to 1,000,000). A PROXY, not orders, as the EA's footprint.

// cTrader demo feed (operator 2026-12-18; relay/ctrader.js): with the four CTRADER_* secrets set, the hub also keeps a
// connection to cTrader's demo price server while gold trades (always-on), subscribed to the gold symbol of the operator's
// own demo account. Every bid / ask change folds into a third 5-minute footprint (the tick rule on the mid, $0.50 levels,
// the average spread kept), sent to the open pages as {type:"fpt", now, meta, bars} once a second and in each hello as
// fpt, and into per-minute mid bars that GET /tape gives to the hourly check as ct. Display only; read-only scope.

import { goldShut } from "../scheduler/worker.js";
import { CtFeed, ctConfigured } from "./ctrader.js";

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
export const TAPE_BUDGET = 1000000;          // upstream messages a UTC day for the always-on stream (env TAPE_MAX_MSGS)
export const TAPE_STEP = 0.5;                // the cloud footprint's level step ($), as the EA's default
// a page gets the cloud footprint's changes once a second (operator 2026-12-18: "I want to get data live to be updated
// on each second"; 5 s before). Outgoing WebSocket messages are not billed by Cloudflare, so this stays $0; the upstream
// Finnhub messages, the budget and the saving (once a minute) are unchanged.
export const TAPE_SEND_MS = 1000;
export const ALARM_MS = 60000;               // the always-on check
export const CT_SEND_MS = 1000;              // the cTrader footprint's changes reach open pages once a second
export const alwaysOn = (env) => String((env && env.ALWAYS_ON) || "").toLowerCase() === "true";
export const tapeBudget = (env) => { const n = Number(env && env.TAPE_MAX_MSGS); return Number.isFinite(n) && n > 0 ? Math.floor(n) : TAPE_BUDGET; };
export const utcDay = (ms) => new Date(ms).toISOString().slice(0, 10);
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
        footprint: fpConfigured(env), always_on: alwaysOn(env), tape_budget: tapeBudget(env), ctrader: ctConfigured(env) }),
        { headers: { "content-type": "application/json" } });
    }
    if (url.pathname === "/footprint") return footprintRoute(req, env);
    // GET /tape (operator 2026-12-16: "please ensure that we have an independent and cloud source of live tick data before
    // implementation"): the cloud stream's state, its per-minute gold bars (4 hours) and its 5-minute tick candles without
    // their price levels, for the hourly check against independent prices (audit/tools/tick_source_check.py). Read only, no
    // key, like /health and /footprint; it opens no stream and adds no viewer. The prices are the ones the public site shows.
    if (url.pathname === "/tape") {
      if (req.method !== "GET") return new Response("GET only", { status: 405 });
      return env.HUB.get(env.HUB.idFromName("xau")).fetch(new Request("https://hub/tape"));
    }
    if (url.pathname !== "/stream") return new Response("not found", { status: 404 });
    if ((req.headers.get("Upgrade") || "").toLowerCase() !== "websocket") return new Response("expected a WebSocket", { status: 426 });
    if (!originAllowed(req.headers.get("Origin") || "", env.ALLOWED_ORIGINS)) return new Response("origin not allowed", { status: 403 });
    return env.HUB.get(env.HUB.idFromName("xau")).fetch(req);
  },
  // the 5-minute cron: wakes the hub so the always-on stream and its alarm come back after a restart or a deploy
  async scheduled(event, env, ctx) {
    if (!alwaysOn(env)) return;
    ctx.waitUntil(env.HUB.get(env.HUB.idFromName("xau")).fetch(new Request("https://hub/wake")));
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

// One price into the cloud footprint: st = {bars: Map(t -> candle with lvm: Map(level index -> [up, dn])), prev, dir}.
// The tick rule as the EA and quantum/mt5.py: a price above the previous one = up, below = down, unchanged = the last
// direction; the first price after a (re)connect only seeds it (counted in n, not classed). t in ms.
export function tapeFold(st, t, p, step = TAPE_STEP) {
  const t5 = Math.floor(t / 1000 / FP_TF) * FP_TF;
  let b = st.bars.get(t5);
  if (!b) { b = { t: t5, o: p, h: p, l: p, c: p, n: 0, up: 0, dn: 0, sp: null, lvm: new Map() }; st.bars.set(t5, b); }
  b.h = Math.max(b.h, p); b.l = Math.min(b.l, p); b.c = p; b.n++;
  if (st.prev !== null) {
    const d = p > st.prev ? 1 : p < st.prev ? -1 : st.dir;
    st.dir = d;
    if (d) {
      const k = Math.floor(p / step + 1e-7), e = b.lvm.get(k) || [0, 0];
      e[d > 0 ? 0 : 1]++; b.lvm.set(k, e);
      if (d > 0) b.up++; else b.dn++;
    }
  }
  st.prev = p;
  return b;
}
// a cloud candle in the EA's format (levels high to low; no spread: the feed carries none)
export function tapeBar(b, step = TAPE_STEP) {
  const lv = [...b.lvm].filter(([, e]) => e[0] || e[1]).sort((u, v) => v[0] - u[0]).map(([k, e]) => [Math.round(k * step * 100) / 100, e[0], e[1]]);
  return { t: b.t, o: b.o, h: b.h, l: b.l, c: b.c, n: b.n, up: b.up, dn: b.dn, sp: null, lv };
}
// a stored candle back into the working form
export function tapeLoad(x, step = TAPE_STEP) {
  return { ...x, lvm: new Map((x.lv || []).map(([p, u, d]) => [Math.round(p / step), [u, d]])) };
}
// a cTrader candle: the cloud format with its average spread (the feed has bid and ask)
export function ctBar(b, step = TAPE_STEP) {
  return { ...tapeBar(b, step), sp: b.spk ? Math.round((b.sps / b.spk) * 1000) / 1000 : null };
}
export function ctLoad(x, step = TAPE_STEP) {
  const b = tapeLoad(x, step);
  if (Number.isFinite(x.sp) && x.n > 0) { b.spk = x.n; b.sps = x.sp * x.n; }
  return b;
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
    this.tape = { bars: new Map(), prev: null, dir: 0 }; this.tapeDay = { day: "", msgs: 0, last_msg_ms: null, last_tick_ms: null };
    this.tapeDirty = new Set(); this.tapeDrop = new Set(); this.tapeSaved = 0; this.tapeSent = 0; this.tapeChanged = new Set(); this.tapeTimer = null;
    this.subs = new Set();
    this.ct = null; this.ctConnect = null; this.ctTape = { bars: new Map(), prev: null, dir: 0 }; this.ctMin = [];
    this.ctChanged = new Set(); this.ctDirty = new Set(); this.ctDrop = new Set(); this.ctSaved = 0; this.ctSent = 0; this.ctTimer = null;
    if (state && state.storage && state.blockConcurrencyWhile) {
      state.blockConcurrencyWhile(async () => {
        this.mhist = (await state.storage.get("mhist")) || {}; this.gbars = (await state.storage.get("gbars")) || [];
        this.fpMeta = (await state.storage.get("fpmeta")) || null;
        for (const [k, v] of await state.storage.list({ prefix: "fp:" })) this.fp.set(Number(k.slice(3)), v);
        this.tapeDay = (await state.storage.get("tapeday")) || this.tapeDay;
        for (const [k, v] of await state.storage.list({ prefix: "fpc:" })) this.tape.bars.set(Number(k.slice(4)), tapeLoad(v));
        for (const [k, v] of await state.storage.list({ prefix: "fpt:" })) this.ctTape.bars.set(Number(k.slice(4)), ctLoad(v));
        this.ctMin = (await state.storage.get("ctmin")) || [];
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

  // ---- the always-on stream and the cloud footprint ----
  marketOpen(now = Date.now()) { return !goldShut(new Date(now)); }
  // the day's upstream messages; a new UTC day starts at zero
  rollDay(now = Date.now()) { const d = utcDay(now); if (this.tapeDay.day !== d) this.tapeDay = { ...this.tapeDay, day: d, msgs: 0 }; }
  budgetSpent(now = Date.now()) { this.rollDay(now); return this.tapeDay.msgs >= tapeBudget(this.env); }
  // the stream is wanted while a page is open, or (always-on) while gold trades and today's budget lasts
  wantUp(now = Date.now()) { return this.clients.size > 0 || (alwaysOn(this.env) && this.marketOpen(now) && !this.budgetSpent(now)); }
  tapeMeta(now = Date.now()) {
    this.rollDay(now);
    return { src: "cloud", feed: this.sym(), step: TAPE_STEP, tf: FP_TF, seen: this.tapeDay.last_tick_ms, last_msg_ms: this.tapeDay.last_msg_ms,
      open: Boolean(this.up), market_open: this.marketOpen(now), always_on: alwaysOn(this.env), msgs_today: this.tapeDay.msgs,
      budget: tapeBudget(this.env), paused: alwaysOn(this.env) && this.budgetSpent(now) };
  }
  // what GET /tape shows: no candle levels, no viewer added, nothing written
  tapeSnapshot(now = Date.now()) {
    return { ok: true, now, symbol: this.sym(), status: this.status, meta: this.tapeMeta(now), minutes: this.gbars,
      candles: [...this.tape.bars.values()].sort((u, v) => u.t - v.t).map((b) => ({ t: b.t, o: b.o, h: b.h, l: b.l, c: b.c, n: b.n, up: b.up, dn: b.dn })),
      ct: { meta: this.ctMeta(now), minutes: this.ctMin } };
  }
  tapeState(now = Date.now()) {
    return { now, meta: this.tapeMeta(now), bars: [...this.tape.bars.values()].sort((u, v) => u.t - v.t).map((b) => tapeBar(b)) };
  }
  // the gold ticks of one upstream message into the cloud footprint; 12 hours kept; pages told once a second
  tapeIn(trades, now = Date.now()) {
    if (!trades.length) return;
    for (const x of [...trades].sort((u, v) => u.t - v.t)) { const b = tapeFold(this.tape, x.t, x.p); this.tapeChanged.add(b.t); this.tapeDirty.add(b.t); }
    this.tapeDay.last_tick_ms = now;
    let newest = -Infinity;
    for (const t of this.tape.bars.keys()) newest = Math.max(newest, t);
    for (const t of [...this.tape.bars.keys()]) if (t < newest - FP_KEEP_SEC) { this.tape.bars.delete(t); this.tapeDirty.delete(t); this.tapeChanged.delete(t); this.tapeDrop.add(t); }
    this.tapeSave(now);
    this.tapeSoon(now);
  }
  tapeSoon(now = Date.now()) {
    if (this.tapeTimer) return;
    this.tapeTimer = setTimeout(() => { this.tapeTimer = null; this.tapeFlush(); }, Math.max(0, this.tapeSent + TAPE_SEND_MS - now));
  }
  tapeFlush(now = Date.now()) {
    this.tapeSent = now;
    const bars = [...this.tapeChanged].filter((t) => this.tape.bars.has(t)).sort((u, v) => u - v).map((t) => tapeBar(this.tape.bars.get(t)));
    this.tapeChanged.clear();
    if (this.clients.size) this.broadcast({ type: "fpc", now, meta: this.tapeMeta(now), bars });
  }
  // saved at most once a minute: the changed candles as fpc:<t> and the day's count as tapeday
  tapeSave(now = Date.now(), force = false) {
    const st = this.state && this.state.storage;
    if (!st || (!force && now - this.tapeSaved < 60000)) return;
    this.tapeSaved = now;
    const keys = [...this.tapeDirty];
    this.tapeDirty.clear();
    for (let i = 0; i < keys.length || i === 0; i += 100) {
      const put = i === 0 ? { tapeday: this.tapeDay } : {};
      for (const t of keys.slice(i, i + 100)) if (this.tape.bars.has(t)) put["fpc:" + t] = tapeBar(this.tape.bars.get(t));
      st.put(put).catch(() => {});
    }
    const gone = [...this.tapeDrop].map((t) => "fpc:" + t);
    this.tapeDrop.clear();
    for (let i = 0; i < gone.length; i += 100) st.delete(gone.slice(i, i + 100)).catch(() => {});
  }
  // ---- cTrader demo feed (relay/ctrader.js) ----
  // wanted with the four secrets set, always-on, while gold trades
  wantCt(now = Date.now()) { return ctConfigured(this.env) && alwaysOn(this.env) && this.marketOpen(now); }
  async ctReconcile(now = Date.now()) {
    if (this.wantCt(now)) {
      if (!this.ct) {
        const connect = this.ctConnect || (await import("cloudflare:sockets")).connect;
        this.ct = new CtFeed({ env: this.env, storage: this.state && this.state.storage, connect, onQuote: (q) => this.ctIn(q), onChange: () => this.ctSoon() });
      }
      if (this.ct.closed) await this.ct.start();
    } else if (this.ct && !this.ct.closed) this.ct.stop(this.marketOpen(now) ? "off" : "market shut");
  }
  ctMeta(now = Date.now()) {
    const m = this.ct ? this.ct.meta(now) : { src: "ctrader", status: ctConfigured(this.env) ? "idle" : "not configured", seen: null, open: false };
    return { ...m, configured: ctConfigured(this.env), step: TAPE_STEP, tf: FP_TF, market_open: this.marketOpen(now), always_on: alwaysOn(this.env) };
  }
  ctState(now = Date.now()) {
    if (!ctConfigured(this.env) && !this.ctTape.bars.size) return null;
    return { now, meta: this.ctMeta(now), bars: [...this.ctTape.bars.values()].sort((u, v) => u.t - v.t).map((b) => ctBar(b)) };
  }
  // one quote (the mid, and the spread kept per candle) into the per-minute bars and the 5-minute footprint; 12 hours kept
  ctIn(q, now = Date.now()) {
    const mid = (q.bid + q.ask) / 2, sp = q.ask - q.bid;
    if (!(mid > 0) || !(sp >= 0)) return;
    foldMinute(this.ctMin, q.t, mid);
    const b = tapeFold(this.ctTape, q.t, mid);
    b.sps = (b.sps || 0) + sp; b.spk = (b.spk || 0) + 1;
    this.ctChanged.add(b.t); this.ctDirty.add(b.t);
    let newest = -Infinity;
    for (const t of this.ctTape.bars.keys()) newest = Math.max(newest, t);
    for (const t of [...this.ctTape.bars.keys()]) if (t < newest - FP_KEEP_SEC) { this.ctTape.bars.delete(t); this.ctDirty.delete(t); this.ctChanged.delete(t); this.ctDrop.add(t); }
    this.ctSave(now);
    this.ctSoon(now);
  }
  ctSoon(now = Date.now()) {
    if (this.ctTimer) return;
    this.ctTimer = setTimeout(() => { this.ctTimer = null; this.ctFlush(); }, Math.max(0, this.ctSent + CT_SEND_MS - now));
  }
  ctFlush(now = Date.now()) {
    this.ctSent = now;
    const bars = [...this.ctChanged].filter((t) => this.ctTape.bars.has(t)).sort((u, v) => u - v).map((t) => ctBar(this.ctTape.bars.get(t)));
    this.ctChanged.clear();
    if (this.clients.size) this.broadcast({ type: "fpt", now, meta: this.ctMeta(now), bars });
  }
  // saved at most once a minute: the changed candles as fpt:<t> and the minute bars as ctmin
  ctSave(now = Date.now(), force = false) {
    const st = this.state && this.state.storage;
    if (!st || (!force && now - this.ctSaved < 60000)) return;
    this.ctSaved = now;
    const keys = [...this.ctDirty];
    this.ctDirty.clear();
    for (let i = 0; i < keys.length || i === 0; i += 100) {
      const put = i === 0 ? { ctmin: this.ctMin } : {};
      for (const t of keys.slice(i, i + 100)) if (this.ctTape.bars.has(t)) put["fpt:" + t] = ctBar(this.ctTape.bars.get(t));
      st.put(put).catch(() => {});
    }
    const gone = [...this.ctDrop].map((t) => "fpt:" + t);
    this.ctDrop.clear();
    for (let i = 0; i < gone.length; i += 100) st.delete(gone.slice(i, i + 100)).catch(() => {});
  }
  // gold always; the macro symbols only while a page is open (fewer messages when nobody watches)
  syncSubs() {
    if (!this.up) return;
    const want = new Set([this.sym(), ...(this.clients.size ? macroSymbols(this.env) : [])]);
    for (const s of want) if (!this.subs.has(s)) { try { this.up.send(JSON.stringify({ type: "subscribe", symbol: s })); } catch (e) { /* reconnects */ } }
    for (const s of this.subs) if (!want.has(s)) { try { this.up.send(JSON.stringify({ type: "unsubscribe", symbol: s })); } catch (e) { /* reconnects */ } }
    this.subs = want;
  }
  // the minute check: open the stream when it is wanted, close it when nobody needs it (market shut or budget spent)
  async reconcile(now = Date.now()) {
    if (this.wantUp(now) && !this.up) await this.openUpstream();      // awaited: the alarm returns with the stream open
    else if (!this.wantUp(now) && this.up && this.clients.size === 0) this.closeUpstream("always-on paused");
    this.tapeSave(now);
    try { await this.ctReconcile(now); } catch (e) { /* the cTrader feed never stops the main stream */ }
  }
  async armAlarm(now = Date.now()) {
    const st = this.state && this.state.storage;
    if (!alwaysOn(this.env) || !st || !st.setAlarm) return;
    const cur = st.getAlarm ? await st.getAlarm() : null;
    if (!cur || cur < now) await st.setAlarm(now + ALARM_MS);
  }
  async alarm() {
    const st = this.state && this.state.storage;
    try { await this.reconcile(); } finally { if (alwaysOn(this.env) && st && st.setAlarm) await st.setAlarm(Date.now() + ALARM_MS); }
  }

  async fetch(req) {
    const path = req && req.url ? new URL(req.url).pathname : "";
    if (path === "/wake") { await this.reconcile(); await this.armAlarm(); return jsonResp({ ok: true, cloud: this.tapeMeta() }); }
    if (path === "/fp") return this.onFootprint(await req.text());
    if (path === "/tape") return jsonResp(this.tapeSnapshot());
    if (path === "/fpstatus") {
      const ts = [...this.fp.keys()], m = this.fpMeta;
      return jsonResp({ ok: true, stored: ts.length, oldest: ts.length ? Math.min(...ts) : null, newest: ts.length ? Math.max(...ts) : null,
        last_received_ms: m ? m.seen : null, symbol: m ? m.sym : null, step: m ? m.step : null, now: Date.now(),
        cloud: { ...this.tapeMeta(), stored: this.tape.bars.size }, ctrader: { ...this.ctMeta(), stored: this.ctTape.bars.size } });
    }
    if (this.clients.size >= MAX_CLIENTS) return new Response("too many viewers", { status: 503 });
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    server.accept();
    this.clients.add(server);
    const bye = () => { this.clients.delete(server); if (this.clients.size === 0 && !this.wantUp()) this.closeUpstream(); else this.syncSubs(); };
    server.addEventListener("close", bye);
    server.addEventListener("error", bye);
    server.send(JSON.stringify({ type: "hello", symbol: this.sym(), status: this.status, last: this.last, macro: this.mlast, mhist: this.mhist, bars: this.gbars,
      fp: this.fpState(), fpc: this.tapeState(), fpt: this.ctState() }));
    if (!this.up) this.openUpstream(); else this.syncSubs();
    this.armAlarm().catch(() => {});
    return new Response(null, { status: 101, webSocket: client });
  }

  broadcast(obj) {
    const s = JSON.stringify(obj);
    for (const c of this.clients) { try { c.send(s); } catch (e) { this.clients.delete(c); } }
  }
  setStatus(status) { this.status = status; this.broadcast({ type: "status", status }); }

  async openUpstream() {
    if (this.up || !this.wantUp()) return;
    if (!this.env.FINNHUB_KEY) { this.setStatus("no Finnhub key configured"); return; }
    this.setStatus("connecting");
    try {
      const resp = await fetch("https://ws.finnhub.io?token=" + encodeURIComponent(this.env.FINNHUB_KEY), { headers: { Upgrade: "websocket" } });
      const ws = resp.webSocket;
      if (!ws) throw new Error("upstream refused (HTTP " + resp.status + ")");
      ws.accept();
      this.up = ws; this.subs = new Set(); this.tape.prev = null;     // a new connection: the tick rule seeds again
      this.syncSubs();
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
    if (!this.wantUp()) return;
    const d = this.backoff; this.backoff = Math.min(this.backoff * 2, 60000);
    setTimeout(() => this.openUpstream(), d);
  }
  closeUpstream(reason = "no viewers") {
    if (this.up) { try { this.up.close(1000, reason); } catch (e) { /* already closed */ } }
    this.up = null; this.subs = new Set(); this.status = "idle";
  }

  onUpstream(data, now = Date.now()) {
    this.rollDay(now); this.tapeDay.msgs++; this.tapeDay.last_msg_ms = now;   // every incoming message counts toward the day's budget
    // nobody watching and not wanted any more (budget spent, market shut): this message is the last one taken
    if (this.up && this.clients.size === 0 && !this.wantUp(now)) this.closeUpstream("always-on paused");
    let m; try { m = JSON.parse(data); } catch (e) { return; }
    if (m.type === "error") { this.setStatus("upstream: " + String(m.msg || "error").slice(0, 120)); return; }
    this.tapeIn(tradesOf(m, this.sym()), now);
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
