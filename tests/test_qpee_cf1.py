"""QPEE-CF1 (quantum/research/qpee_cf1.py) on synthetic data only: the two rules come from the original detectors
unchanged (QPEE-SQ1's conditioned S2 breakouts; QPEE-LB1's breakouts that include PWH) and their rows are the original
modules' rows; the per-year data gate; events outside the period or the kept months excluded; the two-rule verdicts
with Holm; the read-once locks; Part B's stored-bar calendar (= qpee_sw1.bars15's), 5-minute fill and race on the
closing side (both = the stop, a gap beyond the stop, 24 h timeout, shorts mirrored), R as qpee_sw1.r_of, matched
random entries of the same ISO week, and the read trigger (30 events of each rule or 2028-12-31)."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_cf1 as C
from quantum.research import qpee_lb1 as L
from quantum.research import qpee_sq1 as Q1
from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D
from tests.test_qpee_sq1 import chain_days
from tests.test_qpee_sw1 import minute_frame, ms, set_bar, write_ticks

UTC = "UTC"


# ------------------------------------------------------------------------------------------------ the two rules
def test_rule_events_take_the_original_detectors_unchanged():
    ev = C.rule_events(M.bars15(chain_days()))                       # the hand-built chain of QPEE-SQ1's tests
    s2 = [e for e, k, r in ev if r == "S2-BR"]
    assert len(s2) == 1 and s2[0]["step"] == "S2" and s2[0]["cond"] and s2[0]["t_bar"] == pd.Timestamp("2015-05-05 07:30", tz=UTC)
    outside = C.rule_events(M.bars15(chain_days(pdh=1201.0, pdl=1190.0)))     # the open is outside the middle half
    assert not [e for e, k, r in outside if r == "S2-BR"]
    assert [e for e, k in Q1.sequence(M.bars15(chain_days(pdh=1201.0, pdl=1190.0)))[0] if e["step"] == "S2" and k == "break"]
    m = minute_frame("2015-04-21 21:00", "2015-05-06 21:00")
    set_bar(m, "2015-04-22 03:00", h=1215.0)
    set_bar(m, "2015-05-05 10:00", h=1216.0, c=1215.5)               # above PMH, PWH, PDH (QPEE-LB1's own test day)
    set_bar(m, "2015-05-06 10:00", h=1218.0, c=1217.0)               # above the previous day's high only (PWH is used up)
    b = M.bars15(m)
    assert [e for e, k in L.detect(b) if k == "break" and "PWH" not in e["all_types"]]   # a breakout LEAD must not take
    lead = [(e, k) for e, k, r in C.rule_events(b) if r == "LEAD"]
    want = [(e, k) for e, k in L.detect(b) if k == "break" and "PWH" in e["all_types"]]
    assert lead and [(e["i"], e["level"], e["type"]) for e, _ in lead] == [(e["i"], e["level"], e["type"]) for e, _ in want]
    assert all(k == "break" and "PWH" in e["all_types"] for e, k in lead)


def synthetic_cache(tmp_path, start="2021-03-07 22:00", end="2021-05-28 20:00"):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(21)
    t = np.arange(ms(start), ms(end), 4000)
    t = t + rng.integers(1, 999, len(t))
    mid = 1800 + np.cumsum(rng.normal(0, 0.09, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in range(C.WARM, C.YEARS_A[1] + 1):
        D.build_minutes(cache, y)
    return cache


def test_rows_are_the_original_modules_rows_and_workers_do_not_change_them(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = M.load_market(cache, [2021])
    events = C.rule_events(mk.b15)
    assert {r for e, _, r in events if not e["excluded"]} == {"S2-BR", "LEAD"}        # both rules are exercised
    df1 = C.simulate_a(mk, events)
    df2 = C.simulate_a(mk, events, workers=2)
    pd.testing.assert_frame_equal(df1, df2)
    terc = M.vol_terciles(mk.b15)
    b_terc = terc.reindex(mk.b15.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    h1 = L.hour_bars(mk.b15)
    from quantum.research import qpee_nr1 as N
    for k, (ev, kind, rule) in enumerate(events):
        if ev["excluded"]:
            continue
        want = Q1.event_rows(mk, ev, k, kind, terc, b_terc) if rule == "S2-BR" else \
            L.event_rows(mk, ev, k, kind, terc, b_terc, N.atr15(mk.b15), h1["end_ms"].to_numpy(), L.trend_1h(h1))
        got = df1[df1["ev"] == k].drop(columns="rule").reset_index(drop=True)
        pd.testing.assert_frame_equal(got[sorted(pd.DataFrame(want).columns)], pd.DataFrame(want)[sorted(pd.DataFrame(want).columns)],
                                      check_dtype=False)
    assert set(df1["entry"]) == {"E0"} and (df1.loc[df1["taken"] == True, "S"] - L.SL_S).abs().max() < 1e-6


def test_events_outside_the_period_or_the_kept_months_are_excluded():
    def ev(ym):
        return {"excluded": False, "excl_reason": "", "month": ym, "t_bar": pd.Timestamp(f"{ym // 100}-{ym % 100:02d}-10", tz=UTC)}
    evs = [(ev(201912), "break", "LEAD"), (ev(202103), "break", "LEAD"), (ev(202104), "break", "S2-BR"), (ev(202612), "break", "LEAD"),
           ({**ev(202105), "excluded": True, "excl_reason": "weekly_open"}, "break", "LEAD")]
    C.mark_out_of_scope(evs, {"2021-04", "2021-05"})
    assert [e["excl_reason"] for e, _, _ in evs] == ["out_of_period", "month_not_covered", "", "out_of_period", "weekly_open"]


# ------------------------------------------------------------------------------------------------ Part A gate
def year_cache(cache, y, crossed=False, seasons=("summer", "winter"), months=None):
    """Every trading hour file of the chosen months present; minutes quiet in 17:00 New York's UTC hour."""
    months = months or range(1, 13)
    for mo in months:
        a = pd.Timestamp(year=y, month=mo, day=1)
        for ts in D.trading_hours(a.strftime("%Y-%m-%d"), (a + pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")):
            p = D.path_for(cache, ts)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").close()
    parts = []
    if "summer" in seasons:
        idx = pd.date_range(f"{y}-06-01", f"{y}-06-28", freq="1min", tz=UTC)
        parts.append(idx[idx.hour != 21])
    if "winter" in seasons:
        idx = pd.date_range(f"{y}-12-01", f"{y}-12-28", freq="1min", tz=UTC) if y != 2026 else \
            pd.date_range(f"{y}-01-05", f"{y}-01-30", freq="1min", tz=UTC)
        parts.append(idx[idx.hour != 22])
    t = np.concatenate([x.as_unit("s").asi8 for x in parts]).astype(np.int64)
    bc = np.full(len(t), 1800.0)
    ac = bc + 0.3
    if crossed:
        ac[7] = bc[7] - 0.1
    os.makedirs(os.path.join(cache, "min"), exist_ok=True)
    cols = {c: np.zeros(len(t)) for c in D.COLS}
    cols.update(ac=ac, bc=bc)
    np.savez_compressed(os.path.join(cache, "min", f"{y}.npz"), t=t, missing=np.array([]), **cols)


def test_the_per_year_gate(tmp_path):
    c = str(tmp_path / "g")
    year_cache(c, 2020)
    year_cache(c, 2021, crossed=True)
    year_cache(c, 2022, seasons=("summer",))                            # one season: that season is checked
    year_cache(c, 2023, months=range(1, 7))                             # July-December not covered
    year_cache(c, 2026, months=range(1, 12))                            # through November only
    june = [ts for ts in D.trading_hours("2020-06-01", "2020-06-30")]
    for ts in june[:int(len(june) * 0.03) + 1]:                          # June 2020 about 97% covered
        os.remove(D.path_for(c, ts))
    g = C.gate_a(c)
    assert "2020-06" not in g["months_kept"] and "2020-05" in g["months_kept"]
    assert 0.95 <= g["years"][2020]["coverage_by_month"]["2020-06"] < 0.99
    assert g["years"][2020]["kept"] and not g["years"][2021]["kept"] and g["years"][2022]["kept"]
    assert g["years"][2023]["kept"] and "2023-07" not in g["months_kept"] and "2023-06" in g["months_kept"]
    assert g["years"][2026]["kept"] and "2026-11" in g["months_kept"] and "2026-12" not in g["years"][2026]["coverage_by_month"]
    assert not g["years"][2024]["kept"] and "NOT RUN" in g["years"][2024]["checks"]["minutes"]["status"]
    assert g["years_kept"] == [2020, 2022, 2023, 2026] and g["pass"]
    os.remove(os.path.join(c, "min", "2026.npz"))
    assert not C.gate_a(c)["pass"]                                       # three years are not enough
    winter_wrong = str(tmp_path / "x")
    os.makedirs(os.path.join(winter_wrong, "min"))
    idx = pd.date_range("2020-12-01", "2020-12-28", freq="1min", tz=UTC)
    idx = idx[idx.hour != 21]                                            # quiet at 21 in winter: the clock is wrong
    cols = {k: np.zeros(len(idx)) for k in D.COLS}
    cols.update(ac=np.full(len(idx), 1.3), bc=np.full(len(idx), 1.0))
    np.savez_compressed(os.path.join(winter_wrong, "min", "2020.npz"), t=idx.as_unit("s").asi8, missing=np.array([]), **cols)
    assert not C.gate_year(winter_wrong, 2020)["checks"]["utc_dst"]["ok"]


# ------------------------------------------------------------------------------------------------ verdicts and locks
def fake_rows(n=200, good="S2-BR", seed=4, r_fn=None):
    rng = np.random.default_rng(seed)
    rows = []
    for k in range(n):
        for rule in C.RULES:
            for T in (10.0, 15.0, 20.0):
                w = float(rng.random() < (0.75 if rule == good else 0.5))
                r = (r_fn or (lambda x: 1.2 * x - 0.6))(w)
                rows.append({"ev": k, "rule": rule, "T": T, "day": k, "year": 2021, "taken": True, "filled": True, "win": w,
                             "r": r, "r_sig": r, "S": 13.0, "ctrl_win": 0.5, "ctrl_r": -0.05, "ctrl_status": "+-60"})
    return pd.DataFrame(rows)


def test_two_rule_verdicts_with_holm():
    v = C.verdicts(fake_rows())
    assert set(v) == {"S2-BR", "LEAD"} and v["S2-BR"]["verdict"] == "PASS" and v["LEAD"]["verdict"] == "FAIL"
    assert v["S2-BR"]["target_s"] == 10.0 and v["LEAD"]["target_s"] == 15.0
    p = {k: x["lift"]["p_one_sided"] for k, x in v.items()}
    kmin = min(p, key=p.get)
    assert v[kmin]["holm_p"] == pytest.approx(min(1.0, 2 * p[kmin]))
    assert C.verdicts(fake_rows(n=20))["S2-BR"]["verdict"] == "INSUFFICIENT"
    assert C.verdicts(fake_rows(r_fn=lambda w: 0.2 * w - 0.6))["S2-BR"]["verdict"] == "FAIL"   # wins, loses money


def test_each_part_is_read_once_and_part_a_needs_its_gate(tmp_path):
    out = tmp_path / "o.json"
    out.write_text("{}")
    for cmd in (["part-a", "--cache", str(tmp_path / "c"), "--gate", "x"], ["part-b", "--store", str(tmp_path)]):
        with pytest.raises(C.LockedError):
            C.main([*cmd, "--out", str(out)])
    g = tmp_path / "g.json"
    g.write_text(json.dumps({"pass": False}))
    with pytest.raises(C.LockedError, match="PART A NOT RUN"):
        C.part_a(str(tmp_path / "c"), str(g))


def test_part_a_end_to_end(tmp_path):
    cache = synthetic_cache(tmp_path)
    g = tmp_path / "g.json"
    g.write_text(json.dumps({"pass": True, "years_kept": [2021], "months_kept": ["2021-04"]}))
    res = C.part_a(cache, str(g))
    assert res["loaded_years"] == list(range(2019, 2027)) and set(res["verdicts"]) == {"S2-BR", "LEAD"}
    ev = res["tables"]["events"]
    assert sum(x["excluded_by_reason"].get("month_not_covered", 0) for x in ev.values()) > 0      # May is not kept
    assert C.trial_lines(res, str(tmp_path / "t.jsonl")) == 2
    json.dumps(res, default=M._json)


# ------------------------------------------------------------------------------------------------ Part B
def test_stored_bar_calendar_equals_bars15():
    m = minute_frame("2015-05-01 20:00", "2015-05-06 21:00")
    ref = M.bars15(m)
    g = m.resample("15min", label="left", closed="left")
    df = pd.DataFrame({"open": g["mo"].first(), "high": g["mh"].max(), "low": g["ml"].min(), "close": g["mc"].last()}).dropna()
    got = C.calendar15(df).loc[ref.index]
    for col in ("tdate", "week", "hour", "min_into_day", "first_of_week"):
        assert np.array_equal(got[col].to_numpy(), ref[col].to_numpy()), col
    assert (M.exclusion(C.calendar15(df)) != "missing_ticks").all()


def b5_of(rows, t0="2026-12-22 10:00", hour=None):
    idx = pd.date_range(t0, periods=len(rows), freq="5min", tz=UTC)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    return C.bars5(df)


def test_fill_is_the_next_5_minute_open_plus_half_the_spread():
    b = b5_of([(3600.0, 3601, 3599, 3600)] * 6)
    s = 1.0
    j, t_f, px = C.fill_b(b, ms("2026-12-22 10:01"), 1, s)
    hs = M.spread_today(10) / 2
    assert j == 1 and t_f == ms("2026-12-22 10:05") and px == pytest.approx(3600 + hs)
    assert C.fill_b(b, ms("2026-12-22 10:01"), -1, s)[2] == pytest.approx(3600 - hs)
    assert C.fill_b(b, ms("2026-12-22 11:00"), 1, s) is None


def test_race_on_the_closing_side():
    s, hs = 1.0, M.spread_today(10) / 2
    fill = 3600.0 + hs                                                   # a long filled at the ask
    sl, tp = fill - 13, fill + 10
    win = b5_of([(3600, 3601, 3599, 3600), (3600, tp + hs + 0.01, 3599, 3605)])
    assert C.race_b(win, 0, 1, fill, sl, (tp,), s)[0][:1] == ("WIN",)
    short_of = b5_of([(3600, 3601, 3599, 3600), (3600, tp + hs - 0.01, 3599, 3605)])   # mid reaches tp, the bid does not
    assert C.race_b(short_of, 0, 1, fill, sl, (tp,), s)[0][0] == "TIMEOUT"
    both = b5_of([(3600, tp + hs + 1, sl + hs - 1, 3600)])
    assert C.race_b(both, 0, 1, fill, sl, (tp,), s)[0][0] == "AMBIGUOUS"
    gap = b5_of([(3600, 3601, 3599, 3600), (sl + hs - 2, 3590, sl + hs - 3, 3589)])
    r = C.race_b(gap, 0, 1, fill, sl, (tp,), s)[0]
    assert r[0] == "LOSS" and r[2] == pytest.approx(sl - 2)               # filled at the open beyond the stop
    flat = b5_of([(3600, 3601, 3599, 3600)] * (12 * 25))
    r = C.race_b(flat, 0, 1, fill, sl, (tp,), s)[0]
    assert r[0] == "TIMEOUT" and r[1] < ms("2026-12-22 10:00") + C.HORIZON_MS
    sfill = 3600.0 - hs                                                  # a short filled at the bid, exits on the ask
    ssl, stp = sfill + 13, sfill - 10
    sw = b5_of([(3600, 3601, stp - hs - 0.01, 3595)])
    assert C.race_b(sw, 0, -1, sfill, ssl, (stp,), s)[0][0] == "WIN"
    sl_hit = b5_of([(3600, ssl - hs + 0.01, 3599, 3605)])
    assert C.race_b(sl_hit, 0, -1, sfill, ssl, (stp,), s)[0][0] == "LOSS"


def test_trade_r_is_qpee_sw1_r_of():
    s, hs = 1.0, M.spread_today(10) / 2
    b = b5_of([(3600, 3600.5, 3599.5, 3600)] + [(3600, 3600 + hs + 10.5 + hs, 3599, 3605)] * 3)
    tr = C.trade_b(b, ms("2026-12-22 09:59"), 1, s)
    x = tr["res"][10.0]
    assert x["outcome"] == "WIN"
    assert x["r"] == pytest.approx(M.r_of(None, 1, tr["fill"], tr["sl"], ("WIN", ms("2026-12-22 10:05"), tr["fill"] + 10), tr["t_fill"], s, "today"))
    assert x["r"] > 0


def test_matched_random_entries_are_same_week_other_days_near_the_clock_time():
    idx = pd.date_range("2026-12-21 23:00", "2026-12-25 21:55", freq="5min", tz=UTC)
    df = pd.DataFrame({"open": 3600.0, "high": 3600.5, "low": 3599.5, "close": 3600.0}, index=idx)
    b = C.bars5(df)
    t_f = ms("2026-12-23 10:00")
    v, status = C.control_b(b, t_f, int(M.tdate_of_ms(t_f)), int(b["week"][np.searchsorted(b["t"], t_f)]), 1, 1.0)
    assert status == "+-60" and v[10.0]["tp_first"] is None              # flat: every candidate times out
    one_day = df[df.index < "2026-12-22 21:00"]
    b1 = C.bars5(one_day)
    t1 = ms("2026-12-22 10:00")
    assert C.control_b(b1, t1, int(M.tdate_of_ms(t1)), int(b1["week"][0]), 1, 1.0) == (None, "excluded (<5 candidates)")


def test_control_candidates_same_week_other_days_within_an_hour():
    idx = pd.date_range("2026-12-20 23:00", "2027-01-01 21:55", freq="5min", tz=UTC)
    b = C.bars5(pd.DataFrame({"open": 3600.0, "high": 3600.5, "low": 3599.5, "close": 3600.0}, index=idx))
    t_f = ms("2026-12-23 10:00")
    td, wk = int(M.tdate_of_ms(t_f)), int(b["week"][np.searchsorted(b["t"], t_f)])
    cand, status = C.control_candidates(b, t_f, td, wk)
    assert status == "+-60" and len(cand) > 5
    tc = b["t"][cand]
    mins = (tc // 60000) % 1440
    assert (np.abs(mins - 600) <= 60).all()                              # within an hour of 10:00
    assert (b["tdate"][cand] != td).all() and (b["week"][cand] == wk).all()
    assert pd.Timestamp(int(tc.max()), unit="ms", tz=UTC) < pd.Timestamp("2026-12-26", tz=UTC)   # not the next ISO week
    early = ms("2026-12-23 23:30")                                       # few bars within an hour: widened to two
    assert C.control_candidates(b, early, int(M.tdate_of_ms(early)), wk)[1] in ("+-60", "+-120")


def store(tmp_path, days=10):
    d = tmp_path / "store"
    for name, freq in (("XAU_USD_15m", "15min"), ("XAU_USD_5m", "5min")):
        os.makedirs(d / name, exist_ok=True)
        idx = pd.date_range("2026-12-01", periods=int(days * 1440 / int(freq[:-3])), freq=freq, tz=UTC)
        rng = np.random.default_rng(3)
        c = 3600 + np.cumsum(rng.normal(0, 1.0, len(idx)))
        df = pd.DataFrame({"datetime": idx, "open": c, "high": c + 1.5, "low": c - 1.5, "close": c + 0.2, "volume": ""})
        df.to_csv(d / name / "2026-12.csv", index=False)
    return str(d)


def test_part_b_reads_once_at_30_events_each_or_on_the_deadline(tmp_path):
    st = store(tmp_path, days=28)
    cnt = C.count_b(st)
    assert set(cnt["events_matured"]) == {"S2-BR", "LEAD"}
    assert not C.read_allowed({"S2-BR": 30, "LEAD": 29}, "2027-06-01") and C.read_allowed({"S2-BR": 30, "LEAD": 30}, "2027-06-01")
    assert C.read_allowed({"S2-BR": 0, "LEAD": 0}, C.B_DEADLINE)
    with pytest.raises(C.LockedError, match="read once"):
        C.part_b(st, today="2027-01-15")
    b15, _ = C.store_frames(st)
    start = pd.Timestamp(C.B_START, tz=UTC)
    fw, every = C.forward_events(b15), C.rule_events(b15)
    assert all(e["t_bar"] >= start for e, _, _ in fw) and any(e["t_bar"] < start for e, _, _ in every)
    res = C.part_b(st, today="2029-01-01")
    assert res["part"] == "B" and set(res["verdicts"]) == {"S2-BR", "LEAD"}
    assert all(v["verdict"] == "INSUFFICIENT" for v in res["verdicts"].values())
    json.dumps(res, default=M._json)


def test_tables_are_generated_from_the_result_files(tmp_path):
    import contextlib
    import io
    from quantum.research import qpee_cf1_report as R
    cache = synthetic_cache(tmp_path)
    d = tmp_path / "r"
    d.mkdir()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(d)]) == 1
    gate = {"pass": True, "years_kept": [2021], "months_kept": ["2021-04"], "years": {"2021": {"kept": True, "months_kept": ["2021-04"],
            "checks": {"crossed_quotes": {"crossed_minutes": 0}, "utc_dst": {"ok": True}}}}}
    (d / "qpee_cf1_gate_a.json").write_text(json.dumps(gate))
    res = C.part_a(cache, str(d / "qpee_cf1_gate_a.json"))
    json.dump(res, open(d / "qpee_cf1_part_a.json", "w"), default=M._json)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(d)]) == 0
    md = buf.getvalue()
    assert "## Part A: replication" in md and md.count("**INSUFFICIENT**") + md.count("**FAIL**") + md.count("**PASS**") == 2
    assert "Not read yet" in md
