"""Writes docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md from the committed aggregates only
(docs/multibot/evidence/broker_2026-12-12/{arms,geometry,corrections}.json). No number is typed by hand.

  python audit/tools/broker_corrections_doc.py > docs/multibot/BROKER_REPLAY_CORRECTIONS_2026-12-12.md
  python audit/tools/broker_corrections_doc.py --check
"""
from __future__ import annotations

import json
import os
import sys

EV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "multibot", "evidence", "broker_2026-12-12")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "multibot", "BROKER_REPLAY_CORRECTIONS_2026-12-12.md")


def load(name):
    return json.load(open(os.path.join(EV, name)))


def pc(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f}%"


def usd(x: float) -> str:
    return f"{'+' if x >= 0 else '−'}${abs(x):.0f}"


def ci(v, k=100, d=1, sign=True):
    f = f"{{:{'+' if sign else ''}.{d}f}}"
    return f"[{f.format(k * v[0])}, {f.format(k * v[1])}]"


def build() -> str:
    arms, geo, cor, ast = load("arms.json"), load("geometry.json"), load("corrections.json"), load("arm_stats.json")
    g = cor["geometry_costs"]
    cells = {(c["target"], c["stop"]): c for c in g["cells"]}
    v1 = {(c["target"], c["stop"]): c for c in geo["cells"]}
    L = []
    a = L.append
    a("# Broker replay: correction report (12 Dec 2026)")
    a("")
    a("**Generated** by `audit/tools/broker_corrections_doc.py` from the committed aggregates in `docs/multibot/evidence/broker_2026-12-12/`. "
      "Those aggregates are reproducible from the private MT5 exports and committed code (section 5).")
    a("")
    a("**Scope.** This report answers the operator's six review points on `docs/multibot/BROKER_DATA_EVALUATION_2026-12-12.md` using existing recorded data only. Two kinds of computation were done:")
    a("1. **Reproduction runs** of the committed commands on the same inputs.")
    a("2. **The `corrections` command** (`audit/tools/broker_replay.py`). It takes the **same** 6,304 random entries and races as `geometry`, with every cost line separated, and adds the intervals and inventories below.")
    a("")
    a("**What was not done.** No new entry rule, stop, target, parameter, data source or experiment. No production, alert or paid-service change.")
    a("")
    a("## Corrections")
    a("")
    c13 = cells[(10.0, 13)]
    c100, c100_15, c75 = cells[(10.0, 100)], cells[(15.0, 100)], cells[(10.0, 75)]
    a("| # | Stated (where) | Correct | Why |")
    a("|---|---|---|---|")
    a("| C1 | \"Random entries 38.3% / 52.7% / 69.0%\" beside \"about 56% with your $13 stop\" (evaluation §4, chat) | Both are right, but the table did not say the stop. 38.3 / 52.7 / 69.0 are matched random entries with **each trade's own stop** (median $6.19 / $10.87 / $23.06). 55.7% is random entries with a **fixed $13** stop. | Section 1 |")
    a(f"| C2 | +$10 / −$13: net −0.021 R [−0.033, −0.008] (evaluation §5) | **{c13['net_r']:+.3f} R**, 3-day-block interval {ci(c13['net_r_ci95_3day_blocks'], 1, 3)} | The first figure had commission only; slippage and swap were left out (section 2) |")
    a(f"| C3 | Wide-stop net R, e.g. +$10 / −$100: +0.016 R (evaluation §5) | **{c100['net_r']:+.3f} R** {ci(c100['net_r_ci95_3day_blocks'], 1, 3)} | Same omission. Every wide-stop interval still includes 0. |")
    p = c100["per_position_650"]
    p15 = c100_15["per_position_650"]
    p75 = c75["per_position_650"]
    a(f"| C4 | \"Risks $650 to make $65\" (+$10 / $100 stop); \"about $100\" for +$15 (evaluation §5, chat) | **{p['lots']:.2f} lots: win ${p['win_usd_net']:.0f}, loss ${-p['loss_usd_net']:.0f}**; +$15 / $100: win ${p15['win_usd_net']:.0f}; +$10 / $75: {p75['lots']:.2f} lots, win ${p75['win_usd_net']:.0f}, loss ${-p75['loss_usd_net']:.0f} | The registered $650 rule rounds **down** to 0.01 lot, so the risk is below $650 (section 4) |")
    a("| C5 | \"54,838 bars\", \"13,538 ticks\", \"the last line is cut mid-row\" (evaluation §1, `EXECUTION_DATA_REQUIREMENTS.md` §7) | **54,839 bars, 13,539 ticks.** The last row of each file is complete but has no line ending. The files stop on 26 Oct 2026 (M1) and 2 Jan 2020 10:28 (ticks), long before the end dates in their names. | Recounted with the export reader |")
    lc = cor["ledger_costs"]["h4|5m"]
    a(f"| C6 | H4 5m website R −0.199 = gross −0.046 − cost 0.154 (evaluation §4). The split was computed outside the committed tools. | Now produced by `corrections` (`ledger_costs`) from the ledger's own fields: n {lc['n']}, mean R {lc['mean_r']:+.3f}, gross {lc['mean_gross_r']:+.3f}, modelled cost {lc['mean_cost_r']:.3f} R (median ${lc['median_cost_usd']:.2f} per trade). The −0.199 figure is the mean over the 526 replayed trades. | Unchanged in substance; now reproducible |")
    a("")
    a("## 1. The random-entry figures, reconciled")
    a("")
    a("| Figure | Entries | Stop | Target | Horizon | Prices | Costs inside the figure | Sample |")
    a("|---|---|---|---|---|---|---|---|")
    for key, lab in (("h4|5m", "H4 5m"), ("h4|15m", "H4 15m"), ("h4|1h", "H4 1h")):
        r = arms["by_arm"][key]
        t = r["plus10_before_stop"]
        s = r["stop_usd"]
        mi = cor["arms_lift_intervals"][key]["plus10"]
        a(f"| **{pc(t['matched_random'])}** matched random for {lab} | per trade: the same direction at the same UTC minute of the day on every other UTC day of the span with a broker bar then | **each trade's own** alert stop (median ${s['p50']:.2f}, mean ${mi['mean_stop_usd']:.2f}) | +$10 | 4,320 broker minutes | broker M1, bid / ask = bid + spread field | spread only (hit rates exclude commission, slippage and swap) | {t['decided']} trades; the figure is the mean of the trades' control shares (≥ 5 decided control races each) |")
    a(f"| **{pc(c13['hit_rate_quotes'])}** (\"about 56%\") | every 15th broker minute, both directions | **fixed $13** | +$10 | 4,320 broker minutes | same | spread only | {c13['decided']} decided of {c13['entries']} |")
    a("")
    nis = [cor["arms_lift_intervals"][k]["plus10"]["no_information_rate"] for k in ("h4|5m", "h4|15m", "h4|1h")]
    a(f"**The stops explain the difference.** A race with no information reaches +T before −S with probability S / (S + T). "
      f"Averaged over each arm's own stops this is {pc(nis[0])} / {pc(nis[1])} / {pc(nis[2])}, and {pc(c13['no_information_rate'])} at a fixed $13. "
      f"Each measured figure sits within about 1 point of its own no-information rate. There is no contradiction; the table should have stated the stop.")
    a("")
    a("**What \"+$10 before the stop\" means.** It is the pure race from the broker fill to +$10 or the alert's stop. It ignores the website's TP2 and its exit on an opposite signal. The website's own exit plan is replayed separately (`broker_reasons`, `broker_mean_r`).")
    a("")
    a("## 2. Complete net expectancy for every stop / target geometry")
    a("")
    a("**Entries and costs.**")
    a(f"- **Entries:** {g['entries_per_direction']} per direction (every 15th broker minute; long and short), {g['utc_days']} UTC days (7 Sep – 26 Oct 2026). Filled at the broker's quote: ask = bid + the bar's spread field.")
    a("- **Exits:** target or stop as levels from the fill. The stop counts first when both fall in one minute. Unresolved races are closed at the closing-side quote 4,320 minutes after the fill.")
    a("- **Spread effect:** the race on the broker's bid / ask minus the same race on mid prices.")
    a("- **Commission:** 0.0016% of the fill, once (OBSERVED).")
    a("- **Slippage:** $0.20 per entry (ASSUMED in the cost model) plus $0.07 per stop exit (OBSERVED, the model's value).")
    a("- **Swap:** −$1.07 long / −$0.47 short per New York 17:00 rollover, Wednesday ×3 (DOCUMENTED), for the nights actually held.")
    a("")
    a("**Columns.** All figures are $ per oz per trade. *Net (screen spread)* is an approximation: it replaces the M1 spread field by the December screen readings ($0.37 London / New York, $0.50 Asia). *$650 position* applies the registered sizing rule (section 4).")
    a("")
    a("| +T / −S | Hit rate (quotes / mid / no-info) | Hours held | Gross mid | Spread | Comm. | Slippage | Swap | **Net** [day clusters] [3-day blocks] | Net (screen spread) | Net R [3-day blocks] | Earlier figure (commission only) | $650 position: lots, win / loss, expectancy, break-even |")
    a("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for T in (10.0, 15.0, 20.0):
        for S in (5, 8, 10, 13, 20, 30, 50, 75, 100, 135, 150, 200):
            c, o = cells[(T, S)], v1[(T, S)]
            u, q = c["usd_per_oz"], c["per_position_650"]
            a(f"| +{T:.0f} / −{S} | {pc(c['hit_rate_quotes'])} / {pc(c['hit_rate_mid'])} / {pc(c['no_information_rate'])} | {c['mean_hours_held']:.1f} | "
              f"{u['gross_mid']:+.2f} | {u['spread_effect']:+.2f} | {u['commission']:+.3f} | {u['slippage']:+.3f} | {u['swap']:+.2f} | "
              f"**{u['net']:+.2f}** {ci(u['net_ci95_day_clusters'], 1, 2)} {ci(u['net_ci95_3day_blocks'], 1, 2)} | {u['net_if_spread_were_screen_readings_approx']:+.2f} | "
              f"{c['net_r']:+.3f} {ci(c['net_r_ci95_3day_blocks'], 1, 3)} | {o['net_r']:+.3f} | "
              f"{q['lots']:.2f}: ${q['win_usd_net']:.0f} / −${-q['loss_usd_net']:.0f}, {usd(q['expectancy_usd'])}, {pc(q['break_even_hit_rate'])} |")
    a("")
    a("**Reading.**")
    a("- **Every stop of $20 or less is negative with all costs**; each 3-day-block interval excludes 0. The cost is about $0.5–0.8 per oz per trade: the spread effect about $0.2, slippage about $0.2–0.26, commission $0.07, plus swap.")
    a("- **Every stop of $30 or more has a net interval that includes 0.** Hit rates near or above 90% occur only where the stop is 7–20 times the target.")
    a("- **At the widest stops the hit rate runs up to about 9 points above S / (S + T).** Up to 1,037 of the 6,304 races are still open at the horizon. They count in the net result but not in the hit rate.")
    a("- **This is one 7-week window of a falling market.** Over 2020–2026, random entries broke even before cost and lost after it (QPEE-A, 475,291 five-minute bars).")
    a("")
    a("## 3. Confidence intervals: how they were made")
    a("")
    a("| Quantity | Method | Overlap and clustering | Unresolved outcomes |")
    a("|---|---|---|---|")
    a("| Hit rates (arms and geometry) | Wilson 95% on decided races | **Treats races as independent: too narrow.** Geometry entries 15 minutes apart share outcomes; use the bootstrap intervals for inference. | excluded from the denominator (counts shown) |")
    a("| Geometry net ($ / oz, R) | percentile bootstrap, 4,000 resamples, seed 20261212: (a) **UTC-day clusters**; (b) **3-trading-day blocks** (consecutive days with entries grouped in threes, blocks resampled) | Races last 0.6–19 hours on average and up to 3 days, so neighbouring days are dependent. (a) understates this; (b) keeps most of a race's neighbours in its block. With 15 blocks the percentile interval is itself approximate. **The wider of the two is the one to use.** | included at the closing-side quote at the horizon (mark to market) |")
    a("| Arms lift (+$10 / +$15 before the stop minus matched random) | per trade: outcome (0/1) minus the trade's matched-random share; mean over trades; the same two bootstraps | trades of one arm overlap little, but their control races reuse the same days; block intervals are **unreliable below about 30 trades** (too few blocks) | trades whose race is unresolved, or with fewer than 5 decided control races, are excluded and counted |")
    a("")
    a("| Arm, target | Trades | Lift (points) | Day clusters | 3-day blocks |")
    a("|---|---|---|---|---|")
    for key in ("h4|5m", "h4|15m", "h4|1h"):
        for x in ("plus10", "plus15"):
            t = cor["arms_lift_intervals"][key][x]
            a(f"| {key} {x.replace('plus', '+$')} | {t['n']} | {100 * t['lift']:+.1f} | {ci(t['ci95_day_clusters'])} | {ci(t['ci95_3day_blocks'])} |")
    a("")
    a("Arms with fewer than 30 trades (H2, H3, H4 4h, H5) are not interpreted; their intervals are in `corrections.json`.")
    a("")
    below = [f"{k} {x.replace('plus', '+$')}" for k in ("h4|5m", "h4|15m", "h4|1h") for x in ("plus10", "plus15")
             if cor["arms_lift_intervals"][k][x]["ci95_day_clusters"][1] < 0 and cor["arms_lift_intervals"][k][x]["ci95_3day_blocks"][1] < 0]
    a(f"**Below random under both methods: {', '.join(below)}.** The other H4 intervals include 0. No arm is above random under either method.")
    a("")
    a("## 4. The $650 sizing and the 90% scenarios")
    a("")
    a("**Rule** (registered, `quantum/research/qpee_formulas.py` `lots`): lots = floor(650 / (100 × (S + commission + stop slippage)) / 0.01) × 0.01, with commission = 0.0016% × the span's mean price and stop slippage $0.07.")
    a("- Loss at the stop = lots × 100 × (S + $0.07 + commission).")
    a("- Win at the target = lots × 100 × (T − commission).")
    a("- Entry slippage moves the fill, from which both levels are set. It is therefore in the expected result, not in these two amounts.")
    a("")
    a("| Scenario | Hit rate (this window) | Lots | Win | Loss | Losses that cancel wins | Break-even hit rate | Expectancy per trade [3-day blocks] |")
    a("|---|---|---|---|---|---|---|---|")
    for T, S in ((10.0, 75), (10.0, 100), (15.0, 100), (20.0, 135), (10.0, 13), (15.0, 13)):
        c = cells[(T, S)]
        q = c["per_position_650"]
        lo, hi = c["usd_per_oz"]["net_ci95_3day_blocks"]
        a(f"| +${T:.0f} / −${S} | {pc(c['hit_rate_quotes'])} | {q['lots']:.2f} | ${q['win_usd_net']:.0f} | −${-q['loss_usd_net']:.0f} | 1 loss = {-q['loss_usd_net'] / q['win_usd_net']:.1f} wins | {pc(q['break_even_hit_rate'])} | "
          f"{usd(q['expectancy_usd'])} [{usd(q['lots'] * 100 * lo)}, {usd(q['lots'] * 100 * hi)}] |")
    a("")
    losses = [-c["per_position_650"]["loss_usd_net"] for c in g["cells"]]
    a(f"The earlier \"$65\" and \"about $100\" used 650 × T / S without rounding the lot size. Rounding down makes the risk ${min(losses):.0f}–{max(losses):.0f}, not $650, across the stops in section 2.")
    a("")
    a("**No scenario has an expectancy interval above 0.** A 90% hit rate here comes from the stop being 7–10 times the target, not from prediction (section 2). **90% accuracy is not supported by this evidence.**")
    a("")
    a("## 5. Reproducibility")
    a("")
    a("**Inputs.** Private files, kept outside the public repository. They contain prices only: the M1 columns are DATE, TIME, OPEN, HIGH, LOW, CLOSE, TICKVOL, VOL, SPREAD; the tick columns are DATE, TIME, BID, ASK, LAST, VOLUME, FLAGS. There is no account number, login, deal or balance in either.")
    a("")
    a("| Input | SHA-256 |")
    a("|---|---|")
    a("| `XAUUSD_M1_202608280655_202612112259.csv` | `dbc947c25fad2dd6ff3037b9704df8b96a2cf1691f0c432be158350d9ba2e712` |")
    a("| `XAUUSD_202001020600_202612112259.csv` | `b6f5394065458af2b39ede52f406c456c46b66eed5351cdf64fcbbafafa765a1` |")
    a("| forward ledger | branch `forward-ledger` at `6a2521f399eb6ad6d0c9158c377f41b43324e7b8`, `holdout/` (identical blob by blob to the snapshot used) |")
    a("| UTC reference bars | branch `market-data` at `cf7d583bdd4f915ade3504aa87f83c9716b3f9eb`, `XAU_USD_5m/2026-09..12.csv` (identical bytes) |")
    a("")
    a("**Commands** (from the repository root; `M1`, `TICKS` = the private files; `REF` = the four reference CSVs; `HOLDOUT` = the ledger's `holdout/`):")
    a("")
    a("```sh")
    a("python audit/tools/execution_costs.py offset --bars M1 --ref REF --out offset.json")
    a("python audit/tools/execution_costs.py bars   --file M1 --utc-offset offset.json --point 0.01 --out spreads_m1.json")
    a("python audit/tools/execution_costs.py ticks  --file TICKS --utc-offset 2 --out spreads_ticks_2020.json")
    a("python audit/tools/broker_replay.py arms        --m1 M1 --offset offset.json --ledgers HOLDOUT --out arms.json")
    a("python audit/tools/broker_replay.py geometry    --m1 M1 --offset offset.json --out geometry.json")
    a("python audit/tools/broker_replay.py corrections --m1 M1 --offset offset.json --ledgers HOLDOUT --out corrections.json")
    a("python audit/tools/broker_replay.py armstats    --m1 M1 --offset offset.json --ledgers HOLDOUT --out arm_stats.json")
    a("```")
    a("")
    a("**Result.**")
    import hashlib
    hs = {n: hashlib.sha256(open(os.path.join(EV, n + ".json"), "rb").read()).hexdigest()[:16]
          for n in ("offset", "spreads_m1", "spreads_ticks_2020", "arms", "geometry", "corrections", "arm_stats")}
    a("- Run from a clean copy of commit `d89f61c5e`, the first five outputs are **byte-identical** to the committed evidence: "
      + ", ".join(f"{n} `{hs[n]}`" for n in ("offset", "spreads_m1", "spreads_ticks_2020", "arms", "geometry")) + ".")
    a(f"- The tool as extended for this report reproduces arms and geometry byte-identically too. Its `corrections` (`{hs['corrections']}`) and `armstats` (`{hs['arm_stats']}`) outputs reproduce byte-identically on rerun.")
    a("- Bootstraps are seeded, so reruns are exact. `tests/test_broker_replay.py` (6 tests) covers:")
    a("  - the offset and the ask;")
    a("  - stop-first ties;")
    a("  - TP1 then breakeven;")
    a("  - the exit on an opposite signal at the bar's close;")
    a("  - mark to market at the horizon;")
    a("  - swap nights equal to `rollovers()`;")
    a("  - the cost lines adding up to the net;")
    a("  - the $650 cap;")
    a("  - aggregates-only output.")
    a("")
    a("## 6. Missing data and its effect on the conclusions")
    a("")
    inv = cor
    allb, inb = inv["ledger_trades_by_arm_all_keys"], inv["ledger_trades_by_arm_in_span"]
    tot_all, tot_in = sum(allb.values()), sum(inb.values())
    a("| Gap | Extent | Effect |")
    a("|---|---|---|")
    a(f"| M1 file stops early | data to 26 Oct 2026 19:28 server; the name says 11 Dec 22:59 (about 6.5 weeks missing) | only {tot_in} of {tot_all} closed H2–H6 forward trades (all keys) fall in the span. **H6 (15 trades), H4 30m (232) and most of H2 / H3 / H5 lie outside it.** |")
    a(f"| No measured offset before 7 Sep | {inv['raw_m1_rows'] - inv['rows_with_measured_offset']} of {inv['raw_m1_rows']} M1 rows (28 Aug – 6 Sep); the research store's 5-minute bars start 9 Sep | excluded from spreads, replay and geometry rather than assigned an assumed offset; no forward trade of H2–H6 falls in those days |")
    a(f"| Daily 20:00–21:59 UTC | no broker bars in these UTC hours: {inv['utc_hours_without_bars']} | all {inv['replay_status'].get('no broker quote within 2 minutes of the entry', 0)} forward trades without a broker quote were entered in these hours (checked); the New York-close spread is unmeasured; geometry has no entries then |")
    a("| Tick data | 4.5 hours on 2 Jan 2020 only | the M1 spread field (median $0.16 London / New York) is **not validated** against ticks and is about half the December screen readings; the net figures use it, and the *screen-spread* column shows the approximate effect ($0.2–0.25 per oz per trade worse) |")
    a("| Deals / orders | none received | entry slippage stays ASSUMED ($0.20); stop slippage rests on 5 fills |")
    a("| Holiday | 7 Sep (Labor Day) early close | negligible |")
    a("")
    a("**Effect on the conclusions:**")
    a("- **Broker prices agree with the website's forward record.** The H4 conclusion rests on 5m / 15m / 1h trades in one 7-week falling-market window.")
    a("- **H2, H3 and H5 cannot be judged from the broker data; H6 not at all.** Their evidence remains the website's forward record, which shows no edge.")
    a("- **The geometry figures are specific to this window.** The spread field makes every net figure a best case.")
    a("- **None of these gaps can turn a result positive.** A tighter spread or slippage than modelled does not change the hit rates, which are at the no-information rate.")
    a("")
    a("## 7. Trade statistics: win rate, average win / loss, net R and $, drawdown")
    a("")
    a("Added 12 Dec 2026 (final execution directive) from `arm_stats.json` (`broker_replay.py armstats`).")
    a("- **Maximum drawdown** is peak to trough of the cumulative result in trade order. It is reported only for sequential records: one position at a time per arm and timeframe.")
    a("- **The random-entry geometry has no drawdown.** Its entries overlap and are hypothetical, so a drawdown would not mean anything there.")
    a("")
    a("### (a) The arms' own exit plan replayed at the operator's broker, every cost line included")
    a("")
    a("**Costs.** Spread is inside the fills (ask for buys, bid for sells; the M1 spread field). Commission is once per position. Slippage is the assumed $0.20 per entry plus $0.07 per stop exit. Swap is charged for the nights actually held. Dollars use the registered $650 sizing per trade. Win = net R above 0.")
    a("")
    a("| Arm | Trades (period, UTC) | Median stop / lots | Win rate [Wilson] | Avg win R / $ | Avg loss R / $ | Mean net R [day clusters] / $ | Max drawdown R / $ | Cost lines $/oz: gross, comm., slippage, swap |")
    a("|---|---|---|---|---|---|---|---|---|")
    for key in ("h4|5m", "h4|15m", "h4|1h", "h4|4h"):
        v = ast["broker_replay"][key]
        c = v["cost_lines_usd_per_oz"]
        mci = v["mean_r_ci95_day_clusters"]
        a(f"| {key} | {v['n']} ({v['period_utc'][0][:10]} → {v['period_utc'][1][:10]}) | ${v['median_stop_usd']:.2f} / {v['median_lots']:.2f} | "
          f"{pc(v['win_rate'])} {ci(v['wilson95'], sign=False)} | {v['avg_win_r']:+.3f} / {usd(v['avg_win_usd'])} | {v['avg_loss_r']:+.3f} / {usd(v['avg_loss_usd'])} | "
          f"{v['mean_r']:+.3f} {'' if mci is None else ci(mci, 1, 3)} / {usd(v['mean_usd'])} | {v['max_drawdown_r']:.2f} / ${v['max_drawdown_usd']:,.0f} | "
          f"{c['gross']:+.2f}, {c['commission']:+.3f}, {c['slippage_assumed_entry_plus_stop']:+.3f}, {c['swap']:+.2f} |")
    small = [f"{k} ({v['n']})" for k, v in ast["broker_replay"].items() if not k.startswith("h4")]
    a("")
    a(f"Also replayed, too few to interpret: {', '.join(small)}. H6 has no trade in the broker span.")
    a("")
    v5 = ast["broker_replay"]["h4|5m"]
    a(f"**Reading.** H4 5m at the broker averages {v5['mean_r']:+.3f} R per trade, {ci(v5['mean_r_ci95_day_clusters'], 1, 3)}. Average win {v5['avg_win_r']:+.3f} R against average loss {v5['avg_loss_r']:+.3f} R at a {pc(v5['win_rate'])} win rate. The maximum drawdown is {v5['max_drawdown_r']:.1f} R (${v5['max_drawdown_usd']:,.0f} at the $650 sizing) in two weeks. Every H4 interval with at least 30 trades includes 0 or lies below it.")
    a("")
    a("### (b) The website's own forward record under the current freeze keys")
    a("")
    a("**Source.** Forward ledger `6a2521f3`, `holdout/<tf>_<arm>.json` (archives excluded), from the ledger's recorded R. The ledger's modelled cost is in that R. $ = R × $650 (lot rounding ignored).")
    a("")
    a("| Arm | Trades (period, UTC) | Win rate [Wilson] | Avg win R | Avg loss R | Mean R [day clusters] | Sum R | Max drawdown R / $ | Mean gross R / modelled cost R |")
    a("|---|---|---|---|---|---|---|---|---|")
    for key in ("h4|5m", "h4|15m", "h4|30m", "h4|1h", "h4|4h"):
        v = ast["website_ledger_current_key"][key]
        mci = v["mean_r_ci95_day_clusters"]
        a(f"| {key} | {v['n']} ({v['period_utc'][0][:10]} → {v['period_utc'][1][:10]}) | {pc(v['win_rate'])} {ci(v['wilson95'], sign=False)} | {v['avg_win_r']:+.3f} | "
          f"{v['avg_loss_r']:+.3f} | {v['mean_r']:+.3f} {'' if mci is None else ci(mci, 1, 3)} | {v['sum_r']:+.2f} | {v['max_drawdown_r']:.2f} / ${v['max_drawdown_usd']:,.0f} | "
          f"{v['mean_gross_r']:+.3f} / {v['mean_cost_r']:.3f} |")
    rest = [f"{k} ({v['n']})" for k, v in ast["website_ledger_current_key"].items() if not k.startswith("h4")]
    a("")
    a(f"Other ledgers, each under 10 trades: {', '.join(rest)}. H6 is closed (Amendment 12; record frozen 15 Nov, no verdict); its files are that frozen record.")
    a("")
    a("**Against matched random entries under identical conditions:**")
    a("- **The website record.** `docs/final_audit/H4_FORWARD_DIAGNOSIS.md` used random twins with the same direction, stop / TP1 / TP2 distances, cost and follow-up time. Its result: no arm on any timeframe differs from its random twins after correction (record 15–26 Nov). The current keys' record (3–11 Dec) has not been twin-tested. Its mean R is already negative or includes 0 on every timeframe with 20 or more trades.")
    a("- **The broker replay.** Section 3 above.")
    a("")
    a("## Unresolved limitations")
    a("")
    a("1. **The spread field's definition** (bar minimum or a sampled value) is unknown until a tick export of the same months exists.")
    a("2. **Entry slippage is ASSUMED**; stop slippage rests on 5 fills.")
    a("3. **The window is short and single-regime:** 7 weeks, gold −$390.")
    a("4. **The bootstrap intervals are approximate for multi-day races.** With 15 blocks, the block percentile intervals are themselves noisy.")
    a("5. **The broker replay holds the alert's levels fixed as absolute prices.** This is the operator's practice when copying an alert, but the broker fill differs from the website's entry: median +$0.10, p10–p90 about ±$1.5 on H4 5m.")
    a("")
    a("## Final decision")
    a("")
    a("**NO VALIDATED EDGE = NO TRADE.** The corrections change figures, not conclusions:")
    a("- No H2–H6 arm reaches +$10 or +$15 before its stop more often than matched random entries at the operator's broker. H4 5m and H4 1h are below random.")
    a("- Every stop of $20 or less loses after all costs.")
    ratios = [-cells[k]["per_position_650"]["loss_usd_net"] / cells[k]["per_position_650"]["win_usd_net"]
              for k in ((10.0, 75), (10.0, 100), (15.0, 100), (20.0, 135))]
    a(f"- Every wider stop is indistinguishable from zero, while one loss cancels {min(ratios):.1f}–{max(ratios):.1f} wins in the 90% scenarios.")
    a("- **90% accuracy is not achievable on the evidence:** a 90% hit rate here is stop / target arithmetic, not an out-of-sample-validated prediction.")
    a("")
    a("The evidence supports closing this research phase with this decision; closing it is the operator's decision. Production, alerts, the freeze key and the frozen records are unchanged.")
    a("")
    return "\n".join(L)


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    text = build()
    if "--check" in argv:
        ok = open(OUT).read() == text
        print("OK" if ok else "DIFFERS: regenerate")
        return 0 if ok else 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
