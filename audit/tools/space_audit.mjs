// Space audit of the website (operator 2026-12-15: "conduct the audit of all the website to optimize the spaces"):
// for each major block, the share of its area covered by content (text runs, canvases, svg, images, form controls),
// measured on a 4 px grid, and the tallest fully empty horizontal band and widest empty vertical strip inside it.
// Serve a copy of site/ with a data/ folder, then: node audit/tools/space_audit.mjs <port> <out.json> <shot.png> [width] [query]
// The clock is set to 2026-12-02 22:31 UTC to match the data copy used on 2026-12-15; change it for other data.
import { createRequire } from "node:module"; const { chromium } = createRequire(import.meta.url)("playwright");
import fs from "node:fs";
const [port, out, shot, width = "1600", query = ""] = process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: Number(width), height: 1000 }, deviceScaleFactor: 1 });
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
await page.clock.install({ time: new Date("2026-12-02T22:31:00Z") });
await page.addInitScript(() => {
  window.WebSocket = class { constructor() { setTimeout(() => { this.onopen && this.onopen();
    this.onmessage && this.onmessage({ data: JSON.stringify({ type: "hello", symbol: "OANDA:XAU_USD", status: "live", last: null, macro: {}, mhist: {}, bars: [] }) }); }, 200); }
    send() {} close() {} };
});
await page.goto(`http://127.0.0.1:${port}/${query}`, { waitUntil: "load" });
await page.clock.runFor(4000);
await page.waitForTimeout(2500);
await page.clock.runFor(2000);
const res = await page.evaluate(() => {
  const SEL = [
    ["header", "header.top"], ["banners", "#banners"], ["dashboard", ".tvdash"], ["chart pane", "#tv-pane"], ["chart", "#chart"],
    ["sub pane (scores)", "#subchart"], ["footprint strip", "#fpstrip"], ["right panel", "#rpanel"], ["rp: watchlist+details", "#rp-top"],
    ["rp: market brief", "#brief"], ["rp: gold sentiment", ".rp-gsw"],
  ];
  const blocks = [];
  for (const [n, s] of SEL) { const e = document.querySelector(s); if (e) blocks.push([n, e]); }
  document.querySelectorAll(".layout .main-col > *, .layout .side-col > *, .layout > *:not(.main-col):not(.side-col), main > section, .below > *, .card").forEach((e) => {
    if (blocks.some(([, x]) => x === e)) return;
    const h = e.querySelector("h2, h3, .hd h3, .hd, header");
    const name = (e.id ? "#" + e.id : e.className.toString().split(" ")[0]) + (h ? " · " + h.textContent.trim().slice(0, 40) : "");
    blocks.push([name, e]);
  });
  const G = 4;
  function measure(el) {
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) return null;
    const W = Math.ceil(r.width / G), H = Math.ceil(r.height / G), grid = new Uint8Array(W * H);
    const mark = (q) => {
      const x0 = Math.max(0, Math.floor((q.left - r.left) / G)), x1 = Math.min(W, Math.ceil((q.right - r.left) / G));
      const y0 = Math.max(0, Math.floor((q.top - r.top) / G)), y1 = Math.min(H, Math.ceil((q.bottom - r.top) / G));
      for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) grid[y * W + x] = 1;
    };
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const rg = document.createRange();
    while (tw.nextNode()) {
      const t = tw.currentNode; if (!t.textContent.trim()) continue;
      const p = t.parentElement; if (!p || p.closest("[hidden]") || getComputedStyle(p).visibility === "hidden") continue;
      rg.selectNodeContents(t); for (const q of rg.getClientRects()) mark(q);
    }
    el.querySelectorAll("canvas, svg, img, input, select, button, progress, meter, .gauge, .bar, .rp-vbar, [class*='spark']").forEach((e) => {
      const st = getComputedStyle(e); if (st.display === "none" || st.visibility === "hidden") return; mark(e.getBoundingClientRect());
    });
    let occ = 0; for (const v of grid) occ += v;
    let band = 0, run = 0;
    for (let y = 0; y < H; y++) { let any = 0; for (let x = 0; x < W; x++) if (grid[y * W + x]) { any = 1; break; } run = any ? 0 : run + 1; band = Math.max(band, run); }
    // the widest empty vertical strip (columns with nothing in them, full height)
    let vband = 0; run = 0;
    for (let x = 0; x < W; x++) { let any = 0; for (let y = 0; y < H; y++) if (grid[y * W + x]) { any = 1; break; } run = any ? 0 : run + 1; vband = Math.max(vband, run); }
    return { x: Math.round(r.left), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height),
      occupied: +(occ / (W * H)).toFixed(3), empty_px2: Math.round((1 - occ / (W * H)) * r.width * r.height),
      empty_band_px: band * G, empty_col_px: vband * G };
  }
  const outB = [];
  for (const [n, e] of blocks) { const m = measure(e); if (m) outB.push({ block: n, ...m }); }
  return { page_h: document.documentElement.scrollHeight, page_w: document.documentElement.scrollWidth, blocks: outB };
});
res.errors = errs;
fs.writeFileSync(out, JSON.stringify(res, null, 1));
await page.screenshot({ path: shot, fullPage: true });
console.log("page", res.page_w, "x", res.page_h, "blocks", res.blocks.length, "errors", errs.length);
await browser.close();
