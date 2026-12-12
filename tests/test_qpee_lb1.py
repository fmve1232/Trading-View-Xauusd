"""QPEE-LB1 (quantum/research/qpee_lb1.py) on synthetic data only: month levels, the 1-hour swing level's timing and
replacement, the level hierarchy, sweeps and breakouts on one bar, H2's confirmation bar and stop, the trend rule's
timing, no look-ahead under truncation, family verdicts, the one-run lock and an end-to-end run with worker invariance."""
import json

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_lb1 as L
from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D
from tests.test_qpee_sw1 import minute_frame, ms, set_bar, write_ticks

UTC = "UTC"


def at(events, t, kind):
    return [e for e, k in events if k == kind and e["t_bar"] == pd.Timestamp(t, tz=UTC)]


def test_previous_month_levels_rank_first_and_one_bar_can_sweep_and_break():
    m = minute_frame("2015-04-21 21:00", "2015-05-06 21:00")
    set_bar(m, "2015-04-22 03:00", h=1215.0)                          # April high (an earlier week than the previous one)
    set_bar(m, "2015-04-22 09:00", l=1185.0)                          # April low
    set_bar(m, "2015-05-05 10:00", h=1216.0, c=1215.5)                # closes above PMH 1215, PWH / PDH 1200.25 and SWH
    set_bar(m, "2015-05-06 10:00", l=1184.0, c=1186.0)                # sweeps PML 1185, closes below PWL / PDL 1199.75
    ev = L.detect(M.bars15(m))
    up = at(ev, "2015-05-05 10:00", "break")
    assert len(up) == 1 and up[0]["type"] == "PMH" and up[0]["level"] == 1215.0 and up[0]["group"] == "MAJOR"
    assert {"PMH", "PWH", "PDH", "SWH"} <= set(up[0]["all_types"])
    sw = at(ev, "2015-05-06 10:00", "sweep")
    br = at(ev, "2015-05-06 10:00", "break")
    assert len(sw) == 1 and sw[0]["type"] == "PML" and sw[0]["side"] == -1 and sw[0]["level"] == 1185.0
    assert len(br) == 1 and br[0]["type"] == "PWL" and set(br[0]["all_types"]) == {"PWL", "PDL"}
    # April has no previous month in the data: no month level before May
    assert not [e for e, k in ev if e["type"] in ("PMH", "PML") and e["t_bar"].month == 4]


def test_swing_level_is_known_only_after_five_closed_hours_and_is_replaced():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-05 03:00", h=1206.0)                          # a strict 1-hour pivot high at 03:00
    set_bar(m, "2015-05-05 12:00", h=1204.0)                          # a later, lower pivot high at 12:00
    sw = L.swing_levels(L.hour_bars(M.bars15(m)))
    assert (ms("2015-05-05 09:00"), 1, 1206.0) in sw                   # live at the END of the 5th hour after it
    assert (ms("2015-05-05 18:00"), 1, 1204.0) in sw
    set_bar(m, "2015-05-05 19:00", c=1205.0)                          # above the newer swing, below the replaced one
    ev = L.detect(M.bars15(m))
    br = at(ev, "2015-05-05 19:00", "break")
    assert len(br) == 1 and br[0]["type"] == "SWH" and br[0]["level"] == 1204.0 and br[0]["group"] == "SWING"
    m2 = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m2, "2015-05-05 03:00", h=1206.0)
    set_bar(m2, "2015-05-05 09:00", c=1206.5)                         # the first bar after the swing is known
    br2 = at(L.detect(M.bars15(m2)), "2015-05-05 09:00", "break")
    assert len(br2) == 1 and br2[0]["type"] == "SWH" and br2[0]["level"] == 1206.0


def test_no_look_ahead_under_truncation():
    rng = np.random.default_rng(5)
    m = minute_frame("2015-04-26 21:00", "2015-05-15 20:00")
    walk = 1200 + np.cumsum(rng.normal(0, 0.08, len(m)))
    for c in ("mo", "mc"):
        m[c] = walk
    m["mh"], m["ml"] = walk + 0.2, walk - 0.2
    for p, off in (("b", -0.1), ("a", 0.1)):
        for c in ("h", "l", "c"):
            m[p + c] = m["m" + c] + off
    b = M.bars15(m)
    full = L.detect(b)
    assert len(full) > 20 and {e["group"] for e, _ in full} == {"MAJOR", "SWING"}
    for cut in (400, 777, 1100):
        part = L.detect(b.iloc[:cut])
        key = lambda x: (x[0]["i"], x[1], x[0]["side"], x[0]["type"], x[0]["level"])  # noqa: E731
        assert [key(x) for x in part] == [key(x) for x in full if x[0]["i"] < cut]


def test_h2_confirmation_bar_and_stop():
    b = pd.DataFrame({"h": [1201.0, 1201.0, 1201.0, 1201.0, 1201.5, 1201.0, 1201.8, 1202.5, 1202.0],
                      "l": [1199.0, 1199.0, 1199.0, 1199.0, 1199.0, 1195.0, 1198.0, 1199.5, 1200.0],
                      "c": [1200.0, 1200.0, 1200.0, 1200.0, 1200.0, 1199.0, 1201.0, 1202.0, 1201.0]})
    atr = np.full(len(b), 2.0)
    i, ref = L.h2c_trigger(b, atr, {"i": 5, "side": -1})              # sell-side sweep at bar 5 -> long
    assert i == 7 and ref == pytest.approx(1195.0 - 0.2)              # close 1202 > high[6] 1201.8; min low 5..7 - 0.1 ATR
    flat = b.copy()
    flat.loc[6:, "c"] = 1199.0
    assert L.h2c_trigger(flat, atr, {"i": 5, "side": -1}) is None    # no confirmation within the sweep bar + 3
    assert L.bounded_stop(1195.0, 1, 1202.0, 1.0) == (1195.0, True)  # 7 s: kept
    assert L.bounded_stop(1199.0, 1, 1202.0, 1.0) == (1197.0, True)  # 3 s: widened to 5 s
    assert L.bounded_stop(1160.0, 1, 1202.0, 1.0)[1] is False         # 42 s: not taken
    assert L.bounded_stop(1203.0, 1, 1202.0, 1.0)[1] is False         # fill beyond the stop: not taken


def test_trend_rule_reads_only_closed_hours_and_warms_up():
    idx = pd.date_range("2015-01-05 00:00", periods=400, freq="1h", tz=UTC)
    c = np.r_[np.full(300, 1200.0), np.linspace(1200, 1300, 100)]
    h1 = pd.DataFrame({"h": c + 1, "l": c - 1, "c": c}, index=idx)
    h1["end_ms"] = ((idx + pd.Timedelta(hours=1)).as_unit("ms").asi8).astype(np.int64)
    tr = L.trend_1h(h1)
    assert not tr[:L.WARMUP_1H].any() and tr[-1] == 1
    end = h1["end_ms"].to_numpy()
    assert L.trend_at(end, tr, int(end[-1])) == 1                      # the last bar is known at its end
    tr2 = tr.copy()
    tr2[-1] = -1
    assert L.trend_at(end, tr2, int(end[-1]) - 1) == tr2[-2]          # one ms earlier: the previous bar


def fake_rows(days=120, seed=1):
    rng = np.random.default_rng(seed)
    rows, k = [], 0
    for day in range(days):
        for grp in ("MAJOR", "SWING"):
            for entry, kind in (("R1", "sweep"), ("H2C", "sweep"), ("E0", "break")):
                typ = "PWH" if (grp == "MAJOR" and entry == "E0") else ("PDL" if grp == "MAJOR" else "SWL")
                aligned = bool(rng.random() < 0.5)
                good = grp == "MAJOR" and entry == "R1"
                for T in L.TPS:
                    w = float(rng.random() < (0.7 if good else 0.45))
                    rows.append({"ev": k, "kind": kind, "group": grp, "type": typ, "has_pwh": typ == "PWH",
                                 "entry": entry, "T": T, "day": day,
                                 "taken": True, "filled": True, "aligned": aligned, "win": w, "r": 2.0 * w - 1.0,
                                 "r_sig": 2.0 * w - 1.0, "ctrl_win": 0.45, "ctrl_r": -0.1, "ctrl_status": "+-60",
                                 "outcome": "WIN" if w else "LOSS", "session": "london"})
                k += 1
    return pd.DataFrame(rows)


def test_family_verdicts_lead_and_insufficient():
    v = L.verdicts(fake_rows())
    assert len(v) == 2 * (4 + 2 + 4 + 2) + 1 and v[L.LEAD]["family"] == "LEAD"
    assert v["MAJOR-R1|15"]["verdict"] == "PASS" and v["MAJOR-R1|15"]["family"] == "MS"
    assert v["SWING-E0|20"]["verdict"] == "FAIL" and v["SWING-E0|20"]["family"] == "SB"
    assert v["MAJOR-R1T|15"]["decided"] < v["MAJOR-R1|15"]["decided"]   # the trend variant is a subset
    assert all(x.get("mde_lift") is not None for x in v.values())
    tiny = L.verdicts(fake_rows(days=10))
    assert tiny["MAJOR-R1|15"]["verdict"] == "INSUFFICIENT"


def test_test_years_are_read_once(tmp_path):
    out = tmp_path / "t.json"
    out.write_text("{}")
    with pytest.raises(L.LockedError):
        L.main(["test", "--cache", str(tmp_path / "c"), "--out", str(out)])


def synthetic_cache(tmp_path):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(21)
    t = np.arange(ms("2015-04-12 21:00"), ms("2015-05-15 20:00"), 4000)
    t = t + rng.integers(1, 999, len(t))
    mid = 1200 + np.cumsum(rng.normal(0, 0.07, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in range(2010, 2018):
        D.build_minutes(cache, y)
    return cache


def test_development_run_end_to_end_and_worker_invariance(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = M.load_market(cache, [2015])
    events = L.detect(mk.b15)
    kinds = {(e["group"], k) for e, k in events}
    assert {("MAJOR", "break"), ("SWING", "break"), ("SWING", "sweep")} <= kinds
    df1 = L.simulate(mk, events, (2015, 2015))
    df2 = L.simulate(mk, events, (2015, 2015), workers=2)
    pd.testing.assert_frame_equal(df1, df2)
    assert set(df1["entry"]) == {"R1", "H2C", "E0"} and set(df1["T"]) == set(L.TPS)
    tk = df1[df1["taken"] == True]
    assert (tk["S"] >= M.SMIN - 1e-9).all() and (tk.loc[tk["entry"] == "E0", "S"] - L.SL_S).abs().max() < 1e-6
    assert (df1.loc[df1["entry"] == "H2C", "confirm_bars"].dropna().between(0, L.CONFIRM)).all()
    res = L.run("develop", cache)
    assert set(res["verdicts"]) == {f"{g}-{e}|{T:g}" for g, es in L.FAMILIES.values() for e in es for T in L.TEST_TPS} | {L.LEAD}
    assert res["loaded_years"] == list(range(2010, 2018)) and res["ninety"]["wording"] == "90% is not supported by this data"
    assert res["tables"]["trading_days"] > 20 and all(0 < v["per_trading_day"] < 20 for v in res["tables"]["events"].values())
    lead = res["tables"]["cells"][L.LEAD]
    assert lead["signals"] == int(((df1["entry"] == "E0") & (df1["T"] == 15.0) & df1["has_pwh"]).sum())
    assert L.trial_lines(res, str(tmp_path / "trials.jsonl")) == 25
    json.dumps(res, default=M._json)
    # the results document is generated from the result file, never typed by hand
    import contextlib
    import io
    from quantum.research import qpee_lb1_report as R
    (tmp_path / "r").mkdir()
    json.dump(res, open(tmp_path / "r" / "qpee_lb1_development.json", "w"), default=M._json)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(tmp_path / "r")]) == 0
    md = buf.getvalue()
    assert "## Development 2010" in md and "Not run yet" in md and md.count("**INSUFFICIENT**") + md.count("**FAIL**") \
        + md.count("**PASS**") == 25
