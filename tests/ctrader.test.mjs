// node --test tests/ctrader.test.mjs  (run by tests/test_relay.py)
// The relay's cTrader demo feed (operator 2026-12-18; relay/ctrader.js): WebSocket framing over a raw socket, the
// official Open API message sequence against a fake cTrader server, token renewal, set-up errors, and the hub's third
// footprint. No network: the server below speaks the real frame format and the official JSON payload types.
import test from "node:test";
import assert from "node:assert/strict";
import { CtFeed, ctConfigured, pickDemo, pickGold, spotQuote, msg, wsFrame, WsDecoder, wsAccept, wsCheck, wsRequest, concat,
  PT, CT_HOST, CT_PORT, CT_SILENT_MS, CT_PAUSE_MS } from "../relay/ctrader.js";
import { Hub, ctBar, ctLoad } from "../relay/worker.js";

const enc = new TextEncoder(), dec = new TextDecoder();
const tick = () => new Promise((r) => setTimeout(r, 2));
async function settle(n = 25) { for (let i = 0; i < n; i++) await tick(); }
const ENV = { CTRADER_CLIENT_ID: "cid-123", CTRADER_CLIENT_SECRET: "csecret-456", CTRADER_ACCESS_TOKEN: "ACCESS-789", CTRADER_REFRESH_TOKEN: "REFRESH-abc" };
const SECRETS = Object.values(ENV);

// an unmasked server text frame (optionally cut into a first part + a continuation)
function serverFrame(text, fragment = false) {
  const d = enc.encode(text);
  const one = (op, fin, data) => {
    const n = data.length, head = n < 126 ? 2 : n < 65536 ? 4 : 10, out = new Uint8Array(head + n);
    out[0] = (fin ? 0x80 : 0) | op;
    if (n < 126) out[1] = n; else if (n < 65536) { out[1] = 126; out[2] = n >> 8; out[3] = n & 255; }
    else { out[1] = 127; let v = n; for (let i = 9; i >= 2; i--) { out[i] = v % 256; v = Math.floor(v / 256); } }
    out.set(data, head); return out;
  };
  if (!fragment) return one(1, true, d);
  const k = Math.floor(d.length / 2);
  return concat(one(1, false, d.slice(0, k)), one(0, true, d.slice(k)));
}

// a fake cTrader demo server behind connect(): answers the handshake and each request by its payload type
function fakeServer(opts = {}) {
  const S = { connects: [], reqs: [], answer: opts.answer || {}, closed: false, queue: [], waiters: [], dec: new WsDecoder() };
  const feed = (bytes) => { const w = S.waiters.shift(); if (w) w({ value: bytes, done: false }); else S.queue.push(bytes); };
  S.push = (obj, fragment = false) => feed(serverFrame(JSON.stringify(obj), fragment));
  S.pushRaw = feed;
  S.end = () => { S.closed = true; for (const w of S.waiters.splice(0)) w({ value: undefined, done: true }); };
  const defaults = {
    [PT.APP_AUTH_REQ]: () => ({ payloadType: PT.APP_AUTH_RES, payload: {} }),
    [PT.ACCOUNTS_REQ]: (p) => ({ payloadType: PT.ACCOUNTS_RES, payload: { accessToken: p.accessToken, permissionScope: "SCOPE_VIEW",
      ctidTraderAccount: [{ ctidTraderAccountId: 900001, isLive: true, traderLogin: 1 }, { ctidTraderAccountId: 44556677, isLive: false, traderLogin: 2, brokerTitleShort: "DemoBroker" }] } }),
    [PT.ACC_AUTH_REQ]: (p) => ({ payloadType: PT.ACC_AUTH_RES, payload: { ctidTraderAccountId: p.ctidTraderAccountId } }),
    [PT.SYMBOLS_REQ]: (p) => ({ payloadType: PT.SYMBOLS_RES, payload: { ctidTraderAccountId: p.ctidTraderAccountId,
      symbol: [{ symbolId: 1, symbolName: "EURUSD", enabled: true }, { symbolId: 41, symbolName: "XAUUSD", enabled: true }, { symbolId: 42, symbolName: "XAGUSD", enabled: true }] } }),
    [PT.SUB_SPOTS_REQ]: () => ({ payloadType: PT.SUB_SPOTS_RES, payload: {} }),
    [PT.REFRESH_REQ]: () => ({ payloadType: PT.REFRESH_RES, payload: { accessToken: "ACCESS-NEW", refreshToken: "REFRESH-NEW", tokenType: "bearer", expiresIn: 2628000 } }),
  };
  S.connect = (addr, o) => {
    S.connects.push([addr, o]); S.closed = false; S.queue = []; S.waiters = []; S.dec = new WsDecoder(); let first = true;
    return {
      opened: Promise.resolve(),
      writable: { getWriter: () => ({ write: async (b) => {
        if (first) {                                    // the upgrade request
          first = false; S.handshake = dec.decode(b);
          const key = /Sec-WebSocket-Key: (\S+)/.exec(S.handshake)[1], acc = opts.badAccept ? "x" : await wsAccept(key);
          const resp = enc.encode(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${acc}\r\n\r\n`);
          setTimeout(() => feed(resp), 0);
          return;
        }
        for (const f of S.dec.push(b)) {
          if (f.op !== 1) { (S.ctrl = S.ctrl || []).push(f.op); continue; }
          const m = JSON.parse(dec.decode(f.data)); S.reqs.push(m);
          const fn = S.answer[m.payloadType] !== undefined ? S.answer[m.payloadType] : defaults[m.payloadType];
          const out = typeof fn === "function" ? fn(m.payload || {}, m) : fn;
          if (out) setTimeout(() => S.push({ ...out, clientMsgId: m.clientMsgId }), 0);
        }
      } }) },
      readable: { getReader: () => ({ read: () => S.queue.length ? Promise.resolve({ value: S.queue.shift(), done: false })
        : S.closed ? Promise.resolve({ value: undefined, done: true }) : new Promise((r) => S.waiters.push(r)) }) },
      close() { S.end(); },
    };
  };
  return S;
}
function memStore() { const m = new Map(); return { m, get: async (k) => m.get(k), put: async (k, v) => { m.set(k, structuredClone(v)); } }; }
const noTimers = { setInterval: () => 1, clearInterval: () => {} };

test("pure helpers: the demo account, the gold symbol, a spot event, the message shape, the four keys", () => {
  assert.equal(pickDemo([{ ctidTraderAccountId: 1, isLive: true }, { ctidTraderAccountId: 2, isLive: false }]).ctidTraderAccountId, 2);
  assert.equal(pickDemo([{ ctidTraderAccountId: 1, isLive: true }]), null, "a live account is never used");
  assert.equal(pickDemo([{ ctidTraderAccountId: 3 }]).ctidTraderAccountId, 3, "isLive absent = demo");
  const sy = (id, name, enabled = true) => ({ symbolId: id, symbolName: name, enabled });
  assert.equal(pickGold([sy(1, "GOLD"), sy(2, "XAUUSD.r"), sy(3, "XAUUSD")]).symbolId, 3);
  assert.equal(pickGold([sy(1, "GOLD"), sy(2, "XAUUSD.r")]).symbolId, 2);
  assert.equal(pickGold([sy(1, "GOLD"), sy(2, "XAGUSD")]).symbolId, 1);
  assert.equal(pickGold([sy(1, "XAUUSD", false), sy(2, "XAU/USD")]).symbolId, 2, "a disabled symbol is skipped; XAU/USD reads as XAUUSD");
  assert.equal(pickGold([sy(1, "EURUSD")]), null);
  const q1 = spotQuote(null, { bid: 432112000, ask: 432145000, timestamp: 1797600000123 }, 5);
  assert.deepEqual(q1, { bid: 4321.12, ask: 4321.45, t: 1797600000123 });
  assert.deepEqual(spotQuote(q1, { ask: 432150000 }, 99), { bid: 4321.12, ask: 4321.5, t: 99 }, "an omitted side is unchanged; no timestamp = now");
  assert.deepEqual(JSON.parse(msg(2100, { a: 1 }, 7)), { clientMsgId: "7", payloadType: 2100, payload: { a: 1 } });
  assert.equal(ctConfigured(ENV), true);
  assert.equal(ctConfigured({ ...ENV, CTRADER_REFRESH_TOKEN: " " }), false);
});

test("WebSocket framing: RFC 6455 accept, masked client frames, fragments, every chunk boundary, 16- and 64-bit lengths", async () => {
  assert.equal(await wsAccept("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=", "the RFC's own example");
  assert.equal(wsCheck("HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: abc", "abc"), null);
  assert.match(wsCheck("HTTP/1.1 403 Forbidden", "abc"), /refused/);
  assert.match(wsCheck("HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: zzz", "abc"), /does not match/);
  assert.equal(wsRequest(CT_HOST, CT_PORT, "K").split("\r\n")[1], "Host: demo.ctraderapi.com:5036");
  for (const n of [5, 300, 70000]) {
    const data = enc.encode("x".repeat(n)), f = wsFrame(1, data, new Uint8Array([1, 2, 3, 4]));
    assert.equal(f[1] & 0x80, 0x80, "a client frame is masked");
    const got = new WsDecoder().push(f);
    assert.equal(got.length, 1); assert.equal(got[0].op, 1); assert.equal(dec.decode(got[0].data), "x".repeat(n));
  }
  const two = concat(serverFrame('{"a":1}'), serverFrame('{"b":2}', true));
  for (let cut = 0; cut <= two.length; cut++) {
    const d = new WsDecoder(), out = [...d.push(two.slice(0, cut)), ...d.push(two.slice(cut))];
    assert.deepEqual(out.map((x) => dec.decode(x.data)), ['{"a":1}', '{"b":2}'], "cut at " + cut);
  }
});

test("the official message sequence to the demo account's gold symbol, then quotes; no key ever shown", async () => {
  const S = fakeServer(), quotes = [];
  const feed = new CtFeed({ env: ENV, storage: memStore(), connect: S.connect, timers: noTimers, onQuote: (q) => quotes.push({ ...q }) });
  await feed.start(); await settle();
  assert.deepEqual(S.connects[0], [{ hostname: "demo.ctraderapi.com", port: 5036 }, { secureTransport: "on", allowHalfOpen: false }]);
  assert.match(S.handshake, /^GET \/ HTTP\/1\.1\r\n/);
  assert.deepEqual(S.reqs.map((r) => r.payloadType), [2100, 2149, 2102, 2114, 2127]);
  assert.deepEqual(S.reqs[0].payload, { clientId: "cid-123", clientSecret: "csecret-456" });
  assert.deepEqual(S.reqs[1].payload, { accessToken: "ACCESS-789" });
  assert.deepEqual(S.reqs[2].payload, { ctidTraderAccountId: 44556677, accessToken: "ACCESS-789" }, "the DEMO account, never the live one");
  assert.deepEqual(S.reqs[4].payload, { ctidTraderAccountId: 44556677, symbolId: [41], subscribeToSpotTimestamp: true });
  assert.ok(!S.reqs.some((r) => /order|position|deal/i.test(JSON.stringify(r))), "read-only: no order message is ever sent");
  S.push({ payloadType: 2131, payload: { ctidTraderAccountId: 44556677, symbolId: 42, bid: 3000000, ask: 3001000 } });   // silver: ignored
  S.push({ payloadType: 2131, payload: { ctidTraderAccountId: 44556677, symbolId: 41, bid: 432112000, ask: 432145000, timestamp: 1797600000123 } });
  S.push({ payloadType: 2131, payload: { ctidTraderAccountId: 44556677, symbolId: 41, ask: 432150000, timestamp: 1797600000456 } }, true);
  await settle();
  assert.deepEqual(quotes, [{ bid: 4321.12, ask: 4321.45, t: 1797600000123 }, { bid: 4321.12, ask: 4321.5, t: 1797600000456 }]);
  const m = feed.meta();
  assert.equal(m.status, "live"); assert.equal(m.symbol, "XAUUSD"); assert.equal(m.broker, "DemoBroker"); assert.equal(m.ask, 4321.5); assert.equal(m.spots, 2);
  for (const s of SECRETS) assert.ok(!JSON.stringify(m).includes(s), "meta never carries a key");
  feed.stop(); await settle(3);
});

test("an expired token is renewed with the refresh token, the new pair kept; a new pair in the secrets takes over", async () => {
  let n = 0;
  const S = fakeServer({ answer: { [PT.ACC_AUTH_REQ]: (p) => (n++ === 0 ? { payloadType: 2142, payload: { errorCode: "CH_ACCESS_TOKEN_INVALID", description: "expired" } }
    : { payloadType: PT.ACC_AUTH_RES, payload: { ctidTraderAccountId: p.ctidTraderAccountId } }) } });
  const store = memStore();
  const feed = new CtFeed({ env: ENV, storage: store, connect: S.connect, timers: noTimers });
  await feed.start(); await settle();
  assert.deepEqual(S.reqs.map((r) => r.payloadType), [2100, 2149, 2102, 2173, 2102, 2114, 2127]);
  assert.deepEqual(S.reqs[3].payload, { refreshToken: "REFRESH-abc" });
  assert.equal(S.reqs[4].payload.accessToken, "ACCESS-NEW");
  const kept = store.m.get("ct_tok");
  assert.equal(kept.access, "ACCESS-NEW"); assert.equal(kept.refresh, "REFRESH-NEW"); assert.ok(kept.exp > Date.now() + 29 * 86400000);
  assert.ok(!JSON.stringify(kept).includes("REFRESH-abc"), "the seed is a hash, not the old token");
  feed.stop(); await settle(3);
  // the next start uses the kept pair; a pair the operator saves anew as secrets takes over from it
  const S2 = fakeServer();
  const f2 = new CtFeed({ env: ENV, storage: store, connect: S2.connect, timers: noTimers });
  await f2.start(); await settle();
  assert.equal(S2.reqs[1].payload.accessToken, "ACCESS-NEW"); f2.stop(); await settle(3);
  const S3 = fakeServer();
  const f3 = new CtFeed({ env: { ...ENV, CTRADER_ACCESS_TOKEN: "ACCESS-OPERATOR", CTRADER_REFRESH_TOKEN: "REFRESH-OPERATOR" }, storage: store, connect: S3.connect, timers: noTimers });
  await f3.start(); await settle();
  assert.equal(S3.reqs[1].payload.accessToken, "ACCESS-OPERATOR"); f3.stop(); await settle(3);
});

test("set-up errors pause the feed for 30 minutes instead of retrying every minute", async () => {
  for (const [name, answer] of [
    ["no demo account", { [PT.ACCOUNTS_REQ]: { payloadType: PT.ACCOUNTS_RES, payload: { ctidTraderAccount: [{ ctidTraderAccountId: 1, isLive: true }] } } }],
    ["no gold symbol", { [PT.SYMBOLS_REQ]: { payloadType: PT.SYMBOLS_RES, payload: { symbol: [{ symbolId: 1, symbolName: "EURUSD" }] } } }],
    ["wrong keys or app not active", { [PT.APP_AUTH_REQ]: { payloadType: 2142, payload: { errorCode: "CH_CLIENT_AUTH_FAILURE" } } }],
    ["renewal refused", { [PT.ACC_AUTH_REQ]: { payloadType: 2142, payload: { errorCode: "OA_AUTH_TOKEN_EXPIRED" } }, [PT.REFRESH_REQ]: { payloadType: 2142, payload: { errorCode: "INVALID_REQUEST" } } }],
  ]) {
    const S = fakeServer({ answer }), t0 = Date.now();
    const feed = new CtFeed({ env: ENV, storage: memStore(), connect: S.connect, timers: noTimers });
    await feed.start(); await settle();
    assert.equal(feed.status, "paused", name);
    assert.ok(feed.pausedUntil >= t0 + CT_PAUSE_MS - 50, name);
    assert.ok(feed.error && !SECRETS.some((s) => feed.error.includes(s)), name + ": the reason, never a key");
    await feed.start(); await settle(3);
    assert.equal(S.connects.length, 1, name + ": no new connection while paused");
  }
  // a refused upgrade or a wrong accept is an ordinary error (retried by the next minute's check)
  const B = fakeServer({ badAccept: true }), fb = new CtFeed({ env: ENV, storage: memStore(), connect: B.connect, timers: noTimers });
  await fb.start(); await settle();
  assert.equal(fb.status, "error"); assert.match(fb.error, /does not match/); assert.equal(fb.closed, true);
  // without the four secrets nothing connects
  const N = fakeServer(), fn = new CtFeed({ env: { ...ENV, CTRADER_CLIENT_SECRET: "" }, connect: N.connect, timers: noTimers });
  await fn.start(); assert.equal(N.connects.length, 0); assert.equal(fn.status, "not configured");
});

test("heartbeat every 10 s; silence for 45 s ends the connection", async () => {
  let beat = null; const timers = { setInterval: (f) => { beat = f; return 1; }, clearInterval: () => {} };
  let now = 1_000_000; const S = fakeServer();
  const feed = new CtFeed({ env: ENV, storage: memStore(), connect: S.connect, timers, now: () => now });
  await feed.start(); await settle();
  assert.equal(typeof beat, "function");
  const before = S.reqs.length; beat(); await settle(3);
  assert.equal(S.reqs.length, before + 1); assert.equal(S.reqs.at(-1).payloadType, 51);
  now += CT_SILENT_MS + 1; beat(); await settle(3);
  assert.equal(feed.status, "error"); assert.match(feed.error, /no message from cTrader/); assert.equal(feed.closed, true);
});

test("the hub: starts with the four secrets while gold trades, a third footprint with the spread, pushed as fpt, in /tape", async () => {
  const env = { ...ENV, ALWAYS_ON: "true", SYMBOL: "OANDA:XAU_USD" };
  const S = fakeServer();
  const hub = new Hub({}, env); hub.ctConnect = S.connect;
  const open = Date.UTC(2026, 11, 15, 10, 0, 0);                  // a Tuesday, gold trading
  await hub.ctReconcile(open); await settle();
  assert.ok(hub.ct && hub.ct.status === "subscribed");
  const sent = []; hub.clients.add({ send: (s) => sent.push(JSON.parse(s)) });
  const t = open + 1000;
  hub.ctIn({ bid: 4321.0, ask: 4321.4, t }, t); hub.ctIn({ bid: 4321.5, ask: 4321.7, t: t + 500 }, t + 500);
  const b = ctBar(hub.ctTape.bars.get(Math.floor(t / 300000) * 300));
  assert.equal(b.n, 2); assert.equal(b.up, 1); assert.equal(b.c, 4321.6); assert.equal(b.sp, 0.3, "the average of 0.4 and 0.2");
  hub.ctFlush(t + 1000);
  const m = sent.at(-1);
  assert.equal(m.type, "fpt"); assert.equal(m.bars.length, 1); assert.equal(m.meta.src, "ctrader"); assert.equal(m.meta.configured, true);
  const snap = hub.tapeSnapshot(t + 1000);
  assert.deepEqual(snap.ct.minutes.map((x) => x.slice(0, 1)), [[Math.floor(t / 60000) * 60000]]);
  assert.equal(snap.ct.minutes[0][4], 4321.6);
  for (const s of SECRETS) assert.ok(!JSON.stringify([m, snap, hub.ctState(t)]).includes(s));
  assert.equal(ctLoad(ctBar(hub.ctTape.bars.get(Math.floor(t / 300000) * 300))).sps / 2, 0.3, "a stored candle keeps its spread");
  // gold shut: the feed stops; without the secrets it never starts and the hello carries no cTrader footprint
  await hub.ctReconcile(Date.UTC(2026, 11, 19, 12, 0, 0)); await settle(3);
  assert.equal(hub.ct.closed, true); assert.equal(hub.ct.status, "market shut");
  hub.clients.clear();
  const bare = new Hub({}, { ALWAYS_ON: "true" }); let used = false; bare.ctConnect = () => { used = true; };
  await bare.ctReconcile(open);
  assert.equal(used, false); assert.equal(bare.ctState(open), null);
});
