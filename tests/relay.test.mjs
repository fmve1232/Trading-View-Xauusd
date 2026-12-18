// node --test tests/relay.test.mjs  (run by tests/test_relay.py)
import test from "node:test";
import assert from "node:assert/strict";
import { originAllowed, pickTicks, pickMacro, macroSymbols, histSymbols, foldMinute, tradesOf, Hub,
  tokenOk, fpBar, fpParse, fpMerge, fpConfigured, FP_KEEP_SEC,
  tapeFold, tapeBar, tapeLoad, alwaysOn, tapeBudget, utcDay, TAPE_BUDGET, TAPE_SEND_MS } from "../relay/worker.js";
import worker from "../relay/worker.js";

const SYM = "OANDA:XAU_USD";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function client() { const c = { sent: [], send: (s) => c.sent.push(JSON.parse(s)) }; return c; }
function fakeUpstream() {
  const ws = { sent: [], closed: false, handlers: {}, accept() {}, send(s) { ws.sent.push(JSON.parse(s)); },
    addEventListener(k, f) { ws.handlers[k] = f; }, close() { ws.closed = true; } };
  return ws;
}

test("origin allow-list", () => {
  assert.ok(originAllowed("https://fmve1232.github.io", "https://fmve1232.github.io"));
  assert.ok(!originAllowed("https://evil.example", "https://fmve1232.github.io, https://x.y"));
  assert.ok(originAllowed("anything", ""));                        // unset = open (documented)
});

test("tick parsing keeps the newest valid tick and the batch range", () => {
  const k = pickTicks({ type: "trade", data: [
    { s: SYM, p: 4286.1, t: 3, v: 1 }, { s: SYM, p: 4287.4, t: 5, v: 1 }, { s: SYM, p: 4285.9, t: 4, v: 1 },
    { s: "OANDA:EUR_USD", p: 1.1, t: 9 }, { s: SYM, p: 0, t: 10 }, { s: SYM, p: "x", t: 11 } ] }, SYM);
  assert.deepEqual(k, { p: 4287.4, t: 5, h: 4287.4, l: 4285.9, n: 3 });
  assert.equal(pickTicks({ type: "ping" }, SYM), null);
  assert.equal(pickTicks({ type: "trade", data: [{ s: "OANDA:EUR_USD", p: 1, t: 1 }] }, SYM), null);
});

test("throttle: a burst becomes one message with the burst's high and low", async () => {
  const hub = new Hub({}, { SYMBOL: SYM }); const c = client(); hub.clients.add(c);
  for (const [p, t] of [[4286, 1], [4290, 2], [4281, 3], [4288, 4]]) hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: SYM, p, t }] }));
  await sleep(120);
  const ticks = c.sent.filter((m) => m.type === "tick");
  assert.equal(ticks.length, 1);
  assert.deepEqual(ticks[0], { type: "tick", p: 4288, t: 4, h: 4290, l: 4281, n: 4 });
  hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: SYM, p: 4289, t: 5 }] }));
  await sleep(20);
  assert.equal(c.sent.filter((m) => m.type === "tick").length, 1, "second message waits for the 250 ms spacing");
  await sleep(500);
  assert.equal(c.sent.filter((m) => m.type === "tick").length, 2);
});

test("one upstream, subscribed; closed when the last viewer leaves; key never echoed", async () => {
  const up = fakeUpstream(); let calls = 0, calledUrl = "";
  globalThis.fetch = async (url) => { calls++; calledUrl = url; return { status: 101, webSocket: up }; };
  const hub = new Hub({}, { SYMBOL: SYM, FINNHUB_KEY: "SECRET123" });
  const a = client(), b = client(); hub.clients.add(a); hub.clients.add(b);
  await hub.openUpstream(); await hub.openUpstream();
  assert.equal(calls, 1);
  assert.ok(calledUrl.includes("token=SECRET123"));
  assert.deepEqual(up.sent, [{ type: "subscribe", symbol: SYM }]);
  assert.equal(hub.status, "live");
  assert.ok(!JSON.stringify(a.sent).includes("SECRET123"));
  hub.clients.clear(); hub.closeUpstream();
  assert.ok(up.closed); assert.equal(hub.status, "idle");
});

test("missing key and upstream errors are reported, not thrown", async () => {
  const hub = new Hub({}, { SYMBOL: SYM }); const c = client(); hub.clients.add(c);
  await hub.openUpstream();
  assert.equal(c.sent.at(-1).status, "no Finnhub key configured");
  hub.onUpstream(JSON.stringify({ type: "error", msg: "Subscribing to too many symbols" }));
  assert.match(c.sent.at(-1).status, /^upstream: Subscribing/);
  globalThis.fetch = async () => { throw new Error("connect failed https://ws.finnhub.io?token=SECRET123"); };
  const h2 = new Hub({}, { SYMBOL: SYM, FINNHUB_KEY: "SECRET123" }); const d = client(); h2.clients.add(d);
  await h2.openUpstream();
  h2.clients.clear();                                               // stop the retry loop
  assert.match(d.sent.at(-1).status, /^error: /);
  assert.ok(!JSON.stringify(d.sent).includes("SECRET123"), "the key is redacted from error text");
});

test("macro symbols: subscribed on the same upstream, sent once a second, only what changed", async () => {
  const MS = "OANDA:USD_JPY,OANDA:WTICO_USD";
  assert.deepEqual(macroSymbols({ MACRO_SYMBOLS: MS + ", " }), ["OANDA:USD_JPY", "OANDA:WTICO_USD"]);
  assert.deepEqual(pickMacro({ type: "trade", data: [{ s: "OANDA:USD_JPY", p: 150.1, t: 2 }, { s: "OANDA:USD_JPY", p: 150.2, t: 3 },
    { s: SYM, p: 4300, t: 4 }, { s: "OANDA:WTICO_USD", p: -1, t: 5 }] }, ["OANDA:USD_JPY", "OANDA:WTICO_USD"]), { "OANDA:USD_JPY": { p: 150.2, t: 3 } });
  const up = fakeUpstream();
  globalThis.fetch = async () => ({ status: 101, webSocket: up });
  const hub = new Hub({}, { SYMBOL: SYM, FINNHUB_KEY: "K", MACRO_SYMBOLS: MS }); const c = client(); hub.clients.add(c);
  await hub.openUpstream();
  assert.deepEqual(up.sent.map((m) => m.symbol), [SYM, "OANDA:USD_JPY", "OANDA:WTICO_USD"]);
  hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: "OANDA:USD_JPY", p: 150.3, t: 6 }, { s: SYM, p: 4301, t: 6 }] }));
  hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: "OANDA:USD_JPY", p: 150.4, t: 7 }] }));
  await sleep(300);
  assert.equal(c.sent.filter((m) => m.type === "macro").length, 0, "macro waits for its 1 s batch");
  assert.equal(c.sent.filter((m) => m.type === "tick").length, 1, "gold ticks are not slowed by it");
  await sleep(900);
  const mac = c.sent.filter((m) => m.type === "macro");
  assert.equal(mac.length, 1);
  assert.deepEqual(mac[0].q, { "OANDA:USD_JPY": { p: 150.4, t: 7 } });
  hub.clients.clear(); hub.closeUpstream();
});

test("per-minute history for HIST_SYMBOLS: last price per minute, 3 hours", async () => {
  const T = "OANDA:USB10Y_USD";
  assert.deepEqual(histSymbols({ HIST_SYMBOLS: T + ", " }), [T]);
  const hub = new Hub({}, { SYMBOL: SYM, HIST_SYMBOLS: T });
  const m0 = 1_800_000_000_000 - (1_800_000_000_000 % 60000);
  hub.record({ [T]: { p: 112.1, t: m0 + 1000 }, "OANDA:USD_JPY": { p: 150, t: m0 } });
  hub.record({ [T]: { p: 112.2, t: m0 + 59000 } });           // same minute: replaced
  hub.record({ [T]: { p: 112.3, t: m0 + 61000 } });
  assert.deepEqual(hub.mhist, { [T]: [[m0, 112.2], [m0 + 60000, 112.3]] });
  hub.record({ [T]: { p: 112.4, t: m0 + 4 * 3600e3 } });      // older than 3 h: trimmed
  assert.deepEqual(hub.mhist[T], [[m0 + 4 * 3600e3, 112.4]]);
});

test("per-minute gold bars: OHLC per minute, 4 hours, sent in every hello (operator 2026-12-01)", async () => {
  const m0 = 1_800_000_000_000 - (1_800_000_000_000 % 60000);
  const a = [];
  for (const [t, p] of [[m0 + 1000, 3664.2], [m0 + 20000, 3677.3], [m0 + 40000, 3663.7], [m0 + 59000, 3666.3], [m0 + 61000, 3668.0]]) foldMinute(a, t, p);
  assert.deepEqual(a, [[m0, 3664.2, 3677.3, 3663.7, 3666.3], [m0 + 60000, 3668.0, 3668.0, 3668.0, 3668.0]]);
  foldMinute(a, m0 + 30000, 3680.1);                         // a late trade widens its own minute, close unchanged
  assert.deepEqual(a[0], [m0, 3664.2, 3680.1, 3663.7, 3666.3]);
  foldMinute(a, m0 + 5 * 3600e3, 3700);                      // older than 4 h behind the newest: trimmed
  assert.deepEqual(a, [[m0 + 5 * 3600e3, 3700, 3700, 3700, 3700]]);
  assert.deepEqual(tradesOf({ type: "trade", data: [{ s: SYM, p: 1, t: 2 }, { s: "X", p: 1, t: 2 }, { s: SYM, p: 0, t: 3 }] }, SYM), [{ s: SYM, p: 1, t: 2 }]);
  const saved = {};
  const hub = new Hub({ storage: { put: async (k, v) => { saved[k] = v; } } }, { SYMBOL: SYM });
  hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: SYM, p: 3664.2, t: m0 + 1000 }, { s: SYM, p: 3677.3, t: m0 + 2000 }, { s: "OANDA:EUR_USD", p: 1.1, t: m0 + 3000 }] }));
  assert.deepEqual(hub.gbars, [[m0, 3664.2, 3677.3, 3664.2, 3677.3]]);
  assert.deepEqual(saved.gbars, hub.gbars, "saved for the next hub instance");
  globalThis.WebSocketPair = function () { const mk = () => ({ sent: [], accept() {}, send(s) { this.sent.push(JSON.parse(s)); }, addEventListener() {} }); return [mk(), mk()]; };
  const OrigResp = globalThis.Response;
  globalThis.Response = function (body, init) { return { status: (init && init.status) || 200, webSocket: init && init.webSocket }; };
  hub.up = {};                                                 // an upstream already open: hello only
  const r = await hub.fetch();
  globalThis.Response = OrigResp;
  const server = [...hub.clients][0];
  assert.equal(server.sent[0].type, "hello");
  assert.deepEqual(server.sent[0].bars, [[m0, 3664.2, 3677.3, 3664.2, 3677.3]]);
  assert.equal(r.status, 101);
  hub.clients.clear(); hub.up = null;
});

// ---------- MT5 tick footprint from the operator's PC (operator 2026-12-13; display only) ----------
const NOW = 1_797_000_000_000;                                   // ms; 1797000000 s is on the 5-minute grid
const T0 = 1_797_000_000 - 600;                                  // a candle 10 minutes before NOW
const TOKEN = "k".repeat(32);
const bar = (over = {}) => ({ t: T0, o: 4300.15, h: 4301.4, l: 4299.6, c: 4300.9, n: 9, up: 5, dn: 3, sp: 0.21,
  lv: [[4299.5, 0, 2], [4300.0, 2, 1], [4301.0, 3, 0]], ...over });
const body = (bars, over = {}) => JSON.stringify({ v: 1, sym: "XAUUSD", tf: 300, step: 0.5, off: 7200, sent: NOW - 900, bars, ...over });

test("footprint write key: Bearer FP_TOKEN, 24+ characters, exact match", () => {
  assert.ok(tokenOk("Bearer " + TOKEN, TOKEN));
  assert.ok(!tokenOk("Bearer " + TOKEN.slice(1) + "x", TOKEN));
  assert.ok(!tokenOk("Bearer " + TOKEN + " ", TOKEN));
  assert.ok(!tokenOk(TOKEN, TOKEN), "the Bearer prefix is required");
  assert.ok(!tokenOk(null, TOKEN));
  assert.ok(!tokenOk("Bearer short", "short"), "a short key never matches");
  assert.ok(!fpConfigured({ FP_TOKEN: "short" }) && fpConfigured({ FP_TOKEN: TOKEN }) && !fpConfigured({}));
});

test("footprint candle: valid one kept, levels sorted high to low, numbers rounded", () => {
  const r = fpBar(bar({ lv: [[4300.0, 2, 1], [4301.0, 3, 0], [4299.5, 0, 2]] }), 0.5, NOW);
  assert.ok(r.ok, r.why);
  assert.deepEqual(r.bar.lv, [[4301, 3, 0], [4300, 2, 1], [4299.5, 0, 2]]);
  assert.equal(fpBar(bar({ o: 4300.12345, l: 4299.6 }), 0.5, NOW).bar.o, 4300.123);
});

test("footprint candle: every malformed field is refused with its reason", () => {
  const bad = [
    [{ t: T0 + 1 }, /5-minute grid/], [{ t: (NOW + 3600e3) / 1000 - ((NOW + 3600e3) / 1000) % 300 }, /ahead/],
    [{ t: T0 - 8 * 86400 }, /7 days/], [{ o: "4300" }, /prices/], [{ h: 4300.0 }, /high \/ low/],
    [{ h: 4900, lv: [] , up: 0, dn: 0 }, /high \/ low/], [{ n: 7 }, /tick counts/], [{ up: -1 }, /tick counts/],
    [{ sp: -0.1 }, /spread/], [{ lv: "x" }, /levels/], [{ lv: [[4300.2, 2, 1]] }, /on the step/],
    [{ lv: [[4310.0, 5, 3]] }, /outside/], [{ lv: [[4300.0, 2, 1], [4300.0, 3, 2]] }, /repeated/],
    [{ lv: [[4300.0, 5, 2]] }, /add up/], [{ lv: [[4300.0, 5]] }, /\[price, up, down\]/], [{ lv: [[4300.0, 1.5, 0]] }, /level values/],
  ];
  for (const [over, why] of bad) { const r = fpBar(bar(over), 0.5, NOW); assert.ok(!r.ok, JSON.stringify(over)); assert.match(r.why, why); }
  assert.ok(!fpBar(null, 0.5, NOW).ok && !fpBar([1], 0.5, NOW).ok);
});

test("footprint post: header fields checked, one bad candle refuses the post, no account data accepted", () => {
  const ok = fpParse(body([bar()]), NOW);
  assert.ok(ok.ok, ok.why);
  assert.deepEqual(ok.meta, { sym: "XAUUSD", step: 0.5, tf: 300, off: 7200, sent: NOW - 900, seen: NOW });
  assert.deepEqual(Object.keys(ok.meta).sort(), ["off", "seen", "sent", "step", "sym", "tf"], "only these fields are kept");
  const extra = fpParse(body([bar()], { login: 12345678, server: "Broker-Live" }), NOW);
  assert.ok(extra.ok && !("login" in extra.meta) && !JSON.stringify(extra).includes("12345678"), "unknown fields are dropped");
  for (const [b, why] of [["{", /not JSON/], [body([], { v: 2 }), /version/], [body([], { tf: 900 }), /tf/], [body([], { step: 0.3 }), /step/],
    [body([], { sym: "XAU USD" }), /symbol/], [body([], { off: 3.5 }), /offset/], [body([], { off: 15 * 3600 }), /offset/],
    [body(Array(49).fill(bar())), /bars/], [body([bar(), bar({ n: 1 })]), /tick counts/], ["x".repeat(262145), /too large/]]) {
    const r = fpParse(b, NOW); assert.ok(!r.ok); assert.match(r.why, why);
  }
  assert.ok(fpParse(body([]), NOW).ok, "an empty post is the EA's heartbeat");
  assert.ok(fpParse(body([bar({ lv: [[4300.3, 5, 3]] })], { step: 0.1 }), NOW).ok, "0.1 steps");
});

test("footprint store: replaced by time, unchanged candles not re-sent, 12 hours behind the newest", () => {
  const m = new Map();
  let r = fpMerge(m, [bar(), bar({ t: T0 + 300 })]);
  assert.deepEqual(r.changed.map((b) => b.t), [T0, T0 + 300]);
  r = fpMerge(m, [bar(), bar({ t: T0 + 300, c: 4301.0 })]);
  assert.deepEqual(r.changed.map((b) => b.t), [T0 + 300], "only what changed");
  assert.equal(m.get(T0 + 300).c, 4301.0);
  r = fpMerge(m, [bar({ t: T0 + FP_KEEP_SEC + 300 })]);
  assert.deepEqual(r.dropped, [T0], "older than 12 hours behind the newest");
  r = fpMerge(m, [bar({ t: T0 - 300 })]);
  assert.deepEqual(r.changed, [], "a candle too old to keep is not reported as changed");
  assert.ok(!m.has(T0 - 300));
});

test("footprint in the hub: validated, broadcast to open pages, in every hello, saved at most once a minute", async () => {
  const puts = [], dels = [];
  const hub = new Hub({ storage: { put: async (o) => { puts.push(o); }, delete: async (k) => { dels.push(k); } } }, { SYMBOL: SYM });
  const c = client(); hub.clients.add(c);
  let r = hub.onFootprint(body([bar()]), NOW);
  assert.equal(r.status, 200);
  assert.deepEqual(JSON.parse(await r.text()), { ok: true, stored: 1, changed: 1, oldest: T0, newest: T0 });
  assert.equal(c.sent.at(-1).type, "fp");
  assert.equal(c.sent.at(-1).now, NOW);
  assert.equal(c.sent.at(-1).bars.length, 1);
  assert.deepEqual(Object.keys(puts[0]).sort(), ["fp:" + T0, "fpmeta"]);
  hub.onFootprint(body([bar({ c: 4301.1 })]), NOW + 15000);           // within the minute: not saved yet
  assert.equal(puts.length, 1);
  hub.onFootprint(body([]), NOW + 30000);                              // heartbeat: broadcast with no candles
  assert.deepEqual(c.sent.at(-1).bars, []);
  assert.equal(c.sent.at(-1).meta.seen, NOW + 30000);
  hub.onFootprint(body([]), NOW + 61000);
  assert.equal(puts.length, 2);
  assert.equal(puts[1]["fp:" + T0].c, 4301.1, "the change made inside the minute is saved with the next save");
  r = hub.onFootprint(body([bar({ n: 1 })]), NOW + 62000);
  assert.equal(r.status, 400);
  assert.match(JSON.parse(await r.text()).why, /tick counts/);
  assert.equal(hub.fp.get(T0).c, 4301.1, "a refused post changes nothing");
  const st = await (await hub.fetch({ url: "https://hub/fpstatus" })).json();
  assert.equal(st.stored, 1); assert.equal(st.last_received_ms, NOW + 61000); assert.equal(st.symbol, "XAUUSD");
  assert.ok(!("bars" in st), "the status carries no candles");
  globalThis.WebSocketPair = function () { const mk = () => ({ sent: [], accept() {}, send(s) { this.sent.push(JSON.parse(s)); }, addEventListener() {} }); return [mk(), mk()]; };
  const OrigResp = globalThis.Response;
  globalThis.Response = function (b, init) { return { status: (init && init.status) || 200, webSocket: init && init.webSocket }; };
  hub.up = {};
  await hub.fetch();
  globalThis.Response = OrigResp;
  const server = [...hub.clients].at(-1);
  assert.equal(server.sent[0].type, "hello");
  assert.equal(server.sent[0].fp.bars.length, 1);
  assert.equal(server.sent[0].fp.meta.sym, "XAUUSD");
  hub.clients.clear(); hub.up = null;
});

test("footprint store reloads from storage in a new hub instance", async () => {
  const kv = new Map([["fpmeta", { sym: "XAUUSD", seen: NOW }], ["fp:" + T0, bar()], ["gbars", []]]);
  let done;
  const state = { storage: { get: async (k) => kv.get(k), list: async ({ prefix }) => new Map([...kv].filter(([k]) => k.startsWith(prefix))) },
    blockConcurrencyWhile: (f) => { done = f(); } };
  const hub = new Hub(state, { SYMBOL: SYM });
  await done;
  assert.deepEqual([...hub.fp.keys()], [T0]);
  assert.equal(hub.fpMeta.sym, "XAUUSD");
});

test("footprint route: POST with the key only; GET is status only; nothing without FP_TOKEN", async () => {
  const seen = [];
  const env = { FP_TOKEN: TOKEN, HUB: { idFromName: () => "id", get: () => ({ fetch: async (rq) => { seen.push([rq.url, rq.method, await rq.text()]); return new Response("{}"); } }) } };
  const rq = (method, headers = {}, b) => new Request("https://relay.example/footprint", { method, headers, body: b });
  assert.equal((await worker.fetch(rq("POST", {}, "{}"), env)).status, 401);
  assert.equal((await worker.fetch(rq("POST", { Authorization: "Bearer nope" }, "{}"), env)).status, 401);
  assert.equal((await worker.fetch(rq("POST", { Authorization: "Bearer " + TOKEN }, "{}"), { ...env, FP_TOKEN: "" })).status, 503);
  assert.equal((await worker.fetch(rq("PUT", { Authorization: "Bearer " + TOKEN }, "{}"), env)).status, 405);
  assert.equal((await worker.fetch(rq("POST", { Authorization: "Bearer " + TOKEN }, "x".repeat(262145)), env)).status, 413);
  assert.equal(seen.length, 0, "nothing reached the hub");
  assert.equal((await worker.fetch(rq("POST", { Authorization: "Bearer " + TOKEN }, body([bar()])), env)).status, 200);
  assert.deepEqual(seen.at(-1).slice(0, 2), ["https://hub/fp", "POST"]);
  assert.equal(seen.at(-1)[2], body([bar()]));
  await worker.fetch(rq("GET"), env);
  assert.equal(seen.at(-1)[0], "https://hub/fpstatus");
  const h = await (await worker.fetch(new Request("https://relay.example/health"), { FP_TOKEN: TOKEN })).json();
  assert.equal(h.footprint, true);
  assert.ok(!JSON.stringify(h).includes(TOKEN), "the key is never echoed");
});

// ---------- the cloud footprint, 24/7 without the PC (operator 2026-12-14) ----------
const TUE = Date.UTC(2026, 11, 15, 12, 0, 0);                    // Tuesday 15 Dec 2026 12:00 UTC: gold trades
const SAT = Date.UTC(2026, 11, 19, 12, 0, 0);                    // Saturday: gold shut
const ON = { SYMBOL: SYM, ALWAYS_ON: "true", MACRO_SYMBOLS: "OANDA:EUR_USD,OANDA:USD_JPY" };

test("cloud footprint: the EA's tick rule and $0.50 levels on the feed's prices, hand-worked", () => {
  const st = { bars: new Map(), prev: null, dir: 0 }, t0 = 1_797_000_000_000;   // on the 5-minute grid
  for (const [dt, p] of [[0, 4300.1], [10e3, 4300.4], [20e3, 4300.4], [30e3, 4300.2], [40e3, 4300.6], [300e3, 4300.7]]) tapeFold(st, t0 + dt, p);
  const [b1, b2] = [...st.bars.values()].map((b) => tapeBar(b));
  // 4300.1 seeds; 4300.4 up; 4300.4 unchanged = up again; 4300.2 down; 4300.6 up
  assert.deepEqual(b1, { t: t0 / 1000, o: 4300.1, h: 4300.6, l: 4300.1, c: 4300.6, n: 5, up: 3, dn: 1, sp: null, lv: [[4300.5, 1, 0], [4300, 2, 1]] });
  assert.deepEqual(b2, { t: t0 / 1000 + 300, o: 4300.7, h: 4300.7, l: 4300.7, c: 4300.7, n: 1, up: 1, dn: 0, sp: null, lv: [[4300.5, 1, 0]] });
  // the format the EA sends (the relay's own check passes it, the spread aside: the feed carries none)
  assert.ok(fpBar({ ...b1, sp: 0 }, 0.5, t0 + 600e3).ok);
  // stored and loaded back, the candle keeps counting where it stopped
  const re = tapeLoad(JSON.parse(JSON.stringify(b2)));
  const st2 = { bars: new Map([[re.t, re]]), prev: 4300.7, dir: 1 };
  tapeFold(st2, t0 + 310e3, 4300.3);
  assert.deepEqual(tapeBar(st2.bars.get(re.t)).lv, [[4300.5, 1, 0], [4300, 0, 1]]);
});

test("always-on: wanted while gold trades and today's budget lasts; a page still streams after the budget", () => {
  assert.ok(alwaysOn(ON) && !alwaysOn({}) && !alwaysOn({ ALWAYS_ON: "1" }));
  assert.equal(tapeBudget({}), TAPE_BUDGET);
  assert.equal(tapeBudget({ TAPE_MAX_MSGS: "3" }), 3);
  assert.equal(tapeBudget({ TAPE_MAX_MSGS: "-5" }), TAPE_BUDGET);
  const hub = new Hub({}, { ...ON, TAPE_MAX_MSGS: "3" });
  assert.equal(hub.wantUp(TUE), true, "no viewer needed");
  assert.equal(hub.wantUp(SAT), false, "gold shut: the scheduler's rule");
  assert.equal(new Hub({}, { SYMBOL: SYM }).wantUp(TUE), false, "ALWAYS_ON unset: only while a page is open");
  for (let i = 0; i < 3; i++) hub.onUpstream(JSON.stringify({ type: "ping" }), TUE + i);
  assert.equal(hub.tapeDay.msgs, 3);
  assert.equal(hub.wantUp(TUE + 10), false, "budget spent: paused");
  assert.equal(hub.tapeMeta(TUE + 10).paused, true);
  hub.clients.add(client());
  assert.equal(hub.wantUp(TUE + 10), true, "an open page streams as before");
  hub.clients.clear();
  const next = Date.UTC(2026, 11, 16, 0, 0, 30);
  assert.equal(utcDay(next), "2026-12-16");
  assert.equal(hub.wantUp(next), true, "a new UTC day: the budget starts again");
  assert.equal(hub.tapeDay.msgs, 0);
});

test("always-on stream: gold only without a viewer, macro added for a page and dropped after it; ticks folded", async () => {
  const up = fakeUpstream();
  globalThis.fetch = async () => ({ status: 101, webSocket: up });
  const hub = new Hub({}, { ...ON, FINNHUB_KEY: "K" });
  hub.marketOpen = () => true;                                   // independent of the clock the test runs at
  await hub.openUpstream();
  assert.deepEqual(up.sent, [{ type: "subscribe", symbol: SYM }], "nobody watching: gold only");
  const c = client(); hub.clients.add(c); hub.syncSubs();
  assert.deepEqual(up.sent.slice(1).map((m) => m.type + ":" + m.symbol), ["subscribe:OANDA:EUR_USD", "subscribe:OANDA:USD_JPY"]);
  hub.clients.clear(); hub.syncSubs();
  assert.deepEqual(up.sent.slice(3).map((m) => m.type + ":" + m.symbol), ["unsubscribe:OANDA:EUR_USD", "unsubscribe:OANDA:USD_JPY"]);
  const t = 1_797_000_000_000;
  hub.onUpstream(JSON.stringify({ type: "trade", data: [{ s: SYM, p: 4300.1, t }, { s: SYM, p: 4300.6, t: t + 1000 }, { s: "OANDA:EUR_USD", p: 1.1, t }] }), t + 2000);
  const b = tapeBar(hub.tape.bars.get(t / 1000));
  assert.deepEqual([b.n, b.up, b.dn], [2, 1, 0], "the gold ticks only");
  assert.equal(hub.tapeMeta(t + 2000).seen, t + 2000);
  hub.closeUpstream();
});

test("minute check: opens the stream when wanted, closes it when the market shuts, and re-arms its alarm", async () => {
  const up = fakeUpstream(); let alarm = null;
  globalThis.fetch = async () => { await sleep(20); return { status: 101, webSocket: up }; };   // a slow upstream
  const hub = new Hub({ storage: { put: async () => {}, delete: async () => {}, getAlarm: async () => alarm, setAlarm: async (t) => { alarm = t; } } }, { ...ON, FINNHUB_KEY: "K" });
  let open = true; hub.marketOpen = () => open;
  await hub.reconcile();
  assert.ok(hub.up, "opened without a viewer, before the minute check returns");
  open = false; await hub.reconcile();
  assert.equal(hub.up, null); assert.ok(up.closed, "closed while gold is shut");
  await hub.armAlarm(1000);
  assert.equal(alarm, 1000 + 60000);
  await hub.armAlarm(5000);
  assert.equal(alarm, 61000, "an alarm already set is kept");
  await hub.alarm();
  assert.ok(alarm > Date.now(), "the alarm re-arms itself");
  alarm = null; hub.reconcile = async () => { throw new Error("boom"); };
  await assert.rejects(hub.alarm());
  assert.ok(alarm > Date.now(), "re-armed even when the check fails");
  const off = new Hub({ storage: { setAlarm: async (t) => { alarm = -1; } } }, { SYMBOL: SYM });
  await off.armAlarm(); assert.notEqual(alarm, -1, "no alarm without ALWAYS_ON");
});

test("the 5-minute cron wakes the hub only with ALWAYS_ON; every new page gets the cloud footprint in its hello", async () => {
  const calls = [];
  const env = { ...ON, HUB: { idFromName: () => "id", get: () => ({ fetch: async (rq) => { calls.push(rq.url); return new Response("{}"); } }) } };
  const waits = []; const ctx = { waitUntil: (p) => waits.push(p) };
  await worker.scheduled({}, env, ctx); await Promise.all(waits);
  assert.deepEqual(calls, ["https://hub/wake"]);
  await worker.scheduled({}, { ...env, ALWAYS_ON: "false" }, ctx);
  assert.equal(calls.length, 1);
  const h = await (await worker.fetch(new Request("https://relay.example/health"), ON)).json();
  assert.equal(h.always_on, true); assert.equal(h.tape_budget, TAPE_BUDGET);
  const hub = new Hub({}, ON);
  const t = 1_797_000_000_000;
  tapeFold(hub.tape, t, 4300.1); tapeFold(hub.tape, t + 1000, 4300.6);
  globalThis.WebSocketPair = function () { const mk = () => ({ sent: [], accept() {}, send(s) { this.sent.push(JSON.parse(s)); }, addEventListener() {} }); return [mk(), mk()]; };
  const OrigResp = globalThis.Response;
  globalThis.Response = function (b, init) { return { status: (init && init.status) || 200, webSocket: init && init.webSocket }; };
  hub.up = { send() {} };
  await hub.fetch();
  globalThis.Response = OrigResp;
  const hello = [...hub.clients][0].sent[0];
  assert.equal(hello.fpc.meta.src, "cloud");
  assert.deepEqual(hello.fpc.bars.map((b) => [b.t, b.n, b.up]), [[t / 1000, 2, 1]]);
  hub.tapeChanged.add(t / 1000); hub.tapeFlush(t + 5000);
  const msg = [...hub.clients][0].sent.at(-1);
  assert.equal(msg.type, "fpc"); assert.equal(msg.bars.length, 1);
  hub.clients.clear(); hub.up = null;
});

test("cloud footprint: open pages get its changes once a second, one timer at a time (operator 2026-12-18)", () => {
  assert.equal(TAPE_SEND_MS, 1000);
  const hub = new Hub({}, ON);
  const delays = [], orig = globalThis.setTimeout;
  globalThis.setTimeout = (fn, ms) => { delays.push(ms); return 1; };
  try {
    hub.tapeSent = 1_000_000; hub.tapeSoon(1_000_200);
    assert.deepEqual(delays, [800], "200 ms after a send: the rest of the second");
    hub.tapeSoon(1_000_300);
    assert.equal(delays.length, 1, "a pending send is not doubled");
    hub.tapeTimer = null; hub.tapeSoon(1_005_000);
    assert.equal(delays.at(-1), 0, "more than a second since the last send: at once");
  } finally { globalThis.setTimeout = orig; hub.tapeTimer = null; }
});

test("GET /tape: read only, no key, no viewer; minute bars and 5-minute candles without levels", async () => {
  // the Worker route: GET only, straight to the hub's /tape, never the stream
  const seen = [];
  const env = { FINNHUB_KEY: "SECRETKEY", HUB: { idFromName: () => "id", get: () => ({ fetch: async (rq) => { seen.push([rq.url, rq.method]); return new Response("{}"); } }) } };
  assert.equal((await worker.fetch(new Request("https://relay.example/tape", { method: "POST", body: "{}" }), env)).status, 405);
  assert.equal(seen.length, 0, "a POST reaches nothing");
  await worker.fetch(new Request("https://relay.example/tape"), env);
  assert.deepEqual(seen.at(-1), ["https://hub/tape", "GET"]);
  // the hub's answer: the stream's state, the minute bars and the candles; nothing added, nothing written
  const puts = [];
  const hub = new Hub({ storage: { put: async (k, v) => { puts.push(k); } } }, { SYMBOL: SYM, FINNHUB_KEY: "SECRETKEY", ALWAYS_ON: "true" });
  const t0 = Date.UTC(2026, 11, 15, 10, 0, 0);           // a Tuesday, gold trading
  foldMinute(hub.gbars, t0 + 1000, 4300.0); foldMinute(hub.gbars, t0 + 61000, 4300.6);
  tapeFold(hub.tape, t0 + 1000, 4300.0); tapeFold(hub.tape, t0 + 2000, 4300.5); tapeFold(hub.tape, t0 + 3000, 4300.2);
  const n0 = puts.length, c0 = hub.clients.size;
  const r = await hub.fetch({ url: "https://hub/tape" });
  const j = await r.json();
  assert.equal(r.status, 200); assert.equal(j.ok, true); assert.equal(j.symbol, SYM);
  assert.deepEqual(j.minutes, hub.gbars, "the per-minute bars as the page receives them");
  assert.equal(j.candles.length, 1);
  assert.deepEqual(Object.keys(j.candles[0]).sort(), ["c", "dn", "h", "l", "n", "o", "t", "up"], "no price levels");
  assert.equal(j.candles[0].n, 3); assert.equal(j.candles[0].h, 4300.5); assert.equal(j.candles[0].l, 4300.0);
  assert.ok("market_open" in j.meta && "msgs_today" in j.meta && "paused" in j.meta);
  assert.equal(hub.clients.size, c0, "no viewer added"); assert.equal(puts.length, n0, "nothing written");
  assert.ok(!JSON.stringify(j).includes("SECRETKEY"), "the key is never echoed");
});
