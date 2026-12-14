"""QPEE-TF1 study code (quantum/research/qpee_tf1.py) on synthetic ticks only (no network, no HistData file): the
registered tests (research/registrations/QPEE-TF1.json order_of_work 2) — no look-ahead, the tick rule equal to
quantum/mt5.py footprint(), every MISSING rule, the filters, Holm — plus the trading-day bounds, the New York clock slot,
the read-once lock and an end-to-end run with worker invariance."""
import json
import math

import numpy as np
import pandas as pd
import pytest

from quantum import mt5 as M5
from quantum.research import qpee_lb1 as L
from quantum.research import qpee_sw1 as S
from quantum.research import qpee_sweep_data as D
from quantum.research import qpee_tf1 as T
from tests.test_qpee_sw1 import ms, write_ticks


# ------------------------------------------------------------------------------------------------ the tick rule
def test_tick_rule_by_hand():
    #            first  same  up  same  down same  up
    mid = np.array([5.0, 5.0, 6.0, 6.0, 5.5, 5.5, 7.0])
    assert T.tick_dirs(mid).tolist() == [0, 0, 1, 1, -1, -1, 1]       # the first tick and a flat start are not classed
    assert T.tick_dirs(np.array([])).tolist() == [] and T.tick_dirs(np.array([3.0])).tolist() == [0]


def test_tick_rule_equals_mt5_footprint_on_random_ticks():
    """Totals and every level equal quantum/mt5.py footprint() (prices on a binary grid, so both sides see exact mids)."""
    rng = np.random.default_rng(5)
    for trial in range(20):
        n = int(rng.integers(30, 400))
        mid = 1800 + np.cumsum(rng.choice([-0.25, 0.0, 0.0, 0.125, 0.25], n))
        half = rng.choice([0.125, 0.25], n)
        bid, ask = mid - half, mid + half
        t0 = pd.Timestamp("2015-05-04T10:00:00Z")
        ticks = [{"time": (t0 + pd.Timedelta(milliseconds=37 * i + 1)).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                  "bid": float(bid[i]), "ask": float(ask[i])} for i in range(n)]
        fp = M5.footprint(ticks, step=0.5)
        d = T.tick_dirs(T.mid_of(bid, ask))
        assert fp["method"] == "TICK_RULE_PROXY"
        assert (int((d > 0).sum()), int((d < 0).sum())) == (fp["buy"], fp["sell"]), trial
        lv = {}
        for p, x in zip(T.mid_of(bid, ask), d):
            if x:
                e = lv.setdefault(round(math.floor(p / 0.5) * 0.5, 2), [0, 0])
                e[0 if x > 0 else 1] += 1
        assert {x["price"]: [x["buy"], x["sell"]] for x in fp["levels"]} == lv


def test_mid_rounding_noise_is_not_a_move():
    # two quotes with the same bid + ask in HistData's thousandths, decoded as the cache decodes them (integer / 1000):
    # in binary floating point their mids differ by one unit in the last place
    bid, ask = np.array([1955417, 1955461, 1955417]) / 1000.0, np.array([1955541, 1955497, 1955541]) / 1000.0
    raw = (bid + ask) / 2
    assert raw[0] != raw[1]                                               # the noise is real: unrounded, a move
    assert T.tick_dirs(T.mid_of(bid, ask)).tolist() == [0, 0, 0]


# ------------------------------------------------------------------------------------------------ calendar and clock
def test_trading_day_bounds_are_sw1s_17_new_york_rollover_with_dst():
    for day in ("2015-01-06", "2015-05-05", "2015-11-02"):
        td = int((pd.Timestamp(day) - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1))
        s, e = T.day_bounds_ms(td)
        idx = pd.DatetimeIndex([pd.Timestamp(x, unit="ms", tz="UTC") for x in (s - 1, s, e - 1, e)])
        assert S.trading_date(idx).tolist() == [td - 1, td, td, td + 1]


def test_slot_is_the_new_york_clock_in_winter_and_summer():
    jan, jul = ms("2015-01-14 14:30"), ms("2015-07-14 13:30")              # both 09:30 New York
    assert T.slot_of([jan], T.ny_offset_ms(jan))[0] == T.slot_of([jul], T.ny_offset_ms(jul))[0] == 38


# ------------------------------------------------------------------------------------------------ features
def _bar(t0, ups, dns, start_dir=1):
    """Ticks of one bar ending at t0: a seed tick 1 minute before the bar and a first move (start_dir), then the bar's
    moves (ups up-ticks, then dns down-ticks) at 1 s, all near 990."""
    t = [t0 - T.BAR_MS - 60000, t0 - T.BAR_MS - 50000]
    m = [990.0, 990.0 + 0.5 * start_dir]
    for i, s in enumerate([1] * ups + [-1] * dns):
        t.append(t0 - T.BAR_MS + 1000 + i * 1000)
        m.append(m[-1] + 0.25 * s)
    return np.array(t, np.int64), np.array(m)


def test_bar_features_by_hand_and_missing_thresholds():
    t0 = ms("2015-05-05 14:00")
    t, mid = _bar(t0, 15, 5)
    d = T.tick_dirs(mid)
    f = T.bar_features(t, mid, d, t0, d=1, side=-1, level=900.0, kind="sweep")
    up, dn = int((d[(t >= t0 - T.BAR_MS) & (t < t0)] > 0).sum()), int((d[(t >= t0 - T.BAR_MS) & (t < t0)] < 0).sum())
    assert (up, dn) == (15, 5) and f["bar_classed"] == 20 and f["Fd"] == pytest.approx(10 / 20)
    assert f["Fw"] is None and f["beyond_classed"] == 0                  # nothing below 900: MISSING
    f2 = T.bar_features(t, mid, d, t0, d=-1, side=1, level=900.0, kind="break")
    assert f2["Fd"] == pytest.approx(-0.5) and f2["Fw"] is None and f2["beyond_classed"] is None
    t, mid = _bar(t0, 14, 5)                                              # 19 classed: Fd MISSING
    assert T.bar_features(t, mid, T.tick_dirs(mid), t0, 1, -1, 900.0, "sweep")["Fd"] is None


def _sweep_bar(t0, n_beyond=5, n_last=5):
    """A swept high at 1000 (side +1, trade d = -1), by hand. Before the bar: 999.0 then 999.5 (an up-tick: the day's
    direction is up). In the bar: the first n_beyond moves trade above 1000, then three below, then n_last moves in the
    bar's last 5 minutes."""
    beyond = [1000.5, 1001.0, 1000.75, 1000.75, 1001.25][:n_beyond]   # up, up, down, unchanged (= down), up
    below = [999.75, 999.5, 999.75]                                    # down, down, up
    last = [999.5, 999.25, 999.5, 999.0, 998.75][5 - n_last:]          # down, down, up, down, down (when 5)
    t = [t0 - T.BAR_MS - 60000, t0 - T.BAR_MS - 50000]
    t += [t0 - T.BAR_MS + 1000 * (i + 1) for i in range(len(beyond) + len(below))]
    t += [t0 - T.LAST_MS + 1000 * i for i in range(len(last))]
    return np.array(t, np.int64), np.array([999.0, 999.5] + beyond + below + last)


def test_flow_beyond_the_level_and_in_the_last_five_minutes():
    t0 = ms("2015-05-05 14:00")
    t, mid = _sweep_bar(t0)
    d = T.tick_dirs(mid)
    assert d.tolist() == [0, 1, 1, 1, -1, -1, 1, -1, -1, 1, -1, -1, 1, -1, -1]
    f = T.bar_features(t, mid, d, t0, d=-1, side=1, level=1000.0, kind="sweep")
    assert f["beyond_classed"] == 5 and f["Fw"] == pytest.approx(-(-1) * (3 - 2) / 5)        # +0.2: buyers above the high
    assert f["last_classed"] == 5 and f["Fl"] == pytest.approx(-1 * (1 - 4) / 5)             # +0.6: selling into the close
    assert f["bar_classed"] == 13 and f["Fd"] is None                                         # fewer than 20: MISSING
    t2, m2 = _sweep_bar(t0, n_beyond=4)                                                       # 4 beyond the level
    assert T.bar_features(t2, m2, T.tick_dirs(m2), t0, -1, 1, 1000.0, "sweep")["Fw"] is None
    t3, m3 = _sweep_bar(t0, n_last=4)                                                         # 4 in the last 5 minutes
    assert T.bar_features(t3, m3, T.tick_dirs(m3), t0, -1, 1, 1000.0, "sweep")["Fl"] is None
    # a swept low mirrors it: side -1, d = +1, ticks below the level count
    f4 = T.bar_features(t, 2000.0 - mid, T.tick_dirs(2000.0 - mid), t0, d=1, side=-1, level=1000.0, kind="sweep")
    assert f4["beyond_classed"] == 5 and f4["Fw"] == pytest.approx(0.2) and f4["Fl"] == pytest.approx(0.6)


def test_a_tick_exactly_at_the_level_is_not_beyond_it():
    t0 = ms("2015-05-05 14:00")
    t = np.array([t0 - T.BAR_MS + i * 1000 for i in range(12)], np.int64)
    mid = np.array([999.0, 999.5, 1000.0, 999.5, 1000.0, 999.5, 1000.0, 999.5, 1000.0, 999.5, 1000.0, 999.5])
    f = T.bar_features(t, mid, T.tick_dirs(mid), t0, -1, 1, 1000.0 + 1e-12, "sweep")
    assert f["beyond_classed"] == 0 and f["Fw"] is None


# ------------------------------------------------------------------------------------------------ activity N
def test_activity_baseline_window_skips_empty_slots_and_missing_rules():
    days = list(range(100, 130))
    classed = {d: np.zeros(96, np.int64) for d in days}
    ticks = {d: np.zeros(96, np.int64) for d in days}
    for i, d in enumerate(days):
        if i % 3:                                                         # every third day has no tick in slot 40
            classed[d][40], ticks[d][40] = 10 + i, 10 + i
    f = [{"tdate": days[25], "slot": 40, "bar_classed": 60}]
    T.activity(f, days, classed, ticks)
    prev = [10 + i for i in range(5, 25) if i % 3]
    assert f[0]["n_days"] == len(prev) == 13 and f[0]["N"] == pytest.approx(60 / np.median(prev))
    g = [{"tdate": days[12], "slot": 40, "bar_classed": 60}]              # 8 such days in its window: MISSING
    T.activity(g, days, classed, ticks)
    assert g[0]["n_days"] == 8 and g[0]["N"] is None
    for i, d in enumerate(days):                                         # exactly 9, then exactly 10, of the 20 days
        if 5 <= i < 14:
            classed[d][42], ticks[d][42] = 7, 7
        if 5 <= i < 15:
            classed[d][43], ticks[d][43] = 7, 7
    n9, n10 = [{"tdate": days[25], "slot": 42, "bar_classed": 14}], [{"tdate": days[25], "slot": 43, "bar_classed": 14}]
    T.activity(n9, days, classed, ticks)
    T.activity(n10, days, classed, ticks)
    assert (n9[0]["n_days"], n9[0]["N"]) == (9, None) and (n10[0]["n_days"], n10[0]["N"]) == (10, 2.0)
    for d in days:
        classed[d][41], ticks[d][41] = 0, 3                               # ticks, none classed: zero median
    h = [{"tdate": days[25], "slot": 41, "bar_classed": 5}]
    T.activity(h, days, classed, ticks)
    assert h[0]["n_days"] == 20 and h[0]["N"] is None


# ------------------------------------------------------------------------------------------------ filters, verdicts
def test_filters_keep_and_a_missing_feature_says_no():
    f = pd.DataFrame({"kind": ["sweep", "sweep", "sweep", "break", "break", "break", "break"],
                      "Fd": [0.3, -0.2, None, 0.1, 0.1, -0.4, None], "Fw": [0.5, None, -0.1, None, None, None, None],
                      "Fl": [-0.2, 0.4, None, 0.0, 0.0, 0.0, 0.0], "N": [2.0, 0.5, None, 1.5, 0.9, 3.0, 2.0]},
                     index=pd.Index(range(7), name="ev"))
    assert T.keep(f, "TF-S1").tolist() == [True, False, False]
    assert T.keep(f, "TF-S2").tolist() == [False, True, False]
    assert T.keep(f, "TF-B1").tolist() == [True, True, False, False]
    assert T.keep(f, "TF-B2").tolist() == [True, False, False, False]


def fake(days=400, seed=3, good="TF-S1", neg_r=False):
    """Trade rows and features: events the `good` filter keeps win 75% (control 45%), all others 45%. Fl = -Fw."""
    rng = np.random.default_rng(seed)
    rows, feats, k = [], [], 0
    for day in range(days):
        for kind in ("sweep", "break"):
            for _ in range(2):
                fd, fw, nn = float(rng.choice([-0.5, 0.5])), float(rng.choice([-0.5, 0.5])), float(rng.choice([0.5, 2.0]))
                fl = -fw                                                  # TF-S2 keeps exactly the sweeps TF-S1 drops
                ft = {"kind": kind, "Fd": fd, "Fw": fw if kind == "sweep" else None, "Fl": fl, "N": nn, "bar_classed": 50}
                feats.append({"ev": k, **ft})
                kept = bool(T.keep(pd.DataFrame([ft], index=pd.Index([k], name="ev")), good).iloc[0]) \
                    if T.FILTERS[good][0] == kind else False
                for Tp in T.TPS:
                    w = float(rng.random() < (0.75 if kept else 0.45))
                    r = (-0.1 if neg_r else 2.0 * w - 1.0)
                    rows.append({"ev": k, "kind": kind, "entry": T.ENTRY[kind], "T": Tp, "day": day, "taken": True,
                                 "filled": True, "win": w, "r": r, "r_sig": r, "ctrl_win": 0.45, "ctrl_r": -0.1,
                                 "ctrl_status": "+-60", "outcome": "WIN" if w else "LOSS", "r2": r, "S": 13.0,
                                 "mfe": 12.0 * w + 3.0, "mae": 5.0, "minutes_held": 40.0, "improve": np.nan})
                k += 1
    return pd.DataFrame(rows), pd.DataFrame(feats).set_index("ev")


def test_verdicts_holm_pass_fail_and_insufficient():
    df, f = fake()
    v = T.verdicts(df, f)
    assert list(v) == list(T.FILTERS) and all(x["T"] == 10.0 for x in v.values())
    assert v["TF-S1"]["verdict"] == "PASS" and v["TF-S1"]["decided"] >= 300
    assert v["TF-B1"]["verdict"] == "FAIL" and v["TF-S2"]["verdict"] == "FAIL"
    for x in v.values():
        assert x["holm_p"] >= x["lift"]["p_one_sided"] - 1e-12             # Holm never lowers a p-value
    ps = [v[n]["lift"]["p_one_sided"] for n in T.FILTERS]
    assert [v[n]["holm_p"] for n in T.FILTERS] == pytest.approx(T.Q.holm(ps))
    small = T.verdicts(*fake(days=120))                                   # about 120 kept sweeps: fewer than 300 decided
    assert small["TF-S1"]["verdict"] == "INSUFFICIENT"
    neg = T.verdicts(*fake(neg_r=True))                                   # target-first lift but net R below zero
    assert neg["TF-S1"]["verdict"] == "FAIL" and neg["TF-S1"]["lift"]["mean"] > 0


def test_tables_split_kept_and_dropped():
    df, f = fake(days=40)
    tb = T.tables(df, f, [])
    for name, t in tb["filters"].items():
        kept, events = t["kept_events"], t["events"]
        c, dr = t["cells"]["10"], t["dropped"]["10"]
        assert c["signals"] == kept and dr["signals"] == events - kept and kept + dr["signals"] == events
        assert set(t["kept_minus_dropped"]) == {"10", "15", "20"}
    assert set(tb["unfiltered"]) == {f"{e}|{x:g}" for e in ("R1", "E0") for x in T.TPS}
    big = T.tables(*fake(), [])["filters"]
    assert big["TF-S1"]["kept_minus_dropped"]["10"]["diff"] > 0.2                      # kept 75% vs dropped 45%
    assert big["TF-S2"]["kept_minus_dropped"]["10"]["diff"] < -0.2                     # its mirror image


# ------------------------------------------------------------------------------------------------ end to end
def synthetic_cache(tmp_path):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(21)
    t = np.arange(ms("2015-04-12 21:00"), ms("2015-05-15 20:00"), 4000)
    t = t + rng.integers(1, 999, len(t))
    mid = 1200 + np.cumsum(rng.normal(0, 0.07, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in range(2010, 2020):
        D.build_minutes(cache, y)
    return cache


def test_no_look_ahead_ticks_at_or_after_the_close_change_nothing(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = S.load_market(cache, [2015])
    events = [(e, k) for e, k in L.detect(mk.b15) if not e["excluded"]]
    ev, kind = events[len(events) // 2]
    t0 = S.bar_end_ms(ev)
    _, _, f1 = T.day_pass(cache, ev["tdate"], [(0, ev, kind)])
    # rewrite every tick at or after t0 with other prices; ticks before t0 stay
    s, e = T.day_bounds_ms(ev["tdate"])
    hrs = range(s // 3600000, e // 3600000 + 1)
    rng = np.random.default_rng(9)
    changed = 0
    for h in hrs:
        tk = D.hour_ticks(cache, pd.Timestamp(h * 3600, unit="s", tz="UTC").isoformat())
        if tk is None or not len(tk["t"]):
            continue
        late = tk["t"] >= t0
        if late.any():
            changed += int(late.sum())
            bid = np.where(late, tk["bid"] + rng.normal(0, 3, len(tk["t"])).round(3), tk["bid"])
            write_ticks(cache, tk["t"], bid, bid + (tk["ask"] - tk["bid"]))
    assert changed > 1000 and f1[0]["Fd"] is not None and f1[0]["Fl"] is not None      # not a vacuous comparison
    _, _, f2 = T.day_pass(cache, ev["tdate"], [(0, ev, kind)])
    for c in ("Fd", "Fw", "Fl", "bar_classed", "beyond_classed", "last_classed", "slot"):
        assert f1[0][c] == f2[0][c], c
    # the same with the day cut at t0
    t, mid = T.day_ticks(cache, ev["tdate"], end_ms=t0)
    assert (t < t0).all()
    f3 = T.bar_features(t, mid, T.tick_dirs(mid), t0, f1[0]["d"], ev["side"], ev["level"], kind)
    assert {c: f3[c] for c in ("Fd", "Fw", "Fl")} == {c: f1[0][c] for c in ("Fd", "Fw", "Fl")}


def test_run_end_to_end_worker_invariance_and_outputs(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = S.load_market(cache, list(range(2010, 2020)))
    events = L.detect(mk.b15)
    f1 = T.features(mk, events, T.YEARS)
    f2 = T.features(mk, events, T.YEARS, workers=2)
    pd.testing.assert_frame_equal(f1, f2)
    kept = [k for k, (e, _) in enumerate(events) if not e["excluded"]]
    assert sorted(f1.index) == kept and set(f1["kind"]) <= {"sweep", "break"}
    assert f1.loc[f1["kind"] == "break", "Fw"].isna().all()
    assert (f1["bar_classed"] <= f1["bar_ticks"]).all() and f1["Fd"].notna().any()
    res = T.run(cache)
    assert res["reused_code_sha256"]["unchanged_since_registration"] is True
    assert list(res["verdicts"]) == list(T.FILTERS) and res["verdict"] == "NO TICK-FLOW EDGE"
    assert all(v["verdict"] == "INSUFFICIENT" for v in res["verdicts"].values())
    ev_rows = res["tables"]["filters"]["TF-S1"]
    n_sweeps = int((f1["kind"] == "sweep").sum())
    assert ev_rows["events"] == n_sweeps and ev_rows["cells"]["10"]["signals"] + ev_rows["dropped"]["10"]["signals"] == n_sweeps
    assert res["tables"]["unfiltered"]["R1|10"]["signals"] == n_sweeps
    assert T.trial_lines(res, str(tmp_path / "trials.jsonl")) == 4
    lines = [json.loads(x) for x in open(tmp_path / "trials.jsonl")]
    assert [x["unit"] for x in lines] == [f"{n}|10" for n in T.FILTERS] and {x["registration"] for x in lines} == {"QPEE-TF1"}
    # the tables document is generated from the result file, never typed by hand
    from quantum.research import qpee_tf1_report as R
    md = R.render(json.loads(json.dumps(res, default=S._json)))
    assert md.count("**INSUFFICIENT**") == 4 and "**Verdict: NO TICK-FLOW EDGE**" in md
    assert "reused code unchanged since the registration: **yes**" in md and md.count("### TF-") == 4


def test_the_partition_is_read_once_and_the_cache_stays_outside(tmp_path):
    out = tmp_path / "r.json"
    out.write_text("{}")
    with pytest.raises(T.LockedError):
        T.main(["run", "--cache", str(tmp_path / "c"), "--out", str(out)])
    with pytest.raises(SystemExit):
        T.main(["run", "--cache", T.REPO + "/research", "--out", str(tmp_path / "x.json")])
