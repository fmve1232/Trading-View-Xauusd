// The C1 PRICE rule of quantum/confirm_entry.py, ported line for line (ENTRY-ACC-1 amendment A2).
// Pure functions: no I/O, no clock. tests/fastlane.test.mjs checks them by hand and tests/test_fastlane.py checks them
// against the Python rule on the same bars (parity). Anything the Python rule decides from engine logic (an opposite
// 15m BOS / MSS / CHoCH or an opposite engine signal on the bar) is NOT visible here; the engine's own result follows.

export const EPS = 1e-9;
export const BAR = 900;
export const ENTRY_TF = "15m";

// Python's round(x, 2): rounds the exact binary value; an exact tie goes to the even cent. toFixed(2) also rounds the
// exact value but sends a tie up, and x * 100 can create a false tie (2.675 * 100 === 267.5), so a tie is detected on
// the exact decimal expansion (toFixed(60) is exact for these magnitudes).
export function round2(x) {
  if (!Number.isFinite(x)) return x;
  const [ip, fp] = Math.abs(x).toFixed(60).split(".");
  if (fp.slice(2) !== "5" + "0".repeat(fp.length - 3)) return Number(x.toFixed(2));
  let cents = BigInt(ip) * 100n + BigInt(fp.slice(0, 2));
  if (cents % 2n === 1n) cents += 1n;                                  // to the even cent
  const v = Number(`${cents / 100n}.${String(cents % 100n).padStart(2, "0")}`);
  return x < 0 ? -v : v;
}

// The New York trading day: the date of (bar open in New York + 7 h), quantum/sessions.py. PDH / PDL / PWH / PWL only
// change when this changes (engine.py crossed_day).
const NYFMT = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" });
export function tradingDay(tOpen) {
  return NYFMT.format(new Date((tOpen + 7 * 3600) * 1000));
}

// confirm_entry.plan_at
export function planAt(entry, d, pl) {
  const lot = pl.lot, oz = lot * 100.0;
  const cost = oz * pl.size_cost_oz;
  const tp2 = pl.tp2_px;
  const rewardBoth = tp2 ? oz * (0.5 * pl.tp_px + 0.5 * tp2) - cost : oz * pl.tp_px - cost;
  const rewardTp1 = tp2 ? oz * 0.5 * pl.tp_px - cost : rewardBoth;
  const risk = oz * (pl.sl_px + pl.size_cost_oz);
  return {
    entry: round2(entry), sl: round2(entry - d * pl.sl_px), tp1: round2(entry + d * pl.tp_px),
    tp2: tp2 ? round2(entry + d * tp2) : null, lot, cost_usd: cost, risk_usd: risk, reward_both_usd: rewardBoth,
    reward_tp1_usd: rewardTp1, rr_net: risk > 0 ? rewardBoth / risk : 0.0, account: pl.account, risk_pct: pl.risk_pct,
    budget: pl.budget, size_cost_oz: pl.size_cost_oz, over_budget: Boolean(pl.over_budget),
  };
}

// confirm_entry.tier
export function tier(move) {
  for (const [lv, name] of [[20.0, "IDEAL"], [15.0, "PREFERRED"], [10.0, "MINIMUM"]]) if (move >= lv - EPS) return name;
  return "BELOW $10";
}

const px = (x, off) => (x + off).toFixed(2);

// confirm_entry.checks, with the levels taken from the latest bar the engine published (same trading day only).
export function checks(bar, isLatest, d, plan, tNow, c1) {
  const why = [];
  const off = c1.mt5_offset || 0;
  const age = tNow - (bar.t + BAR);
  if (!isLatest || age > c1.fresh_sec) why.push(`stale: the confirming close was ${Math.floor(Math.max(age, 0) / 60)} min before this alert, so the price has moved on`);
  if (plan.rr_net < c1.rr_min - EPS) why.push(`net reward / risk ${plan.rr_net.toFixed(2)} after costs is below ${c1.rr_min}`);
  const lb = c1.last_bar || {};
  for (const name of d === 1 ? ["pdh", "pwh"] : ["pdl", "pwl"]) {
    const lv = lb[name];
    if (lv !== null && lv !== undefined && (lv - plan.entry) * d > EPS && (plan.tp1 - lv) * d > EPS) {
      why.push(`${name.toUpperCase()} ${px(lv, off)} lies between the entry and TP1, $${Math.abs(lv - plan.entry).toFixed(2)} away: too little room to the target`);
    }
  }
  if (plan.over_budget) why.push(`the minimum lot loses more than the $${Math.round(plan.budget).toLocaleString("en-US")} budget at the stop`);
  return why;
}

// One PENDING setup on the closed 15m bars the engine has not scanned yet (bar close after the snapshot's run time c1.t).
// Returns {event, bar_t, px, move, tier, plan, why}. event:
//   READY        the price rule and every check passed: the fast ENTRY READY alert
//   REJECTED     confirmed, a check failed (the engine sends its own NO TRADE)
//   INVALIDATED  $13 against the reference first
//   EXPIRED      past the cap, or past the 96-bar window
//   NONE         nothing yet
//   SKIP         the fast lane cannot decide this one safely (new trading day, no plan, bad data); the engine decides
export function evaluate(s, bars, c1, tNow) {
  if (!s || s.status !== "PENDING") return { event: "SKIP", why: "not a pending setup" };
  const d = s.dir, p0 = s.p0, x = s.x ?? c1.min_usd, inv = c1.inv_usd, win = c1.win_bars, cap = c1.cap_usd || 0;
  if (![d, p0, x, inv, win].every(Number.isFinite) || (d !== 1 && d !== -1)) return { event: "SKIP", why: "incomplete setup or snapshot" };
  const closed = bars.filter((b) => b.t + BAR <= tNow && [b.o, b.h, b.l, b.c].every(Number.isFinite)).sort((a, b) => a.t - b.t);
  const latestT = closed.length ? closed[closed.length - 1].t : null;
  const js = closed.filter((b) => b.t >= s.t_close && b.t + BAR > c1.t);
  for (const b of js) {
    const nBars = Math.round((b.t - s.t_close) / BAR) + 1;          // continuous count: never below the engine's
    const adv = d === 1 ? p0 - b.l : b.h - p0;
    const move = (b.c - p0) * d;
    if (adv >= inv - EPS) return { event: "INVALIDATED", bar_t: b.t, px: b.c, why: `price traded $${inv} against the reference before confirmation` };
    if (move >= x - EPS) {
      if (cap && move > cap + EPS) return { event: "EXPIRED", bar_t: b.t, px: b.c, why: `the first close was $${move.toFixed(2)} beyond, past the $${cap} cap` };
      if (!c1.plan_cfg) return { event: "SKIP", bar_t: b.t, px: b.c, why: "no plan is configured (PLAN=0)" };
      const lb = c1.last_bar;
      if (!lb || tradingDay(b.t) !== tradingDay(lb.t)) return { event: "SKIP", bar_t: b.t, px: b.c, why: "a new trading day: its PDH / PDL / PWH / PWL are not published yet" };
      const plan = planAt(b.c, d, c1.plan_cfg);
      const why = checks(b, b.t === latestT, d, plan, tNow, c1);
      return { event: why.length ? "REJECTED" : "READY", bar_t: b.t, px: b.c, move: round2(move), tier: tier(move), plan, why };
    }
    if (nBars >= win) return { event: "EXPIRED", bar_t: b.t, px: b.c, why: "no confirming close within 24 h" };
  }
  return { event: "NONE" };
}

// The bars Twelve Data returns (time_series, interval 15min, timezone UTC) as {t, o, h, l, c}; the newest may be forming.
export function parseTwelveData(j) {
  if (!j || j.status !== "ok" || !Array.isArray(j.values)) return null;
  return j.values.map((v) => ({
    t: Date.parse(String(v.datetime).replace(" ", "T") + "Z") / 1000,
    o: Number(v.open), h: Number(v.high), l: Number(v.low), c: Number(v.close),
  })).filter((b) => Number.isFinite(b.t)).sort((a, b) => a.t - b.t);
}

const hm = (t) => new Date(t * 1000).toISOString().slice(11, 16) + " UTC";

// The fast ENTRY READY message. Prices print as the phone prints them (+ the MT5 offset).
// The measured chance of each target before the stop (alerts.c1.prob: BASE-RATES, quantum/confirm_entry.py), with the
// break-even and the expected result per trade at this plan's own lot and cost when the whole lot is closed there
// (expected = chance x reward - (1 - chance) x loss). The same numbers as the website's alert (probability_lines).
export function probText(p, c1) {
  const P = c1 && c1.prob;
  if (!P || !P.rates) return "PROBABILITY: not published in this run";
  const slD = Math.abs(p.entry - p.sl);
  if (Math.abs(slD - P.sl) > 0.005) return `PROBABILITY: not measured for a $${Number(slD.toFixed(2))} stop (measured: a $${P.sl} stop)`;
  const rate = (dist) => {
    for (const [k, v] of Object.entries(P.rates)) if (Math.abs(dist - Number(k)) <= 0.005) return v[0] / v[1];
    return null;
  };
  const oz = p.lot * 100, parts = [];
  const rows = [["+$10", 10, true], ["TP1", Math.abs(p.tp1 - p.entry), true], ["TP2", p.tp2 !== null ? Math.abs(p.tp2 - p.entry) : null, false]];
  for (const [label, dist, whole] of rows) {
    if (dist === null) continue;
    const name = label === "+$10" ? "+$10" : `${label} +$${Number(dist.toFixed(2))}`, q = rate(dist);
    if (q === null) { parts.push(`${name}: not measured`); continue; }
    let t = `${name} ${(100 * q).toFixed(1)}%`;
    if (whole) {
      const reward = oz * dist - p.cost_usd, be = p.risk_usd / (p.risk_usd + reward), e = q * reward - (1 - q) * p.risk_usd;
      t += ` (break-even ${(100 * be).toFixed(1)}%, expected ${e >= 0 ? "+" : "-"}$${Math.round(Math.abs(e))} per trade if closed there)`;
    }
    parts.push(t);
  }
  const ns = Object.values(P.rates).map((v) => v[1]);
  return `PROBABILITY before the stop (measured on ${Math.min(...ns).toLocaleString("en-US")}-${Math.max(...ns).toLocaleString("en-US")} ` +
    `gold entries per target, 2020-26; no setup tested beats it): ${parts.join(" | ")}`;
}

export function readyText(s, ev, c1, now) {
  const off = c1.mt5_offset || 0, d = s.dir, p = ev.plan, side = d === 1 ? "BUY" : "SELL";
  const dev = now && Number.isFinite(now.px) ? round2((now.px - p.entry) * d) : null;
  const tol = round2(0.30 * Math.abs(p.entry - p.sl));
  const lines = [
    `FAST ENTRY READY ${side} XAUUSD (C1 setup #${s.id}, 15m): entry ${px(p.entry, off)} = the 15m close at ${hm(ev.bar_t + BAR)}, +$${ev.move.toFixed(2)} (${ev.tier}) beyond the trigger ${px(s.p0, off)}`,
    `PLAN: SL ${px(p.sl, off)} | TP1 ${px(p.tp1, off)}${p.tp2 !== null ? ` (close half) | TP2 ${px(p.tp2, off)}` : ""} | lot ${p.lot} | loss at the stop incl. cost $${Math.round(p.risk_usd)} | net R:R ${p.rr_net.toFixed(2)}`,
    probText(p, c1),
    dev === null ? "PRICE NOW: unavailable" :
      `PRICE NOW ${px(now.px, off)} (Twelve Data, ${now.age_sec}s after the close): ${dev >= 0 ? "+" : ""}${dev.toFixed(2)} from the entry; tolerance ${tol.toFixed(2)}${Math.abs(dev) > tol + EPS ? " -> LATE: the levels have moved, do not chase" : ""}`,
    "NOT YET CHECKED: an opposite 15m structure break or engine signal on this bar. The engine's own alert follows in about 6 min; a CANCEL comes at once if it disagrees.",
    "Fast lane (cloud, no PC): your rule, not a proven edge. MT5 bid is usually $0.3-0.6 below the vendor price.",
  ];
  return { title: `FAST ${side} XAUUSD #${s.id} entry ${px(p.entry, off)}`, body: lines.join("\n") };
}

export function cancelText(s, rec, engine) {
  const why = engine && engine.why ? engine.why : (engine && engine.status ? `engine status ${engine.status}` : "the engine did not confirm this entry");
  return {
    title: `CANCEL fast entry #${s.id}`,
    body: `CANCEL the fast ENTRY READY of setup #${s.id} (${rec.side}, entry ${rec.entry_txt}): the engine's check says: ${why}. If you entered, manage it as an open position by your own rules.`,
  };
}
