// Display-change parity check (operator 2026-12-15: "Improve website without compromising on features"): the same data
// rendered by an old and a new copy of site/, compared on what a restyle must not change.
//   1. features, dark and light: the page's text (textContent, which CSS does not change), every element id, every
//      element's visibility, the element count, and every tab's text after opening it;
//   2. the chart terminal (#terminal: chart pane, TradingView table, plan strip, footprint, right panel): every element's
//      visual computed style, by DOM path, dark and light;
//   3. the heights above the chart (header, band, toolbar, legend, --chart-top);
//   4. on an emulated phone (touch, DPR 2.625) upright and sideways: the layout, the gauge's place, and what a finger does
//      (vertical and sideways swipe on the chart, pinch on the chart, pinch outside it). The gestures are compared by
//      behaviour (which of page and chart moves or zooms), not by the exact amount: the zoom a synthetic pinch outside the
//      chart reaches varies from run to run on the same page (measured 2026-12-16: 0.557 / 0.67 / 0.712 / 0.913 on both
//      the old and the new site), so an exact comparison reports noise. The raw numbers are still printed.
// Serve the two copies (each with the same data/ folder), then: node audit/tools/site_parity.mjs <old port> <new port>
// The clock is set to 2026-12-02 22:31 UTC to match the data copy used on 2026-12-15; change it for other data.
// Exit code 0 when every item is the same, 1 otherwise. Display parity only: it says nothing about the engine.
import { createRequire } from "node:module"; const { chromium } = createRequire(import.meta.url)("playwright");
const [pa, pb] = process.argv.slice(2);
if (!pa || !pb) { console.error("usage: node audit/tools/site_parity.mjs <old port> <new port>"); process.exit(2); }
const CLOCK = new Date("2026-12-02T22:31:00Z");
const PROPS = ["color", "background-color", "background-image", "border-top-color", "border-right-color", "border-bottom-color",
  "border-left-color", "border-top-width", "border-bottom-width", "border-left-width", "border-right-width", "border-top-left-radius",
  "border-bottom-right-radius", "box-shadow", "font-family", "font-size", "font-weight", "letter-spacing", "line-height",
  "text-transform", "text-shadow", "padding-top", "padding-left", "margin-top", "margin-left", "width", "height", "opacity", "display",
  "visibility", "outline-color", "outline-style", "scrollbar-color", "filter", "backdrop-filter", "transform"];
const browser = await chromium.launch();
const open = async (ctxOpts, port) => {
  const ctx = await browser.newContext(ctxOpts), page = await ctx.newPage();
  await page.clock.install({ time: CLOCK });
  await page.addInitScript(() => { window.WebSocket = class { constructor() {} send() {} close() {} }; });
  await page.goto(`http://127.0.0.1:${port}/`); await page.clock.runFor(4000); await page.waitForTimeout(1500); await page.clock.runFor(1000);
  return { ctx, page };
};

async function desk(port, scheme) {
  const { ctx, page } = await open({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1, colorScheme: scheme }, port);
  const heights = await page.evaluate(() => {
    const o = {};
    for (const s of ["header.top", "#bbg", "#toolbar", "#legend", "#tv-pane", "#chart", "#terminal"]) {
      const e = document.querySelector(s); if (e) { const b = e.getBoundingClientRect(); o[s] = [+b.top.toFixed(1), +b.height.toFixed(1)]; } }
    o["--chart-top"] = getComputedStyle(document.documentElement).getPropertyValue("--chart-top").trim();
    return o;
  });
  const styles = await page.evaluate(([PROPS]) => {
    const out = {}, top = document.querySelector("#terminal");
    const path = (e) => { const p = []; for (let n = e; n && n !== top; n = n.parentElement) p.push(n.tagName + (n.id ? "#" + n.id : "") + ":" + [...n.parentElement.children].indexOf(n)); return p.reverse().join(">"); };
    top.querySelectorAll("*").forEach((e) => { const s = getComputedStyle(e); out[path(e)] = PROPS.map((k) => s.getPropertyValue(k)).join("|"); });
    return out;
  }, [PROPS]);
  const tabs = await page.$$eval("#tabs button", (b) => b.map((x) => x.dataset.tab));
  const tabText = {};
  for (const t of tabs) { await page.click(`#tabs button[data-tab="${t}"]`); await page.waitForTimeout(300);
    tabText[t] = await page.$eval(`#tab-${t}`, (e) => e.textContent.replace(/\s+/g, " ").trim()); }
  await page.click(`#tabs button[data-tab="${tabs[0]}"]`); await page.waitForTimeout(300);
  const feat = await page.evaluate(() => {
    const vis = (e) => { const s = getComputedStyle(e); const b = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && +s.opacity > 0 && (b.width > 0 || b.height > 0); };
    const ids = {}; document.querySelectorAll("[id]").forEach((e) => { ids[e.id] = vis(e); });
    const all = [...document.querySelectorAll("body *")];
    return { text: document.body.textContent.replace(/\s+/g, " ").trim(), ids, n: all.length, nvis: all.filter(vis).length };
  });
  await ctx.close();
  return { heights, styles, tabText, ...feat };
}

async function phone(port, w, h) {
  const { ctx, page } = await open({ viewport: { width: w, height: h }, deviceScaleFactor: 2.625, isMobile: true, hasTouch: true, colorScheme: "dark" }, port);
  const info = await page.evaluate(() => ({ cls: document.documentElement.className, iw: innerWidth,
    gauge_in: document.querySelector(".rp-gsw")?.parentElement?.className || null }));
  const cdp = await ctx.newCDPSession(page);
  await page.evaluate(() => { const b = document.querySelector("#chart").getBoundingClientRect(); window.scrollTo(0, scrollY + b.top + b.height / 2 - innerHeight / 2); });
  await page.waitForTimeout(300);
  const pt = (sel, fx = 0.4) => page.evaluate(([sel, fx]) => { const b = document.querySelector(sel).getBoundingClientRect();
    return { x: b.left + b.width * fx, y: (Math.max(b.top, 0) + Math.min(b.bottom, innerHeight)) / 2 }; }, [sel, fx]);   // client CSS pixels
  const touch = async (pts, steps) => { await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: pts(0) });
    for (let i = 1; i <= steps; i++) { await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: pts(i / steps) }); await page.waitForTimeout(16); }
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await page.waitForTimeout(600); };
  const rng = () => page.evaluate(() => { const r = C.main.timeScale().getVisibleLogicalRange(); return r ? [+r.from.toFixed(1), +(r.to - r.from).toFixed(1)] : null; });
  const sy = () => page.evaluate(() => scrollY), sc = () => page.evaluate(() => +visualViewport.scale.toFixed(3));
  let a = await pt("#chart"); const y0 = await sy(), r0 = await rng(); let k = 1 / (await sc());   // gestures sized in screen pixels
  await touch((f) => [{ x: a.x, y: a.y - 150 * k * f }], 12);
  const y1 = await sy(), r1 = await rng();
  a = await pt("#chart"); await touch((f) => [{ x: a.x - 120 * k * f, y: a.y }], 12);
  const y2 = await sy(), r2 = await rng();
  a = await pt("#chart"); const s0 = await sc();
  await touch((f) => [{ x: a.x - (30 + 60 * f) * k, y: a.y, id: 1 }, { x: a.x + (30 + 60 * f) * k, y: a.y, id: 2 }], 12);
  const s1 = await sc(), r3 = await rng();
  await page.evaluate(() => document.querySelector(".macro-card").scrollIntoView({ block: "center" })); await page.waitForTimeout(300);
  a = await pt(".macro-card", 0.5); k = 1 / (await sc());
  await touch((f) => [{ x: a.x - (30 + 60 * f) * k, y: a.y, id: 1 }, { x: a.x + (30 + 60 * f) * k, y: a.y, id: 2 }], 12);
  const s2 = await sc();
  await ctx.close();
  return { ...info, swipe_up_on_chart: { page_px: y1 - y0, chart_bars: +(r1[0] - r0[0]).toFixed(1) },
    swipe_sideways_on_chart: { page_px: y2 - y1, chart_bars: +(r2[0] - r1[0]).toFixed(1) },
    pinch_on_chart: { page_zoom: [s0, s1], bars_visible: [r2[1], r3[1]] }, pinch_outside_chart: { page_zoom: [s1, s2] } };
}

const report = {}; let ok = true;
const put = (k, same, detail) => { report[k] = { same, ...detail }; if (!same) ok = false; };
for (const scheme of ["dark", "light"]) {
  const a = await desk(pa, scheme), b = await desk(pb, scheme);
  const idsA = Object.keys(a.ids), idsB = Object.keys(b.ids);
  const lost = idsA.filter((x) => !(x in b.ids)), added = idsB.filter((x) => !(x in a.ids));
  const hidden = idsA.filter((x) => a.ids[x] && b.ids[x] === false), shown = idsA.filter((x) => !a.ids[x] && b.ids[x] === true);
  put(`${scheme}: features`, a.text === b.text && !lost.length && !added.length && !hidden.length && !shown.length && a.n === b.n && a.nvis === b.nvis,
    { text_chars: [a.text.length, b.text.length], ids: [idsA.length, idsB.length], lost_ids: lost, new_ids: added, became_hidden: hidden,
      became_visible: shown, elements: [a.n, b.n], visible_elements: [a.nvis, b.nvis] });
  const tabsDiff = Object.keys(a.tabText).filter((t) => a.tabText[t] !== b.tabText[t]);
  put(`${scheme}: tabs`, !tabsDiff.length && Object.keys(a.tabText).length === Object.keys(b.tabText).length, { tabs: Object.keys(a.tabText).length, differing: tabsDiff });
  const ka = Object.keys(a.styles), diff = ka.filter((x) => a.styles[x] !== b.styles[x]);
  put(`${scheme}: chart terminal styles`, !diff.length && ka.length === Object.keys(b.styles).length,
    { elements: [ka.length, Object.keys(b.styles).length], differing: diff.length, first: diff.slice(0, 5).map((x) => {
      const p = a.styles[x].split("|"), q = (b.styles[x] || "").split("|"); return x.slice(-80) + " " + PROPS.filter((_, i) => p[i] !== q[i]).join(","); }) });
  put(`${scheme}: heights above the chart`, JSON.stringify(a.heights) === JSON.stringify(b.heights), { old: a.heights, new: b.heights });
}
for (const [name, w, h] of [["upright", 412, 915], ["sideways", 915, 412]]) {
  const a = await phone(pa, w, h), b = await phone(pb, w, h);
  const behaviour = (g) => ({ cls: g.cls, iw: g.iw, gauge_in: g.gauge_in,
    swipe_up_scrolls_page_not_chart: g.swipe_up_on_chart.page_px > 0 && g.swipe_up_on_chart.chart_bars === 0,
    swipe_sideways_moves_chart_not_page: g.swipe_sideways_on_chart.page_px === 0 && g.swipe_sideways_on_chart.chart_bars !== 0,
    pinch_on_chart_zooms_chart_not_page: g.pinch_on_chart.page_zoom[0] === g.pinch_on_chart.page_zoom[1] && g.pinch_on_chart.bars_visible[1] < g.pinch_on_chart.bars_visible[0],
    pinch_outside_zooms_page: g.pinch_outside_chart.page_zoom[1] > g.pinch_outside_chart.page_zoom[0] });
  const ba = behaviour(a), bb = behaviour(b);
  const allTrue = (x) => Object.entries(x).filter(([k]) => !["cls", "iw", "gauge_in"].includes(k)).every(([, v]) => v === true);
  put(`phone ${name}: layout and gestures`, JSON.stringify(ba) === JSON.stringify(bb) && allTrue(bb), { behaviour: bb, old: a, new: b });
}
await browser.close();
for (const [k, v] of Object.entries(report)) console.log((v.same ? "SAME  " : "DIFF  ") + k, JSON.stringify({ ...v, same: undefined }));
console.log(ok ? "PARITY: every item is the same" : "PARITY: differences found");
process.exit(ok ? 0 : 1);
