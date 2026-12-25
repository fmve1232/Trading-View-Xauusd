/* XAUUSD Quantum -- front-end. Renders the JSON the pipeline publishes; decides nothing itself. */
"use strict";

const TFS = ["5m", "15m", "30m", "1h", "4h"];
const $ = (s) => document.querySelector(s);
// a phone (index.html: a touch screen whose short side is under 600 px): the web layout drawn 1200 px wide with the phone
// sizes (style.css html.phone, operator 2026-12-14); TOUCH: a finger, not a mouse, drives the chart
const PHONE = document.documentElement.classList.contains("phone");
const TOUCH = (() => { try { return matchMedia("(pointer: coarse)").matches; } catch (e) { return false; } })();
const store = {
  get(k, d) { try { const v = localStorage.getItem("q5." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("q5." + k, JSON.stringify(v)); } catch (e) { /* private mode */ } },
};
const S = {
  tf: (() => { if (!store.get("tf15_v1", false)) { store.set("tf", "15m"); store.set("tf15_v1", true); } return store.get("tf", "15m"); })(),   // 15m by default (operator, Oct 2026)
  data: null,
  index: null,
  mt5: store.get("mt5", 0),
  tz: store.get("tz", "local"),
  account: store.get("account", null),
  riskPct: store.get("risk_pct", null),
  cfRisk: store.get("cf_risk", null),       // the confirmation card's risk % (default: the phone plan's budget; display only)
  costProfile: store.get("cost_profile", "engine"),
  costCustom: store.get("cost_custom", null),
  hcp: store.get("hc_profile", { key: "A", tp: 10, sl: 10, lot: 0.5 }),   // high-confidence panel: profile and lot
  spec: store.get("contract_spec", null),                                  // the viewer's MT5 symbol specification
  yt: (() => { const v = store.get("your_trade", null); return v && v.sl > 0 && v.tp > 0 && v.lot > 0 ? v : { sl: 500, tp: 1000, lot: 0.5 }; })(),   // the operator's trade (1 Nov 2026): -$10 / +$20 of price
  todayR: store.get("today_r", null),
  vp: store.get("vp", "this_week"),                                       // validation period on the plan-alerts card
  capR: store.get("cap_r", null),
  tab: store.get("tab", "overview"),
  btArm: "treatment",
  toggles: store.get("toggles", { ema: true, vwap: true, bb: false, levels: true, zones: true, sr: false, signals: true, structure: true, sweeps: false, plan: true, cone: true, vp: false, h2: true }),
};

/* ---------- formatting ---------- */
const isNum = (x) => typeof x === "number" && isFinite(x);
const f = (x, d = 2) => (isNum(x) ? x.toFixed(d) : "—");
const fs = (x, d = 2) => (isNum(x) ? (x > 0 ? "+" : "") + x.toFixed(d) : "—");
// Pine int(): toward zero. 1e-9 absorbs binary noise (29.999999999999996 is 30), which Pine's own int() keeps.
const ti = (x) => (isNum(x) ? String(Math.trunc(x + (x >= 0 ? 1e-9 : -1e-9))) : "—");
const pct = (x, d = 0) => (isNum(x) ? x.toFixed(d) + "%" : "—");
// A statistic over zero observations is the engine's placeholder (analog.default_outputs), not a measurement.
const pctN = (x, n, d = 0) => (n > 0 ? pct(x, d) : "—");
const px = (x) => (isNum(x) ? (x + Number(S.mt5 || 0)).toFixed(2) : "—");
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
// A malformed system locale (e.g. "en-US@posix") makes Intl throw; fall back to en-US.
const LOCALE = (() => { const l = (navigator.language || "en-US").split("@")[0]; try { new Intl.DateTimeFormat(l); return l; } catch (e) { return "en-US"; } })();
// "MT5" = the MT5 server clock most prop-firm brokers use: New York + 7 h (UTC+2 in winter, UTC+3 in summer), so the
// site's candle times match the MT5 chart's. Intl has no such zone: format New York time 7 h later.
const tzShift = (opt) => { if (S.tz === "MT5") { opt.timeZone = "America/New_York"; return 7 * 3600; } if (S.tz !== "local") opt.timeZone = S.tz; return 0; };
function tfmt(epochSec, withDate = true) {
  const opt = { hour: "2-digit", minute: "2-digit", hour12: false };
  if (withDate) Object.assign(opt, { month: "short", day: "2-digit" });
  const sh = tzShift(opt);
  return new Intl.DateTimeFormat(LOCALE, opt).format(new Date((epochSec + sh) * 1000));
}
const ago = (iso) => {
  const m = (Date.now() - new Date(iso).getTime()) / 60000;
  if (!isFinite(m)) return "—";
  if (m < 1) return "just now";
  if (m < 60) return Math.round(m) + " min ago";
  if (m < 1440) return (m / 60).toFixed(1) + " h ago";
  return (m / 1440).toFixed(1) + " d ago";
};
const kv = (rows) => `<div class="kv">${rows.map(([k, v]) => `<div>${k}</div><div>${v}</div>`).join("")}</div>`;
const card = (title, body, extra = "") => `<div class="card"><div class="hd"><h3>${title}</h3>${extra}</div><div class="bd">${body}</div></div>`;
const pill = (txt, cls = "") => `<span class="pill ${cls}">${esc(txt)}</span>`;
const dirCls = (x) => (x > 0 ? "bull" : x < 0 ? "bear" : "");

/* ---------- theme / controls ---------- */
function applyTheme(t) {
  if (t) document.documentElement.setAttribute("data-theme", t); else document.documentElement.removeAttribute("data-theme");
}
applyTheme(store.get("theme", null));
// header height -> CSS, so the sticky decision column starts just under it
const setHdr = () => { const h = document.querySelector("header.top"); if (h) document.documentElement.style.setProperty("--hdr-h", h.offsetHeight + "px"); };
new ResizeObserver(setHdr).observe(document.querySelector("header.top")); setHdr();
$("#theme").onclick = () => {
  const cur = document.documentElement.getAttribute("data-theme") || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  const nx = cur === "light" ? "dark" : "light";
  store.set("theme", nx); applyTheme(nx); rebuildCharts();
};
$("#mt5").value = S.mt5;
$("#mt5").oninput = (e) => { S.mt5 = Number(e.target.value) || 0; store.set("mt5", S.mt5); renderSide(); };
$("#tz").value = S.tz;
$("#tz").onchange = (e) => { S.tz = e.target.value; store.set("tz", S.tz); rebuildCharts(); renderAll(); };
$("#tf-tabs").innerHTML = TFS.map((t) => `<button data-tf="${t}">${t}</button>`).join("");
$("#tf-tabs").onclick = (e) => { const t = e.target.dataset.tf; if (t) { S.tf = t; store.set("tf", t); load(); fpSoon(); } };
$("#tabs").onclick = (e) => { const t = e.target.dataset.tab; if (t) showTab(t); };
function showTab(t) {
  S.tab = t; store.set("tab", t);
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === t));
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("hidden", s.id !== "tab-" + t));
  if (t === "backtest") setTimeout(renderEquity, 0);
}
const TOGGLES = [["dash", "Dashboard"], ["ema", "EMA 20/100/200"], ["vwap", "VWAP D/W/M"], ["bb", "Bollinger"], ["levels", "Levels"], ["h4lv", "4H H/L"], ["zones", "OB / FVG"],
  ["sr", "S/R"], ["vp", "Value area"], ["signals", "Signals"], ["structure", "BOS / CHoCH"], ["sweeps", "Sweeps"], ["plan", "Plan"], ["cone", "Vol cone"], ["h2", "H2 signals"], ["h3", "H3 signals"],
  ["delta", "Δ volume"], ["sess", "Sessions"], ["panel", "Watchlist"], ["focus", "⛶ Focus"]];
if (S.toggles.h2 === undefined) S.toggles.h2 = true;   // added after viewers saved their toggles
if (S.toggles.panel === undefined) S.toggles.panel = true;   // the right panel (operator 2026-12-09), shown by default
if (S.toggles.h3 === undefined) S.toggles.h3 = true;
if (S.toggles.h4lv === undefined) S.toggles.h4lv = true;   // the last 4h candle's high / low (operator 2026-12-17), on by default
// tv-layout (operator 27 Nov 2026): the TradingView chart as sent: dashboard table over the chart, Bollinger ±2σ,
// numbered S/R, per-bar volume delta and the session backgrounds on by default once (each stays a toggle)
if (!store.get("tv_v1", false)) { Object.assign(S.toggles, { dash: true, bb: true, sr: true, delta: true, sess: true }); store.set("toggles", S.toggles); store.set("tv_v1", true); }
// v-labels (Oct 2026): sweeps and structure labels on by default once, now that they are readable labels
if (!store.get("labels_v1", false)) { S.toggles.sweeps = true; S.toggles.structure = true; store.set("toggles", S.toggles); store.set("labels_v1", true); }
// each toggle carries the colour / line style of what it draws, so the buttons are also the chart key
const SWATCH = { ema: [["--ov-ema20", "solid"], ["--ov-ema100", "solid"], ["--ov-ema200", "thick"]], vwap: [["--ov-vwap", "thick"], ["--ov-vwap", "dash"]],
  bb: [["--ov-band", "solid"]], levels: [["--muted", "dot"], ["--dim", "dash"]], vp: [["--text", "dot"]], cone: [["--dim", "dash"]],
  zones: [["--ob", "box"], ["--fvg", "box"]], sweeps: [["#d55181", "dotc"]], h2: [["#9b6dff", "dotc"]], h3: [["#0f9fb3", "dotc"]],
  sess: [["#26a69a", "box"], ["#ffb300", "box"], ["#5b8cff", "box"]], sr: [["--bear", "dot"], ["--bull", "dot"]], h4lv: [["--lvl-4h", "dotb"]] };
const sw = (k) => (SWATCH[k] || []).map(([c, st]) => `<i class="sw ${st}" style="--c:${c.startsWith("--") ? `var(${c})` : c}"></i>`).join("");
$("#toolbar").innerHTML = TOGGLES.map(([k, l]) => `<span class="toggle ${S.toggles[k] ? "on" : ""}" data-k="${k}">${sw(k)}${l}</span>`).join("") +
  `<button class="toggle fit" type="button" data-act="fit" title="Fit the latest bars to the screen and re-enable auto price scale">⤢ Fit</button>`;
$("#toolbar").onclick = (e) => {
  const btn = e.target.closest("[data-k], [data-act]"); if (!btn) return;
  if (btn.dataset.act === "fit") { fitView(); return; }
  const k = btn.dataset.k; if (!k) return;
  S.toggles[k] = !S.toggles[k]; store.set("toggles", S.toggles);
  btn.classList.toggle("on", S.toggles[k]); renderChart();
  if (k === "dash") placeDash();
  if (k === "plan") renderPlanStrip();
  if (k === "panel") showRPanel();
  if (k === "focus") { applyFocus(); placeDash(); }
};
applyFocus();                                        // Focus as last chosen (function applyFocus, by the right panel code)
// the Performance heading folds its grid (one listener on the panel: the panel's HTML is rewritten on every render)
{
  const flipPerf = (h) => { const open = h.classList.contains("collapsed"); foldSave("perf", open); h.classList.toggle("collapsed", !open);
    h.setAttribute("aria-expanded", String(open)); const g = $("#rp-perf"); if (g) g.hidden = !open; };
  const top = $("#rp-top");
  if (top) {
    top.addEventListener("click", (e) => { const h = e.target.closest(".rp-fold"); if (h) flipPerf(h); });
    top.addEventListener("keydown", (e) => { const h = e.target.closest(".rp-fold"); if (h && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); flipPerf(h); } });
  }
}

/* ---------- data ---------- */
async function getJSON(u) {
  const r = await fetch(u + (u.includes("?") ? "&" : "?") + "v=" + Date.now(), { cache: "no-store" });
  if (!r.ok) throw new Error(u + " -> HTTP " + r.status);
  const txt = await r.text();
  try { return JSON.parse(txt); } catch (e) {
    // A file written with a bare NaN / Infinity (Python's json default) is not JSON; read those as null rather than
    // losing the whole file (index.json's alerts block was unreadable on days with nothing decided, found 2026-11-07).
    return JSON.parse(txt.replace(/([:,\[]\s*)-?(?:NaN|Infinity)(?=\s*[,\]}])/g, "$1null"));   // no look-behind: old Safari
  }
}
async function load() {
  document.querySelectorAll("#tf-tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tf === S.tf));
  try {
    S.index = await getJSON("data/index.json");
  } catch (e) { S.index = null; }
  try {
    S.data = await getJSON(`data/${S.tf}.json`);
  } catch (e) {
    S.data = null;
    $("#banners").innerHTML = `<div class="banner error">No data for ${esc(S.tf)} yet (${esc(e.message)}). The pipeline publishes it on its next run.</div>`;
    try { renderBbg(); } catch (e2) { console.error(e2); }        // every section then says UNAVAILABLE
    return;
  }
  renderAll();
  fpSoon();                                                   // the footprint strip on this timeframe's own candles
  loadEvents();
  loadMacroPanel();
  loadReference();
  loadMt5();
  pollLive();
  startStream().then(fpSoon);
}
setInterval(async () => {
  try {
    const ix = await getJSON("data/index.json");
    if (!S.index || ix.generated_utc !== S.index.generated_utc) load();
    else {
      renderHeader();
      // a side file that failed to load (a dropped request, or read while Pages was switching to a new build) is
      // fetched again here, so the right panel's watchlist, volume, performance and news return within 20 s instead
      // of staying empty until the next engine run (operator's phone, 2026-12-09 12:01 UTC)
      if (S.data && !S.macroPanel) loadMacroPanel();
      if (S.data && !S.events) loadEvents();
    }
  } catch (e) { /* offline: keep what we have */ }
}, 20000);   // a new engine run is picked up within 20 s of being published, without a page reload

/* ---------- live spot ticker (DISPLAY ONLY: the engine never reads it) ---------- */
const LIVE_URL = "https://api.gold-api.com/price/XAU";
const LIVE_TITLE = "Live spot from gold-api.com, read by your browser. DISPLAY ONLY: the engine never uses it; signals come from closed bars.";
const LIVE = { px: null, t: null, err: "" };
// Spot gold is shut from Friday 17:00 to Sunday 18:00 New York, and 17:00-18:00 Monday to
// Thursday: the same rule as the pipeline's sources.gold_shut (web.4).
// Exchange holidays: a copy of quantum/holidays.py CLOSED (tests/test_holidays.py keeps them equal).
const HOLIDAYS = [["2026-12-24T18:45Z", "2026-12-27T23:00Z"], ["2026-12-31T22:00Z", "2027-01-03T23:00Z"], ["2027-03-25T21:00Z", "2027-03-28T22:00Z"]];
function marketClosed(d) {
  if (HOLIDAYS.some(([a, b]) => d >= new Date(a) && d < new Date(b))) return true;
  const ny = new Date(d.toLocaleString("en-US", { timeZone: "America/New_York" }));
  const dow = ny.getDay(), h = ny.getHours();
  return dow === 6 || (dow === 5 && h >= 17) || (dow === 0 && h < 18) || (dow >= 1 && dow <= 4 && h === 17);
}
let LIVE_FAILS = 0;
async function pollLive() {
  if (document.hidden || streaming()) return;
  if (LIVE_FAILS && Date.now() < (LIVE.next || 0)) return;            // backing off after errors
  try {
    const r = await fetch(LIVE_URL, { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const j = await r.json();
    const p = Number(j && j.price);
    const ts = j && j.updatedAt ? Date.parse(j.updatedAt) : NaN;
    const ref = S.data && S.data.dashboard ? S.data.dashboard.close : null;
    if (!isNum(p) || p <= 0) throw new Error("no price in the response");
    // a feed glitch must not look like a market move: reject anything >5% from the engine's last close
    if (isNum(ref) && Math.abs(p / ref - 1) > 0.05) throw new Error(`rejected ${p.toFixed(2)} (more than 5% from the engine close ${ref.toFixed(2)})`);
    Object.assign(LIVE, { px: p, t: isFinite(ts) ? ts : Date.now(), err: "", src: "gold-api", rx: Date.now() });
    LIVE_FAILS = 0;
  } catch (e) { LIVE.err = (e && e.message) || "unavailable"; LIVE_FAILS++; LIVE.next = Date.now() + Math.min(5000 * 2 ** LIVE_FAILS, 120000); }
  renderLive();
}
function renderLive() {
  const chip = $("#chip-live"); if (!chip) return;
  chip.classList.remove("ok", "stale", "bad");
  if (LIVE.px === null) {
    $("#live").textContent = "unavailable"; $("#live-meta").textContent = "";
    chip.classList.add("bad"); chip.title = LIVE_TITLE + (LIVE.err ? " Last error: " + LIVE.err : ""); return;
  }
  const ageMin = (Date.now() - LIVE.t) / 60000;
  const ref = S.data && S.data.dashboard ? S.data.dashboard.close : null;
  const closed = marketClosed(new Date());
  $("#live").textContent = LIVE.px.toFixed(2);
  const src = LIVE.src === "stream" && streaming() ? "stream" : "gold-api";
  const age = src === "stream" ? (ageMin < 1 ? Math.max(0, Math.round(ageMin * 60)) + " s" : Math.round(ageMin) + " min") : (ageMin < 1 ? "<1 min" : Math.round(ageMin) + " min");
  $("#live-meta").textContent = closed ? "market closed · last quote" : `${src} · ${age}${isNum(ref) ? " · Δ " + fs(LIVE.px - ref, 2) + " vs last bar" : ""}`;
  chip.classList.add(!closed && !LIVE.err && ageMin < 10 ? "ok" : "stale");
  try { renderQuote(); renderBrief(); } catch (e) { console.error(e); }
  if (!S.bbT || Date.now() - S.bbT > 1000) { try { renderBbg(); } catch (e) { console.error(e); } }   // the live price, at most once a second
  if (!S.paT || Date.now() - S.paT > 2000) { S.paT = Date.now(); try { renderPlanAlerts(); } catch (e) { console.error(e); } }   // open plans' live P/L, at most every 2 s
  chip.title = (src === "stream" ? "Streaming ticks (Finnhub via the relay), at most 4 updates a second. DISPLAY ONLY: the engine never uses them; signals come from closed bars." : LIVE_TITLE) +
    (STREAM.url ? ` Stream: ${STREAM.status || "—"}.` : "") + (closed ? " The market is closed (Friday 17:00 to Sunday 18:00 New York, and the daily 17:00-18:00 break): the feed repeats the last quote with a fresh timestamp." : "") +
    ` Price as of ${new Date(LIVE.t).toUTCString()}.` + (LIVE.err ? " Last refresh failed: " + LIVE.err : "");
  renderGuard();
}
// Every 5 s while the tab is visible, the market is open and the tick stream is not delivering
// (the stream, when it works, sends up to 4 ticks a second). Errors back off to 2 minutes.
setInterval(() => { if (!marketClosed(new Date()) || LIVE.px === null) pollLive(); }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) pollLive(); });

/* ---------- streaming ticks via the relay (DISPLAY ONLY; never read by the engine) ---------- */
// data/stream.json carries the relay address (repository variable STREAM_URL). Without it, or
// while the stream is down, the chip falls back to the 60 s gold-api poll above.
const STREAM = { url: "", ws: null, status: "", rx: 0, retry: 2000, bar: null, mbars: [] };
async function startStream() {
  let cfg = null;
  try { cfg = await getJSON("data/stream.json"); } catch (e) { return; }
  const u = String((cfg && cfg.url) || "").trim();
  if (!/^wss:\/\/[^\s"'<>]+$/.test(u) || STREAM.url === u) return;
  STREAM.url = u; connectStream();
}
function connectStream() {
  let ws;
  try { ws = new WebSocket(STREAM.url); } catch (e) { STREAM.status = "cannot connect"; renderLive(); return; }
  STREAM.ws = ws; STREAM.status = "connecting";
  ws.onopen = () => { STREAM.retry = 2000; };
  ws.onmessage = (ev) => {
    let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
    if (m.type === "hello" || m.type === "status") { STREAM.status = String(m.status || "").slice(0, 80); if (m.last) onTick(m.last, true); if (m.mhist) addHist(m.mhist); if (m.macro) onMacro(m.macro); if (Array.isArray(m.bars)) { STREAM.mbars = m.bars.map((x) => x.slice()); replayBars(); } renderLive(); }
    if (m.type === "hello") { FP.hello = true; onFp(m.fp || null, true, "pc"); onFp(m.fpc || null, true, "cloud"); onFp(m.fpt || null, true, "ct"); }   // the tick footprints (display only)
    else if (m.type === "fp") onFp(m, false, "pc");
    else if (m.type === "fpc") onFp(m, false, "cloud");
    else if (m.type === "fpt") onFp(m, false, "ct");
    else if (m.type === "macro") onMacro(m.q);
    else if (m.type === "tick") onTick(m, false);
  };
  ws.onclose = () => {
    STREAM.ws = null; STREAM.status = "disconnected"; renderLive();
    setTimeout(connectStream, STREAM.retry); STREAM.retry = Math.min(STREAM.retry * 2, 60000);
  };
}
const streaming = () => STREAM.ws && Date.now() - STREAM.rx < 90000;
function onTick(k, replay) {
  const p = Number(k.p), t = Number(k.t);
  if (!isNum(p) || p <= 0 || !isNum(t)) return;
  const ref = S.data && S.data.dashboard ? S.data.dashboard.close : null;
  if (isNum(ref) && Math.abs(p / ref - 1) > 0.05) { STREAM.status = `rejected ${p.toFixed(2)} (>5% from the engine close)`; renderLive(); return; }
  if (!replay) STREAM.rx = Date.now();
  Object.assign(LIVE, { px: p, t, err: "", src: "stream", rx: Date.now() });
  if (!replay) { foldTick(STREAM.mbars, t, p, Number(k.h), Number(k.l)); updateLiveBar({ p, t, h: Number(k.h), l: Number(k.l) }); }
  renderLive();
}
// Per-minute OHLC of the relay's gold feed (OANDA:XAU_USD, TradingView's own symbol): the relay's 4-hour history from its
// hello, then every tick. A page opened or reloaded mid-bar rebuilds from it every candle the engine has not closed yet,
// a spike included, instead of the last run's partial bar (operator 2026-12-01). Same fold as relay/worker.js foldMinute.
function foldTick(a, t, p, h, l) {
  const m = Math.floor(t / 60000) * 60000, last = a[a.length - 1];
  const hi = Math.max(p, isNum(h) ? h : p), lo = Math.min(p, isNum(l) ? l : p);
  if (last && last[0] === m) { last[2] = Math.max(last[2], hi); last[3] = Math.min(last[3], lo); last[4] = p; }
  else if (!last || m > last[0]) a.push([m, p, hi, lo, p]);
  while (a.length && a[0][0] < a[a.length - 1][0] - 4 * 3600e3) a.shift();
}
// The provisional candles from the minute bars: only periods after the engine's last closed bar (closed bars are never
// touched); the run's own forming bar keeps its open and widens to both feeds' extremes. Display only.
function replayBars() {
  const mb = STREAM.mbars; if (!C || !S.data || !mb || !mb.length) return;
  const D = S.data, tf = D.meta.tf_sec, ts = D.chart.t, lastClosed = ts[ts.length - 1];
  const ref = D.dashboard ? D.dashboard.close : null, agg = new Map();
  for (const [m, o, h, l, c] of mb) {
    if (![o, h, l, c].every(isNum) || (isNum(ref) && [o, h, l, c].some((x) => Math.abs(x / ref - 1) > 0.05))) continue;   // the tick rule
    const t = Math.floor(m / 1000 / tf) * tf;
    if (t <= lastClosed) continue;
    const b = agg.get(t);
    if (!b) agg.set(t, { time: t, open: o, high: h, low: l, close: c });
    else { b.high = Math.max(b.high, h); b.low = Math.min(b.low, l); b.close = c; }
  }
  if (!agg.size) return;
  const fb = D.meta.forming, fbar = fb && agg.get(fb.t);
  if (fbar) { fbar.open = fb.o; fbar.high = Math.max(fbar.high, fb.h); fbar.low = Math.min(fbar.low, fb.l); }
  const list = [...agg.values()].sort((x, y) => x.time - y.time);
  for (const b of list) {
    try { C.candles.update({ ...b, ...provColors(b) }); } catch (e) { continue; }   // older than the series end
    liveIndicators(b);
  }
  const cur = list[list.length - 1];
  if (!STREAM.bar || STREAM.bar.time % tf !== 0 || STREAM.bar.time <= cur.time) STREAM.bar = { ...cur };   // a timeframe switch included
  if (C.labels && (C.labels.lastT === null || cur.time > C.labels.lastT)) C.labels.set({ lastT: cur.time });
}
// Per tick, on the FORMING candle only (closed bars are never touched), the values that are exact
// arithmetic on the live price: EMA_t = EMA_{t-1} + 2/(N+1) (price - EMA_{t-1}) from the last closed EMA,
// and the current day's high / low when the live candle breaks them (same trading day only).
// Signals, scores and the decision stay on closed bars: recomputing them per tick would show signals
// that can disappear before the bar closes (repainting).
function liveIndicators(b) {
  const D = S.data; if (!C || !D) return;
  const ch = D.chart, n = ch.t.length, last = ch.t[n - 1];
  if (!(b.time > last)) return;
  const ends = (C.labels && C.labels.ends) || [];
  for (const [k, N] of [["ema20", 20], ["ema100", 100], ["ema200", 200]]) {
    const e = ch[k][n - 1]; if (!S.toggles.ema || !isNum(e)) continue;
    const v = e + (2 / (N + 1)) * (b.close - e);
    try { C.L[k].update({ time: b.time, value: v }); } catch (err) { /* older than the series end */ }
    const tag = ends.find((x) => x.key === k); if (tag) tag.price = v;
  }
  const day = (x) => new Date((x + 7 * 3600) * 1000).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  if (C.labels && day(b.time) === day(last)) {
    for (const g of C.labels.segs) {
      // the label may carry a merged tag ("▲ BUY · CDH"): match the level's own name at its end
      if (/(^|\s)CDH$/.test(g.name) && b.high > g.price) g.price = b.high;
      if (/(^|\s)CDL$/.test(g.name) && b.low < g.price) g.price = b.low;
    }
  }
  C.labels.req && C.labels.req();
}
// Bars the engine has not closed yet (the run's forming bar, the live stream's bars) in the chart's own up / down colours,
// as on TradingView (operator 2026-12-01: "last few candles are grey ... please fix it"); a little translucent, so they
// still read as provisional. Signals, scores and the decision stay on closed bars only.
function provColors(b) {
  const c = css(b.close >= b.open ? "--candle-up" : "--candle-dn");
  return { color: c + "cc", wickColor: c, borderColor: c };
}
// The forming candle only: bars the engine has closed are never touched.
function updateLiveBar(k) {
  if (!C || !S.data) return;
  const D = S.data, tf = D.meta.tf_sec, ts = D.chart.t, lastClosed = ts[ts.length - 1];
  const open = Math.floor(k.t / 1000 / tf) * tf;
  if (open <= lastClosed) return;
  let b = STREAM.bar && STREAM.bar.time === open ? STREAM.bar : null;
  if (!b) {
    const fb = D.meta.forming;
    b = fb && fb.t === open ? { time: open, open: fb.o, high: fb.h, low: fb.l, close: fb.c } : { time: open, open: k.p, high: k.p, low: k.p, close: k.p };
  }
  b.high = Math.max(b.high, isNum(k.h) ? k.h : k.p); b.low = Math.min(b.low, isNum(k.l) ? k.l : k.p); b.close = k.p;
  STREAM.bar = b;
  applyLiveBar();
}
function applyLiveBar(lastTime) {
  const b = STREAM.bar; if (!C || !b) return;
  if (isNum(lastTime) && b.time < lastTime) return;           // an engine update has moved past it
  try { C.candles.update({ ...b, ...provColors(b) }); } catch (e) { /* older than the series end */ }
  if (C.labels && (C.labels.lastT === null || b.time > C.labels.lastT)) C.labels.set({ lastT: b.time });   // levels reach the live candle
  liveIndicators(b);
}

/* ---------- reference prices (DISPLAY AND VALIDATION ONLY; quantum/reference.py) ---------- */
// Each provider is shown as it reported itself: raw values, its own timestamp precision and
// status. A divergence is shown with both raw prices; neither is replaced or reconciled.
async function loadReference() {
  try { S.ref = await getJSON("data/reference.json"); } catch (e) { S.ref = null; }
  renderReference();
}
const REF_CLS = { CONSISTENT: "bull", MINOR_DIVERGENCE: "", SIGNIFICANT_DIVERGENCE: "warn", CRITICAL_DIVERGENCE: "bear", UNAVAILABLE: "" };
const nsAgo = (ns) => (isNum(ns) ? ago(new Date(ns / 1e6).toISOString()) : "—");
function renderReference() {
  const R = S.ref, el = $("#refs"), st = $("#ref-state"); if (!el) return;
  if (!R || !Array.isArray(R.observations)) {
    el.innerHTML = '<span class="muted">No reference file yet; it appears after the next pipeline run.</span>';
    st.textContent = "—"; st.className = "pill"; return;
  }
  const b = R.bar_divergence_1h || {}, lv = R.live_divergence;
  const worst = [b.status, lv && lv.status].includes("CRITICAL_DIVERGENCE") ? "CRITICAL_DIVERGENCE"
    : [b.status, lv && lv.status].includes("SIGNIFICANT_DIVERGENCE") ? "SIGNIFICANT_DIVERGENCE" : b.n ? b.status : lv ? lv.status : "UNAVAILABLE";
  st.textContent = worst.replace("_DIVERGENCE", "").replace("_", " "); st.className = "pill " + (REF_CLS[worst] || "");
  const rows = R.observations.map((o) => `<tr><td>${esc(o.provider_id)}<div class="dim">${esc(String(o.market_type).replace(/_/g, " ").toLowerCase())}</div></td>
    <td>${o.bid !== null && o.ask !== null ? `${f(o.bid)} / ${f(o.ask)}<div class="dim">spread ${f(o.spread, 2)}</div>` : isNum(o.mid) ? f(o.mid) + '<div class="dim">mid only</div>' : "—"}</td>
    <td>${esc(o.status)}<div class="dim">${esc(o.quality)} · ${esc(o.timestamp_precision)}${isNum(o.latency_ms) ? " · age " + f(o.latency_ms / 1000, 1) + " s at receipt" : ""}</div></td></tr>
    ${o.note ? `<tr><td colspan="3" class="dim" style="white-space:normal">${esc(o.note)}</td></tr>` : ""}`).join("");
  const bars = b.n ? kv([
    ["Same 1h bar vs " + esc(R.primary.replace("twelvedata:", "Twelve Data ")), `${fs(b.diff, 2)} (${fs(b.diff_pct, 3)}%) · ${esc(b.status)}`],
    ["Over " + b.n + " bars: median / p95 |Δ| / max", `${fs(b.median_diff, 2)} / ${f(b.p95_abs_diff, 2)} / ${f(b.max_abs_diff, 2)}`],
    ["Robust z of the last bar", isNum(b.robust_z) ? f(b.robust_z, 1) : "—"],
    ["Observed spread median / p90", `${f(b.spread_median, 2)} / ${f(b.spread_p90, 2)}`],
    ["Primary inside the reference spread", f(b.inside_spread_pct, 0) + "% of bars"]])
    : `<p class="muted">Bar comparison unavailable${b.note ? ": " + esc(b.note) : ""}.</p>`;
  const live = lv ? kv([[`${esc(lv.a)} vs ${esc(lv.b)} now`, `${fs(lv.diff, 2)} (${fs(lv.diff_pct, 3)}%) · ${esc(lv.status)}${isNum(lv.source_time_gap_ms) ? " · Δt " + f(lv.source_time_gap_ms / 1000, 1) + " s" : ""}`]]) : "";
  el.innerHTML = `<table class="t"><tr><th>Source</th><th>Bid / ask</th><th>Status</th></tr>${rows}</table>${bars}${live}
    <p class="note">Checked ${nsAgo(R.generated_ts_ns)}. Bands (fixed, not fitted): &lt;${R.thresholds_pct.CONSISTENT}% consistent, &lt;${R.thresholds_pct.MINOR_DIVERGENCE}% minor, &lt;${R.thresholds_pct.SIGNIFICANT_DIVERGENCE}% significant, otherwise critical. The engine never reads these prices.</p>`;
}

/* ---------- the operator's MT5 broker feed via MetaApi (DISPLAY AND VALIDATION ONLY; quantum/mt5.py) ---------- */
async function loadMt5() {
  try { S.mt5feed = await getJSON("data/mt5.json"); } catch (e) { S.mt5feed = null; }
  renderMt5();
}
function renderMt5() {
  const X = S.mt5feed, el = $("#mt5feed"), st = $("#mt5-state"); if (!el) return;
  // Hidden until a MetaApi account is actually connected (MetaApi bills per account-hour,
  // so most viewers will never connect one); nothing empty or broken is shown.
  const card = $("#mt5-card"); if (card) card.style.display = X && X.status === "OK" ? "" : "none";
  if (!X) { el.innerHTML = '<span class="muted">No MT5 file yet; it appears after the next pipeline run.</span>'; st.textContent = "—"; st.className = "pill"; return; }
  $("#mt5-sym").textContent = X.symbol ? "(" + X.symbol + (X.broker && X.broker.server ? " · " + X.broker.server : "") + ")" : "";
  st.textContent = X.status; st.className = "pill " + (X.status === "OK" ? "bull" : X.status === "UNAVAILABLE" ? "" : "warn");
  if (X.status !== "OK") { el.innerHTML = `<p class="muted">${esc(X.note || "unavailable")}</p>`; return; }
  const k = X.tick || {}, h = (X.candles || {})["1h"] || {};
  const vs = Object.entries(X.vs_primary || {}).filter(([, v]) => v && v.n).map(([tf, v]) =>
    [`Same ${tf} bar: engine − MT5`, `${fs(v.diff, 2)} (${fs(v.diff_pct, 3)}%) · ${esc(v.status)} · median ${fs(v.median_diff, 2)} over ${v.n}`]);
  const fp = X.footprint || {}, lv = (fp.levels || []);
  const near = lv.slice().sort((a, b) => Math.abs(a.price - (k.mid || 0)) - Math.abs(b.price - (k.mid || 0))).slice(0, 14).sort((a, b) => b.price - a.price);
  const mx = Math.max(1, ...near.map((r) => r.buy + r.sell));
  const fpRows = near.map((r) => `<tr><td>${f(r.price, 2)}${r.price === fp.poc ? ' <span class="dim">POC</span>' : ""}</td><td class="bull">${f(r.buy, 0)}</td><td class="bear">${f(r.sell, 0)}</td>
    <td class="${r.delta >= 0 ? "bull" : "bear"}">${fs(r.delta, 0)}</td><td style="width:35%"><div style="height:6px;border-radius:3px;background:var(--neutral);width:${Math.round(((r.buy + r.sell) / mx) * 100)}%"></div></td></tr>`).join("");
  const label = fp.method === "DEAL_SIDE_VOLUME" ? "real deal side and volume from the broker" : "PROXY: ticks classed by the tick rule (up-tick = buy); spot gold has no central traded volume";
  el.innerHTML = kv([
    ["Bid / ask (broker)", isNum(k.bid) ? `${f(k.bid)} / ${f(k.ask)} · spread ${f(k.spread, 2)}` : "—"],
    ["Last tick", isNum(k.source_ts_ns) ? `${tfmt(k.source_ts_ns / 1e9)} · ${esc(k.timestamp_precision)} · ${esc(k.quality)}` : "—"],
    ["1h tick volume (last / median 100)", `${f(h.tick_volume, 0)} / ${f(h.tick_volume_median, 0)}`],
    ...vs]) +
    (near.length ? `<h4 class="evh" style="margin-top:10px">Footprint · last ${fp.n} ticks · step $${f(fp.step, 2)} · Δ ${fs(fp.delta, 0)}</h4>
      <table class="t"><tr><th>Price</th><th>Buy</th><th>Sell</th><th>Δ</th><th></th></tr>${fpRows}</table>
      <p class="note">${esc(label)}. Tick volume is the count of price changes, not traded volume.</p>` : "") +
    `<p class="note">Read in the cloud through MetaApi on each update (about every 15 minutes); the live chip above streams OANDA. Display only: the engine never reads this feed.</p>`;
}

/* ---------- Tick footprint: the relay's 24/7 cloud stream or the operator's MT5 PC (DISPLAY ONLY; relay/README.md, mt5/README.md) ---------- */
// The Expert Advisor mt5/XAU_Footprint_Sender.mq5 in the operator's own MT5 sends the up- and down-ticks per price level
// of each 5-minute candle through the relay (operator 2026-12-13, $0). The page adds them up to the chart's timeframe and
// draws one column per candle under the chart. A PROXY: a tick is a change of the broker's bid / ask, classed by the tick
// rule (quantum/mt5.py footprint()); spot gold has no traded volume anywhere, so these are not orders. Nothing here
// reaches the engine, the alerts or the forward test.
// Two sources (operator 2026-12-14: "I want no dependency on the PC ... real-time data continuously 24/7"): "cloud", the
// relay's own footprint of the OANDA gold stream it receives from Finnhub, kept 24/7 by the relay (the default), and "pc",
// the Expert Advisor's. The same format; the cloud feed carries no spread.
// A third (operator 2026-12-18: "I want tick data to be updated on every second. I have opened a demo account on
// CTrader"): "ct", the relay's footprint of the operator's own cTrader DEMO account, its gold bid / ask streamed 24/7 by
// the relay (relay/ctrader.js), the mid classed by the tick rule, with the average spread; sent once a second.
const FP_KEEP = 12 * 3600;
const FP_SRCS = ["cloud", "ct", "pc"];
const FP = { sets: { cloud: { bars: new Map(), meta: null, has: false }, ct: { bars: new Map(), meta: null, has: false }, pc: { bars: new Map(), meta: null, has: false } },
  src: FP_SRCS.includes(store.get("fp_src", "cloud")) ? store.get("fp_src", "cloud") : "cloud", skew: 0, hello: false, timer: 0, hl: null, view: "", open: store.get("fp_open", true) };
const fpSet = () => FP.sets[FP.src];
// fp-model-start (tests/test_site_footprint.py runs this block in Node)
const FP_ROWS_CANDLE = 12, FP_ROWS_MAX = 120;
const FP_STEPS_UI = [0.1, 0.25, 0.5, 1, 2, 2.5, 5, 10, 25, 50];
// the start of the chart candle that holds time t: the latest of the chart's own starts at or before t (the site's 4h
// candles start on the New York session, not on UTC multiples of 4 h), its grid continued past a gap or the last candle;
// UTC multiples of tf when the chart's times are not loaded
function fpStart(t, tf, starts) {
  if (!starts || !starts.length) return Math.floor(t / tf) * tf;
  if (t < starts[0]) return starts[0] - Math.ceil((starts[0] - t) / tf) * tf;
  let lo = 0, hi = starts.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (starts[mid] <= t) lo = mid; else hi = mid - 1; }
  return starts[lo] + Math.floor((t - starts[lo]) / tf) * tf;
}
// 5-minute candles -> the chart's candles: OHLC, counts, tick-weighted spread, levels summed, 5-minute parts received
function fpAgg(bars, tf, starts) {
  const out = new Map();
  for (const b of [...bars].sort((x, y) => x.t - y.t)) {
    const t = fpStart(b.t, tf, starts);
    let a = out.get(t);
    if (!a) { a = { t, o: b.o, h: b.h, l: b.l, c: b.c, n: 0, up: 0, dn: 0, spn: 0, spw: 0, parts: 0, lv: new Map() }; out.set(t, a); }
    a.h = Math.max(a.h, b.h); a.l = Math.min(a.l, b.l); a.c = b.c;
    a.n += b.n; a.up += b.up; a.dn += b.dn; a.parts++;
    if (Number.isFinite(b.sp)) { a.spn += b.sp * b.n; a.spw += b.n; }              // the cloud feed has no spread (null)
    for (const [p, u, d] of b.lv) { const e = a.lv.get(p) || [0, 0]; e[0] += u; e[1] += d; a.lv.set(p, e); }
  }
  const list = [...out.values()];
  for (const a of list) { a.sp = a.spw ? a.spn / a.spw : null; a.expect = Math.max(1, Math.round(tf / 300)); }
  return list;
}
// the smallest display step (a whole multiple of the sent step) that shows a typical candle (the median range) in at most
// FP_ROWS_CANDLE rows and the whole visible span in at most FP_ROWS_MAX rows (the strip scrolls vertically)
function fpDisplayStep(step, span, typical) {
  const ok = FP_STEPS_UI.filter((x) => x >= step - 1e-9 && Math.abs(x / step - Math.round(x / step)) < 1e-6);
  for (const x of ok) if (typical / x <= FP_ROWS_CANDLE && span / x <= FP_ROWS_MAX) return x;
  return ok[ok.length - 1];
}
// the last `ncol` candles on one price axis: rows high to low, each candle's cells re-binned, its POC (most ticks; ties to
// the higher price, as quantum/mt5.py) and the largest |up - down| for the shading
function fpModel(bars, tf, ncol, step, starts) {
  const cols = fpAgg(bars, tf, starts).slice(-ncol);
  if (!cols.length) return null;
  const lo = Math.min(...cols.map((c) => c.l)), hi = Math.max(...cols.map((c) => c.h));
  const rg = cols.map((c) => c.h - c.l).sort((a, b) => a - b), typical = rg[Math.floor((rg.length - 1) / 2)];
  const ds = fpDisplayStep(step, hi - lo, typical);
  const key = (p) => Math.round(Math.floor(p / ds + 1e-9) * ds * 100) / 100;
  const rows = [];
  for (let p = key(hi); p >= key(lo) - 1e-9; p = Math.round((p - ds) * 100) / 100) rows.push(p);
  let mx = 1;
  for (const c of cols) {
    const m = new Map();
    for (const [p, e] of c.lv) { const k = key(p), x = m.get(k) || [0, 0]; x[0] += e[0]; x[1] += e[1]; m.set(k, x); }
    let poc = null, best = -1;
    for (const [k, x] of m) {
      if (x[0] + x[1] > best || (x[0] + x[1] === best && k > poc)) { best = x[0] + x[1]; poc = k; }
      mx = Math.max(mx, Math.abs(x[0] - x[1]));
    }
    Object.assign(c, { cells: m, poc, top: key(c.h), bot: key(c.l), b1: key(Math.max(c.o, c.c)), b0: key(Math.min(c.o, c.c)) });
  }
  return { cols, rows, ds, mx, key };
}
// fp-model-end
const fpN = (v) => (v >= 100000 ? Math.round(v / 1000) + "k" : v >= 10000 ? (v / 1000).toFixed(1) + "k" : String(v));
function fpSoon() { if (FP.timer) return; FP.timer = setTimeout(() => { FP.timer = 0; if (!document.hidden) renderFp(); }, 700); }
// the relay's hello (reset) or an update of one source ({type:"fp"} = the PC's, {type:"fpc"} = the cloud's); an older relay's
// hello has no fp or no fpc at all
function onFp(x, reset, src = "pc") {
  const P = FP.sets[src];
  if (reset) { P.bars.clear(); P.has = !!x; P.meta = null; }
  if (x && typeof x === "object") {
    if (isNum(x.now)) FP.skew = Date.now() - x.now;
    if (x.meta && typeof x.meta === "object" && (src !== "pc" || isNum(x.meta.seen))) P.meta = x.meta;
    for (const b of Array.isArray(x.bars) ? x.bars : []) {
      if (b && isNum(b.t) && Array.isArray(b.lv) && [b.o, b.h, b.l, b.c, b.n, b.up, b.dn].every(isNum) && (b.sp === null || isNum(b.sp)) &&
          b.lv.every((e) => Array.isArray(e) && e.length === 3 && e.every(isNum))) P.bars.set(b.t, b);
    }
    let newest = -Infinity;
    for (const t of P.bars.keys()) newest = Math.max(newest, t);
    for (const t of [...P.bars.keys()]) if (t < newest - FP_KEEP) P.bars.delete(t);
  }
  fpSoon();
}
const fpAgo = (age) => (age < 120 ? Math.round(age) + " s" : age < 7200 ? Math.round(age / 60) + " min" : (age / 3600).toFixed(1) + " h");
function fpState() {
  const P = fpSet(), cloud = FP.src === "cloud";
  if (!STREAM.url) return ["UNAVAILABLE", "", "the page has no relay address (repository variable STREAM_URL)"];
  if (!FP.hello) return ["CONNECTING", "", "waiting for the relay"];
  if (FP.src === "ct") {
    const m = P.meta || {}, age = isNum(m.seen) ? Math.max(0, (Date.now() - FP.skew - m.seen) / 1000) : null;
    if (!P.has || m.configured === false) return ["NOT SET UP", "", "add the four CTRADER_* secrets in GitHub and redeploy the relay (relay/README.md)"];
    if (m.market_open === false) return ["MARKET SHUT", "", "gold is shut; the cTrader feed resumes when it reopens"];
    if (m.status === "paused") return ["PAUSED", "warn", `${m.error || "a set-up error"}; tried again at ${isNum(m.paused_until) ? new Date(m.paused_until).toISOString().slice(11, 16) + " UTC" : "the next check"}`];
    if (m.status === "error" && (age === null || age > 90)) return ["OFFLINE", "warn", `${m.error || "connection lost"}; reconnecting within a minute`];
    if (age === null) return ["WAITING", "", `cTrader: ${m.status || "connecting"}`];
    if (age > 180) return ["OFFLINE", "warn", `no cTrader quote for ${fpAgo(age)}: reconnecting`];
    if (age > 90) return ["STALE", "warn", `last cTrader quote ${fpAgo(age)} ago`];
    const q = isNum(m.bid) && isNum(m.ask) ? ` · bid ${f(m.bid, 2)} · ask ${f(m.ask, 2)} · spread ${f(m.ask - m.bid, 2)}` : "";
    return ["LIVE", "bull", `cTrader demo${m.broker ? " · " + m.broker : ""}${m.symbol ? " " + m.symbol : ""}${q} · last quote ${fpAgo(age)} ago`];
  }
  if (!P.has) return ["UNAVAILABLE", "", cloud ? "the relay has not been redeployed with the 24/7 cloud stream yet" : "the relay has not been redeployed with the footprint endpoint yet"];
  if (cloud) {
    const m = P.meta || {}, age = isNum(m.seen) ? Math.max(0, (Date.now() - FP.skew - m.seen) / 1000) : null;
    const used = isNum(m.msgs_today) && isNum(m.budget) ? ` · ${m.msgs_today.toLocaleString()} of ${m.budget.toLocaleString()} messages today` : "";
    if (m.market_open === false) return ["MARKET SHUT", "", "gold is shut; the cloud stream resumes when it reopens"];
    if (age === null) return ["WAITING", "", "no gold tick received yet"];
    if (m.paused && age > 90) return ["PAUSED", "warn", `today's safety budget is used${used}; the 24/7 stream resumes at 00:00 UTC (it streams while this page is open)`];
    if (age > 180) return ["OFFLINE", "warn", `no gold tick for ${fpAgo(age)}: the cloud stream is reconnecting`];
    if (age > 90) return ["STALE", "warn", `last gold tick ${fpAgo(age)} ago`];
    return ["LIVE", "bull", `${m.always_on ? "cloud stream, 24/7" : "streams while a page is open"} · last tick ${fpAgo(age)} ago${used}${m.paused ? " · budget used: streaming for this page" : ""}`];
  }
  if (!P.meta) return ["NOT CONNECTED", "", "nothing received from the Expert Advisor on your PC yet (setup: mt5/README.md)"];
  const age = Math.max(0, (Date.now() - FP.skew - P.meta.seen) / 1000), ago = fpAgo(age);
  if (age > 180) return ["OFFLINE", "warn", `last heard from your PC ${ago} ago: MT5, the PC or the Expert Advisor is off`];
  if (age > 90) return ["STALE", "warn", `last heard from your PC ${ago} ago`];
  return ["LIVE", "bull", `last heard from your PC ${ago} ago${marketClosed(new Date()) ? " · market shut, no new ticks" : ""}`];
}
// broker close minus the chart's close (the engine's feed) on the same candles: a wrong PC clock or time zone shows here
function fpVsChart(cols, tf) {
  const ch = S.data && S.data.chart; if (!ch || !Array.isArray(ch.t) || S.data.meta.tf_sec !== tf) return null;
  const at = new Map(ch.t.map((t, i) => [t, ch.c[i]])), now = Date.now() / 1000, d = [];
  for (const c of cols) { const x = at.get(c.t); if (isNum(x) && c.t + (S.data.meta.tf_sec || 0) <= now) d.push(c.c - x); }
  if (!d.length) return null;
  d.sort((a, b) => a - b);
  return { n: d.length, med: d[Math.floor((d.length - 1) / 2)] };
}
function renderFp() {
  const hd = $("#fp-hd"), bd = $("#fp-bd"), nt = $("#fp-nt"), box = $("#fpstrip"); if (!hd || !bd || !nt || !box) return;
  const [st, cls, why] = fpState();
  box.classList.toggle("closed", !FP.open);
  const P = fpSet(), cloud = FP.src === "cloud", ct = FP.src === "ct", pc = FP.src === "pc";
  hd.innerHTML = `<button class="fp-tog" type="button" aria-expanded="${FP.open}">${FP.open ? "▾" : "▸"} Tick footprint</button>
    <span class="fp-src" role="group" aria-label="Footprint source"><button type="button" data-src="cloud" class="${cloud ? "on" : ""}" title="The relay's own stream of OANDA gold prices (via Finnhub), 24/7, no PC">Cloud 24/7</button><button type="button" data-src="ct" class="${ct ? "on" : ""}" title="Your cTrader demo account's gold bid / ask, streamed by the relay 24/7, no PC">cTrader</button><button type="button" data-src="pc" class="${pc ? "on" : ""}" title="The Expert Advisor in your MT5">MT5 PC</button></span>
    <span class="dim">${cloud ? "OANDA ticks via Finnhub" : ct ? "cTrader demo bid / ask" : "MT5 ticks from your PC"} · ${esc(S.tf)} candles</span><span class="pill ${cls}">${esc(st)}</span><span class="dim fp-why">${esc(why)}</span>
    <span class="fp-note">PROXY, not orders: down-ticks × up-ticks per price level (tick rule) · display only</span>`;
  hd.querySelector(".fp-tog").onclick = () => { FP.open = !FP.open; store.set("fp_open", FP.open); renderFp(); };
  hd.querySelectorAll(".fp-src button").forEach((b) => { b.onclick = () => { FP.src = FP_SRCS.includes(b.dataset.src) ? b.dataset.src : "cloud"; store.set("fp_src", FP.src); FP.view = ""; renderFp(); }; });
  if (!FP.open) { bd.innerHTML = ""; nt.innerHTML = ""; return; }
  const tf = TF_SEC[S.tf] || 900, step = P.meta && FP_STEPS_UI.includes(P.meta.step) ? P.meta.step : 0.5;
  const ncol = Math.max(3, Math.min(16, Math.floor(((bd.clientWidth || box.clientWidth || 900) - 20 - 64) / 92)));
  const D = S.data, starts = D && D.chart && D.meta && D.meta.tf_sec === tf && Array.isArray(D.chart.t) ? D.chart.t : null;
  const M = P.bars.size ? fpModel([...P.bars.values()], tf, ncol, step, starts) : null;
  if (!M) { bd.innerHTML = ""; nt.innerHTML = ""; return; }
  const now = Date.now() / 1000 - FP.skew / 1000, vs = fpVsChart(M.cols, tf);
  const head = M.cols.map((c) => { const dl = c.up - c.dn, forming = c.t + tf > now;
    return `<th data-t="${c.t}" title="${esc(tfmt(c.t))}${forming ? " · forming" : ""}">${esc(tfmt(c.t, false))}${forming ? '<span class="dim"> ·f</span>' : ""}<br><span class="${dl > 0 ? "bull" : dl < 0 ? "bear" : "dim"}">Δ ${fs(dl, 0)}</span></th>`; }).join("");
  const body = M.rows.map((p) => `<tr><th class="fp-p">${f(p, 2)}</th>${M.cols.map((c) => {
    if (p > c.top || p < c.bot) return "<td></td>";
    const x = c.cells.get(p) || [0, 0], dl = x[0] - x[1], a = Math.round(Math.min(1, Math.abs(dl) / M.mx) * 45);
    const k = (p <= c.b1 && p >= c.b0 ? (c.c >= c.o ? "fp-up" : "fp-dn") : "fp-wk") + (p === c.poc ? " fp-poc" : "");
    const bg = dl ? ` style="background:color-mix(in srgb, var(${dl > 0 ? "--bull" : "--bear"}) ${a}%, transparent)"` : "";
    return `<td class="${k}"${bg}>${fpN(x[1])}<i>×</i>${fpN(x[0])}</td>`; }).join("")}</tr>`).join("");
  const foot = M.cols.map((c) => { const miss = c.parts < c.expect && c.t + tf <= now;
    return `<td>${fpN(c.n)} t · ${f(c.sp, 2)}${miss ? `<br><span class="warn" title="5-minute parts received: ${c.parts} of ${c.expect}; ${cloud ? "the cloud stream was paused or offline" : ct ? "the cTrader feed was off" : "the PC was off"} for the rest">${c.parts}/${c.expect} parts</span>` : ""}</td>`; }).join("");
  const chk = vs ? ` · ${cloud ? "OANDA" : ct ? "cTrader" : "broker"} close − chart close, median ${fs(vs.med, 2)} over ${vs.n} candles${Math.abs(vs.med) > 3 && pc ? ' <span class="warn">(check the PC clock and time zone)</span>' : ""}` : "";
  const view = `${S.tf}:${M.ds}:${M.cols.length}`, keep = FP.view === view ? [bd.scrollTop, bd.scrollLeft] : null;
  bd.innerHTML = `<table class="fp-t"><colgroup><col class="fp-pc">${M.cols.map((c) => `<col data-t="${c.t}">`).join("")}</colgroup>
    <thead><tr><th class="fp-p">$${f(M.ds, 2)}</th>${head}</tr></thead><tbody>${body}</tbody>
    <tfoot><tr><th class="fp-p" title="ticks · average spread">t · spr</th>${foot}</tr></tfoot></table>`;
  nt.innerHTML = `<p class="note">Each cell: down-ticks × up-ticks in that $${f(M.ds, 2)} band (green = more up-ticks, red = more down-ticks, boxed = most ticks).
    ${cloud ? "OANDA gold prices received by the relay from Finnhub, 24/7 (this feed carries no spread: —)" : ct ? `Mid prices, (bid + ask) / 2, of your cTrader demo account${P.meta && P.meta.broker ? " (" + esc(P.meta.broker) + (P.meta.symbol ? ", " + esc(P.meta.symbol) : "") + ")" : ""}, streamed by the relay 24/7, with the average spread` : `Broker mid prices from your MT5${P.meta && P.meta.sym ? " (" + esc(P.meta.sym) + ")" : ""}`}${chk}. Tick counts are price changes, not traded volume; they decide nothing here.</p>`;
  if (keep) { bd.scrollTop = keep[0]; bd.scrollLeft = keep[1]; }
  else {                                                                // a new view: the newest candle's close in sight
    FP.view = view;
    const last = M.cols[M.cols.length - 1], i = M.rows.indexOf(M.key(last.c)), row = bd.querySelectorAll("tbody tr")[Math.max(0, i)];
    if (row) bd.scrollTop = Math.max(0, row.offsetTop - bd.clientHeight / 2);
    bd.scrollLeft = bd.scrollWidth;
  }
  fpHover(FP.hl);
}
// the chart's crosshair candle (its start time, which is the column's), outlined in the strip
function fpHover(t) {
  FP.hl = isNum(t) ? t : null;
  document.querySelectorAll("#fp-bd [data-t]").forEach((e) => e.classList.toggle("hl", Number(e.dataset.t) === FP.hl));
}
setInterval(() => { if (FP.hello) fpSoon(); }, 15000);                    // the "last heard" age
window.addEventListener("resize", () => { FP.view = ""; fpSoon(); });

/* ---------- upcoming events (DISPLAY ONLY) ---------- */
async function loadEvents() {
  try { S.events = await getJSON("data/events.json"); } catch (e) { S.events = null; }
  renderEvents();
  renderGuard();
  renderRPanel();
}
const until = (sec) => (sec < 3600 ? Math.max(1, Math.round(sec / 60)) + " min" : sec < 86400 ? (sec / 3600).toFixed(1) + " h" : (sec / 86400).toFixed(1) + " d");
function renderEvents() {
  const E = S.events, el = $("#events"), st = $("#ev-state"); if (!el) return;
  if (!E || !Array.isArray(E.events)) {
    el.innerHTML = '<span class="muted">No calendar published yet; it appears after the next pipeline run.</span>';
    st.textContent = "—"; st.className = "pill"; return;
  }
  const now = Date.now() / 1000;
  const up = E.events.filter((e) => e.t > now - 3 * 3600).slice(0, 12);
  const next = up.find((e) => e.t > now && e.impact === "High");
  st.textContent = !E.ok ? "estimate only" : next ? "high-impact in " + until(next.t - now) : "no high-impact left";
  st.className = "pill " + (!E.ok || (next && next.t - now < 3600) ? "warn" : "");
  const rows = up.map((e) => `<div class="evl${e.t < now ? " past" : ""}${e.impact === "High" ? " hi" : ""}"><span class="mono">${tfmt(e.t)}</span>
    <span>${esc(e.title)}${e.estimated ? ' <span class="dim">(estimate)</span>' : ""}</span>
    <span class="dim">${e.forecast ? "f " + esc(e.forecast) : ""}${e.previous ? " · p " + esc(e.previous) : ""}</span></div>`).join("");
  const safeLink = (u) => (/^https?:\/\//.test(u || "") ? u : "");
  const hl = (E.headlines || []).slice(0, 10).map((h) => {
    const l = safeLink(h.link), t = esc(h.title);
    return `<div class="evl news"><span class="mono">${tfmt(h.t)}</span><span>${l ? `<a href="${esc(l)}" target="_blank" rel="noopener noreferrer nofollow">${t}</a>` : t}</span><span class="dim">${esc(h.source)}</span></div>`;
  }).join("");
  const feeds = (E.feeds || []).map((x) => `<span class="${x.ok ? "" : "warn"}" title="${esc(x.host + ": " + x.note)}">${esc(x.name)} ${x.ok ? x.n : "✕"}</span>`).join(" · ");
  el.innerHTML = `<div class="cal-news"><div><h4 class="evh">Calendar <span class="dim">(high / medium impact)</span></h4>` +
    (rows || '<span class="muted">No USD high/medium-impact events left this week.</span>') +
    `<p class="note">${esc(E.source)} · fetched ${ago(E.generated_utc)}.${E.ok ? "" : " " + esc(E.note) + "."} Display only: the engine's news window is its own rule, and news suppression is off by default.</p></div>` +
    (E.feeds ? `<div><h4 class="evh">News <span class="dim">(gold / USD / rates, last 48 h)</span></h4>${hl || '<span class="muted">No relevant headlines in the last 48 h.</span>'}<p class="note">Feeds: ${feeds || "—"}. Hover a feed for its status. Headlines link to the publisher; display only.</p></div>` : "") + `</div>`;
}

/* ---------- freshness and event guard (DISPLAY ONLY) ---------- */
// The decision and the plan describe the last PROCESSED bar. When bars have closed since, or the
// live price has moved far from that bar's close, or a high-impact USD release is near, say so
// above them and dim the plan. Nothing is recomputed in the browser and no price is changed.
const GUARD_ATR = 1.5;           // fixed a priori (display only): a move this large makes the plan's levels moot
const GUARD_EVENT_MIN = 30;      // minutes either side of a high-impact USD release
function freshness() {
  const D = S.data; if (!D) return null;
  const tf = D.meta.tf_sec, last = Date.parse(D.meta.last_bar_close) / 1000, now = Date.now() / 1000;
  const closed = marketClosed(new Date());
  const behind = closed || !isNum(last) ? 0 : Math.max(0, Math.floor((now - last) / tf));   // bars closed since
  const atr = D.dashboard.atr, ref = D.dashboard.close;
  const liveOk = LIVE.px !== null && !LIVE.err && Date.now() - LIVE.t < 10 * 60000 && !closed;
  const move = liveOk && isNum(ref) ? LIVE.px - ref : null;
  return { behind, move, moveAtr: isNum(move) && isNum(atr) && atr > 0 ? Math.abs(move) / atr : null, last };
}
function nearEvent() {
  const E = S.events; if (!E || !Array.isArray(E.events)) return null;
  const now = Date.now() / 1000;
  return E.events.find((e) => e.impact === "High" && Math.abs(e.t - now) <= GUARD_EVENT_MIN * 60) || null;
}
function renderGuard() {
  const el = $("#guard"); if (!el || !S.data) return;
  const fr = freshness(), ev = nearEvent(), out = [];
  const old = fr && (fr.behind >= 2 || (isNum(fr.moveAtr) && fr.moveAtr >= GUARD_ATR));
  if (old) {
    const why = [fr.behind >= 2 ? `${fr.behind} ${S.data.meta.tf} bars have closed` : "", isNum(fr.move) ? `price has moved ${fs(fr.move, 2)} (${f(fr.moveAtr, 1)} × ATR)` : ""].filter(Boolean).join(" and ");
    out.push(`<div class="banner error"><b>OUT OF DATE.</b> The decision and plan below are for the bar that closed at ${tfmt(fr.last)}. Since then ${why}. Do not act on this plan; wait for the next update.</div>`);
  }
  if (ev) {
    const now = Date.now() / 1000;
    out.push(`<div class="banner info"><b>High-impact USD release${ev.estimated ? " (estimated time)" : ""}:</b> ${esc(ev.title)} at ${tfmt(ev.t)} (${ev.t > now ? "in " + until(ev.t - now) : until(now - ev.t) + " ago"}). Spreads widen and stops can be skipped; the engine's news filter is off (Pine default).</div>`);
  }
  el.innerHTML = out.join("");
  const planCard = $("#plan") && $("#plan").closest(".card");
  if (planCard) planCard.classList.toggle("outdated", !!old);
}
setInterval(() => {
  if (!S.data) return;
  renderGuard(); renderHeader();
  const box = $("#hc");                        // never re-render under the viewer's cursor: it would drop what they are typing
  if (!(box && box.contains(document.activeElement) && document.activeElement.tagName === "INPUT")) { try { renderHC(); } catch (e) { console.error(e); } }
  try { renderPlanAlerts(); } catch (e) { console.error(e); }      // live P/L of open plans
}, 30000);

/* ---------- header / banners ---------- */
/* ---------- macro panel: DXY, EUR/USD, JPY/USD, US 10Y, WTI, Bitcoin beside gold (DISPLAY ONLY) ----------
   15-minute data from quantum/macro_panel.py (every engine run) plus, when the relay streams them,
   live quotes once a second: EUR/USD, WTI and Bitcoin (Binance BTC/USDT) directly, JPY/USD as 1 / USD_JPY, DXY from its six pairs with the ICE formula,
   and the 10Y yield estimated from the T-note price: ^TNX at the last completed 15-minute bar + the measured
   beta x the T-note's move since then (the relay's per-minute history supplies the T-note price at that bar);
   without those inputs, only the yield's direction (T-note price up = yield down). Green = the move
   supports gold going up, red = supports gold going down (measured correlation, else textbook). */
const MQ = {};                                     // relay symbol -> {p, t, first:{p,t}} (first seen within 5 min)
const MH = {};                                     // relay symbol -> Map(minute ms -> last price in that minute)
function addHist(h) {
  for (const [s, a] of Object.entries(h || {})) {
    const m = (MH[s] = MH[s] || new Map());
    if (Array.isArray(a)) for (const x of a) if (Array.isArray(x) && isNum(x[0]) && isNum(x[1])) m.set(x[0], x[1]);
  }
}
// the last price traded before tMs (a bar close on a minute boundary), at most 3 minutes earlier
function priceAt(s, tMs) {
  const m = MH[s]; if (!m) return null;
  for (let k = tMs - 60000; k >= tMs - 180000; k -= 60000) if (m.has(k)) return m.get(k);
  return null;
}
function onMacro(q) {
  if (!q) return;
  const now = Date.now();
  for (const [k, v] of Object.entries(q)) {
    if (!v || !isNum(v.p)) continue;
    if (isNum(v.t)) addHist({ [k]: [[Math.floor(v.t / 60000) * 60000, v.p]] });
    const prev = MQ[k];
    const first = prev && prev.first && now - prev.first.rx < 300000 ? prev.first : { p: v.p, rx: now };
    MQ[k] = { p: v.p, t: v.t, rx: now, first };
  }
  renderMacroPanel(); renderGoldArrows();
}
const freshQ = (k) => MQ[k] && Date.now() - MQ[k].rx < 600000 ? MQ[k] : null;
function liveMacro(key, it) {
  if (key === "JPYUSD") { const q = freshQ("OANDA:USD_JPY"); return q && q.p > 0 ? { v: 1 / q.p, t: q.t } : null; }   // the yen in dollars
  const DIRECT = { EURUSD: "OANDA:EUR_USD", WTI: "OANDA:WTICO_USD", BTC: "BINANCE:BTCUSDT" };
  if (DIRECT[key]) { const q = freshQ(DIRECT[key]); return q ? { v: q.p, t: q.t } : null; }
  if (key === "DXY") {                             // ICE U.S. Dollar Index from its six currency pairs
    const P = ["EUR_USD", "USD_JPY", "GBP_USD", "USD_CAD", "USD_SEK", "USD_CHF"].map((x) => freshQ("OANDA:" + x));
    if (P.some((x) => !x)) return null;
    const [eu, uj, gu, uc, us, uf] = P.map((x) => x.p);
    return { v: 50.14348112 * eu ** -0.576 * uj ** 0.136 * gu ** -0.119 * uc ** 0.091 * us ** 0.042 * uf ** 0.036, t: Math.max(...P.map((x) => x.t)) };
  }
  if (key === "US10Y") {
    const q = freshQ("OANDA:USB10Y_USD"); if (!q) return null;
    const L = it && it.live;                       // yield = ^TNX at the anchor + beta x the T-note's move since
    if (L && L.ok && isNum(L.beta) && isNum(L.anchor_v) && isNum(L.anchor_t) && Math.abs(q.p - L.proxy_last) < 3) {
      const p0 = priceAt("OANDA:USB10Y_USD", L.anchor_t * 1000);
      if (isNum(p0)) return { v: L.anchor_v + L.beta * (q.p - p0), t: q.t, est: true };
    }
    if (q.p === q.first.p) return { dir: 0, t: q.t };   // direction only: T-note price over the last few minutes, inverted
    return { dir: q.p > q.first.p ? -1 : 1, t: q.t };
  }
  return null;
}
const estNote = (it) => `live est.: ^TNX ${it.live.anchor_v.toFixed(3)}% at ${new Date(it.live.anchor_t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} ${it.live.beta < 0 ? "−" : "+"} ${Math.abs(it.live.beta).toFixed(3)} × T-note move (fit r² ${it.live.r2.toFixed(2)}, ${it.live.n} bars)`;
// what an instrument's move means for gold, as the macro panel shows it: sign(move) x sign(r) when r is clear
// (|r| >= 0.2), else the textbook relation; a daily series by its trend. One verdict per instrument on the page.
function panelGold(it, chg, dirOnly) {
  if (it.daily) return it.gold || 0;
  const sgnR = isNum(it.corr) && Math.abs(it.corr) >= 0.2 ? Math.sign(it.corr) : it.textbook;
  return dirOnly ? dirOnly * sgnR : chg ? Math.sign(chg) * sgnR : 0;
}
function panelMove(it) {                            // the panel's change, live when the relay streams the instrument
  const lv = it.daily ? null : liveMacro(it.key, it);
  if (lv && isNum(lv.v)) return { chg: lv.v - it.ref, dir: null };
  return { chg: it.change, dir: lv && isNum(lv.dir) ? lv.dir : null };
}
async function loadMacroPanel() { try { S.macroPanel = await getJSON("data/macro_panel.json"); } catch (e) { S.macroPanel = null; } renderMacroPanel(); renderGoldArrows(); renderRPanel(); }
/* ---------- collapsible research cards: one line by default, the full rule check on click ---------- */
document.querySelectorAll(".card.fold").forEach((card) => {
  const hd = card.querySelector(".hd"), key = "fold:" + card.id;
  const set = (open) => { card.classList.toggle("collapsed", !open); hd.setAttribute("aria-expanded", String(open)); try { localStorage.setItem(key, open ? "1" : "0"); } catch (e) { /* private mode */ } };
  try { if (localStorage.getItem(key) === "1") set(true); } catch (e) { /* default: collapsed */ }
  hd.addEventListener("click", () => set(card.classList.contains("collapsed")));
  hd.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); set(card.classList.contains("collapsed")); } });
});
/* ---------- collapsible sections, open by default (operator 2026-12-16): Macro drivers, Calendar & news and the right
   panel's Performance. A tap on the title folds or unfolds the section; the choice is remembered on this device. Folding
   only hides the section's body until the next tap; nothing is computed or removed. ---------- */
const foldKey = (k) => "fold2:" + k;
const foldIsOpen = (k) => { try { return localStorage.getItem(foldKey(k)) !== "0"; } catch (e) { return true; } };
const foldSave = (k, open) => { try { localStorage.setItem(foldKey(k), open ? "1" : "0"); } catch (e) { /* private mode: this visit only */ } };
document.querySelectorAll(".card.fold-open").forEach((card) => {
  const hd = card.querySelector(":scope > .hd"), k = card.dataset.fold; if (!hd || !k) return;
  hd.setAttribute("role", "button"); hd.tabIndex = 0;
  const set = (open, save) => { card.classList.toggle("collapsed", !open); hd.setAttribute("aria-expanded", String(open)); if (save) foldSave(k, open); };
  set(foldIsOpen(k), false);
  const flip = (e) => { if (e.target.closest("a, input, select, button")) return; set(card.classList.contains("collapsed"), true); };
  hd.addEventListener("click", flip);
  hd.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(e); } });
});
/* ---------- gold arrows (Pine v53-v73 GOLD ARROWS grid; computed by report.gold_arrows; DISPLAY ONLY) ----------
   Every indicator by what it means for gold: green supports up, red down, grey neutral, — no data; CLIMAX amber
   (exhaustion either way). The five drivers take the macro panel's own verdict (one verdict per instrument on the
   page): intraday by the measured r or the textbook relation, daily by their trend. None votes or gates anything. */
function renderGoldArrows() {
  const el = $("#gold-arrows"), D = S.data; if (!el || !D) return;
  const G = (D.dashboard && D.dashboard.gold_arrows) || [];
  const NAME = { TREND: "Trend", STRUCT: "Market structure", BIAS: "Model bias", LIQ: "Liquidity pull", EMA200: "200 EMA", VWAP: "VWAP",
    VALUE: "Value area", MTF: "Timeframe agreement", "5M": "5-min trend", "15M": "15-min trend", "1H": "1-hour trend", "4H": "4-hour trend",
    "1D": "Daily trend", CVD: "Volume flow", DISPL: "Momentum candle", "RSI DIV": "RSI divergence", DXY: "US dollar (DXY)", "10Y": "US 10Y yield",
    TIPS: "Real yield (TIPS)", EUR: "Euro (EUR/USD)", XAG: "Silver", SPX: "S&P 500", MACRO: "Macro score", CLIMAX: "Volume climax" };
  const GROUP = { TREND: 0, STRUCT: 0, EMA200: 0, VWAP: 0, VALUE: 0, MTF: 0, "5M": 0, "15M": 0, "1H": 0, "4H": 0, "1D": 0,
    BIAS: 1, LIQ: 1, CVD: 1, DISPL: 1, "RSI DIV": 1, CLIMAX: 1 };            // everything else: macro (2)
  const rows = G.map((g) => ({ key: g.name, name: NAME[g.name] || g.name, d: g.name === "CLIMAX" ? null : g.d, t: g.text, amber: !!g.amber, grp: GROUP[g.name] ?? 2 }));
  const items = ((S.macroPanel && S.macroPanel.items) || []).filter((it) => ["JPYUSD", "WTI", "REALYLD", "BREAKEVEN", "US2Y"].includes(it.key));
  for (const it of items) {                         // the outside drivers take the macro panel's own verdict
    let d = null, t = "no data";
    if (it.ok && it.daily) { d = it.gold; t = `${it.last.toFixed(it.dec)}% ${it.trend > 0 ? "rising" : it.trend < 0 ? "falling" : "flat"} · daily`; }
    else if (it.ok) { const mv = panelMove(it); d = panelGold(it, mv.chg, mv.dir); t = `${mv.chg > 0 ? "rising" : mv.chg < 0 ? "falling" : "flat"}`; }
    rows.push({ key: it.key, name: { JPYUSD: "Yen (JPY/USD)", WTI: "Oil (WTI)", REALYLD: "Real 10Y yield", BREAKEVEN: "10Y breakeven", US2Y: "US 2Y yield" }[it.key], d, t, grp: 2, drv: true });
  }
  // a rating = (supporting up − supporting down) / indicators with data, in [-1, 1]; strength marks (▲▲) count once
  const rate = (rs) => { const v = rs.filter((x) => x.d !== null && x.d !== undefined); const up = v.filter((x) => x.d > 0).length, dn = v.filter((x) => x.d < 0).length;
    return { up, dn, nt: v.length - up - dn, n: v.length, s: v.length ? (up - dn) / v.length : 0 }; };
  const label = (s) => (s >= 0.5 ? ["Strong up", "bull"] : s >= 0.1 ? ["Up", "bull"] : s <= -0.5 ? ["Strong down", "bear"] : s <= -0.1 ? ["Down", "bear"] : ["Neutral", ""]);
  const all = rate(rows), [allL, allC] = label(all.s);
  // the gauge: one half-circle path (pathLength 100) cut into five zones by dashes; the needle is a rotation
  const cx = 90, cy = 84, R = 70, half = `M${cx - R},${cy} A${R},${R} 0 0 1 ${cx + R},${cy}`;
  const Z = [[0, 25, "z-sb"], [25, 45, "z-b"], [45, 55, "z-n"], [55, 75, "z-u"], [75, 100, "z-su"]];   // rating -1 … +1 along 0 … 100
  const ang = ((all.s + 1) / 2) * 180;              // 0° points left (strong down), 180° right (strong up)
  const gauge = `<svg class="gs-gauge" viewBox="0 0 180 100" role="img" aria-label="Overall rating ${allL}">` +
    Z.map(([a0, a1, c]) => `<path d="${half}" pathLength="100" stroke-dasharray="${a1 - a0 - 0.8} 200" stroke-dashoffset="${-(a0 + 0.4)}" class="${c}"/>`).join("") +
    `<line x1="${cx}" y1="${cy}" x2="${cx - R + 16}" y2="${cy}" class="needle" transform="rotate(${ang.toFixed(1)} ${cx} ${cy})"/><circle cx="${cx}" cy="${cy}" r="5" class="hub"/></svg>`;
  const bar = (title, rs) => { const r = rate(rs), [l, c] = label(r.s), w = Math.abs(r.s) * 50;
    return `<div class="gs-row" title="${esc(`${title}: ${r.up} support up, ${r.dn} support down, ${r.nt} neutral (of ${r.n} with data)`)}">
      <div class="gs-rh"><b>${title}</b><span class="gs-rl ${c}">${l}</span></div>
      <div class="gs-bar"><span class="mid"></span><span class="fill ${r.s >= 0 ? "bull" : "bear"}" style="${r.s >= 0 ? "left:50%" : `left:${50 - w}%`};width:${w}%"></span></div>
      <div class="gs-cnt"><span class="bull">${r.up} up</span><span class="bear">${r.dn} down</span><span>${r.nt} neutral</span></div></div>`; };
  const dot = (x) => (x.amber ? '<span class="gs-tag amber">Exhaustion</span>' : x.d === null || x.d === undefined ? '<span class="gs-tag na">No data</span>'
    : x.d > 0 ? `<span class="gs-tag bull">Up${x.d >= 2 ? " · strong" : ""}</span>` : x.d < 0 ? `<span class="gs-tag bear">Down${x.d <= -2 ? " · strong" : ""}</span>` : '<span class="gs-tag">Neutral</span>');
  const list = ["Trend & structure", "Momentum & flow", "Macro & drivers"].map((h, gi) => `<div class="gs-lg">${bar(h, rows.filter((x) => x.grp === gi))}` +
    rows.filter((x) => x.grp === gi).map((x) => `<div class="gs-li${x.drv ? " drv" : ""}"><span class="n">${esc(x.name)}</span><span class="t">${esc(x.t)}</span>${dot(x)}</div>`).join("") + `</div>`).join("");
  // only the gauge shows; the category bars and every indicator sit in one section that starts closed
  // (S.gsOpen keeps it open across the page's own refreshes; a new visit starts closed)
  el.innerHTML = `<div class="gs-top"><div class="gs-overall">${gauge}<div><div class="gs-ol ${allC}">${allL}</div><div class="gs-os">${all.up} up · ${all.dn} down · ${all.nt} neutral</div>
      <div class="gs-os dim">${all.n} of ${rows.length} indicators have data here · a summary, not the model's decision</div></div></div></div>
    <details class="gs-more"${S.gsOpen ? " open" : ""}><summary>Details: 3 categories · ${rows.length} indicators</summary>
      <div class="gs-list">${list}</div>
      <div class="gs-note dim">Each indicator counts once, as up, down or neutral for gold. Indicators marked “context” are outside drivers, shown for context only.</div></details>`;
  const det = el.querySelector(".gs-more"); det.addEventListener("toggle", () => { S.gsOpen = det.open; });
}
function spark(it, gold) {
  const v = it.spark && it.spark.v; if (!v || v.length < 2) return "";
  const W = 220, H = 54, pad = 3, n = v.length;
  const mm = (a) => { const b = a.filter(isNum); return [Math.min(...b), Math.max(...b)]; };
  const [lo, hi] = mm(v), xs = (i) => pad + (i / (n - 1)) * (W - 2 * pad), ys = (x, l, h) => H - pad - ((x - l) / ((h - l) || 1)) * (H - 2 * pad);
  const path = (a, l, h) => a.map((x, i) => (isNum(x) ? `${i && isNum(a[i - 1]) ? "L" : "M"}${xs(i).toFixed(1)},${ys(x, l, h).toFixed(1)}` : "")).join("");
  const g = it.spark.gold; let gp = "";
  if (g && g.filter(isNum).length > 2) { const [gl, gh] = mm(g); gp = `<path d="${path(g, gl, gh)}" class="sg"/>`; }
  const col = it.gold > 0 ? "var(--bull)" : it.gold < 0 ? "var(--bear)" : "var(--muted)";
  const lastY = ys(v[n - 1], lo, hi).toFixed(1);
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" class="spk" role="img" aria-label="${esc(it.label)} last 2 days with gold">${gp}` +
    `<path d="${path(v, lo, hi)}" fill="none" stroke="${col}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>` +
    `<circle cx="${xs(n - 1).toFixed(1)}" cy="${lastY}" r="2.6" fill="${col}"/></svg>`;
}
function renderMacroPanel() {
  const el = $("#macro-panel"); if (!el) return;
  const M = S.macroPanel;
  if (!M || !Array.isArray(M.items)) { el.innerHTML = `<div class="mp-empty muted">Macro panel appears after the next pipeline run.</div>`; return; }
  // one row per instrument, as a TradingView watchlist (operator 2026-12-16: "change the shape of indicators of macro"):
  // the intraday rows by the strength of their measured correlation with gold (|r|, strongest first), then the daily
  // series, then the instruments without data. Every value of the former tiles stays in its row.
  const rank = (it) => (!it.ok ? 2 : it.daily ? 1 : 0);
  const items = M.items.map((it, i) => ({ it, i })).sort((x, y) => rank(x.it) - rank(y.it) ||
    (rank(x.it) === 0 ? (isNum(y.it.corr) ? Math.abs(y.it.corr) : -1) - (isNum(x.it.corr) ? Math.abs(x.it.corr) : -1) : 0) || x.i - y.i).map((x) => x.it);
  el.innerHTML = items.map((it) => {
    if (!it.ok) {
      const lv0 = liveMacro(it.key);                 // no 15-minute data, but the relay may still have a live quote
      return `<div class="mbox"><div class="mh"><b>${esc(it.label)}</b><span class="lt ${lv0 ? "on" : ""}">${lv0 ? "live" : esc(it.symbol)}</span></div>` +
        (lv0 && isNum(lv0.v) ? `<div class="mv"><span class="num">${it.unit === "$" ? "$" : ""}${lv0.v.toFixed(it.dec)}</span><span class="dim">no 24 h history yet</span></div>` : "") +
        `<div class="muted mnote">15-minute data unavailable${it.note ? " · " + esc(it.note) : ""}</div></div>`;
    }
    if (it.daily) {                                   // FRED daily: trend vs EMA10 / EMA20, no intraday correlation (Pine v65)
      const cls = it.gold > 0 ? "bull" : it.gold < 0 ? "bear" : "", asof = new Date(it.t * 1000).toISOString().slice(0, 10);
      const pct = it.ref ? it.change / it.ref * 100 : null;
      return `<div class="mbox ${cls}"><div class="mh"><b>${esc(it.label)}</b><span class="lt" title="FRED ${esc(it.symbol)}, observation of ${asof}">daily</span></div>
      <div class="mv"><span class="num">${it.last.toFixed(it.dec)}%</span><span class="mchg ${cls}">${it.change > 0 ? "▲" : it.change < 0 ? "▼" : "■"} ${fs(it.change, it.dec)} (${isNum(pct) ? fs(pct, 2) : "—"}%)</span></div>
      ${spark(it)}
      <div class="mf"><span class="gi ${cls}">${it.gold > 0 ? "▲ supports gold up" : it.gold < 0 ? "▼ supports gold down" : "■ neutral for gold"}</span>
        <span class="dim" title="${esc(it.basis || "")}">${it.trend > 0 ? "rising" : it.trend < 0 ? "falling" : "flat"} · ${asof}</span></div></div>`;
    }
    const lv = liveMacro(it.key, it);
    let last = it.last, chg = it.change, live = false, dirOnly = null;
    if (lv && isNum(lv.v)) { last = lv.v; chg = lv.v - it.ref; live = true; }
    if (lv && isNum(lv.dir)) dirOnly = lv.dir;
    const gimp = panelGold(it, chg, dirOnly);
    const cls = gimp > 0 ? "bull" : gimp < 0 ? "bear" : "";
    const pct = it.ref ? chg / it.ref * 100 : null;
    const fmt = (x) => (isNum(x) ? x.toFixed(it.dec) : "—");
    const arrow = chg > 0 ? "▲" : chg < 0 ? "▼" : "■";
    const view = { ...it, gold: gimp };
    return `<div class="mbox ${cls}">
      <div class="mh"><b>${esc(it.label)}</b><span class="lt ${live || dirOnly !== null ? "on" : ""}"${lv && lv.est ? ` title="${esc(estNote(it))}"` : ""}>${live ? (lv.est ? "live est." : "live") : dirOnly !== null ? "live dir" : "15 min"}</span></div>
      <div class="mv"><span class="num">${it.unit === "$" ? "$" : ""}${fmt(last)}${it.unit === "%" ? "%" : ""}</span>
        <span class="mchg ${cls}">${arrow} ${chg >= 0 ? "+" : ""}${fmt(chg)} (${isNum(pct) ? (pct >= 0 ? "+" : "") + pct.toFixed(2) : "—"}%)</span></div>
      ${spark(view)}
      <div class="mf"><span class="gi ${cls}">${gimp > 0 ? "▲ supports gold up" : gimp < 0 ? "▼ supports gold down" : "■ neutral for gold"}</span>
        <span class="dim" title="${esc(it.basis || "")}">r ${isNum(it.corr) ? (it.corr >= 0 ? "+" : "") + it.corr.toFixed(2) : "—"} vs gold</span></div>
      ${lv && lv.est ? `<div class="dim mnote">${esc(estNote(it))}</div>` : ""}
      ${dirOnly !== null ? `<div class="dim mnote">live: T-note ${dirOnly > 0 ? "falling → yield rising" : dirOnly < 0 ? "rising → yield falling" : "flat"}</div>` : ""}
    </div>`;
  }).join("") + `<div class="mp-key dim" id="mp-key">24 h change · 2-day 15-minute line in colour, gold dashed grey · <span class="bull">green = supports gold up</span> · <span class="bear">red = supports gold down</span> · r = correlation of 15-minute returns with gold over the last day</div>`;
  mpKeyFill();
  updRPanelWatch();
}
// the key fills the rest of the grid's last row of tiles, so no tile slot stays empty (the space audit, 2026-12-15)
function mpKeyFill() {
  const el = $("#macro-panel"), k = $("#mp-key"); if (!el || !k) return;
  const cols = getComputedStyle(el).gridTemplateColumns.split(" ").filter(Boolean).length || 1;
  const n = el.querySelectorAll(":scope > .mbox").length, free = n % cols ? cols - (n % cols) : cols;
  k.style.gridColumn = `span ${free}`;
  k.classList.toggle("mp-key-cell", free < cols);
}

/* ---------- the right panel (operator 2026-12-09: "Add the right panel ... just like TradingView"): watchlist, gold
   details, the latest headline, performance and the gold sentiment gauge. DISPLAY ONLY: the header's price and change,
   the macro panel's values (live where the relay streams them, else its 15-minute data), the gauge computed below,
   and gold's reference closes and COMEX volume from macro_panel.json (`gold`). Nothing here votes, gates or signals;
   a missing value is "—", never filled in. ---------- */
const RP_WATCH = [["GC1", "GC1!"], ["JPYUSD", "JPYUSD"], ["EURUSD", "EURUSD"], ["US10Y", "US10Y"], ["DXY", "DXY"], ["NAS100", "NAS100"]];
const RP_PERF = ["1W", "1M", "3M", "6M", "YTD", "1Y"];
const kfmt = (x) => (!isNum(x) ? "—" : Math.abs(x) >= 1e6 ? (x / 1e6).toFixed(2) + "M" : Math.abs(x) >= 1e3 ? (x / 1e3).toFixed(2) + "K" : String(Math.round(x)));
const nfmt = (x, d) => (isNum(x) ? x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—");
const sgc = (x) => (isNum(x) && x > 0 ? "bull" : isNum(x) && x < 0 ? "bear" : "");
// a macro instrument's value now, as its macro-panel box shows it: live (relay) where streamed, else its 15-minute data.
// The change is from the last daily close (the close before the latest 17:00 New York rollover, macro_panel.prev_close),
// as TradingView's watchlist shows it (operator 2026-12-09); without one (an older file), the 24-hour change, said so.
function macroNow(it) {
  if (!it) return null;
  if (!it.ok) { const lv0 = liveMacro(it.key); return lv0 && isNum(lv0.v) ? { last: lv0.v, chg: null, pct: null, live: true } : null; }
  if (it.daily) return { last: it.last, chg: it.change, pct: it.ref ? it.change / it.ref * 100 : null, live: false, since: "prev obs." };
  const lv = liveMacro(it.key, it);
  const live = !!(lv && isNum(lv.v)), last = live ? lv.v : it.last;
  const base = isNum(it.prev_close) && it.prev_close ? it.prev_close : it.ref, chg = isNum(last) && isNum(base) ? last - base : null;
  return { last, chg, pct: base && isNum(chg) ? chg / base * 100 : null, live, est: !!(lv && lv.est),
    since: isNum(it.prev_close) && it.prev_close ? "the last daily close" : "24 hours ago" };
}
function showRPanel() { const t = $("#terminal"); if (t) t.classList.toggle("no-rpanel", S.toggles.panel === false || !!S.toggles.focus); }
// Focus (operator 2026-12-16: "enhance the size of chart for more better view on mobile screen while showing it
// horizontal"): the chart takes the full width; the right panel and the top strip are hidden until Focus is tapped
// again. The choice is remembered with the other toolbar toggles. Display only: nothing is computed or removed.
function applyFocus() { document.documentElement.classList.toggle("focus", !!S.toggles.focus); showRPanel(); }
function rpRow(sym, tip, last, chg, pct, dec, tag, sel) {
  return `<div class="rp-row${sel ? " sel" : ""}" title="${esc(tip)}"><span class="s">${esc(sym)}${tag ? `<i>${tag}</i>` : ""}</span>` +
    `<span class="n">${nfmt(last, dec)}</span><span class="n ${sgc(chg)}">${isNum(chg) ? (chg > 0 ? "+" : "") + nfmt(chg, dec) : "—"}</span>` +
    `<span class="n ${sgc(pct)}">${isNum(pct) ? fs(pct, 2) + "%" : "—"}</span></div>`;
}
function rpWatchHtml(D) {
  const q = goldQuote(D), items = (S.macroPanel && S.macroPanel.items) || [];
  const gold = rpRow("XAUUSD", "Gold spot (the header's price): change since the previous 17:00 New York close", q.p, q.chg, q.pct, 2, q.live ? "live" : "", true);
  return gold + RP_WATCH.map(([k, sym]) => {
    const it = items.find((x) => x.key === k), m = macroNow(it);
    const tip = it ? `${it.label} · ${it.symbol} · change since ${m ? m.since : "the last daily close"}${m && m.live ? (m.est ? " · live estimate" : " · live") : " · 15-minute data"}` : "not published yet";
    return rpRow(sym, tip, m && m.last, m && m.chg, m && m.pct, it ? it.dec : 2, m && m.live ? (m.est ? "est" : "live") : "", false);
  }).join("");
}
// COMEX gold futures beside spot in the XAUUSD box: the futures price, its change from the last daily close and its
// premium over the spot price now (futures carry interest to delivery, so they trade above spot)
function rpFutHtml(D) {
  const it = ((S.macroPanel && S.macroPanel.items) || []).find((x) => x.key === "GC1"), m = macroNow(it), p = goldQuote(D).p;
  if (!m || !isNum(m.last)) return `<span class="rp-k">Futures GC1!</span> <span class="dim">not published yet</span>`;
  const basis = isNum(p) ? m.last - p : null;
  return `<span class="rp-k">Futures GC1!</span> <b>${nfmt(m.last, 2)}</b> <span class="${sgc(m.chg)}">${isNum(m.chg) ? (m.chg > 0 ? "+" : "") + nfmt(m.chg, 2) : "—"} ${isNum(m.pct) ? fs(m.pct, 2) + "%" : ""}</span>` +
    ` <span class="dim">· ${isNum(basis) ? (basis >= 0 ? "+" : "−") + "$" + nfmt(Math.abs(basis), 2) + " over spot" : ""} · 15-minute data</span>`;
}
function updRPanelWatch() {
  const el = $("#rp-watch"), D = S.data; if (el && D) el.innerHTML = rpWatchHtml(D);
  const fe = $("#rp-fut"); if (fe && D) fe.innerHTML = rpFutHtml(D);
}
function rpPerfHtml(D) {
  const G = S.macroPanel && S.macroPanel.gold, P = G && G.perf, p = goldQuote(D).p;
  return RP_PERF.map((k) => {
    const r = P && P.refs && P.refs[k], v = r && isNum(r.close) && r.close && isNum(p) ? (p / r.close - 1) * 100 : null;
    const tip = r ? `${k}: the price now against the close of ${r.date} (${nfmt(r.close, 2)}), the last New York session before the period` : `${k}: no history`;
    return `<div class="rp-pf ${sgc(v)}" title="${esc(tip)}"><b>${isNum(v) ? fs(v, 2) + "%" : "—"}</b><span>${k}</span></div>`;
  }).join("");
}
function updRPanelGold() {
  const D = S.data; if (!D || !$("#rp-px")) return;
  const q = goldQuote(D);
  $("#rp-px").textContent = nfmt(q.p, 2);
  const ce = $("#rp-chg"); ce.textContent = isNum(q.chg) ? `${q.chg >= 0 ? "+" : ""}${nfmt(q.chg, 2)}  ${fs(q.pct, 2)}%` : "—"; ce.className = "rp-chg " + sgc(q.chg);
  const sess = (D.dashboard.session && D.dashboard.session.label) || "";
  const mk = $("#rp-mkt"); mk.textContent = q.closed ? "Market closed" : `Market open · ${QSESS[sess] || sess.toLowerCase() || "—"}`; mk.className = "rp-mkt " + (q.closed ? "closed" : "open");
  $("#rp-perf").innerHTML = rpPerfHtml(D);
  updRPanelWatch();
}
// The panel's own part (watchlist, XAUUSD details, news, performance) renders into #rp-top; the market brief (#brief,
// renderBrief) follows it in the same panel. The gold sentiment gauge with its details (.rp-gsw: #gold-arrows,
// renderGoldArrows) sits in the XAUUSD details, right under the live price (operator 2026-12-15: "move the gauge along
// with the live price"): the same node is moved into its slot on every render, so its renderer and open state stay.
function renderRPanel() {
  const el = $("#rp-top"), sc0 = $("#rp-in"), D = S.data; if (!el || !D) return;
  showRPanel();
  const G = S.macroPanel && S.macroPanel.gold, V = G && G.volume, M = D.meta;
  const src = M.synthetic ? "SYNTHETIC" : String(M.price_source || "").replace("twelvedata:", "Twelve Data ").replace("yahoo:", "Yahoo ");
  const vr = V && V.avg30 > 0 ? Math.min(V.today / V.avg30, 1) : 0;
  const vol = V ? `<div class="rp-vol" title="${esc(`${V.source}: this session (${V.session}) so far, as of ${tfmt(V.asof)}, against the mean of the previous ${V.n} sessions. Spot gold has no traded volume; TradingView's OANDA chart shows tick counts instead, so the numbers differ.`)}">
      <div><span class="rp-k">Volume</span><b>${kfmt(V.today)}</b></div><div class="r"><span class="rp-k">Avg. volume (30D)</span><b>${kfmt(V.avg30)}</b></div>
      <div class="rp-vbar"><span style="width:${(vr * 100).toFixed(1)}%"></span></div></div>`
    : `<div class="rp-vol"><span class="rp-k">Volume</span> <span class="dim">not published yet</span></div>`;
  const E = S.events, now = Date.now() / 1000, hl = E && Array.isArray(E.headlines) ? E.headlines[0] : null;
  const nx = E && Array.isArray(E.events) ? E.events.find((e) => e.t > now && e.impact === "High") : null;
  const safe = (u) => (/^https?:\/\//.test(u || "") ? u : "");
  const news = hl ? `<div class="rp-news"><div class="rp-k">News · ${esc(ago(hl.t * 1000))} · ${esc(hl.source || "")}</div>` +
      (safe(hl.link) ? `<a href="${esc(safe(hl.link))}" target="_blank" rel="noopener noreferrer nofollow">${esc(hl.title)}</a>` : `<span>${esc(hl.title)}</span>`) +
      `${nx ? `<div class="rp-k">Next high-impact: ${esc(nx.title)} in ${until(nx.t - now)}</div>` : ""}<a class="rp-more" href="#cal-card">More events ›</a></div>`
    : `<div class="rp-news"><div class="rp-k">News</div><span class="dim">${E ? "No gold / USD / rates headline in the last 48 h." : "Not published yet."}</span>` +
      `${nx ? `<div class="rp-k">Next high-impact: ${esc(nx.title)} in ${until(nx.t - now)}</div>` : ""}<a class="rp-more" href="#cal-card">More events ›</a></div>`;
  const sc = sc0 ? sc0.scrollTop : 0;
  const gsw = document.querySelector(".rp-gsw");
  if (gsw && el.contains(gsw)) gsw.remove();          // keep the gauge node: the panel's HTML is rewritten below
  el.innerHTML = `<div class="rp-hd" title="Gold and macro, display only. Change from the last daily close (17:00 New York), as TradingView; live = streaming, otherwise 15-minute data."><b>Watchlist</b><span class="dim">gold &amp; macro · display only</span></div>
    <div class="rp-cols"><span>Symbol</span><span>Last</span><span>Chg</span><span>Chg%</span></div>
    <div class="rp-sec">▾ GOLD &amp; MACRO</div>
    <div id="rp-watch">${rpWatchHtml(D)}</div>
    <div class="rp-note dim">Change from the last daily close (17:00 New York), as TradingView · <i>live</i> = streaming, otherwise 15-minute data</div>
    <div class="rp-det">
      <div class="rp-sym" title="Commodity · Spot"><span class="au">Au</span><b>XAUUSD</b></div>
      <div class="rp-desc">Gold Spot / U.S. Dollar · ${esc(src)}</div>
      <div class="rp-desc dim">Commodity · Spot</div>
      <div class="rp-pxl"><span id="rp-px" class="rp-px">—</span><small>USD</small></div>
      <div id="rp-chg" class="rp-chg">—</div>
      <div id="rp-mkt" class="rp-mkt">—</div>
      <div id="rp-gs-slot"></div>
      <div id="rp-fut" class="rp-fut" title="COMEX gold futures, the front month (Yahoo GC=F, delayed): the price, its change from the last daily close and its premium over the spot price now"></div>
      ${vol}
      ${news}
      <div class="rp-h rp-fold${foldIsOpen("perf") ? "" : " collapsed"}" role="button" tabindex="0" aria-expanded="${foldIsOpen("perf")}" aria-controls="rp-perf"><span class="chev">▸</span>Performance</div>
      <div class="rp-perf" id="rp-perf"${foldIsOpen("perf") ? "" : " hidden"}></div>
    </div>`;
  const slot = $("#rp-gs-slot");
  if (slot && gsw) slot.replaceWith(gsw);
  if (sc0) sc0.scrollTop = sc;
  updRPanelGold();
}

/* ---------- quote header (display only) ---------- */
// Previous trading day's close: the last bar before the latest New York 17:00 rollover (the engine's
// trading-day rule: a bar belongs to the date of its New York open time + 7 hours).
function prevDayClose(D) {
  const ch = D && D.chart; if (!ch || !ch.t || !ch.t.length) return null;
  const day = (t) => new Date(t * 1000 + 7 * 3600e3).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  const last = day(ch.t[ch.t.length - 1]);
  for (let i = ch.t.length - 2; i >= 0; i--) if (day(ch.t[i]) !== last) return ch.c[i];
  return null;
}
// The header's price: the live quote while the market is open, else the engine's last (or forming) close; the change
// against the previous trading day's close. The right panel shows the same numbers.
function goldQuote(D) {
  const closed = marketClosed(new Date());
  const fb = D.meta && D.meta.forming;
  const eng = fb && isNum(fb.c) ? fb.c : D.dashboard.close;
  const live = !closed && LIVE.px !== null && !LIVE.err ? LIVE.px : null;
  const p = isNum(live) ? live : eng, pc = prevDayClose(D), chg = isNum(p) && isNum(pc) ? p - pc : null;
  return { p, pc, chg, pct: isNum(chg) && pc ? chg / pc * 100 : null, closed, live: isNum(live) };
}
const QSESS = { ASIAN: "Asia", LONDON: "London", NY: "New York", "LON-KZ": "London killzone", "LON-FIX": "London fix",
  "LON-CL": "London close", "NY-KZ": "New York killzone", KZ: "killzone", OFF: "off-session" };
let QPREV = null;
function renderQuote() {
  const D = S.data, pxEl = $("#q-px"), chEl = $("#q-chg"), mk = $("#q-mkt"); if (!D || !pxEl) return;
  const { p, pc, closed } = goldQuote(D);
  pxEl.textContent = isNum(p) ? p.toFixed(2) : "—";   // the feed price (the MT5 offset applies to plan levels only)
  pxEl.classList.remove("up", "dn");
  if (isNum(QPREV) && isNum(p) && p !== QPREV) pxEl.classList.add(p > QPREV ? "up" : "dn");
  QPREV = p;
  if (isNum(p) && isNum(pc)) {
    const d = p - pc;
    chEl.textContent = `${d >= 0 ? "+" : ""}${d.toFixed(2)}  ${d >= 0 ? "+" : ""}${(d / pc * 100).toFixed(2)}%`;
    chEl.className = d >= 0 ? "bull" : "bear";
  } else { chEl.textContent = "—"; chEl.className = "muted"; }
  const sess = (D.dashboard.session && D.dashboard.session.label) || "";
  mk.textContent = closed ? "Market closed" : `Open · ${QSESS[sess] || sess.toLowerCase() || "—"}`;
  mk.className = "mkt " + (closed ? "closed" : "open");
  mk.title = closed ? "Spot gold is shut Friday 17:00 to Sunday 18:00 New York and daily 17:00-18:00." : `Session of the last closed ${D.meta.tf} bar (engine label ${sess}).`;
  updDashPrice();
  updRPanelGold();
}
function renderHeader() {
  const D = S.data; if (!D) return;
  const M = D.meta;
  $("#engine-ver").textContent = "Institutional gold analytics";
  $("#engine-ver").title = `engine ${M.engine_version} · schema B${M.schema_build} · config ${M.config_hash}`;
  $(".brand").title = $("#engine-ver").title;          // the tagline is hidden on the compact header; the version stays on hover
  const fr = freshness();
  $("#updated").textContent = ago(M.generated_utc) + (fr && fr.behind >= 2 ? ` · ${fr.behind} bars behind` : "");
  const chip = $("#chip-updated");
  chip.classList.remove("ok", "stale", "bad");
  chip.classList.add(M.synthetic ? "bad" : fr && fr.behind >= 2 ? "stale" : "ok");
  chip.title = `Last confirmed ${M.tf} bar closed ${new Date(M.last_bar_close).toUTCString()}. Markets close at weekends, so a weekend gap is expected.`;
  $("#source").textContent = M.synthetic ? "SYNTHETIC" : M.price_source.replace("yahoo:", "Yahoo ").replace("twelvedata:", "Twelve Data ");
  $("#freeze").textContent = D.holdout && D.holdout.freeze_utc ? new Date(D.holdout.freeze_utc).toISOString().slice(0, 16).replace("T", " ") + " UTC" : "—";
  const pend = D.holdout && D.holdout.freeze_utc && Date.now() < Date.parse(D.holdout.freeze_utc);
  $("#freeze-lbl").textContent = pend ? "holdout starts" : "holdout since";
  const b = [];
  if (M.synthetic) b.push(`<div class="banner synthetic"><b>SYNTHETIC DATA.</b> This build was generated offline from simulated prices to exercise the engine. Nothing on this page describes the real gold market.</div>`);
  if (S.index && S.index.errors && Object.keys(S.index.errors).length) b.push(`<div class="banner error"><b>Pipeline errors:</b> ${Object.entries(S.index.errors).map(([k, v]) => esc(k + ": " + v)).join(" · ")}</div>`);
  if (!M.synthetic && M.price_source.includes("GC=F")) b.push(`<div class="banner info">Price source is <b>COMEX gold futures</b> (spot XAU/USD was unavailable). Futures trade at a premium to spot; set the <b>MT5 offset</b> to your broker's difference. Add a free Twelve Data key to use spot.</div>`);
  if (M.volume_source && M.volume_source.startsWith("NONE")) b.push(`<div class="banner error">No volume source: volume-gated signals (BOS, displacement, climax) cannot fire.</div>`);
  $("#banners").innerHTML = b.join("");
  renderQuote();
}

/* ---------- side panels ---------- */
/* ---------- arm H2 "Sweep and Value" (pre-registered, Amendment 5; computed by quantum/arm_h2.py) ---------- */
// Pine v76: the last signal's age, outcome and LIVE / STALE (report.signal_status). A stale signal is grey, so an old
// SELL never reads as a live one while price moves the other way.
function sigStatus(p, D) {
  const s = p && p.status; if (!s) return "";
  const mins = (Date.now() / 1000 - (p.t + D.meta.tf_sec)) / 60;
  const ago = mins < 90 ? `${Math.max(0, Math.round(mins))} min ago` : mins < 48 * 60 ? `${(mins / 60).toFixed(1)} h ago` : `${Math.round(mins / 1440)} d ago`;
  return `<div class="sigst ${s.stale ? "stale" : p.dir === "LONG" ? "bull" : "bear"}" title="Stale after ${s.stale_bars} bars, when the trade is over, or when the trend vote no longer agrees (display only; the rule is unchanged)">` +
    `${s.stale ? "○ STALE" : "● LIVE"} · ${s.bars} bar${s.bars === 1 ? "" : "s"} · ${ago} · ${esc(s.outcome)}${s.stale && s.why.length ? " · " + esc(s.why.join(", ")) : ""}</div>`;
}
/* ---------- arm H5 "High confidence" (Amendment 10; quantum/arm_h5.py): the engine's own signal only when every layer agrees ---------- */
function renderH5() {
  const D = S.data, el = $("#h5"), st = $("#h5-state"); if (!el || !D) return;
  const H = D.h5;
  if (!H || H.error) { el.innerHTML = `<span class="muted">${H ? "H5 error: " + esc(H.error) : "Appears after the next pipeline run."}</span>`; st.textContent = "—"; return; }
  const ck = H.checklist || {}, sc = (c) => Object.values(c || {}).filter(Boolean).length;
  const side = H.signal_now ? (H.signal_now.dir === "LONG" ? "long" : "short") : sc(ck.long) >= sc(ck.short) ? "long" : "short";
  const c = ck[side] || {}, other = side === "long" ? "short" : "long";
  const htfTxt = (ck.htf_live || []).length ? (ck.htf_live || []).map((k) => `${k === "240" ? "4H" : "1D"} ${f(ck.htf_scores[k], 0)}`).join(" · ") : "none live on this timeframe";
  const RULES = [["engine", "The model itself gives a " + (side === "long" ? "BUY" : "SELL") + " (all its checks passed)"],
    ["conviction", `Full conviction: bias ${side === "long" ? "BULL" : "BEAR"} (not just “-ish”)`],
    ["htf", `4-hour and daily trends agree (${htfTxt})`], ["macro", "Macro vote agrees (dollar, yields, silver …)"],
    ["session", "London or New York hours"]];
  const rows = RULES.map(([k, t]) => `<li class="${c[k] ? "ok" : "bad"}"><span class="sr">${c[k] ? "met:" : "missing:"}</span>${esc(t)}</li>`).join("");
  const now = H.signal_now, last = H.last_signal, p = now || last;
  st.textContent = now ? `${now.dir === "LONG" ? "BUY" : "SELL"} NOW` : "NO TRADE"; st.className = "pill " + (now ? (now.dir === "LONG" ? "bull" : "bear") : "");
  const plan = p ? `<div class="why"><b>${now ? "Signal now" : "Last signal"}:</b> ${esc(p.dir)} ${tfmt(p.t)} · entry ${px(p.entry)} · stop ${px(p.sl)} · target 1 ${px(p.tp1)} · target 2 ${px(p.tp2)}${sigStatus(p, D)}</div>` : `<div class="why dim">No H5 signal on this timeframe in the chart's history yet.</div>`;
  const fw = H.forward || {}, is = H.in_sample || {}, fr = H.freeze || {};
  const rec = (m) => m.n ? `${m.n} trades · ${f(m.win_rate, 0)}% won · average ${fs(m.avg_r, 2)} R · profit factor ${f(m.profit_factor, 2)}` : "no closed trades yet";
  el.innerHTML = `<div class="why"><div class="rhead"><b>${side === "long" ? "Long" : "Short"} side · ${sc(c)} of 5 met</b>${ruleMeter(sc(c), 5)}<span class="dim">${other} side ${sc(ck[other])} of 5</span></div><ul class="gates">${rows}</ul></div>` + plan +
    `<div class="why"><b>Live record</b> (since ${fr.freeze_utc ? tfmt(Date.parse(fr.freeze_utc) / 1000) : "—"}; only this counts): ${rec(fw)}.<br><span class="dim">Past data (${esc(D.meta.tf)}): ${rec(is)}.</span></div>` +
    `<div class="why note-h5"><b>Read this before trading.</b> H5 takes a trade only when all five agree, so it is rare: a few per month at most, often none. No rule wins every trade, and a 90% win rate is not promised. It is judged on its 1-hour live record after 30 trades: average R above 0 and profit factor at least 1.2. Risk only what a stop-out can cost you.</div>`;
}
/* ---------- B31b-SHADOW-FWD (research/registrations/B31b-SHADOW-FWD.json): forward shadow test of B31's entry modules ---------- */
/* ---------- C1 (quantum/confirm_entry.py snapshot): the phone's decision, from the same records and with the same text ----------
   index.json -> alerts.c1. The decision word is computed once, in Python, for the phone and for this card; an ENTRY ELIGIBLE
   alert is valid for fresh_sec after its confirming close, so a page left open past that time shows NO TRADE like the next run. */
/* ---------- Workstream 4: key zones and structure (NON-DIRECTIONAL MONITORING; quantum/keyzones.py) ---------- */
// The price the distances are measured from, best first: the MT5 broker's bid / ask (when MetaApi is connected), a
// reference provider's bid / ask, the live chip's mid, else the run's own price. Only the broker's is executable.
function zonePrice(Z) {
  const k = S.mt5feed && S.mt5feed.status === "OK" ? S.mt5feed.tick || {} : {};
  if (isNum(k.bid) && isNum(k.ask)) return { bid: k.bid, ask: k.ask, mid: (k.bid + k.ask) / 2, broker: true, src: "your MT5 broker's bid / ask (MetaApi): executable" };
  const o = ((S.ref && S.ref.observations) || []).find((x) => isNum(x.bid) && isNum(x.ask) && String(x.status).toUpperCase() === "OK");
  if (o) return { bid: o.bid, ask: o.ask, mid: (o.bid + o.ask) / 2, src: `${o.provider_id} bid / ask: a reference, not your broker's executable price` };
  if (isNum(LIVE.px)) return { mid: LIVE.px, src: (LIVE.src === "stream" ? "streaming mid" : "gold-api mid") + ": not an executable bid / ask" };
  return { mid: Z.price.px, src: Z.price.source };
}
function zonesCard(Z) {
  if (!Z) return "";
  if (!Z.ok) return `<h4>Key zones · monitoring only</h4><p class="muted pa-note">Not available in this run${Z.error || Z.why ? ": " + esc(Z.error || Z.why) : ""}.</p>`;
  const P = zonePrice(Z), off = P.broker ? Number(S.mt5 || 0) : 0, m = P.mid;      // broker prices: compare with the offset applied
  const all = [...(Z.above || []), ...(Z.at || []), ...(Z.below || [])].map((z) => {
    const lo = z.lo + off, hi = z.hi + off, where = lo > m ? "above" : hi < m ? "below" : "at";
    return { ...z, where, d: where === "above" ? lo - m : where === "below" ? m - hi : 0 };
  }).sort((a, b) => b.lo - a.lo);
  const role = (z) => (z.where === "above" ? '<b class="bear">resistance</b>' : z.where === "below" ? '<b class="bull">support</b>' : "<b>price inside</b>");
  const stCls = { FRESH: "bull", TESTED: "", WEAKENED: "warn", BROKEN: "warn", INVALIDATED: "bear" };
  const rows = all.map((z) => `<tr><td>${px(z.lo)}–${px(z.hi)}<div class="dim">${esc(z.label)} · since ${tfmt(z.t_known, true)}</div></td>
    <td>${role(z)}<div class="${stCls[z.state] || "dim"}">${esc(z.state.toLowerCase())}</div><div class="dim">${z.touches} visit${z.touches === 1 ? "" : "s"}${z.inside ? " (one in progress)" : ""}: ${z.rejections} rejected, ${z.acceptances} accepted</div></td>
    <td>${z.d ? "$" + f(z.d, 2) : "inside"}<div class="dim">${isNum(Z.atr15) && Z.atr15 > 0 ? f(z.d / Z.atr15, 2) + " ATR" : ""}</div></td>
    <td>$${f(z.width, 2)} <span class="dim">(${f(z.width_atr, 2)} ATR)</span><div class="dim">beyond: ${isNum(z.room_beyond) ? "$" + f(z.room_beyond, 2) + " to the next zone" : "no further zone"}</div></td></tr>`).join("");
  const S_ = Z.structure || {}, st = Object.values(S_).filter(Boolean).map((x) => `${esc(x.tf)} ${esc(x.pattern)}, EMA ${esc(x.stack || "—")}${x.last_structure ? ` · last ${esc(x.last_structure.type)}${x.last_structure.dir === 1 ? "▲" : "▼"} ${tfmt(x.last_structure.t, false)}` : ""}`).join(" · ");
  const ctx = Z.context || {}, W = Z.watch || {};
  const bid = isNum(P.bid) ? `${px(P.bid - off)} / ${px(P.ask - off)}` : px(m - off);
  const wl = (W.log || []).slice(0, 4).map((e) => `${tfmt(e.bar_t + 900, false)} ${esc(e.kind.toLowerCase())} ${px(e.lo)}–${px(e.hi)}${e.fresh ? "" : " (late: not sent)"}`).join(" · ");
  return `<h4>Key zones · monitoring only, not an entry</h4>
    ${kv([["Price used", `${bid} <span class="dim">${esc(P.src)}${Z.stale ? ' · <b class="warn">zones STALE: the newest 15m bar is old</b>' : ""}</span>`],
      ["Room", `${isNum(Z.room_up) ? "$" + f(Z.room_up, 2) : "—"} to the nearest resistance · ${isNum(Z.room_down) ? "$" + f(Z.room_down, 2) : "—"} to the nearest support <span class="dim">(at the run's price)</span>`],
      ["Bearish context", (ctx.bearish || []).length ? `<b class="bear">${esc(ctx.bearish.join(", "))}</b>` : "none"],
      ["Bullish context", (ctx.bullish || []).length ? `<b class="bull">${esc(ctx.bullish.join(", "))}</b>` : "none"],
      ["Structure", st || "—"],
      ["Directional entries", `<b class="warn">DISABLED</b> <span class="dim">${esc(Z.directional || "")}</span>`],
      ["Zone watch", `${W.mode === "phone" ? `phone ON (at most ${W.cap} a day; today ${W.today || 0})` : W.mode === "site" ? "website only" : "OFF"}${wl ? " · " + wl : ""}`]])}
    <div class="scroll"><table class="yt"><tr><th>Zone</th><th>Role · state</th><th>Distance</th><th>Width · room</th></tr>${rows}</table></div>
    <p class="muted pa-note">${esc(Z.rules || "")}</p>`;
}
// C1 probability (operator 2026-12-03): the MEASURED chance of each target before the $13 stop, as published by
// quantum/confirm_entry.py (alerts.c1.prob, BASE-RATES); per entry, the break-even and expected result at its own cost
// (alerts.c1.open[].odds). This card only prints those numbers: it computes no probability of its own.
function probTxt(P) {
  if (!P || !P.rates) return "not published in this run";
  const R = P.rates, n = Object.values(R).map((v) => v[1]);
  const pc = (k) => (R[k] ? `${f(100 * R[k][0] / R[k][1], 1)}%` : "—");
  return `+$10 before the stop ${pc("10")} · +$13 ${pc("13")} · +$15 ${pc("15")} · +$20 ${pc("20")} <span class="dim">(measured on ` +
    `${Math.min(...n).toLocaleString("en-US")}-${Math.max(...n).toLocaleString("en-US")} gold entries per target, 2020-26, ` +
    `$${f(P.sl, 0)} stop; no setup tested beats it)</span>`;
}
function oddsTxt(O) {
  if (!Array.isArray(O) || !O.length) return "";
  return O.map((r) => (!isNum(r.rate) ? `${esc(r.label)}: not measured for this stop` :
    `${esc(r.label)} +$${f(r.dist, 0)}: ${f(100 * r.rate, 1)}%` + (isNum(r.break_even) && isNum(r.expected_usd) ?
      ` vs break-even ${f(100 * r.break_even, 1)}% → ${r.expected_usd >= 0 ? "+" : "−"}$${f(Math.abs(r.expected_usd), 0)} per trade` : ""))).join(" · ");
}
function c1Card(C) {
  if (!C || !C.on) return "";
  const D = C.decision || {}, nowS = Date.now() / 1000;
  const passed = (D.word === "BUY" || D.word === "SELL") && isNum(D.until) && nowS > D.until;
  const word = passed ? "NO TRADE" : D.word || "NO TRADE";
  const why = passed ? `no new entry: the entry window of setup #${D.id} passed at ${tfmt(D.until)}` : D.why || "";
  const pill = word === "BUY" ? "bull" : word === "SELL" ? "bear" : word === "WAIT" ? "warn" : "";
  const sd = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const usd0 = (x) => (isNum(x) ? "$" + Math.round(x).toLocaleString("en-US") : "—");
  const ladder = (x) => [10, 15, 20].map((lv) => { const cf = x.conf, t = (x.touch || {})[String(lv)];
    const st = cf && cf.move >= lv - 1e-9 ? '<b class="bull">closed beyond</b>' : isNum(t) ? `touched ${tfmt(t, false)}, no close beyond` : "not reached";
    return `+$${lv} ${px(x.p0 + x.dir * lv)} ${st}`; }).join(" · ");
  const R = C.record || {}, V = C.validation || {}, v = (V.rows || {})[String(C.min_usd)];
  const rec = R.decided ? `TP1 first ${R.tp1} of ${R.decided} decided${R.wilson ? ` (95% ${pct(100 * R.wilson[0])}–${pct(100 * R.wilson[1])})` : ""}` : "none decided yet";
  const val = v ? `${esc(V.ref)}: a $${f(C.min_usd, 0)} confirming close reached TP1 first in ${v.tp1} of ${v.n} (${pct(100 * v.tp1 / v.n)}; break-even about ${pct(100 * V.break_even)}), net ${fs(v.net_r, 2)} R (${fs(v.boot95[0], 2)} to ${fs(v.boot95[1], 2)}), p ${f(v.holm_p, 2)}: <b>not supported</b>`
    : `no validation run at a $${f(C.min_usd, 0)} confirming close`;
  const gapOf = (x) => (x.phone || []).find((l) => l.indexOf("GAP RISK: ") === 0);
  const phone = (x) => (x.phone && x.phone.length ? `<details class="cf-ev" data-k="c1-${x.id}"><summary class="dim">The phone alert, as sent</summary><p class="muted pa-note">${x.phone.map(esc).join("<br>")}</p></details>` : "");
  const block = (x) => { const p = x.plan, cf = x.conf, nw = cf && cf.now, parts = p && p.cost_parts;
    const pend = x.status === "PENDING";
    return `<div class="kv"><div>Setup</div><div>#${x.id} · ${esc(x.tf)} ${sd(x.dir)} · signal bar closed ${tfmt(x.t_close)} · <b>${pend ? "WAIT, not an entry" : esc(x.status === "ACTIVE" ? "ENTRY ELIGIBLE" : x.status)}</b></div>
      <div>Trigger price</div><div>${px(x.p0)}</div>
      <div>Confirmation price</div><div>${cf ? `${px(cf.px)} at ${tfmt(cf.t)} · +$${f(cf.move, 2)} (${esc(cf.tier)})` : `needs a 15m close at or ${x.dir === 1 ? "above" : "below"} ${px(x.p0 + x.dir * x.x)} (+$${f(x.x, 0)}); cancelled at ${px(x.p0 - x.dir * C.inv_usd)} (−$${f(C.inv_usd, 0)}) or on a 15m structure break the other way`}</div>
      <div>+$10 / +$15 / +$20</div><div>${ladder(x)}</div>${p ? `
      <div>Entry</div><div><b>${px(p.entry)}</b> <span class="dim">(the confirming close)</span></div>
      <div>Stop-loss / invalidation</div><div>${px(p.sl)}</div>
      <div>Targets</div><div>TP1 ${px(p.tp1)}${isNum(p.tp2) ? ` (close half) · TP2 ${px(p.tp2)} (the rest; stop to the entry after TP1)` : ""}</div>
      <div>Latest price at the alert</div><div>${nw ? `${px(nw.px)} <span class="dim">(${nw.live ? "live quote" : "last closed bar"} read ${tfmt(nw.t_px, false)})</span> · left from it: TP1 $${f((p.tp1 - nw.px) * x.dir, 2)}${isNum(p.tp2) ? `, TP2 $${f((p.tp2 - nw.px) * x.dir, 2)}` : ""}, the stop $${f((nw.px - p.sl) * x.dir, 2)}` : "not available in that run"}</div>
      <div>Lot · largest loss</div><div>${f(p.lot, 2)} lot · ${usd0(p.risk_usd)} at the stop, costs included <span class="dim">(budget ${usd0(p.budget)} = ${f(p.risk_pct, 1)}% of ${usd0(p.account)})</span></div>
      ${gapOf(x) ? `<div>Gap risk</div><div class="warn">${esc(gapOf(x).slice(10))}</div>` : ""}
      ${oddsTxt(x.odds) ? `<div>Chance · break-even · expected</div><div>${oddsTxt(x.odds)}</div>` : ""}
      <div>Net reward · R:R</div><div>${usd0(p.reward_both_usd)} if every target is reached${isNum(p.tp2) ? `, ${usd0(p.reward_tp1_usd)} if TP1 then back to the entry` : ""} · net R:R ${f(p.rr_net, 2)}</div>
      <div>Costs per oz, round trip</div><div>${parts ? `spread $${f(parts.spread, 2)} + slippage $${f(parts.slippage, 2)} + commission $${f(parts.commission, 2)} = ` : ""}$${f(p.size_cost_oz, 2)} = ${usd0(p.cost_usd)} <span class="dim">(${parts ? "research model" : "the higher of your cost and the research model"}; not broker-verified; the feed has no bid / ask)</span></div>
      <div>Valid until</div><div>${tfmt(cf.t + C.fresh_sec)} <span class="dim">(${Math.round(C.fresh_sec / 60)} min after the confirming close; later: NO TRADE on this alert)</span></div>` : `
      <div>Expires</div><div>after 96 15m bars without a confirming close <span class="dim">(24 market hours: not before ${tfmt(x.expires_not_before)})</span></div>`}
      <div>Data source</div><div>${esc(x.src || "not recorded")}, 15m bars</div>${x.why ? `
      <div>Result</div><div>${esc(x.why)}</div>` : ""}</div>${phone(x)}`; };
  const open = (C.open || []).map(block).join("");
  const RS = { TP2: "bull", BE: "", SL: "bear", AMBIGUOUS: "bear", TIMEOUT: "", INVALIDATED: "", EXPIRED: "", REJECTED: "warn" };
  const rows = (C.recent || []).map((x) => `<tr><td>#${x.id} ${esc(x.tf)} ${sd(x.dir)}<div>${tfmt(x.t_close)}</div></td><td>${px(x.p0)}</td>
    <td>${x.conf ? `${px(x.conf.px)} (+$${f(x.conf.move, 2)})` : "—"}</td><td><b class="${RS[x.status] || ""}">${esc(x.status === "INVALIDATED" ? "CANCELLED" : x.status)}</b><div>${esc(x.why || "")}</div></td></tr>`).join("");
  return `<h4>The phone's decision now</h4>
    <div class="kv"><div>Decision</div><div><span class="pill ${pill}">${esc(word)}</span> ${esc(why)}${!passed && isNum(D.until) ? ` · valid until ${tfmt(D.until)}` : ""}</div>
      <div>Status of every alert</div><div><b class="warn">RECORD — NOT A VALIDATED SIGNAL</b> <span class="dim">(the first line of every phone alert)</span></div>
      <div>Probability (measured)</div><div>${probTxt(C.prob)}</div>
      <div>Validation reference</div><div>${val}</div>
      <div>Live record of these entries</div><div>${rec} <span class="dim">(${R.entries || 0} entered, ${R.open || 0} open, ${R.timeout || 0} timed out; descriptive, no verdict)</span></div>
      <div>As of</div><div>${isNum(C.t) ? tfmt(C.t) : "—"} <span class="dim">(the engine run that wrote this page)</span></div></div>
    ${open || '<p class="muted pa-note">No setup is open: no qualifying opportunity. The phone is silent until the engine signals.</p>'}
    ${rows ? `<h4>Finished setups</h4><div class="scroll"><table class="yt"><tr><th>Setup</th><th>Trigger</th><th>Confirmed</th><th>Result</th></tr>${rows}</table></div>` : ""}
    <p class="muted pa-note">A setup is not an entry. Only a 15m close $${f(C.min_usd, 0)} beyond the trigger, with every check passed, is ENTRY ELIGIBLE; the plan is then
      recalculated from that close. ${esc(C.evidence || "")}</p>`;
}
/* ---------- W5 Entry Price Intelligence (quantum/entry_intel.py; index.json -> alerts.entry_intel) ----------
   The band is computed in Python from the alert's own stop, targets and lot (the same rules as the phone alert); this card
   only prints it. It is not recomputed from the browser's live price: that is another feed, and the band is often under $1. */
function entryIntelCard(EI) {
  if (!EI || !EI.on) return "";
  if (!EI.ok) return `<h4>Entry price check</h4><p class="muted pa-note">Not available in this run${EI.error || EI.why ? ": " + esc(EI.error || EI.why) : ""}.</p>`;
  const sd = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const usd0 = (x) => (isNum(x) ? "$" + Math.round(x).toLocaleString("en-US") : "—");
  const W = { "WITHIN PLAN": "bull", RESIZE: "warn", "OUTSIDE PLAN": "bear", "NOT CHECKED": "" };
  const nowS = Date.now() / 1000;
  const live = (EI.live || []).map((a) => {
    const b = a.band || {}, buy = a.dir === 1, worse = buy ? "above" : "below";
    const passed = isNum(a.until) && nowS > a.until;
    const farWhy = b.far_by === "budget"
      ? `$${f(b.budget_worse_usd, 2)} ${worse} the entry: beyond it the loss at the stop exceeds ${usd0(a.budget)}, costs included`
      : `beyond it net R:R falls below ${f(EI.rr_min, 1)}`;
    const at = isNum(a.px)
      ? `${px(a.px)} <span class="dim">(feed mid, ${a.live ? "live 5m bar" : "last closed bar"}, ${Math.round(a.age_sec / 60)} min old)</span> · <span class="pill ${W[a.word] || ""}">${esc(a.word)}</span>${(a.why || []).length ? " " + esc(a.why.join("; ")) : ""}`
      : `<span class="pill">${esc(a.word)}</span> ${esc((a.why || []).join("; "))}`;
    const rows = [["Setup", `#${a.id} · ${esc(a.tf)} ${sd(a.dir)} · alert entry ${px(a.entry)} · valid until ${tfmt(a.until)}${passed ? ' · <b class="warn">window passed: NO TRADE on this alert</b>' : ""}`],
      [`${buy ? "Highest BUY" : "Lowest SELL"} price that keeps the plan`, `${px(b.far_px)} at the alert's ${f(a.lot_alert, 2)} lot <span class="dim">(${farWhy})</span> · ${px(b.far_resized_px)} with the lot resized <span class="dim">(beyond it net R:R falls below ${f(EI.rr_min, 1)} with the alert's targets, or TP1 is reached)</span>`],
      ["Stop / TP1 of the alert", `${px(b.stop)} / ${px(b.tp1)} <span class="dim">(fixed at the confirming close; a ${buy ? "lower" : "higher"} entry keeps them and risks less)</span>`],
      ["At this run's price", at]];
    if (isNum(a.dist_usd)) {
      const dev = a.dev_usd >= 0 ? `$${f(a.dev_usd, 2)} better` : `$${f(-a.dev_usd, 2)} worse`;
      const loss = isNum(a.loss_alert_lot) ? ` · loss at the stop ${usd0(a.loss_alert_lot)} at ${f(a.lot_alert, 2)} lot · ${f(a.lot_budget, 2)} lot keeps ${usd0(a.loss_lot_budget)} · net R:R ${f(a.rr_now, 2)} · costs ${pct(100 * a.cost_share)} of that loss` : "";
      rows.push(["Entered at that price", `stop $${f(a.dist_usd, 2)} away · ${dev} than the alert${loss}`]);
    }
    return kv(rows);
  }).join("");
  const RES = { TP: "bull", SL: "bear", AMBIGUOUS: "bear" };
  const race = (r) => (r ? ["10", "15", "20"].map((k) => { const v = r.res[k];
    return v ? `<b class="${RES[v[0]] || ""}">${v[0] === "AMBIGUOUS" ? "AMB" : v[0]}</b>` : '<span class="dim">open</span>'; }).join(" · ") +
    `<div class="dim">MFE $${f(r.mfe, 2)} · MAE $${f(r.mae, 2)}</div>` : '<span class="dim">no entry</span>');
  const rows = (EI.paths || []).map((x) => `<tr><td>#${x.id} ${esc(x.tf)} ${sd(x.dir)}<div>${tfmt(x.t_close)}</div></td><td>${px(x.p0)}<div>${race(x.p0_race)}</div></td>
    <td>${x.entry_race ? px(x.entry_race.e) : "—"}<div>${race(x.entry_race)}</div></td><td>${esc(x.c1 === "INVALIDATED" ? "CANCELLED" : x.c1 || "")}${isNum(x.used_share) ? `<div class="dim">${pct(100 * x.used_share)} of the move from the signal used before the entry</div>` : ""}</td></tr>`).join("");
  const SM = EI.summary || {};
  const one = (k, lbl) => { const s = (SM[k] || {}).per || {};
    return `${lbl}: ` + ["10", "15", "20"].map((t) => { const u = s[t] || {};
      return u.n ? `+$${t} first ${u.tp} of ${u.n}${u.wilson ? ` (95% ${pct(100 * u.wilson[0])}–${pct(100 * u.wilson[1])})` : ""}, ${fs(u.mean_r, 2)} R` : `+$${t}: none decided`; }).join(" · "); };
  const wt = SM.waiting_10 || {};
  const log = (EI.log || []).slice(0, 5).map((e) => `${tfmt(e.t, false)} #${e.id} ${esc(e.word.toLowerCase())}${isNum(e.px) ? " at " + px(e.px) : ""}`).join(" · ");
  const info = [["Record so far", `${one("p0_race", "From the signal close")}<br>${one("entry_race", "From the alert entry")}`],
    ["Waiting for confirmation", wt.n ? `${wt.n} confirmed setup${wt.n === 1 ? "" : "s"}: the alert entry minus the signal close, at +$10, ${fs(wt.mean_diff_r, 2)} R on average` : "no confirmed setup decided yet"],
    ["Status", `<b class="warn">RECORD, NOT A VALIDATED SIGNAL</b> <span class="dim">(since ${isNum(EI.since) ? tfmt(EI.since) : "—"}; descriptive, no verdict, no probability)</span>`]];
  if (log) info.push(["Decision record", log]);
  return `<h4>Entry price check · arithmetic of the alert's plan, not a forecast</h4>
    ${live || '<p class="muted pa-note">No ENTRY ELIGIBLE alert is inside its window: nothing to check.</p>'}
    <p class="muted pa-note">Compare these limits with your platform's <b>ask</b> for a BUY and <b>bid</b> for a SELL. The run's price is the
      data feed's mid and the costs are a model: no broker bid / ask is connected, so no spread is measured. A fill beyond the limit means the
      alert's plan no longer holds at that price: resize, or NO TRADE. The planned loss is not a maximum: a gap through the stop loses more.</p>
    ${rows ? `<h4>Path record: from the signal close and from the alert entry</h4><div class="scroll"><table class="yt"><tr><th>Setup</th><th>From the signal close (+$10 · +$15 · +$20)</th><th>From the alert entry</th><th>C1 result</th></tr>${rows}</table></div>` : ""}
    ${kv(info)}
    <p class="muted pa-note">${esc(EI.rules || "")} ${esc(EI.evidence || "")}</p>`;
}
// W7 level names (quantum/breakouts.py NAMES, short), shared by the breakout / sweep cards and the chart's sweep marks
const SWEEP_NAMES = { PWH: "prev week high", PWL: "prev week low", PDH: "prev day high", PDL: "prev day low", ASH: "Asia high", ASL: "Asia low",
  LOH: "London high", LOL: "London low", NYH: "New York high", NYL: "New York low", EQH: "equal highs", EQL: "equal lows",
  RGH: "range high", RGL: "range low", SWH: "swing high", SWL: "swing low",
  // amendment A5 (operator 2026-12-20): previous month, the day so far, the session in progress so far
  PMH: "prev month high", PML: "prev month low", CDH: "day high so far", CDL: "day low so far", AXH: "Asia high so far",
  AXL: "Asia low so far", LXH: "London high so far", LXL: "London low so far", NXH: "New York high so far", NXL: "New York low so far" };
const SWEEP_TF = { "15m": "M15", "30m": "M30", "1h": "H1", "4h": "H4" };
/* ---------- Workstream 7: M15 / M30 / H1 / H4 breakout monitor (quantum/breakouts.py; index.json -> alerts.breakouts) ----------
   Monitoring, not an entry: every M15 / M30 / H1 / H4 close beyond a level (amendment A2 added H1 / H4), its stages and what reached the phone. ENTRY READY is
   SHADOW (computed, recorded, shown here, never sent): no breakout entry has been validated. */
function breakoutsCard(BK) {
  if (!BK || !BK.on) return "";
  const TFL = { "15m": "M15", "30m": "M30", "1h": "H1", "4h": "H4" };
  const title = (BK.tfs && BK.tfs.length ? BK.tfs : ["M15", "M30"]).join(" / ");
  if (BK.ok === false) return `<h4>Breakouts ${esc(title)}</h4><p class="muted pa-note">Not available in this run${BK.error ? ": " + esc(BK.error) : ""}.</p>`;
  const C = BK.counts || {};
  const sd = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const NM = SWEEP_NAMES;
  const PH = { SENT: "sent to server (accepted)", LATE: "late, not sent", SITE: "website only", SEND_FAILED: "send failed", DUE: "due" };
  const kvs = (o) => Object.entries(o || {}).map(([k, v]) => `${esc(k)} ${v}`).join(" · ") || "none";
  const stg = (e) => ["DETECTED", "CONFIRMED", "RETEST", "MOVE10", "MOVE15", "MOVE20", "FAILED", "CLOSED"].filter((k) => e.stages[k]).map((k) => {
    const s = e.stages[k], lbl = k === "RETEST" ? "retest held" : k === "CONFIRMED" ? `confirmed (${(s.how || "").toLowerCase()})`
      : k.startsWith("MOVE") ? `+$${k.slice(4)} reached (E1)` : k.toLowerCase();
    const ph = e.phone && e.phone[k] ? ` <span class="dim">[${esc(PH[e.phone[k]] || e.phone[k])}]</span>` : "";
    return `${esc(lbl)} ${tfmt(s.t, false)}${ph}`; }).join("<br>");
  const RES = { TP: "bull", SL: "bear", AMBIGUOUS: "bear" };
  const SS = { ASIAN: "Asia", LONDON: "London", "LONDON+NY": "London+NY", "NEW YORK": "New York", OFF: "other" };
  const one = (name, x) => {
    if (!x) return "";
    const out = !(x.D > 0) ? '<span class="dim">not raced (no valid stop)</span>' : x.fill === "MISSED" ? '<span class="dim">not filled (limit expired)</span>' : !x.fill ? '<span class="dim">waiting for fill</span>'
      : ["10", "15", "20"].map((k) => { const v = x.res && x.res[k]; return v ? `<b class="${RES[v[0]] || ""}">${v[0] === "AMBIGUOUS" ? "AMB" : v[0]}</b>` : '<span class="dim">open</span>'; }).join(" · ");
    return `<div><b>${name}</b> ${px(x.entry)} SL ${px(x.stop)} <span class="dim">($${f(x.D, 2)}, ${f(x.lots, 2)} lot)</span></div>
      <div>${x.ready ? "rule checks passed (shadow only)" : '<span class="warn">NO TRADE: ' + esc((x.why || []).join("; ")) + "</span>"}</div>
      <div class="dim">+$10 · +$15 · +$20: ${out}</div>`; };
  const shadow = (e) => (e.shadow && (e.shadow.E1 || e.shadow.E2)) ? one("E1 market", e.shadow.E1) + one("E2 limit at level", e.shadow.E2) : '<span class="dim">—</span>';
  const rows = (BK.events || []).slice(0, 20).map((e) => `<tr><td>${esc(TFL[e.tf] || e.tf)} ${sd(e.dir)}<div>${tfmt(e.t_close)}</div><div class="dim">${esc(SS[e.sess] || e.sess || "")}</div></td>
    <td>${px(e.ref)}<div class="dim">${esc(NM[e.ref_kind] || e.ref_kind)}${e.levels && e.levels.length > 1 ? ` +${e.levels.length - 1} more` : ""}</div></td>
    <td>${stg(e)}</td><td>${shadow(e)}</td></tr>`).join("");
  const P = C.phone || {};
  return `<h4>Breakouts ${esc(title)} · monitoring, not an entry</h4>
    ${kv([["Phone", BK.mode === "phone" ? "ON: every breakout, confirmation, retest and failure (all sessions)" : BK.mode === "site" ? "website only" : "OFF"],
      [`Last ${C.days || 7} days`, `${C.events || 0} breakouts · ${kvs(C.by_tf)} · ${kvs(C.by_dir)}`],
      ["By session", kvs(C.by_session)],
      ["What happened", `${C.confirmed || 0} confirmed · ${C.retest_held || 0} retests held · ${C.failed_before || 0} failed before confirmation (false breakouts) · ${C.failed_after || 0} failed after it`],
      ["Phone delivery", `${P.SENT || 0} sent to server (accepted) · ${P.LATE || 0} late (not sent) · ${P.SEND_FAILED || 0} send failed${P.SITE ? ` · ${P.SITE} website only` : ""} <span class="dim">(accepted by the ntfy server; delivery to the phone and display on it are not verifiable)</span>`],
      ["ENTRY READY", `<b class="warn">SHADOW</b> <span class="dim">computed and recorded, never sent: no breakout entry is validated</span>`]])}
    ${rows ? `<div class="scroll"><table class="yt"><tr><th>Breakout</th><th>Level</th><th>Stages [phone]</th><th>Shadow entries (not validated, never sent)</th></tr>${rows}</table></div>` : '<p class="muted pa-note">No breakout since this monitor started.</p>'}
    <p class="muted pa-note">${esc(BK.rules || "")} ${esc(BK.shadow || "")} Shadow results are raced on closed 15m bars, each target on its own against the stop: TP = target first, SL = stop first, AMB = both in one bar (counted as the stop). Feed mid prices with a cost model; no broker bid / ask is connected, and the planned loss is not a maximum (gaps).</p>`;
}
/* ---------- W7 amendment A3: every 15m sweep (quantum/sweeps.py; index.json -> alerts.sweeps) ----------
   Monitoring, not an entry: a 15m bar that trades beyond a live M15 / M30 / H1 / H4 level and closes back inside, then
   whether +$10 / +$15 / +$20 came before the wick was retaken. Counts only; nothing here is a probability. */
function sweepsCard(SW) {
  if (!SW || !SW.on) return "";
  if (SW.ok === false) return `<h4>Sweeps (15m)</h4><p class="muted pa-note">Not available in this run${SW.error ? ": " + esc(SW.error) : ""}.</p>`;
  const TFL = { "15m": "M15", "30m": "M30", "1h": "H1", "4h": "H4" };
  const NM = SWEEP_NAMES;
  const PH = { SENT: "sent to server (accepted)", LATE: "late, not sent", SITE: "website only", SEND_FAILED: "send failed", DUE: "due" };
  const SS = { ASIAN: "Asia", LONDON: "London", "LONDON+NY": "London+NY", "NEW YORK": "New York", OFF: "other" };
  const sd = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const LBL = { SWEEP: "sweep", MOVE10: "+$10 reached", MOVE15: "+$15 reached", MOVE20: "+$20 reached", FAILED: "failed (wick retaken)", CLOSED: "24 h over" };
  const stg = (e) => Object.keys(LBL).filter((k) => e.stages[k]).map((k) => {
    const ph = e.phone && e.phone[k] ? ` <span class="dim">[${esc(PH[e.phone[k]] || e.phone[k])}]</span>` : "";
    return `${esc(LBL[k])} ${tfmt(e.stages[k].t, false)}${ph}`; }).join("<br>");
  const lvls = (e) => (e.levels || []).map((x) => `${esc(TFL[x.tf] || x.tf)} ${esc(NM[x.kind] || x.kind)} ${px(x.price)}`).join("<br>");
  const rows = (SW.events || []).slice(0, 20).map((e) => `<tr><td>${sd(e.dir)} <span class="dim">reversal</span><div>${tfmt(e.t_close)}</div><div class="dim">${esc(SS[e.sess] || e.sess || "")}</div></td>
    <td>${lvls(e)}</td><td>wick ${px(e.wick)}<div>close ${px(e.close)}</div><div class="dim">+$10/15/20: ${[10, 15, 20].map((T) => px(e.close + e.dir * T)).join(" / ")}</div></td>
    <td>${stg(e)}</td></tr>`).join("");
  const R = SW.record || {};
  const cell = (r, T) => { const x = (r || {})[T] || {}; return x.decided ? `${x.target_first}/${x.decided}${x.wilson95 ? ` <span class="dim">(${f(100 * x.wilson95[0], 0)}–${f(100 * x.wilson95[1], 0)}%)</span>` : ""}` : "—"; };
  const rec = ["15m", "30m", "1h", "4h", "ALL", "A5"].filter((k) => k !== "A5" || R.A5).map((k) => `<tr><td>${esc(TFL[k] || (k === "A5" ? "New levels (A5): month, day / session so far" : R.A5 ? "All original levels" : "All"))}</td><td>${(R[k] || {}).sweeps || 0}</td><td>${cell(R[k], "10")}</td><td>${cell(R[k], "15")}</td><td>${cell(R[k], "20")}</td></tr>`).join("");
  return `<h4>Sweeps on every 15m close · monitoring, not an entry</h4>
    ${kv([["Phone", SW.mode === "phone" ? "ON: every sweep, then +$10 / +$15 / +$20 reached or failed" : SW.mode === "site" ? "website only" : "OFF"],
      ["Evidence", `<span class="warn">${esc(SW.evidence || "")}</span>`]])}
    <div class="scroll"><table class="yt"><tr><th>Level timeframe</th><th>Sweeps</th><th>+$10 first / decided</th><th>+$15</th><th>+$20</th></tr>${rec}</table></div>
    ${rows ? `<div class="scroll"><table class="yt"><tr><th>Sweep</th><th>Levels swept</th><th>Prices</th><th>Stages [phone]</th></tr>${rows}</table></div>` : '<p class="muted pa-note">No sweep since this monitor started.</p>'}
    <p class="muted pa-note">${esc(SW.rules || "")} Counted on closed 15m bars: a bar touching both the target and the wick counts as failed. Feed mid prices; your MT5 prices differ by the spread and the MT5 offset.</p>`;
}
function shadowCard(SH) {
  if (!SH) return "";
  if (SH.error || SH.status) return `<h4>Entry-module forward test (B31b)</h4><p class="muted">${esc(SH.error || SH.status)}</p>`;
  const NAME = { A: "A sweep reversal", B: "B continuation after a grab", C: "C breakout and retest", D: "D VWAP reversion",
                 E: "E session expansion", ALL: "All modules" };
  const rate = (u, k) => (isNum(u.tp_rate && u.tp_rate[k]) ? pct(100 * u.tp_rate[k]) : "—");
  const rows = ["A", "B", "C", "D", "E", "ALL"].map((k) => { const u = SH.units[k] || {};
    const pill = u.verdict === "SUPPORTED" ? "bull" : (u.verdict === "NOT SUPPORTED" || u.verdict === "INSUFFICIENT") ? "bear" : "warn";
    return `<tr><td>${esc(NAME[k])}</td><td>${u.setups || 0} <span class="dim">(${isNum(u.per_day) ? u.per_day : 0}/day)</span></td>
      <td>${u.n || 0} / ${SH.look}</td><td>${rate(u, 0)} · ${rate(u, 1)} · ${rate(u, 2)}</td>
      <td>${isNum(u.control_tp1_rate) ? pct(100 * u.control_tp1_rate) : "—"}</td>
      <td>${isNum(u.ladder_usd) ? (u.ladder_usd >= 0 ? "+" : "−") + "$" + Math.abs(u.ladder_usd).toFixed(0) : "—"}</td>
      <td><span class="pill ${pill}">${esc(u.verdict || "COLLECTING")}</span></td></tr>`; }).join("");
  return `<h4>Entry-module forward test (registered ${esc(SH.id)})</h4>
    <div class="scroll"><table class="yt"><tr><th>Module</th><th>Setups</th><th>Trades decided</th><th>+$10 · +$15 · +$20 first</th>
      <th>Coin-flip control +$10</th><th>Ladder per trade at $650 risk</th><th>Verdict</th></tr>${rows}</table></div>
    <p class="muted pa-note">B31's five entry modules, recorded live since ${isNum(SH.started_utc) ? tfmt(SH.started_utc) : "—"} (${SH.trading_days || 0} trading days),
      with no alerts. Each trade is compared with the same moment, stop and targets in a coin-flip direction. A module is judged once,
      at ${SH.look} decided trades (deadline ${esc(SH.deadline)}). Until then these are counts, not probabilities to trade on.</p>`;
}
/* ---------- arm H6 "No score veto" (Amendment 12; quantum/arm_h6.py), closed by Amendment F: its final live record ---------- */
function renderH6() {
  const D = S.data, el = $("#h6"), st = $("#h6-state"); if (!el || !D) return;
  const H = D.h6;
  if (!H || H.error || !H.closed) { el.innerHTML = `<span class="muted">${H && H.error ? "H6 error: " + esc(H.error) : "Appears after the next pipeline run."}</span>`; st.textContent = "—"; return; }
  const fw = H.forward || {}, fr = H.freeze || {};
  st.textContent = "CLOSED"; st.className = "pill";
  el.innerHTML = `<div class="why"><b>Closed.</b> ${esc(H.closed)}</div>` +
    `<div class="why"><b>Final live record</b> (from ${fr.freeze_utc ? tfmt(Date.parse(fr.freeze_utc) / 1000) : "—"}): ` +
    `${fw.n ? `${fw.n} trades · ${f(fw.win_rate, 0)}% won · average ${fs(fw.avg_r, 2)} R · profit factor ${f(fw.profit_factor, 2)}` : "no closed trades"}.</div>`;
}
function renderH2() {
  const D = S.data, el = $("#h2"), st = $("#h2-state"); if (!el || !D) return;
  const H = D.h2;
  if (!H || H.error) { el.innerHTML = `<p class="muted">${esc((H && H.error) || "not published yet")}</p>`; st.textContent = "—"; st.className = "pill"; return; }
  const now = H.signal_now, ck = H.checklist || {};
  const open = (H.open || [])[0];
  // backtest.simulate holds one position at a time: a same-side signal while H2 is already in a trade
  // is not taken, so the open trade's levels are the ones that count.
  const held = !!(now && open && open.dir === now.dir && Date.parse(open.entry_time) / 1000 < now.t);
  st.textContent = now ? `${now.dir} ${held ? "held" : "signal"}` : "no setup"; st.className = "pill " + (now ? (now.dir === "LONG" ? "bull" : "bear") : "");
  const score = (c) => (c ? Object.values(c).filter(Boolean).length : 0);
  // The side shown: the live signal's side; else the side the trend rule favours; else the side with
  // more rules met. (Showing the higher count alone put "Long side" on screen in a clear downtrend.)
  const tl = !!(ck.long && ck.long.trend), ts = !!(ck.short && ck.short.trend);
  const side = now ? (now.dir === "LONG" ? "long" : "short") : tl !== ts ? (tl ? "long" : "short")
    : score(ck.long) >= score(ck.short) ? "long" : "short", c = ck[side] || {};
  const other = side === "long" ? "short" : "long";
  const rows = (H.rules || []).map(([k, lt, stx]) => `<li class="${c[k] ? "ok" : "bad"}"><span class="sr">${c[k] ? "met:" : "missing:"}</span>${esc(side === "short" ? stx : lt)}</li>`).join("");
  const p = now || H.last_signal;
  const planHtml = p ? `<div class="why"><b>${now ? "Signal now" : "Last signal"}${held ? " (not taken)" : ""}:</b> ${esc(p.dir)} ${tfmt(p.t)} · entry ${px(p.entry)} · SL ${px(p.sl)} · TP1 ${px(p.tp1)} · TP2 ${px(p.tp2)} <span class="dim">(sweep bar ${tfmt(p.sweep_t)})</span>${sigStatus(p, D)}` +
    (held ? ` <span class="warn">H2 already holds this ${esc(open.dir)} since ${tfmt(Date.parse(open.entry_time) / 1000)}; it takes one position at a time, so the open trade below is the one that counts.</span>` : "") + `</div>` : "";
  const openHtml = open ? `<div class="why"><b>Open H2 trade:</b> ${esc(open.dir)} since ${tfmt(Date.parse(open.entry_time) / 1000)} · entry ${px(open.entry)} · SL ${px(open.sl)} · TP1 ${px(open.tp1)}</div>` : "";
  const nm = H.next_move_in_sample || {}, fw = H.forward || {}, fr = H.freeze || {};
  const next = nm.n ? `After ${nm.n} past H2 signals on ${esc(D.meta.tf)} (in-sample): TP1 reached first ${f(nm.tp1_first_pct, 0)}%, stop first ${f(nm.stop_first_pct, 0)}%, mean ${fs(nm.mean_r, 2)} R, median ${fs(nm.median_r, 2)} R, about ${f(nm.avg_bars, 0)} bars to the exit.` : "No past H2 signals on this timeframe yet.";
  const fwd = fw.n ? `${fw.n} closed · win ${f(fw.win_rate, 0)}% · mean ${fs(fw.avg_r, 2)} R · PF ${f(fw.profit_factor, 2)}` : "no closed trades yet";
  el.innerHTML = `<div class="why"><div class="rhead"><b>${esc(side === "long" ? "Long" : "Short")} side · ${score(c)}/5 rules met</b>${ruleMeter(score(c), 5)}<span class="dim">${other} side ${score(ck[other])}/5</span></div><ul class="gates">${rows}</ul></div>` + planHtml + openHtml +
    `<div class="why"><b>Next movement:</b> ${next} <span class="dim">Small samples: a pattern, not a forecast.</span></div>` +
    `<div class="why"><b>Forward record</b> (since ${fr.freeze_utc ? tfmt(Date.parse(fr.freeze_utc) / 1000) : "—"}; only this counts): ${fwd}. Decision on 1H after 50 trades (Amendment 5).</div>`;
}

/* ---------- arm H3 "Sweep-to-Value" (the Pine line's H2 rule; Amendment 7; computed by quantum/arm_h3.py) ---------- */
function renderH3() {
  const D = S.data, el = $("#h3"), st = $("#h3-state"); if (!el || !D) return;
  const H = D.h3;
  if (!H || H.error) { el.innerHTML = `<p class="muted">${esc((H && H.error) || "not published yet")}</p>`; st.textContent = "—"; st.className = "pill"; return; }
  const now = H.signal_now, ck = H.checklist || {}, open = (H.open || [])[0];
  // one position at a time (backtest.simulate): a same-side signal while H3 already holds a trade is not taken
  const held = !!(now && open && open.dir === now.dir && Date.parse(open.entry_time) / 1000 < now.t);
  st.textContent = now ? `${now.dir} ${held ? "held" : "signal"}` : "no setup"; st.className = "pill " + (now ? (now.dir === "LONG" ? "bull" : "bear") : "");
  const keys = (H.rules || []).map((r) => r[0]);
  const score = (c) => (c ? keys.filter((k) => c[k]).length : 0);
  const tl = !!(ck.long && ck.long.trend), ts = !!(ck.short && ck.short.trend);
  const side = now ? (now.dir === "LONG" ? "long" : "short") : tl !== ts ? (tl ? "long" : "short")
    : score(ck.long) >= score(ck.short) ? "long" : "short", c = ck[side] || {};
  const other = side === "long" ? "short" : "long";
  const rows = (H.rules || []).map(([k, lt, stx]) => `<li class="${c[k] ? "ok" : "bad"}"><span class="sr">${c[k] ? "met:" : "missing:"}</span>${esc(side === "short" ? stx : lt)}</li>`).join("");
  const sc = ck.scores || {};
  const trendLine = `<span class="dim">trend scores 1H ${f(sc["60"], 0)} · 4H ${f(sc["240"], 0)} · 1D ${f(sc.D, 0)} · swing ${side === "long" ? "low " + px(ck.swing_low) : "high " + px(ck.swing_high)}</span>`;
  const p = now || H.last_signal;
  const planHtml = p ? `<div class="why"><b>${now ? "Signal now" : "Last signal"}${held ? " (not taken)" : ""}:</b> ${esc(p.dir)} ${tfmt(p.t)} · entry ${px(p.entry)} · SL ${px(p.sl)} · TP1 ${px(p.tp1)} · TP2 ${px(p.tp2)} <span class="dim">(swept ${px(p.swept)})</span>${sigStatus(p, D)}` +
    (held ? ` <span class="warn">H3 already holds this ${esc(open.dir)} since ${tfmt(Date.parse(open.entry_time) / 1000)}; it takes one position at a time, so the open trade below is the one that counts.</span>` : "") + `</div>` : "";
  const openHtml = open ? `<div class="why"><b>Open H3 trade:</b> ${esc(open.dir)} since ${tfmt(Date.parse(open.entry_time) / 1000)} · entry ${px(open.entry)} · SL ${px(open.sl)} · TP1 ${px(open.tp1)}</div>` : "";
  const nm = H.next_move_in_sample || {}, fw = H.forward || {}, fr = H.freeze || {};
  const next = nm.n ? `After ${nm.n} past H3 signals on ${esc(D.meta.tf)} (in-sample): TP1 reached first ${f(nm.tp1_first_pct, 0)}%, stop first ${f(nm.stop_first_pct, 0)}%, mean ${fs(nm.mean_r, 2)} R, median ${fs(nm.median_r, 2)} R, about ${f(nm.avg_bars, 0)} bars to the exit.` : "No past H3 signals on this timeframe yet.";
  const fwd = fw.n ? `${fw.n} closed · win ${f(fw.win_rate, 0)}% · mean ${fs(fw.avg_r, 2)} R · PF ${f(fw.profit_factor, 2)}` : "no closed trades yet";
  el.innerHTML = `<div class="why"><div class="rhead"><b>${side === "long" ? "Long" : "Short"} side · ${score(c)}/${keys.length} rules met</b>${ruleMeter(score(c), keys.length)}<span class="dim">${other} side ${score(ck[other])}/${keys.length}</span></div><ul class="gates">${rows}</ul>${trendLine}</div>` + planHtml + openHtml +
    `<div class="why"><b>Next movement:</b> ${next} <span class="dim">Small samples: a pattern, not a forecast.</span></div>` +
    `<div class="why"><b>Forward record</b> (since ${fr.freeze_utc ? tfmt(Date.parse(fr.freeze_utc) / 1000) : "—"}; only this counts): ${fwd}. Decision on 1H after 50 trades (Amendment 7).</div>`;
}

/* ---------- Market Brief: the six answers a trader needs in the first seconds (display only) ----------
   Everything here is read from what the engine already published for the last closed bar; nothing is
   forecast here. "Where it is heading" is the engine's own lean and liquidity reach, not a prediction. */
const IC = {
  up: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 11 8 5l5 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  dn: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 5l5 6 5-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  side: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 8h12M10 4l4 4-4 4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  drop: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2s4.5 5 4.5 8a4.5 4.5 0 0 1-9 0C3.5 7 8 2 8 2Z" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
  target: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="8" cy="8" r="2.4" fill="currentColor"/></svg>',
  hand: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="3" width="10" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>',
  plan: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3h10M3 8h10M3 13h6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
};
const htfDir = (sc) => (!isNum(sc) || sc === 50 ? "n/a" : sc >= 60 ? "up" : sc <= 40 ? "down" : "mixed");
function lastSweep(D) {
  const ch = D.chart, sw = (D.markers || []).filter((m) => m.type === "SWEEP");
  if (!sw.length) return null;
  const m = sw[sw.length - 1], i = ch.t.indexOf(m.t);
  // which pool it took: the PDH/PWH (PDL/PWL) level the wick went through, closest to the wick
  const cands = m.dir < 0 ? [["PDH", ch.pdh], ["PWH", ch.pwh]] : [["PDL", ch.pdl], ["PWL", ch.pwl]];
  let pool = m.dir < 0 ? "PMH" : "PML", lvl = null;
  if (i >= 0) for (const [nm, arr] of cands) {
    const v = arr && arr[i];
    if (isNum(v) && (m.dir < 0 ? m.px >= v : m.px <= v) && (lvl === null || Math.abs(m.px - v) < Math.abs(m.px - lvl))) { pool = nm; lvl = v; }
  }
  return { ...m, pool, lvl, barsAgo: i >= 0 ? ch.t.length - 1 - i : null };
}
// LAST SWEEP tile: the newest of the engine's pool sweep (previous day / week / month) and the W7 sweep monitor's
// (alerts.sweeps.events: any live M15 / M30 / H1 / H4 level, the sweeps the phone gets). The developed line's tile is its
// pivot sweep (the ✕ markers); the pool sweep alone missed today's swing / session sweeps (audit 2026-12-02).
function lastSweepAny(D, SW) {
  const e1 = lastSweep(D), tf = D.meta.tf_sec;
  const a = e1 ? { dir: e1.dir, lvl: isNum(e1.lvl) ? e1.lvl : e1.px, wick: e1.px, t: e1.t, tc: e1.t + tf,
    name: lvl(e1.pool), src: "engine pool sweep" } : null;
  const evs = SW && Array.isArray(SW.events) ? SW.events.filter((e) => isNum(e.t) && isNum(e.t_close) && (e.dir === 1 || e.dir === -1)) : [];
  const w = evs.reduce((m, e) => (!m || e.t_close > m.t_close ? e : m), null);
  const b = w ? { dir: w.dir, lvl: isNum(w.ref) ? w.ref : w.wick, wick: w.wick, t: w.t, tc: w.t_close,
    name: `${SWEEP_TF[w.ref_tf] || w.ref_tf || ""} ${SWEEP_NAMES[w.ref_kind] || w.ref_kind || ""}`.trim(), src: "15m sweep monitor (phone)" } : null;
  return a && b ? (b.tc > a.tc ? b : a) : a || b;
}
function nextLevels(D, price) {
  const d = D.dashboard, lq = d.liquidity || {}, P = lq.pools || {}, st = d.struct || {};
  const L = [["PDH", P.PDH], ["PDL", P.PDL], ["PWH", P.PWH], ["PWL", P.PWL], ["PMH", P.PMH], ["PML", P.PML], ["EQH", P.EQH], ["EQL", P.EQL],
    ["Day high", lq.cdh], ["Day low", lq.cdl], ["Swing high", st.swing_res], ["Swing low", st.swing_sup]].filter(([, v]) => isNum(v));
  const uniq = (arr) => arr.filter((x, k) => !arr.slice(0, k).some((y) => Math.abs(y[1] - x[1]) < 0.01));
  const above = uniq(L.filter(([, v]) => v > price).sort((a, b) => a[1] - b[1]));
  const below = uniq(L.filter(([, v]) => v < price).sort((a, b) => b[1] - a[1]));
  return { above, below };
}
// The live price for display: fresh (< 2 min) and the market open; otherwise null.
function livePrice() {
  if (marketClosed(new Date()) || LIVE.px === null || LIVE.err) return null;
  return Date.now() - (LIVE.rx || LIVE.t) < 120000 ? LIVE.px : null;
}
// 1-second clock: live badge, countdown to the bar close and to the next engine refresh.
function tickClock() {
  const D = S.data, lv = $("#brief-live"), ck = $("#brief-clock"); if (!D || !lv || !ck) return;
  const closed = marketClosed(new Date()), now = Date.now();
  if (closed) { lv.className = "lpill off"; lv.textContent = "Market closed"; }
  else if (livePrice() !== null) {
    const age = Math.max(0, (now - (LIVE.rx || LIVE.t)) / 1000), src = LIVE.src === "stream" && streaming() ? "ticks" : "gold-api · 5 s";
    lv.className = "lpill on"; lv.textContent = `Live · ${src} · ${age < 10 ? age.toFixed(1) : Math.round(age)} s ago`;
  } else { lv.className = "lpill stale"; lv.textContent = "Live price unavailable"; }
  const tf = D.meta.tf_sec, t = now / 1000, nextClose = (Math.floor(t / tf) + 1) * tf;
  const mmss = (x) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, "0")}`;
  // the scheduler dispatches at :01 / :16 / :31 / :46; a run takes about 2-3 minutes to publish
  const d0 = new Date(now), m = d0.getUTCMinutes(), slot = [1, 16, 31, 46].find((x) => x > m);
  const disp = new Date(Date.UTC(d0.getUTCFullYear(), d0.getUTCMonth(), d0.getUTCDate(), d0.getUTCHours() + (slot === undefined ? 1 : 0), slot === undefined ? 1 : slot) + 180000);
  ck.textContent = closed ? "updates resume when the market reopens" : `${D.meta.tf} candle closes in ${mmss(nextClose - t)} · next model update ≈ ${tfmt(disp.getTime() / 1000, false)}`;
}
setInterval(tickClock, 1000);
/* ---------- plain language: the names a reader needs, the abbreviation the chart uses in brackets ---------- */
// [plain name, the chart's abbreviation or ""]
const LEVEL = { PDH: ["Yesterday's high", "PDH"], PDL: ["Yesterday's low", "PDL"], PWH: ["Last week's high", "PWH"], PWL: ["Last week's low", "PWL"],
  PMH: ["Last month's high", "PMH"], PML: ["Last month's low", "PML"], EQH: ["Equal highs", "EQH"], EQL: ["Equal lows", "EQL"],
  CDH: ["Today's high", "CDH"], CDL: ["Today's low", "CDL"], "Day high": ["Today's high", "CDH"], "Day low": ["Today's low", "CDL"],
  VAH: ["Value-area high", "VAH"], VAL: ["Value-area low", "VAL"], POC: ["Busiest price by GC futures volume, last 100 bars", "POC"], "Internal high": ["Recent swing high", ""],
  "Internal low": ["Recent swing low", ""], "Swing high": ["Swing high", ""], "Swing low": ["Swing low", ""], "2R": ["2 × the stop distance", ""] };
const lvl = (k) => (LEVEL[k] ? LEVEL[k][0] + (LEVEL[k][1] ? ` (${LEVEL[k][1]})` : "") : k);   // "Equal lows (EQL)"
const REGIME = { ABNORMAL: "unusually volatile", COMPRESS: "quiet, compressing", EXPANSION: "expanding", "STRONG TR": "strong trend", "WEAK TR": "weak trend", RANGE: "ranging" };
const STRUCT = { BOS: "break of structure", CHoCH: "change of character", MSS: "structure shift" };
const BIAS = { BULL: "bullish", BEAR: "bearish", "BULL-ISH": "slightly bullish", "BEAR-ISH": "slightly bearish", RANGE: "ranging", NEUTRAL: "neutral" };
const EXIT = { SL: "stopped out", SL_GAP: "stopped out at the open (price gapped through the stop)", BE: "closed at break-even after TP1", BE_GAP: "closed at the open below break-even (price gapped)", TP2: "reached TP2", FLIP: "closed by an opposite signal", OPEN: "still open" };
function whyPlain(w) {                              // the engine's short WAIT reason, in words
  if (!w) return "";
  let m;
  if ((m = w.match(/^SESS (\d+)\/(\d+)/))) return `outside London / New York hours (session quality ${m[1]} of ${m[2]} needed)`;
  if ((m = w.match(/^TREND (\d+)\/(\d+)/))) return `trend not strong enough (${m[1]} of ${m[2]} needed)`;
  return { "HTF-OPP": "the higher timeframes point the other way", "NO-TRIGGER": "waiting for a trigger candle", "OLD-BAR": "data is not current",
    DD: "drawdown lock", NEWS: "news block" }[w] || w;
}
/* ---------- Playbook: conditional directions when the engine has no signal ----------
   The playbook is arm H4 (pre-registered, Amendment 8; quantum/arm_h4.py): the pipeline publishes the
   triggers for the next bar from the last closed bar, and the same rule is measured as a forward test, so
   what is shown is what is measured. Here only the live "away" distance and the side order are added. */
function playbook(D, price) {
  const H = D.h4, pb = H && !H.error ? H.playbook : null, d = D.dashboard;
  if (!pb) return null;
  const NM = { "Day high": "CDH", "Day low": "CDL" };          // the chart's and the price axis's names for the same levels
  const nm = (s) => NM[s] || s;
  const live = (x) => (x ? { ...x, tname: nm(x.tname), tp1n: nm(x.tp1n), tp2n: nm(x.tp2n), dist: isNum(price) ? x.trigger - price : null } : null);
  const primary = Math.abs(d.bull_score - d.bear_score) < 5 ? 0 : d.bull_score > d.bear_score ? 1 : -1;
  return { sell: live(pb.sell), buy: live(pb.buy), primary, a: pb.atr, stopD: pb.stop_dist, lowSession: d.session && d.session.quality < 30 };
}
// H4's record in one line: the forward record decides (15m, Amendment 8); in-sample is history only
// H4's live record is conclusively negative (Amendment 8: N >= 50 and the mean-R 95% interval wholly below 0)
// research/03 §7: the archived record of the previous engine counts too (shown separately, never pooled)
const losingRec = (r) => r && r.n >= 50 && isNum(r.t_stat) && r.t_stat <= -2;
const h4Losing = (D) => { const H = D.h4 || {}; return losingRec(H.forward) || losingRec(H.previous); };
function h4rec(D) {
  const H = D.h4; if (!H || H.error) return "These triggers are tracked as a test (arm H4).";
  const fw = H.forward || {}, is = H.in_sample || {}, pv = H.previous;
  const pvName = pv ? `previous engine${pv.engine_version ? " " + esc(pv.engine_version.replace("Q7.2-", "")) : ""}, archived` : "";
  const full = `Arm H4 (Amendment 8). Forward (current engine): ${fw.n ? `${fw.n} closed, win ${f(fw.win_rate, 0)}%, mean ${fs(fw.avg_r, 2)} R, profit factor ${f(fw.profit_factor, 2)}` : "no closed trades yet"}` +
    (pv && pv.n ? `. Forward (${pvName}, ${String(pv.from || "").slice(0, 10)} to ${String(pv.to || "").slice(0, 10)}): ${pv.n} closed, win ${f(pv.win_rate, 0)}%, mean ${fs(pv.avg_r, 2)} R, t ${f(pv.t_stat, 2)}, profit factor ${f(pv.profit_factor, 2)}` : "") +
    (is.n ? `. In-sample (this chart's stored history, re-simulated): ${is.n} trades, ${f(is.win_rate, 0)}% ended positive, mean ${fs(is.avg_r, 2)} R after costs, profit factor ${f(is.profit_factor, 2)}` : "") +
    ". A trade 'ends positive' when its final net R, after the TP1 half and costs, is above zero. Judged on 15m after 50 forward trades. Research: research/03.";
  const neg = (fw.n >= 50 ? fw.avg_r : pv && pv.n >= 50 ? pv.avg_r : is.avg_r) < 0;
  const lose = losingRec(fw) ? { r: fw, w: "Live record" } : losingRec(pv) ? { r: pv, w: `Forward record (${pvName})` } : null;
  if (lose)
    return `<span title="${esc(full)}"><b class="bear">Verdict: losing.</b> ${lose.w}: ${lose.r.n} trades, ${f(lose.r.win_rate, 0)}% ended positive, average ${fs(lose.r.avg_r, 2)} R after costs; the whole 95% range is below zero.</span> <b class="warn">Do not trade these triggers; read them only as nearby levels.</b>`;
  const rec = fw.n ? `Live record: ${fw.n} trades, ${f(fw.win_rate, 0)}% ended positive.` : "Live record (current engine): tracking started, no closed trades yet.";
  const prevTxt = pv && pv.n ? ` Before the restart (${pvName}): ${pv.n} trades, ${f(pv.win_rate, 0)}% ended positive, ${fs(pv.avg_r, 2)} R per trade.` : "";
  return `<span title="${esc(full)}">${rec}${prevTxt}${is.n ? ` In past data (in-sample): ${is.n} trades from these triggers, ${f(is.win_rate, 0)}% ended positive, ${fs(is.avg_r, 2)} R per trade after costs.` : ""}</span>` +
    (neg ? ' <b class="warn">On average they have lost money: treat them as levels to watch, not as signals.</b>' : "");
}
// F3 / F2 (proposed amendment, docs/PLATFORM.md D-15): only the TQ floor and the risk lock block a signal; the EV and score
// flags are shadow values (computed, not applied), so they are never given as the reason for NO TRADE.
const vetoes = (d) => [d.tq_floor_veto ? "TQ below floor" : "", d.risk && d.risk.lock ? "risk lock" : ""].filter(Boolean).join(", ");
const shadowVetoes = (d) => [d.ev_veto ? "EV<0" : "", d.cal_veto ? "P<min" : ""].filter(Boolean).join(" · ");
// Reward:risk from the expected ENTRY (research/03 §2): the trade enters at the close beyond the trigger, so the stop
// is farther and the target nearer than from the trigger. Live price when it is already through; otherwise the trigger
// plus the median overshoot of this chart's past triggers (h4.entry_overshoot, in stop distances).
function rrEntry(x, ov, through, price) {
  const D = Math.abs(x.trigger - x.stop); if (!(D > 0) || !isNum(x.tp1)) return null;
  if (through && isNum(price)) { const r = Math.abs(price - x.stop); return r > 0 && (x.tp1 - price) * x.dir > 0 ? { v: Math.abs(x.tp1 - price) / r, how: "from the live price" } : null; }
  if (!isNum(ov)) return null;
  const v = (Math.abs(x.tp1 - x.trigger) / D - ov) / (1 + ov);
  return { v, how: `from a typical entry (the close lands a median ${f(ov, 2)} stop distances past the trigger)` };
}
// IA-04 (audit 2026-11-14): the engine's levels (structure / ATR stop, liquidity targets; the engine's EV gate is computed
// on them) are not the plan the phone sends (fixed dollars, index.json -> alerts.plans.cfg). Wherever levels are shown,
// the engine's are named "engine" and the phone's plan is shown beside them.
function myPlanPx(dir, entry) {
  const c = S.index && S.index.alerts && S.index.alerts.plans && S.index.alerts.plans.cfg;
  if (!c || !isNum(entry) || !(c.lot > 0) || !(c.sl_usd > 0) || !(c.tp_usd > 0)) return null;
  const oz = c.lot * 100, d = dir < 0 ? -1 : 1;
  return { sl: entry - d * c.sl_usd / oz, tp1: entry + d * c.tp_usd / oz, tp2: c.tp2_usd > c.tp_usd ? entry + d * c.tp2_usd / oz : null, lot: c.lot };
}
function myPlanHtml(dir, entry, lead) {
  const m = myPlanPx(dir, entry);
  return m ? `<div class="pbx myplan"><b>${lead}</b> stop ${px(m.sl)} · TP1 ${px(m.tp1)}${isNum(m.tp2) ? ` · TP2 ${px(m.tp2)}` : ""} ` +
    `<span class="dim">(${f(m.lot, 2)} lot, fixed $ from the entry; the engine levels are a reference, not your plan)</span></div>` : "";
}
function pbLine(x, tf, primary, ov) {
  if (!x) return "";
  const s = x.dir < 0, through = isNum(x.dist) && (s ? x.dist > 0 : x.dist < 0);   // live price already beyond the trigger
  const re = rrEntry(x, ov, through, isNum(x.dist) ? x.trigger - x.dist : null);
  return `<div class="pb ${s ? "bear" : "bull"}${primary ? " prim" : ""}"><div class="pbh"><b>${s ? "▼ SELL" : "▲ BUY"}</b> if a ${esc(tf)} bar closes ${s ? "below" : "above"} <b>${px(x.trigger)}</b> <span class="dim">${esc(lvl(x.tname))}</span>${primary ? '<span class="tagp">primary</span>' : ""}</div>` +
    `<div class="pl"><span><i>Engine stop</i><b class="bear">${px(x.stop)}</b></span><span title="${esc(lvl(x.tp1n))}"><i>Engine target 1 · ${esc(x.tp1n)}</i><b class="bull">${px(x.tp1)}</b></span>` +
    (isNum(x.tp2) && x.tp2 !== x.tp1 ? `<span title="${esc(lvl(x.tp2n))}"><i>Engine target 2 · ${esc(x.tp2n)}</i><b class="bull">${px(x.tp2)}</b></span>` : "") + `<span title="Measured from the trigger level"><i>Reward:risk at trigger</i><b>${f(x.rr, 1)} : 1</b></span>${re ? `<span title="${esc(re.how)}"><i>From entry</i><b class="${re.v < 1 ? "warn" : ""}">${f(re.v, 1)} : 1</b></span>` : ""}<span title="trigger minus live price"><i>Distance</i><b>${fs(x.dist, 2)}</b></span></div>` +
    (through ? `<div class="pbx warn">Price is through it: fires if this ${esc(tf)} bar closes here.</div>` : "") +
    myPlanHtml(x.dir, x.trigger, "Your plan if it fires (what the phone sends):") + `</div>`;
}
// IA-13 (audit 2026-11-14): position size = a FIXED risk % of the account (the viewer's choice, default the config's
// risk_percent). Kelly needs a validated win rate and the engine's is not (43 live trades: p 62.5% on average, 34.9% won),
// so Kelly is shown for reference only and never sizes a trade.
const RISK_MAX = 5;
// The risk % a signal is sized at: the reader's own setting, else the phone plan's budget (alerts.plans.cfg, operator
// 2026-11-14: 2.6% of $25,000 = $650 including costs), else the Master's riskPercent input. It went straight to the
// Master's 1%, so the dashboard sized a signal at $250 while the phone plan sized it at $650 (audit 2026-12-02).
function planRiskPct() {
  const pc = S.index && S.index.alerts && S.index.alerts.plans && S.index.alerts.plans.cfg;
  return pc && isNum(pc.risk_pct) && pc.risk_pct > 0 && pc.risk_pct <= RISK_MAX ? pc.risk_pct : 1;
}
function riskPctFixed() {
  const v = Number(S.riskPct), cfg = S.data && S.data.meta && S.data.meta.config;
  const pc = S.index && S.index.alerts && S.index.alerts.plans && S.index.alerts.plans.cfg;
  if (isNum(v) && v > 0 && v <= RISK_MAX) return v;
  if (pc && isNum(pc.risk_pct) && pc.risk_pct > 0 && pc.risk_pct <= RISK_MAX) return planRiskPct();
  return cfg && isNum(cfg.risk_percent) && cfg.risk_percent > 0 ? cfg.risk_percent : 1.0;
}
function fixedLots(acct, perLot) {
  return perLot > 0 && acct > 0 ? Math.floor((acct * riskPctFixed() / 100 / perLot) / 0.01 + 1e-9) * 0.01 : 0;
}
function renderBrief() {
  const el = $("#brief"), D = S.data; if (!el || !D) return;
  const d = D.dashboard, ch = D.chart, p = d.plan || {}, M = D.meta;
  const fb = M.forming, eng = fb && isNum(fb.c) ? fb.c : d.close, lp = livePrice(), price = isNum(lp) ? lp : eng;
  const last = ch.t.length - 1, e200 = ch.ema200[last], up = d.bull_score >= d.bear_score;
  const tile = (cls, icon, k, v, sub) => `<div class="bt ${cls}"><div class="bk">${IC[icon] || ""}${k}</div><div class="bv">${v}</div><div class="bs">${sub}</div></div>`;
  // 1 trend
  const bl = d.bias_label || "—", tUp = /BULL/.test(bl), tDn = /BEAR/.test(bl);
  const st = d.struct || {}, sT = st.bull_act ? st.bull_type : st.bear_act ? st.bear_type : null;
  const sPlain = sT ? `${st.bull_act ? "bullish" : "bearish"} ${STRUCT[sT] || sT} (${sT})` : "no active break";
  const sAge = st.bull_act ? st.bull_age : st.bear_act ? st.bear_age : null;
  const mtf = (d.mtf && d.mtf.scores) || {};
  const t1 = tile(tUp ? "bull" : tDn ? "bear" : "", tUp ? "up" : tDn ? "dn" : "side", `Current trend · ${esc(M.tf)}`, esc(bl.replace("-ISH", "ISH").replace("BULLISH", "Bullish").replace("BEARISH", "Bearish").replace("BULL", "Bull").replace("BEAR", "Bear").replace("RANGE", "Range").replace("NEUTRAL", "Neutral")),
    ((tUp && htfDir(mtf["240"]) === "down" && htfDir(mtf.D) === "down") || (tDn && htfDir(mtf["240"]) === "up" && htfDir(mtf.D) === "up") ? '<b class="warn">Against the 4H and 1D trend.</b><br>' : "") + `${isNum(e200) ? `Price ${price > e200 ? "above" : "below"} its 200-period average (EMA 200)<br>` : ""}Last structure: ${esc(sPlain)}${isNum(sAge) && sAge >= 0 ? ` · ${sAge} bars ago` : ""}<br>Bigger picture: 4-hour ${htfDir(mtf["240"])} · daily ${htfDir(mtf.D)} · market ${esc(d.regime ? REGIME[d.regime.label] || d.regime.label.toLowerCase() : "")}`);
  // 2 where it is heading (the engine's lean, not a forecast)
  const rs = (d.liquidity && d.liquidity.reach_scores) || {};
  const lean = Math.abs(d.bull_score - d.bear_score) < 5 ? "No clear lean" : up ? "Leaning up" : "Leaning down";
  const t2 = tile(lean === "No clear lean" ? "" : up ? "bull" : "bear", lean === "No clear lean" ? "side" : up ? "up" : "dn", `Where it is heading · ${esc(M.tf)}`, lean,
    `Model scores: long ${f(d.bull_score, 0)} · short ${f(d.bear_score, 0)} · range ${f(d.range_score, 0)}<br>${isNum(rs.PDH) ? `Reach scores (0–100, not probabilities): ${rs.PDL > rs.PDH ? `yesterday's low ${f(rs.PDL, 0)} · high ${f(rs.PDH, 0)}` : `yesterday's high ${f(rs.PDH, 0)} · low ${f(rs.PDL, 0)}`}<br>` : ""}<span class="dim">model scores, not a forecast · </span><b class="warn uncal">NOT CALIBRATED</b>`);
  // 3 last liquidity sweep
  const sw = lastSweep(D);
  const t3 = sw ? tile(sw.dir < 0 ? "bear" : "bull", "drop", "Last liquidity taken", `${sw.dir < 0 ? "Buy-side" : "Sell-side"} @ ${px(sw.px)}`,
    `Price poked ${sw.dir < 0 ? "above" : "below"} ${esc(lvl(sw.pool))}${isNum(sw.lvl) ? " " + px(sw.lvl) : ""} and closed back ${sw.dir < 0 ? "below" : "above"}: the stops there were taken<br>${tfmt(sw.t)}${isNum(sw.barsAgo) ? ` · ${sw.barsAgo} bars ago` : ""}`)
    : tile("", "drop", "Last liquidity taken", "None in view", "No sweep of yesterday's or last week's high / low in the chart window");
  // 4 next target: the nearest liquidity on the side of the lean; the other side is the risk
  const nl = nextLevels(D, price), tgt = (up ? nl.above : nl.below)[0], nxt = (up ? nl.above : nl.below)[1], opp = (up ? nl.below : nl.above)[0];
  const t4 = tgt ? tile(up ? "bull" : "bear", "target", "Next target", `${esc(tgt[0])} ${px(tgt[1])}`,
    `${esc(lvl(tgt[0]))} · ${fs(tgt[1] - price, 2)} from price${nxt ? `<br>Then ${esc(lvl(nxt[0]))} ${px(nxt[1])}` : ""}<br>${opp ? `Risk the other way: ${esc(lvl(opp[0]))} ${px(opp[1])} (${fs(opp[1] - price, 2)})` : ""}` +
    (d.liquidity && d.liquidity.dest && d.liquidity.dest !== "—" ? `<br>Model's liquidity draw: ${esc(lvl(d.liquidity.dest))}` : ""))
    : tile("", "target", "Next target", "—", "No liquidity level on that side");
  // 5 what to do now
  const dec = d.decision, sig = dec === "BUY" || dec === "SELL";
  const fr = freshness(), ev = nearEvent();
  const log = String(d.decision_log || ""), mm = log.match(/^([▲▼])\d\/7(?: \[✗([^\]]*)\])?/);
  const gs = d.gate_sides, gsd = d.bull_score >= d.bear_score ? "long" : "short";   // the side the brief shows (as whyHtml)
  const fails = gs ? gs[gsd] : mm ? (mm[2] || "").split(/\s+/).filter(Boolean).map((x) => (x.startsWith("HTF") ? "HTF" : x)) : [];
  const need = fails.map((k) => (GATES.find((g) => g[0] === k) || [k, k])[1].replace(" (London / New York)", "")).join(" · ");
  const pb0 = !sig ? playbook(D, price) : null;
  const doNow = sig ? `${dec} now` : dec === "RISK LOCK" ? "Stop · risk lock" : pb0 && (pb0.sell || pb0.buy) && !h4Losing(D) ? "Wait for a trigger" : dec === "WAIT" ? "Stay flat · wait" : "No trade";
  const warn = (fr && fr.behind >= 2 ? `Data ${fr.behind} bars old: do not act. ` : "") + (ev ? `High-impact USD event near (${esc(ev.title || ev.event || "release")}). ` : "") + (marketClosed(new Date()) ? "Market closed. " : "");
  const t5 = tile(sig ? (dec === "BUY" ? "bull act" : "bear act") : "warn act", sig ? (dec === "BUY" ? "up" : "dn") : "hand", "What to do now", esc(doNow),
    (warn ? `<b class="warn">${warn}</b><br>` : "") + (sig ? `Entry ${px(p.entry)} · stop ${px(p.sl)} · TQ ${d.trade_quality}` :
      (pb0 && (pb0.buy || pb0.sell) ? (h4Losing(D) ? `The playbook's triggers have a losing live record: treat them as levels, not entries.<br>` : `Act only on a ${esc(M.tf)} close beyond a playbook trigger.<br>`) : "") +
      (dec === "NO TRADE" ? `All 7 gates met, but the setup is vetoed: ${esc(vetoes(d) || "veto")}.` :
        dec === "RISK LOCK" ? `Risk lock: no new trades${d.risk && d.risk.lock_str ? ` (${esc(d.risk.lock_str)})` : ""}.` :
        /^RANGE/.test(log) ? "The model sees a range: no side has an edge." : need ? `For a ${gs ? gsd : mm && mm[1] === "▲" ? "long" : "short"}, the model still needs: ${esc(need.toLowerCase())}` : esc(whyPlain(d.blk_why))) +
      (d.session && d.session.quality < 30 ? `<br>Outside London / New York hours: the model trades only those` : "")));
  // 6 trade plan
  const side = p.long ? "LONG" : "SHORT";
  const planV = isNum(p.entry) ? `<span class="${p.long ? "bull" : "bear"}">${side}</span> ${px(p.entry)}` : "—";
  const pb = !sig ? playbook(D, price) : null;
  const order = pb ? [pb.buy, pb.sell] : [];       // price order, as on the chart: BUY trigger above price, SELL below
  const t6 = !sig ? `<div class="bt plan pbk"><div class="bk">${IC.plan}Playbook <span class="hyp">if-then plan · not triggered</span></div>
    ${pb ? order.map((x) => pbLine(x, M.tf, x && pb.primary === x.dir, D.h4 && D.h4.entry_overshoot ? D.h4.entry_overshoot.median : null)).join("") : '<div class="bv">—</div>'}
    <div class="bs">Model decision: <b>${esc(dec)}</b>. ${h4rec(D)}${pb && pb.lowSession ? ' <b class="warn">Thin trading hours now.</b>' : ""}</div></div>`
    : `<div class="bt plan ${p.long ? "bull" : "bear"}"><div class="bk">${IC.plan}Trade plan · ${p.long ? "LONG" : "SHORT"}</div>
    <div class="bv"><span class="${p.long ? "bull" : "bear"}">${p.long ? "BUY" : "SELL"}</span> ${px(p.entry)}</div>
    <div class="pl"><span><i>Engine stop</i><b class="bear">${px(p.sl)}</b></span><span><i>Engine TP1</i><b class="bull">${px(p.tp1)}</b></span><span><i>Engine TP2</i><b class="bull">${px(p.tp2)}</b></span><span><i>Engine TP3</i><b class="bull">${px(p.tp3)}</b></span><span><i>R:R</i><b>1:${f(p.rr1, 1)}</b></span></div>${myPlanHtml(p.long ? 1 : -1, p.entry, "Your plan (what the phone sends):")}
    <div class="bs">Price ${px(price)} · to stop <b class="bear">${fs(p.sl - price, 2)}</b> · to TP1 <b class="bull">${fs(p.tp1 - price, 2)}</b><br>${esc((p.tp_basis || []).length ? `Targets ${p.tp_basis.join(" / ")} · stop ${p.sl_basis || ""}` : "")} · risk ${f(riskPctFixed(), 2)}% of the account (fixed)</div></div>`;
  el.innerHTML = `<div class="bhd"><span class="btitle">Market brief</span><span class="lpill" id="brief-live"></span><span class="bpx">${px(price)}</span>` +
    `<span class="dim">XAUUSD · ${esc(M.tf)} · analysis as of the candle that closed ${tfmt(Date.parse(M.last_bar_close) / 1000)}</span><span class="dim clk" id="brief-clock"></span></div>
    <div class="bgrid">${t1}${t2}${t3}${t4}${t5}${t6}</div>`;
  tickClock();
}

// segmented progress for "n of total rules met" (display only)
function ruleMeter(n, total) {
  const cls = n === total ? "full" : n >= total - 1 ? "near" : "";
  return `<span class="rmeter ${cls}" role="img" aria-label="${n} of ${total} rules met">${Array.from({ length: total }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</span>`;
}

/* ---------- decision transparency (DISPLAY ONLY; reads what the engine already published) ---------- */
// The engine's decision log, e.g. "▼5/7 [✗Sess Trig] NO-TRIG ctx:RgM+R+", in plain words.
const GATES = [["Trend", "A strong enough trend"], ["HTF", "Higher timeframes not against it"], ["Sess", "London or New York hours"],
  ["Recent", "Current data"], ["News", "No news block"], ["DD", "No drawdown lock"], ["Trig", "A trigger candle (structure break or strong candle)"]];
function whyHtml(d, D) {
  const log = String(d.decision_log || "");
  if (/^RANGE/.test(log)) return `<div class="why"><b>Why ${d.decision === "WAIT" ? "no trade" : esc(d.decision)}:</b> the market is ranging, so neither side has an edge. The model trades only in a trend.</div>`;
  const m = log.match(/^([▲▼])\d\/7(?: \[✗([^\]]*)\])?/); if (!m) return "";
  // gate_sides (report.py, checked against this log): show the side of the final scores, the same side as the
  // WAIT reason and the brief; the engine's log can describe the other side (its side comes from the bias step).
  const G = d.gate_sides, gside = G ? (d.bull_score >= d.bear_score ? "long" : "short") : null;
  const side = gside || (m[1] === "▲" ? "long" : "short");
  const fails = G ? G[gside] : (m[2] || "").split(/\s+/).filter(Boolean).map((x) => (x.startsWith("HTF") ? "HTF" : x));
  const other = G ? (side === "long" ? "short" : "long") : null, ofails = G ? G[other] : null;
  const rows = GATES.map(([k, txt]) => `<li class="${fails.includes(k) ? "bad" : "ok"}"><span class="sr">${fails.includes(k) ? "missing:" : "met:"}</span>${txt}${k === "Sess" && d.blk_why && d.blk_why.startsWith("SESS") ? ` <span class="dim">(${esc(d.blk_why)})</span>` : ""}${k === "Trend" && d.blk_why && d.blk_why.startsWith("TREND") ? ` <span class="dim">(${esc(d.blk_why)})</span>` : ""}</li>`).join("");
  const fn = d.funnel || {}, rate = fn.bars ? fn.sig / fn.bars : null, wk = 5 * 23 * 3600 / D.meta.tf_sec;
  const passed = isNum(fn.pass_) && fn.bars ? fn.pass_ / fn.bars : null;
  const waitFor = d.decision === "WAIT" ? (fails.length === 1 && fails[0] === "Trig" ? `Everything is in place for a ${side}. It is waiting for a trigger bar.` :
    `A ${side} still needs: ${fails.map((f) => (GATES.find((g) => g[0] === f) || [f, f])[1]).join("; ")}.`) : "";
  return `<div class="why"><div class="rhead"><b>${d.decision === "WAIT" ? "Why no trade" : "Conditions"} · ${side} side · ${7 - fails.length} of 7 met</b>${ruleMeter(7 - fails.length, 7)}</div>${waitFor ? `<p class="lead">${esc(waitFor)}</p>` : ""}<ul class="gates">${rows}</ul>` +
    (G ? `<div class="dim">${other === "long" ? "Long" : "Short"} side: ${7 - ofails.length}/7${ofails.length ? " · missing " + ofails.map((x) => (GATES.find((g) => g[0] === x) || [x, x])[1].toLowerCase()).join(", ") : " · all gates met"}</div>` : "") +
    (rate !== null ? `<div class="dim">Waiting is normal: a trade needs all 7 conditions on the same candle. Over the last ${fn.bars} candles that happened ${fn.sig} times (${(rate * 100).toFixed(1)}%)` +
      (passed !== null ? `; ${fn.pass_} also passed every quality check, about ${(passed * wk).toFixed(1)} a week` : "") + `.</div>` : "") + `</div>`;
}
function lastSignalHtml(D) {
  const B = D.backtest && D.backtest.treatment; if (!B) return "";
  const open = (B.open || [])[0], tr = (B.trades || []).filter((t) => !t.open), last = tr[tr.length - 1];
  const when = (iso) => tfmt(Date.parse(iso) / 1000);
  if (open) return `<div class="why"><b>Open trade:</b> ${esc(open.dir)} since ${when(open.entry_time)} · entry ${px(open.entry)} · SL ${px(open.sl)} · TP1 ${px(open.tp1)} · TP2 ${px(open.tp2)} <span class="dim">(treatment arm; WAIT on later bars does not close it)</span></div>`;
  if (last) return `<div class="why dim">Last trade signal: ${esc(last.dir)} on ${when(last.entry_time)} at ${px(last.entry)}, ${esc(EXIT[last.exit_reason] || last.exit_reason)} on ${when(last.exit_time)} (${fs(last.r, 2)} R)</div>`;
  return "";
}
// Is P better than always quoting the base rate? Brier of the trades' entry P vs the constant base rate.
function calCheck(D) {
  const c = D.backtest && D.backtest.treatment && D.backtest.treatment.calibration;
  if (!c || !isNum(c.brier) || !c.n) return "—";
  const b = c.base_rate / 100, ref = b * (1 - b), better = c.brier < ref;
  return `Brier ${f(c.brier, 3)} vs ${f(ref, 3)} for always ${pct(c.base_rate)} · n${c.n} · <span class="${better ? "" : "warn"}">${better ? "better than the base rate" : "NOT better than the base rate: read P as a ranking, not a probability"}</span>`;
}

function renderSide() {
  const D = S.data; if (!D) return;
  const d = D.dashboard, p = d.plan, a = D.analog, M = D.meta;
  const dec = d.decision;
  const cls = dec === "BUY" ? "buy" : dec === "SELL" ? "sell" : dec === "NO TRADE" ? "notrade" : dec === "RISK LOCK" ? "risk" : "";
  const sub = dec === "BUY" || dec === "SELL" ? `confidence ${d.confidence}/100 (agreement score, not a probability)`
    : dec === "NO TRADE" ? `setup vetoed — ${vetoes(d)}`
    : dec === "RISK LOCK" ? d.risk.lock_str
    : dec === "WARMUP" ? `statistics warming up: ROLL effective N ${d.oos_neff}/10`
    : `No trade setup${d.blk_why ? ": " + whyPlain(d.blk_why) : ""}`;
  const b = d.bull_score, s = d.bear_score, r = d.range_score;
  // The decision as Bias / Trigger / Invalidation / Why (operator 2026-12-16), from what the page already publishes: the
  // bias line; the trigger is the signal's entry, or with no signal the if-then levels of the plan card (H4's playbook,
  // levels to watch, not a signal); the invalidation is the engine stop, or with no signal the stop distance the plan
  // card states; the why is the first line of the reasoning, whose full condition list is one tap away. No new number.
  const sig0 = dec === "BUY" || dec === "SELL";
  const lp0 = livePrice(), pb0 = sig0 ? null : playbook(D, isNum(lp0) ? lp0 : d.close);
  const trig = sig0 ? `${dec === "BUY" ? "▲" : "▼"} ${esc(dec)} · entry ${px(p.entry)}`
    : pb0 && (pb0.buy || pb0.sell) ? [pb0.buy ? `<span class="bull">▲ BUY</span> on a ${esc(M.tf)} close above ${px(pb0.buy.trigger)}` : "",
        pb0.sell ? `<span class="bear">▼ SELL</span> on a ${esc(M.tf)} close below ${px(pb0.sell.trigger)}` : ""].filter(Boolean).join(" · ") +
      ` <span class="dim">· levels to watch, not a signal</span>`
    : `<span class="dim">no if-then levels published</span>`;
  const inval = sig0 ? `SL ${px(p.sl)} <span class="dim">· engine stop · ${esc(p.sl_basis)}</span>`
    : pb0 && isNum(pb0.stopD) ? `engine stop ${f(pb0.stopD, 2)} beyond the trigger <span class="dim">· the model's volatility-based stop</span>`
    : `<span class="dim">—</span>`;
  const whyFull = whyHtml(d, D), ranging = /^RANGE/.test(String(d.decision_log || ""));
  const lead = (whyFull.match(/<p class="lead">([^<]*)<\/p>/) || [])[1] || (whyFull.match(/<div class="rhead"><b>([^<]*)<\/b>/) || [])[1] || "";
  const whyLine = ranging ? "the market is ranging, so neither side has an edge. The model trades only in a trend." : lead;
  $("#decision").className = "card decision " + cls;
  $("#decision").innerHTML = `
    <div class="sub">MODEL DECISION · ${esc(M.tf)} · candle closed ${tfmt(Date.parse(M.last_bar_close) / 1000)}</div>
    <div class="label ${dec === "BUY" ? "bull" : dec === "SELL" ? "bear" : dec === "NO TRADE" || dec === "RISK LOCK" ? "warn" : ""}">${esc(dec)}</div>
    <div class="sub">${esc(sub)}</div>
    <div class="bar3" title="Bull / Range / Bear composite"><span style="width:${b}%;background:var(--bull)"></span><span style="width:${r}%;background:var(--neutral)"></span><span style="width:${s}%;background:var(--bear)"></span></div>
    <div class="dchips"><span class="bull">Long ${f(b, 0)}</span><span>Range ${f(r, 0)}</span><span class="bear">Short ${f(s, 0)}</span></div>
    <div class="kv dkv">
      <div>Bias</div><div title="${esc(`bias ${d.bias_label} · regime ${d.regime.label} ${d.regime.vol_tag} · session ${d.session.label} · ${d.decision_log}`)}"><b>${esc(BIAS[d.bias_label] || d.bias_label)}</b> · market ${esc(REGIME[d.regime.label] || d.regime.label)} · ${d.session.quality >= 30 ? esc(d.session.label.toLowerCase()) + " session" : "off-hours"}</div>
      <div>Trigger</div><div>${trig}</div>
      <div>Invalidation</div><div>${inval}</div>
      ${whyLine ? `<div>${dec === "WAIT" ? "Why no trade" : "Why"}</div><div>${whyLine}</div>` : ""}
    </div>
    ${whyFull && !ranging ? `<details class="dwhy"><summary>Full reasoning · the 7 conditions</summary>${whyFull}</details>` : whyLine ? "" : whyFull}
    ` + lastSignalHtml(D);

  const sig = dec === "BUY" || dec === "SELL";
  $("#plan-dir").textContent = sig ? (p.long ? "LONG" : "SHORT") : "playbook";
  $("#plan-dir").className = "pill " + (sig ? (p.long ? "bull" : "bear") : "");
  $("#plan-dir").title = sig ? "Side of the current signal." : "No signal on the last closed bar, so no entry, stop or target is published.";
  $("#plan-mt5").textContent = Number(S.mt5) ? `(MT5 ${fs(Number(S.mt5))})` : "";
  const planTxt = `XAUUSD ${M.tf} ${p.long ? "BUY" : "SELL"} | entry ${px(p.entry)} SL ${px(p.sl)} TP1 ${px(p.tp1)} TP2 ${px(p.tp2)} TP3 ${px(p.tp3)}`;
  const touch = isNum(p.p_tp1) ? `~${f(p.p_tp1, 0)} / ${f(p.p_tp2, 0)} / ${f(p.p_tp3, 0)}% · SL ~${f(p.p_sl, 0)}% <b class="warn uncal">NOT CALIBRATED</b>` : "—";
  if (!sig) {
    const lp = livePrice(), pb = playbook(D, isNum(lp) ? lp : d.close);
    const order = pb ? [pb.buy, pb.sell] : [];       // price order, as on the chart: BUY trigger above price, SELL below
    $("#plan").innerHTML = `<div class="noplan"><b>No model signal right now</b> (decision: ${esc(dec)}). If-then plan from the current levels:</div>` +
      (pb ? order.map((x) => pbLine(x, M.tf, x && pb.primary === x.dir, D.h4 && D.h4.entry_overshoot ? D.h4.entry_overshoot.median : null)).join("") : "") +
      `<p class="note">Act only when a ${esc(M.tf)} candle closes beyond the trigger. The engine's stop sits ${pb ? f(pb.stopD, 2) : "—"} beyond it (the model's volatility-based stop) and its targets are the next liquidity levels at least one stop distance further: <b>reference levels; the phone sends your fixed plan (shown on each line), and the engine's EV check is computed on the engine levels, not on your plan</b>. ${h4rec(D)}</p>`;
  } else {
  $("#plan").innerHTML = `
    <div class="plan-grid">
      <div class="cell"><div class="k">Entry</div><div class="v">${px(p.entry)}</div></div>
      <div class="cell sl"><div class="k">Engine stop · ${esc(p.sl_basis)}</div><div class="v">${px(p.sl)}</div></div>
      <div class="cell"><div class="k">Risk</div><div class="v">${f(p.dist, 2)}</div></div>
      <div class="cell tp"><div class="k">Engine TP1 · ${esc(p.tp_basis[0])}</div><div class="v">${px(p.tp1)}</div></div>
      <div class="cell tp"><div class="k">Engine TP2 · ${esc(p.tp_basis[1])}</div><div class="v">${px(p.tp2)}</div></div>
      <div class="cell tp"><div class="k">Engine TP3 · ${esc(p.tp_basis[2])}</div><div class="v">${px(p.tp3)}</div></div>
    </div>
    ${myPlanHtml(p.long ? 1 : -1, p.entry, "Your plan (what the phone sends):")}
    ${kv([["R multiples", `1:${f(p.rr1, 1)} / 1:${f(p.rr2, 1)} / 1:${f(p.rr3, 1)}`],
      ["Race EV (TP1 vs SL)", isNum(p.ev) ? `<span class="${p.ev >= 0 ? "bull" : "bear"}">${fs(p.ev, 2)} R</span> <span class="dim">n${f(p.race_n, 0)}</span>` : "—"],
      [`Touch within ${p.horizon_bars} bars`, touch]])}
    <p class="note">Touch rates are marginal excursion frequencies over ${p.horizon_bars} bars, not a TP-before-SL race; the race EV is the model's in-sample expectancy estimate. <b>Neither is a calibrated probability:</b> on the forward record higher model estimates have not won more often (audit 31 Oct; Backtest tab). Plan direction follows the signal.</p>
    <button class="icon-btn copy" id="copy-plan" style="margin-top:8px;width:100%">Copy plan for MT5</button>`;
  $("#copy-plan").onclick = () => { navigator.clipboard && navigator.clipboard.writeText(planTxt); $("#copy-plan").textContent = "Copied"; setTimeout(() => ($("#copy-plan").textContent = "Copy plan for MT5"), 1500); };
  }

  const fitted = d.cal_fit && isNum(d.cal_fit[0]);
  // IA-02 (audit 2026-11-14): on 43 unique live trades the engine's p averaged 62.5% and 34.9% won (exact p 0.00017),
  // worse than the no-edge geometry; every p / score on this page is labelled NOT CALIBRATED whatever the fit state.
  $("#p-state").textContent = "NOT CALIBRATED · " + (fitted ? (d.cal_drift ? "drift → raw" : "fitted in-sample only") : "unfitted");
  $("#p-state").className = "pill warn uncal";
  $("#p-state").title = "A calibration curve fitted on the development history. It is not validated out of sample, and on that history the scores did not separate winners from losers (F-A34). Measured against the event it is defined on (Amendment 12), the score did not rank outcomes (AUC about 0.5) and scored worse than a constant base rate: read it as a score, not a probability.";
  $("#prob").innerHTML = kv([
    ["Long score (0–100)", isNum(d.p_long) ? f(d.p_long * 100, 0) : "—"],
    ["Short score (0–100)", isNum(d.p_short) ? f(d.p_short * 100, 0) : "—"],
    ["Calibration gate", d.cal_gate_ready ? `live · min P ${pct(M.config.cal_gate_min_p * 100)}` : "inactive (needs a fit and ROLL N≥10)"],
    ["Analog EV / match", `${a.match > 0 ? fs(a.ev, 2) + " R" : "—"} · A${a.match}${a.match < 30 ? " LOW" : ""}`],
    ["Win rate (ROLL)", `${pctN(a.oos_wr, a.oos_n)} · n${a.oos_n}`],   // no ±: a rolling slice is not a holdout (F-037 / F-A14)
    ["IS vs ROLL", `${pctN(a.is_wr, a.is_n)} / ${pctN(a.oos_wr, a.oos_n)}${a.is_n >= 10 && a.oos_n > 0 && a.is_wr - a.oos_wr > 15 ? ' <span class="warn">!FIT</span>' : ""}`],
    ["Calibration grade", `${esc(a.cal_grade)} ${a.cal_grade_pct}/100 ${esc(a.cal_detail || "")}`],
    ["Check on this timeframe's trades", calCheck(D)],
  ]) + `<p class="note"><b>These are scores, not win probabilities.</b> The research audit (22 Oct) found that trades with higher scores did not win more often (e.g. 1h: a score near 84 won 0 of 2, near 65 won 2 of 6). ROLL is a rolling trailing slice, <b>not</b> a holdout (F-037). The only out-of-sample evidence is the frozen forward record in the Backtest tab.</p>`;

  const tq = d.trade_quality;
  $("#tq-grade").textContent = `${d.tq_grade} · floor ${d.eff_tq_min}`;
  $("#tq-grade").className = "pill " + (tq >= d.eff_tq_min ? "bull" : "warn");
  $("#tq").innerHTML = `<div style="display:flex;align-items:baseline;gap:8px"><div style="font:800 26px var(--mono)">${tq}</div><div class="muted">/100 ${esc(d.tq_basis || "")}</div></div>
    <div class="meter" style="margin:6px 0 10px"><span style="width:${tq}%"></span></div>` +
    kv([["Vetoes", (esc([d.tq_floor_veto ? "TQ<floor" : "", d.risk && d.risk.lock ? "risk lock" : ""].filter(Boolean).join(" · ")) || '<span class="bull">none</span>') +
        (shadowVetoes(d) ? ` <span class="muted">· shadow, not applied: ${esc(shadowVetoes(d))}</span>` : "")],
      ["Confidence", `${d.confidence}/100 ${esc(d.conf_label)}`], ["Structure", esc(structStr(d.struct))], ["Auction", `${esc(d.auction.state)} ${d.auction.prob}% ${esc(d.auction.cycle)}`]]);

  const k = d.kelly;
  const acct = S.account || ACCT_DEFAULT;      // Pine v89 / v91 default; the engine's config (10,000) is frozen and unchanged
  // loss at the stop = distance + round-trip cost (D-13), with the viewer's account cost profile (display only:
  // the engine and the forward test keep the frozen model). Older payloads have no profiles / risk_per_lot.
  const profs = D.cost_profiles || [];
  const prof = activeProfile(D);
  const refPx = isNum(p.entry) ? p.entry : d.close;
  // Pine v92 (B-03): inside a dated NFP / CPI / FOMC window, spread + slippage x news.cost_mult (now, live clock)
  const NW = window.QCosts && D.news ? QCosts.newsState(D.news, Date.now() / 1000) : { in_window: null, next: null };
  const newsMult = NW.in_window ? D.news.cost_mult : 1;
  const costOz = prof && window.QCosts && isNum(k.spread_pts) ? QCosts.costPerOz(prof, refPx, k.spread_pts, true, newsMult, new Date().getUTCHours()) : k.cost_pts;
  const commLot = prof && window.QCosts ? QCosts.commissionPerLot(prof, refPx) : NaN;
  const perLot = isNum(costOz) && p.dist > 0 ? (p.dist + costOz) * M.config.point_value
    : isNum(k.risk_per_lot) && k.risk_per_lot > 0 ? k.risk_per_lot : p.dist * M.config.point_value;
  const BASIS = { per_side: "per side (charged twice)", round_turn: "round turn", open_only: "on opening only", unconfirmed: "basis not published: sized as per side (higher)" };
  const profSel = profs.length ? `<select id="cost-prof" style="width:100%;max-width:260px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)">${profs.map((x) => `<option value="${esc(x.id)}"${prof && x.id === prof.id ? " selected" : ""}>${esc(x.firm)} · ${esc(x.account)}</option>`).join("")}</select>` : "—";
  const customRow = prof && prof.id === "custom" ? `<span class="dim">type</span> <select id="cc-type"><option value="fixed"${prof.commission.type === "fixed" ? " selected" : ""}>$ / lot</option><option value="pct"${prof.commission.type === "pct" ? " selected" : ""}>% notional</option></select> <input id="cc-rate" type="number" step="0.0001" value="${prof.commission.rate}" style="width:70px"> <select id="cc-basis">${["round_turn", "per_side", "open_only"].map((b) => `<option value="${b}"${prof.commission.basis === b ? " selected" : ""}>${b.replace("_", " ")}</option>`).join("")}</select> <span class="dim">spread</span> <input id="cc-spread" type="number" step="0.01" placeholder="engine" value="${prof.spread.mode === "fixed" ? prof.spread.value : ""}" style="width:60px"> <span class="dim">slip/side</span> <input id="cc-slip" type="number" step="0.01" value="${prof.slippage}" style="width:55px">` : "";
  const lots = sig && p.dist > 0 ? fixedLots(acct, perLot) : 0;
  $("#risk-state").textContent = d.risk.lock ? "LOCKED" : "open";
  $("#risk-state").className = "pill " + (d.risk.lock ? "bear" : "bull");
  $("#risk").innerHTML = kv([
    ["Tracker today", esc(d.risk.lock_str || "—")],
    ["Open tracked plan", isNum(d.risk.open_entry) ? `${d.risk.open_long ? "BUY" : "SELL"} ${px(d.risk.open_entry)} → SL ${px(d.risk.open_sl)} / TP1 ${px(d.risk.open_tp)}` : "none"],
    ["Risk per trade (fixed)", `<input id="riskpct" type="number" step="0.1" min="0.1" max="${RISK_MAX}" value="${riskPctFixed()}" style="width:64px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)"> % of the account <span class="dim">(sizes every trade)</span>`],
    ["Kelly (half, Wilson LB)", `${sig ? `${f(k.kelly_pct, 2)}% <span class="dim">${esc(k.detail)}</span> · ` : ""}<span class="warn">not used for sizing: the win rate it needs is not validated</span>`],
    ["Account", `<input id="acct" type="number" value="${acct}" style="width:90px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)"> USD`],
    ["Lots (100 oz)", !sig ? '<span class="dim">no signal: nothing to size</span>' : lots >= 0.01 ? `${f(lots, 2)} <span class="dim">at ${f(riskPctFixed(), 2)}% risk</span>` : "below 0.01 minimum"],
    ["Cost profile", profSel],
    ...(customRow ? [["Custom costs", customRow]] : []),
    ["Commission (round trip, 1 lot)", prof && isNum(commLot) ? `$${f(commLot, 2)} <span class="dim">${esc(BASIS[prof.commission.basis] || prof.commission.basis)} · <b class="${prof.status === "FROZEN" || prof.status === "MEASURED" ? "" : "warn"}">${esc(prof.status)}</b></span>` : "—"],
    ["Loss at stop per lot", sig && perLot > 0 ? `$${f(perLot, 0)} <span class="dim">stop ${f(p.dist, 2)} + costs ${isNum(costOz) ? f(costOz, 2) : "—"} per oz × 100 oz${newsMult > 1 ? ` (spread + slippage ×${newsMult}: news window)` : ""}</span>` : "—"],
  ]) + checksHtml(D, NW, costOz) + `<p class="note">Sizing is a ceiling (floored to 0.01 lot) and includes spread, slippage and commission for the selected account, so the loss at the stop stays within the risk %. <b>UNVERIFIED</b> rates are the firm's published figures, not yet confirmed from your MT5 history; the forward test always uses the frozen engine costs.${prof && prof.note ? " " + esc(prof.note) : ""} The tracker follows the engine's own signals in virtual R; it cannot see your broker account.</p>`;
  $("#acct").onchange = (e) => { S.account = Number(e.target.value) || null; store.set("account", S.account); renderSide(); };
  $("#riskpct").onchange = (e) => { const v = Number(e.target.value); S.riskPct = isNum(v) && v > 0 && v <= RISK_MAX ? v : null; store.set("risk_pct", S.riskPct); renderSide(); };
  const capIn = (q, key) => { const el = $(q); if (el) el.onchange = (e) => { const v = Number(e.target.value); S[key] = isNum(v) ? v : null; store.set(key === "todayR" ? "today_r" : "cap_r", S[key]); renderSide(); }; };
  capIn("#today-r", "todayR"); capIn("#cap-r", "capR");
  const cp = $("#cost-prof"); if (cp) cp.onchange = (e) => { S.costProfile = e.target.value; store.set("cost_profile", S.costProfile); renderSide(); };
  if ($("#cc-rate")) {
    const save = () => {
      const sp = $("#cc-spread").value;
      S.costCustom = { commission: { type: $("#cc-type").value, rate: Number($("#cc-rate").value) || 0, basis: $("#cc-basis").value },
        spread: sp === "" ? { mode: "engine", value: null } : { mode: "fixed", value: Number(sp) }, slippage: Number($("#cc-slip").value) || 0 };
      store.set("cost_custom", S.costCustom); renderSide();
    };
    ["#cc-type", "#cc-rate", "#cc-basis", "#cc-spread", "#cc-slip"].forEach((q) => { $(q).onchange = save; });
  }
  try { renderYourTrade(); } catch (e) { console.error(e); }     // it reads the cost profile chosen above
  try { renderHC(); } catch (e) { console.error(e); }
}
/* HIGH-CONFIDENCE CONFIRMATION (display only; quantum/confirm.py + quantum/contract.py, mirrored in costs.js).
   The payload carries the build-time checks and inputs; the page re-runs the same nine-layer approval with what only
   the browser knows now: the data's age, a newer closed bar (late entry), the news windows (official list + this
   week's feed), the chosen cost profile, profile, lot and the viewer's broker specification. */
const HC_PROFILES = { A: { tp: 10, sl: 10 }, B: { tp: 15, sl: 10 }, C: { tp: 20, sl: 10 } };
function hcSpec(H) {
  const def = (H.contract && H.contract.default) || (window.QCosts && QCosts.DEFAULT_SPEC);
  const sp = S.spec ? { ...def, ...S.spec, status: "ENTERED (from your MT5 specification)" } : { ...def };
  return { spec: sp, check: QCosts.specValidate(sp) };
}
function renderHC() {
  const el = $("#hc"), st = $("#hc-state"); if (!el) return;
  const D = S.data, H = D && D.hc;
  if (!H || H.error || !window.QCosts || !QCosts.hcApprove) { el.innerHTML = `<span class="muted">${H && H.error ? "not available on this run: " + esc(H.error) : "not in this build yet"}</span>`; st.textContent = "—"; st.className = "pill"; return; }
  const P = S.hcp, prof = P.key === "custom" ? { tp: +P.tp, sl: +P.sl } : HC_PROFILES[P.key] || HC_PROFILES.A;
  const { spec, check } = hcSpec(H);
  const d = D.dashboard, k = d.kelly || {}, I = H.inputs, nowS = Date.now() / 1000;
  const fr = freshness(), closed = marketClosed(new Date());
  const NW = D.news ? QCosts.newsState(D.news, nowS) : { in_window: null }, feed = nearEvent();
  const newsMult = NW.in_window ? D.news.cost_mult : 1;
  const cp = activeProfile(D);
  const costPx = cp && isNum(k.spread_pts) && check.ok ? QCosts.costPerPrice(cp, d.close, k.spread_pts, true, newsMult, spec, new Date().getUTCHours()) : I.cost_px;
  // live data layer: the build-time checks, plus the page's own age now
  const behind = fr ? fr.behind : 0;
  const dq = { status: I.data.status, reasons: [...(I.data.reasons || [])] };
  if (!closed && behind >= 2) { dq.status = "UNAVAILABLE"; dq.reasons.push(`page out of date: ${behind} ${D.meta.tf} bars have closed since`); }
  if (!check.ok) { dq.status = "UNAVAILABLE"; dq.reasons.push("broker specification invalid: " + check.errors.join("; ")); }
  const dir = I.signal.dir;
  const ri = D.trade_race && !D.trade_race.error ? QCosts.raceIndex(D.trade_race, prof.tp, prof.sl) : null;
  let race = null;
  if (ri) {
    const src = D.trade_race.sources.find((x) => x.key === "engine" && !x.error);
    if (src && src.n) {
      const R = D.trade_race.random, rate = (x) => (x.n ? x.win[ri.i][ri.j] / x.n : NaN);
      race = { n: src.n, win: src.win[ri.i][ri.j], random: dir > 0 ? rate(R.long) : dir < 0 ? rate(R.short) : (src.long * rate(R.long) + src.short * rate(R.short)) / src.n, sample: "in-sample" };
      race.t_tp = src.t_tp ? src.t_tp[ri.i][ri.j] : null;
    }
  }
  const lv = H.levels || { above: [], below: [] }, ahead = dir > 0 ? lv.above[0] : dir < 0 ? lv.below[0] : null;
  const x = { ...I, data: dq, market_open: !closed, profile: prof, level_ahead: ahead || null, cost_px: costPx,
    news: { in_window: !!NW.in_window || !!feed }, signal: { dir, bars_since: dir ? behind : 0 }, race };
  const A = QCosts.hcApprove(x);
  const cls = A.status.startsWith("CONFIRMED") ? "bull" : A.status === "WAIT FOR CONFIRMATION" ? "" : A.status === "MODEL NOT VALIDATED" || A.status === "INSUFFICIENT EVIDENCE" ? "warn" : "bear";
  st.textContent = A.status; st.className = "pill " + cls;
  const lot = +P.lot > 0 ? +P.lot : 0.5;
  const M = check.ok ? QCosts.tradeMoney(spec, lot, prof.tp, prof.sl, costPx) : null;
  const money = (v) => (isNum(v) ? `${v < 0 ? "−" : ""}${esc(spec.account_currency)} ${Math.abs(v).toFixed(2)}` : "—");
  const live = LIVE.px !== null && !LIVE.err && Date.now() - LIVE.t < 10 * 60000 && !closed;
  const px0 = H.price, P2 = (v) => (isNum(v) ? f(v, Math.max(0, Math.min(5, spec.digits | 0))) : "—");
  const side = (s) => `${s > 0 ? "BUY" : "SELL"} ${P2(px0)} · SL ${P2(px0 - s * prof.sl)} · TP ${P2(px0 + s * prof.tp)}`;
  const hb = (v) => (v === null || v === undefined ? "—" : v > 0 ? '<span class="bull">bullish</span>' : v < 0 ? '<span class="bear">bearish</span>' : "neutral");
  const idx = (S.index && S.index.timeframes) || {};
  const tfb = (tf) => (idx[tf] ? `${esc(idx[tf].bias)} · ${esc(idx[tf].decision)}` : "—");
  const pr = A.probability, hold = race && race.t_tp && race.win ? (race.t_tp / race.win) * (D.trade_race.bar_sec || 300) / 60 : null;
  const sel = ["A", "B", "C", "custom"].map((key) => `<button data-hc="${key}" class="${P.key === key ? "active" : ""}" style="margin:0 4px 4px 0;padding:3px 8px;border-radius:6px;border:1px solid var(--line);background:${P.key === key ? "var(--accent,#3b82f6)" : "var(--bg-2)"};color:${P.key === key ? "#fff" : "var(--text)"};font:12px var(--mono)">${key === "custom" ? "Custom" : "TP $" + HC_PROFILES[key].tp}</button>`).join("");
  const inp = (id, v, step, w = 70) => `<input id="${id}" type="number" min="0" step="${step}" value="${v}" style="width:${w}px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)">`;
  const custom = P.key === "custom" ? ` <span class="dim">TP</span> ${inp("hc-tp", prof.tp, 0.5, 60)} <span class="dim">SL</span> ${inp("hc-sl", prof.sl, 0.5, 60)} <span class="dim">(price)</span>` : "";
  const icon = { pass: '<span class="bull">✓</span>', fail: '<span class="bear">✗</span>', warn: '<span class="warn">!</span>', info: '<span class="dim">i</span>', wait: '<span class="dim">…</span>', not_validated: '<span class="warn">?</span>', insufficient: '<span class="warn">?</span>' };
  const layers = A.layers.map((l) => `<tr><td style="width:18px;vertical-align:top">${icon[l.state] || ""}</td><td style="text-align:left;white-space:normal"><b>L${l.id} ${esc(l.name)}</b><div class="dim" style="font-size:11.5px">${esc(l.detail)}</div></td></tr>`).join("");
  const specRow = `${esc(spec.symbol)} · ${f(spec.contract_size, 2)} per lot · tick ${spec.tick_size} = ${esc(spec.account_currency)} ${spec.tick_value} · pip ${spec.pip_size} <b class="${S.spec ? "" : "warn"}">${esc(spec.status)}</b>${check.ok ? "" : ` <b class="bear">${esc(check.errors.join("; "))}</b>`}${check.warnings.length ? ` <span class="warn">${esc(check.warnings.join("; "))}</span>` : ""}`;
  el.innerHTML = `<div style="margin-bottom:6px">${sel}${custom}</div>` + kv([
    ["Confirmation status", `<b class="${cls}">${esc(A.status)}</b>`],
    ["Current XAUUSD", live ? `${f(LIVE.px, 2)} <span class="dim">live (gold-api, display)</span>` : `${f(d.close, 2)} <span class="dim">last close</span>`],
    ["Data source", `${esc(D.meta.price_source)} <span class="dim">${esc(I.data.status)}</span>`],
    ["Data freshness", fr ? `${tfmt(fr.last)} <span class="dim">${closed ? "market closed" : behind ? behind + " bar(s) closed since" : "current"}</span>` : "—"],
    ["Market regime", `${esc(H.regime)} · ${esc(H.bias)}`],
    ["Higher-timeframe bias", `4H ${hb(H.htf["4H"])} · 1H ${hb(H.htf["1H"])}`],
    ["Entry timeframes", `15M ${tfb("15m")} · 5M ${tfb("5m")}`],
    ["Proposed trade", dir ? `<b class="${dir > 0 ? "bull" : "bear"}">${side(dir)}</b>` : `<span class="dim">no signal · reference from ${P2(px0)}: ${side(1)} | ${side(-1)}</span>`],
    ["Lot size", `${inp("hc-lot", lot, spec.volume_step || 0.01)} <span class="dim">min ${spec.volume_min}, step ${spec.volume_step}</span>`],
    ["TP movement", M ? `+${f(prof.tp, 2)} <span class="dim">${f(M.tp_pips, 0)} pips · ${f(M.tp_points, 0)} points</span>` : "—"],
    ["SL distance", M ? `−${f(prof.sl, 2)} <span class="dim">${f(M.sl_pips, 0)} pips · ${f(M.sl_points, 0)} points</span>` : "—"],
    ["TP-first probability", `<b class="warn">${H.model.validated ? "validated model" : "MODEL NOT VALIDATED"}</b>${pr ? ` <span class="dim">measured on this chart's engine signals: ${f(pr.p * 100, 1)}% (95% ${f(pr.lo * 100, 0)}–${f(pr.hi * 100, 0)}%, n ${pr.n}, in-sample) · random ${f((pr.random || NaN) * 100, 1)}%${ri && !ri.exact ? ` · read at +${ri.tp} / −${ri.sl}` : ""}</span>` : ' <span class="dim">no measurement</span>'}`],
    ["Your 90% target", pr ? (pr.lo >= H.target ? '<b class="bull">lower bound ≥ 90%</b>' : `<b class="bear">not met</b> <span class="dim">${pr.n < H.min_evidence_n ? `insufficient evidence (n ${pr.n} &lt; ${H.min_evidence_n}); ` : ""}upper bound ${f(pr.hi * 100, 0)}%</span>`) : "—"],
    ["Break-even win rate", isNum(A.break_even) ? `${f(A.break_even * 100, 1)}%` : "—"],
    ["Expected net profit (TP)", M ? `<span class="bull">${money(M.net_tp)}</span> <span class="dim">gross ${money(M.gross_tp)}</span>` : "—"],
    ["Expected net loss (SL)", M ? `<span class="bear">${money(M.net_sl)}</span> <span class="dim">gross ${money(M.gross_sl)}</span>` : "—"],
    ["Risk / reward", M ? `${f(M.net_tp / Math.abs(M.net_sl), 2)} : 1 <span class="dim">after costs</span>` : "—"],
    ["Spread and costs", M ? `${money(M.cost)} round trip <span class="dim">${f(costPx, 2)} per 1.00 · spread ${f(k.spread_pts, 2)} MODELLED (no bid/ask feed)${newsMult > 1 ? " · news ×" + newsMult : ""}</span>` : "—"],
    ["Volatility", `ATR ${f(d.atr, 2)} <span class="dim">${esc(H.regime)}</span>`],
    ["News risk", newsTxt(D.news, NW) + (feed ? ` · <b class="bear">${esc(feed.title)}</b>` : "")],
    ["Expected holding time", isNum(hold) ? `≈ ${f(hold, 0)} min to TP <span class="dim">(average of past wins, in-sample)</span>` : "—"],
    ["Model status", `<span class="warn">${esc(H.model.note)}</span>`],
    ["Broker specification", specRow],
    ["Last update", `${tfmt(Date.parse(H.generated_utc) / 1000)}`],
  ]) + `<div class="scroll" style="max-height:none"><table class="t"><tr><th></th><th style="text-align:left">Approval layers</th></tr>${layers}</table></div>` +
    `<p class="note"><b>Invalidated by:</b> price through the SL before you enter; a newer bar closing (the entry becomes late); a high-impact release window; data older than 2 bars; the engine's risk lock. <b>No trade is CONFIRMED until a TP-first model has passed out-of-sample validation</b> (the brief's Step B / C); the measured rate is shown, labelled in-sample, never as a promise. 90% is checked on the lower bound of the 95% range, with at least ${H.min_evidence_n} comparable cases.</p>` +
    `<details id="hcs-box" style="margin-top:6px"${S.hcSpecOpen ? " open" : ""}><summary class="dim">Broker contract specification (from MT5: Market Watch → XAUUSD → Specification)</summary><div style="display:grid;grid-template-columns:auto auto;gap:4px 8px;margin-top:6px;font-size:12px">` +
    ["contract_size", "tick_size", "tick_value", "digits", "pip_size", "volume_min", "volume_step"].map((f2) => `<span class="dim">${f2}</span>${inp("hcs-" + f2, spec[f2], "any", 90)}`).join("") +
    `<span class="dim">account_currency</span><input id="hcs-account_currency" value="${esc(spec.account_currency)}" maxlength="3" style="width:60px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)"></div>` +
    `<div style="margin-top:6px"><button id="hcs-save">Save</button> <button id="hcs-reset">Reset to standard</button></div></details>`;
  el.querySelectorAll("button[data-hc]").forEach((b) => { b.onclick = () => { const key = b.dataset.hc; S.hcp = { ...S.hcp, key, ...(key === "custom" ? {} : HC_PROFILES[key]) }; store.set("hc_profile", S.hcp); renderHC(); }; });
  const num = (q, key) => { const e = $(q); if (e) e.onchange = (ev) => { const v = Number(ev.target.value); if (v > 0) { S.hcp = { ...S.hcp, [key]: v }; store.set("hc_profile", S.hcp); } renderHC(); }; };
  num("#hc-lot", "lot"); num("#hc-tp", "tp"); num("#hc-sl", "sl");
  const sv = $("#hcs-save"); if (sv) sv.onclick = () => {
    const o = {}; ["contract_size", "tick_size", "tick_value", "digits", "pip_size", "volume_min", "volume_step"].forEach((f2) => { o[f2] = Number($("#hcs-" + f2).value); });
    o.account_currency = String($("#hcs-account_currency").value || "").toUpperCase(); o.symbol = spec.symbol;
    S.spec = o; store.set("contract_spec", o); renderHC();
  };
  const rs = $("#hcs-reset"); if (rs) rs.onclick = () => { S.spec = null; store.set("contract_spec", null); renderHC(); };
  const bx = $("#hcs-box"); if (bx) bx.ontoggle = () => { S.hcSpecOpen = bx.open; };
}
/* "Your trade" (display only; quantum/trade_race.py). The operator's own SL / TP in account dollars at a lot: what
   that is in price, what it costs, the win rate it needs, and how often each decision source on this chart actually
   reached that TP before that SL, next to random entries taken in the same directions over the same window. */
function renderYourTrade() {
  const el = $("#yourtrade"), st = $("#yt-state"); if (!el) return;
  const D = S.data, R = D && D.trade_race;
  if (!R || R.error || !R.sources || !window.QCosts || !QCosts.tradeMath) {
    el.innerHTML = `<span class="muted">${R && R.error ? "not available on this run: " + esc(R.error) : "not in this build yet"}</span>`;
    st.textContent = "—"; st.className = "pill"; return;
  }
  const d = D.dashboard, k = d.kelly || {}, prof = activeProfile(D), Y = S.yt;
  const NW = D.news ? QCosts.newsState(D.news, Date.now() / 1000) : { in_window: null };
  const newsMult = NW.in_window ? D.news.cost_mult : 1;
  const costOz = prof && isNum(k.spread_pts) ? QCosts.costPerOz(prof, d.close, k.spread_pts, true, newsMult, new Date().getUTCHours()) : k.cost_pts;
  const T = QCosts.tradeMath(Y.sl, Y.tp, Y.lot, costOz);
  const usd = (x, sign = true) => (isNum(x) ? (x < 0 ? "−$" : sign ? "+$" : "$") + Math.abs(x).toFixed(Math.abs(x) < 100 ? 2 : 0) : "—");
  const inp = (id, v, step) => `<input id="${id}" type="number" min="0" step="${step}" value="${v}" style="width:84px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 5px;font:12px var(--mono)">`;
  const bind = () => {
    [["#yt-sl", "sl"], ["#yt-tp", "tp"], ["#yt-lot", "lot"]].forEach(([q, key]) => {
      const e = $(q); if (e) e.onchange = (ev) => { const v = Number(ev.target.value); S.yt = { ...S.yt, [key]: v > 0 ? v : S.yt[key] }; store.set("your_trade", S.yt); renderYourTrade(); };
    });
  };
  const head = kv([["Stop loss (account $)", inp("yt-sl", Y.sl, 10)], ["Take profit (account $)", inp("yt-tp", Y.tp, 10)], ["Lot (100 oz)", inp("yt-lot", Y.lot, 0.01)]]);
  if (!T) { el.innerHTML = head + `<p class="note">Enter a stop, a target and a lot above 0.</p>`; bind(); return; }
  const ix = QCosts.raceIndex(R, T.tp, T.sl);
  const lead = kv([
    ["Your trade in price", `−${f(T.sl, 2)} / +${f(T.tp, 2)} <span class="dim">${f(Y.lot, 2)} lot = ${f(T.oz, 0)} oz: $1 of price = $${f(T.oz, 0)}</span>`],
    ["Cost per trade (round trip)", isNum(T.cost) ? `${usd(T.cost, false)} <span class="dim">${f(costOz, 2)} per oz × ${f(T.oz, 0)} oz · ${prof ? esc(prof.firm + " " + prof.account) + ` (${esc(prof.status)})` : "engine model"}${newsMult > 1 ? ` · news window ×${newsMult}` : ""}</span>` : "—"],
    ["Net if TP / if SL", isNum(T.cost) ? `<span class="bull">${usd(Y.tp - T.cost)}</span> / <span class="bear">${usd(-(Y.sl + T.cost))}</span>` : "—"],
    ["Break-even win rate", isNum(T.be) ? `<b>${f(T.be * 100, 1)}%</b> <span class="dim">(SL + cost) ÷ (TP + SL): win more often than this or lose money</span>` : "—"],
    ["Measured at", ix ? `+${f(ix.tp, 2)} before −${f(ix.sl, 2)} in price, within one trading day${ix.exact ? "" : ' <span class="warn">(the nearest stricter grid point to yours: a harder TP and a tighter SL)</span>'}` : `<span class="warn">outside the measured grid (TP ${R.tp_grid[0]}–${R.tp_grid[R.tp_grid.length - 1]}, SL ${R.sl_grid[0]}–${R.sl_grid[R.sl_grid.length - 1]} in price)</span>`],
  ]);
  if (!ix) { el.innerHTML = head + lead; st.textContent = isNum(T.be) ? `break-even ${f(T.be * 100, 0)}%` : "—"; st.className = "pill"; bind(); return; }
  let clears = 0, gains = 0, best = null;
  const rows = R.sources.filter((s) => !s.error && s.n > 0).map((s) => {
    const c = QCosts.raceCell(s, ix, Y.tp, Y.sl, T.oz, T.cost), [lo, hi] = QCosts.wilson(c.w, c.n);
    const rnd = QCosts.matchedRandom(R, s, ix, Y.tp, Y.sl, T.oz, T.cost);
    const cls = !isNum(T.be) ? "" : hi < T.be ? "bear" : lo > T.be ? "bull" : "warn";
    if (cls === "bull") clears++;
    if (c.ev >= 0) gains++;
    if (c.n >= 30 && (!best || c.p > best.p)) best = { ...c, label: s.label };
    const now = s.now ? ` <b class="${s.now > 0 ? "bull" : "bear"}">● ${s.now > 0 ? "BUY" : "SELL"} now</b>` : "";
    const sub = s.key === "forward" ? `out-of-sample: ${esc((s.versions || []).join(" + "))}` : esc(s.sample || "");
    return `<tr${s.now ? ' class="yt-now"' : ""}><td>${esc(s.label)}${now}<div class="dim">${sub} · n ${c.n} · ${s.long} L / ${s.short} S</div></td>` +
      `<td class="${cls}"><b>${f(c.p * 100, 1)}%</b><div class="dim">${f(lo * 100, 0)}–${f(hi * 100, 0)}</div></td><td>${f(rnd.p * 100, 1)}%</td>` +
      `<td class="${c.ev >= 0 ? "bull" : "bear"}">${usd(c.ev)}<div class="dim">${usd(rnd.ev)}</div></td></tr>`;
  });
  const rr = ["long", "short"].map((nm) => {
    const r0 = R.random[nm], c = QCosts.raceCell(r0, ix, Y.tp, Y.sl, T.oz, T.cost), [lo, hi] = QCosts.wilson(c.w, c.n);
    return `<tr class="dim"><td>Random ${nm.toUpperCase()}<div>1 in every ${R.random_step} five-minute closes · n ${c.n}</div></td><td>${f(c.p * 100, 1)}%<div>${f(lo * 100, 0)}–${f(hi * 100, 0)}</div></td><td>—</td><td>${usd(c.ev)}</td></tr>`;
  });
  const table = `<div class="scroll"><table class="t yt"><tr><th>Decision source · ${esc(D.meta.tf)} chart</th><th>TP first<div>95%</div></th><th>Random<div>same mix</div></th><th>$ / trade<div>random</div></th></tr>${rows.join("")}${rr.join("")}</table></div>`;
  const verdict = !isNum(T.be) ? "" : clears
    ? `<p class="sub"><b class="bull">${clears} source${clears > 1 ? "s" : ""} above your break-even at 95%</b> on this window. In-sample rows are seen data; only the recorded forward row is out-of-sample.</p>`
    : `<p class="sub"><b class="bear">No decision source is clearly above your ${f(T.be * 100, 1)}% break-even.</b>${best ? ` Best with 30+ decisions: ${esc(best.label)} at ${f(best.p * 100, 1)}%.` : ""} ${gains
      ? `${gains} source${gains > 1 ? "s" : ""} show a positive $ per trade on this window, but the 95% range still includes the break-even: not enough evidence.`
      : "At this stop and target the trade lost money on every measured source."}</p>`;
  st.textContent = isNum(T.be) ? `break-even ${f(T.be * 100, 0)}%` : "—";
  st.className = "pill " + (!isNum(T.be) ? "" : clears ? "bull" : "bear");
  const w = R.window || ["", ""];
  el.innerHTML = head + lead + verdict + table +
    `<p class="note"><b>How this is measured.</b> From the decision price (the trigger bar's close), on ${esc(R.bars)} ${esc(String(w[0]).slice(0, 10))} → ${esc(String(w[1]).slice(0, 10))}: did price reach your TP before your SL within one trading day (${R.horizon_bars} bars)? A bar touching both counts as a loss unless it opened beyond the TP; a path still open after a day is marked at that day's close. <b>Random, same mix</b> = 5-minute closes taken long and short in the source's own proportions over the same window: a source shows an edge only if it beats that. A random row above $0 reflects the window's trend (gold rose or fell over it), not skill. Rows marked in-sample use the stored window the chart shows (seen data, rules not fitted to it); the recorded forward row is real-time decisions. 95% = Wilson interval. Costs: the profile chosen in Risk &amp; sizing at the current session spread. Display only: nothing here changes a signal or the forward test.</p>`;
  bind();
}
// The viewer's selected account cost profile (display only), with the custom rates merged in.
function activeProfile(D) {
  const profs = D.cost_profiles || [], custom = S.costCustom;
  const prof = profs.find((x) => x.id === S.costProfile) || profs[0] || null;
  if (prof && prof.id === "custom" && custom) return { ...prof, commission: { ...prof.commission, ...custom.commission }, spread: { ...prof.spread, ...custom.spread }, slippage: isNum(custom.slippage) ? custom.slippage : prof.slippage };
  return prof;
}
/* Pine Visuals v86 / v92 CHECKS (display only; the DECISION is the engine's). Thresholds are Pine's stated
   conventions, fixed before they were shown on a chart: cost > 15% / 25% of 1 ATR, 2+ structure flips in 20 bars,
   a -2R daily cap. "Today" is typed in: the site cannot see the broker account. */
const ACCT_DEFAULT = 25000;
const dur = (s) => { const m = Math.max(s, 0) / 60; return m >= 1440 ? `${Math.floor(m / 1440)}d ${Math.floor((m % 1440) / 60)}h` : m >= 60 ? `${Math.floor(m / 60)}h ${String(Math.floor(m % 60)).padStart(2, "0")}m` : `${Math.floor(m)}m`; };
function newsTxt(news, NW) {
  if (!news) return "—";
  const at = (e) => `${esc(e.name)} ${esc(e.ny.slice(5))} New York (${new Date(e.t * 1000).toISOString().slice(11, 16)} UTC)`;
  if (NW.in_window) return `<b class="bear">IN WINDOW: ${at(NW.in_window)}</b> <span class="dim">±${news.before_min}/${news.after_min} min · costs ×${news.cost_mult}</span>`;
  if (!NW.next) return `<span class="warn">calendar ended ${esc(news.valid_until)}: update it</span>`;
  const left = NW.next.t - Date.now() / 1000;
  return `next ${at(NW.next)} <span class="${left < 6 * 3600 ? "warn" : "dim"}">in ${dur(left)}</span>`;
}
function checksHtml(D, NW, costOz) {
  const c = D.dashboard.checks; if (!c) return "";
  const pctA = isNum(costOz) && c.atr > 0 ? (costOz / c.atr) * 100 : c.cost_pct_atr;
  const cLv = !isNum(pctA) ? "" : pctA > c.cost_red_pct ? "bear" : pctA > c.cost_amber_pct ? "warn" : "bull";
  const ch = c.churn || {};
  const today = isNum(S.todayR) ? S.todayR : 0, cap = isNum(S.capR) ? S.capR : c.daily_cap_r;
  const stop = today <= cap;
  const inp = (id, v) => `<input id="${id}" type="number" step="0.1" value="${v}" style="width:58px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:1px 4px;font:12px var(--mono)">`;
  return `<div class="sub" style="margin:10px 0 4px;font-weight:700">Checks</div>` + kv([
    ["News (NFP · CPI · FOMC)", newsTxt(D.news, NW)],
    ["Cost vs 1 ATR", isNum(pctA) ? `<span class="${cLv}">${f(pctA, 0)}%</span> <span class="dim">${f(costOz, 2)} of ${f(c.atr, 2)} pts · amber > ${c.cost_amber_pct}%, red > ${c.cost_red_pct}%</span>` : "—"],
    ["Churn (last 20 bars)", `<span class="${ch.churn ? "warn" : "bull"}">${ch.churn ? "CHURN" : "no churn"}</span> <span class="dim">${ch.flips} structure flips · efficiency ${isNum(ch.efficiency) ? f(ch.efficiency, 2) : "—"} (2+ flips = churn; < 0.25 = choppy)</span>`],
    ["Today vs daily cap (R)", `${inp("today-r", today)} of ${inp("cap-r", cap)} ${stop ? '<b class="bear">STOP DAY</b>' : '<span class="bull">within cap</span>'}`],
  ]);
}
// Wilson 95% ranges on the session history (Pine v86): n = sessions of this kind closed so far (report.session_counts)
function sessCI(se, d) {
  const n = d.checks && d.checks.sess_n; if (!(n > 0) || !window.QCosts) return "";
  const r = (pc) => { if (!isNum(pc)) return "—"; const [lo, hi] = QCosts.wilson(Math.round((pc * n) / 100), n); return `${f(lo * 100, 0)}–${f(hi * 100, 0)}`; };
  return ` <span class="dim">95%: ${r(se.manip_prob)} / ${r(se.cont_prob)} · n${n}</span>`;
}
function structStr(st) {
  if (st.bull_act) return `▲${st.bull_type} ${st.bull_age}b`;
  if (st.bear_act) return `▼${st.bear_type} ${st.bear_age}b`;
  return "no active structure";
}

/* ---------- the chart terminal's dashboard (operator 27 Nov 2026: the website laid out as the TradingView chart) ----------
   Top: the Pine Master's table (MARKET … DECISION; Master.pine "ROW 0/1/2"), then the developed Pine line's strip
   (Visuals v81-v103 f_tk: DAILY REGIME … RECORD). Every value is one the engine published for the last closed bar; the
   page adds only display arithmetic (distances to levels, a count of agreeing timeframes, a 95% interval from a
   published mean and t). Scores stay scores: the engine's p is NOT CALIBRATED (IA-02), sizing is the fixed risk % only
   (IA-13), and a reference plan on a bar without a signal is labelled as such (IA-04 / IA-07). DISPLAY ONLY. */
const gaDir = (D, name) => { const g = (D.dashboard.gold_arrows || []).find((x) => x.name === name); return g ? g.d : undefined; };
const tri = (x) => (x === 1 ? "▲" : x === -1 ? "▼" : x === 0 ? "·" : "—");
const hv = (sc) => (!isNum(sc) || sc === 50 ? 0 : sc >= 60 ? 1 : sc <= 40 ? -1 : 0);     // a timeframe's trend vote (Overview rule)
function dashPrice(D) {
  const fb = D.meta.forming, lp = livePrice();
  return isNum(lp) ? lp : fb && isNum(fb.c) ? fb.c : D.dashboard.close;
}
// Student-t 0.975 quantile (Cornish-Fisher expansion; within 0.002 of the table for df >= 10)
const t975 = (df) => 1.959964 + 2.37227 / df + 2.82224 / df ** 2 + 2.56 / df ** 3;
// Visuals v86 lgVerdict, on the published forward record: N >= 50, the 95% t-interval of mean R above 0, PF >= 1.2
function recordVerdict(r) {
  if (!r || !(r.n > 0)) return { txt: "no closed trades yet", lv: 0, lo: null, hi: null };
  if (r.n < 50) return { txt: "UNDECIDED · N < 50", lv: 0, lo: null, hi: null };
  if (!isNum(r.avg_r) || !isNum(r.t_stat) || r.t_stat === 0) return { txt: "—", lv: 0, lo: null, hi: null };
  const se = Math.abs(r.avg_r / r.t_stat), h = t975(r.n - 1) * se, lo = r.avg_r - h, hi = r.avg_r + h;
  const txt = lo > 0 && r.profit_factor >= 1.2 ? "EDGE SHOWN" : lo > 0 ? "NO EDGE SHOWN · PF < 1.2" : hi < 0 ? "NO EDGE · interval below 0" : "NO EDGE SHOWN · interval spans 0";
  return { txt, lv: lo > 0 && r.profit_factor >= 1.2 ? 1 : hi < 0 ? -1 : 0, lo, hi };
}
// Visuals f_glNear: the nearest tagged level above / below (PDH PDL PWH PWL PMH PML CDH CDL)
function glNear(D, from) {
  const lq = D.dashboard.liquidity || {}, P = lq.pools || {};
  const L = [["PDH", P.PDH], ["PDL", P.PDL], ["PWH", P.PWH], ["PWL", P.PWL], ["PMH", P.PMH], ["PML", P.PML], ["CDH", lq.cdh], ["CDL", lq.cdl]].filter(([, v]) => isNum(v));
  const up = L.filter(([, v]) => v > from).sort((a, b) => a[1] - b[1])[0] || null;
  const dn = L.filter(([, v]) => v < from).sort((a, b) => b[1] - a[1])[0] || null;
  return { up, dn };
}
const ROOM_USD = 10;                                 // the operator's minimum move (CLAUDE.md target: at least $10)
function renderDash() {
  const el = $("#tvdash"), D = S.data; if (!el || !D) return;
  const d = D.dashboard, M = D.meta, a = D.analog || {}, mac = D.macro || {}, ch = D.chart, n = ch.t.length;
  const p = d.plan || {}, st = d.struct || {}, fl = d.flow || {}, lq = d.liquidity || {}, se = d.session || {}, reg = d.regime || {}, mtf = (d.mtf && d.mtf.scores) || {};
  const dec = d.decision, sig = dec === "BUY" || dec === "SELL", close = d.close;
  const price = dashPrice(D), pc = prevBarClose(D);
  const cls = (x) => (x > 0 ? "bull" : x < 0 ? "bear" : "");
  const sp = (c, t, title) => `<span class="${c}"${title ? ` title="${esc(title)}"` : ""}>${t}</span>`;
  // TradingView table colours (operator 2026-12-09: the dashboard identical to TradingView's): each cell takes ONE text
  // colour and an optional tint, by the rules the TradingView line's Master (v110, tcb() calls) and Visuals strip use.
  // c-*: text (#00C853 bull, #FF5252 bear, #FFC107 warn, #9E9E9E neutral); t15-* / t12-*: the cell tint at 15 % / 12 %
  // (Pine color.new(c, 85) / (c, 88)); t45-*: the structure cell (cBloomBull_D / cBloomBear_D). Display only.
  const tvC = (x) => (x > 0 ? "c-bull" : x < 0 ? "c-bear" : "c-neut");
  const tvV = (up, dn) => (up ? 1 : dn ? -1 : 0);
  // ---- MARKET
  const tfa = [["5M", "5M"], ["15M", "15M"], ["1H", "1H"], ["4H", "4H"], ["1D", "1D"]].map(([k, g]) => { const x = gaDir(D, g); return `${k}${sp(cls(x), tri(x))}`; }).join(" ");
  // Master _sessTicks: by session MEMBERSHIP, New York first (the London / New York overlap is "NY"); the engine's label
  // puts London and the kill zones first ("LONDON", "KZ"), so it read LDN or CLS there (audit 2026-12-02)
  const si = d.sess_in;
  const sessS = si ? (si.ny ? "NY" : si.london ? "LDN" : si.asian ? "ASN" : "CLS")
    : /^NY/.test(se.label || "") ? "NY" : /^LON/.test(se.label || "") ? "LDN" : se.label === "ASIAN" ? "ASN" : "CLS";
  const volOk = Array.isArray(ch.v) && ch.v.slice(-50).some((v) => v > 0);
  const flowS = volOk ? `CVD${fl.cvd_bull ? "▲" : d.evidence && d.evidence.cvd_bear ? "▼" : "·"} Δ${fs(fl.vd_k, 1)}k` : sp("amb", "VOL n/a", "No COMEX futures volume on the last 50 bars (holiday or feed gap): volume reads are off");
  const sessStats = `${isNum(se.exp_pct) ? ` Exp${ti(se.exp_pct)}%` : ""}${isNum(se.manip_prob) ? ` M${ti(se.manip_prob)}%` : ""}${isNum(se.cont_prob) ? ` C${ti(se.cont_prob)}%` : ""}`;
  const mkt1 = `<span id="tvd-px">${dashPxHtml(price, pc)}</span>`;
  const mkt2 = `${tfa}\n${sessS} ${st.bos_label_bull ? "▲" : "·"}${st.bos_label_bear ? "▼" : "·"} ${flowS} ${esc(reg.label || "")} ${esc(reg.vol_tag || "")}${sessStats}\n` +
    `${esc(mac.status_line || "")}\n{${esc(structStr(st))}} [${esc((d.risk && d.risk.lock_str) || "")}]${isNum(mac.vix) ? ` VIX${f(mac.vix, 1)}` : ""}${fl.climax_up ? " CLIMAX▲" : fl.climax_dn ? " CLIMAX▼" : ""}`;
  // ---- BIAS (Master: BULL / BEAR n only when the top score is at least 62, otherwise MIXED)
  const bp = Math.trunc(d.bull_score), sp_ = Math.trunc(d.bear_score), rp = Math.trunc(d.range_score), mx = Math.max(bp, sp_, rp);
  const isBull = mx >= 62 && bp >= sp_ && bp >= rp, isBear = mx >= 62 && sp_ > bp && sp_ >= rp;
  const bias1 = isBull ? sp("bull", `BULL ${bp}`) : isBear ? sp("bear", `BEAR ${sp_}`) : sp("amb", "MIXED");
  const has5 = gaDir(D, "5M") !== null && gaDir(D, "5M") !== undefined, has15 = gaDir(D, "15M") !== null && gaDir(D, "15M") !== undefined;
  const v5 = hv(mtf["5"]), v15 = hv(mtf["15"]), v60 = hv(mtf["60"]), v240 = hv(mtf["240"]);
  const ib = v60 + v240, inst = ib >= 2 ? "BULL" : ib <= -2 ? "BEAR" : ib > 0 ? "BULL-ISH" : ib < 0 ? "BEAR-ISH" : "MIX";
  const iS = { BULL: "▲", BEAR: "▼", "BULL-ISH": "↗", "BEAR-ISH": "↘" }[inst] || "≈";
  const hb = [v15, v60, v240], hbu = hb.filter((x) => x > 0).length, hbd = hb.filter((x) => x < 0).length;
  const htfB = hbu >= 2 ? "BULL" : hbd >= 2 ? "BEAR" : hbu > hbd ? "BULL-ISH" : hbd > hbu ? "BEAR-ISH" : "MIX";
  const ct = (v5 > 0 && /BEAR/.test(inst)) || (v5 < 0 && /BULL/.test(inst)) ? " ↕" : "";
  const bias2 = `C${has5 ? (v5 > 0 ? "▲" : v5 < 0 ? "▼" : "≈") + f(mtf["5"], 0) : "—"} S${has15 ? (v15 > 0 ? "▲" : v15 < 0 ? "▼" : "≈") + f(mtf["15"], 0) : "—"} I${iS}${f(((mtf["60"] || 0) + (mtf["240"] || 0)) / 2, 0)}` +
    ` ${esc((d.mtf && d.mtf.tier) || "A:—")} H:${htfB}${ct}\n${sp("dimx", "trend votes, not odds")}`;
  // ---- SIGNAL
  const decL = dec === "BUY" || dec === "SELL" ? `${dec} ${d.confidence}/100` : dec === "NO TRADE" ? `NO TRADE Q${d.trade_quality}` : dec === "RISK LOCK" ? (d.risk && d.risk.lock_str) || dec : dec;
  const dom = d.bull_score >= d.bear_score && d.bull_score >= d.range_score ? "bull" : d.bear_score >= d.bull_score && d.bear_score >= d.range_score ? "bear" : "";
  const sig1 = `<span class="${dom}">${esc(decL)}<br>score L ${ti(d.bull_score)} S ${ti(d.bear_score)} R ${ti(d.range_score)}</span>`;
  const conf = `${d.stats_warm ? "CONF" : "~CONF"} ${d.confidence}/100 ${{ MEDIUM: "MED", HIGH: "HI", LOW: "LO" }[d.conf_label] || esc(d.conf_label || "")}`;
  // EV: the Master prints it only once the engine has computed it (oEvLabel set: match >= 10 x OUTCOME_N); before that
  // ev is the engine's placeholder 0.0 (analog.default_outputs), which this cell printed as "EV 0.00R" (audit 2026-12-02).
  // Colour as the Master: by the label (|EV| > 0.3 R), not by the sign.
  const evOn = a.ev_label === 1 || a.ev_label === -1 || a.ev_label === 0;
  const mpTxt = d.cal_prob_str === "mP unfit" ? "mP unfit" : `mP ${f(d.cal_prob * 100, 0)}/S${f(d.cal_prob_bear * 100, 0)}`;
  const sig2 = `${sp(evOn ? cls(a.ev_label) : "", `EV ${evOn ? fs(a.ev, 2) + "R" : "—"}`, "Analog expectancy in R (in-sample estimate)")} ` +
    `${sp("", mpTxt, "The engine's model score for long / short. Not a probability: it did not rank outcomes (AUC about 0.5, Amendment 12).")} <span class="uncal">NOT CALIBRATED</span>\n` +
    `${conf} ${sp("dimx", "(score)")}\n` +
    `${sp("", `H/L 1st ${a.pdh1st ?? "—"}/${a.pdl1st ?? "—"}%`, "Analog frequency: which of yesterday's high / low was reached first")} · ${sp("", `BOS ${f(a.bos_cont, 0)}/${f(a.bos_fail, 0)}%`, "Analog frequency: break of structure continued / failed")}\n` +
    `MAE ${f(a.max_adverse_atr, 1)} ATR · Cal ${esc(a.cal_grade || "—")} B${f(a.cal_brier, 2)} · n${a.match ?? "—"}`;
  // ---- STRUCTURE
  const bosS = st.bos_label_bull ? "BOS▲" : st.bos_label_bear ? "BOS▼" : "BOS—";
  const chS = st.choch_bull ? "CHoCH▲" : st.choch_bear ? "CHoCH▼" : "CHoCH—";
  const msS = st.mss_bull ? "MSS▲" : st.mss_bear ? "MSS▼" : "MSS—";
  const stAct = st.mss_bull || st.mss_bear ? msS : st.choch_bull || st.choch_bear ? chS : bosS;
  const stCls = st.mss_bull || st.choch_bull || st.bos_label_bull ? "bull" : st.mss_bear || st.choch_bear || st.bos_label_bear ? "bear" : "";
  // Master _structActiveCol / _structActiveBg: the MSS if one is active, else the CHoCH, else the BOS (each bull / bear / none)
  const stDir = st.mss_bull || st.mss_bear ? tvV(st.mss_bull, st.mss_bear) : st.choch_bull || st.choch_bear ? tvV(st.choch_bull, st.choch_bear) : tvV(st.bos_label_bull, st.bos_label_bear);
  const str1 = sp(stCls, `${bosS} ${chS} ${msS}`);
  const str2 = `${sp(stCls, stAct + ct)}\n${sp(st.bull_act ? "bull" : st.bear_act ? "bear" : "dimx", esc(structStr(st)), "The engine's active structure and its age in bars")}${st.disp_up ? `\n${sp("bull", "DISP▲")}` : st.disp_dn ? `\n${sp("bear", "DISP▼")}` : ""}`;
  // ---- LIQUIDITY (Master: nearest PDH / PWH / PMH above the close, PDL / PWL / PML below)
  const P = lq.pools || {};
  const nearA = [["PDH", P.PDH], ["PWH", P.PWH], ["PMH", P.PMH]].filter(([, v]) => isNum(v) && v > close).sort((x, y) => x[1] - y[1])[0];
  const nearB = [["PDL", P.PDL], ["PWL", P.PWL], ["PML", P.PML]].filter(([, v]) => isNum(v) && v < close).sort((x, y) => y[1] - x[1])[0];
  const lq1 = nearA || nearB ? `${nearA ? nearA[0] + Math.trunc(nearA[1] + Number(S.mt5 || 0)) : "—"}/<wbr>${nearB ? nearB[0] + Math.trunc(nearB[1] + Number(S.mt5 || 0)) : "—"}` : "LIQ —";
  const z = d.zones || {};
  const lq2 = `DRAW ${lq.dest && lq.dest !== "—" ? `${esc(lq.dest)} R${lq.dest_score} · reach ${ti(lq.reach)}${lq.dest_conf ? " " + esc(lq.dest_conf) : ""}` : "—"}` +
    (z.fvg ? `\n${sp(z.fvg[2] ? "bull" : "bear", `FVG ${px(Math.min(z.fvg[0], z.fvg[1]))}-${px(Math.max(z.fvg[0], z.fvg[1]))} ${z.fvg[2] ? "BULL" : "BEAR"}`)}` : "") +
    (z.ob_bull ? `\n${sp("bull", `OB▲ ${px(z.ob_bull[0])}-${px(z.ob_bull[1])}`)}` : "") + (z.ob_bear ? `\n${sp("bear", `OB▼ ${px(z.ob_bear[0])}-${px(z.ob_bear[1])}`)}` : "");
  // ---- PRICE
  const vw = ch.vwap ? ch.vwap[n - 1] : null, e200 = ch.ema200 ? ch.ema200[n - 1] : null;
  const pr1 = `V ${px(vw)}`;
  const pr2 = `E200 ${px(e200)}\nXAUUSD ${esc(M.tf)} ${esc(M.engine_version)}\nBar ${tfmt(Date.parse(M.last_bar_close) / 1000)}`;
  // ---- MACRO (Master row 1: dollar, 10Y, TIPS; row 2: EUR, silver, S&P, correlation health, verdict, day-of-week)
  const gd = (m) => (!m || !m.valid ? 0 : m.gold_bullish ? 1 : m.gold_bearish ? -1 : 0);
  const m1d = gd(mac.DXY) + gd(mac.US10Y);
  const ma1 = `Corr DXY${arrow(mac.DXY)}${isNum(mac.dxy_rsi) ? " R" + Math.trunc(mac.dxy_rsi) : ""} 10Y${arrow(mac.US10Y)} TIP${mac.tips_on === false ? '<span class="dim" title="off: same feed as 10Y">—</span>' : arrow(mac.TIPS)}`;
  const mm = d.macro || {}, ms = mm.strength;
  const dow = (() => { const nm = ["", "Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"], b = d.dow_bull || [], r = d.dow_bear || [];
    return [2, 3, 4, 5, 6].map((k) => { const tot = (b[k] || 0) + (r[k] || 0); return tot > 5 ? nm[k] + Math.trunc((b[k] / tot) * 100) : ""; }).filter(Boolean).join(" "); })();
  const cr = mac.avg_corr_health;
  const ma2 = `Corr EUR${arrow(mac.EURUSD)} XAG${arrow(mac.XAG)} SPX${arrow(mac.SPX, true)} TIP${mac.tips_on === false ? '<span class="dim" title="off: same feed as 10Y">—</span>' : arrow(mac.TIPS)} CR${isNum(cr) ? Math.trunc(cr) : "—"}%\n` +
    `${sp(cls(isNum(ms) ? (ms >= 15 ? 1 : ms <= -15 ? -1 : 0) : 0), `Macro ${esc((mm.label || "—").toLowerCase())} ${fs(ms, 0)}`)}${dow ? `\n${sp("", dow, "Day-of-week bull share, % (the engine's decayed counts; a heuristic, not tested)")}` : ""}`;
  // TradingView line (Master v110): row 1 text = the DXY + 10Y vote (_dxyYldCol), tint = the macro verdict (_macroBg:
  // BULL green, BEAR red, N/A grey, else amber) at 15 %; row 2 text = the EUR + silver + S&P + TIPS vote (_macro2Col; the
  // S&P counts for gold when it falls, as there), tint = correlation health (_crCol: >= 60 green, >= 40 amber, else red) at 12 %
  const xg = mac.XAG && isNum(mac.XAG.value) && isNum(mac.XAG.ema20) ? Math.sign(mac.XAG.value - mac.XAG.ema20) : 0;
  const m2v = gd(mac.EURUSD) + xg - gd(mac.SPX) + gd(mac.TIPS);
  const mlab = mm.label || "N/A";
  const mtint1 = `${tvC(m1d)} t15-${mlab === "BULL" ? "bull" : mlab === "BEAR" ? "bear" : mlab === "N/A" ? "neut" : "warn"}`;
  const mtint2 = `${tvC(m2v)} t12-${isNum(cr) ? (cr >= 60 ? "bull" : cr >= 40 ? "warn" : "bear") : "neut"}`;
  // ---- RISK (fixed risk % of the account only, IA-13; nothing is sized without a signal)
  const k = d.kelly || {}, acct = S.account || ACCT_DEFAULT, rpct = riskPctFixed();
  const costPts = isNum(k.cost_pts) ? k.cost_pts : d.checks && d.checks.cost_pts;
  const perLotD = isNum(p.dist) && p.dist > 0 ? (p.dist + (isNum(costPts) ? costPts : 0)) * ((M.config && M.config.point_value) || 100) : 0;
  const lotsFixed = sig && perLotD > 0 ? fixedLots(acct, perLotD) : 0;
  // Cst = the round-trip cost as a % of the STOP distance, as the Master prints it (_costToTargetPct = live cost / tpDist,
  // tpDist = |entry - SL|, Master 2692 / 5499). It was divided by the TP1 distance, so it read about a third of the
  // Master's figure (operator 2026-12-02: TradingView Cst 9.7% vs website 3.0% on the same 0.77 cost).
  const slD = isNum(p.sl) && isNum(p.entry) ? Math.abs(p.entry - p.sl) : null;
  const cst = isNum(costPts) && slD > 0 ? costPts / slD * 100 : null;
  const rk1 = `RRg 1:${f(p.rr2, 1)} SL ${isNum(p.dist) && d.aatr > 0 ? f(p.dist / d.aatr, 1) : "—"} ATR\nRisk ${f(rpct, 1)}% ${sig ? `$${Math.round(acct * rpct / 100)} ${f(lotsFixed, 2)}L` : sp("dimx", "no signal")} Cst ${isNum(cst) ? f(cst, 1) + "%" : "—"}`;
  // WR as the Master's wrStr: from 30 analogs, in the bias direction (the bear rate when the bear bias leads, F-A28),
  // truncated. It printed the long rate in every direction, and the 50% placeholder below 30 analogs (audit 2026-12-02).
  const wrDir = d.bear_bias > d.bull_bias ? a.bear : a.wr;
  const wrTxt = a.match >= 30 && isNum(wrDir) ? `${ti(wrDir)}%` : "—";
  const rk2 = `${sp("", `WR ${wrTxt}`, `Analog win rate (in-sample), ${d.bear_bias > d.bull_bias ? "short" : "long"} side`)} ${sp("", `ROLL ${d.oos_neff >= 10 && isNum(a.oos_wr) ? `${ti(a.oos_wr)}% N${a.oos_n}/${d.oos_neff}eff` : "—"}`, "Rolling trailing slice: not a holdout (F-037)")} PF ${f(a.profit_factor, 2)}\n${sp("dimx", "analog, in-sample")}`;
  // ---- DECISION
  const grade = (c) => { const s = Math.min(Math.max(Math.trunc(c / 20), 0), 5); return s >= 4 ? "A" : s >= 3 ? "B" : s >= 2 ? "C" : "D"; };
  const waitish = dec === "WAIT" || dec === "NO TRADE" || dec === "WARMUP";
  const decBox = dec === "RISK LOCK" ? esc((d.risk && d.risk.lock_str) || dec) : waitish ? `${esc(decL)} TQ${d.trade_quality}${esc(d.tq_grade || "")}<br>BIAS ${esc(d.bias_label)}${d.blk_why ? " · " + esc(d.blk_why) : ""}`
    : `${esc(decL)} ${grade(d.confidence)} TQ${d.trade_quality}${esc(d.tq_grade || "")}`;
  const decCls = dec === "BUY" ? "buy" : dec === "SELL" ? "sell" : "";      // Master _dirBg: BUY green, SELL red, else grey
  const agree = sig ? ["5M", "15M", "1H", "4H", "1D"].filter((g) => gaDir(D, g) === (dec === "BUY" ? 1 : -1)).length : 0;
  const H2 = D.h2 && !D.h2.error ? D.h2 : null, hs = H2 && H2.last_signal;
  // H2 (research arm): its levels only while the signal is live; a stale one keeps its date and outcome only
  const h2stale = !!(hs && hs.status && hs.status.stale);
  const h2l = hs ? `\nH2 last ${hs.dir === "LONG" ? "BUY" : "SELL"} ${tfmt(hs.t)} ${h2stale ? `○ stale${hs.status.outcome ? " · " + esc(hs.status.outcome) : ""}` : "● live"}` +
    (h2stale ? "" : `\nentry ${px(hs.entry)} SL ${px(hs.sl)}\nTP1 ${px(hs.tp1)} · TP2 ${px(hs.tp2)}`) : "";
  const dc2 = `RR 1:${f(p.rr2, 1)}${sig && lotsFixed > 0 ? ` $${Math.round(acct * rpct / 100)} ${f(lotsFixed, 2)}L` : ""}\n${esc(d.decision_log || "")}\nAgree ${Math.trunc(agree / 5 * 100)}%${h2l}`;
  // per-cell colour and tint, as the TradingView line's Master sets them (tcb() text_color / bgcolor)
  const mcs = d.mtf && d.mtf.conf_score, sl = se.label;
  const mktC2 = `${tvC(isNum(mcs) ? (mcs > 20 ? 1 : mcs < -20 ? -1 : 0) : 0)} t12-${sl === "LONDON" || sl === "NY" ? "bull" : sl === "ASIAN" ? "warn" : "neut"}`;
  const biasC = isBull ? "c-bull" : isBear ? "c-bear" : "c-warn";
  const sigC1 = dom === "bull" ? "c-bull" : dom === "bear" ? "c-bear" : "c-neut";
  const sigC2 = evOn && a.ev_label > 0 ? "c-evup" : evOn && a.ev_label < 0 ? "c-evdn" : "c-gray";
  const dest = lq.dest || "", lqC2 = /^(PDL|PWL|PML|EQL)$/.test(dest) ? "c-bull" : /^(PDH|PWH|PMH|EQH)$/.test(dest) ? "c-bear" : "c-neut";
  const atp = reg.atr_pct, rkC1 = isNum(atp) ? (atp > 75 ? "c-warn" : atp < 25 ? "c-bull" : "c-neut") : "c-neut";
  const pf = a.profit_factor, rkC2 = isNum(pf) ? (pf >= 1.5 ? "c-evup" : pf >= 1.0 ? "c-pfmid" : "c-evdn") : "c-gray";
  const h2Now = hs && !h2stale && Array.isArray(ch.t) && hs.t === ch.t[n - 1] ? (hs.dir === "LONG" ? 1 : -1) : 0;
  const cols = [
    ["MARKET", mkt1, mkt2, "", mktC2], ["BIAS", bias1, bias2, biasC, biasC], ["SIGNAL", sig1, sig2, sigC1, sigC2],
    ["STRUCTURE", str1, str2, tvC(stDir), `c-neut${stDir > 0 ? " t45-bull" : stDir < 0 ? " t45-bear" : ""}`], ["LIQUIDITY", lq1, lq2, "c-neut", lqC2],
    ["PRICE", pr1, pr2, "c-white", "c-neut"], ["MACRO", ma1, ma2, mtint1, mtint2], ["RISK", rk1, rk2, rkC1, rkC2],
    ["DECISION", decBox, dc2, "dec " + decCls, h2Now > 0 ? "c-bull" : h2Now < 0 ? "c-bear" : "c-white"],
  ];
  // ---- the strip (developed line, Visuals f_tk)
  const R = d.daily_regime || {};
  const rgTxt = R.label === "LONG" ? "▲ LONG" : R.label === "SHORT" ? "▼ SHORT" : R.label === "FLAT" ? "◆ FLAT" : "—";
  const rgTip = `Daily regime · UNTESTED hypothesis (context, never a signal). 12-month return ${isNum(R.ret12) ? fs(R.ret12, 1) + "%" : "—"} (month-end ${f(R.m1)} vs ${f(R.m13)}) · last completed day ${esc(R.asof_day || "—")} closed ${isNum(R.close) && isNum(R.sma200) ? (R.close > R.sma200 ? "above" : "below") : "—"} its 200-day average ${f(R.sma200)}. ` +
    `Real yield 20d ${isNum(R.ry20) ? fs(R.ry20, 2) : "—"} · DXY 20d ${isNum(R.dxy20) ? fs(R.dxy20, 2) : "—"} → ${R.macro === 1 ? "20d macro supports gold" : R.macro === -1 ? "20d macro against gold" : R.macro === 0 ? "20d macro mixed" : "20d macro: no data"} (not the Master's MACRO).`;
  const s1 = mtf["60"], s4 = mtf["240"], sD = mtf.D, votes = [s1, s4, sD].map(hv);
  const tUp = votes.filter((x) => x > 0).length >= 2, tDn = votes.filter((x) => x < 0).length >= 2;
  const trTip = `1H ${f(s1, 0)} · 4H ${f(s4, 0)} · 1D ${f(sD, 0)} (>=60 up, <=40 down; 2 of 3 decide)${isNum(e200) ? ` · price ${close > e200 ? "above" : "below"} EMA200` : ""}. Trend scores, not calibrated odds.`;
  // a closed H2 trade is history, not a call: say so (operator, 30 Nov: a week-old "SELL ○" read as a current sell)
  const h2v = hs ? (hs.status && hs.status.closed ? `last ${hs.dir === "LONG" ? "BUY" : "SELL"} · closed`
    : `${hs.dir === "LONG" ? "BUY" : "SELL"} ${hs.status && hs.status.stale ? "○" : "●"}`) : "none yet";
  const h2c = !hs ? "" : hs.status && (hs.status.stale || hs.status.closed) ? "dimx" : hs.dir === "LONG" ? "bull" : "bear";
  const h2Tip = hs ? `Research arm H2 (Sweep & Value), last signal ${tfmt(hs.t)}: ${hs.status ? `${hs.status.stale ? "stale" : "live"} · ${hs.status.outcome}${hs.status.why && hs.status.why.length ? " · " + hs.status.why.join(", ") : ""}` : ""}. A research test, not a trade instruction.` : "Research arm H2: no signal in this chart's history.";
  const sw = lastSweepAny(D, S.index && S.index.alerts && S.index.alerts.sweeps), swLvl = sw ? sw.lvl : null;
  const swTip = sw ? `${sw.dir < 0 ? "Buy-side (a high)" : "Sell-side (a low)"} taken: ${esc(sw.name)}${isNum(sw.lvl) ? " " + px(sw.lvl) : ""}, wick ${px(sw.wick)} · ${tfmt(sw.t)} · ${sw.src}` : "No sweep in the chart window";
  const gn = glNear(D, close), upR = gn.up ? gn.up[1] - close : null, dnR = gn.dn ? close - gn.dn[1] : null;
  const room = `↓${isNum(dnR) ? f(dnR, 1) + (dnR >= ROOM_USD ? "✓" : "✗") : "—"}  ↑${isNum(upR) ? f(upR, 1) + (upR >= ROOM_USD ? "✓" : "✗") : "—"}`;
  const roomTip = `Space from the last close to the nearest tagged level: below ${gn.dn ? `${gn.dn[0]} ${px(gn.dn[1])}` : "none"}, above ${gn.up ? `${gn.up[0]} ${px(gn.up[1])}` : "none"}. ✓ = at least $${ROOM_USD} of room. Display only: no gate, no signal.`;
  const vDeg = !(isNum(fl.vah) && isNum(fl.val)) || fl.vah === fl.val;
  const vTxt = vDeg ? "no volume profile" : `${close > fl.vah ? "above value" : close < fl.val ? "below value" : close >= fl.vpoc ? "over POC" : "under POC"} ${px(fl.vpoc)}`;
  const vCls = vDeg ? "" : close < fl.val ? "bull" : close > fl.vah ? "bear" : "";
  const vTip = vDeg ? "The 100-bar value area needs COMEX futures volume; there was none on these bars." : `VAL ${px(fl.val)} · POC ${px(fl.vpoc)} · VAH ${px(fl.vah)} (100 bars, COMEX futures volume)`;
  const mxG = isNum(ms) ? (ms >= 15 ? "▲" : ms <= -15 ? "▼" : "◆") : "—";
  const NW = window.QCosts && D.news ? QCosts.newsState(D.news, Date.now() / 1000) : { in_window: null, next: null };
  const c = d.checks || {}, cpa = c.cost_pct_atr, cLv = !isNum(cpa) ? 0 : cpa > c.cost_red_pct ? 2 : cpa > c.cost_amber_pct ? 1 : 0;
  const nLeft = NW.next ? NW.next.t - Date.now() / 1000 : null, nLv = NW.in_window ? 2 : isNum(nLeft) && nLeft < 6 * 3600 ? 1 : 0;
  const churnOn = !!(c.churn && c.churn.churn), lock = !!(d.risk && d.risk.lock);
  const ck = [lock ? "STOP DAY" : "", nLv === 2 ? "NEWS" : nLv === 1 ? `${NW.next.name} ${dur(nLeft)}` : "", cLv >= 1 ? `COST ${f(cpa, 0)}%` : "", churnOn ? "CHURN" : ""].filter(Boolean);
  const ckLv = Math.max(nLv, cLv, lock ? 2 : 0, churnOn ? 1 : 0);
  const ckTip = `News: ${NW.in_window ? "in the window: " + NW.in_window.name : NW.next ? `next ${NW.next.name} in ${dur(nLeft)}` : "calendar ended"} · cost ${f(c.cost_pts, 2)} pts = ${f(cpa, 0)}% of 1 ATR (amber > ${c.cost_amber_pct}%, red > ${c.cost_red_pct}%) · churn ${c.churn ? c.churn.flips : "—"} structure flips in 20 bars · risk lock ${lock ? "ON" : "off"}`;
  const H4 = D.h4 && !D.h4.error ? D.h4 : null, rv = recordVerdict(H4 && H4.forward);
  const rTip = H4 && H4.forward && H4.forward.n ? `Arm H4 forward record (current engine), ${esc(M.tf)}: ${H4.forward.n} closed trades, mean ${fs(H4.forward.avg_r, 3)} R` +
    `${isNum(rv.lo) ? `, 95% interval ${fs(rv.lo, 3)} to ${fs(rv.hi, 3)} R` : ""}, profit factor ${f(H4.forward.profit_factor, 2)}. Rule: N >= 50, interval of mean R above 0, PF >= 1.2.` : "Arm H4: no forward record on this timeframe.";
  const tiles = [
    ["DAILY REGIME", rgTxt, R.label === "LONG" ? "bull" : R.label === "SHORT" ? "bear" : "", rgTip],
    ["TREND 1H·4H·1D", tUp ? "▲ UP" : tDn ? "▼ DOWN" : "◆ MIXED", tUp ? "bull" : tDn ? "bear" : "", trTip],
    ["H2 SIGNAL", h2v, h2c, h2Tip],
    ["LAST SWEEP", sw ? `${sw.dir < 0 ? "HIGH" : "LOW"} ${px(swLvl)}` : "none yet", sw ? (sw.dir < 0 ? "bear" : "bull") : "", swTip],
    [`ROOM $${ROOM_USD}`, room, "", roomTip],
    ["VALUE · POC", vTxt, vCls, vTip],
    ["MACRO · = Master", `${mxG} ${fs(ms, 0)}`, mxG === "▲" ? "bull" : mxG === "▼" ? "bear" : "", `Macro ${mm.label || "—"} · votes bull ${mm.bull_votes ?? "—"} / bear ${mm.bear_votes ?? "—"} (±15 = a side). The Master's macro score.`],
    ["CHECKS", ck.length ? ck.join(" · ") : "OK ✓", ckLv === 2 ? "bear" : ckLv === 1 ? "amb" : "bull", ckTip],
    [`RECORD · H4 · ${esc(M.tf)}`, rv.txt, rv.lv === -1 ? "bear" : rv.lv === 1 ? "bull" : "amb", rTip],
  ];
  el.innerHTML = `<div class="tvd-cols">${cols.map(([h, r1, r2, t1 = "", t2 = ""]) => `<div class="tvd-col"><div class="h">${h}</div><div class="p ${t1}"><div>${r1}</div></div><div class="s ${t2}"><div>${r2}</div></div></div>`).join("")}</div>` +
    `<div class="tvd-strip">${tiles.map(([h, v, vc, tip]) => `<div class="tvd-tile" title="${esc(tip)}"><div class="h">${h}</div><div class="v ${vc}">${esc(v)}</div></div>`).join("")}</div>`;
  placeDash();
}
// MARKET row 1: price and change against the PREVIOUS BAR's close, as the Master prints it (_chgPct = (close - close[1])
// / close[1], "#.##"). It was the previous trading day's close, which is the header's figure, not the Master's
// (audit 2026-12-02). The bar in progress (live tick or the run's forming bar) is measured from the last closed bar.
function prevBarClose(D) {
  const ch = D && D.chart, n = ch && ch.c ? ch.c.length : 0; if (!n) return null;
  const fb = D.meta && D.meta.forming, live = isNum(livePrice()) || (fb && isNum(fb.c));
  return live ? ch.c[n - 1] : n >= 2 ? ch.c[n - 2] : null;
}
function dashPxHtml(p, pc) {
  const c = isNum(p) && isNum(pc) && pc ? (p - pc) / pc * 100 : null;
  // the whole cell in one colour, as the Master's _chgCol (change >= 0 green, else red)
  return `<span class="${isNum(c) ? (c >= 0 ? "c-bull" : "c-bear") : ""}">${isNum(p) ? p.toFixed(2) : "—"} ${isNum(c) ? fs(c, 2) + "%" : ""}</span>`;
}
// The live price into the MARKET cell between engine runs (renderQuote calls it on every quote)
function updDashPrice() {
  const el = $("#tvd-px"), D = S.data; if (!el || !D) return;
  el.innerHTML = dashPxHtml(dashPrice(D), prevBarClose(D));
}
/* The Master's plan strip at the chart's foot. With a signal it is the plan; without one it is the engine's reference
   levels for the side its scores lean to, marked "reference only · not a signal", never an instruction to enter. */
function renderPlanStrip() {
  const el = $("#tvplan"), D = S.data; if (!el || !D) return;
  const d = D.dashboard, p = d.plan || {}, dec = d.decision, sig = dec === "BUY" || dec === "SELL";
  if (!S.toggles.plan || !isNum(p.entry)) { el.innerHTML = ""; placeDash(); return; }
  const side = p.long ? "LONG" : "SHORT", c = p.long ? "bull" : "bear";
  const tch = (x) => (isNum(x) ? ` <i>${f(x, 0)}%</i>` : "");
  const tb = p.tp_basis || [];
  el.innerHTML = (sig ? `<span class="pl-tag solid ${c}">${esc(dec)} PLAN</span>` : `<span class="pl-tag ${c}">${side} PLAN</span><span class="pl-ref">reference only · decision ${esc(dec)} · not a signal</span>`) +
    `<span>ENTRY ${px(p.entry)}</span><span class="bear">SL ${px(p.sl)}${tch(p.p_sl)}</span>` +
    `<span class="bull">TP1 ${px(p.tp1)}${tch(p.p_tp1)}</span><span class="bull">TP2 ${px(p.tp2)}${tch(p.p_tp2)}</span><span class="bull">TP3 ${px(p.tp3)}${tch(p.p_tp3)}</span>` +
    `<span>RR 1:${f(p.rr1, 1)}/1:${f(p.rr2, 1)}/1:${f(p.rr3, 1)}</span><span><i>SL</i> ${esc(p.sl_basis || "—")} <i>TP</i> ${esc(tb.join("/") || "—")}${d.regime ? ` [${esc(d.regime.label)}]` : ""}</span>` +
    `<span><i>% = touch within ${p.horizon_bars ?? "—"} bars, analog frequency</i></span><span>EV race ${fs(p.ev, 2)}R <i>n${f(p.race_n, 0)}</i></span><span class="uncal">NOT CALIBRATED</span>`;
  placeDash();
}
// Wide screens: the table floats over the chart and the price scale starts below it; narrow screens: it stacks above.
const DASH_WIDE = matchMedia("(min-width: 1100px)");
// web view (operator 2026-12-09): the dashboard floats over the chart as at 1600 px, whatever width the browser reports;
// on a phone it stacks above the chart in larger cells, so it covers no candle (operator 2026-12-14)
const dashWide = () => !PHONE && (document.documentElement.classList.contains("web-view") || DASH_WIDE.matches);
function placeDash() {
  const pane = $("#tv-pane"), dash = $("#tvdash"), plan = $("#tvplan"); if (!pane || !dash) return;
  const on = S.toggles.dash !== false;
  dash.classList.toggle("hidden", !on);
  pane.classList.toggle("overlay", dashWide());
  // the chart fills the screen below everything above it, whatever its height (a header that wraps on a narrower
  // screen included); an opened terminal detail is left out, so opening it does not shrink the chart (operator 2026-12-01)
  const det = $("#bbg-detail"), chTop = Math.ceil($("#chart").getBoundingClientRect().top + window.scrollY - (det && det.offsetParent ? det.offsetHeight : 0));
  // the chart's height never moves its top, so updating on every change cannot loop
  if (chTop > 0 && placeDash.top !== chTop) { placeDash.top = chTop; document.documentElement.style.setProperty("--chart-top", `${chTop}px`); }
  if (!C || !C.main) return;
  const H = $("#chart").clientHeight || 1, wide = dashWide();
  // the price scale starts 6 px under the table and ends just above the plan strip (operator 2026-12-01: no empty space)
  const top = wide && on && dash.offsetHeight ? Math.min(0.5, (dash.offsetTop + dash.offsetHeight + 6) / H) : 0.08;
  const bot = wide && plan && plan.offsetHeight ? Math.min(0.2, (plan.offsetHeight + 12) / H) : 0.06;
  const k = `${top.toFixed(3)}|${bot.toFixed(3)}`; if (C.margins === k) return;
  C.margins = k;
  C.main.priceScale("right").applyOptions({ scaleMargins: { top, bottom: bot } });
}
DASH_WIDE.addEventListener ? DASH_WIDE.addEventListener("change", placeDash) : DASH_WIDE.addListener(placeDash);
new ResizeObserver(() => placeDash()).observe(document.querySelector("#tv-pane"));
// the phone sizes (?view=phone only): the right panel keeps the essentials; the market brief moves to the top of the column
// under the chart, whole (operator 2026-12-14: "Sqeez right columns and give necessary information only"). It is written by
// id, so its renderer does not change. The gold sentiment stays with the live price in the panel (operator 2026-12-15).
(function moveBriefOnPhone() {
  if (!PHONE) return;
  const col = document.querySelector(".layout .main-col"), brief = $("#brief");
  if (!col || !brief) return;
  const box = document.createElement("section");
  box.className = "card rp-out"; box.id = "rp-out"; box.setAttribute("aria-label", "Market brief");
  box.append(brief);
  col.prepend(box);
})();

/* ---------- chart ---------- */
let C = null;
// pixels per bar now (after any zoom): the pane width over the visible logical range
const barPx = (ts, W) => { const r = ts.getVisibleLogicalRange(); return r && r.to > r.from ? W / (r.to - r.from) : 6; };
/* ---------- TradingView's sweep crosses (operator 2026-12-09: "Add the TradingView chart markers like BOS and sweep
   crosses"). The Visuals script's own detector (v110 lines 623-673), display only: a pivot is a high (low) strictly above
   (below) the 5 bars on each side, as quantum/ta.pivothigh, known 5 bars later; a closed bar whose high trades above the
   last known pivot high and closes back below it is a sweep of it (✕ at the bar's high), and the mirror for lows. The last
   pivot is not consumed: each bar that does it is marked. Not the engine's SWEEP (previous day / week / month pools) and
   not the phone's 15m sweep monitor; neither is changed. ---------- */
function pivotSweeps(h, l, c, len = 5) {
  const n = Math.min(h.length, l.length, c.length), out = [];
  let lastPH = null, lastPL = null;
  for (let i = 0; i < n; i++) {
    const j = i - len;
    if (j - len >= 0) {
      let okH = isNum(h[j]), okL = isNum(l[j]);
      for (let k = j - len; k <= j + len && (okH || okL); k++) {
        if (k === j) continue;
        if (!isNum(h[k]) || !(h[j] > h[k])) okH = false;
        if (!isNum(l[k]) || !(l[j] < l[k])) okL = false;
      }
      if (okH) lastPH = h[j];
      if (okL) lastPL = l[j];
    }
    if (lastPH !== null && isNum(h[i]) && isNum(c[i]) && h[i] > lastPH && c[i] < lastPH) out.push({ i, dir: -1, px: h[i], lvl: lastPH });
    if (lastPL !== null && isNum(l[i]) && isNum(c[i]) && l[i] < lastPL && c[i] > lastPL) out.push({ i, dir: 1, px: l[i], lvl: lastPL });
  }
  return out;
}
// The structure labels TradingView draws (Visuals v95 SX block, from the Master's own structure states): a bar with a BOS
// state or the first bar of a CHoCH / MSS state, one label per side (MSS, else CHoCH, else BOS), the last 25 kept
// (structKeep). The payload's chart.tv_struct carries them (report.tv_struct_labels: the engine's per-bar label states,
// checked bar by bar against the engine); an older payload falls back to the engine's BOS / CHoCH / MSS events, which
// are fewer (its BOS event also needs a strong body, volume and the ADX gate).
const STRUCT_RANK = { MSS: 3, CHoCH: 2, BOS: 1 };
function structLabels(D, keep = 25) {
  const ch = D && D.chart, ts = ch && ch.t;
  if (ch && Array.isArray(ch.tv_struct) && Array.isArray(ts))
    return ch.tv_struct.filter((x) => isNum(ts[x[0]])).map((x) => ({ t: ts[x[0]], dir: x[1], type: x[2] })).slice(-keep)
      .map((x) => ({ ...x, text: `${x.type}${x.dir > 0 ? "▲" : "▼"}` }));
  const markers = D && D.markers, by = new Map();
  for (const m of markers || []) {
    if (!STRUCT_RANK[m.type] || (m.dir !== 1 && m.dir !== -1)) continue;
    const k = `${m.t}:${m.dir}`, o = by.get(k);
    if (!o || STRUCT_RANK[m.type] > STRUCT_RANK[o.type]) by.set(k, { t: m.t, dir: m.dir, type: m.type });
  }
  return [...by.values()].sort((a, b) => a.t - b.t || a.dir - b.dir).slice(-keep).map((x) => ({ ...x, text: `${x.type}${x.dir > 0 ? "▲" : "▼"}` }));
}
/* ---------- chart labels layer: level segments with end tags, and event labels (display only) ----------
   Levels run from the bar where they formed to the current candle and carry their name at that end;
   overlay lines (EMAs, VWAPs, bands) are named at their last point; BOS / CHoCH / MSS / sweep / signal
   events get a filled label above (bearish) or below (bullish) the bar, stacked so they never overlap. */
class LabelsPrimitive {
  constructor() { this.segs = []; this.ends = []; this.events = []; this.hl = new Map(); this.lastT = null; this.deltas = []; this.xs = []; }
  attached({ chart, series, requestUpdate }) { this.chart = chart; this.series = series; this.req = requestUpdate; }
  detached() {}
  set(o) { Object.assign(this, o); this.req && this.req(); }
  updateAllViews() {}
  paneViews() {
    const self = this;
    return [{ zOrder: () => "top", renderer: () => ({ draw: (target) => target.useBitmapCoordinateSpace((sc) => self.draw(sc)) }) }];
  }
  draw(sc) {
    const ctx = sc.context, hr = sc.horizontalPixelRatio, vr = sc.verticalPixelRatio, ts = this.chart.timeScale(), se = this.series;
    const W = sc.bitmapSize.width / hr, xEnd = this.lastT !== null ? ts.timeToCoordinate(this.lastT) : null;
    if (xEnd === null) return;
    const LK = PHONE ? 1.2 : 1;                         // a phone: the labels a size up, as the axes
    const font = (px, w = 600) => `${w} ${px * LK * vr}px Inter, system-ui, sans-serif`;
    const pill = (x, y, text, bg, fg, border) => {     // x, y in CSS px; returns width
      ctx.font = font(10.5, 700);
      const tw = ctx.measureText(text).width / hr, w = tw + 10 * LK, h = 16 * LK;
      ctx.fillStyle = bg; ctx.beginPath(); ctx.roundRect(x * hr, (y - h / 2) * vr, w * hr, h * vr, 3 * hr); ctx.fill();
      if (border) { ctx.strokeStyle = border; ctx.lineWidth = 1 * hr; ctx.stroke(); }
      ctx.fillStyle = fg; ctx.textBaseline = "middle"; ctx.fillText(text, (x + 5 * LK) * hr, y * vr + 0.5 * vr);
      return w;
    };
    // 1 level segments: origin bar -> current candle
    for (const g of this.segs) {
      const y = se.priceToCoordinate(g.price); if (y === null) continue;
      let x0 = ts.timeToCoordinate(g.t0); if (x0 === null) x0 = 0;
      ctx.strokeStyle = g.color; ctx.lineWidth = (g.w || 1) * hr;
      // 3 = bold round dots (the 4h high / low): a zero-length dash with round caps draws one dot per step
      ctx.setLineDash(g.dash === 1 ? [2 * hr, 3 * hr] : g.dash === 2 ? [6 * hr, 4 * hr] : g.dash === 3 ? [0.01 * hr, 8 * hr] : []);
      ctx.lineCap = g.dash === 3 ? "round" : "butt";
      ctx.beginPath(); ctx.moveTo(Math.max(0, x0) * hr, Math.round(y * vr) + 0.5); ctx.lineTo(xEnd * hr, Math.round(y * vr) + 0.5); ctx.stroke();
    }
    ctx.setLineDash([]); ctx.lineCap = "butt";
    // 2 end tags beside the current candle, spread so they never overlap (a leader joins a moved tag)
    const tags = [];
    for (const g of [...this.segs.map((s) => ({ ...s, label: s.onAxis ? s.name : s.alt || `${s.name} ${px(s.price)}` })), ...this.ends]) {
      const y = se.priceToCoordinate(g.price); if (y !== null) tags.push({ ...g, y, ty: y });
    }
    tags.sort((a, b) => a.y - b.y);
    for (let k = 1; k < tags.length; k++) if (tags[k].ty - tags[k - 1].ty < 17 * LK) tags[k].ty = tags[k - 1].ty + 17 * LK;
    const x = xEnd + 10;
    for (const g of tags) {
      if (Math.abs(g.ty - g.y) > 1) { ctx.strokeStyle = g.color; ctx.lineWidth = 1 * hr; ctx.beginPath(); ctx.moveTo(xEnd * hr, g.y * vr); ctx.lineTo((x - 2) * hr, g.ty * vr); ctx.stroke(); }
      pill(x, g.ty, g.label, g.solid ? g.color : this.bg, g.solid ? "#ffffff" : g.color, g.color);
    }
    // 2b per-bar signed volume under each candle (+1.2k / -0.5k), as the Pine chart prints it; only when the bars
    // are wide enough to read and the bar has volume (COMEX futures volume on spot bars; none on holidays)
    const spacing = barPx(ts, W);
    if (this.deltas.length && spacing >= 22) {
      ctx.font = font(9.5, 600); ctx.textBaseline = "top"; ctx.textAlign = "center";
      for (const g of this.deltas) {
        const xb = ts.timeToCoordinate(g.t); if (xb === null || xb < 0 || xb > W) continue;
        const y = se.priceToCoordinate(g.low); if (y === null) continue;
        ctx.fillStyle = g.v >= 0 ? this.up : this.dn;
        ctx.fillText(`${g.v >= 0 ? "+" : "−"}${(Math.abs(g.v) / 1000).toFixed(1)}k`, xb * hr, (y + 5) * vr);
      }
      ctx.textAlign = "start";
    }
    // 2c TradingView's sweep crosses: a magenta ✕ at the swept wick (Visuals plotshape xcross, location.absolute, size tiny)
    if (this.xs.length) {
      ctx.strokeStyle = "#E040FB"; ctx.lineWidth = 1.6 * hr; const r = 3.5;
      for (const g of this.xs) {
        const xb = ts.timeToCoordinate(g.t); if (xb === null || xb < -10 || xb > W + 10) continue;
        const y = se.priceToCoordinate(g.px); if (y === null) continue;
        ctx.beginPath(); ctx.moveTo((xb - r) * hr, (y - r) * vr); ctx.lineTo((xb + r) * hr, (y + r) * vr);
        ctx.moveTo((xb + r) * hr, (y - r) * vr); ctx.lineTo((xb - r) * hr, (y + r) * vr); ctx.stroke();
      }
    }
    // 3 event labels above / below their bar, in lanes so they do not collide. TradingView's structure labels (e.tv) sit
    // as it draws them: a small solid box with white text, bullish above the bar and bearish below, pointing at the bar.
    const placed = { up: [], dn: [] };
    for (const e of this.events) {
      const xb = ts.timeToCoordinate(e.t); if (xb === null || xb < -40 || xb > W + 40) continue;
      const hl = this.hl.get(e.t); if (!hl) continue;
      const above = e.above !== undefined ? e.above : e.dir < 0, base = se.priceToCoordinate(above ? hl[0] : hl[1]); if (base === null) continue;
      ctx.font = e.tv ? font(9, 600) : font(10.5, 700);
      const w = ctx.measureText(e.text).width / hr + (e.tv ? 8 : 10) * LK, x0 = xb - w / 2, bh = (e.tv ? 14 : 18) * LK;
      // place the label clear of every label already drawn (true box collision), moving away from the bar
      const boxes = placed[above ? "up" : "dn"].concat(placed[above ? "dn" : "up"]);
      const gap = (e.tv ? 13 : 22) * LK;
      let y = above ? base - gap : base + gap, tries = 0;
      const hit = (yy) => boxes.some((r) => x0 < r.x1 + 3 && x0 + w > r.x0 - 3 && Math.abs(yy - r.y) < bh);
      while (tries < 3 && hit(y)) { y += above ? -bh : bh; tries++; }
      if (hit(y)) continue;                                             // too crowded: the shape and the legend still show it
      placed[above ? "up" : "dn"].push({ x0, x1: x0 + w, y });
      if (e.tv) {
        const h = 14 * LK, top = y - h / 2;
        ctx.fillStyle = e.color; ctx.beginPath(); ctx.roundRect(x0 * hr, top * vr, w * hr, h * vr, 2 * hr); ctx.fill();
        // the pointer: down from a label above the bar, up from one below (label_down / label_up)
        const tipY = above ? top + h + 4 : top - 4, baseY = above ? top + h : top;
        ctx.beginPath(); ctx.moveTo((xb - 4) * hr, baseY * vr); ctx.lineTo((xb + 4) * hr, baseY * vr); ctx.lineTo(xb * hr, tipY * vr); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#ffffff"; ctx.textBaseline = "middle"; ctx.textAlign = "center"; ctx.fillText(e.text, xb * hr, y * vr + 0.5 * vr); ctx.textAlign = "start";
        continue;
      }
      // a hairline from the label to its bar
      ctx.strokeStyle = e.color; ctx.globalAlpha = 0.5; ctx.lineWidth = 1 * hr; ctx.beginPath();
      ctx.moveTo(xb * hr, (above ? y + 8 : y - 8) * vr); ctx.lineTo(xb * hr, (above ? base - 4 : base + 4) * vr); ctx.stroke(); ctx.globalAlpha = 1;
      pill(x0, y, e.text, e.solid ? e.color : this.bg, e.solid ? "#ffffff" : e.color, e.color);
    }
  }
}
class ZonesPrimitive {
  constructor() { this.zones = []; this.cone = null; this.sess = []; }
  attached({ chart, series, requestUpdate }) { this.chart = chart; this.series = series; this.req = requestUpdate; }
  detached() {}
  set(zones, sess) { this.zones = zones; if (sess) this.sess = sess; this.req && this.req(); }
  updateAllViews() {}
  paneViews() {
    const self = this;
    return [{
      zOrder: () => "bottom",
      renderer: () => ({
        draw: (target) => {
          target.useBitmapCoordinateSpace((scope) => {
            const ctx = scope.context, hr = scope.horizontalPixelRatio, vr = scope.verticalPixelRatio;
            const ts = self.chart.timeScale();
            // session backgrounds (Asia / London / New York), full height, behind everything
            const half = barPx(ts, scope.bitmapSize.width / hr) / 2, Hh = scope.bitmapSize.height;
            for (const b of self.sess) {
              const x0 = ts.timeToCoordinate(b.t0), x1 = ts.timeToCoordinate(b.t1);
              if (x0 === null || x1 === null) continue;
              ctx.fillStyle = b.fill;
              ctx.fillRect(Math.round((x0 - half) * hr), 0, Math.max(1, Math.round((x1 - x0 + 2 * half) * hr)), Hh);
            }
            for (const z of self.zones) {
              let x0 = ts.timeToCoordinate(z.t0), x1 = z.t1 ? ts.timeToCoordinate(z.t1) : scope.bitmapSize.width / hr;
              if (x0 === null) x0 = 0;
              if (x1 === null) x1 = scope.bitmapSize.width / hr;
              const y0 = self.series.priceToCoordinate(z.hi), y1 = self.series.priceToCoordinate(z.lo);
              if (y0 === null || y1 === null) continue;
              ctx.fillStyle = z.fill; ctx.strokeStyle = z.stroke; ctx.lineWidth = 1 * hr;
              const X = Math.round(x0 * hr), Y = Math.round(Math.min(y0, y1) * vr), W = Math.max(1, Math.round((x1 - x0) * hr)), H = Math.max(1, Math.round(Math.abs(y1 - y0) * vr));
              ctx.fillRect(X, Y, W, H); ctx.strokeRect(X, Y, W, H);
              if (z.label) { ctx.fillStyle = z.stroke; ctx.font = `${10 * vr}px Inter, sans-serif`; ctx.fillText(z.label, X + 4 * hr, Y + 11 * vr); }
            }
          });
        },
      }),
    }];
  }
}
// Axis tick labels follow the Time selector (the library's default labels are UTC, which put the
// axis five hours away from the legend and the decision card for a UTC+5 viewer).
function tickFmt(t, type) {
  if (!isNum(t)) return "";
  const opt = type === 0 ? { year: "numeric" } : type === 1 ? { month: "short" } : type === 2 ? { day: "numeric", month: "short" }
    : { hour: "2-digit", minute: "2-digit", hour12: false, ...(type === 4 ? { second: "2-digit" } : {}) };
  const sh = tzShift(opt);
  try { return new Intl.DateTimeFormat(LOCALE, opt).format(new Date((t + sh) * 1000)); } catch (e) { return ""; }
}
function chartOpts() {
  const tf = (t) => { try { return isNum(t) ? tfmt(t, true) : ""; } catch (e) { return ""; } };
  return {
    layout: { background: { type: "solid", color: css("--tv-bg") || css("--card") }, textColor: css("--muted"), fontFamily: "Inter, system-ui, sans-serif", fontSize: PHONE ? 13 : 11, attributionLogo: true },
    grid: { vertLines: { color: css("--tv-grid") || css("--grid") }, horzLines: { color: css("--tv-grid") || css("--grid") } },
    rightPriceScale: { borderColor: css("--line") },
    watermark: { visible: true, text: `XAUUSD · ${S.tf}`, color: css("--text") + "0d", fontSize: 44, fontFamily: "Inter, system-ui, sans-serif", fontStyle: "800" },
    timeScale: { borderColor: css("--line"), timeVisible: true, secondsVisible: false, rightOffset: 14, tickMarkFormatter: tickFmt },
    crosshair: { mode: 0, vertLine: { color: css("--dim"), style: 3, labelBackgroundColor: css("--card-2") }, horzLine: { color: css("--dim"), style: 3, labelBackgroundColor: css("--card-2") } },
    localization: { timeFormatter: tf, locale: LOCALE },
    // a finger: an up / down swipe on the chart scrolls the page, a sideways one moves the chart, a pinch zooms the chart
    // (operator 2026-12-14: scrolling up and down was difficult); a mouse keeps every chart gesture
    handleScroll: TOUCH ? { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false } : true, handleScale: true,
  };
}
function rebuildCharts() {
  if (C) { C.main.remove(); C.sub.remove(); C = null; }
  if (S.data) renderChart();
}
function buildCharts() {
  const LC = window.LightweightCharts;
  // autoSize: both panes follow their box (CSS sizes it to the viewport), width and height.
  const main = LC.createChart($("#chart"), { ...chartOpts(), autoSize: true, rightPriceScale: { ...chartOpts().rightPriceScale, scaleMargins: { top: 0.12, bottom: 0.08 } } });
  const sub = LC.createChart($("#subchart"), { ...chartOpts(), autoSize: true, watermark: { visible: false }, timeScale: { ...chartOpts().timeScale, visible: false } });
  // Overlays never drive the price scale: a weekly level or a cone far from price used to squeeze
  // the candles into ~40% of the pane. The scale follows the candles (and the plan, below).
  // every line is named: its title shows on the price-axis label (levels already carry named price lines)
  // the price axis is kept for the current price and CDH / CDL / PDH / PDL / POC; lines are named at their end in the chart
  const line = (color, w = 1, style = 0, title = "") => main.addLineSeries({ color, lineWidth: w, lineStyle: style, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false, autoscaleInfoProvider: () => null });
  const candles = main.addCandlestickSeries({ upColor: css("--candle-up"), downColor: css("--candle-dn"), wickUpColor: css("--candle-up"), wickDownColor: css("--candle-dn"), borderVisible: false,
    autoscaleInfoProvider: (orig) => planScale(orig()) });
  const zones = new ZonesPrimitive();
  candles.attachPrimitive(zones);
  const labels = new LabelsPrimitive();
  candles.attachPrimitive(labels);
  const L = {
    // overlay hues (blue / gold / magenta) pass colour-blind separation in both themes; EMA20 and the bands are neutral
    ema20: line(css("--ov-ema20"), 1, 0, "EMA 20"), ema100: line(css("--ov-ema100"), 1, 0, "EMA 100"), ema200: line(css("--ov-ema200"), 2, 0, "EMA 200"),
    vwap: line(css("--ov-vwap"), 2, 0, "VWAP D"), wvwap: line(css("--ov-vwap") + "99", 1, 2, "VWAP W"), mvwap: line(css("--ov-vwap") + "66", 1, 2, "VWAP M"),
    bb_up: line(css("--ov-band") + "aa", 1, 0, "BB upper"), bb_lo: line(css("--ov-band") + "aa", 1, 0, "BB lower"), bb_mid: line(css("--ov-band") + "66", 1, 2, "BB basis"),
    // levels are neutral (their price-line labels name them); line style separates day / week / value area
    pdh: line(css("--muted") + "aa", 1, 1), pdl: line(css("--muted") + "aa", 1, 1), pwh: line(css("--dim") + "aa", 1, 2), pwl: line(css("--dim") + "aa", 1, 2),
    vpoc: line(css("--text") + "88", 1, 3, "POC"), vah: line(css("--muted") + "77", 1, 3, "VAH"), val: line(css("--muted") + "77", 1, 3, "VAL"),
    cone_u: line(css("--dim"), 1, 2, "Cone upper"), cone_l: line(css("--dim"), 1, 2, "Cone lower"),
  };
  const subS = {
    bull: sub.addLineSeries({ color: css("--bull"), lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "Long score" }),
    bear: sub.addLineSeries({ color: css("--bear"), lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "Short score" }),
    range: sub.addLineSeries({ color: css("--neutral"), lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "Range" }),
    tq: sub.addHistogramSeries({ color: css("--accent") + "55", priceScaleId: "tq", priceLineVisible: false, lastValueVisible: false }),
  };
  sub.priceScale("tq").applyOptions({ scaleMargins: { top: 0.6, bottom: 0 }, visible: false });
  let syncing = false;
  main.timeScale().subscribeVisibleLogicalRangeChange((r) => { if (!r || syncing) return; syncing = true; sub.timeScale().setVisibleLogicalRange(r); syncing = false; });
  sub.timeScale().subscribeVisibleLogicalRangeChange((r) => { if (!r || syncing) return; syncing = true; main.timeScale().setVisibleLogicalRange(r); syncing = false; });
  main.subscribeCrosshairMove((prm) => { legend(prm); fpHover(prm && prm.time); });
  C = { main, sub, candles, zones, labels, L, subS, priceLines: [], fitted: false };
}
function series(t, arr, breaks) {
  // `breaks`: bar indices where an anchored series restarts (VWAP resets) -> draw a gap, not a cliff
  const out = [], br = new Set(breaks || []);
  for (let i = 0; i < t.length; i++) {
    if (br.has(i)) out.push({ time: t[i] });
    else if (isNum(arr[i])) out.push({ time: t[i], value: arr[i] });
  }
  return out;
}
// The chart bars that hold the W7 sweeps (alerts.sweeps.events): [{time, dir, text, tag}], one per chart bar and side,
// skipping a bar and side the engine already marks as a SWEEP. `times` are the chart's bar opens, ascending.
function sweepMarks(SW, times, tfSec, markers) {
  const evs = SW && Array.isArray(SW.events) ? SW.events : [];
  if (!evs.length || !times.length || !(tfSec > 0)) return [];
  const own = new Set((markers || []).filter((m) => m.type === "SWEEP").map((m) => `${m.t}:${m.dir}`)), seen = new Set(), out = [];
  for (const e of [...evs].sort((a, b) => a.t - b.t)) {
    if (!isNum(e.t) || (e.dir !== 1 && e.dir !== -1)) continue;
    let lo = 0, hi = times.length - 1, k = -1;
    while (lo <= hi) { const mid = (lo + hi) >> 1; if (times[mid] <= e.t) { k = mid; lo = mid + 1; } else hi = mid - 1; }
    if (k < 0 || e.t >= times[k] + tfSec) continue;                    // before the chart's first bar, or in a gap
    const time = times[k], key = `${time}:${e.dir}`;
    if (own.has(key) || seen.has(key)) continue;
    seen.add(key);
    const lvl = `${SWEEP_TF[e.ref_tf] || e.ref_tf || ""} ${SWEEP_NAMES[e.ref_kind] || e.ref_kind || ""}`.trim();
    const more = Array.isArray(e.levels) && e.levels.length > 1 ? ` (+${e.levels.length - 1} more)` : "";
    out.push({ time, dir: e.dir, text: `${e.dir > 0 ? "Sweep SSL" : "Sweep BSL"} · ${lvl}`,
      tag: `sweep ${e.dir > 0 ? "▲" : "▼"} ${lvl} ${px(e.ref)}${more} · wick ${px(e.wick)} · close ${px(e.close)} (${e.dir > 0 ? "BUY" : "SELL"} side)` });
  }
  return out;
}
// h4-level-start (tests/test_site_h4_levels.py runs this block in Node)
// The last COMPLETED 4-hour candle's high and low (operator 2026-12-17: "highlight the 4 hours market level, 4 hour high
// and 4 hour low, with the bold dotted yellow line"), from the chart's own closed bars on the site's 4h grid: New York
// wall-clock 17:00 / 21:00 / 01:00 / 05:00 / 09:00 / 13:00 through every DST change, as
// quantum.data.sources.resample_ny_session builds the 4h candles (the same candle as the alerts' "last 4h high / low",
// quantum/notify.py setup_levels). Display only: no signal, score or probability.
const NY_PARTS = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23", year: "numeric",
  month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
// the 4h candle (a bucket number) that holds the instant `sec`: New York wall-clock time + 7 h, floored to 4 h
function ny4hBucket(sec) {
  const p = {}; for (const x of NY_PARTS.formatToParts(new Date(sec * 1000))) p[x.type] = x.value;
  return Math.floor((Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute) / 1000 + 7 * 3600) / 14400);
}
// t: the closed bars' open times (s, ascending); h / l: their highs and lows; tfSec: the bar length. The 4h candle the
// next bar opens in is the first one not complete; the newest candle before it is returned: its high and low, its first
// bar (t0) and the first bars where its high and low were made. null when no complete candle lies wholly inside the bars.
function last4h(t, h, l, tfSec) {
  const n = t.length; if (!n) return null;
  const open = ny4hBucket(t[n - 1] + tfSec);
  let b = null, hi = null, lo = null, th = null, tl = null, t0 = null, k = n - 1;
  for (; k >= 0; k--) {
    const bk = ny4hBucket(t[k]);
    if (bk >= open) continue;
    if (b === null) b = bk; else if (bk !== b) break;
    t0 = t[k];
    if (Number.isFinite(h[k]) && (hi === null || h[k] >= hi)) { hi = h[k]; th = t[k]; }
    if (Number.isFinite(l[k]) && (lo === null || l[k] <= lo)) { lo = l[k]; tl = t[k]; }
  }
  return k >= 0 && hi !== null && lo !== null ? { h: hi, l: lo, t0, th, tl } : null;
}
// h4-level-end
function renderChart() {
  const D = S.data; if (!D) return;
  if (!C) buildCharts();
  const ch = D.chart, t = ch.t, T = S.toggles;
  const bars = t.map((x, i) => ({ time: x, open: ch.o[i], high: ch.h[i], low: ch.l[i], close: ch.c[i] })).filter((b) => isNum(b.open));
  if (D.meta.forming && D.meta.forming.t > t[t.length - 1]) {
    const fb = D.meta.forming, pb = { time: fb.t, open: fb.o, high: fb.h, low: fb.l, close: fb.c }; bars.push({ ...pb, ...provColors(pb) });
  }
  C.candles.setData(bars);
  C.main.applyOptions({ watermark: { text: `XAUUSD · ${S.tf}` } });
  replayBars();                                   // the relay's minute bars after the engine's last closed bar
  if (bars.length) applyLiveBar(bars[bars.length - 1].time);
  const set = (k, on) => C.L[k].setData(on ? series(t, ch[k], ch.anchor && ch.anchor[k]) : []);
  ["ema20", "ema100", "ema200"].forEach((k) => set(k, T.ema));
  ["vwap", "wvwap", "mvwap"].forEach((k) => set(k, T.vwap));
  ["bb_up", "bb_lo", "bb_mid"].forEach((k) => set(k, T.bb));
  ["pdh", "pdl", "pwh", "pwl", "vpoc", "vah", "val"].forEach((k) => set(k, false));   // drawn as current segments (labels layer)
  // volatility cone into the future
  const cone = D.cone, lastT = t[t.length - 1], lastC = ch.c[ch.c.length - 1];
  if (T.cone && cone && cone.upper && cone.upper.length) {
    const up = [{ time: lastT, value: lastC }], lo = [{ time: lastT, value: lastC }];
    cone.upper.forEach((v, k) => { up.push({ time: lastT + (k + 1) * D.meta.tf_sec, value: v }); lo.push({ time: lastT + (k + 1) * D.meta.tf_sec, value: cone.lower[k] }); });
    C.L.cone_u.setData(up); C.L.cone_l.setData(lo);
  } else { C.L.cone_u.setData([]); C.L.cone_l.setData([]); }
  // zones
  const z = [];
  if (T.zones) for (const zz of D.zones) {
    const col = zz.type === "OB" ? css("--ob") : css("--fvg");
    z.push({ t0: zz.t0, t1: zz.t1, hi: zz.hi, lo: zz.lo, fill: col + (zz.t1 ? "14" : "26"), stroke: col + (zz.t1 ? "55" : "aa"),
      label: `${zz.type}${zz.dir > 0 ? "▲" : "▼"}${zz.failed ? " (failed disp.)" : ""}` });
  }
  // session backgrounds: runs of bars in the same session group (the engine's per-bar session label)
  const SG = (s) => (!s || s === "OFF" ? null : s === "ASIAN" ? "#26a69a12" : /^LON/.test(s) ? "#ffb3000f" : /^NY/.test(s) ? "#5b8cff12" : null);
  const sess = [];
  if (T.sess && Array.isArray(ch.session)) for (let k = 0; k < t.length; k++) {
    const g = SG(ch.session[k]), last = sess[sess.length - 1];
    if (!g) continue;
    if (last && last.fill === g && last.k1 === k - 1) { last.t1 = t[k]; last.k1 = k; } else sess.push({ t0: t[k], t1: t[k], k1: k, fill: g });
  }
  C.zones.set(z, sess);
  // markers. Vetoes and sweeps are frequent (dozens a day on 15m), so they are drawn as dots without
  // text, which piled up into unreadable "veto EV" stacks; the hovered bar's labels go in the legend.
  const mk = [], tags = new Map(), ev = [];
  const tag = (t, s) => tags.set(t, (tags.get(t) || []).concat(s));
  // a signal on a bar where the treatment arm already holds a trade adds no position: a dot, not a second BUY / SELL
  const BT = D.backtest && D.backtest.treatment, spans = BT ? [...(BT.trades || []), ...(BT.open || [])].map((x) => [Date.parse(x.entry_time) / 1000, Date.parse(x.exit_time) / 1000]) : [];
  const inTrade = (tt) => spans.some(([a, b]) => tt > a && tt <= b);
  for (const m of D.markers) {
    if (m.type === "SIGNAL" && T.signals && inTrade(m.t)) { mk.push({ time: m.t, position: m.dir > 0 ? "belowBar" : "aboveBar", color: m.dir > 0 ? css("--bull") : css("--bear"), shape: "circle", size: 0.5 });
      tag(m.t, `signal ${m.dir > 0 ? "▲" : "▼"} while a trade is open (no new position)`); }
    else if (m.type === "SIGNAL" && T.signals) { mk.push({ time: m.t, position: m.dir > 0 ? "belowBar" : "aboveBar", color: m.dir > 0 ? css("--bull") : css("--bear"), shape: m.dir > 0 ? "arrowUp" : "arrowDown" });
      ev.push({ t: m.t, dir: m.dir, text: `${m.dir > 0 ? "BUY" : "SELL"} · TQ ${m.tq}`, color: m.dir > 0 ? css("--candle-up") : css("--candle-dn"), solid: true }); }
    else if (m.type === "VETO" && T.signals) { mk.push({ time: m.t, position: m.dir > 0 ? "belowBar" : "aboveBar", color: css("--warn"), shape: "circle", size: 0.5 }); tag(m.t, `veto ${m.dir > 0 ? "▲" : "▼"} ${m.why}`); }
    else if (m.type === "TRACK_EXIT" && T.signals) mk.push({ time: m.t, position: "inBar", color: (m.r || 0) >= 0 ? css("--bull") : css("--bear"), shape: "square", text: `${fs(m.r, 1)}R` });
    else if ((m.type === "BOS" || m.type === "CHoCH" || m.type === "MSS") && T.structure) tag(m.t, `${m.type} ${m.dir > 0 ? "▲" : "▼"} (${STRUCT[m.type] || ""})`);
    else if (m.type === "SWEEP" && T.sweeps) { mk.push({ time: m.t, position: m.dir > 0 ? "belowBar" : "aboveBar", color: "#e040fb", shape: "circle", size: 0.4 }); tag(m.t, `sweep ${m.dir > 0 ? "▲" : "▼"}`);
      ev.push({ t: m.t, dir: m.dir, text: m.dir > 0 ? "Sweep SSL" : "Sweep BSL", color: "#d55181" }); }
  }
  // W7 A3 sweeps (index.json -> alerts.sweeps, quantum/sweeps.py): a 15m bar that traded beyond ANY live M15 / M30 / H1 /
  // H4 level (today's sessions, swings, equal and range levels too) and closed back inside; the ones the phone gets. The
  // engine's SWEEP above counts only the previous day / week / month pools, so the 12:30 UTC sweep of 2026-12-01 (its wick
  // over an M30 swing high) had no mark on the chart (operator 2026-12-01). Display only: each is drawn on the chart bar that
  // holds its 15m bar, and an engine SWEEP on the same bar and side is not drawn twice.
  for (const x of sweepMarks(T.sweeps && S.index && S.index.alerts && S.index.alerts.sweeps, bars.map((b) => b.time), D.meta.tf_sec, D.markers)) {
    mk.push({ time: x.time, position: x.dir > 0 ? "belowBar" : "aboveBar", color: "#e040fb", shape: "circle", size: 0.4 });
    tag(x.time, x.tag); ev.push({ t: x.time, dir: x.dir, text: x.text, color: "#d55181" });
  }
  // TradingView's structure labels (Visuals v95): solid #00D084 / #FF4D4D at 80 %, bullish above the bar, the last 25
  if (T.structure) for (const x of structLabels(D)) ev.push({ t: x.t, dir: x.dir, text: x.text, color: x.dir > 0 ? "#00D084cc" : "#FF4D4Dcc", above: x.dir > 0, tv: true });
  mk.sort((a, b) => a.time - b.time);
  if (T.h2 && D.h2 && Array.isArray(D.h2.signals)) {                     // arm H2 (toggle on by default)
    const t0 = D.chart.t[0];
    D.h2.signals.filter((g) => g.t >= t0).forEach((g) => { mk.push({ time: g.t, position: g.dir === "LONG" ? "belowBar" : "aboveBar", color: "#b084ff",
      shape: g.dir === "LONG" ? "arrowUp" : "arrowDown" }); ev.push({ t: g.t, dir: g.dir === "LONG" ? 1 : -1, text: `H2 ${g.dir === "LONG" ? "BUY" : "SELL"}`, color: "#9b6dff", solid: true }); });
    mk.sort((a, b) => a.time - b.time);
  }
  if (T.h3 && D.h3 && Array.isArray(D.h3.signals)) {                     // arm H3 (Amendment 7)
    const t0 = D.chart.t[0];
    D.h3.signals.filter((g) => g.t >= t0).forEach((g) => { mk.push({ time: g.t, position: g.dir === "LONG" ? "belowBar" : "aboveBar", color: "#26c6da",
      shape: g.dir === "LONG" ? "arrowUp" : "arrowDown" }); ev.push({ t: g.t, dir: g.dir === "LONG" ? 1 : -1, text: `H3 ${g.dir === "LONG" ? "BUY" : "SELL"}`, color: "#0f9fb3", solid: true }); });
    mk.sort((a, b) => a.time - b.time);
  }
  C.candles.setMarkers(mk);
  C.tags = tags;
  // ---- levels: drawn from where they formed to the current candle, named at that end ----
  C.priceLines.forEach((p) => C.candles.removePriceLine(p)); C.priceLines = [];
  const d = D.dashboard, n = t.length, curT = bars.length ? bars[bars.length - 1].time : t[n - 1];   // the current candle
  const since = (arr, v) => { if (!arr || !isNum(v)) return t[Math.max(0, n - 24)]; let k = n - 1; while (k > 0 && isNum(arr[k - 1]) && Math.abs(arr[k - 1] - v) < 0.005) k--; return t[k]; };
  const dayStart = since(ch.pdh, ch.pdh[n - 1]);
  const segs = [], seen = [];
  const seg = (price, t0, label, color, dash = 0, w = 1, solid = false, alt = null) => {
    if (!isNum(price) || seen.some((x) => Math.abs(x - price) < 0.005)) return;
    seen.push(price); segs.push({ price, t0, name: label, color, dash, w, solid, alt });
  };
  if (T.plan && (d.decision === "BUY" || d.decision === "SELL")) {   // a real signal only: no hypothetical lines
    const p = d.plan, p0 = t[Math.max(0, n - 10)];
    seg(p.sl, p0, `SL · ${p.sl_basis}`, css("--bear"), 0, 1.5, true);
    seg(p.tp1, p0, `TP1 · ${p.tp_basis[0]}`, css("--bull"), 0, 1.5, true); seg(p.tp2, p0, `TP2 · ${p.tp_basis[1]}`, css("--bull"), 2); seg(p.tp3, p0, `TP3 · ${p.tp_basis[2]}`, css("--bull"), 2);
  }
  if (T.plan && !(d.decision === "BUY" || d.decision === "SELL")) {   // playbook triggers (conditional)
    const fb = D.meta.forming, pb = playbook(D, fb && isNum(fb.c) ? fb.c : d.close), p0 = t[Math.max(0, n - 6)];
    if (pb && pb.sell) seg(pb.sell.trigger, p0, `▼ SELL · ${pb.sell.tname}`, css("--bear"), 2, 1.5, false, `▼ SELL ${px(pb.sell.trigger)}`);
    if (pb && pb.buy) seg(pb.buy.trigger, p0, `▲ BUY · ${pb.buy.tname}`, css("--bull"), 2, 1.5, false, `▲ BUY ${px(pb.buy.trigger)}`);
  }
  const lq = d.liquidity || {}, P = lq.pools || {};
  if (T.levels) {
    const cdIdx = (v, hi) => { for (let k = n - 1; k >= 0 && t[k] >= dayStart; k--) if (isNum(v) && Math.abs((hi ? ch.h[k] : ch.l[k]) - v) < 0.02) return t[k]; return dayStart; };
    seg(lq.cdh, cdIdx(lq.cdh, true), "CDH", "#4dd0e1", 2); seg(lq.cdl, cdIdx(lq.cdl, false), "CDL", "#4dd0e1", 2);
    seg(P.PDH, since(ch.pdh, P.PDH), "PDH", "#f0b04a", 2); seg(P.PDL, since(ch.pdl, P.PDL), "PDL", "#f0b04a", 2);
    seg(P.PWH, since(ch.pwh, P.PWH), "PWH", "#b98cff", 2); seg(P.PWL, since(ch.pwl, P.PWL), "PWL", "#b98cff", 2);
    const mon = (x) => new Date((x + 7 * 3600) * 1000).toLocaleDateString("en-CA", { timeZone: "America/New_York" }).slice(0, 7);
    let mk0 = n - 1; while (mk0 > 0 && mon(t[mk0 - 1]) === mon(t[n - 1])) mk0--;
    seg(P.PMH, t[mk0], "PMH", "#9aa5b1", 1); seg(P.PML, t[mk0], "PML", "#9aa5b1", 1);
    seg(P.EQH, dayStart, "EQH", css("--bear"), 1); seg(P.EQL, dayStart, "EQL", css("--bull"), 1);
  }
  const fl = d.flow || {};
  if (T.vp) {
    const v0 = t[Math.max(0, n - 100)];                               // the 100-bar profile window
    seg(fl.vpoc, v0, "POC", css("--text"), 1, 1.5); seg(fl.vah, v0, "VAH", css("--muted"), 1); seg(fl.val, v0, "VAL", css("--muted"), 1);
  }
  if (T.sr && D.sr) {
    // numbered by where they sit now, as on the TradingView chart: R1 / R2 the nearest above price, S1 / S2 the nearest
    // below (the scanner's res / sup lists are by origin, so a broken swing high below price counts as support here);
    // the touch count is the scanner's. The Liquidity tab lists every level.
    const s0 = t[Math.max(0, n - 40)], ref = isNum(ch.c[n - 1]) ? ch.c[n - 1] : d.close;
    const lv = [...D.sr.res, ...D.sr.sup].filter((r) => isNum(r.price));
    const up = lv.filter((r) => r.price > ref).sort((a, b) => a.price - b.price).slice(0, 2);
    const dn = lv.filter((r) => r.price < ref).sort((a, b) => b.price - a.price).slice(0, 2);
    up.forEach((r, k) => seg(r.price, s0, `R${k + 1} ×${r.touches}`, css("--bear") + (r.touches >= 3 ? "" : "aa"), 1, 1, false, `R${k + 1} ${px(r.price)} ×${r.touches}`));
    dn.forEach((r, k) => seg(r.price, s0, `S${k + 1} ×${r.touches}`, css("--bull") + (r.touches >= 3 ? "" : "aa"), 1, 1, false, `S${k + 1} ${px(r.price)} ×${r.touches}`));
  }
  // the last complete 4h candle's high and low in bold yellow dots, from that candle's first bar to the current candle
  // (the pair frames the 4h candle): drawn last, so on top; kept as their own lines when another level sits at the
  // same price (both names stay readable); live ticks never move them (only CDH / CDL follow the forming bar)
  const q4 = T.h4lv ? last4h(t, ch.h, ch.l, D.meta.tf_sec) : null;
  if (q4) for (const [price, name] of [[q4.h, "4H H"], [q4.l, "4H L"]])
    segs.push({ price, t0: q4.t0, name, color: css("--lvl-4h"), dash: 3, w: 4, solid: false, alt: null, h4: true });
  // overlay lines named at their last point
  const ends = [];
  const NAME = { ema20: ["EMA 20", "--ov-ema20"], ema100: ["EMA 100", "--ov-ema100"], ema200: ["EMA 200", "--ov-ema200"], vwap: ["VWAP D", "--ov-vwap"],
    wvwap: ["VWAP W", "--ov-vwap"], mvwap: ["VWAP M", "--ov-vwap"], bb_up: ["BB +2σ", "--ov-band"], bb_lo: ["BB −2σ", "--ov-band"] };
  for (const [tg, keys] of [["ema", ["ema20", "ema100", "ema200"]], ["vwap", ["vwap", "wvwap", "mvwap"]], ["bb", ["bb_up", "bb_lo"]]]) {
    if (T[tg]) for (const k of keys) if (isNum(ch[k][n - 1])) ends.push({ key: k, price: ch[k][n - 1], label: NAME[k][0], color: css(NAME[k][1]) });
  }
  const hl = new Map(); for (let k = 0; k < n; k++) hl.set(t[k], [ch.h[k], ch.l[k]]);
  const lb = bars[bars.length - 1]; if (lb && !hl.has(lb.time)) hl.set(lb.time, [lb.high, lb.low]);   // the forming bar
  ev.sort((a, b) => a.t - b.t);
  // a run of sweeps on one side (each within 6 bars of the next) gets one label, on its NEWEST sweep: the one an entry
  // would follow (operator 2026-12-01; it was the first, so the live sweep had only a dot). The rest keep their dots.
  const tfS = D.meta.tf_sec, nextSw = {}, drop = new Set();
  for (let j = ev.length - 1; j >= 0; j--) {
    const e = ev[j]; if (!/^Sweep/.test(e.text)) continue;
    if (nextSw[e.dir] && nextSw[e.dir] - e.t <= 6 * tfS) drop.add(e);
    nextSw[e.dir] = e.t;
  }
  const evs = ev.filter((e) => !drop.has(e));
  // the price axis: current price (the candle series) and only CDH / CDL / PDH / PDL / POC / 4H H / 4H L
  // a level whose line is drawn shows its name on the line and its value here; an undrawn one keeps its name here
  const axP = [];
  const ax = (price, color, title) => {
    if (!isNum(price)) return;
    const sg = segs.find((s) => !s.h4 && Math.abs(s.price - price) < 0.005); if (sg) sg.onAxis = true;
    axP.push(price);
    C.priceLines.push(C.candles.createPriceLine({ price, color, lineVisible: false, axisLabelVisible: true, title: sg ? "" : title }));
  };
  ax(lq.cdh, "#4dd0e1", "CDH"); ax(lq.cdl, "#4dd0e1", "CDL"); ax(P.PDH, "#f0b04a", "PDH"); ax(P.PDL, "#f0b04a", "PDL"); ax(fl.vpoc, css("--muted"), "POC");
  for (const s of segs) {                              // the 4h lines' values in yellow, unless that price already has a label
    if (!s.h4 || axP.some((p) => Math.abs(p - s.price) < 0.005)) continue;
    s.onAxis = true; axP.push(s.price);
    C.priceLines.push(C.candles.createPriceLine({ price: s.price, color: s.color, lineVisible: false, axisLabelVisible: true, title: "" }));
  }
  // per-bar signed volume (the engine's own sign rule, features.vol_delta50: +v when close > open, -v when below)
  const deltas = [];
  if (T.delta && Array.isArray(ch.v)) for (let k = 0; k < n; k++) {
    const v = ch.v[k]; if (!(v > 0) || !isNum(ch.c[k]) || !isNum(ch.o[k]) || ch.c[k] === ch.o[k]) continue;
    deltas.push({ t: t[k], low: ch.l[k], v: ch.c[k] > ch.o[k] ? v : -v });
  }
  // TradingView's ✕ (the Visuals' pivot sweeps) on the closed bars, with the swept pivot in the hover legend
  const xs = T.sweeps ? pivotSweeps(ch.h, ch.l, ch.c).map((g) => ({ t: t[g.i], px: g.px, dir: g.dir, lvl: g.lvl })) : [];
  for (const g of xs) tag(g.t, `✕ pivot sweep ${g.dir < 0 ? "HIGH" : "LOW"} ${px(g.lvl)}`);
  C.labels.set({ segs, ends, events: evs, hl, lastT: curT, bg: css("--tv-bg") || css("--card"), deltas, up: css("--bull"), dn: css("--bear"), xs });
  // sub pane
  C.subS.bull.setData(series(t, ch.bull)); C.subS.bear.setData(series(t, ch.bear)); C.subS.range.setData(series(t, ch.range));
  C.subS.tq.setData(series(t, ch.tq));
  C.nBars = bars.length;
  if (!C.fitted || C.fittedTf !== S.tf) { fitView(); C.fitted = true; C.fittedTf = S.tf; }
  legend(null);
  placeDash();
}
// Keep the plan's SL and TP1 on screen when they are near price; a level further than a quarter of
// the candles' own range away is left off so it cannot squeeze the candles again (its axis label
// and the decision card still give the price).
function planScale(info) {
  const D = S.data;
  if (!info || !D || !S.toggles.plan) return info;
  const r = info.priceRange, span = r.maxValue - r.minValue, p = D.dashboard && D.dashboard.plan;
  if (!p || !(span > 0)) return info;
  let lo = r.minValue, hi = r.maxValue;
  for (const v of [p.sl, p.tp1]) if (isNum(v) && v > r.minValue - span / 4 && v < r.maxValue + span / 4) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  return { ...info, priceRange: { minValue: lo, maxValue: hi } };
}
// Fit to screen (operator setting): the last 4 hours of market (16 candles on 15m, 48 on 5m; at least 16
// candles on 1h / 4h), with a fixed ~150 px on the right for the line tags; price auto-scale back on.
// Scroll or pinch to see more history; "Fit" returns here.
function fitView() {
  if (!C || !C.nBars) return;
  const D = S.data, n = C.nBars, w = C.main.timeScale().width() || $("#chart").clientWidth;
  // from the first bar of the current trading day (the engine's day: New York 17:00 rollover, as CDH / CDL), 16 bars at least
  const t = D && D.chart && D.chart.t, day = (x) => new Date((x + 7 * 3600) * 1000).toLocaleDateString("en-CA", { timeZone: "America/New_York" });
  let today = 1;                                   // bars of the current trading day (+ a forming bar the chart may add)
  if (t && t.length) { const m = t.length, d0 = day(t[m - 1]); let k = m - 1; while (k > 0 && day(t[k - 1]) === d0) k--; today = m - k + Math.max(0, n - m); }
  const show = Math.max(today, 16);
  const tagPx = Math.min(160, Math.max(w * 0.35, 146)), spacing = Math.max((w - tagPx) / show, 2);
  const pad = tagPx / spacing;
  C.main.priceScale("right").applyOptions({ autoScale: true });
  C.main.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - show) - 0.5, to: n - 1 + pad });
}
// The chart key: every visible line by name, with its colour and line style (no values: it only identifies the lines).
const KEY = [["ema", [["ema20", "EMA 20", "--ov-ema20", "solid"], ["ema100", "EMA 100", "--ov-ema100", "solid"], ["ema200", "EMA 200", "--ov-ema200", "thick"]]],
  ["vwap", [["vwap", "VWAP D", "--ov-vwap", "thick"], ["wvwap", "VWAP W", "--ov-vwap", "dash"], ["mvwap", "VWAP M", "--ov-vwap", "dash"]]],
  ["bb", [["bb_up", "BB +2σ", "--ov-band", "solid"], ["bb_mid", "BB basis", "--ov-band", "dash"], ["bb_lo", "BB −2σ", "--ov-band", "solid"]]],
  ["levels", [["pdh", "PDH", "--muted", "dot"], ["pdl", "PDL", "--muted", "dot"], ["pwh", "PWH", "--dim", "dash"], ["pwl", "PWL", "--dim", "dash"]]],
  ["vp", [["vpoc", "POC", "--text", "dot"], ["vah", "VAH", "--muted", "dot"], ["val", "VAL", "--muted", "dot"]]]];
function legend(prm) {
  const D = S.data; if (!D) return;
  const ch = D.chart;
  let i = ch.t.length - 1;
  if (prm && prm.time) { const k = ch.t.indexOf(prm.time); if (k >= 0) i = k; }
  const col = ch.c[i] >= ch.o[i] ? "bull" : "bear";
  const chg = i > 0 && isNum(ch.c[i]) && isNum(ch.c[i - 1]) ? ch.c[i] - ch.c[i - 1] : null;
  const tags = C && C.tags && C.tags.get(ch.t[i]);
  const ohlc = [["O", ch.o[i]], ["H", ch.h[i]], ["L", ch.l[i]], ["C", ch.c[i]]].map(([k, v]) => `<span class="q"><i>${k}</i><b class="${col}">${f(v)}</b></span>`).join("");
  const score = (k, v, cls) => `<span class="sc"><i>${k}</i><b class="${cls}">${f(v, 0)}</b></span>`;
  $("#legend").innerHTML =
    `<div class="lrow head"><span class="sym">XAUUSD</span><span class="tfb">${esc(D.meta.tf)}</span><span class="tm">${tfmt(ch.t[i])}</span>${ohlc}` +
    (isNum(chg) ? `<span class="chg ${chg >= 0 ? "up" : "dn"}">${chg >= 0 ? "▲ +" : "▼ "}${chg.toFixed(2)} (${(chg / ch.c[i - 1] * 100).toFixed(2)}%)</span>` : "") +
    `<span class="sep"></span>${score("Long", ch.bull[i], "bull")}${score("Range", ch.range[i], "")}${score("Short", ch.bear[i], "bear")}${score("TQ", ch.tq[i], "")}` +
    (ch.session[i] ? `<span class="tag">${esc(ch.session[i])}</span>` : "") + (tags ? `<span class="tag warn">${esc(tags.join(" · "))}</span>` : "") + `</div>`;
}

/* ---------- tabs ---------- */
function renderOverview() {
  const D = S.data, d = D.dashboard, M = D.meta;
  const reg = d.regime, se = d.session, mtf = d.mtf, mac = d.macro, au = d.auction, fl = d.flow, li = d.liquidity;
  const html = [
    card("Bias composite", kv([["Bull / Range / Bear", `<span class="bull">${f(d.bull_score, 0)}</span> / ${f(d.range_score, 0)} / <span class="bear">${f(d.bear_score, 0)}</span>`],
      ["Pre-history score", `${f(d.bull_pre, 0)} bull`], ["Bias label", esc(d.bias_label)], ["Regime call", `${esc(d.bias_call)} (L${f(d.bull_bias, 0)} S${f(d.bear_bias, 0)} R${f(d.range_bias, 0)})`],
      ["Signal agreement", `▲${d.signals.bull} / ▼${d.signals.bear}${d.signals.conflict ? ' <span class="warn">CONFLICT</span>' : ""}`],
      ["Forecast adj.", fs(d.f_adj, 2)]])),
    card("Regime", kv([["Regime", `${esc(reg.label)} ${esc(reg.vol_tag)}`], ["Composite", `${reg.composite}/100 (${reg.strong ? "strong" : reg.moderate ? "moderate" : "weak"})`],
      ["Trend strength", d.evidence ? `ADX ${f(d.adx, 1)} · DI+ ${f(d.evidence.di_plus, 1)} / DI− ${f(d.evidence.di_minus, 1)}` : `ADX ${f(d.adx, 1)}`],
      ["ATR percentile", pct(reg.atr_pct)], ["SL multiple", f(reg.sl_mult, 2) + " × ATR"], ["Confidence cap", reg.conf_cap],
      ["Persistence", `T${reg.transitions.T} R${reg.transitions.R} D${reg.transitions.D}`]])),
    card("Session", kv([["Session", `${esc(se.label)} · quality ${se.quality}/100`], ["Spread model", f(se.spread, 2) + " pts"], ["Range vs avg", pct(se.exp_pct)],
      ["Manipulation / continuation", `${pct(se.manip_prob)} / ${pct(se.cont_prob)}${sessCI(se, d)}`], ["Opening type", esc(se.open_type || "—")], ["Conf. multiplier", f(se.conf_mult, 2)]])),
    card("Multi-timeframe", kv([["Agreement", `${esc(mtf.tier)} (${mtf.conf_score})`], ["Align long / short", `${mtf.align_long} / ${mtf.align_short}`],
      ...Object.entries(mtf.scores).filter(([k]) => ({ 5: 300, 15: 900, 60: 3600, 240: 14400, D: 86400 }[k] || 0) > M.tf_sec)
        .map(([k, v]) => [`HTF ${k === "60" ? "1h" : k === "240" ? "4h" : k === "D" ? "1D" : k + "m"}`, `<span class="${v >= 60 ? "bull" : v <= 40 ? "bear" : ""}" title="0-100: price vs EMA200 (40) + EMA20 vs EMA100 (40) + price vs EMA20 (20)">${f(v, 0)}</span>`])])),
    card("Macro", kv([["Macro", `${esc(mac.label)} (${fs(mac.strength, 0)})`], ["Votes bull / bear", `${mac.bull_votes} / ${mac.bear_votes}`], ["Confidence", mac.conf],
      ["DXY / US10Y", `${arrow(D.macro.DXY)} / ${arrow(D.macro.US10Y)}`], ["EUR / XAG / SPX / TIPS", `${arrow(D.macro.EURUSD)} ${arrow(D.macro.XAG)} ${arrow(D.macro.SPX, true)} ${arrow(D.macro.TIPS)}`],
      ["VIX", f(D.macro.vix, 1)]])),
    card("Auction", kv([["State", `${esc(au.state)} ${au.prob}% ${esc(au.cycle)}`], ["Bias", esc(au.bias)], ["Discovery", esc(au.disc)], ["Acceptance", `${au.accept} ${esc(au.accept_grade)}`],
      ["Value migration", esc(au.value_mig)], ["Last sweep", au.sweep_q ? `${esc(au.sweep_grade)} ${au.sweep_q}` : "—"]])),
    card("Volume (proxy, not order flow)", kv([["Bar-signed volume", fl.cvd_bull ? '<span class="bull">bull</span>' : '<span class="bear">bear</span>'], ["Volume delta (50)", f(fl.vd_k, 1) + "k"],
      ["Value area", `${esc(fl.va_pos)} POC ${f(fl.vpoc)} (${f(fl.va_ratio, 0)}%) <span class="dim">GC futures volume, last 100 bars</span>`], ["Rel. volume", f(fl.rel_vol, 2) + "×"], ["Volume pct", pct(fl.vol_pct)],
      ["Climax", fl.climax_up ? '<span class="bull">up</span>' : fl.climax_dn ? '<span class="bear">down</span>' : "—"]]) +
      `<p class="note">${esc(M.volume_source || "")}. Volume is signed by the bar's direction (close vs open); this is a proxy, not true CVD: no trade-by-trade aggressor data is used.</p>`),
    card("Liquidity draw (engine)", kv([["Destination", `${esc(li.dest)} ${li.dest_score} ${esc(li.dest_conf)}`], ["Reach score", f(li.reach, 0) + "/100"], ["Health", li.health + "/100"],
      ["PDH / PDL reach", `${f(li.reach_scores.PDH, 0)} / ${f(li.reach_scores.PDL, 0)}`], ["Sweep", li.sweep_bull ? "bull sweep" : li.sweep_bear ? "bear sweep" : "—"]])),
  ];
  $("#tab-overview").innerHTML = html.join("");
}
// Impact on gold (F-A54, Pine _arrowStr): ▲▲ / ▼▼ when |avg corr| > 0.5, ▲ / ▼ when > 0.25, ≈ when flat or weakly
// correlated, — without data. The colour is the direction for gold.
function arrow(m, dirOnly = false) {
  if (!m || !m.valid) return '<span class="dim" title="no data">—</span>';
  const r = Math.abs(isNum(m.avg_corr) ? m.avg_corr : 0), up = m.gold_bullish, dn = m.gold_bearish;
  const t = `title="avg r ${isNum(m.avg_corr) ? m.avg_corr.toFixed(2) : "—"}"`;
  // The S&P by direction alone, as Pine v32 (`_spxArrow`) and the TradingView line print it: no correlation gate
  if (dirOnly) return up ? `<span class="bull" ${t}>▲</span>` : dn ? `<span class="bear" ${t}>▼</span>` : `<span class="dim" ${t}>≈</span>`;
  if (!(up || dn) || r <= 0.25) return `<span class="dim" ${t}>≈</span>`;
  return `<span class="${up ? "bull" : "bear"}" ${t}>${(up ? "▲" : "▼").repeat(r > 0.5 ? 2 : 1)}</span>`;
}
function renderMacro() {
  const D = S.data, m = D.macro;
  const rows = [["DXY", m.DXY, "inverse"], ["US10Y", m.US10Y, "inverse"], ["TIPS" + (m.tips_on === false ? " (off: same feed as 10Y)" : ""), m.TIPS, "inverse"],
    ["EURUSD", m.EURUSD, "direct"], ["XAG", m.XAG, "direct"], ["SPX", m.SPX, "direct", true]];
  const val = (n, r) => n === "US10Y" && r.source ? `${isNum(r.yield) ? f(r.yield, 3) + "%" + (isNum(r.yield_t) && Date.now() / 1000 - r.yield_t > 7200 ? ` <span class="dim">(as of ${tfmt(r.yield_t)})</span>` : "") : '<span class="dim">yield n/a</span>'} <span class="dim">· ${esc(r.source)} ${f(r.value, 3)}</span>`
    : f(r.value, 3);
  const t = `<div class="scroll"><table class="t"><tr><th>Asset</th><th>Value</th><th>EMA10/20</th><th>For gold</th><th>ρ30</th><th>ρ60</th><th>ρ120</th><th>Health</th></tr>` +
    rows.map(([n, r, rel, dOnly]) => `<tr><td>${n} <span class="dim">${rel}</span></td><td>${r.valid ? val(n, r) : '<span class="dim">n/a</span>'}</td><td>${f(r.ema10, 3)} / ${f(r.ema20, 3)}</td><td>${arrow(r, !!dOnly)}</td>` +
      r.corr.map((x) => `<td class="${x > 0 ? "bull" : x < 0 ? "bear" : ""}">${f(x, 2)}</td>`).join("") + `<td>${f(r.health, 0)}</td></tr>`).join("") + `</table></div>` +
    `<p class="note">${m.US10Y && m.US10Y.source ? `The 10-year factor is the T-note future ${esc(m.US10Y.source)}, read inverted (a falling price is a rising yield; Amendment G); its EMAs are the future's, and the % shown is the ${esc(m.US10Y.level_source || "")} yield level (display only). ` : ""}Correlations of returns over the same period (Amendment 9 / F-A64): silver, EURUSD and SPX with gold's previous chart bar, DXY / 10Y / TIPS with gold's own 1H bars. The dollar votes once: EURUSD stands in only when DXY has no data (F-A65). The significance band is the Bonferroni-corrected t critical value (|ρ| ≥ ${Object.values(m.corr_sig).map((x) => f(x, 2)).join(" / ")} for 30/60/120). Health 50 = no evidence either way.</p>`;
  $("#tab-macro").innerHTML = card("Cross-asset drivers", t) +
    card("Rates, volatility, positioning", kv([["2s10s curve", `${f(m.curve_2s10s, 2)} ${m.curve_steepening ? "steepening" : "flattening"}`], ["VIX (prior close)", f(m.vix, 2)],
      ["CFTC COT percentile", m.cot.valid ? `${f(m.cot.pct, 0)} ${m.cot.crowded_long ? '<span class="warn">LONG-CROWDED</span>' : m.cot.crowded_short ? '<span class="warn">SHORT-CROWDED</span>' : ""}` : "—"],
      ["COT gates entries", m.cot.gating ? "yes" : "no (Pine default off; display only)"],
      ["Open interest", m.oi.valid ? `${esc(m.oi.state)} ${fs(m.oi.chg_pct, 2)}%` : "—"],
      ["Gold futures (GC)", m.gc.enabled ? (m.gc.valid ? (m.gc.diverges ? "diverges" : m.gc.strong_bull ? "++" : m.gc.strong_bear ? "--" : m.gc.confirms_bull ? "+" : m.gc.confirms_bear ? "−" : "~") : "invalid " + esc(m.gc.fail)) : "off"],
      ["Data status", esc(m.status_line)], ["Avg corr health / stability", `${f(m.avg_corr_health, 0)} / ${f(m.avg_stability, 2)}`]]) +
      `<p class="note">${esc(m.oi.note)}. COT is aligned on its public release (Friday 15:30 New York), so no backtest bar sees a report before it was published.</p>`);
}
function renderLiquidity() {
  const D = S.data, d = D.dashboard, li = d.liquidity, st = d.struct, z = d.zones, c = d.close, atr = d.aatr;
  const pools = Object.entries(li.pools).map(([k, v]) => `<tr><td>${k}</td><td>${f(v)}</td><td>${isNum(v) ? f((v - c) / atr, 2) : "—"}</td><td>${f(li.scores[k], 0)}</td></tr>`).join("");
  $("#tab-liquidity").innerHTML =
    card("Liquidity pools", `<table class="t"><tr><th>Pool</th><th>Price</th><th>Dist (ATR)</th><th>Score</th></tr>${pools}
      <tr><td>CDH / CDL</td><td colspan="3">${f(li.cdh)} / ${f(li.cdl)}</td></tr></table>`) +
    card("Market structure", kv([["Active", esc(structStr(st))], ["Struct score", f(st.struct_score, 0)], ["BOS label", st.bos_label_bull ? "▲" : st.bos_label_bear ? "▼" : "—"],
      ["CHoCH / MSS", `${st.choch_bull ? "CHoCH▲ " : ""}${st.choch_bear ? "CHoCH▼ " : ""}${st.mss_bull ? "MSS▲ " : ""}${st.mss_bear ? "MSS▼" : ""}` || "—"],
      ["Displacement", st.disp_up ? '<span class="bull">up</span>' : st.disp_dn ? '<span class="bear">down</span>' : "—"],
      ["Internal res / sup", `${f(st.active_res)} / ${f(st.active_sup)}`], ["Swing res / sup", `${f(st.swing_res)} / ${f(st.swing_sup)}`]])) +
    card("Zones", kv([["Bull OB", z.ob_bull ? `${f(z.ob_bull[0])} – ${f(z.ob_bull[1])} (mit ${f(z.ob_bull_mit, 0)}%)` : "—"],
      ["Bear OB", z.ob_bear ? `${f(z.ob_bear[0])} – ${f(z.ob_bear[1])} (mit ${f(z.ob_bear_mit, 0)}%)` : "—"],
      ["FVG", z.fvg ? `${f(z.fvg[0])} – ${f(z.fvg[1])} ${z.fvg[2] ? "▲" : "▼"}` : "—"], ["EQH / EQL", `${f(z.eqh)} / ${f(z.eql)}`]]) +
      `<p class="note">These zones FEED the decision (F-A30: detection is on by default), and they are the same definitions the chart draws.</p>`) +
    card("Support / resistance scanner", `<table class="t"><tr><th>Side</th><th>Price</th><th>Touches</th></tr>${[...D.sr.res.map((r) => ["R", r]), ...D.sr.sup.map((r) => ["S", r])].map(([s, r]) => `<tr><td class="${s === "R" ? "bear" : "bull"}">${s}</td><td>${f(r.price)}</td><td>${r.touches}</td></tr>`).join("")}</table>`);
}
function renderAnalog() {
  const A = S.data.analog, d = S.data.dashboard;
  const rel = `<table class="t"><tr><th>Bin</th><th>n</th><th>Predicted</th><th>Observed</th><th>|Err|</th></tr>${A.reliability.map((r) => `<tr><td>B${r.bin}</td><td>${f(r.n, 0)}</td><td>${f(r.pred, 1)}</td><td>${f(r.obs, 1)}</td><td>${isNum(r.pred) && isNum(r.obs) ? f(Math.abs(r.pred - r.obs), 1) : "N<30"}</td></tr>`).join("")}</table>`;
  const rp = A.race_prob || [];
  const race = rp.length && isNum(rp[0]) ? `<table class="t"><tr><th></th><th>1R</th><th>2R</th><th>3R</th></tr>
    <tr><td>Long TP first</td><td>${f(rp[0], 0)}%</td><td>${f(rp[1], 0)}%</td><td>${f(rp[2], 0)}%</td></tr>
    <tr><td>Long SL first</td><td>${f(rp[3], 0)}%</td><td>${f(rp[4], 0)}%</td><td>${f(rp[5], 0)}%</td></tr>
    <tr><td>Short TP first</td><td>${f(rp[6], 0)}%</td><td>${f(rp[7], 0)}%</td><td>${f(rp[8], 0)}%</td></tr>
    <tr><td>Short SL first</td><td>${f(rp[9], 0)}%</td><td>${f(rp[10], 0)}%</td><td>${f(rp[11], 0)}%</td></tr>
    <tr><td>Timeout MTM long (R)</td><td>${f(rp[12], 2)}</td><td>${f(rp[13], 2)}</td><td>${f(rp[14], 2)}</td></tr></table><p class="note">n = ${f(A.race_n, 0)} ROLL analogs. Stop assumed first on a same-bar tie.</p>` : "<p class='muted'>Needs ≥ 20 ROLL analogs.</p>";
  const hp = A.hit_prob || [];
  const hit = hp.length && isNum(hp[0]) ? kv([["Long MFE ≥1/2/3R", `${f(hp[0], 0)} / ${f(hp[1], 0)} / ${f(hp[2], 0)}%`], ["Long MAE ≥1R", f(hp[3], 0) + "%"],
    ["Short MFE ≥1/2/3R", `${f(hp[4], 0)} / ${f(hp[5], 0)} / ${f(hp[6], 0)}%`], ["n", f(A.hit_n, 0)]]) : "<p class='muted'>Needs ≥ 20 ROLL analogs.</p>";
  const sc = A.scan || {};
  $("#tab-analog").innerHTML =
    card("Analog engine", kv([["Buffer / matched", `${sc.hN || 0} / ${A.match}`], ["Similarity threshold", sc.sim_thresh], ["Bull / bear / range", `${f(A.bull, 0)} / ${f(A.bear, 0)} / ${f(A.range, 0)}`],
      ["Weighted win rate", pctN(A.wr, A.match)], ["Avg win / loss (R)", A.match > 0 ? `${f(A.avg_w, 2)} / ${f(A.avg_l, 2)}` : "—"], ["Expectancy", A.match > 0 ? fs(A.ev, 2) + " R" : "—"],
      ["Profit factor", f(A.profit_factor, 2)], ["Avg MAE", f(A.max_adverse_atr, 2) + " ATR"], ["Notional max DD", f(A.max_dd, 1) + "%"],
      ["BOS continuation / fail", `${f(A.bos_cont, 0)} / ${f(A.bos_fail, 0)}%`], ["PDH-first / PDL-first", `${A.pdh1st ?? "—"} / ${A.pdl1st ?? "—"}%`], ["Regime persistence", pct(A.reg_per)]]) +
      `<p class="note">Each confirmed bar is compared with up to ${S.data.meta.hist_max} past states on 10 weighted features; every count is a count of distinct analogs.</p>`) +
    card("Calibration (ROLL bins)", rel + kv([["Grade", `${esc(A.cal_grade)} ${A.cal_grade_pct}/100`], ["Brier (bin means)", f(A.cal_brier, 3)], ["Base rate", pct(A.base_rate)],
      ["Platt fit bull k / b", d.cal_fit ? `${f(d.cal_fit[0], 3)} / ${f(d.cal_fit[1], 3)}` : "—"], ["Platt fit bear k / b", d.cal_fit_bear ? `${f(d.cal_fit_bear[0], 3)} / ${f(d.cal_fit_bear[1], 3)}` : "—"],
      ["Quantile edges", (A.cal_q || []).map((x) => f(x, 0)).join(" / ")]])) +
    card("TP-before-SL race", race) + card("Excursion touch rates", hit) +
    card("Feature direction accuracy", kv([["Trend", fs(A.feat_str, 1)], ["HTF", fs(A.feat_htf, 1)], ["Liquidity", fs(A.feat_liq, 1)], ["Mean reversion", fs(A.feat_mr, 1)], ["Correlation", fs(A.feat_cor, 1)]]) +
      `<p class="note">Pine's definition, kept: percentage points above 50%, with timed-out analogs in the denominator. A feature with no edge therefore reads about −(timeout share ÷ 2), not 0 — compare features with each other, not with zero.</p>`) +
    card("Similarity weights", kv(Object.entries(sc.weights || {}).map(([k, v]) => [k, f(v, 1) + "%"]).concat([["zone (fixed)", "8.0%"]])));
}
function mRow(label, a, b, fmt = (x) => f(x, 2), c = undefined) {
  const cell = (m) => `<td>${m && m.n ? fmt(m) : "—"}</td>`;
  return `<tr><td>${label}</td>${cell(a)}${cell(b)}${c === undefined ? "" : cell(c)}</tr>`;
}
let EQ = null;
function renderBacktest() {
  const B = S.data.backtest, H = S.data.holdout;
  if (!B || !B.treatment) { $("#tab-backtest").innerHTML = card("Backtest", "<p class='muted'>No backtest yet.</p>"); return; }
  const tr = B.treatment, ct = B.control || {}, ch = B.challenger || {};
  const rows = (x, y, z) => { const R = (lab, fmt) => mRow(lab, x, y, fmt, z); return `<table class="t"><tr><th>Metric</th><th>Treatment (live gate)</th><th>Control (old gates)</th><th>Challenger (H1)</th></tr>
    <tr><td>Trades</td><td>${x ? x.n : 0}</td><td>${y ? y.n : 0}</td><td>${z ? z.n : 0}</td></tr>${R("Win rate", (m) => pct(m.win_rate, 1))}${R("Expectancy (R/trade)", (m) => fs(m.expectancy_r, 3))}
    ${R("t-stat of mean R", (m) => f(m.t_stat, 2))}${R("Profit factor", (m) => f(m.profit_factor, 2))}${R("Net points ($/oz)", (m) => fs(m.net_pts, 1))}
    ${R("Sum R", (m) => fs(m.sum_r, 2))}${R("Max DD (1% risk)", (m) => pct(m.max_dd_pct, 1))}${R("Max DD (R)", (m) => f(m.max_dd_r, 2))}
    ${R("Final equity (1% risk)", (m) => fs(m.final_equity_pct, 1) + "%")}${R("Sharpe / Sortino per trade", (m) => `${f(m.sharpe_per_trade, 2)} / ${f(m.sortino_per_trade, 2)}`)}
    ${R("TP1 hit rate", (m) => pct(m.tp1_rate, 0))}${R("Longest losing streak", (m) => m.longest_losing_streak)}${R("Longs / shorts", (m) => `${m.longs} / ${m.shorts}`)}
    ${R("Avg bars held", (m) => f(m.avg_bars, 1))}</table>`; };
  const anyPost = [tr, ct, ch].some((a) => a.holdout && a.holdout.n);
  const hold = anyPost ? rows(tr.holdout, ct.holdout, ch.holdout) : `<p class="muted">${H.status === "PENDING" ? "The forward test starts" : "No trade has been entered since the freeze"} (${H.freeze_utc ? H.freeze_utc.slice(0, 16).replace("T", " ") : "—"} UTC). This is the only evidence that is genuinely out of sample; it fills with time. Pre-registered in audit/PREREGISTRATION.md §7: 1H decides; three arms; N ≥ 50.</p>`;
  const wf = (tr.walk_forward || []).map((w, k) => `<tr><td>F${k + 1} ${w.from.slice(0, 10)}</td><td>${w.n}</td><td>${w.n ? pct(w.win_rate, 0) : "—"}</td><td>${w.n ? fs(w.expectancy_r, 3) : "—"}</td><td>${w.n ? f(w.profit_factor, 2) : "—"}</td></tr>`).join("");
  const mc = tr.monte_carlo && tr.monte_carlo.runs ? kv([["Runs × trades", `${tr.monte_carlo.runs} × ${tr.monte_carlo.trades}`], ["Final equity p5 / p50 / p95", `${fs(tr.monte_carlo.final_equity_pct.p5, 1)} / ${fs(tr.monte_carlo.final_equity_pct.p50, 1)} / ${fs(tr.monte_carlo.final_equity_pct.p95, 1)}%`],
    ["Max DD p5 / p50 / p95", `${f(tr.monte_carlo.max_dd_pct.p5, 1)} / ${f(tr.monte_carlo.max_dd_pct.p50, 1)} / ${f(tr.monte_carlo.max_dd_pct.p95, 1)}%`], ["P(loss)", pct(tr.monte_carlo.prob_loss, 1)]]) + `<p class="note">${esc(tr.monte_carlo.note)}</p>` : "<p class='muted'>Needs ≥ 5 closed trades.</p>";
  const cal = tr.calibration && tr.calibration.bins ? `<table class="t"><tr><th>Score at entry</th><th>n</th><th>Predicted</th><th>TP1 hit</th></tr>${tr.calibration.bins.map((b) => `<tr><td>${f(b.lo, 1)}–${f(b.hi, 1)}</td><td>${b.n}</td><td>${f(b.pred, 0)}%</td><td>${f(b.obs, 0)}%</td></tr>`).join("")}</table>${kv([["Brier", f(tr.calibration.brier, 3)], ["Base rate", pct(tr.calibration.base_rate, 0)]])}` : `<p class="muted">Needs ≥ 10 trades with a calibrated P (n=${tr.calibration ? tr.calibration.n : 0}).</p>`;
  const brk = (o) => `<table class="t"><tr><th></th><th>n</th><th>Win</th><th>E[R]</th></tr>${Object.entries(o || {}).map(([k, m]) => `<tr><td>${esc(k)}</td><td>${m.n}</td><td>${m.n ? pct(m.win_rate, 0) : "—"}</td><td>${m.n ? fs(m.expectancy_r, 2) : "—"}</td></tr>`).join("")}</table>`;
  const arm = S.btArm === "control" ? ct : S.btArm === "challenger" ? ch : tr;
  const trades = (arm.trades || []).slice().reverse().map((x) => `<tr><td>${tfmt(Date.parse(x.entry_time) / 1000)}</td><td class="${x.dir === "LONG" ? "bull" : "bear"}">${x.dir}</td><td>${f(x.entry)}</td><td>${f(x.sl)}</td><td>${f(x.tp1)}</td><td>${f(x.exit)}</td><td>${esc(x.exit_reason)}</td><td class="${x.r >= 0 ? "bull" : "bear"}">${fs(x.r, 2)}</td><td>${fs(x.pts, 2)}</td><td>${x.tq}</td><td>${isNum(x.p) ? f(x.p * 100, 0) : "—"}</td><td>${x.bars}</td></tr>`).join("");
  $("#tab-backtest").innerHTML = `
    <div class="grid wide">
      ${card("Frozen forward holdout", hold, pill(H.status || "—", H.status === "ACTIVE" ? "bull" : "warn"))}
      ${card("Whole sample (contaminated by development — read as diagnostics)", rows(tr.metrics, ct.metrics, ch.metrics))}
    </div>
    <div style="height:12px"></div>
    ${card("Cumulative R", `<div id="equity"></div><p class="note">Closed trades: treatment (gold), control (blue), challenger (violet). Entry at signal close; stop first on same-bar ties; 50% at TP1 then breakeven; rest at TP2; costs = session spread + 2×slippage + commission.</p>`)}
    <div style="height:12px"></div>
    <div class="grid wide">
      ${card("Walk-forward stability (treatment)", `<table class="t"><tr><th>Fold</th><th>n</th><th>Win</th><th>E[R]</th><th>PF</th></tr>${wf}</table><p class="note">Equal time slices; nothing is refitted between folds.</p>`)}
      ${card("Monte Carlo (treatment)", mc)}
      ${card("Calibration of P at entry (F-A12)", cal)}
      ${card("By session", brk(tr.by_session))}${card("By regime", brk(tr.by_regime))}${card("By direction", brk(tr.by_dir))}
    </div>
    <div style="height:12px"></div>
    ${card("Trades", `<div class="scroll"><table class="t"><tr><th>Entry</th><th>Dir</th><th>Entry</th><th>SL</th><th>TP1</th><th>Exit</th><th>Why</th><th>R</th><th>Pts</th><th>TQ</th><th>P%</th><th>Bars</th></tr>${trades || "<tr><td colspan=12 class='muted'>no trades</td></tr>"}</table></div>`,
      `<span><span class="toggle ${S.btArm === "treatment" ? "on" : ""}" data-arm="treatment">Treatment</span> <span class="toggle ${S.btArm === "control" ? "on" : ""}" data-arm="control">Control</span> <span class="toggle ${S.btArm === "challenger" ? "on" : ""}" data-arm="challenger">Challenger</span></span>`)}`;
  document.querySelectorAll("[data-arm]").forEach((b) => (b.onclick = () => { S.btArm = b.dataset.arm; renderBacktest(); }));
  if (EQ) { EQ.remove(); EQ = null; }
  if (!document.querySelector("#tab-backtest").classList.contains("hidden")) renderEquity();
}
function renderEquity() {
  const B = S.data && S.data.backtest; const el = $("#equity");
  if (!B || !el || !el.clientWidth) return;
  if (EQ) { EQ.remove(); EQ = null; }
  EQ = LightweightCharts.createChart(el, { ...chartOpts(), height: 260 });
  const mk = (arm, color) => {
    const pts = []; let last = 0;
    for (const e of (B[arm] && B[arm].equity) || []) { let t = Math.floor(Date.parse(e.t) / 1000); if (t <= last) t = last + 1; last = t; pts.push({ time: t, value: e.r }); }
    const s = EQ.addLineSeries({ color, lineWidth: 2, priceLineVisible: false }); s.setData(pts);
  };
  mk("treatment", css("--accent")); mk("control", css("--info")); mk("challenger", css("--arm3"));
  EQ.timeScale().fitContent();
}
function renderDiagnostics() {
  const D = S.data, d = D.dashboard, fn = d.funnel, sh = d.shadow, ce = d.census;
  const fr = (label, v, max) => `<div class="row"><div>${label}</div><div class="b" style="width:${max ? Math.max(0.5, (v / max) * 100) : 0}%"></div><div class="mono">${v}</div></div>`;
  const funnel = `<div class="funnel">${fr("Bars", fn.bars, fn.bars)}${fr("Trend", fn.trend, fn.bars)}${fr("+ HTF not opposed", fn.htf, fn.bars)}${fr("+ session / recent / DD", fn.pre, fn.bars)}${fr("+ trigger = SIGNALS", fn.sig, fn.bars)}</div>
    ${kv([["Vetoed: TQ below floor", fn.tq], ["Vetoed: race EV < 0", fn.ev], ["Vetoed: P below min", fn.cal], ["Vetoed: risk lock", fn.risk], ["Passed", `<b>${fn.pass_}</b>`]])}
    <p class="note">Why the system trades as often as it does, stage by stage, over the whole sample (Diagnostics §7). Diagnose, don't tune.</p>`;
  const ds = D.data_status.map((s) => `<tr><td>${esc(s.name)}</td><td class="${s.ok ? "bull" : "bear"}">${s.ok ? "OK" : "FAIL"}</td><td>${esc(s.source)}</td><td>${s.rows || ""}</td><td>${s.last ? esc(s.last.slice(0, 16).replace("T", " ")) : ""}</td><td class="muted" style="white-space:normal;text-align:left">${esc(s.note || "")}</td></tr>`).join("");
  const dows = ["", "", "Mo", "Tu", "We", "Th", "Fr"].map((n, k) => { if (k < 2) return ""; const b = d.dow_bull[k], r = d.dow_bear[k]; return b + r > 5 ? `${n} ${f((b / (b + r)) * 100, 0)}%` : ""; }).filter(Boolean).join(" · ");
  const hist = (D.holdout.history || []).map((h) => `${h.config_hash} ${h.freeze_utc.slice(0, 10)} → ${h.ended_utc.slice(0, 10)}`).join("<br>") || "none";
  $("#tab-diagnostics").innerHTML =
    card("Gate funnel (treatment)", funnel) +
    card("Frozen holdout manifest", kv([["Status", esc(D.holdout.status)], ["Freeze (UTC)", esc(D.holdout.freeze_utc)], ["Config hash", esc(D.holdout.config_hash)], ["Engine", esc(D.holdout.engine_version)], ["Earlier freezes", hist]]) +
      `<p class="note">A new configuration hash starts a new holdout. Evidence never carries over between configurations.</p>`) +
    card("Volatility cone", kv([["Band (Z=2)", f(D.cone.band, 2)], ["Horizon", D.cone.bars + " bars"], ["Last bar", D.cone.breach_up ? "breached ↑" : D.cone.breach_dn ? "breached ↓" : "inside"]]) + `<p class="note">${esc(D.cone.note)}</p>`) +
    card("V1 / V2 regime shadow", kv([["Bars", sh.bars], ["Composite differs", sh.dcomp], ["Regime class differs", sh.regchg], ["Crosses 40 / 70", `${sh.x40} / ${sh.x70}`], ["Max |Δ|", sh.maxabs]]) +
      `<p class="note">How often the GC/OI data layer (schema V2) changes the regime versus V1 on the same bar.</p>`) +
    card("Data census", kv([["Stored observations", ce.n], ["With GC confirmation", pct(ce.gc_pct, 0)], ["With OI conviction", pct(ce.oi_pct, 0)], ["Schema V2 share", pct(ce.v2_pct, 0)], ["Imputed-volume bars", D.meta.vol_imputed_bars]])) +
    card("Day-of-week bias", `<p class="mono">${dows || "not enough history"}</p><p class="note">Share of trend-and-macro-aligned bull bars per weekday (decayed).</p>`) +
    card("Decision timeline", `<div class="scroll" style="max-height:260px"><table class="t"><tr><th>Bar</th><th>From</th><th>To</th></tr>${D.decisions.slice().reverse().map((x) => `<tr><td>${tfmt(x.t)}</td><td>${esc(x.from)}</td><td>${esc(x.to)}</td></tr>`).join("")}</table></div>`) +
    `<div class="card" style="grid-column:1/-1"><div class="hd"><h3>Data sources</h3><span class="pill">${esc(D.meta.price_source)} · volume ${esc(D.meta.volume_source)}</span></div><div class="bd scroll"><table class="t"><tr><th>Series</th><th>State</th><th>Source</th><th>Rows</th><th>Last</th><th>Note</th></tr>${ds}</table></div></div>` +
    `<div class="card" style="grid-column:1/-1"><div class="hd"><h3>Frozen configuration</h3><span class="pill">${esc(D.meta.config_hash)}</span></div><div class="bd"><details><summary class="muted">show all ${Object.keys(D.meta.config).length} parameters</summary><div class="scroll"><table class="t">${Object.entries(D.meta.config).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("")}</table></div></details></div></div>`;
}
async function renderMethod() {
  if ($("#tab-method").dataset.loaded) return;
  try {
    const r = await fetch("method.html", { cache: "no-store" });
    $("#tab-method").innerHTML = `<div class="card method"><div class="bd">${await r.text()}</div></div>`;
    $("#tab-method").dataset.loaded = "1";
  } catch (e) { $("#tab-method").innerHTML = card("Method", "Could not load method.html"); }
}
/* ---------- one-line summary strip (the Master's top table, read left to right) ---------- */
function renderStrip() {
  const el = $("#sumstrip"); const D = S.data; if (!el || !D) return;
  const d = D.dashboard, p = d.plan || {}, lq = (d.liquidity && d.liquidity.pools) || {}, ch = D.chart || {};
  const vw = ch.vwap && ch.vwap.length ? ch.vwap[ch.vwap.length - 1] : null;
  const dec = d.decision, sig = dec === "BUY" || dec === "SELL";
  const cell = (k, v, sub, cls = "") => `<div class="sc ${cls}"><span class="k">${k}</span><span class="v">${v}</span><span class="s">${sub}</span></div>`;
  el.innerHTML = [
    cell("Signal", esc(dec), `L ${f(d.bull_score, 0)} · S ${f(d.bear_score, 0)} · R ${f(d.range_score, 0)}`, dec === "BUY" ? "bull" : dec === "SELL" ? "bear" : ""),
    cell("Structure", esc(structStr(d.struct)), esc(d.regime ? d.regime.label : "")),
    cell("Liquidity draw", esc(d.liquidity ? d.liquidity.dest : "—"), `PDH ${px(lq.PDH)} · PDL ${px(lq.PDL)}`),
    cell("Price", px(d.close), `VWAP D ${px(vw)}`),
    cell("Macro", esc(d.macro ? d.macro.label : "—"), d.macro ? `${fs(d.macro.strength, 0)} · votes ${d.macro.bull_votes}/${d.macro.bear_votes}` : ""),
    cell("Risk", isNum(p.rr1) ? `1:${f(p.rr1, 1)} · SL ${f(p.dist, 2)}` : "—", `risk ${f(riskPctFixed(), 2)}% fixed${sig ? "" : " · no signal"}`),
    cell("Decision", `${esc(dec)} · TQ ${d.trade_quality}${esc(d.tq_grade || "")}`, `${esc(d.bias_label)} · ${esc(d.session.label)} ${d.session.quality}/30`, dec === "NO TRADE" || dec === "RISK LOCK" ? "warn" : ""),
  ].join("");
}
/* ---------- your plan alerts (DISPLAY ONLY) ----------
   The operator's fixed-money plan on every engine SIGNAL, exactly as the phone alert sends it (quantum/notify.py,
   published in index.json -> alerts.plans): open trades with the live distance to TP / SL, and the results so far.
   The TP-first figure is geometry, SL / (TP + SL), measured on 139,754 entries; no signal tested beats it. */
const TF_SEC = { "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400 };
/* ---------- Two-stage confirmation (quantum/confirm_panel.py; display only, never sent to the phone) ----------
   Every live trigger type through B19's stages: the trigger, then a 15m CLOSE $15 beyond it before price trades $13
   against it or an opposite structure break, then the plan (entry at that close, SL -$13, TP1 +$15, TP2 +$20). The
   probability shown is the measured rate of that trigger type with its 95% interval; the score is a count of checks,
   never a probability. A confirmed row is accepted only when its type has a validated out-of-sample edge: none has. */
const CF_KIND = { ENG: "Engine signal", GRAB: "Liquidity grab", BREAK: "Liquidity break", SWEEP: "Sweep setup", BREAKOUT: "Breakout setup", "4H": "4h breakout (all 4)" };
function cfWilson(k, n) {
  if (!(n > 0)) return [NaN, NaN];
  const z = 1.959964, p = k / n, den = 1 + (z * z) / n, mid = (p + (z * z) / (2 * n)) / den;
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / den;
  return [Math.max(0, mid - half), Math.min(1, mid + half)];
}
/* Sizing for a confirmed plan (display only): the lot that keeps the loss at the stop, costs included, within the
   viewer's risk % of the viewer's balance; contract from the broker specification the viewer entered (UNVERIFIED
   defaults otherwise). Costs: the research model's upper figure ($ per oz), so the ceiling holds; the operator's measured
   round trip is shown beside it. Formulas: quantum/contract.py, mirrored in costs.js (lotsForRisk, tradeMoney). */
function cfSizing(r) {
  const C = S.index && S.index.alerts && S.index.alerts.confirm;
  if (!C || !window.QCosts || !QCosts.lotsForRisk) return null;
  const D = S.data, H = (D && D.hc) || {};
  const { spec, check } = hcSpec(H);
  const acct = S.account || ACCT_DEFAULT, risk = isNum(S.cfRisk) && S.cfRisk > 0 ? S.cfRisk : planRiskPct();
  const costHi = (C.model_cost || [])[1], costOp = C.op_cost, sl = C.sl_usd;
  const money = (v) => (isNum(v) ? `${v < 0 ? "−" : ""}${esc(spec.account_currency)} ${Math.abs(v).toFixed(2)}` : "—");
  const riskIn = `<input class="cf-risk" type="number" min="0.1" max="5" step="0.1" value="${risk}" style="width:60px;background:var(--bg-2);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:1px 4px;font:12px var(--mono)">`;
  if (!check.ok || !isNum(costHi)) {
    return { html: `<div>Size</div><div><span class="warn">not computed: ${esc(check.ok ? "no cost model in this build" : "broker specification invalid: " + check.errors.join("; "))}</span></div>` };
  }
  const lots = QCosts.lotsForRisk(spec, (acct * risk) / 100, sl, costHi);
  const M1 = QCosts.tradeMoney(spec, lots, 15, sl, costHi), M2 = QCosts.tradeMoney(spec, lots, 20, sl, costHi);
  const rrNet = (15 - costHi) / (sl + costHi);
  const html = `<div>Size</div><div><b>${lots > 0 ? f(lots, 2) + " lot" : "below the minimum lot"}</b> <span class="dim">at ${riskIn}% of ${money(acct)} (the balance is set under "Your trade")</span></div>
        <div>Max loss at SL</div><div>${lots > 0 ? money(M1.net_sl) : "—"} <span class="dim">(−$${f(sl, 0)} of price + costs)</span></div>
        <div>At TP1 / TP2</div><div>${lots > 0 ? `${money(M1.net_tp)} / ${money(M2.net_tp)}` : "—"} <span class="dim">after costs · R:R after costs ${f(rrNet, 2)}</span></div>
        <div>Costs</div><div>${lots > 0 ? money(M1.cost) : "—"} <span class="dim">round trip at $${f(costHi, 2)}/oz (research model, upper); at your measured $${f(costOp, 2)}/oz: ${lots > 0 ? money((M1.cost * costOp) / costHi) : "—"}</span></div>
        <div>Contract</div><div>${f(spec.contract_size, 0)} oz per lot <b class="${S.spec ? "" : "warn"}">${esc(spec.status || "")}</b></div>`;
  return { html, lots };
}
function renderConfirm() {
  const el = $("#cf"), st = $("#cf-state"); if (!el) return;
  const C = S.index && S.index.alerts && S.index.alerts.confirm;
  if (!C) { el.innerHTML = `<span class="muted">No confirmation panel in this build: it is switched off (CONFIRM_PANEL=0) or has not run yet. Nothing here is a trade signal.</span>`; if (st) { st.textContent = "OFF"; st.className = "pill"; } return; }
  if (C.error) { el.innerHTML = `<span class="muted">Panel unavailable this run (${esc(C.error)}). Alerts are not affected.</span>`; if (st) { st.textContent = "—"; st.className = "pill"; } return; }
  const accepted = C.headline !== C.no_trade;
  if (st) { st.textContent = accepted ? "TRADE" : "NO TRADE"; st.className = "pill " + (accepted ? "bull" : "warn"); }
  const side = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const rt = (v) => { if (!v) return "not measured"; const [lo, hi] = cfWilson(v[0], v[1]); return `${pct((100 * v[0]) / v[1], 0)} of ${Number(v[1]).toLocaleString("en-US")} trades (${esc(v[2])}, 95% ${pct(100 * lo, 0)}–${pct(100 * hi, 0)})`; };
  const stLabel = (k) => { const st = ev(k).status || "INSUFFICIENT", txt = (C.status_text || {})[st] || st;
    return `<b class="${st === "VALIDATED" ? "bull" : "warn"}">${esc(txt)}</b>`; };
  const ev = (k) => (C.evidence || {})[k] || {};
  const prob = (k, key) => { const rs = (ev(k).rates || {})[key]; return rs && rs.length ? rs.map(rt).join("; ") : "not measured after a confirmation"; };
  const touch = (k) => { const a = ev(k).any_time, n = ((ev(k).confirmed || {}).X15) || 0; return a && isNum(a.T15) ? `${pct(100 * a.T15, 0)} reached +$15 and ${pct(100 * a.T20, 0)} reached +$20 within 24 h of ${n} trades (2020-22)` : "not measured"; };
  const OUT = { TP: ["bull", "target first"], SL: ["bear", "stop first"], AMBIGUOUS: ["warn", "target and stop in one bar (counted as the stop)"], TIMEOUT: ["", "neither in 192 bars"], OPEN: ["", "open"] };
  const usd = (x) => (isNum(x) ? (x < 0 ? "−$" : "+$") + Math.abs(x).toFixed(2) : "—");
  const STAGE = {
    PENDING: (r) => `<b>INITIAL SETUP</b> <span class="dim">(not a trade)</span> · confirmation pending: needs a 15m close between ${px(r.confirm_at)} and ${px(isNum(r.cap_at) ? r.cap_at : r.confirm20_at)} ($15–$${f(C.cap_usd || 20, 0)} beyond) before ${px(r.invalid_at)} (${r.bars || 0} of ${C.win_bars} bars)`,
    INVALIDATED: (r) => `<b class="bear">INVALIDATED</b> → NO TRADE · ${esc(r.why || "")}${r.t_done ? ` (${tfmt(r.t_done)})` : ""}`,
    EXPIRED: (r) => `<b>EXPIRED</b>${isNum(r.overshoot_usd) ? " (overshoot)" : ""} → NO TRADE · ${esc(r.why || "")}`,
    STALE: (r) => `<b>NOT FINISHED</b> → ${r.t_conf ? "UNRESOLVED" : "NO TRADE"} · ${esc(r.why || "")}`,
    CONFIRMED: (r) => `<b class="bull">CONFIRMED</b> ($15 close) · 15m close ${px(r.entry)} at ${tfmt(r.t_conf)}` +
      (r.x20 && r.x20.status === "CONFIRMED" ? ` · <span class="dim">later close $20 beyond the trigger: ${px(r.x20.px)} at ${tfmt(r.x20.t)} (a milestone, not a confirmation)</span>` : ""),
  };
  const flagsOf = (r) => [r.backfill ? "rebuilt from the chart when the panel started" : "", r.late ? '<b class="warn">appeared after its bar was already processed (repaint or late data)</b>' : "",
    r.vanished ? '<b class="warn">no longer on the chart (kept as first seen)</b>' : "", r.revised ? `<b class="warn">${esc(r.revised)}</b>` : "", r.repeats ? `+${r.repeats} later trigger(s) of the same idea folded in` : ""].filter(Boolean);
  const head = (r) => `#${r.id} ${esc(CF_KIND[r.kind] || r.kind)} ${esc(r.tf)} ${side(r.dir)} <span class="dim">at ${px(r.p0)} · ${tfmt(r.t_close)}</span>`;
  const block = (r, full) => {
    const flags = flagsOf(r);
    const ck = r.checks || null, ckn = ck ? Object.values(ck).filter(Boolean).length : null, ckt = ck ? Object.keys(ck).length : null;
    const ckTip = ck ? Object.entries(ck).map(([k, v]) => `${v ? "✓" : "✗"} ${(C.check_text || {})[k] || k}`).join("\n") : "";
    const res = r.status === "CONFIRMED" ? ["T15", "T20"].map((T) => { const x = (r.result || {})[T] || {}, o = OUT[x.out] || ["", esc(x.out || "—")];
      return `<div>${T === "T15" ? "+$15" : "+$20"} result</div><div><b class="${o[0]}">${o[1]}</b>${isNum(x.usd) ? ` ${usd(x.usd)}` : ""} <span class="dim">· best ${usd(x.mfe)} · worst ${isNum(x.mae) ? "−$" + f(x.mae, 2) : "—"}</span></div>`; }).join("") : "";
    const sz = r.status === "CONFIRMED" ? cfSizing(r) : null;
    const plan = r.status === "CONFIRMED" ? `<div class="kv">
        <div>Setup (trigger close)</div><div>${tfmt(r.t_close)} · ${px(r.p0)}</div>
        <div>Confirmed</div><div>${tfmt(r.t_conf)} · moved <b>${usd(r.move_usd)}</b> from the trigger <span class="dim">(needed a 15m close $${f(C.x_usd.X15, 0)}–$${f(C.cap_usd || 20, 0)} beyond the trigger price)</span></div>
        <div>Entry (reference)</div><div><b>${px(r.entry)}</b>${full ? ' <span class="dim">(the confirming 15m close; this page updates 3–66 min after a close, so your fill will differ: set SL / TP as distances from your own fill)</span>' : ""}</div>
        <div>SL</div><div>${px(r.sl)} <span class="dim">−$${f(C.sl_usd, 0)}</span></div>
        <div>TP1</div><div>${px(r.tp1)} <span class="dim">+$15 · R:R ${f(r.rr1, 2)}</span></div>
        <div>TP2</div><div>${px(r.tp2)} <span class="dim">+$20 · R:R ${f(r.rr2, 2)}</span></div>${sz ? sz.html : ""}${res}</div>` : "";
    const ev_ = ev(r.kind);
    const vwhy = r.status === "CONFIRMED" ? (ev_.validated ? esc(r.reason || "") : `${stLabel(r.kind)} <span class="dim">(${esc(ev_.verdict || "")})</span>`) : "";
    const hold = ev_.hold_min && isNum(ev_.hold_min.T15) ? ` · typical hold ${f(ev_.hold_min.T15 / 60, 1)} h` : "";
    return `<div class="cf-item cf-${esc((r.status || "").toLowerCase())}">
      <div class="cf-top">${head(r)}</div>
      <div class="dim">${esc(r.what || "")}</div>
      <div class="cf-stage">${(STAGE[r.status] || ((x) => esc(x.status || "")))(r)}</div>
      ${plan}
      ${full ? `<div class="cf-prob"><b>Target-before-stop historical rate</b> (what decides profit; measured on past data, period shown on each figure; not a forecast and not a calibrated probability), after a $15 confirmation: +$15 before −$13 ${prob(r.kind, "X15 T15")} · +$20 before −$13 ${prob(r.kind, "X15 T20")} · ${stLabel(r.kind)}${hold}</div>
        <div class="dim">Target touch, stop ignored (not a profit measure): ${touch(r.kind)}</div>` : ""}
      ${full && ck ? `<div class="dim" title="${esc(ckTip)}">Confidence score ${ckn} / ${ckt} checks <span class="warn">(a count of conditions met, not a probability and not validated; B19 measured no gain from these checks)</span></div>` : ""}
      <div class="cf-verdict"><b class="${r.verdict === "TRADE" ? "bull" : r.verdict === "WAIT" ? "" : "warn"}">${esc(r.verdict || "")}</b>${vwhy ? ` · ${vwhy}` : ""}</div>
      ${flags.length ? `<div class="dim">${flags.join(" · ")}</div>` : ""}
    </div>`;
  };
  const rows = C.rows || [];
  const live = rows.filter((r) => r.status === "PENDING" || (r.status === "CONFIRMED" && !r.t_done));
  const doneConf = rows.filter((r) => r.status === "CONFIRMED" && r.t_done).slice(0, 6);
  const rejected = rows.filter((r) => r.status !== "PENDING" && r.status !== "CONFIRMED");
  const stName = (r) => (r.status === "STALE" ? (r.t_conf ? "CONFIRMED, NOT FINISHED → UNRESOLVED" : "NOT FINISHED → NO TRADE") : `${String(r.status || "")} → NO TRADE`);
  const rejLines = rejected.map((r) => `<li>${head(r)} · <b class="${r.status === "INVALIDATED" ? "bear" : ""}">${esc(stName(r))}</b>: ${esc(r.why || "")}${r.repeats ? ` <span class="dim">(+${r.repeats} folded)</span>` : ""}</li>`).join("");
  const items = (live.length ? `<h4>Now</h4>${live.map((r) => block(r, true)).join("")}` : '<p class="muted">Nothing waiting for confirmation or running now.</p>') +
    (doneConf.length ? `<h4>Confirmed in the last 3 days</h4>${doneConf.map((r) => block(r, false)).join("")}` : "") +
    (rejected.length ? `<details class="cf-ev"><summary class="dim">NO TRADE: ${rejected.length} trigger(s) INVALIDATED, EXPIRED or not finished (why)</summary><ul class="cf-rej">${rejLines}</ul></details>` : "");
  const R = C.random || {}, rnd = (key) => (R.rates || {})[key];
  const evRows = Object.entries(C.evidence || {}).map(([k, v]) => {
    const conf = v.confirmed && v.triggers ? `${pct((100 * v.confirmed.X15) / v.triggers, 0)} of ${Number(v.triggers).toLocaleString("en-US")}` : "—";
    const at = (v.at_trigger || {}).T15;
    return `<tr><td>${esc(CF_KIND[k] || k)} <span class="dim">${esc(v.study)}</span></td><td>${conf}</td><td>${prob(k, "X15 T15")}</td><td>${prob(k, "X15 T20")}</td><td>${at ? rt(at) : "—"}</td><td>${touch(k)}</td><td>${stLabel(k)}<div>${esc(v.verdict)}</div></td></tr>`;
  }).join("");
  const rr = rnd("X15 T15"), rr20 = rnd("X15 T20"), ra = (R.at_trigger || {}).T15;
  const rndRow = rr ? `<tr><td>Random triggers <span class="dim">B21 N2</span></td><td>${pct(100 * (R.confirmed_share || 0), 0)} of ${Number(16384).toLocaleString("en-US")}</td><td>${rt([rr[0], rr[1], "2020-22"])}</td><td>${rt([rr20[0], rr20[1], "2020-22"])}</td><td>${ra ? rt([ra[0], ra[1], "2020-22"]) : "—"}</td><td>66% (2020-22)</td><td>the baseline</td></tr>` : "";
  const minN = C.live_min_n || 30;
  const recCell = (g) => (g[1] ? `${g[0]} of ${g[1]}${g[1] < minN ? ` <span class="warn">${esc(C.insufficient || "")} (fewer than ${minN})</span>` : ` = ${pct((100 * g[0]) / g[1], 0)}`}` : "—");
  const rec = C.record || {}, recRows = Object.entries(rec).map(([k, g]) => `<tr><td>${esc(CF_KIND[k] || k)}</td><td>${g.confirmed} of ${g.triggers}</td><td>${recCell(g.T15)}</td><td>${recCell(g.T20)}</td><td>${g.invalidated} / ${g.expired}</td></tr>`).join("");
  const be = C.break_even || {};
  const ageMin = isNum(C.t) ? (Date.now() / 1000 - C.t) / 60 : null;
  const stale = ageMin !== null && ageMin > 45 && !marketClosed(new Date())
    ? `<p class="warn"><b>OUT OF DATE</b>: this panel was built ${f(ageMin, 0)} min ago (the site updates every 15 min). Nothing below is live until the next update.</p>` : "";
  const shadow = C.mode === "SHADOW" ? `<div class="cf-shadow"><b>SHADOW TEST: recording and testing only.</b> Not a trading recommendation. No signal type is validated; nothing here is sent to the phone or executed. Evidence comes only from the registered forward test (B24) after realistic costs.</div>` : "";
  el.innerHTML = `${shadow}${stale}<div class="cf-head ${accepted ? "bull" : "warn"}">${esc(C.headline)}</div>
    <p class="cf-sub">${esc(C.sub || "")} ${isNum(C.pending) ? `Now: ${C.pending} waiting for confirmation, ${C.running} confirmed and running.` : ""}</p>
    <p class="note"><b>Stages:</b> INITIAL SETUP (a trigger; not a trade) → CONFIRMED (the first 15m close $${f((C.x_usd || {}).X15, 0)} beyond the trigger price, if it is no more than $${f(C.cap_usd || 20, 0)} beyond, before −$${f(C.inv_usd, 0)}) → plan. INVALIDATED or EXPIRED (incl. a first close beyond $${f(C.cap_usd || 20, 0)}: no chasing) = NO TRADE. Every row stays NO TRADE until its type passes an out-of-sample test above break-even; none has. Shadow / forward test only: nothing is executed or sent.</p>
    ${rows.length ? items : '<p class="muted">No trigger in the last 3 days.</p>'}
    <details class="cf-ev"><summary class="dim">What each trigger type measured with the original rule (no $${f(C.cap_usd || 20, 0)} cap; 2020–22, one per idea; validation where it was run)</summary>
      <div class="scroll"><table class="t yt"><tr><th>Type</th><th>Triggers confirmed</th><th>+$15 before −$13, after a $15 close</th><th>+$20 before −$13, after a $15 close</th><th>+$15 before −$13, entered at the trigger</th><th>Touch, stop ignored</th><th>Validation status</th></tr>${evRows}${rndRow}</table></div>
      <p class="note">Break-even at your $${f(C.op_cost, 2)} per oz: ${pct(100 * (be.T15 || 0), 1)} for +$15 before −$13, ${pct(100 * (be.T20 || 0), 1)} for +$20 (research cost model $${f((C.model_cost || [])[0], 2)}–${f((C.model_cost || [])[1], 2)}). A rate counts as validated only when a registered out-of-sample test passed: none has. These rates were measured before the $${f(C.cap_usd || 20, 0)} cap (amendment B24-CONFIRM-FWD-A1, 2026-11-10); the capped rule's history for engine signals is in research/CF_VALIDATION.md, and its live record starts with B24.</p>
    </details>
    ${recRows ? `<details class="cf-ev"><summary class="dim">Live record since ${tfmt(C.started_utc)} (descriptive, no verdict)</summary><div class="scroll"><table class="t yt"><tr><th>Type</th><th>Confirmed</th><th>+$15 before −$13</th><th>+$20 before −$13</th><th>Invalid / expired</th></tr>${recRows}</table></div></details>` : ""}
    ${C.events ? `<p class="${C.events.ok ? "note" : "warn"}">Event log (${esc(C.events.file || "")}, append-only, hash-chained): ${esc(C.events.why || "")}${C.events.ok ? "" : ". New events are not being recorded until it is repaired."}</p>` : ""}
    <p class="note">Rule: ${esc(C.rule || "")}. A touch never confirms: only a 15m close does, and a bar that touches −$13 and closes beyond counts as invalid. The direction is never reversed. Volume: the spot feed has none (COMEX order flow tested in B5: no information). Prices are the site's feed${S.mt5 ? " shifted by your MT5 offset" : ""}. Nothing here is sent to the phone.</p>`;
  el.querySelectorAll(".cf-risk").forEach((x) => { x.onchange = (e) => { const v = Number(e.target.value); S.cfRisk = v > 0 && v <= 5 ? v : 1; store.set("cf_risk", S.cfRisk); renderConfirm(); }; });
}

function renderPlanAlerts() {
  const el = $("#pa"), st = $("#pa-state"); if (!el) return;
  const A = S.index && S.index.alerts, P = A && A.plans;
  if (!P || !P.cfg) { el.innerHTML = `<span class="muted">Your plan appears here after the next engine run.</span>`; if (st) st.textContent = "—"; return; }
  const c = P.cfg, ch = A.channels || [], on = ch.length > 0;
  if (st) { st.textContent = on ? "phone ON" : "phone OFF"; st.className = "pill " + (on ? "bull" : "warn"); }
  const usd = (x) => (x < 0 ? "−$" : "+$") + Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: 0 });
  const liveOk = LIVE.px !== null && !LIVE.err && Date.now() - LIVE.t < 10 * 60000 && !marketClosed(new Date());
  const side = (d) => `<b class="${d === 1 ? "bull" : "bear"}">${d === 1 ? "BUY" : "SELL"}</b>`;
  const when = (p) => tfmt(p.t + (TF_SEC[p.tf] || 0));
  // When the phone alert went out and how far price had moved by then (+ = toward TP); LATE = 30%+ of the stop
  const lateMin = (p) => (p.t_alert - (p.t_dec || p.t + (TF_SEC[p.tf] || 0))) / 60;
  const alertNote = (p) => {
    if (!isNum(p.t_alert)) return "";
    const mv = isNum(p.move_alert) ? ` · ${p.move_alert >= 0 ? "+" : "−"}$${f(Math.abs(p.move_alert), 2)} ${p.move_alert >= 0 ? "toward TP" : "toward SL"}` : "";
    return `<div class="dim">alert +${Math.max(0, Math.round(lateMin(p)))} min${mv}${p.late ? ' <b class="warn">LATE</b>' : ""}</div>`;
  };
  const sent = [...(P.open || []), ...(P.recent || [])].filter((p) => isNum(p.t_alert)).map(lateMin).sort((a, b) => a - b);
  const med = sent.length ? (sent[Math.floor((sent.length - 1) / 2)] + sent[Math.ceil((sent.length - 1) / 2)]) / 2 : null;
  const delay = sent.length ? `median ${Math.round(med)} min after the bar close (last ${sent.length})` : "shown after the next alert";
  const dSl = c.lot > 0 ? c.sl_usd / (c.lot * 100) : null, dTp = c.lot > 0 ? c.tp_usd / (c.lot * 100) : null;
  const openRows = (P.open || []).slice().reverse().map((p) => {
    const lot = p.lot || c.lot;
    let now = `<span class="muted" title="live price unavailable">—</span>`;
    const two = isNum(p.tp2), stage2 = two && p.tp1_sent;          // two targets: TP1 on half, the rest to TP2, SL then at entry
    if (liveOk) {
      const pl = stage2 ? p.tp_usd / 2 + (LIVE.px - p.entry) * p.dir * lot * 50 : (LIVE.px - p.entry) * p.dir * lot * 100;
      const toTp = Math.max(((stage2 ? p.tp2 : p.tp) - LIVE.px) * p.dir, 0), toSl = Math.max((LIVE.px - (stage2 ? p.entry : p.sl)) * p.dir, 0);
      now = `<b class="${pl >= 0 ? "bull" : "bear"}">${usd(pl)}</b><div>${stage2 ? "TP2" : "TP"} in $${f(toTp, 2)} · ${stage2 ? "entry" : "SL"} in $${f(toSl, 2)}</div>`;
    }
    const tpCell = two ? `${px(p.tp)}<div>TP1 +$${f(p.tp_usd / 2, 0)} on half${stage2 ? ' · <b class="bull">hit</b>' : ""}</div>${px(p.tp2)}<div>TP2 +$${f(p.tp2_usd / 2, 0)} on half</div>`
      : `${px(p.tp)}<div>+$${f(p.tp_usd, 0)}</div>`;
    const slCell = stage2 ? `${px(p.entry)}<div>SL moved to entry</div>` : `${px(p.sl)}<div>−$${f(p.sl_usd, 0)}</div>`;
    return `<tr><td>${esc(p.tf)} ${side(p.dir)}<div>${when(p)}</div>${alertNote(p)}</td><td>${px(p.entry)}</td><td>${slCell}</td><td>${tpCell}</td><td>${now}</td></tr>`;
  }).join("");
  const tpRes = (p) => !p.tp2_result ? `TP hit ${usd(p.tp_usd)} (profit)`
    : p.tp2_result === "TP2" ? `TP1 + TP2 hit ${usd(p.tp_usd / 2 + p.tp2_usd / 2)} (profit)`
    : p.tp2_result === "BE" ? `TP1 hit, rest closed at entry ${usd(p.tp_usd / 2)}` : `TP1 hit ${usd(p.tp_usd / 2)}; rest not closed in 3 days`;
  const RES = { TP: ["bull", tpRes], SL: ["bear", (p) => `SL hit ${usd(-p.sl_usd)}`],
                BOTH: ["warn", () => "TP and SL in one bar · counted as SL"], EXPIRED: ["", () => "no TP or SL in 3 days"] };
  const doneRows = (P.recent || []).slice(0, 12).map((p) => {
    const r = RES[p.result] || ["", () => esc(p.result)];
    return `<tr><td>${esc(p.tf)} ${side(p.dir)}<div>${when(p)}</div></td><td>${px(p.entry)}</td><td colspan="2"><b class="${r[0]}">${r[1](p)}</b></td><td>${tfmt(p.t_res)}</td></tr>`;
  }).join("");
  // Liquidity alerts (quantum/notify.py): NEAR a pool, GRAB (swept, closed back), BREAK (closed beyond); info only
  const L = A.liquidity || {}, HI = ["PDH", "PWH", "PMH", "EQH"];
  const KIND = { GRAB: ["warn", "Grab", "swept, closed back"], BREAK: ["", "Break", "closed beyond"], NEAR: ["dim", "Near", "price close to it"] };
  const liqRows = (L.recent || []).slice(0, 10).map((r) => {
    const k = KIND[r.kind] || ["", esc(r.kind), ""], hi = HI.includes(r.name);
    const what = r.kind === "NEAR" ? `price ${px(r.price)} · $${f(r.dist, 2)} away`
      : r.kind === "GRAB" ? `${hi ? "high" : "low"} ${px(r.wick)} · close ${px(r.close)}` : `close ${px(r.close)}`;
    return `<tr><td>${tfmt(r.t)}<div>${esc(r.tf || "live price")}</div></td><td><b class="${k[0]}">${k[1]}</b><div>${k[2]}</div></td>
      <td>${esc(r.name)} ${px(r.px)}<div>${hi ? "buy-side" : "sell-side"}</div></td><td>${what}</td></tr>`;
  }).join("");
  // B9-GRAB-FWD (research/registrations/B9-GRAB-FWD.json): the registered live test of the liquidity GRAB, +$13 / -$13
  const G = A.grab_test;
  const grabHtml = (() => {
    if (!G) return "";
    const C = G.counts || {}, v = G.verdict && G.verdict.verdict;
    const pill = v === "PROVEN" ? "bull" : v === "NOT PROVEN" ? "bear" : "warn";
    const pools = (x) => (x.pools || []).map((nm, i) => `${esc(nm)} ${px((x.levels || [])[i])}`).join(" + ");
    const liveOk2 = LIVE.px !== null && !LIVE.err && Date.now() - LIVE.t < 10 * 60000 && !marketClosed(new Date());
    const oRows = (G.open || []).slice().reverse().map((x) => {
      const pl = liveOk2 ? (LIVE.px - x.entry) * x.dir * 50 : null;
      return `<tr><td>#${x.id} ${esc(x.tf)} ${side(x.dir)}<div>${tfmt(x.t_close)}</div></td><td>${pools(x)}</td><td>${px(x.entry)}</td>
        <td>${px(x.tp)} / ${px(x.sl)}</td><td>${isNum(pl) ? `<b class="${pl >= 0 ? "bull" : "bear"}">${usd(pl)}</b>` : "—"}</td></tr>`;
    }).join("");
    const RS = { TP: ["bull", "TP +$650"], SL: ["bear", "SL −$650"], NONE: ["", "no TP or SL in a day (not counted)"], GAP: ["", "data gap (not counted)"] };
    const rRows = (G.recent || []).slice(0, 10).map((x) => {
      const r = RS[x.status] || ["", esc(x.status)];
      return `<tr><td>#${x.id} ${esc(x.tf)} ${side(x.dir)}<div>${tfmt(x.t_close)}</div></td><td>${pools(x)}</td><td>${px(x.entry)}</td><td><b class="${r[0]}">${r[1]}</b></td></tr>`;
    }).join("");
    const rate = isNum(G.rate) ? `${pct(100 * G.rate, 1)} of ${G.n}${G.wilson ? ` <span class="dim">(95% ${pct(100 * G.wilson[0])}–${pct(100 * G.wilson[1])})</span>` : ""}` : "no result yet";
    return `<h4>GRAB forward test (registered ${esc(G.id)})</h4>
      <div class="kv"><div>Status</div><div><span class="pill ${pill}">${esc(v || "COLLECTING")}</span> ${esc(String(G.status || "").replace(/^COLLECTING: /, ""))}</div>
        <div>Reached +$13 first</div><div>${rate}</div>
        <div>Break-even</div><div>${pct(100 * G.break_even, 1)}</div>
        <div>Counted</div><div>${C.TP || 0} TP · ${C.SL || 0} SL · not counted: ${C.NONE || 0} no result, ${C.GAP || 0} gap · open ${C.OPEN || 0}</div>
        <div>Verdict checks</div><div>at ${esc((G.looks || []).join(", "))} results only · deadline ${esc(G.deadline)}</div>
        <div>Started</div><div>${isNum(G.started_utc) ? tfmt(G.started_utc) : "—"}</div></div>
      ${oRows ? `<div class="scroll"><table class="yt"><tr><th>Test</th><th>Pool swept</th><th>Entry</th><th>TP / SL</th><th>Now (0.5 lot)</th></tr>${oRows}</table></div>` : ""}
      ${rRows ? `<div class="scroll"><table class="yt"><tr><th>Test</th><th>Pool swept</th><th>Entry</th><th>Result</th></tr>${rRows}</table></div>` : ""}
      <p class="muted pa-note">Every liquidity GRAB on 15m / 30m / 1h / 4h (once per pool per day): BUY after a low is swept, SELL after a high,
        from the bar's close, +$13 / −$13 on 5-minute bars for one trading day. Rules fixed before any data
        (research/registrations/B9-GRAB-FWD.json). It is not a proven signal until the verdict says PROVEN; NOT PROVEN means not confirmed.</p>`;
  })();
  // B15e-ENGINE-FWD (Amendment I, research/registrations/B15e-ENGINE-FWD.json): the engine's signal alerts, TP1 +$13 before
  // SL -$13; B15d (ended at Amendment I), B15c (ended at Amendment H), B15b (ended at Amendment G) and B15 (ended at
  // Amendment F) keep their final records, shown apart
  const engCard = (E) => {
    if (!E) return "";
    const ended = isNum(E.ended_utc);
    const v = E.verdict && E.verdict.verdict, pill = v === "PROVEN" ? "bull" : v === "NOT PROVEN" ? "bear" : ended ? "" : "warn";
    const rate = isNum(E.rate) ? `${pct(100 * E.rate, 1)} of ${E.n}${E.wilson ? ` <span class="dim">(95% ${pct(100 * E.wilson[0])}–${pct(100 * E.wilson[1])})</span>` : ""}` : "no result yet";
    const tfs = Object.entries(E.by_tf || {}).map(([k, g]) => `${esc(k)} ${g.tp}/${g.n}`).join(" · ") || "—";
    const chk = (E.checks || []).map((c) => `${c.n}: ${c.tp}/${c.n} ${c.proven ? "✓" : "✗"}`).join(" · ") || "none yet";
    const t2 = E.tp2 && E.tp2.of_tp1 ? `${E.tp2.hit} of ${E.tp2.of_tp1} TP1 winners went on to TP2` : "—";
    const reg = esc(E.registration || "research/registrations/B15-ENGINE-FWD.json");
    const by = esc(E.ended_by || "Amendment F"), nxt = esc(E.next_id || "B15b");
    return `<h4>${ended ? `Engine signal test before ${by}, ended` : "Engine signal test"} (registered ${esc(E.id)})</h4>
      <div class="kv"><div>Status</div><div><span class="pill ${pill}">${esc(v || (ended ? "ENDED" : "COLLECTING"))}</span> ${esc(String(E.status || "").replace(/^(COLLECTING|ENDED[^:]*): /, ""))}</div>
        <div>TP1 +$13 before SL −$13</div><div>${rate}</div>
        <div>Break-even</div><div>${pct(100 * E.break_even, 1)}</div>
        <div>By timeframe</div><div>${tfs}</div>
        <div>TP2 +$20 after TP1</div><div>${t2}</div>
        <div>Counted</div><div>${E.tp || 0} TP1 · ${E.sl || 0} SL · open ${E.open || 0} · not counted: ${E.expired || 0} expired, ${E.excluded || 0} other sizes</div>
        <div>Verdict checks</div><div>${esc(chk)} <span class="dim">(only at ${esc((E.looks || []).join(", "))} results; deadline ${esc(E.deadline)})</span></div>
        <div>Started</div><div>${isNum(E.started_utc) ? tfmt(E.started_utc) : "—"}</div>${ended ? `
        <div>Ended</div><div>${tfmt(E.ended_utc)} <span class="dim">(the amended engine's first run; signals from then on are ${nxt}'s)</span></div>` : ""}</div>
      <p class="muted pa-note">${ended
        ? `This test measured the engine before ${by}. It stopped taking signals when the amended engine started; signals sent before then still resolve here. ${(E.checks || []).length ? "It is" : "It ended before its first check, so it has no verdict, and it is"} never pooled with ${nxt}.`
        : `Every engine signal alert that opens a plan (15m / 30m / 1h / 4h; repeats excluded), scored from the signal's close:
        did price reach +$13 before −$13? Rules fixed before any result (${reg}). PROVEN needs the 95% range above
        break-even at a check; until then the signals are unproven, however the running rate looks.`}</p>`;
  };
  const engHtml = engCard(A.engine_test_e) + engCard(A.engine_test_d) + engCard(A.engine_test_c) + engCard(A.engine_test_b) + engCard(A.engine_test) + shadowCard(A.shadow);
  // SETUP alerts (operator's level rules, research/registrations/B16.json): sweeps / breakouts of PD/PW/PM/today/4h/1h levels
  const SU = A.setups;
  const setHtml = (() => {
    if (!SU || !SU.on) return "";
    const NM = { PDH: "prev day high", PDL: "prev day low", PWH: "prev week high", PWL: "prev week low", PMH: "prev month high",
                 PML: "prev month low", TDH: "today's high", TDL: "today's low", "4HH": "last 4h high", "4HL": "last 4h low",
                 "1HH": "last 1h high", "1HL": "last 1h low" };
    const lv = (x) => (x.levels || []).map((a) => `${esc(NM[a[0]] || a[0])} ${px(a[1])}`).join(" + ");
    const hist = (k) => { const h = (SU.hist || {})[k]; return h ? `${pct(100 * h[0], 1)} of ${Number(h[1]).toLocaleString("en-US")} (random ${pct(100 * h[2], 1)}): ${esc(h[3])}` : "—"; };
    const liveT = (k) => { const g = (SU.live || {})[k]; return g && g[0] ? `${g[1]} of ${g[0]} (${pct(100 * g[1] / g[0])})` : "none decided yet"; };
    const RS = { TP: ["bull", "+$15 first"], SL: ["bear", "SL −$13 first"], BOTH: ["warn", "both in one bar · SL"], EXPIRED: ["", "no result in a day"] };
    const star = (x) => x.confirmed ? ' <b class="bull">all 4</b>' : "";
    const oRows = (SU.open || []).slice().reverse().map((x) => `<tr><td>#${x.id} ${esc(x.kind === "SWEEP" ? "Sweep" : x.kind === "4H BREAKOUT" ? "4h breakout" : "Breakout")} ${side(x.dir)}${star(x)}<div>${tfmt(x.t_dec)}</div></td>
      <td>${lv(x)}<div>${esc((x.zones || []).join(", "))}</div></td><td>${px(x.entry)}</td><td>${px(x.tp)} / ${px(x.sl)}</td></tr>`).join("");
    const rRows = (SU.recent || []).slice(0, 10).map((x) => { const r = RS[x.result] || ["", esc(x.result)];
      return `<tr><td>#${x.id} ${esc(x.kind === "SWEEP" ? "Sweep" : x.kind === "4H BREAKOUT" ? "4h breakout" : "Breakout")} ${side(x.dir)}${star(x)}<div>${tfmt(x.t_dec)}</div></td><td>${lv(x)}</td><td>${px(x.entry)}</td><td><b class="${r[0]}">${r[1]}</b></td></tr>`; }).join("");
    const hc = SU.hist_confirmed, h4h = SU.hist_4h;
    const h4r = h4h ? `${pct(100 * h4h[0], 1)} of ${Number(h4h[1]).toLocaleString("en-US")} (random ${pct(100 * h4h[2], 1)}): ${esc(h4h[3])}` : "—";
    const conf = hc ? `${pct(100 * hc[0], 1)} of ${Number(hc[1]).toLocaleString("en-US")} (random ${pct(100 * hc[2], 1)}): ${esc(hc[3])}` : "—";
    return `<h4>Setups from your rules (sweeps and breakouts)</h4>
      <div class="kv"><div>Phone</div><div>${SU.sixty ? "website only: setups are below 60% (operator, 2026-11-06: alerts above 60% only)" : SU.quality ? "<b>quality mode</b>: 15m setups and 4h candle breakouts, each only with all 4 confirmations (beyond a day/week/month level, trend 3 of 3, engine bias, London/NY)" : "every setup"}</div>
        <div>3-year record: 4h breakout + all 4</div><div>${h4r}</div>
        <div>Live: 4h breakout + all 4</div><div>${liveT("4H CONFIRMED")}</div>
        <div>3-year record: 15m setups + all 4</div><div>${conf}</div>
        <div>Live: all 4 confirmations</div><div>${liveT("CONFIRMED")}</div>
        <div>3-year record: sweeps</div><div>${hist("SWEEP")}</div>
        <div>3-year record: breakouts</div><div>${hist("BREAKOUT")}</div>
        <div>Live: sweeps +$15 first</div><div>${liveT("SWEEP")}</div>
        <div>Live: breakouts +$15 first</div><div>${liveT("BREAKOUT")}</div>
        <div>Since</div><div>${isNum(SU.started_utc) ? tfmt(SU.started_utc) : "—"}</div></div>
      ${oRows ? `<div class="scroll"><table class="yt"><tr><th>Setup</th><th>Level · zone</th><th>Entry</th><th>+$15 / SL</th></tr>${oRows}</table></div>` : ""}
      ${rRows ? `<div class="scroll"><table class="yt"><tr><th>Setup</th><th>Level</th><th>Entry</th><th>Result</th></tr>${rRows}</table></div>` : ""}
      <p class="muted pa-note">Your rules, applied strictly on 15m bars: a sweep of a previous day / week / month, today's, last-4h or last-1h high or low that closes back,
        at an order block, the value-area edge or the POC; or a close beyond such a level outside the value area. Each is scored +$15 before −$13.
        Tested on 2020–22 (research/registrations/B16.json): neither beat random entries. With all four confirmations (B17) 51.6% of 184 against 46.3% random:
        better, but not proven (p 0.07). Your 4h candle breakout with all four (B18): 45.8% of 319 against 46.2% random. Information, not a confirmed signal.</p>`;
  })();
  // Part A (2026-11-05): one idea, one alert -- same-direction signals within 4 h and $15 of an open plan open no plan
  const RP = P.repeats || [], RR = P.repeat_rule || {};
  const repRows = RP.slice(0, 6).map((r) => `<tr><td>${esc(r.tf)} ${side(r.dir)}<div>${tfmt(r.t_dec)}</div></td><td>${px(r.entry)}</td>
    <td colspan="2">REPEAT of #${esc(r.of_id ?? "?")} <span class="dim">(${esc(r.of_tf)} from ${px(r.of_entry)})</span></td></tr>`).join("");
  const repHtml = repRows ? `<h4>Repeats: same idea, no new plan</h4><div class="scroll"><table class="yt"><tr><th>Signal</th><th>Entry</th><th colspan="2">Same idea as</th></tr>${repRows}</table></div>
    <p class="muted pa-note">A signal in the same direction within ${isNum(RR.sec) ? Math.round(RR.sec / 3600) : 4} hours and $${isNum(RR.usd) ? f(RR.usd, 0) : 15} of an open plan, on any timeframe, is the same idea: one trade, not several.</p>` : "";
  // Part A2: trend-change warnings (same-direction PDH / PWH or PDL / PWL breaks on 2+ timeframes against the engine)
  const TW = (A.turn_log || []).slice(0, 5).map((w) => `<tr><td>${tfmt(w.t)}</td><td><b class="${w.dir === 1 ? "bull" : "bear"}">${w.dir === 1 ? "Broke up" : "Broke down"}</b><div>${esc((w.tfs || []).join(", "))}</div></td>
    <td>${esc(w.pools || "")}</td><td>${w.blocked >= 2 ? `engine gate blocks ${w.dir === 1 ? "BUYs" : "SELLs"} (${w.blocked} TFs)` : ""}${w.opposite_signals ? `${w.blocked >= 2 ? " · " : ""}${w.opposite_signals} opposite signal(s) today` : ""}</td></tr>`).join("");
  const twHtml = TW ? `<h4>Trend-change warnings</h4><div class="scroll"><table class="yt"><tr><th>Time</th><th>Move</th><th>Levels</th><th>Against</th></tr>${TW}</table></div>
    <p class="muted pa-note">Price closed beyond a previous day / week high or low on 2+ timeframes while the engine's slow higher-timeframe gate (or today's signals) pointed the other way. Information, not a trade signal.</p>` : "";
  const T = P.tally || {}, tp = T.TP || 0, sl = (T.SL || 0) + (T.BOTH || 0), n = tp + sl;
  const rec = n ? `Your plan so far: <b>${tp}</b> TP · <b>${sl}</b> SL = <b>${pct(100 * tp / n)}</b> TP first (n ${n}; expected about ${pct(100 * P.tp_first)})` : "No closed plans yet.";
  // this card is redrawn on live ticks (open plans' P/L): keep the "phone alert, as sent" blocks the reader has opened
  const openK = new Set([...el.querySelectorAll("details[open][data-k]")].map((d) => d.dataset.k));
  el.innerHTML = `${c1Card(A.c1)}${entryIntelCard(A.entry_intel)}${breakoutsCard(A.breakouts)}${sweepsCard(A.sweeps)}${zonesCard(A.zones)}
    <h4>Your plan</h4>
    <div class="kv"><div>Plan</div><div>${f(c.lot, 2)} lot · −$${f(c.sl_usd, 0)} / +$${f(c.tp_usd, 0)}${c.tp2_usd ? ` · two targets: TP1 +$${f(c.tp_usd / 2, 0)} on half, then SL to entry, TP2 +$${f(c.tp2_usd / 2, 0)} on the rest` : ""}</div>
      <div>TP hit first</div><div>about ${pct(100 * P.tp_first)}</div>
      <div>Break-even after costs</div><div>${pct(100 * P.break_even)}${isNum(P.cost_oz) ? ` at your $${f(P.cost_oz, 2)}/oz cost` : ""}${P.break_even_model && P.cost_model_oz ? ` · ${pct(100 * P.break_even_model[0])}–${pct(100 * P.break_even_model[1])} at the research cost model ($${f(P.cost_model_oz[0], 2)}–${f(P.cost_model_oz[1], 2)}/oz) · <span class="warn">neither broker-verified</span>` : ""}</div>
      <div>Phone alerts</div><div class="${on ? "bull" : "warn"}">${on ? "ON via " + esc(ch.join(", ")) : "OFF · add the NTFY_TOPIC secret"}</div>
      <div>Signals alerted</div><div>${P.mode === "sixty" ? `<b>phone: ${esc((P.phone_tfs || []).join(", ") || "none")} only</b> (chosen on 64% of 70 and 61% of 44 counted per signal; counted once per trade idea 52% of 23 and 46% of 24: no stream is above 60%, none proven) · tracked: ${esc((P.tfs || []).join(", ") || "—")}` : esc((P.tfs || []).join(", ") || "—")}</div>
      <div>On MT5</div><div>SL ${isNum(dSl) ? "$" + f(dSl, 2) : "—"} and TP ${isNum(dTp) ? "$" + f(dTp, 2) : "—"}${c.tp2_usd && c.lot > 0 ? ` (TP2 $${f(c.tp2_usd / (c.lot * 100), 2)} on the second half)` : ""} from <b>your fill</b>: right at any broker price</div>
      <div>Alert delay</div><div>${delay}</div>
      <div>Liquidity alerts</div><div>${L.on === false ? "OFF" : L.on ? `ON · near = within $${f(L.near_usd, 2)} · grab / break once per pool per day` : "—"}</div></div>
    <p class="muted pa-note">Same plan as the phone alerts: every engine signal gets your SL and TP; a second alert says which was hit first.
      "TP hit first" is set by the SL / TP sizes, measured on 139,754 real entries; no signal tested (561 trials) beats it. Display only: the engine is unchanged.</p>
    <p class="muted pa-note">Your broker's prices differ from this site's feed, so the prices here are a reference: place SL and TP as distances from your own MT5 fill.
      An alert marked LATE (price already moved ${pct(100 * (isNum(P.late_frac) ? P.late_frac : 0.3))} of the stop) is stale: skip it. Pick "MT5 server" under Time to match the MT5 chart's candle times.</p>
    <p class="pa-note">${rec}</p>
    ${openRows ? `<h4>Open (${(P.open || []).length})</h4><div class="scroll"><table class="yt"><tr><th>Signal</th><th>Entry</th><th>SL</th><th>TP</th><th>Now</th></tr>${openRows}</table></div>` : `<p class="muted pa-note">No open plan right now.</p>`}
    ${repHtml}
    ${doneRows ? `<h4>Results</h4><div class="scroll"><table class="yt"><tr><th>Signal</th><th>Entry</th><th colspan="2">Result</th><th>Closed bar</th></tr>${doneRows}</table></div>` : ""}
    ${L.on ? `<h4>Liquidity alerts</h4>${liqRows ? `<div class="scroll"><table class="yt"><tr><th>Time</th><th>Event</th><th>Pool</th><th>Detail</th></tr>${liqRows}</table></div>` : `<p class="muted pa-note">No liquidity alert yet.</p>`}
      <p class="muted pa-note">Pools: previous day / week / month high and low (PDH … PML) and equal highs / lows. Information, not trade signals: sweeps and breaks were tested on 2020–2022 data (B2, B3) and did not beat break-even.</p>` : ""}
    ${twHtml}
    ${setHtml}
    ${engHtml}
    ${grabHtml}
    ${validationHtml(P.validation)}`;
  el.querySelectorAll("button[data-vp]").forEach((b) => { b.onclick = () => { S.vp = b.dataset.vp; store.set("vp", S.vp); renderPlanAlerts(); }; });
  el.querySelectorAll("details[data-k]").forEach((d) => { if (openK.has(d.dataset.k)) d.open = true; });
}
/* Validation: how the market answered the alerted signals, today / this week / all time (quantum/notify.py summarize).
   A group is called WEAK or STRONG only with 30+ results and a 95% interval that excludes break-even. */
function validationHtml(V) {
  if (!V) return "";
  const per = { today: ["Today", V.today, V.open_today], this_week: ["This week", V.this_week, V.open_week], all: ["All time", V.all, null] };
  const k = per[S.vp] ? S.vp : "this_week", [lab, sm, open] = per[k];
  const btn = Object.entries(per).map(([key, [l]]) => `<button data-vp="${key}" class="${key === k ? "active" : ""}">${l}</button>`).join("");
  const money = (x) => (!isNum(x) ? "—" : Math.abs(x) < 0.5 ? "$0" : (x < 0 ? "−$" : "+$") + Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: 0 }));
  const p100 = (x) => (isNum(x) ? pct(100 * x) : "—");
  const head = sm && sm.n ? `
    <div class="kv"><div>TP hit first</div><div><b class="${sm.rate >= sm.break_even ? "bull" : "bear"}">${sm.tp} / ${sm.n} = ${p100(sm.rate)}</b> <span class="muted">(95% range ${p100(sm.wilson[0])}–${p100(sm.wilson[1])})</span></div>
      <div>Your target</div><div>90% <span class="${sm.rate >= 0.9 ? "bull" : "bear"}">(${fs(100 * (sm.rate - 0.9), 0)} points)</span></div>
      <div>Expected from SL / TP sizes</div><div>${p100(sm.expected)}</div>
      <div>Break-even after costs</div><div>${p100(sm.break_even)}</div>
      <div>Net at your plan</div><div class="${sm.net_usd >= 0 ? "bull" : "bear"}">${money(sm.net_usd)}</div>
      <div>Near misses (SL after 80% of the way to TP)</div><div>${sm.near_misses} of ${sm.sl}</div>
      <div>Average move for / against</div><div>${money(sm.avg_mfe_usd)} / ${money(-sm.avg_mae_usd)}</div>
      ${open ? `<div>Still open</div><div>${open}</div>` : ""}</div>` : `<p class="muted pa-note">No signal closed ${k === "all" ? "yet" : "in this period"}${open ? ` (${open} still open)` : ""}.</p>`;
  const DIMS = { timeframe: "Timeframe", session: "Session (UTC)", side: "Side", weekday: "Day" };
  const tables = sm && sm.n ? Object.entries(DIMS).map(([dim, nm]) => {
    const g = (sm.by || {})[dim] || {};
    const rows = Object.entries(g).map(([key, x]) => `<tr><td>${esc(key)}</td><td>${x.tp} / ${x.n}</td><td class="${x.rate >= sm.break_even ? "bull" : "bear"}">${p100(x.rate)}</td><td>${x.flag ? `<b class="${x.flag === "WEAK" ? "bear" : "bull"}">${x.flag}</b>` : `<span class="muted">${x.n < 30 ? "n < 30" : "unclear"}</span>`}</td></tr>`).join("");
    return rows ? `<table class="yt"><tr><th>${nm}</th><th>TP / n</th><th>Rate</th><th>Verdict</th></tr>${rows}</table>` : "";
  }).join("") : "";
  const adv = (sm && sm.advice ? sm.advice : []).map((x) => `<li class="${/^WEAK/.test(x) ? "bear" : /^STRONG/.test(x) ? "bull" : ""}">${esc(x)}</li>`).join("");
  return `<h4>Validation <span class="dim">· how the market answered every alert (New York day, 17:00 close)</span></h4>
    <div class="seg" role="tablist">${btn}</div>
    ${head}
    ${adv ? `<ul class="pa-adv">${adv}</ul>` : ""}
    ${tables ? `<div class="scroll pa-by">${tables}</div>` : ""}
    <p class="muted pa-note">A daily report reaches your phone after the New York close and a weekly one after Friday's close.
      A group is marked WEAK or STRONG only with 30+ results and a 95% range clear of break-even; smaller samples are mostly luck.</p>`;
}
/* ---------- the terminal band at the top (site/bbg.js; mandate 2026-11-28, Parts 18-19). DISPLAY ONLY ----------
   QBbg.model lays out the published payloads; it is handed this file's own helpers (freshness, the live quote, the
   RECORD verdict, the WAIT wording, the trend-vote wording, the MT5 offset), so nothing is computed twice. No
   execution ledger is published yet (mandate Part 14), so section I says UNAVAILABLE rather than guess. */
function renderBbg() {
  const el = $("#bbg"); if (!el || !window.QBbg) return;
  const lp = S.data ? livePrice() : null;
  const x = { nowMs: Date.now(), closed: marketClosed(new Date()), fresh: freshness(),
    live: lp !== null ? { px: lp, t: LIVE.t, src: LIVE.src === "stream" && streaming() ? "relay tick stream" : "gold-api.com" } : null,
    verdict: recordVerdict, why: whyPlain, htfDir, px, tfmt, ago,
    news: window.QCosts && S.data && S.data.news ? QCosts.newsState(S.data.news, Date.now() / 1000) : null,
    mt5: S.mt5feed || null, spec: S.spec || null, specOk: !!(S.spec && window.QCosts && QCosts.specValidate(S.spec).ok), account: S.account, ledger: null };
  if (S.bbOpen === undefined) { try { S.bbOpen = localStorage.getItem("bbg-open") === "1"; } catch (e) { S.bbOpen = false; } }
  el.innerHTML = QBbg.render(QBbg.model(S.data, S.index, x), { open: S.bbOpen });   // one thin line unless Details is open
  S.bbT = Date.now();
}
document.addEventListener("click", (e) => {
  const b = e.target && e.target.closest ? e.target.closest("#bbg .bbg-more") : null;
  if (!b) return;
  S.bbOpen = !S.bbOpen;
  try { localStorage.setItem("bbg-open", S.bbOpen ? "1" : "0"); } catch (e2) { /* private mode: the choice lasts this visit */ }
  try { renderBbg(); } catch (e3) { console.error(e3); }
});
setInterval(() => { try { renderBbg(); } catch (e) { console.error(e); } }, 15000);   // ages, the market clock, a late MT5 file
function renderAll() {
  renderHeader(); renderSide(); renderChart();
  const safe = (fn) => { try { fn(); } catch (e) { console.error(e); } };
  safe(renderBbg); safe(renderDash); safe(renderPlanStrip);
  safe(renderPlanAlerts); safe(renderConfirm); safe(renderBrief); safe(renderH5); safe(renderH6); safe(renderGoldArrows); safe(renderRPanel); safe(renderStrip); safe(renderH2); safe(renderH3); safe(renderOverview); safe(renderEvents); safe(renderReference); safe(renderMt5); safe(renderGuard); safe(renderLive); safe(renderMacro); safe(renderLiquidity); safe(renderAnalog); safe(renderBacktest); safe(renderDiagnostics); renderMethod();
  showTab(S.tab);
}
load();
