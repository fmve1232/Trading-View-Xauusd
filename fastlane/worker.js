// XAU/USD fast lane (ENTRY-ACC-1 amendment A2): the C1 ENTRY READY check within seconds of each 15m close, in the cloud.
// No PC, no MT5 terminal. Separate from the relay (xau-stream), the scheduler (xau-scheduler) and the pipeline.
//
// Every minute while gold trades, one Durable Object ("Lane"):
//   1. at each new 15m close: reads alerts.c1 from the published site (data/index.json, read-only) and, only when a
//      setup is PENDING, the just-closed Twelve Data 15m bar (the engine's own source and call); applies the C1 price
//      rule (rule.js); on READY reads the Twelve Data price and sends one ntfy message with a "Received" button;
//   2. after the pipeline's next run publishes its own C1 result: AGREED, or one CANCEL message when it disagrees;
//   3. resends a message the server refused (429 / 5xx / network), up to 5 attempts, one a minute;
//   4. starts a GitHub job at once for a refused message (.github/workflows/fast-send.yml; operator 2026-12-22, "fix the delay in
//      the fast alerts"): ntfy limits senders by address and Cloudflare's are shared; GitHub's are rarely refused. The job takes the
//      message (POST /claim, token), sends it to this topic and reports (POST /sent); this lane does not send it meanwhile;
//   5. hands an alert ntfy has not accepted from it to the website's run (POST /handoff, token; operator 2026-12-13): ntfy refused
//      10 of its 38 sweeps of 4-11 Dec. The website then sends it to this topic from GitHub, and this lane never sends it.
// Sweeps (operator 2026-12-01): at each 15m close the same bar also goes through quantum/sweeps.py detect()'s rule on
// the levels the website published for it (alerts.sweeps.watch; sweep.js); a sweep goes out at once as FAST GOLD SWEEP,
// and when the website's next run reads that bar and finds no sweep, one CANCEL follows. One bar read serves both.
// Every step is recorded with its time (GET /export, token). It never trades and never touches the engine or the
// production topic: it sends to FAST_NTFY_TOPIC, its own topic, until the operator approves otherwise (A2).
//
// Secrets (Worker): TWELVEDATA_API_KEY, FAST_NTFY_TOPIC, EXPORT_TOKEN, SELF_URL (this Worker's address, for the
// Received button), GH_DISPATCH_TOKEN (the scheduler's token, to start the job; without it 4 is off).
// Kill switch: FAST_ENABLED = "false" (wrangler.toml var).

import { BAR, evaluate, parseTwelveData, readyText, cancelText, round2 } from "./rule.js";
import { sweepCheck, sweepText, sweepCancelText } from "./sweep.js";
import { runSlot, dispatch } from "../scheduler/worker.js";

const ENGINE_DONE = new Set(["ACTIVE", "TP1", "TP2", "BE", "SL", "AMBIGUOUS", "TIMEOUT"]);
const MAX_RECS = 1000, MAX_ATTEMPTS = 5, ENGINE_WAIT_SEC = 45 * 60, BAR_WAIT_SEC = 240;
const CLAIM_SEC = 60;                                                    // the GitHub job reports within this; then the lane tries again itself
// A message to try again on a later minute: refused, or taken by a GitHub job that never reported back.
const due = (o, tNow) => Boolean(o) && ((o.state === "RETRY_PENDING" && o.last_tick < tNow) || (o.state === "CLAIMED" && tNow - o.t_claim > CLAIM_SEC));
const stale = (r, which, tNow) => which === "ready" && tNow - r.t_bar_close > (r.fresh_sec || 1200);       // never a stale entry
const json = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const hex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((b) => b.toString(16).padStart(2, "0")).join("");

export class Lane {
  constructor(state, env) {
    this.storage = state.storage;
    this.env = env;
    this.fetch_ = env.fetchImpl || ((...a) => fetch(...a));
    this.sleep = env.sleepImpl || ((ms) => new Promise((r) => setTimeout(r, ms)));
  }

  async get(k, dflt) { const v = await this.storage.get(k); return v === undefined ? dflt : v; }

  async alerts() {
    const u = new URL("data/index.json", this.env.SITE_URL);
    u.searchParams.set("fl", String(Date.now()));                       // past the Pages cache
    const r = await this.fetch_(u.toString(), { headers: { "cache-control": "no-cache" } });
    if (!r.ok) return null;
    const j = await r.json();
    return (j && j.alerts) || null;
  }

  async site() { const a = await this.alerts(); return (a && a.c1) || null; }

  async bars(n) {
    const u = new URL("https://api.twelvedata.com/time_series");
    for (const [k, v] of Object.entries({ symbol: this.env.TD_SYMBOL || "XAU/USD", interval: "15min", outputsize: String(n), timezone: "UTC", order: "ASC", apikey: this.env.TWELVEDATA_API_KEY })) u.searchParams.set(k, v);
    const r = await this.fetch_(u.toString());
    return parseTwelveData(await r.json().catch(() => null));
  }

  async price() {
    const u = new URL("https://api.twelvedata.com/price");
    u.searchParams.set("symbol", this.env.TD_SYMBOL || "XAU/USD");
    u.searchParams.set("apikey", this.env.TWELVEDATA_API_KEY);
    const r = await this.fetch_(u.toString());
    const j = await r.json().catch(() => null);
    const p = j && Number(j.price);
    return Number.isFinite(p) ? p : null;
  }

  // which: "ready" (with the Received button) or "cancel"
  headers(rec, which, msg) {
    const h = { Title: msg.title, Priority: "high", Tags: which === "ready" ? "zap" : "x" };
    if (this.env.SELF_URL && which === "ready" && rec.rid) h.Actions = `http, Received, ${new URL(`ack?r=${rec.rid}&k=${rec.nonce}`, this.env.SELF_URL)}, method=POST, clear=true`;
    return h;
  }

  async send(msg, headers) {
    try {
      const r = await this.fetch_(`https://ntfy.sh/${this.env.FAST_NTFY_TOPIC}`, { method: "POST", headers, body: msg.body });
      return r.status;
    } catch (e) {
      return 0;
    }
  }

  async record(rec) {
    const recs = await this.get("recs", []);
    const i = recs.findIndex((r) => r.key === rec.key);
    if (i >= 0) recs[i] = rec; else recs.push(rec);
    await this.storage.put("recs", recs.slice(-MAX_RECS));
  }

  // tick: the minute this attempt belongs to (a refused message is retried on a LATER minute, never at once after a 429)
  async deliver(rec, which, msg, tick) {
    const o = rec[which];
    o.attempts = (o.attempts || 0) + 1;
    o.last_tick = tick;
    const st = await this.send(msg, this.headers(rec, which, msg));
    const now = Math.floor(Date.now() / 1000);
    o.http = st;
    o.tries = [...(o.tries || []), [now, st]];
    if (st >= 200 && st < 300) { o.state = "SERVER_ACCEPTED"; o.t_server_ack = now; }
    else o.state = o.attempts >= MAX_ATTEMPTS ? "SEND_FAILED" : "RETRY_PENDING";
  }

  // Messages ntfy refused in this minute: start the GitHub job once for all of them. Its answer (204 = started) is recorded.
  // It changes no state: until the job claims them they stay RETRY_PENDING, so a job that never comes costs nothing.
  async viaGitHub(tNow) {
    if (!this.env.GH_DISPATCH_TOKEN || !this.env.REPO) return { step: "github", note: "not configured" };
    const recs = await this.get("recs", []);
    const refused = recs.flatMap((r) => ["ready", "cancel"].filter((w) => r[w] && r[w].state === "RETRY_PENDING" && r[w].last_tick === tNow
      && r[w].gh_tick !== tNow && !stale(r, w, tNow)).map((w) => r[w]));
    if (!refused.length) return { step: "github", note: "nothing refused" };
    let st = 0;
    try { st = await dispatch(this.env, this.fetch_); } catch (e) { st = 0; }
    const now = Math.floor(Date.now() / 1000);
    for (const o of refused) { o.gh_tick = tNow; o.gh_starts = [...(o.gh_starts || []), [now, st]]; }
    await this.storage.put("recs", recs);
    return { step: "github", n: refused.length, http: st };
  }

  // The GitHub job takes every message still waiting. CLAIMED: the lane does not send it until the job reports or CLAIM_SEC passes.
  async claim(tNow) {
    if (this.busy) return { busy: true };
    this.busy = true;
    try {
      const recs = await this.get("recs", []), items = [];
      for (const r of recs) for (const which of ["ready", "cancel"]) {
        const o = r[which], msg = which === "ready" ? r.msg : r.cancel_msg;
        if (!o || !msg || stale(r, which, tNow)) continue;
        if (o.state !== "RETRY_PENDING" && !(o.state === "CLAIMED" && due(o, tNow))) continue;
        o.state = "CLAIMED";
        o.t_claim = tNow;
        o.claim = hex(8);
        o.claims = [...(o.claims || []), o.claim];
        items.push({ key: r.key, which, claim: o.claim, headers: this.headers(r, which, msg), body: msg.body });
      }
      if (items.length) await this.storage.put("recs", recs);
      return { busy: false, items };
    } finally { this.busy = false; }
  }

  // The job's report: [{key, which, claim, tries: [[t, http], ...], done}]. Accepted: SERVER_ACCEPTED, via GitHub. Refused there
  // too and done: back to the lane's own retries. An alert already handed to the website keeps that state; the tries are recorded.
  async sent(items) {
    if (this.busy) return { busy: true };
    this.busy = true;
    try {
      const recs = await this.get("recs", []), results = [];
      for (const it of items) {
        const r = recs.find((x) => x.key === it.key), o = r && ["ready", "cancel"].includes(it.which) ? r[it.which] : null;
        if (!o || !(o.claims || []).includes(it.claim)) { results.push({ key: it.key, state: "UNKNOWN" }); continue; }
        const tries = (Array.isArray(it.tries) ? it.tries : []).slice(0, 4).map((x) => [Math.floor(Number(x[0]) || 0), Math.floor(Number(x[1]) || 0)]);
        o.gh_sends = [...(o.gh_sends || []).filter((x) => x.claim !== it.claim), { claim: it.claim, tries }];
        const ok = tries.find((x) => x[1] >= 200 && x[1] < 300);
        if (ok && ["CLAIMED", "RETRY_PENDING", "SEND_FAILED"].includes(o.state)) {
          Object.assign(o, { state: "SERVER_ACCEPTED", http: ok[1], t_server_ack: ok[0], via: "github" });
        } else if (!ok && it.done && o.state === "CLAIMED" && o.claim === it.claim) {
          o.state = o.attempts >= MAX_ATTEMPTS ? "SEND_FAILED" : "RETRY_PENDING";
        }
        results.push({ key: it.key, state: o.state });
      }
      await this.storage.put("recs", recs);
      return { busy: false, results };
    } finally { this.busy = false; }
  }

  // A test message on the real path (fast-lane workflow, action "test"): "direct" = this lane's own send, "github" = as if ntfy had
  // refused it. Never exported, so it is not in the archived records.
  async testAlert(path, tNow) {
    if (this.busy) return { busy: true };
    this.busy = true;
    try {
      const gh = path === "github", key = `TEST:${path}:${tNow}`;
      const rec = { key, kind: "TEST", id: key, event: "TEST", t_bar_close: tNow, fresh_sec: 600, rid: hex(8), nonce: hex(8), cancel: null, engine: null,
                    ready: gh ? { state: "RETRY_PENDING", attempts: 0, last_tick: tNow } : {},
                    msg: { title: `XAUUSD Quantum FAST (test, ${gh ? "GitHub path" : "direct"})`,
                           body: `TEST from the fast-alert service${gh ? ", sent the way an alert goes when ntfy refuses it" : ""}. This is not a trade signal.` } };
      if (!gh) await this.deliver(rec, "ready", rec.msg, tNow);
      await this.record(rec);
      await this.viaGitHub(tNow);
      return { busy: false, key };
    } finally { this.busy = false; }
  }

  // One minute. tNow in epoch seconds. One tick at a time: a slow tick makes the next one stand down.
  async tick(tNow) {
    if (this.busy) return { t: tNow, did: [], note: "previous tick still running" };
    this.busy = true;
    try { return await this.tick_(tNow); } finally { this.busy = false; }
  }

  async tick_(tNow) {
    const out = { t: tNow, did: [] };
    const boundary = Math.floor(tNow / BAR) * BAR;                     // the latest 15m close
    const done = await this.get("boundary", 0);
    if (done < boundary && tNow - boundary <= BAR_WAIT_SEC) out.did.push(await this.atClose(tNow, boundary));
    else if (done < boundary) await this.storage.put("boundary", boundary);   // too late for this close: the engine has it
    out.did.push(await this.viaGitHub(tNow));                             // before the slower follow-ups: the alert is waiting
    out.did.push(await this.followUp(tNow));
    out.did.push(await this.followSweeps(tNow));
    out.did.push(await this.viaGitHub(tNow));                             // a retry or a CANCEL refused in the follow-ups
    return out;
  }

  async atClose(tNow, boundary) {
    const al = await this.alerts();
    const c1 = al && al.c1 && al.c1.on ? al.c1 : null;
    const wt = al && al.sweeps && al.sweeps.watch;
    const sweepDue = Boolean(wt && wt.levels && wt.bar_t === boundary - BAR);      // the watch is for the bar that just closed
    if (!c1 && !sweepDue) return { step: "close", note: "no alerts.c1 on the site" };
    const seen = await this.get("seen", {});
    const pend = c1 ? (c1.open || []).filter((s) => s.status === "PENDING" && !seen[s.id]) : [];
    if (!pend.length && !sweepDue) { await this.storage.put("boundary", boundary); return { step: "close", note: "no pending setup" }; }
    const since = pend.length ? Math.min(...pend.map((s) => Math.max(s.t_close, c1.t - BAR))) : boundary - BAR;
    const n = Math.min(16, Math.ceil((boundary - since) / BAR) + 2);
    // At most 2 Twelve Data reads a close IN TOTAL, across this minute's tick and the next ones (the counter is stored), so
    // the fast lane adds at most 192 credits a day to the pipeline's 384 on the shared free key (800 a day): it now reads at
    // every close, for the sweeps. The closed bar is final once the vendor has started the next one: if the next bar has not
    // started, one more look 12 s later; if the closed bar is not published yet, the next minute's tick has the second read.
    const rd = await this.get("reads", { b: 0, n: 0 });
    if (rd.b !== boundary) { rd.b = boundary; rd.n = 0; }
    let bars = null;
    while (rd.n < 2) {
      bars = await this.bars(n); rd.n++;
      await this.storage.put("reads", rd);
      const has = (t) => Boolean(bars && bars.some((b) => b.t === t));
      if (has(boundary - BAR) && (has(boundary) || rd.n === 2)) break;
      const published = has(boundary - BAR);
      bars = null;
      if (!published) break;                                          // the next minute reads again
      await this.sleep(12000);
    }
    const tFetch = Math.floor(Date.now() / 1000);
    if (!bars) {
      if (rd.n < 2) return { step: "close", note: "the closed bar is not on Twelve Data yet; next minute" };
      await this.storage.put("boundary", boundary);                   // read budget spent: the website's run has this close
      return { step: "close", note: "the closed bar is not on Twelve Data after 2 reads; the website's run has this close" };
    }
    const evs = [];
    for (const s of pend) {
      const ev = evaluate(s, bars, c1, Math.max(tNow, boundary));
      if (ev.event === "NONE") continue;
      seen[s.id] = ev.event;
      const rec = { key: `${s.id}:${ev.bar_t}`, id: s.id, side: s.dir === 1 ? "BUY" : "SELL", p0: s.p0, event: ev.event, why: ev.why || [],
                    bar_t: ev.bar_t, t_bar_close: ev.bar_t !== undefined ? ev.bar_t + BAR : null, td_close: ev.px, t_fetch: tFetch,
                    t_decide: Math.floor(Date.now() / 1000), snapshot_t: c1.t, engine: null };
      if (ev.event === "READY") {
        const p = ev.plan, off = c1.mt5_offset || 0;
        const nowPx = await this.price(), tPx = Math.floor(Date.now() / 1000);
        const now = nowPx === null ? null : { px: nowPx, age_sec: tPx - (ev.bar_t + BAR) };
        Object.assign(rec, { entry: p.entry, sl: p.sl, tp1: p.tp1, tp2: p.tp2, lot: p.lot, move: ev.move, tier: ev.tier,
          now_px: nowPx, now_t: tPx, dev: now ? round2((nowPx - p.entry) * s.dir) : null, tol: round2(0.30 * Math.abs(p.entry - p.sl)),
          entry_txt: (p.entry + off).toFixed(2), rid: hex(8), nonce: hex(8), ready: {}, cancel: null, fresh_sec: c1.fresh_sec });
        rec.msg = readyText(s, ev, c1, now);
        await this.deliver(rec, "ready", rec.msg, tNow);
      }
      await this.record(rec);
      evs.push([s.id, ev.event]);
    }
    await this.storage.put("seen", seen);
    if (sweepDue) {
      const sw = await this.get("sw_seen", {});
      for (const ev of sweepCheck(wt, bars.find((b) => b.t === wt.bar_t))) {
        if (sw[ev.id]) continue;
        sw[ev.id] = tNow;
        const rec = { key: ev.id, kind: "SWEEP", id: ev.id, event: "SWEEP", side: ev.dir === 1 ? "BUY" : "SELL", bar_t: ev.t,
                      t_bar_close: ev.t_close, ref: ev.ref, ref_tf: ev.ref_tf, ref_kind: ev.ref_kind, wick: ev.wick, close: ev.close,
                      levels: ev.levels, t_fetch: tFetch, t_decide: Math.floor(Date.now() / 1000), watch_t: wt.t, mt5_offset: wt.mt5_offset || 0,
                      rid: hex(8), nonce: hex(8), ready: {}, cancel: null, fresh_sec: 1200, engine: null };
        rec.msg = sweepText(ev, wt);
        await this.deliver(rec, "ready", rec.msg, tNow);
        await this.record(rec);
        evs.push([ev.id, "SWEEP"]);
      }
      const keep = Object.entries(sw).sort((a, b) => b[1] - a[1]).slice(0, 500);
      await this.storage.put("sw_seen", Object.fromEntries(keep));
    }
    await this.storage.put("boundary", boundary);
    return { step: "close", events: evs };
  }

  // A fast sweep against the website's own run: AGREED when its sweep list has the same id; DISAGREED (one CANCEL)
  // when its run has read that bar (its watch has moved past it) and found none; ENGINE_SILENT after 45 minutes.
  async followSweeps(tNow) {
    const recs = await this.get("recs", []);
    const later = (o) => due(o, tNow);
    const open = recs.filter((r) => r.kind === "SWEEP" && ((!r.engine && r.ready && r.ready.state === "SERVER_ACCEPTED") || (r.engine && later(r.cancel))));
    if (!open.length) return { step: "follow-sweeps", note: "nothing open" };
    let sw = null;
    for (const r of open) {
      if (r.engine) { await this.deliver(r, "cancel", r.cancel_msg, tNow); await this.record(r); continue; }
      if (sw === null) { const al = await this.alerts(); sw = (al && al.sweeps) || false; }
      if (!sw) break;
      const ev = (sw.events || []).find((e) => e.id === r.id);
      let verdict = null;
      if (ev) verdict = "AGREED";
      else if (sw.watch && sw.watch.bar_t > r.bar_t) verdict = "DISAGREED";
      else if (tNow - r.t_bar_close > ENGINE_WAIT_SEC) verdict = "ENGINE_SILENT";
      if (!verdict) continue;
      r.engine = { verdict, t_seen: tNow, snapshot_t: sw.t, ref: ev ? ev.ref : null, wick: ev ? ev.wick : null, close: ev ? ev.close : null };
      if (verdict === "DISAGREED") {
        r.cancel = {};
        r.cancel_msg = sweepCancelText(r, { mt5_offset: r.mt5_offset });
        await this.deliver(r, "cancel", r.cancel_msg, tNow);
      }
      await this.record(r);
    }
    return { step: "follow-sweeps", n: open.length };
  }

  // The engine's own result for every READY, resends, and the CANCEL when the engine disagrees.
  async followUp(tNow) {
    const recs = await this.get("recs", []);
    const later = (o) => due(o, tNow);
    const open = recs.filter((r) => r.event === "READY" && (!r.engine || later(r.cancel)) || later(r.ready));
    if (!open.length) return { step: "follow", note: "nothing open" };
    let c1 = null;
    for (const r of open) {
      if (later(r.ready)) {
        if (stale(r, "ready", tNow)) r.ready.state = "SEND_FAILED_STALE";
        else await this.deliver(r, "ready", r.msg, tNow);
        await this.record(r);
        continue;
      }
      if (r.engine && later(r.cancel)) { await this.deliver(r, "cancel", r.cancel_msg, tNow); await this.record(r); continue; }
      if (r.engine || (r.ready && ["RETRY_PENDING", "CLAIMED"].includes(r.ready.state))) continue;   // waiting for a later minute or the job
      c1 = c1 || await this.site();
      if (!c1) break;
      const all = [...(c1.open || []), ...(c1.recent || [])];
      const s = all.find((x) => x.id === r.id);
      const conf = s && s.conf ? s.conf.t : null;
      let verdict = null;
      if (s && conf === r.t_bar_close && ENGINE_DONE.has(s.status)) verdict = "AGREED";
      else if (s && (["INVALIDATED", "REJECTED", "EXPIRED"].includes(s.status) || (conf !== null && conf !== r.t_bar_close))) verdict = "DISAGREED";
      else if (s && s.status === "PENDING" && c1.t >= r.t_bar_close) verdict = "DISAGREED";   // the engine has read that bar (closed before its run) and did not confirm
      else if (tNow - r.t_bar_close > ENGINE_WAIT_SEC) verdict = "ENGINE_SILENT";
      if (!verdict) continue;
      r.engine = { verdict, status: s ? s.status : null, conf_t: conf, conf_px: s && s.conf ? s.conf.px : null, why: s ? s.why : null, t_seen: tNow, snapshot_t: c1.t };
      if (verdict === "DISAGREED" && r.ready && r.ready.state === "SERVER_ACCEPTED") {
        r.cancel = {};
        r.cancel_msg = cancelText({ id: r.id }, r, r.engine);
        await this.deliver(r, "cancel", r.cancel_msg, tNow);
      }
      await this.record(r);
    }
    return { step: "follow", n: open.length };
  }

  // The website's run takes over alerts ntfy has not accepted from this lane. Per key: LANE_ACCEPTED (ntfy accepted the
  // lane's own send: the website sends nothing) or HANDED_OFF (the lane will never send it; the website sends it to this topic). A
  // key the lane never had gets a record too, so a later tick cannot send it. BUSY while a tick runs: a tick holds the
  // records in memory and writes them back, so a handover then could be overwritten; the website asks again. BUSY too
  // while a GitHub job holds one of these alerts (CLAIMED, at most CLAIM_SEC): its report decides.
  async handoff(items, tNow) {
    if (this.busy) return { busy: true };
    this.busy = true;
    try {
      const recs = await this.get("recs", []);
      const sw = await this.get("sw_seen", {});
      const seen = await this.get("seen", {});
      const results = {};
      const held = (r) => r && r.ready && r.ready.state === "CLAIMED";
      if (items.some((it) => { const r = recs.find((x) => x.key === it.key); return held(r) && !due(r.ready, tNow); })) return { busy: true };
      for (const it of items) {
        const key = typeof it.key === "string" ? it.key.slice(0, 80) : "";
        if (!key || results[key]) continue;
        const kind = it.kind === "READY" ? "READY" : "SWEEP";
        let r = recs.find((x) => x.key === key);
        const before = held(r) ? "RETRY_PENDING" : r && r.ready ? r.ready.state || null : null;       // a job that never reported
        if (before === "SERVER_ACCEPTED") { results[key] = { state: "LANE_ACCEPTED", lane: before, attempts: r.ready.attempts || 0 }; continue; }
        if (before === "HANDED_OFF") { results[key] = { state: "HANDED_OFF", lane: r.ready.lane_before || "NONE", attempts: r.ready.attempts || 0 }; continue; }
        if (!r) {
          const t = Number.isFinite(Number(it.t_bar_close)) ? Number(it.t_bar_close) : null;
          r = kind === "SWEEP"
            ? { key, kind: "SWEEP", id: key, event: "SWEEP", t_bar_close: t, handoff_only: true, ready: {}, cancel: null, engine: null }
            : { key, id: Number(key.split(":")[0]), event: "READY", t_bar_close: t, handoff_only: true, ready: {}, cancel: null, engine: null };
          recs.push(r);
          if (kind === "SWEEP") sw[key] = tNow; else seen[r.id] = "READY";
        }
        r.ready = { ...(r.ready || {}), state: "HANDED_OFF", lane_before: before || "NONE", t_handoff: tNow };
        results[key] = { state: "HANDED_OFF", lane: before || "NONE", attempts: r.ready.attempts || 0 };
      }
      await this.storage.put("recs", recs.slice(-MAX_RECS));
      await this.storage.put("sw_seen", sw);
      await this.storage.put("seen", seen);
      return { busy: false, results };
    } finally { this.busy = false; }
  }

  async fetch(req) {
    const url = new URL(req.url);
    if (url.pathname === "/handoff") {
      if (req.method !== "POST") return json({ ok: false }, 405);
      if (!this.env.EXPORT_TOKEN || req.headers.get("authorization") !== `Bearer ${this.env.EXPORT_TOKEN}`) return json({ ok: false }, 401);
      const body = await req.json().catch(() => null);
      const items = body && Array.isArray(body.items) ? body.items.slice(0, 50) : null;
      if (!items) return json({ ok: false, error: "items" }, 400);
      const r = await this.handoff(items, Math.floor(Date.now() / 1000));
      return r.busy ? json({ ok: false, busy: true }, 409) : json({ ok: true, results: r.results });
    }
    if (["/claim", "/sent", "/test"].includes(url.pathname)) {
      if (!this.env.EXPORT_TOKEN || req.headers.get("authorization") !== `Bearer ${this.env.EXPORT_TOKEN}`) return json({ ok: false }, 401);
      const tNow = Math.floor(Date.now() / 1000);
      if (url.pathname === "/test" && req.method === "GET") {               // how a test message went: states, times and answers only
        const r = (await this.get("recs", [])).find((x) => x.kind === "TEST" && x.key === url.searchParams.get("key"));
        return r ? json({ ok: true, key: r.key, t: r.t_bar_close, ready: { ...r.ready, claim: undefined, gh_sends: (r.ready.gh_sends || []).map((x) => x.tries) } }) : json({ ok: false }, 404);
      }
      if (req.method !== "POST") return json({ ok: false }, 405);
      let out;
      if (url.pathname === "/claim") out = await this.claim(tNow);
      else if (url.pathname === "/test") out = await this.testAlert(url.searchParams.get("path") === "github" ? "github" : "direct", tNow);
      else {
        const body = await req.json().catch(() => null);
        const items = body && Array.isArray(body.items) ? body.items.slice(0, 50) : null;
        if (!items) return json({ ok: false, error: "items" }, 400);
        out = await this.sent(items);
      }
      return out.busy ? json({ ok: false, busy: true }, 409) : json({ ok: true, ...out });
    }
    if (url.pathname === "/tick") return json(await this.tick(Number(url.searchParams.get("t")) || Math.floor(Date.now() / 1000)));
    if (url.pathname === "/ack") {
      const recs = await this.get("recs", []);
      const r = recs.find((x) => x.rid && x.rid === url.searchParams.get("r") && x.nonce === url.searchParams.get("k"));
      if (!r) return json({ ok: false }, 404);
      const k = `ack:${r.rid}`;
      if (!(await this.storage.get(k))) await this.storage.put(k, Math.floor(Date.now() / 1000));
      return json({ ok: true, id: r.id });
    }
    if (url.pathname === "/export") {
      if (!this.env.EXPORT_TOKEN || req.headers.get("authorization") !== `Bearer ${this.env.EXPORT_TOKEN}`) return json({ ok: false }, 401);
      const recs = [];
      for (const { nonce, msg, cancel_msg, ...r } of await this.get("recs", [])) {     // no ack secrets in the export
        if (r.kind === "TEST") continue;
        recs.push(r.rid ? { ...r, t_phone_ack: (await this.storage.get(`ack:${r.rid}`)) || null } : r);
      }
      return new Response(recs.map((r) => JSON.stringify(r)).join("\n") + (recs.length ? "\n" : ""), { headers: { "content-type": "application/x-ndjson" } });
    }
    const recs = await this.get("recs", []);
    return json({ service: "xau-fast-lane", enabled: this.env.FAST_ENABLED === "true", boundary: await this.get("boundary", 0),
                  records: recs.length, sweeps: recs.filter((r) => r.kind === "SWEEP").length, last: recs.length ? recs[recs.length - 1].key : null,
                  secrets: { twelvedata: Boolean(this.env.TWELVEDATA_API_KEY), topic: Boolean(this.env.FAST_NTFY_TOPIC),
                             export: Boolean(this.env.EXPORT_TOKEN), self_url: Boolean(this.env.SELF_URL),
                             github: Boolean(this.env.GH_DISPATCH_TOKEN) } });
  }
}

export default {
  async scheduled(event, env, ctx) {
    if (env.FAST_ENABLED !== "true") return;                             // the kill switch
    const when = new Date(event.scheduledTime);
    if (!runSlot(when)) return;                                          // gold shut (same rule as the scheduler)
    const stub = env.LANE.get(env.LANE.idFromName("lane"));
    ctx.waitUntil(stub.fetch(`https://lane/tick?t=${Math.floor(event.scheduledTime / 1000)}`));
  },
  async fetch(req, env) {
    const url = new URL(req.url);
    if (!["/", "/health", "/ack", "/export", "/handoff", "/claim", "/sent", "/test"].includes(url.pathname)) return json({ ok: false }, 404);
    const stub = env.LANE.get(env.LANE.idFromName("lane"));
    return stub.fetch(req);
  },
};
