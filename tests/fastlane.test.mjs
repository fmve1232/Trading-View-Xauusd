// node --test tests/fastlane.test.mjs  (run by tests/test_fastlane.py, which also checks rule.js against the Python rule)
import test from "node:test";
import assert from "node:assert/strict";
import { round2, tradingDay, planAt, evaluate, parseTwelveData, readyText, probText, tier } from "../fastlane/rule.js";
import worker, { Lane } from "../fastlane/worker.js";
import { sweepCheck, sweepText, sweepCancelText } from "../fastlane/sweep.js";

// The N1 plan at the defaults (tests/test_confirm_entry.py): lot 0.46, sized at $0.97/oz, $13 / $13 / $20.
const PL = { lot: 0.46, sl_px: 13, tp_px: 13, tp2_px: 20, size_cost_oz: 0.97, cost_usd: 11.96, account: 25000, risk_pct: 2.6, budget: 650,
             over_budget: false, cost_parts: { spread: 0.5, slippage: 0.4, commission: 0.07 } };
const T0 = Date.parse("2026-11-24T02:00:00Z") / 1000;       // Mon 21:00 EST: trading day Tue 24 Nov
const C1 = (o = {}) => ({ on: true, t: T0 + 360, min_usd: 10, cap_usd: 0, inv_usd: 13, win_bars: 96, rr_min: 1.0, fresh_sec: 1200,
                          plan_cfg: PL, mt5_offset: 0, last_bar: { t: T0 - 900, pdh: null, pdl: null, pwh: null, pwl: null }, open: [], recent: [], ...o });
const SETUP = (o = {}) => ({ id: 8, tf: "15m", dir: -1, p0: 4000, t_close: T0, status: "PENDING", x: 10, ...o });
const bar = (k, o, h, l, c) => ({ t: T0 + 900 * k, o, h, l, c });

test("round2 is Python's round(x, 2), ties to even on exact binary halves", () => {
  assert.equal(round2(0.125), 0.12);
  assert.equal(round2(0.375), 0.38);
  assert.equal(round2(3849.42), 3849.42);
  assert.equal(round2(-0.125), -0.12);
  assert.equal(round2(2.675), 2.67);          // 2.675 is 2.67499999... in binary, as in Python
});

test("the trading day rolls at 17:00 New York (sessions.py), in winter and summer", () => {
  assert.equal(tradingDay(Date.parse("2026-11-23T21:45:00Z") / 1000), "2026-11-23");   // Mon 16:45 EST
  assert.equal(tradingDay(Date.parse("2026-11-23T23:00:00Z") / 1000), "2026-11-24");   // Mon 18:00 EST: Tuesday's day
  assert.equal(tradingDay(Date.parse("2026-10-06T20:45:00Z") / 1000), "2026-10-06");   // Tue 16:45 EDT
  assert.equal(tradingDay(Date.parse("2026-10-06T22:00:00Z") / 1000), "2026-10-07");   // Tue 18:00 EDT
});

test("plan and tiers by hand (the N1 defaults of test_confirm_entry.py)", () => {
  const p = planAt(3849.42, -1, PL);
  assert.deepEqual([p.entry, p.sl, p.tp1, p.tp2], [3849.42, 3862.42, 3836.42, 3829.42]);
  assert.ok(Math.abs(p.risk_usd - 642.62) < 1e-9 && Math.abs(p.reward_both_usd - 714.38) < 1e-9);
  assert.equal(p.rr_net.toFixed(2), "1.11");
  assert.deepEqual([tier(10), tier(14.99), tier(15), tier(25)], ["MINIMUM", "MINIMUM", "PREFERRED", "IDEAL"]);
});

test("evaluate: confirm, invalidate first on a bar that does both, cap, stale, room, window", () => {
  const tNow = T0 + 900 * 3 + 10;
  // SELL from 4000: bar 1 drifts, bar 2 closes 3988.5 ($11.50 beyond): READY on bar 2, the latest closed bar
  let ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5), bar(3, 3988, 3989, 3985, 3986)], C1(), tNow);
  assert.equal(ev.event, "READY");
  assert.equal(ev.bar_t, T0 + 1800);
  assert.equal(ev.tier, "MINIMUM");
  assert.equal(ev.plan.entry, 3988.5);
  // the same bar also traded $13 against (high 4013): INVALIDATED is checked first
  ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 4013, 3987, 3988.5)], C1(), tNow);
  assert.equal(ev.event, "INVALIDATED");
  // a cap of $11: $11.50 is past it
  ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5)], C1({ cap_usd: 11 }), tNow);
  assert.equal(ev.event, "EXPIRED");
  // confirmed on bar 1, but bar 2 has closed since: not the latest closed bar -> REJECTED (stale)
  ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3987, 3988.5), bar(2, 3988, 3990, 3986, 3987)], C1(), tNow);
  assert.equal(ev.event, "REJECTED");
  assert.match(ev.why[0], /^stale/);
  // a PDL between the entry and TP1 (3975.5): REJECTED for room
  ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5)],
    C1({ last_bar: { t: T0 - 900, pdh: null, pdl: 3980, pwh: null, pwl: null } }), T0 + 2700 + 10);
  assert.equal(ev.event, "REJECTED");
  assert.match(ev.why[0], /^PDL 3980.00 lies between the entry and TP1, \$8.50 away/);
  // nothing yet
  assert.equal(evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996)], C1(), T0 + 910).event, "NONE");
  // bars the engine already scanned (closed before its run time) are not read again
  assert.equal(evaluate(SETUP(), [bar(0, 3994, 3995, 3987, 3988.5)], C1({ t: T0 + 960 }), T0 + 970).event, "NONE");
});

test("evaluate skips what it cannot decide safely: a new trading day, no plan", () => {
  const lateT0 = Date.parse("2026-11-23T21:30:00Z") / 1000;   // 16:30 EST; the bar at 23:00 is the next trading day
  const s = SETUP({ t_close: lateT0 });
  const bars = [{ t: lateT0, o: 4000, h: 4001, l: 3999, c: 4000 }, { t: lateT0 + 5400, o: 3994, h: 3995, l: 3987, c: 3988.5 }];
  const ev = evaluate(s, bars, C1({ t: lateT0 + 360, last_bar: { t: lateT0 - 900, pdh: null, pdl: null, pwh: null, pwl: null } }), lateT0 + 6300 + 10);
  assert.equal(ev.event, "SKIP");
  assert.match(ev.why, /new trading day/);
  assert.equal(evaluate(SETUP(), [bar(0, 3994, 3995, 3987, 3988.5)], C1({ plan_cfg: null }), T0 + 910).event, "SKIP");
});

test("Twelve Data bars parse to epoch seconds in UTC", () => {
  const b = parseTwelveData({ status: "ok", values: [{ datetime: "2026-11-24 02:15:00", open: "1", high: "2", low: "0.5", close: "1.5" },
                                                     { datetime: "2026-11-24 02:00:00", open: "1", high: "2", low: "0.5", close: "1" }] });
  assert.deepEqual(b.map((x) => x.t), [T0, T0 + 900]);
  assert.equal(parseTwelveData({ status: "error", code: 429 }), null);
});

test("the READY text carries the measured chance, break-even and expected result from alerts.c1.prob", () => {
  const PROB = { ref: "BASE-RATES", sl: 13, rates: { 10: [43528, 77486], 13: [38347, 76862], 15: [35345, 76256], 20: [29103, 74344] } };
  const ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5)], C1(), T0 + 2700 + 10);
  const p = ev.plan, oz = p.lot * 100;
  const m = readyText(SETUP(), ev, C1({ prob: PROB }), { px: 3987.9, age_sec: 14 });
  const q10 = 43528 / 77486, r10 = oz * 10 - p.cost_usd, q13 = 38347 / 76862, r13 = oz * 13 - p.cost_usd;
  const be10 = (100 * p.risk_usd / (p.risk_usd + r10)).toFixed(1), e10 = Math.round(Math.abs(q10 * r10 - (1 - q10) * p.risk_usd));
  const be13 = (100 * p.risk_usd / (p.risk_usd + r13)).toFixed(1), e13 = Math.round(Math.abs(q13 * r13 - (1 - q13) * p.risk_usd));
  const line = m.body.split("\n")[2];
  assert.equal(line, "PROBABILITY before the stop (measured on 74,344-77,486 gold entries per target, 2020-26; no setup tested beats it): " +
    `+$10 56.2% (break-even ${be10}%, expected -$${e10} per trade if closed there) | TP1 +$13 49.9% (break-even ${be13}%, expected -$${e13} per ` +
    "trade if closed there) | TP2 +$20 39.1%");
  assert.equal(probText({ ...p, sl: p.entry + 20 }, C1({ prob: PROB })), "PROBABILITY: not measured for a $20 stop (measured: a $13 stop)");
  assert.equal(probText(p, C1()), "PROBABILITY: not published in this run");
});

test("the READY text: entry, plan, deviation against the tolerance, LATE, and what is not yet checked", () => {
  const ev = evaluate(SETUP(), [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5)], C1(), T0 + 2700 + 10);
  let m = readyText(SETUP(), ev, C1(), { px: 3987.9, age_sec: 14 });
  assert.equal(m.title, "FAST SELL XAUUSD #8 entry 3988.50");
  assert.match(m.body, /entry 3988\.50 = the 15m close at 02:45 UTC, \+\$11\.50 \(MINIMUM\) beyond the trigger 4000\.00/);
  assert.match(m.body, /SL 4001\.50 \| TP1 3975\.50 \(close half\) \| TP2 3968\.50 \| lot 0\.46/);
  assert.match(m.body, /PRICE NOW 3987\.90 \(Twelve Data, 14s after the close\): \+0\.60 from the entry; tolerance 3\.90$/m);
  assert.match(m.body, /NOT YET CHECKED/);
  m = readyText(SETUP(), ev, C1(), { px: 3993.0, age_sec: 20 });
  assert.match(m.body, /-4\.50 from the entry; tolerance 3\.90 -> LATE/);
  m = readyText(SETUP(), ev, C1({ mt5_offset: -0.5 }), null);
  assert.match(m.title, /entry 3988\.00$/);
  assert.match(m.body, /PRICE NOW: unavailable/);
});

// ---------------- the Worker, end to end, with a fake site, Twelve Data and ntfy ----------------
function memStorage() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? structuredClone(m.get(k)) : undefined), put: async (k, v) => { m.set(k, structuredClone(v)); } };
}

function world() {
  const w = { c1: C1({ open: [SETUP()] }), bars: [bar(0, 4000, 4002, 3995, 3996), bar(1, 3996, 3997, 3992, 3994), bar(2, 3994, 3995, 3987, 3988.5), bar(3, 3988.5, 3989, 3988, 3988.6)],
              price: 3987.9, ntfy: [], ntfyStatus: [], tdCalls: 0, siteCalls: 0, github: [], githubStatus: 204 };
  w.fetch = async (url, init = {}) => {
    const u = String(url);
    if (u.startsWith("https://site.example/data/index.json")) { w.siteCalls++; return { ok: true, json: async () => ({ alerts: { c1: structuredClone(w.c1), ...(w.sweeps ? { sweeps: structuredClone(w.sweeps) } : {}) } }) }; }
    if (u.startsWith("https://api.twelvedata.com/time_series")) {
      w.tdCalls++;
      return { json: async () => ({ status: "ok", values: w.bars.map((b) => ({ datetime: new Date(b.t * 1000).toISOString().slice(0, 19).replace("T", " "), open: String(b.o), high: String(b.h), low: String(b.l), close: String(b.c) })) }) };
    }
    if (u.startsWith("https://api.twelvedata.com/price")) return { json: async () => ({ price: String(w.price) }) };
    if (u.startsWith("https://api.github.com/")) { w.github.push({ url: u, init }); return { status: w.githubStatus }; }
    if (u.startsWith("https://ntfy.sh/")) { w.ntfy.push({ url: u, init }); return { status: w.ntfyStatus.length ? w.ntfyStatus.shift() : 200 }; }
    throw new Error(`unexpected fetch ${u}`);
  };
  w.env = { SITE_URL: "https://site.example/", TD_SYMBOL: "XAU/USD", FAST_ENABLED: "true", TWELVEDATA_API_KEY: "k", FAST_NTFY_TOPIC: "fast-topic",
            EXPORT_TOKEN: "tok", SELF_URL: "https://lane.example/", fetchImpl: w.fetch, sleepImpl: async () => {} };
  w.storage = memStorage();
  w.lane = new Lane({ storage: w.storage }, w.env);
  return w;
}
const req = (path, h = {}) => new Request(`https://lane.example${path}`, { headers: h });

test("one READY alert at the close, with the Received button; never twice", async () => {
  const w = world();
  const tClose = T0 + 2700;                                       // bar 2 (02:30-02:45) has closed; bar 3 is forming
  await w.lane.tick(tClose + 5);
  assert.equal(w.ntfy.length, 1);
  const n = w.ntfy[0];
  assert.equal(n.url, "https://ntfy.sh/fast-topic");
  assert.equal(n.init.headers.Title, "FAST SELL XAUUSD #8 entry 3988.50");
  assert.match(n.init.headers.Actions, /^http, Received, https:\/\/lane\.example\/ack\?r=[0-9a-f]{16}&k=[0-9a-f]{16}, method=POST, clear=true$/);
  assert.match(n.init.body, /PRICE NOW 3987\.90/);
  await w.lane.tick(tClose + 65);                                 // the next minute: nothing new
  await w.lane.tick(tClose + 905);                                // the next close: the setup was seen, no second READY
  assert.equal(w.ntfy.length, 1);
  const recs = await w.storage.get("recs");
  assert.equal(recs.length, 1);
  assert.equal(recs[0].event, "READY");
  assert.equal(recs[0].ready.state, "SERVER_ACCEPTED");
  assert.equal(recs[0].dev, 0.6);
  assert.equal(recs[0].tol, 3.9);
  assert.equal(recs[0].t_bar_close, tClose);
});

test("the engine agrees: AGREED, no CANCEL; the engine disagrees: one CANCEL at once", async () => {
  for (const [engineRow, verdict, cancels] of [
    [{ ...SETUP(), status: "ACTIVE", conf: { t: T0 + 2700, px: 3988.5 } }, "AGREED", 0],
    [{ ...SETUP(), status: "INVALIDATED", why: "a 15m structure break the other way came first" }, "DISAGREED", 1],
    [{ ...SETUP(), status: "PENDING" }, "DISAGREED", 1],                          // it read the bar and did not confirm
  ]) {
    const w = world();
    await w.lane.tick(T0 + 2705);
    w.c1 = C1({ t: T0 + 2700 + 400, open: engineRow.status === "PENDING" || engineRow.status === "ACTIVE" ? [engineRow] : [], recent: [engineRow] });
    await w.lane.tick(T0 + 2700 + 420);
    await w.lane.tick(T0 + 2700 + 480);
    const recs = await w.storage.get("recs");
    assert.equal(recs[0].engine.verdict, verdict);
    assert.equal(w.ntfy.length, 1 + cancels);
    if (cancels) assert.match(w.ntfy[1].init.body, /^CANCEL the fast ENTRY READY of setup #8 \(SELL, entry 3988\.50\)/);
  }
});

test("a refused send (429) is retried the next minute; a stale one is never resent", async () => {
  let w = world();
  w.ntfyStatus = [429, 200];
  await w.lane.tick(T0 + 2705);
  let recs = await w.storage.get("recs");
  assert.equal(recs[0].ready.state, "RETRY_PENDING");
  await w.lane.tick(T0 + 2765);
  recs = await w.storage.get("recs");
  assert.equal(recs[0].ready.state, "SERVER_ACCEPTED");
  assert.equal(recs[0].ready.attempts, 2);
  w = world();
  w.ntfyStatus = [503];
  await w.lane.tick(T0 + 2705);
  await w.lane.tick(T0 + 2700 + 1300);                            // more than 20 minutes after the close
  recs = await w.storage.get("recs");
  assert.equal(recs[0].ready.state, "SEND_FAILED_STALE");
  assert.equal(w.ntfy.length, 1);
});

test("the Received tap is recorded once and exported without the ack secret; export needs the token", async () => {
  const w = world();
  await w.lane.tick(T0 + 2705);
  const ack = new URL(w.ntfy[0].init.headers.Actions.split(", ")[2]);
  assert.equal((await w.lane.fetch(req(`/ack?r=${ack.searchParams.get("r")}&k=wrong`))).status, 404);
  assert.equal((await w.lane.fetch(req(`/ack${ack.search}`))).status, 200);
  assert.equal((await w.lane.fetch(req("/export"))).status, 401);
  const lines = (await (await w.lane.fetch(req("/export", { authorization: "Bearer tok" }))).text()).trim().split("\n").map((x) => JSON.parse(x));
  assert.equal(lines.length, 1);
  assert.ok(lines[0].t_phone_ack > 0);
  assert.equal(lines[0].nonce, undefined);
  assert.equal(lines[0].msg, undefined);
});

test("no pending setup: the site is read once a close and Twelve Data never", async () => {
  const w = world();
  w.c1 = C1({ open: [] });
  await w.lane.tick(T0 + 2705);
  await w.lane.tick(T0 + 2765);
  assert.equal(w.tdCalls, 0);
  assert.equal(w.siteCalls, 1);
  assert.equal(w.ntfy.length, 0);
});

test("the kill switch and the closed market stop the cron before anything runs", async () => {
  let called = 0;
  const env = { FAST_ENABLED: "false", LANE: { idFromName: () => "id", get: () => ({ fetch: async () => { called++; } }) } };
  const ctx = { waitUntil: (p) => p };
  await worker.scheduled({ scheduledTime: Date.parse("2026-11-24T14:00:00Z") }, env, ctx);
  env.FAST_ENABLED = "true";
  await worker.scheduled({ scheduledTime: Date.parse("2026-11-28T12:00:00Z") }, env, ctx);    // Saturday
  assert.equal(called, 0);
  await worker.scheduled({ scheduledTime: Date.parse("2026-11-24T14:00:00Z") }, env, ctx);    // Tuesday, open
  assert.equal(called, 1);
});

// ---------------- sweeps (operator 2026-12-01: a real-time phone alert for a liquidity sweep) ----------------
const WATCH = (o = {}) => ({ bar_t: T0 + 1800, t_close: T0 + 2700, prev_c: 3994, mt5_offset: 0, t: T0 + 1800 + 400,
  time_line: "Time: 04:45 MT5 / 07:45 PKT", evidence: "Session sweep after a run (2020-23): +$10 first 26%, needs 33%: no edge",
  levels: { "1": [{ tf: "15m", kind: "SWH", price: 3994.6, rank: 2, tf_rank: 0, name: "M15 swing high" },
                  { tf: "1h", kind: "SWH", price: 3994.8, rank: 2, tf_rank: 2, name: "H1 swing high" },
                  { tf: "15m", kind: "PDH", price: 3999, rank: 6, tf_rank: 0, name: "M15 prev day high" }],
            "-1": [{ tf: "15m", kind: "SWL", price: 3986, rank: 2, tf_rank: 0, name: "M15 swing low" }] }, ...o });

test("sweepCheck: detect()'s rule on one bar (beyond, close back inside, previous close inside); ref and order", () => {
  const b2 = bar(2, 3994, 3995, 3987, 3988.5);
  let ev = sweepCheck(WATCH(), b2);
  assert.equal(ev.length, 1);
  assert.deepEqual([ev[0].id, ev[0].side, ev[0].dir, ev[0].ref, ev[0].ref_name, ev[0].wick, ev[0].close],
                   [`SWP:${T0 + 1800}:HI`, 1, -1, 3994.8, "H1 swing high", 3995, 3988.5]);
  assert.deepEqual(ev[0].levels.map((x) => x.tf), ["1h", "15m"]);                  // rank tie: the higher timeframe first
  assert.equal(sweepCheck(WATCH(), bar(2, 3994, 3995, 3987, 3994.7)).length, 1);     // closes beyond 3994.6 but inside 3994.8
  assert.equal(sweepCheck(WATCH(), bar(2, 3994, 3995, 3987, 3995)).length, 0);       // closes beyond both: a breakout, not a sweep
  assert.equal(sweepCheck(WATCH({ prev_c: 3994.7 }), b2)[0].levels.length, 1);        // the bar before closed beyond 3994.6
  ev = sweepCheck(WATCH(), bar(2, 3990, 3993, 3985.5, 3989));                         // the low side only
  assert.deepEqual(ev.map((x) => [x.id.slice(-2), x.dir, x.ref]), [["LO", 1, 3986]]);
  assert.equal(sweepCheck(WATCH(), bar(1, 3994, 3995, 3987, 3988.5)).length, 0);      // not the bar the watch is for
  assert.equal(sweepCheck(null, b2).length, 0);
});

test("the FAST GOLD SWEEP text: the website's lines, MT5 prices, ASCII title, what follows", () => {
  const ev = sweepCheck(WATCH({ mt5_offset: 0.5 }), bar(2, 3994, 3995, 3987, 3988.5))[0];
  const m = sweepText(ev, WATCH({ mt5_offset: 0.5 }));
  assert.equal(m.title, "FAST GOLD SWEEP buy-side: SELL side, wick 3995.50");
  assert.ok(/^[\x20-\x7e]+$/.test(m.title));
  const L = m.body.split("\n");
  assert.equal(L[0], "🔴 GOLD SWEEP · buy-side liquidity (fast lane)");
  assert.equal(L[1], "Swept: 3995.30 H1 swing high (+1 more)");
  assert.equal(L[2], "Wick: 3995.50 · Close: 3989.00 (back below)");
  assert.equal(L[3], "Reversal side: SELL");
  assert.equal(L[4], "+$10 / +$15 / +$20 at: 3979.00 / 3974.00 / 3969.00");
  assert.equal(L[5], "Invalid if price trades above 3995.50");
  assert.match(m.body, /no edge\nEntry: Not validated\nFast lane: Twelve Data's 15m bar, seconds after the close\./);
  assert.equal(L.at(-1), "Time: 04:45 MT5 / 07:45 PKT");
  assert.match(sweepCancelText({ side: "SELL", wick: 3995 }, { mt5_offset: 0.5 }).body, /^CANCEL the fast GOLD SWEEP \(SELL side, wick 3995\.50\)/);
});

test("the Worker: a sweep at the close goes out at once, one bar read shared with C1, never twice", async () => {
  const w = world();
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  await w.lane.tick(T0 + 2705);
  assert.equal(w.tdCalls, 1, "C1 and the sweep share one Twelve Data read");
  assert.equal(w.ntfy.length, 2);
  const sw = w.ntfy.find((n) => /SWEEP/.test(n.init.headers.Title));
  assert.equal(sw.url, "https://ntfy.sh/fast-topic");
  assert.equal(sw.init.headers.Title, "FAST GOLD SWEEP buy-side: SELL side, wick 3995.00");
  assert.match(sw.init.headers.Actions, /Received/);
  await w.lane.tick(T0 + 2765);
  await w.lane.tick(T0 + 2825);
  assert.equal(w.ntfy.length, 2, "no repeat");
  const r = (await w.storage.get("recs")).find((x) => x.kind === "SWEEP");
  assert.deepEqual([r.id, r.side, r.ref, r.wick, r.close, r.t_bar_close, r.ready.state], [`SWP:${T0 + 1800}:HI`, "SELL", 3994.8, 3995, 3988.5, T0 + 2700, "SERVER_ACCEPTED"]);
});

test("the Worker: a sweep alone (no C1 setup), and nothing for a watch of an older bar", async () => {
  let w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  await w.lane.tick(T0 + 2705);
  assert.equal(w.tdCalls, 1);
  assert.equal(w.ntfy.length, 1);
  w = world();
  w.c1 = C1({ open: [] });
  w.sweeps = { on: true, t: T0 + 1300, events: [], watch: WATCH({ bar_t: T0 + 900 }) };   // the website's run is late
  await w.lane.tick(T0 + 2705);
  assert.equal(w.tdCalls, 0);
  assert.equal(w.ntfy.length, 0);
});

test("the Worker: the website agrees (AGREED, no CANCEL) or reads the bar and finds no sweep (one CANCEL)", async () => {
  for (const [events, verdict, cancels] of [[[{ id: `SWP:${T0 + 1800}:HI`, ref: 3994.8, wick: 3995, close: 3988.5 }], "AGREED", 0], [[], "DISAGREED", 1]]) {
    const w = world();
    w.c1 = C1({ on: false });
    w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
    await w.lane.tick(T0 + 2705);
    await w.lane.tick(T0 + 2765);                                     // the website has not run yet: still waiting
    let r = (await w.storage.get("recs")).find((x) => x.kind === "SWEEP");
    assert.equal(r.engine, null);
    w.sweeps = { on: true, t: T0 + 2700 + 240, events, watch: WATCH({ bar_t: T0 + 2700 }) };
    await w.lane.tick(T0 + 2700 + 300);
    await w.lane.tick(T0 + 2700 + 360);
    r = (await w.storage.get("recs")).find((x) => x.kind === "SWEEP");
    assert.equal(r.engine.verdict, verdict);
    assert.equal(w.ntfy.length, 1 + cancels);
    if (cancels) assert.match(w.ntfy[1].init.body, /^CANCEL the fast GOLD SWEEP \(SELL side, wick 3995\.00\)/);
  }
});

test("the Worker: a sweep is never sent twice, even when the same close is processed again (a retry after a failure)", async () => {
  const w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  await w.lane.atClose(T0 + 2705, T0 + 2700);
  await w.lane.atClose(T0 + 2710, T0 + 2700);
  assert.equal(w.ntfy.length, 1);
  assert.equal((await w.storage.get("recs")).filter((x) => x.kind === "SWEEP").length, 1);
});

test("at most 2 Twelve Data reads a close, across minutes (shared free key: 800 a day)", async () => {
  // the closed bar (bar 2) is late: absent at the close, published the next minute -> READY then, 2 reads in all
  const w = world(), tClose = T0 + 2700, full = w.bars;
  w.bars = full.slice(0, 2);
  await w.lane.tick(tClose + 5);
  assert.equal(w.tdCalls, 1, "not published: no 12 s wait, the next minute reads again");
  assert.equal(w.ntfy.length, 0);
  w.bars = full.slice(0, 3);
  await w.lane.tick(tClose + 65);
  assert.equal(w.tdCalls, 2);
  assert.equal(w.ntfy.length, 1, "READY on the second read, the closed bar accepted on the last read");
  for (const s of [125, 185, 245]) await w.lane.tick(tClose + s);
  assert.equal(w.tdCalls, 2, "nothing more for this close");
  // never published within the window: 2 reads, then the close is left to the website's run
  const v = world();
  v.bars = full.slice(0, 2);
  for (const s of [5, 65]) await v.lane.tick(tClose + s);
  assert.equal(await v.storage.get("boundary"), tClose, "the close is closed for the fast lane at once");
  const site = v.siteCalls;
  for (const s of [125, 185, 245]) await v.lane.tick(tClose + s);
  assert.equal(v.tdCalls, 2);
  assert.equal(v.siteCalls, site, "and not looked at again");
  assert.equal(v.ntfy.length, 0);
  // published but the next bar not started: one more look in the same minute, then accepted
  const u = world();
  u.bars = full.slice(0, 3);
  await u.lane.tick(tClose + 5);
  assert.equal(u.tdCalls, 2);
  assert.equal(u.ntfy.length, 1);
  await u.lane.tick(tClose + 65);
  assert.equal(u.tdCalls, 2);
  // the next close starts a new budget: a sweep watch for bar 3 is due, its next bar has not started -> 2 more reads
  u.bars = full;
  u.sweeps = { watch: WATCH({ bar_t: tClose, t_close: tClose + 900 }) };
  await u.lane.tick(tClose + 905);
  assert.equal(u.tdCalls, 4);
});

// ---------------- the handover to the website (operator 2026-12-13: every fast alert must reach the fast topic) ----------------
const handoff = (w, items, tok = "tok", method = "POST") =>
  w.lane.fetch(new Request("https://lane.example/handoff", { method, headers: { authorization: `Bearer ${tok}`, "content-type": "application/json" },
                                                            body: method === "POST" ? JSON.stringify({ items }) : undefined }));
const SWK = `SWP:${T0 + 1800}:HI`;

test("handoff: POST and the export token only", async () => {
  const w = world();
  assert.equal((await handoff(w, [{ key: SWK }], "wrong")).status, 401);
  assert.equal((await handoff(w, [{ key: SWK }], "tok", "GET")).status, 405);
  const r = await w.lane.fetch(new Request("https://lane.example/handoff", { method: "POST", headers: { authorization: "Bearer tok" }, body: "{}" }));
  assert.equal(r.status, 400);
  const env = { LANE: { idFromName: () => "id", get: () => ({ fetch: async () => new Response("ok") }) } };
  assert.equal((await worker.fetch(new Request("https://lane.example/handoff", { method: "POST" }), env)).status, 200, "routed to the lane");
});

test("handoff: a sweep ntfy refused 5 times is handed over; one it accepted stays the lane's", async () => {
  let w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  w.ntfyStatus = [429, 429, 429, 429, 429];
  for (const s of [5, 65, 125, 185, 245]) await w.lane.tick(T0 + 2700 + s);
  assert.equal((await w.storage.get("recs"))[0].ready.state, "SEND_FAILED");
  let j = await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json();
  assert.deepEqual(j.results[SWK], { state: "HANDED_OFF", lane: "SEND_FAILED", attempts: 5 });
  j = await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json();
  assert.equal(j.results[SWK].state, "HANDED_OFF", "asking again gives the same answer");
  w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  await w.lane.tick(T0 + 2705);
  j = await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json();
  assert.deepEqual(j.results[SWK], { state: "LANE_ACCEPTED", lane: "SERVER_ACCEPTED", attempts: 1 });
  assert.equal((await w.storage.get("recs"))[0].ready.state, "SERVER_ACCEPTED");
});

test("handoff: a sweep still being retried is never sent by the lane after the handover", async () => {
  const w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  w.ntfyStatus = [429, 429];
  await w.lane.tick(T0 + 2705);
  await w.lane.tick(T0 + 2765);
  assert.equal((await w.storage.get("recs"))[0].ready.state, "RETRY_PENDING");
  const j = await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json();
  assert.deepEqual(j.results[SWK], { state: "HANDED_OFF", lane: "RETRY_PENDING", attempts: 2 });
  for (const s of [125, 185, 245, 305]) await w.lane.tick(T0 + 2700 + s);
  assert.equal(w.ntfy.length, 2, "no third attempt after the handover");
  assert.equal((await w.storage.get("recs"))[0].ready.state, "HANDED_OFF");
});

test("handoff: a sweep the lane never had is recorded, so a later tick cannot send it", async () => {
  const w = world();
  w.c1 = C1({ on: false });
  const j = await (await handoff(w, [{ key: SWK, kind: "SWEEP", t_bar_close: T0 + 2700 }])).json();
  assert.deepEqual(j.results[SWK], { state: "HANDED_OFF", lane: "NONE", attempts: 0 });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  await w.lane.tick(T0 + 2705);
  assert.equal(w.ntfy.length, 0, "the website has it: the lane does not send it");
  const recs = await w.storage.get("recs");
  assert.equal(recs.length, 1);
  assert.equal(recs[0].handoff_only, true);
});

test("handoff: a READY still being retried is handed over and never resent by the lane", async () => {
  const w = world();
  w.ntfyStatus = [429];
  await w.lane.tick(T0 + 2705);
  const key = (await w.storage.get("recs"))[0].key;
  assert.equal(key, `8:${T0 + 1800}`);
  const j = await (await handoff(w, [{ key, kind: "READY" }])).json();
  assert.equal(j.results[key].state, "HANDED_OFF");
  await w.lane.tick(T0 + 2765);
  await w.lane.tick(T0 + 2825);
  assert.equal(w.ntfy.length, 1);
});

test("handoff: BUSY (409) while a tick runs, so a tick cannot overwrite the handover", async () => {
  const w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  let release;
  const gate = new Promise((r) => { release = r; });
  const slow = w.fetch;
  w.env.fetchImpl = async (u, i) => { if (String(u).startsWith("https://ntfy.sh/")) await gate; return slow(u, i); };
  w.lane = new Lane({ storage: w.storage }, w.env);
  const t = w.lane.tick(T0 + 2705);                                 // its ntfy send is in flight
  await new Promise((r) => setTimeout(r, 0));
  assert.equal((await handoff(w, [{ key: SWK, kind: "SWEEP" }])).status, 409);
  release();
  await t;
  const j = await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json();
  assert.equal(j.results[SWK].state, "LANE_ACCEPTED");
});

// ---------------- a refused alert goes out from GitHub at once (operator 2026-12-22: "fix the delay in the fast alerts") ----------------
const viaGitHub = (statuses) => {                                    // a sweep at the close, ntfy's answers to the lane as given
  const w = world();
  w.c1 = C1({ on: false });
  w.sweeps = { on: true, t: T0 + 2200, events: [], watch: WATCH() };
  w.ntfyStatus = statuses;
  Object.assign(w.env, { GH_DISPATCH_TOKEN: "gh-token", REPO: "o/r", WORKFLOW: "fast-send.yml", REF: "main" });
  return w;
};
const post = async (w, path, body = {}, tok = "tok") => {
  const r = await w.lane.fetch(new Request(`https://lane.example/${path}`, { method: "POST", headers: { authorization: `Bearer ${tok}` }, body: JSON.stringify(body) }));
  return { status: r.status, j: await r.json() };
};
const rec0 = async (w) => (await w.storage.get("recs"))[0];
const REAL = () => Math.floor(Date.now() / 1000);

test("GitHub path: a refusal starts the job in the same minute, once; an accepted send starts nothing", async () => {
  let w = viaGitHub([429]);
  const { did } = await w.lane.tick(T0 + 2705);
  assert.deepEqual(did.map((x) => x.step), ["close", "github", "follow", "follow-sweeps", "github"], "before the slower follow-ups");
  assert.deepEqual(did[1], { step: "github", n: 1, http: 204 });
  assert.equal(w.github.length, 1);
  assert.equal(w.github[0].url, "https://api.github.com/repos/o/r/actions/workflows/fast-send.yml/dispatches");
  assert.equal(w.github[0].init.headers.Authorization, "Bearer gh-token");
  assert.deepEqual(JSON.parse(w.github[0].init.body), { ref: "main" }, "the message is not in the public repository's event");
  const o = (await rec0(w)).ready;
  assert.equal(o.state, "RETRY_PENDING");
  assert.equal(o.gh_starts[0][1], 204);
  await w.lane.tick(T0 + 2765);                                       // the job has not come yet; the lane's own retry goes through
  assert.equal(w.github.length, 1, "an old refusal starts no second job");
  assert.equal((await rec0(w)).ready.state, "SERVER_ACCEPTED");
  w = viaGitHub([200]);
  await w.lane.tick(T0 + 2705);
  assert.equal(w.github.length, 0);
  w = viaGitHub([429]);
  delete w.env.GH_DISPATCH_TOKEN;                                   // not configured: as before this change
  await w.lane.tick(T0 + 2705);
  await w.lane.tick(T0 + 2765);
  assert.equal(w.github.length, 0);
  assert.equal((await rec0(w)).ready.state, "SERVER_ACCEPTED");
});

test("GitHub path: two refused messages of one close start one job, which claims both", async () => {
  const w = viaGitHub([429, 429]);
  w.c1 = C1({ open: [SETUP()] });
  await w.lane.tick(T0 + 2705);
  assert.equal(w.github.length, 1);
  for (const r of await w.storage.get("recs")) assert.equal(r.ready.state, "RETRY_PENDING");
  const recs = await w.storage.get("recs");                           // claims use the real clock: move the closes to now
  await w.storage.put("recs", recs.map((r) => ({ ...r, t_bar_close: REAL() - 60 })));
  const { j } = await post(w, "claim");
  assert.deepEqual(j.items.map((x) => [x.key, x.which]).sort(), [[`8:${T0 + 1800}`, "ready"], [SWK, "ready"]].sort());
});

const claimed = async (statuses = [429]) => {
  const w = viaGitHub(statuses);
  await w.lane.tick(T0 + 2705);
  await w.storage.put("recs", (await w.storage.get("recs")).map((r) => ({ ...r, t_bar_close: REAL() - 60 })));
  const { j } = await post(w, "claim");
  return { w, it: j.items[0], n: j.items.length };
};

test("GitHub path: the claim carries the same message, headers and Received button; a second job gets nothing", async () => {
  const { w, it, n } = await claimed();
  assert.equal(n, 1);
  assert.equal(it.key, SWK);
  assert.equal(it.body, w.ntfy[0].init.body);
  assert.deepEqual(it.headers, w.ntfy[0].init.headers);
  assert.match(it.headers.Actions, /Received/);
  assert.equal((await rec0(w)).ready.state, "CLAIMED");
  assert.deepEqual((await post(w, "claim")).j.items, []);
});

test("GitHub path: accepted there -> SERVER_ACCEPTED, the lane never sends it again and the website has nothing to send", async () => {
  const { w, it } = await claimed();
  const t = REAL();
  const { j } = await post(w, "sent", { items: [{ key: it.key, which: "ready", claim: it.claim, tries: [[t, 200]], done: true }] });
  assert.equal(j.results[0].state, "SERVER_ACCEPTED");
  const o = (await rec0(w)).ready;
  assert.deepEqual([o.state, o.via, o.t_server_ack, o.http, o.attempts], ["SERVER_ACCEPTED", "github", t, 200, 1]);
  await w.lane.tick(REAL() + 60);
  await w.lane.tick(REAL() + 120);
  assert.equal(w.ntfy.length, 1);
  assert.equal((await (await handoff(w, [{ key: SWK, kind: "SWEEP" }])).json()).results[SWK].state, "LANE_ACCEPTED");
});

test("GitHub path: the sweep it delivered is still checked against the website's run (one CANCEL when it finds none)", async () => {
  const { w, it } = await claimed();
  await post(w, "sent", { items: [{ key: it.key, which: "ready", claim: it.claim, tries: [[REAL(), 200]], done: true }] });
  w.sweeps = { on: true, t: T0 + 2940, events: [], watch: WATCH({ bar_t: T0 + 2700 }) };
  w.ntfyStatus = [429];                                              // the CANCEL is refused too: it takes the same path
  await w.lane.followSweeps(REAL());
  await w.lane.viaGitHub(REAL());
  assert.equal((await rec0(w)).cancel.state, "RETRY_PENDING");
  assert.equal(w.github.length, 2);
  const c = (await post(w, "claim")).j.items;
  assert.deepEqual(c.map((x) => [x.key, x.which, x.headers.Tags, x.headers.Actions]), [[SWK, "cancel", "x", undefined]]);
  assert.match(c[0].body, /^CANCEL the fast GOLD SWEEP/);
});

test("GitHub path: refused there too -> the lane's own retries go on; a first refusal alone keeps the claim", async () => {
  const { w, it } = await claimed();
  const rep = (tries, done) => post(w, "sent", { items: [{ key: it.key, which: "ready", claim: it.claim, tries, done }] });
  assert.equal((await rep([[1, 429]], false)).j.results[0].state, "CLAIMED");
  assert.equal((await rep([[1, 429], [2, 429]], true)).j.results[0].state, "RETRY_PENDING");
  assert.deepEqual((await rec0(w)).ready.gh_sends, [{ claim: it.claim, tries: [[1, 429], [2, 429]] }]);
  await w.lane.tick(REAL() + 60);
  assert.equal(w.ntfy.length, 2);
  assert.equal((await rec0(w)).ready.state, "SERVER_ACCEPTED");
});

test("GitHub path: while claimed neither the lane nor the website sends; a job that never reports gives it back after 60 s", async () => {
  const { w } = await claimed();
  const t0 = (await rec0(w)).ready.t_claim;
  await w.lane.tick(t0 + 60);
  assert.equal(w.ntfy.length, 1, "still the job's");
  assert.equal((await handoff(w, [{ key: SWK, kind: "SWEEP" }])).status, 409, "the website asks again");
  assert.equal((await rec0(w)).ready.state, "CLAIMED");
  await w.lane.tick(t0 + 61);
  assert.equal(w.ntfy.length, 2);
  const v = (await claimed()).w;                                    // the website takes over after an abandoned claim
  const recs = await v.storage.get("recs");
  recs[0].ready.t_claim -= 100;
  await v.storage.put("recs", recs);
  assert.deepEqual((await (await handoff(v, [{ key: SWK, kind: "SWEEP" }])).json()).results[SWK], { state: "HANDED_OFF", lane: "RETRY_PENDING", attempts: 1 });
});

test("GitHub path: a late report after the handover or a later claim is recorded and changes nothing it should not", async () => {
  const { w, it } = await claimed();
  let recs = await w.storage.get("recs");
  recs[0].ready.t_claim -= 100;                                     // abandoned: a second job claims it
  await w.storage.put("recs", recs);
  const again = (await post(w, "claim")).j.items[0];
  assert.notEqual(again.claim, it.claim);
  let j = (await post(w, "sent", { items: [{ key: it.key, which: "ready", claim: it.claim, tries: [[5, 429], [6, 429]], done: true }] })).j;
  assert.equal(j.results[0].state, "CLAIMED", "the old claim's failure does not end the new one");
  j = (await post(w, "sent", { items: [{ key: it.key, which: "ready", claim: "made-up", tries: [[5, 200]], done: true }] })).j;
  assert.equal(j.results[0].state, "UNKNOWN");
  recs = await w.storage.get("recs");
  recs[0].ready.state = "HANDED_OFF";
  await w.storage.put("recs", recs);
  j = (await post(w, "sent", { items: [{ key: it.key, which: "ready", claim: again.claim, tries: [[7, 200]], done: true }] })).j;
  assert.equal(j.results[0].state, "HANDED_OFF");
  assert.equal((await rec0(w)).ready.gh_sends.length, 2);
});

test("GitHub path: a stale entry is never claimed and never starts a job; a READY waits for the job before a verdict", async () => {
  const w = viaGitHub([429]);
  w.c1 = C1({ open: [SETUP()] });
  w.sweeps = undefined;
  await w.lane.tick(T0 + 2705);
  assert.equal(w.github.length, 1);
  assert.deepEqual((await post(w, "claim")).j.items, [], "that close is weeks away from the real clock: stale");
  const recs = await w.storage.get("recs");
  Object.assign(recs[0].ready, { state: "CLAIMED", t_claim: T0 + 2750, claim: "c", claims: ["c"] });
  await w.storage.put("recs", recs);
  w.c1 = C1({ t: T0 + 3100, open: [], recent: [{ ...SETUP(), status: "INVALIDATED", why: "x" }] });
  await w.lane.tick(T0 + 2790);
  assert.equal((await rec0(w)).engine, null, "no verdict and no lost CANCEL while the job has it");
  assert.equal(w.ntfy.length, 1);
});

test("GitHub path: claim, sent and test need the token and POST, are routed, and wait while a tick runs", async () => {
  const w = viaGitHub([429]);
  for (const p of ["claim", "sent", "test"]) {
    assert.equal((await post(w, p, {}, "wrong")).status, 401);
    w.lane.busy = true;
    assert.equal((await post(w, p, { items: [] })).status, 409);
    w.lane.busy = false;
    const env = { LANE: { idFromName: () => "id", get: () => ({ fetch: async () => new Response("ok") }) } };
    assert.equal((await worker.fetch(new Request(`https://lane.example/${p}`, { method: "POST" }), env)).status, 200);
  }
  assert.equal((await w.lane.fetch(req("/claim", { authorization: "Bearer tok" }))).status, 405);
  assert.equal((await post(w, "sent", {})).status, 400);
});

test("the test message: both ways, marked as a test, never exported", async () => {
  for (const path of ["direct", "github"]) {
    const w = viaGitHub([200]);
    const r = await w.lane.fetch(new Request(`https://lane.example/test?path=${path}`, { method: "POST", headers: { authorization: "Bearer tok" } }));
    const { key } = await r.json();
    assert.deepEqual([w.ntfy.length, w.github.length], path === "direct" ? [1, 0] : [0, 1]);
    if (path === "github") {
      const it = (await post(w, "claim")).j.items[0];
      assert.match(it.headers.Title, /\(test, GitHub path\)/);
      assert.match(it.body, /not a trade signal/);
      await post(w, "sent", { items: [{ key, which: "ready", claim: it.claim, tries: [[REAL(), 200]], done: true }] });
    }
    const seen = await (await w.lane.fetch(req(`/test?key=${key}`, { authorization: "Bearer tok" }))).json();
    assert.equal(seen.ready.state, "SERVER_ACCEPTED");
    assert.equal(await (await w.lane.fetch(req("/export", { authorization: "Bearer tok" }))).text(), "");
  }
});
