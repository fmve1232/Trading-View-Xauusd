// The fast lane's sweep check (operator 2026-12-01: "I need real-time alert on phone ... this can be one of potential
// entry point"). quantum/sweeps.py detect()'s rule for ONE 15m bar, on the levels the website published for that bar
// (alerts.sweeps.watch, built by detect() itself, so the levels and the rule cannot drift apart; tests/test_fastlane.py
// checks them against each other). A live level L on side s (+1 above: buy-side liquidity; -1 below: sell-side) is
// SWEPT when the bar trades beyond it, CLOSES back at or inside it, and the bar before closed at or inside it.
// Monitoring only, as on the website: no probability, no size, no order.
import { BAR, round2 } from "./rule.js";

export const EPS = 1e-9;                         // breakouts.EPS
export const TARGETS = [10, 15, 20];             // breakouts.TARGETS

// detect()'s ref: the highest-ranked level (kind, then timeframe, then the furthest out on its side); ties keep the first
const better = (a, b, s) => (a.rank - b.rank) || (a.tf_rank - b.tf_rank) || (s * a.price - s * b.price);

// The sweeps of `bar` (Twelve Data, closed) on the published watch: [] when the bar is not the one the watch is for.
export function sweepCheck(watch, bar) {
  if (!watch || !bar || !watch.levels || bar.t !== watch.bar_t) return [];
  const pc = watch.prev_c;
  if (![bar.o, bar.h, bar.l, bar.c, pc].every(Number.isFinite)) return [];
  const out = [];
  for (const s of [1, -1]) {
    const ext = s === 1 ? bar.h : bar.l;
    const hits = (watch.levels[String(s)] || []).filter((x) => Number.isFinite(x.price) && s * (ext - x.price) > EPS
      && s * (bar.c - x.price) <= EPS && s * (pc - x.price) <= EPS);
    if (!hits.length) continue;
    let ref = hits[0];
    for (const x of hits.slice(1)) if (better(x, ref, s) > 0) ref = x;
    // detect()'s order: rank, then timeframe, both descending, then the rounded price; a stable sort keeps ties in order
    const levels = [...hits].sort((a, b) => (b.rank - a.rank) || (b.tf_rank - a.tf_rank) || (round2(a.price) - round2(b.price)))
      .map((x) => ({ tf: x.tf, kind: x.kind, price: round2(x.price) }));
    out.push({ id: `SWP:${bar.t}:${s === 1 ? "HI" : "LO"}`, t: bar.t, t_close: bar.t + BAR, side: s, dir: -s,
               ref: round2(ref.price), ref_tf: ref.tf, ref_kind: ref.kind, ref_name: ref.name,
               wick: round2(ext), close: round2(bar.c), levels });
  }
  return out;
}

// The phone message: the website's SWEEP text (quantum/sweeps.py message) without its context lines, which need the
// engine's data; those arrive with the website's own alert a few minutes later. The title stays ASCII (an HTTP header).
export function sweepText(ev, watch) {
  const off = Number((watch && watch.mt5_offset) || 0);
  const fmt = (x) => round2(x + off).toFixed(2);
  const up = ev.side === 1, side = ev.dir === 1 ? "BUY" : "SELL";
  const more = ev.levels.length - 1;
  return {
    title: `FAST GOLD SWEEP ${up ? "buy" : "sell"}-side: ${side} side, wick ${fmt(ev.wick)}`,
    body: [
      `${ev.dir === 1 ? "🟢" : "🔴"} GOLD SWEEP · ${up ? "buy" : "sell"}-side liquidity (fast lane)`,
      `Swept: ${fmt(ev.ref)} ${ev.ref_name}${more > 0 ? ` (+${more} more)` : ""}`,
      `Wick: ${fmt(ev.wick)} · Close: ${fmt(ev.close)} (back ${up ? "below" : "above"})`,
      `Reversal side: ${side}`,
      `+$10 / +$15 / +$20 at: ${TARGETS.map((T) => fmt(ev.close + ev.dir * T)).join(" / ")}`,
      `Invalid if price trades ${up ? "above" : "below"} ${fmt(ev.wick)}`,
      (watch && watch.evidence) || "",
      "Entry: Not validated",
      "Fast lane: Twelve Data's 15m bar, seconds after the close. The website's alert with the context follows in a few minutes.",
      (watch && watch.time_line) || "",
    ].filter(Boolean).join("\n"),
  };
}

// When the website's run reads the same bar and finds no sweep (its final bar differs from the fast read).
export function sweepCancelText(r, watch) {
  const off = Number((watch && watch.mt5_offset) || 0);
  return {
    title: `CANCEL FAST GOLD SWEEP ${r.side} side`,
    body: `CANCEL the fast GOLD SWEEP (${r.side} side, wick ${round2(r.wick + off).toFixed(2)}): the website read the same 15m bar and found no sweep. Ignore the fast alert.`,
  };
}
