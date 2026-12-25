// The spread of the operator's own MT5 account, read the way any viewer sees it: this opens the public website in a browser
// and takes the tick footprint the page receives from the relay (operator 2026-12-23: "you can get the data. MT5 tick is live
// with website"; audit gap GA-04). Read only. It sends nothing, uses no key, and writes aggregates only: no price, no account
// field. Usage: node audit/tools/broker_spread_read.mjs <site url> <out.json>   (needs playwright; the `broker-spread` workflow)
import { writeFileSync } from "node:fs";

// 5-minute candles {t, n, sp} -> per UTC hour: candles, ticks, tick-weighted mean spread, and quantiles of the candles' averages
export function byHour(bars) {
  const h = new Map();
  for (const b of bars) {
    if (!(b.sp > 0) || !(b.n > 0)) continue;
    const k = new Date(b.t * 1000).toISOString().slice(0, 13) + ":00Z";
    if (!h.has(k)) h.set(k, []);
    h.get(k).push(b);
  }
  const q = (a, p) => { const s = [...a].sort((x, y) => x - y), i = (s.length - 1) * p, lo = Math.floor(i); return s[lo] + (s[Math.min(lo + 1, s.length - 1)] - s[lo]) * (i - lo); };
  const r = (x) => Math.round(x * 1000) / 1000;
  return [...h].sort().map(([hour, a]) => {
    const n = a.reduce((s, b) => s + b.n, 0), sp = a.map((b) => b.sp);
    return { hour, candles: a.length, ticks: n, mean: r(a.reduce((s, b) => s + b.sp * b.n, 0) / n), min: r(Math.min(...sp)), p50: r(q(sp, 0.5)), p90: r(q(sp, 0.9)), max: r(Math.max(...sp)),
      max_at: new Date(a.reduce((m, b) => (b.sp > m.sp ? b : m)).t * 1000).toISOString().slice(11, 16) };
  });
}

export function summary(hello, now = Date.now()) {
  const part = (f) => ({ symbol: (f && f.meta && f.meta.sym) || null, server_offset_h: f && f.meta && Number.isFinite(f.meta.off) ? f.meta.off / 3600 : null, distinct_spreads: new Set(((f && f.bars) || []).map((b) => b.sp)).size, candles: f && f.bars ? f.bars.length : 0, last_received: f && f.meta && f.meta.seen ? new Date(f.meta.seen).toISOString() : null, hours: byHour((f && f.bars) || []) });
  const c = (hello.fpt && hello.fpt.meta) || null;             // the relay's own words on the cTrader feed; it holds no key and no account
  const ct = c && { configured: c.configured, status: c.status, error: c.error || null, symbol: c.symbol || null, market_open: c.market_open };
  return { v: 1, read_utc: new Date(now).toISOString(), mt5: part(hello.fp), ctrader: { ...part(hello.fpt), feed: ct } };
}

async function main(url, out) {
  const { chromium } = await import("playwright");
  const b = await chromium.launch(process.env.CI ? { channel: "chrome" } : {});
  try {
    const page = await b.newPage();
    const hello = new Promise((ok, no) => {
      setTimeout(() => no(new Error("the page received no hello from the relay within 60 s")), 60000);
      page.on("websocket", (ws) => ws.on("framereceived", ({ payload }) => {
        try { const m = JSON.parse(String(payload)); if (m.type === "hello") ok(m); } catch { /* not JSON */ }
      }));
    });
    await page.goto(url, { waitUntil: "domcontentloaded" });
    const s = summary(await hello);
    writeFileSync(out, JSON.stringify(s, null, 1) + "\n");
    console.log(`cTrader feed: ${JSON.stringify(s.ctrader.feed)}`);
    for (const k of ["mt5", "ctrader"]) {
      console.log(`${k}: symbol ${s[k].symbol}, server time UTC+${s[k].server_offset_h}, ${s[k].candles} candles, ${s[k].distinct_spreads} different average spreads, last received ${s[k].last_received}`);
      for (const x of s[k].hours) console.log(`  ${x.hour}  candles ${x.candles}  ticks ${x.ticks}  spread mean ${x.mean}  median ${x.p50}  p90 ${x.p90}  max ${x.max} at ${x.max_at}`);
    }
  } finally { await b.close(); }
}
if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split("/").pop())) await main(process.argv[2], process.argv[3]);
