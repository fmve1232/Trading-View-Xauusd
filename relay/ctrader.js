// cTrader Open API price feed for the relay (operator 2026-12-18: "I want tick data to be updated on every second. I have
// opened a demo account on CTrader"). DISPLAY ONLY: nothing here reaches the engine, the alerts or the forward test.
//
// The relay (a Cloudflare Durable Object) keeps one connection to cTrader's DEMO price server and subscribes to its gold
// symbol (XAUUSD, or GOLD at some brokers): every bid / ask change of the operator's own cTrader demo account, 24/7, no
// PC. cTrader's JSON interface runs on port 5036 only (help.ctrader.com/open-api/proxies-endpoints); a Worker's fetch()
// is not documented to reach a custom port, so the connection is a TLS socket (cloudflare:sockets connect()) carrying a
// standard WebSocket (RFC 6455) that this module frames itself.
//
// Messages, payload types and fields are the official ones (github.com/spotware/openapi-proto-messages, commit a9676f2):
// application auth (2100) -> the token's accounts (2149) -> the DEMO account's auth (2102) -> its symbol list (2114) ->
// spot subscription (2127) -> spot events (2131: bid / ask in 1/100000 of a price, timestamp). A heartbeat (51) every
// 10 s keeps it open. Read-only: the scope can be "Account info"; no order message exists in this module.
//
// Keys: CTRADER_CLIENT_ID, CTRADER_CLIENT_SECRET, CTRADER_ACCESS_TOKEN, CTRADER_REFRESH_TOKEN are Worker secrets, put
// there by the stream-relay workflow from the repository's secrets; they never reach a browser, a log or the repository.
// When cTrader says the access token expired or is invalid, the relay renews it with the refresh token (2173) and keeps
// the new pair in the Durable Object's storage, because cTrader replaces the refresh token on every use. A new pair
// saved by the operator as secrets takes over from the stored one (they are told apart by a hash, never by the value).

export const CT_HOST = "demo.ctraderapi.com";
export const CT_PORT = 5036;
export const CT_PRICE = 100000;                 // spot prices are integers in 1/100000 of a price
export const CT_HEARTBEAT_MS = 10000;
export const CT_SILENT_MS = 45000;              // no message for this long: the connection is taken as lost
export const CT_PAUSE_MS = 30 * 60000;          // after a set-up error (wrong keys, no demo account, no gold): wait this long
export const CT_MAX_FRAME = 8 * 1024 * 1024;
export const PT = {
  ERROR: 50, HEARTBEAT: 51,
  APP_AUTH_REQ: 2100, APP_AUTH_RES: 2101, ACC_AUTH_REQ: 2102, ACC_AUTH_RES: 2103,
  SYMBOLS_REQ: 2114, SYMBOLS_RES: 2115, SUB_SPOTS_REQ: 2127, SUB_SPOTS_RES: 2128, SPOT: 2131,
  OA_ERROR: 2142, TOKEN_INVALIDATED: 2147, CLIENT_DISCONNECT: 2148, ACCOUNTS_REQ: 2149, ACCOUNTS_RES: 2150,
  ACCOUNT_DISCONNECT: 2164, REFRESH_REQ: 2173, REFRESH_RES: 2174,
};
const KEYS = ["CTRADER_CLIENT_ID", "CTRADER_CLIENT_SECRET", "CTRADER_ACCESS_TOKEN", "CTRADER_REFRESH_TOKEN"];
export const ctConfigured = (env) => KEYS.every((k) => String((env && env[k]) || "").trim().length > 0);
const TOKEN_ERRORS = new Set(["OA_AUTH_TOKEN_EXPIRED", "CH_ACCESS_TOKEN_INVALID"]);
// set-up errors the operator has to fix: retrying every minute would only repeat them
const SETUP_ERRORS = new Set(["CH_CLIENT_AUTH_FAILURE", "CH_CTID_TRADER_ACCOUNT_NOT_FOUND", "RET_ACCOUNT_DISABLED", "CHANNEL_IS_BLOCKED", "RET_NO_SUCH_LOGIN"]);

// ---------------------------------------------------------------- pure helpers
// the operator's DEMO account among the token's accounts (a live account is never used here)
export function pickDemo(accounts) {
  const a = (Array.isArray(accounts) ? accounts : []).filter((x) => x && x.ctidTraderAccountId != null && x.isLive !== true);
  return a.length ? a[0] : null;
}
// the gold symbol: XAUUSD exactly, else a name that starts with it (XAUUSD.r, XAUUSDm), else GOLD; enabled ones only
export function pickGold(symbols) {
  const s = (Array.isArray(symbols) ? symbols : []).filter((x) => x && x.symbolId != null && x.enabled !== false && x.symbolName);
  const key = (x) => String(x.symbolName).toUpperCase().replace(/[^A-Z]/g, "");
  return s.find((x) => key(x) === "XAUUSD") || s.find((x) => key(x).startsWith("XAUUSD")) || s.find((x) => key(x) === "GOLD") || null;
}
// one spot event onto the last known quote: a side the event leaves out has not changed
export function spotQuote(prev, ev, now) {
  const bid = ev.bid != null ? Number(ev.bid) / CT_PRICE : prev ? prev.bid : null;
  const ask = ev.ask != null ? Number(ev.ask) / CT_PRICE : prev ? prev.ask : null;
  const ts = Number(ev.timestamp);
  return { bid, ask, t: Number.isFinite(ts) && ts > 0 ? ts : now };
}
export const msg = (payloadType, payload, id) => JSON.stringify(id ? { clientMsgId: String(id), payloadType, payload } : { payloadType, payload });

// ---------------------------------------------------------------- WebSocket over a raw socket (RFC 6455, client side)
const enc = new TextEncoder(), dec = new TextDecoder();
export const WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
export function concat(...parts) {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let o = 0; for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}
export function wsRequest(host, port, key, path = "/") {
  return `GET ${path} HTTP/1.1\r\nHost: ${host}:${port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`;
}
export async function wsAccept(key) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-1", enc.encode(key + WS_GUID)));
  return btoa(String.fromCharCode(...h));
}
// the server's answer to the upgrade: null when it accepted, else why not
export function wsCheck(head, accept) {
  const lines = head.split("\r\n"), st = lines[0] || "";
  if (!/^HTTP\/1\.1 101\b/.test(st)) return "upgrade refused: " + st.slice(0, 60);
  const h = Object.fromEntries(lines.slice(1).map((l) => { const i = l.indexOf(":"); return [l.slice(0, i).trim().toLowerCase(), l.slice(i + 1).trim()]; }));
  if (h["sec-websocket-accept"] !== accept) return "upgrade answer does not match the key";
  return null;
}
// a client frame: always masked
export function wsFrame(op, data, mask) {
  const n = data.length, head = n < 126 ? 2 : n < 65536 ? 4 : 10, out = new Uint8Array(head + 4 + n);
  out[0] = 0x80 | op;
  if (n < 126) out[1] = 0x80 | n;
  else if (n < 65536) { out[1] = 0x80 | 126; out[2] = n >> 8; out[3] = n & 255; }
  else { out[1] = 0x80 | 127; let v = n; for (let i = 9; i >= 2; i--) { out[i] = v % 256; v = Math.floor(v / 256); } }
  out.set(mask, head);
  for (let i = 0; i < n; i++) out[head + 4 + i] = data[i] ^ mask[i & 3];
  return out;
}
// the server's frames out of a byte stream that arrives in arbitrary pieces; fragmented messages are joined
export class WsDecoder {
  constructor() { this.buf = new Uint8Array(0); this.frag = null; }
  push(chunk) {
    this.buf = concat(this.buf, chunk);
    const out = [];
    for (;;) {
      const b = this.buf;
      if (b.length < 2) break;
      const fin = (b[0] & 0x80) !== 0, op = b[0] & 0x0f, masked = (b[1] & 0x80) !== 0;
      let len = b[1] & 0x7f, off = 2;
      if (len === 126) { if (b.length < 4) break; len = b[2] * 256 + b[3]; off = 4; }
      else if (len === 127) { if (b.length < 10) break; len = 0; for (let i = 2; i < 10; i++) len = len * 256 + b[i]; off = 10; }
      if (len > CT_MAX_FRAME) throw new Error("frame too large");
      let mk = null;
      if (masked) { if (b.length < off + 4) break; mk = b.slice(off, off + 4); off += 4; }
      if (b.length < off + len) break;
      const data = b.slice(off, off + len);
      if (mk) for (let i = 0; i < data.length; i++) data[i] ^= mk[i & 3];
      this.buf = b.slice(off + len);
      if (op === 0) {                                   // a continuation
        if (!this.frag) continue;
        this.frag.parts.push(data);
        if (fin) { out.push({ op: this.frag.op, data: concat(...this.frag.parts) }); this.frag = null; }
      } else if (op < 8 && !fin) this.frag = { op, parts: [data] };
      else out.push({ op, data });
    }
    return out;
  }
}
async function sha256hex(s) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(s)));
  return [...h].map((x) => x.toString(16).padStart(2, "0")).join("").slice(0, 16);
}
const rnd = (n) => crypto.getRandomValues(new Uint8Array(n));

// ---------------------------------------------------------------- the feed
// deps: env (the four secrets), storage (Durable Object storage: get / put), connect (cloudflare:sockets connect),
// onQuote({bid, ask, t}) for every spot event, onChange() when the state changes, now(), timers {setInterval, clearInterval}
export class CtFeed {
  constructor(deps) {
    this.d = deps; this.env = deps.env || {}; this.now = deps.now || (() => Date.now());
    this.timers = deps.timers || globalThis;
    this.status = "idle"; this.sock = null; this.writer = null; this.hb = null; this.n = 0;
    this.account = null; this.broker = ""; this.symbol = null; this.quote = null;
    this.lastMsg = null; this.lastSpot = null; this.pausedUntil = 0; this.tok = null; this.refreshing = false; this.closed = true;
    this.error = null; this.spots = 0;
  }
  meta(now = this.now()) {
    return { src: "ctrader", status: this.status, broker: this.broker, symbol: this.symbol ? this.symbol.name : null,
      seen: this.lastSpot, last_msg_ms: this.lastMsg, open: this.status === "live", bid: this.quote ? this.quote.bid : null,
      ask: this.quote ? this.quote.ask : null, spots: this.spots, error: this.error, paused_until: this.pausedUntil > now ? this.pausedUntil : null };
  }
  set(status, error = null) { this.status = status; if (error !== null) this.error = error; if (this.d.onChange) this.d.onChange(); }
  // the token pair: the stored one (renewed by the relay) unless the operator has saved a new pair as secrets since
  async tokens() {
    const seed = await sha256hex(String(this.env.CTRADER_REFRESH_TOKEN || ""));
    const st = this.d.storage ? await this.d.storage.get("ct_tok") : null;
    if (st && st.access && st.refresh && st.seed === seed) return st;
    return { access: String(this.env.CTRADER_ACCESS_TOKEN || "").trim(), refresh: String(this.env.CTRADER_REFRESH_TOKEN || "").trim(), exp: null, seed };
  }
  async start() {
    if (!this.closed) return;
    const now = this.now();
    if (now < this.pausedUntil) return;
    if (!ctConfigured(this.env)) { this.set("not configured", "the four CTRADER_* secrets are not all set"); return; }
    this.closed = false; this.n = 0; this.refreshing = false; this.account = null; this.symbol = null;
    this.set("connecting");
    try {
      this.tok = await this.tokens();
      const sock = this.d.connect({ hostname: CT_HOST, port: CT_PORT }, { secureTransport: "on", allowHalfOpen: false });
      this.sock = sock;
      if (sock.opened) await sock.opened;
      this.writer = sock.writable.getWriter();
      const key = btoa(String.fromCharCode(...rnd(16)));
      await this.writer.write(enc.encode(wsRequest(CT_HOST, CT_PORT, key)));
      this.readLoop(sock.readable.getReader(), await wsAccept(key));
    } catch (e) { this.fail("connect: " + String((e && e.message) || e).slice(0, 100)); }
  }
  stop(reason = "stopped") {
    this.closed = true;
    if (this.hb) { this.timers.clearInterval(this.hb); this.hb = null; }
    const s = this.sock; this.sock = null; this.writer = null;
    if (s) { try { s.close(); } catch (e) { /* already closed */ } }
    if (this.status !== "error" && this.status !== "paused") this.set(reason);
  }
  fail(why, pause = false) {
    this.error = why;
    if (pause) this.pausedUntil = this.now() + CT_PAUSE_MS;
    this.stop(pause ? "paused" : "error");
    this.set(pause ? "paused" : "error", why);
  }
  async readLoop(reader, accept) {
    let head = new Uint8Array(0), up = false;
    const ws = new WsDecoder();
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done || this.closed) break;
        let chunk = value;
        if (!up) {
          head = concat(head, chunk);
          const text = dec.decode(head), i = text.indexOf("\r\n\r\n");
          if (i < 0) { if (head.length > 16384) throw new Error("no upgrade answer"); continue; }
          const why = wsCheck(text.slice(0, i), accept);
          if (why) throw new Error(why);
          up = true; chunk = head.slice(enc.encode(text.slice(0, i + 4)).length);
          this.lastMsg = this.now();
          this.set("authorising");
          this.hb = this.timers.setInterval(() => this.beat(), CT_HEARTBEAT_MS);
          this.send(PT.APP_AUTH_REQ, { clientId: String(this.env.CTRADER_CLIENT_ID).trim(), clientSecret: String(this.env.CTRADER_CLIENT_SECRET).trim() });
        }
        for (const f of ws.push(chunk)) {
          if (f.op === 1) await this.onMessage(dec.decode(f.data));
          else if (f.op === 9) this.raw(10, f.data);                                    // ping -> pong
          else if (f.op === 8) throw new Error("closed by cTrader");
        }
      }
      if (!this.closed) this.fail("connection ended");
    } catch (e) { if (!this.closed) this.fail(String((e && e.message) || e).slice(0, 120)); }
  }
  raw(op, data) {
    if (!this.writer) return;
    this.writer.write(wsFrame(op, data, rnd(4))).catch(() => { if (!this.closed) this.fail("write failed"); });
  }
  send(pt, payload) { this.raw(1, enc.encode(msg(pt, payload, ++this.n))); }
  beat() {
    if (this.closed) return;
    if (this.lastMsg && this.now() - this.lastMsg > CT_SILENT_MS) { this.fail("no message from cTrader for " + Math.round(CT_SILENT_MS / 1000) + " s"); return; }
    this.raw(1, enc.encode(msg(PT.HEARTBEAT, {})));
  }
  accountsReq() { this.send(PT.ACCOUNTS_REQ, { accessToken: this.tok.access }); }
  refresh() {
    if (this.refreshing) return;
    this.refreshing = true; this.set("renewing the token");
    this.send(PT.REFRESH_REQ, { refreshToken: this.tok.refresh });
  }
  async onMessage(text) {
    this.lastMsg = this.now();
    let m; try { m = JSON.parse(text); } catch (e) { return; }
    const pt = Number(m.payloadType), p = m.payload || {};
    if (pt === PT.SPOT) {
      if (!this.symbol || Number(p.symbolId) !== this.symbol.id) return;
      this.quote = spotQuote(this.quote, p, this.lastMsg);
      if (this.quote.bid == null || this.quote.ask == null) return;
      this.lastSpot = this.lastMsg; this.spots++;
      if (this.status !== "live") this.set("live");
      if (this.d.onQuote) this.d.onQuote(this.quote);
      return;
    }
    if (pt === PT.HEARTBEAT) return;
    if (pt === PT.APP_AUTH_RES) { this.accountsReq(); return; }
    if (pt === PT.ACCOUNTS_RES) {
      const a = pickDemo(p.ctidTraderAccount);
      if (!a) { this.fail("the token reaches no demo account: in the Playground, allow access to the cTrader demo account", true); return; }
      this.account = Number(a.ctidTraderAccountId); this.broker = String(a.brokerTitleShort || "").slice(0, 40);
      this.send(PT.ACC_AUTH_REQ, { ctidTraderAccountId: this.account, accessToken: this.tok.access });
      return;
    }
    if (pt === PT.ACC_AUTH_RES) { this.send(PT.SYMBOLS_REQ, { ctidTraderAccountId: this.account }); return; }
    if (pt === PT.SYMBOLS_RES) {
      const g = pickGold(p.symbol);
      if (!g) { this.fail("the demo account lists no XAUUSD / GOLD symbol", true); return; }
      this.symbol = { id: Number(g.symbolId), name: String(g.symbolName).slice(0, 20) };
      this.send(PT.SUB_SPOTS_REQ, { ctidTraderAccountId: this.account, symbolId: [this.symbol.id], subscribeToSpotTimestamp: true });
      this.set("subscribed");
      if (this.tok.exp && this.tok.exp - this.now() < 3 * 86400000) this.refresh();      // renew a few days before expiry
      return;
    }
    if (pt === PT.REFRESH_RES) {
      this.refreshing = false;
      if (!p.accessToken || !p.refreshToken) { this.fail("the token renewal answered without tokens", true); return; }
      this.tok = { access: String(p.accessToken), refresh: String(p.refreshToken), exp: this.now() + Number(p.expiresIn || 0) * 1000, seed: this.tok.seed };
      if (this.d.storage) await this.d.storage.put("ct_tok", this.tok);     // cTrader has replaced the refresh token: keep the new one
      this.error = null;
      if (this.account) this.send(PT.ACC_AUTH_REQ, { ctidTraderAccountId: this.account, accessToken: this.tok.access });
      else this.accountsReq();
      return;
    }
    if (pt === PT.TOKEN_INVALIDATED) { this.refresh(); return; }
    if (pt === PT.CLIENT_DISCONNECT || pt === PT.ACCOUNT_DISCONNECT) { this.fail("cTrader closed the session: " + String(p.reason || "").slice(0, 80)); return; }
    if (pt === PT.OA_ERROR || pt === PT.ERROR) {
      const code = String(p.errorCode || ""), why = (code + " " + String(p.description || "")).trim().slice(0, 140);
      if (TOKEN_ERRORS.has(code)) {
        if (this.refreshing) { this.fail("the token renewal was refused (" + why + "): make new tokens in the Playground and update the secrets", true); return; }
        this.refresh(); return;
      }
      if (code === "ALREADY_LOGGED_IN" || code === "CH_CLIENT_ALREADY_AUTHENTICATED") return;
      if (this.refreshing) { this.fail("the token renewal was refused (" + why + "): make new tokens in the Playground and update the secrets", true); return; }
      this.fail(why, SETUP_ERRORS.has(code));
    }
  }
}
