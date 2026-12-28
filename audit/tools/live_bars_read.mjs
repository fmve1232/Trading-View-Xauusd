// The 5-minute candles of the live OANDA stream and of the operator's cTrader demo feed, read the way any viewer gets them: this opens
// the public website in a browser and takes the cloud footprint (fpc) and the cTrader candles (fpt) from the relay's hello. Read only, no
// key. The file holds vendor prices: keep it outside the repository.
// Usage: node audit/tools/live_bars_read.mjs <site url> <out.json>   (needs playwright; the feed-side-by-side workflow)
import { writeFileSync } from "node:fs";
const { chromium } = await import("playwright");
const b = await chromium.launch(process.env.CI ? { channel: "chrome" } : {});
try {
  const page = await b.newPage();
  const hello = new Promise((ok, no) => {
    setTimeout(() => no(new Error("no hello from the relay within 60 s")), 60000);
    page.on("websocket", (ws) => ws.on("framereceived", ({ payload }) => { try { const m = JSON.parse(String(payload)); if (m.type === "hello") ok(m); } catch { /* not JSON */ } }));
  });
  await page.goto(process.argv[2], { waitUntil: "domcontentloaded" });
  const m = await hello, pick = (s) => ((s || {}).bars || []).map((x) => ({ t: x.t, o: x.o, h: x.h, l: x.l, c: x.c }));
  const out = { oanda: pick(m.fpc), ctrader: pick(m.fpt) };
  writeFileSync(process.argv[3], JSON.stringify(out));
  console.error(`${out.oanda.length} OANDA and ${out.ctrader.length} cTrader candles`);
} finally { await b.close(); }
