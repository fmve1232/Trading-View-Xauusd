// MT5 screenshot reconciliation, step 1 of 2 (mandate 2026-11-29 Part 4). The screenshots are the operator's and stay out
// of the repository; this reads one from a local path and prints market prices only (no balance, no account data).
// Step 2: audit/tools/mt5_shot_reconcile.py compares the candles with the stored Twelve Data bars.
// Digitize the candles of an MT5 mobile chart screenshot (light theme: teal up candles, red down candles).
// usage: node digitize.js <image> <top_label_value> <label_step> [plot_right_x=598]
// Prints JSON: axis fit, the bid line, and every candle left to right as {x, o, h, l, c, dir} in price units.
const { chromium } = require('playwright');
const fs = require('fs');
const [img, topV, step, right = '598'] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const data = 'data:image/jpeg;base64,' + fs.readFileSync(img).toString('base64');
  const out = await p.evaluate(async ({ src, topV, step, XR }) => {
    const im = new Image(); im.src = src; await im.decode();
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const g = c.getContext('2d'); g.drawImage(im, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data, W = c.width;
    const px = (x, y) => { const i = (y * W + x) * 4; return [d[i], d[i + 1], d[i + 2]]; };
    // teal up candles (38,166,154) and red down candles (239,83,80), including the paler anti-aliased 1 px wicks;
    // blue title text (b well above g) is not teal.
    const isG = ([r, gg, bb]) => gg > 110 && gg - r > 30 && bb < gg - 2 && bb > r;
    const isR = ([r, gg, bb]) => r > 150 && r - gg > 40 && r - bb > 40;
    // 1. axis: dark text groups in x 603..715, full-height ones only
    const grp = []; let cur = null;
    for (let y = 170; y < 1275; y++) {
      let n = 0; for (let x = 603; x < 715; x++) { const [R, G, B] = px(x, y); if (R < 110 && G < 110 && B < 110) n++; }
      if (n) { if (!cur) cur = { y0: y, y1: y }; cur.y1 = y; } else if (cur) { grp.push(cur); cur = null; }
    }
    const full = grp.filter((q) => q.y1 - q.y0 + 1 >= 14).map((q) => (q.y0 + q.y1) / 2);
    const y0 = full[0], sp = (full[full.length - 1] - y0) / Math.round((full[full.length - 1] - y0) / 52.9);
    const pts = full.map((y) => [y, topV - step * Math.round((y - y0) / sp)]);
    const n = pts.length, sx = pts.reduce((a, q) => a + q[0], 0), sy = pts.reduce((a, q) => a + q[1], 0);
    const sxx = pts.reduce((a, q) => a + q[0] * q[0], 0), sxy = pts.reduce((a, q) => a + q[0] * q[1], 0);
    const bb = (n * sxy - sx * sy) / (n * sxx - sx * sx), aa = (sy - bb * sx) / n;
    const resid = Math.max(...pts.map((q) => Math.abs(aa + bb * q[0] - q[1])));
    const price = (y) => aa + bb * y;
    // 2. horizontal price lines (bid / ask): rows where most of the plot width is coloured
    const lineRows = new Set(); const lines = [];
    for (let y = 175; y < 1310; y++) {
      let ng = 0, nr = 0; for (let x = 0; x < XR; x++) { const q = px(x, y); if (isG(q)) ng++; else if (isR(q)) nr++; }
      if (ng > 0.35 * XR || nr > 0.35 * XR) { lineRows.add(y); lines.push({ y, col: ng > nr ? 'green' : 'red', price: +price(y).toFixed(2) }); }
    }
    // 3. column profiles
    const cols = [];
    for (let x = 0; x < XR; x++) {
      let top = null, bot = null, ng = 0, nr = 0;
      for (let y = 175; y < 1310; y++) {
        if (lineRows.has(y)) continue;
        const q = px(x, y); const gq = isG(q), rq = isR(q);
        if (gq || rq) { if (top === null) top = y; bot = y; if (gq) ng++; else nr++; }
      }
      cols.push({ x, top, bot, n: ng + nr, col: ng >= nr ? 'g' : 'r' });
    }
    // 4. candles = runs of coloured columns
    const runs = []; let r = null;
    for (const cc of cols) {
      if (cc.n >= 2) { if (!r) r = []; r.push(cc); } else if (r) { runs.push(r); r = null; }
    }
    if (r) runs.push(r);
    const candles = runs.filter((rr) => rr.length >= 2).map((rr) => {
      const hi = Math.min(...rr.map((q) => q.top)), lo = Math.max(...rr.map((q) => q.bot));
      const nmax = Math.max(...rr.map((q) => q.n));
      // body columns: the wide part (exclude the 1-2 wick-only centre columns by taking the median top / bottom)
      const sorted = (a) => [...a].sort((u, v) => u - v);
      const tops = sorted(rr.map((q) => q.top)), bots = sorted(rr.map((q) => q.bot));
      const med = (a) => a[Math.floor(a.length / 2)];
      const bt = med(tops), bbm = med(bots);
      const ng = rr.reduce((a, q) => a + (q.col === 'g' ? q.n : 0), 0), nr = rr.reduce((a, q) => a + (q.col === 'r' ? q.n : 0), 0);
      const up = ng >= nr;
      return { x0: rr[0].x, x1: rr[rr.length - 1].x, dir: up ? 'up' : 'down',
        o: +price(up ? bbm : bt).toFixed(2), h: +price(hi).toFixed(2), l: +price(lo).toFixed(2), c: +price(up ? bt : bbm).toFixed(2) };
    });
    return { axis: { a: aa, b: bb, labels_used: n, max_resid: +resid.toFixed(4), usd_per_px: +(-bb).toFixed(4) }, lines, candles };
  }, { src: data, topV: +topV, step: +step, XR: +right });
  console.log(JSON.stringify(out));
  await b.close();
})();
