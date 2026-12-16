// Information parity of a display change that re-arranges content (operator 2026-12-16: "don't compromise on any
// feature"): the same data rendered by an old and a new copy of site/, at 1600 px, every tab opened in turn.
//   1. every word and number on the old page is still on the new page, as often (a multiset of tokens: words, and
//      numbers with their sign, decimals and unit); what the new page adds is listed, not judged;
//   2. every element id of the old page still exists, and none that was visible is hidden on the new page;
//   3. the chart terminal (#terminal): every element's visual computed style by DOM path, listing each path that
//      differs, is missing or is new, so that the intended changes can be read off and nothing else slips through.
// Serve the two copies (each with the same data/ folder), then:
//   node audit/tools/site_content_parity.mjs <old port> <new port> [allowed terminal path regex]
// The clock is set to 2026-12-02 22:31 UTC to match the data copy used on 2026-12-15 / 16. Exit code 0 when no token
// is lost, no id is lost or hidden, and every terminal difference matches the allowed regex. Display only.
import { createRequire } from "node:module"; const { chromium } = createRequire(import.meta.url)("playwright");
const [pa, pb, allowed = "^$"] = process.argv.slice(2);
if (!pa || !pb) { console.error("usage: node audit/tools/site_content_parity.mjs <old port> <new port> [allowed terminal path regex]"); process.exit(2); }
const ALLOW = new RegExp(allowed);
const PROPS = ["color", "background-color", "background-image", "border-top-color", "border-bottom-color", "border-left-color", "border-right-color",
  "border-top-width", "border-bottom-width", "border-left-width", "border-right-width", "border-top-left-radius", "box-shadow", "font-family",
  "font-size", "font-weight", "letter-spacing", "line-height", "text-transform", "text-shadow", "padding-top", "padding-left", "margin-top",
  "margin-left", "width", "height", "opacity", "display", "visibility", "filter", "transform"];
const browser = await chromium.launch();
async function grab(port) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1, colorScheme: "dark" });
  await page.clock.install({ time: new Date("2026-12-02T22:31:00Z") });
  await page.addInitScript(() => { window.WebSocket = class { constructor() {} send() {} close() {} }; });
  await page.goto(`http://127.0.0.1:${port}/`); await page.clock.runFor(4000); await page.waitForTimeout(1500); await page.clock.runFor(1000);
  const styles = await page.evaluate((PROPS) => {
    const out = {}, top = document.querySelector("#terminal");
    const path = (e) => { const p = []; for (let n = e; n && n !== top; n = n.parentElement) p.push(n.tagName + (n.id ? "#" + n.id : "") + ":" + [...n.parentElement.children].indexOf(n)); return p.reverse().join(">"); };
    top.querySelectorAll("*").forEach((e) => { const s = getComputedStyle(e); out[path(e)] = PROPS.map((k) => s.getPropertyValue(k)).join("|"); });
    return out;
  }, PROPS);
  const tabs = await page.$$eval("#tabs button", (b) => b.map((x) => x.dataset.tab));
  let tabText = "";
  for (const t of tabs) { await page.click(`#tabs button[data-tab="${t}"]`); await page.waitForTimeout(300);
    tabText += " " + await page.$eval(`#tab-${t}`, (e) => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let s = ""; while (w.nextNode()) s += " " + w.currentNode.nodeValue; return s; }); }
  await page.click(`#tabs button[data-tab="${tabs[0]}"]`); await page.waitForTimeout(300);
  const r = await page.evaluate(() => {
    const vis = (e) => { const s = getComputedStyle(e); const b = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && (b.width > 0 || b.height > 0); };
    const ids = {}; document.querySelectorAll("[id]").forEach((e) => { ids[e.id] = vis(e); });
    // text node by node with a space between: adjacent cells must not glue into one token ("store" + "WTI")
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let text = "";
    while (w.nextNode()) if (!w.currentNode.parentElement.closest("script, style")) text += " " + w.currentNode.nodeValue;
    return { text, ids };
  });
  await page.close();
  return { ...r, text: r.text + " " + tabText, styles };
}
const tokens = (s) => { const m = new Map(); for (const t of s.match(/[+\-−]?\d[\d,.]*%?|[A-Za-z][A-Za-z'’]*/g) || []) m.set(t, (m.get(t) || 0) + 1); return m; };
const a = await grab(pa), b = await grab(pb);
const ta = tokens(a.text), tb = tokens(b.text);
const lost = [...ta].filter(([t, n]) => (tb.get(t) || 0) < n).map(([t, n]) => `${t} ×${n - (tb.get(t) || 0)}`);
const added = [...tb].filter(([t, n]) => (ta.get(t) || 0) < n).map(([t, n]) => `${t} ×${n - (ta.get(t) || 0)}`);
const lostIds = Object.keys(a.ids).filter((k) => !(k in b.ids)), hidden = Object.keys(a.ids).filter((k) => a.ids[k] && b.ids[k] === false);
const keys = new Set([...Object.keys(a.styles), ...Object.keys(b.styles)]);
const tdiff = [...keys].filter((k) => a.styles[k] !== b.styles[k]).map((k) => {
  if (!(k in b.styles)) return { path: k, what: "missing" };
  if (!(k in a.styles)) return { path: k, what: "new" };
  const x = a.styles[k].split("|"), y = b.styles[k].split("|");
  return { path: k, what: PROPS.filter((_, i) => x[i] !== y[i]).join(",") };
});
const unexpected = tdiff.filter((d) => !ALLOW.test(d.path));
console.log("tokens", JSON.stringify({ old: [...ta.values()].reduce((s, n) => s + n, 0), new: [...tb.values()].reduce((s, n) => s + n, 0), lost, added: added.slice(0, 60) }));
console.log("ids", JSON.stringify({ old: Object.keys(a.ids).length, new: Object.keys(b.ids).length, lost: lostIds, hidden, new_ids: Object.keys(b.ids).filter((k) => !(k in a.ids)) }));
console.log("terminal", JSON.stringify({ elements: [Object.keys(a.styles).length, Object.keys(b.styles).length], differing: tdiff.length, unexpected: unexpected.length }));
for (const d of tdiff.slice(0, 40)) console.log("   ", ALLOW.test(d.path) ? "allowed " : "UNEXPECTED", d.path.slice(-110), d.what);
const ok = !lost.length && !lostIds.length && !hidden.length && !unexpected.length;
console.log(ok ? "CONTENT PARITY: no word, number or id lost; terminal differences all allowed" : "CONTENT PARITY: FAILED");
await browser.close();
process.exit(ok ? 0 : 1);
