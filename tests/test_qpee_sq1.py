"""QPEE-SQ1 (quantum/research/qpee_sq1.py) on synthetic data only: the day's sequence by hand-built days (the open in
the middle half, the first previous-day touch as a sweep or a breakout, beyond both / exactly at the level, the 07:00 UTC
Asia cut-off, London's touch of the Asia high / low, New York's touch of the London high / low, the chain, an excluded
bar still counting for the chain), no look-ahead under truncation, the trade rows equal to QPEE-LB1's R1 / E0 rows, the
six-candidate verdicts, the one-read locks, the 2009 data gate, and an end-to-end run with worker invariance."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_lb1 as L
from quantum.research import qpee_nr1 as N
from quantum.research import qpee_sq1 as Q1
from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D
from tests.test_qpee_sw1 import minute_frame, ms, set_bar, write_ticks

UTC = "UTC"


def day2(events, step):
    """The events of trading date 2015-05-05 for one step: [(event, kind)]."""
    d = int((pd.Timestamp("2015-05-05") - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1))
    return [(e, k) for e, k in events if e["tdate"] == d and e["step"] == step]


def base_days(pdh=1210.0, pdl=1190.0):
    """Summer days (17:00 New York = 21:00 UTC). Trading date 2015-05-04 gets a range pdl..pdh; 2015-05-05 opens flat at
    1200 (inside the middle half when pdl..pdh = 1190..1210)."""
    m = minute_frame("2015-05-03 21:00", "2015-05-06 21:00")
    set_bar(m, "2015-05-04 03:00", h=pdh)
    set_bar(m, "2015-05-04 09:00", l=pdl)
    return m


def chain_days(s1_at="2015-05-05 02:00", **kw):
    m = base_days(**kw)
    set_bar(m, s1_at, h=1212.0, c=1205.0)                             # S1: wick above PDH 1210, close back = sweep
    set_bar(m, "2015-05-05 07:30", l=1195.0, c=1198.0)                # S2: London below the Asia low 1199.75, closes below
    set_bar(m, "2015-05-05 11:30", h=1201.5, c=1200.0)                # London's high: its last hour counts
    set_bar(m, "2015-05-05 12:15", h=1203.0, c=1200.0)                # S3: above the London high 1201.5, closes back
    return m


def test_the_full_chain_on_a_middle_open_day():
    ev, cnt = Q1.sequence(M.bars15(chain_days()))
    (s1, k1), = day2(ev, "S1")
    (s2, k2), = day2(ev, "S2")
    (s3, k3), = day2(ev, "S3")
    assert (k1, s1["type"], s1["level"], s1["side"], s1["cond"], s1["c1"]) == ("sweep", "PDH", 1210.0, 1, True, True)
    assert s1["open_pos"] == pytest.approx(0.5)
    assert (k2, s2["type"], s2["level"], s2["side"], s2["cond"]) == ("break", "ASL", 1199.75, -1, True)
    assert (k3, s3["type"], s3["level"], s3["side"], s3["cond"]) == ("sweep", "LOH", 1201.5, 1, True)
    assert s2["t_bar"] == pd.Timestamp("2015-05-05 07:30", tz=UTC) and s3["t_bar"] == pd.Timestamp("2015-05-05 12:15", tz=UTC)
    assert cnt["S1_cond"] >= 1 and cnt["S2_cond"] >= 1 and cnt["S3_cond"] >= 1


def test_the_middle_half_includes_its_bounds():
    assert Q1.c1_of(1205.0, 1210.0, 1190.0) == (True, 0.75) and Q1.c1_of(1195.0, 1210.0, 1190.0) == (True, 0.25)
    assert not Q1.c1_of(1194.4, 1210.0, 1190.0)[0] and not Q1.c1_of(1205.6, 1210.0, 1190.0)[0]   # 22% and 78%


def test_asia_starts_at_22_utc_and_new_york_ends_at_20():
    m = base_days()
    set_bar(m, "2015-05-04 21:30", h=1215.0, c=1200.0)                # trading day 05-05, but before Asia (summer)
    set_bar(m, "2015-05-05 07:30", h=1205.0, c=1203.0)                # London above the Asia high 1200.25: a breakout
    set_bar(m, "2015-05-05 20:15", h=1209.0, c=1200.0)                # after New York: not S3
    ev, _ = Q1.sequence(M.bars15(m))
    (s2, k2), = day2(ev, "S2")
    assert (k2, s2["type"], s2["level"]) == ("break", "ASH", 1200.25)
    assert not day2(ev, "S3")


def test_an_open_outside_the_middle_keeps_the_events_but_not_the_sequence():
    ev, _ = Q1.sequence(M.bars15(chain_days(pdh=1201.0, pdl=1190.0)))      # open 1200 at 91% of the range
    for st in Q1.STEPS:
        (e, _), = day2(ev, st)
        assert e["cond"] is False and e["c1"] is False and e["open_pos"] == pytest.approx(10 / 11)


def test_the_asia_cut_off_is_the_bar_closing_at_07_utc():
    ev, _ = Q1.sequence(M.bars15(chain_days(s1_at="2015-05-05 06:45")))
    assert day2(ev, "S2")[0][0]["cond"] is True                        # the 06:45-07:00 bar is the last Asia bar
    m = chain_days(s1_at="2015-05-05 09:00")                         # S1 in London: its high 1212 is London's high
    set_bar(m, "2015-05-05 13:00", h=1214.0, c=1210.0)                # so New York must trade above 1212 to touch it
    ev, _ = Q1.sequence(M.bars15(m))
    (s1, _), = day2(ev, "S1")
    (s2, _), = day2(ev, "S2")
    (s3, _), = day2(ev, "S3")
    assert s1["cond"] is True and s2["cond"] is False and s3["cond"] is False
    assert s2["t_bar"] == pd.Timestamp("2015-05-05 07:30", tz=UTC)    # London's first touch is still recorded


def test_a_bar_beyond_both_levels_or_closing_at_the_level_ends_the_chain():
    m = chain_days()
    set_bar(m, "2015-05-05 02:00", h=1212.0, l=1188.0, c=1200.0)      # beyond PDH and PDL on one bar
    set_bar(m, "2015-05-05 08:00", l=1185.0, c=1187.0)                # London still takes the (now lower) Asia low
    ev, cnt = Q1.sequence(M.bars15(m))
    assert not day2(ev, "S1") and cnt["S1_both"] == 1
    assert day2(ev, "S2")[0][0]["cond"] is False
    m = chain_days()
    set_bar(m, "2015-05-05 02:00", h=1212.0, c=1210.0)                # closes exactly at PDH
    ev, cnt = Q1.sequence(M.bars15(m))
    assert not day2(ev, "S1") and cnt["S1_at"] == 1 and day2(ev, "S2")[0][0]["cond"] is False


def test_a_breakout_s1_and_an_excluded_s1_both_count_for_the_chain():
    m = chain_days()
    set_bar(m, "2015-05-05 02:00", h=1212.0, c=1211.0)                # closes above PDH = breakout
    ev, _ = Q1.sequence(M.bars15(m))
    (s1, k1), = day2(ev, "S1")
    assert k1 == "break" and s1["cond"] is True and day2(ev, "S2")[0][0]["cond"] is True
    ev, _ = Q1.sequence(M.bars15(chain_days(s1_at="2015-05-04 21:15")))   # inside the daily-break hour
    (s1, _), = day2(ev, "S1")
    assert s1["excluded"] and s1["excl_reason"] == "daily_break"
    assert day2(ev, "S2")[0][0]["cond"] is True and day2(ev, "S3")[0][0]["cond"] is True


def walk_minutes(start, end, seed=5):
    rng = np.random.default_rng(seed)
    m = minute_frame(start, end)
    w = 1200 + np.cumsum(rng.normal(0, 0.12, len(m)))
    for c in ("mo", "mc"):
        m[c] = w
    m["mh"], m["ml"] = w + 0.2, w - 0.2
    for p, off in (("b", -0.1), ("a", 0.1)):
        for c in ("h", "l", "c"):
            m[p + c] = m["m" + c] + off
    return m


def test_no_look_ahead_under_truncation():
    b = M.bars15(walk_minutes("2015-04-26 21:00", "2015-05-22 20:00"))
    full, _ = Q1.sequence(b)
    assert len(full) > 30 and {e["step"] for e, _ in full} == set(Q1.STEPS) and any(e["cond"] for e, _ in full)
    key = lambda x: (x[0]["i"], x[0]["step"], x[1], x[0]["side"], x[0]["level"], x[0]["cond"])  # noqa: E731
    for cut in (500, 913, 1400):
        part, _ = Q1.sequence(b.iloc[:cut])
        assert [key(x) for x in part] == [key(x) for x in full if x[0]["i"] < cut]


def synthetic_cache(tmp_path, years=range(2010, 2020)):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(21)
    t = np.arange(ms("2015-04-12 21:00"), ms("2015-05-15 20:00"), 4000)
    t = t + rng.integers(1, 999, len(t))
    mid = 1200 + np.cumsum(rng.normal(0, 0.07, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in years:
        D.build_minutes(cache, y)
    return cache


def test_trade_rows_equal_qpee_lb1_r1_and_e0_rows(tmp_path):
    cache = synthetic_cache(tmp_path, years=[2015])
    mk = M.load_market(cache, [2015])
    events, _ = Q1.sequence(mk.b15)
    terc = M.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    h1 = L.hour_bars(mk.b15)
    atr, h1_end, tr = N.atr15(mk.b15), h1["end_ms"].to_numpy(), L.trend_1h(h1)
    drop = ["aligned", "step", "cond", "c1", "confirm_bars"]
    n = {"sweep": 0, "break": 0}
    for k, (ev, kind) in enumerate(events):
        if ev["excluded"]:
            continue
        mine = pd.DataFrame(Q1.event_rows(mk, ev, k, kind, terc, b_terc))
        theirs = pd.DataFrame([r for r in L.event_rows(mk, ev, k, kind, terc, b_terc, atr, h1_end, tr)
                               if r["entry"] in ("R1", "E0")])
        pd.testing.assert_frame_equal(mine.drop(columns=[c for c in drop if c in mine]),
                                      theirs.drop(columns=[c for c in drop if c in theirs]), check_like=True)
        n[kind] += 1
    assert n["sweep"] >= 5 and n["break"] >= 5


def fake_rows(days=300, seed=3, good="S1-SW"):
    rng = np.random.default_rng(seed)
    rows, k = [], 0
    for day in range(days):
        for st in Q1.STEPS:
            for kind in ("sweep", "break"):
                key = f"{st}-{'SW' if kind == 'sweep' else 'BR'}"
                cond = bool(rng.random() < 0.5)
                for T in Q1.TPS:
                    w = float(rng.random() < (0.75 if key == good and cond else 0.45))
                    rows.append({"ev": k, "kind": kind, "step": st, "entry": Q1.ENTRY[kind], "T": T, "day": day,
                                 "cond": cond, "taken": True, "filled": True, "win": w, "r": 2.0 * w - 1.0,
                                 "r_sig": 2.0 * w - 1.0, "S": 8.0, "ctrl_win": 0.45, "ctrl_r": -0.1,
                                 "ctrl_status": "+-60", "outcome": "WIN" if w else "LOSS"})
                k += 1
    return pd.DataFrame(rows)


def test_six_candidates_holm_and_the_minimum_decided():
    v = Q1.verdicts(fake_rows(), "development")
    assert set(v) == set(Q1.CANDS) and v["S1-SW"]["verdict"] == "PASS"
    assert all(v[k]["verdict"] == "FAIL" for k in Q1.CANDS if k != "S1-SW")
    assert v["S1-SW"]["no_info_tp_first"] == pytest.approx(8 / 18)
    small = Q1.verdicts(fake_rows(days=120), "development")             # about 60 decided per candidate
    assert small["S1-SW"]["verdict"] == "INSUFFICIENT"
    t = Q1.verdicts(fake_rows(days=120), "test", only={"S1-SW"})
    assert set(t) == {"S1-SW"} and t["S1-SW"]["verdict"] == "PASS"
    raw = {k: v["lift"]["p_one_sided"] for k, v in v.items()}
    kmin = min(raw, key=raw.get)
    assert v[kmin]["holm_p"] == pytest.approx(min(1.0, 6 * raw[kmin]))       # Holm over the six
    neg = fake_rows()
    neg["r"] = neg["win"] * 0.2 - 0.5                                    # wins more often, but loses money
    assert Q1.verdicts(neg, "development")["S1-SW"]["verdict"] == "FAIL"
    eff = Q1.seq_effect(fake_rows(), "S1", "sweep", 10.0)
    assert eff["tp_first"]["diff"] > 0.2 and eff["tp_first"]["ci95"][0] > 0


def test_each_partition_is_read_once_and_2009_needs_a_development_pass_and_the_gate(tmp_path):
    out = tmp_path / "o.json"
    out.write_text("{}")
    for cmd in ("develop", "test"):
        with pytest.raises(Q1.LockedError):
            Q1.main([cmd, "--cache", str(tmp_path / "c"), "--out", str(out), "--dev", "x", "--gate", "y"])
    dev = tmp_path / "dev.json"
    dev.write_text(json.dumps({"registration": Q1.REG, "partition": "development",
                               "verdicts": {k: {"verdict": "FAIL"} for k in Q1.CANDS}}))
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps({"pass": True, "months_kept": ["2009-06"]}))
    with pytest.raises(Q1.LockedError, match="2009 stays sealed"):
        Q1.run("test", str(tmp_path / "c"), dev_path=str(dev), gate_path=str(gate))
    dev.write_text(json.dumps({"registration": Q1.REG, "partition": "development",
                               "verdicts": {"S1-SW": {"verdict": "PASS"}}}))
    gate.write_text(json.dumps({"pass": False, "months_kept": []}))
    with pytest.raises(Q1.LockedError, match="TEST NOT RUN"):
        Q1.run("test", str(tmp_path / "c"), dev_path=str(dev), gate_path=str(gate))


def gate_cache(tmp_path, crossed=False, winter_quiet=22, drop_june=0):
    """2009-06 (summer) and 2009-12 (winter): every trading hour file present, minutes quiet in the daily-break hour."""
    cache = str(tmp_path / "g")
    hours = D.trading_hours("2009-06-01", "2009-06-30").append(D.trading_hours("2009-12-01", "2009-12-31"))
    for ts in hours[drop_june:]:
        p = D.path_for(cache, ts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
    t = []
    for a, b, quiet in (("2009-06-01", "2009-06-30", 21), ("2009-12-01", "2009-12-31", winter_quiet)):
        idx = pd.date_range(a, b, freq="1min", tz=UTC)
        t.append(idx[idx.hour != quiet])
    t = np.concatenate([x.as_unit("s").asi8 for x in t]).astype(np.int64)
    bc = np.full(len(t), 950.0)
    ac = bc + 0.4
    if crossed:
        ac[100] = bc[100] - 0.1
    os.makedirs(os.path.join(cache, "min"), exist_ok=True)
    cols = {c: np.zeros(len(t)) for c in D.COLS}
    cols.update(ac=ac, bc=bc)
    np.savez_compressed(os.path.join(cache, "min", "2009.npz"), t=t, missing=np.array([]), **cols)
    return cache


def test_the_2009_data_gate(tmp_path):
    g = Q1.gate2009(gate_cache(tmp_path))
    assert g["pass"] and g["months_kept"] == ["2009-06", "2009-12"] and "2009-01" in g["months_left_out"]
    assert g["checks"]["utc_dst"]["ny_summer"] == 21 and g["checks"]["utc_dst"]["ny_winter"] == 22
    bad = Q1.gate2009(gate_cache(tmp_path / "x", crossed=True))
    assert not bad["pass"] and bad["checks"]["crossed_quotes"]["crossed_minutes"] == 1
    assert not Q1.gate2009(gate_cache(tmp_path / "w", winter_quiet=21))["pass"]     # the clock check fails
    part = Q1.gate2009(gate_cache(tmp_path / "j", drop_june=15))                    # June about 97% covered
    assert part["months_kept"] == ["2009-12"] and part["months_left_out"][5] == "2009-06"
    none = Q1.gate2009(str(tmp_path / "empty"))
    assert not none["pass"] and "NOT RUN" in none["checks"]["minutes"]["status"]


def test_development_run_end_to_end_and_worker_invariance(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = M.load_market(cache, [2015])
    events, cnt = Q1.sequence(mk.b15)
    assert {(e["step"], k) for e, k in events} >= {("S1", "sweep"), ("S1", "break"), ("S2", "break"), ("S3", "break")}
    df1 = Q1.simulate(mk, events, (2015, 2015))
    df2 = Q1.simulate(mk, events, (2015, 2015), workers=2)
    pd.testing.assert_frame_equal(df1, df2)
    assert set(df1["entry"]) == {"R1", "E0"} and set(df1["T"]) == set(Q1.TPS)
    tk = df1[df1["taken"] == True]
    assert (tk.loc[tk["entry"] == "E0", "S"] - L.SL_S).abs().max() < 1e-6 and (tk["S"] >= M.SMIN - 1e-9).all()
    kept = {k for k, (e, _) in enumerate(events) if not e["excluded"]}
    assert set(df1["ev"]) <= kept and len(kept) < len(events)            # excluded events are never traded
    res = Q1.run("develop", cache)
    assert set(res["verdicts"]) == set(Q1.CANDS) and res["loaded_years"] == list(range(2010, 2020))
    assert res["tables"]["counts"]["days"] > 20 and res["ninety"]["wording"] == "90% is not supported by this data"
    assert res["verdict"].startswith("NO EDGE") or res["verdict"].startswith("PROMISING")
    s1 = res["tables"]["cells"]["S1-sweep|10|all"]
    assert s1["signals"] == int(((df1["step"] == "S1") & (df1["entry"] == "R1") & (df1["T"] == 10.0)).sum())
    assert res["tables"]["cells"]["S1-sweep|10|cond"]["signals"] + res["tables"]["cells"]["S1-sweep|10|not"]["signals"] \
        == s1["signals"]
    assert Q1.trial_lines(res, str(tmp_path / "trials.jsonl")) == 6
    json.dumps(res, default=M._json)
