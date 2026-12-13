"""QPEE-NR1 (quantum/research/qpee_nr1.py) on synthetic data only: current-day high / low eligibility, breakouts and
current-day sweeps by hand, the session end, retests by horizon, the pullback-band limit (price, causal running
extreme, cancellation), the sealed lock, family verdicts, worker-count invariance and an end-to-end development run."""
import json

import numpy as np
import pandas as pd
import pytest

from quantum.research import qpee_nr1 as N
from quantum.research import qpee_sw1 as M
from quantum.research import qpee_sweep_data as D
from tests.test_qpee_sw1 import minute_frame, ms, set_bar, write_ticks

UTC = "UTC"


def two_days():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-04 02:00", h=1210.0, l=1190.0)                 # day A extremes far away: PDH 1210, PDL 1190
    set_bar(m, "2015-05-05 02:00", h=1203.0)                           # day B running high, set at its bar 20
    return m


def test_current_day_high_breakout_needs_age_and_day_length():
    m = two_days()
    set_bar(m, "2015-05-05 04:00", c=1203.5)                           # 8 bars after the high: eligible
    br, sw = N.detect(M.bars15(m))
    e = [x for x in br if x["t_bar"] == pd.Timestamp("2015-05-05 04:00", tz=UTC)]
    assert len(e) == 1 and e[0]["type"] == "CDH" and e[0]["side"] == 1 and e[0]["level"] == 1203.0
    assert e[0]["origin"] == pytest.approx(1199.75) and e[0]["dist_atr"] > 0
    m2 = two_days()
    set_bar(m2, "2015-05-05 02:45", c=1203.5)                          # 3 bars after the high: not yet a level
    br2, _ = N.detect(M.bars15(m2))
    assert not [x for x in br2 if x["type"] == "CDH" and x["t_bar"].hour == 2]


def test_current_day_low_sweep():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-04 02:00", h=1210.0, l=1190.0)
    set_bar(m, "2015-05-05 02:00", l=1197.0)
    set_bar(m, "2015-05-05 04:00", l=1196.5, c=1198.0)                 # wick below, close back inside
    _, sw = N.detect(M.bars15(m))
    e = [x for x in sw if x["t_bar"] == pd.Timestamp("2015-05-05 04:00", tz=UTC)]
    assert len(e) == 1 and e[0]["type"] == "CDL" and e[0]["side"] == -1 and e[0]["level"] == 1197.0


def test_previous_day_breakout_outranks_current_day():
    m = minute_frame("2015-05-03 21:00", "2015-05-05 21:00")
    set_bar(m, "2015-05-04 02:00", h=1202.0)                           # PDH 1202
    set_bar(m, "2015-05-05 02:00", h=1201.0)                           # CDH 1201
    set_bar(m, "2015-05-05 04:00", c=1203.0)                           # closes above both
    br, _ = N.detect(M.bars15(m))
    e = [x for x in br if x["t_bar"] == pd.Timestamp("2015-05-05 04:00", tz=UTC)]
    assert len(e) == 1 and e[0]["type"] == "PDH" and set(e[0]["all_types"]) == {"PDH", "CDH"}


def test_session_end():
    f = lambda t: str(pd.Timestamp(N.session_end_ms(ms(t)), unit="ms", tz=UTC))  # noqa: E731
    assert f("2015-05-05 06:59") == "2015-05-05 07:00:00+00:00"
    assert f("2015-05-05 07:00") == "2015-05-05 12:00:00+00:00"
    assert f("2015-05-05 21:30") == "2015-05-05 22:00:00+00:00"
    assert f("2015-05-05 23:00") == "2015-05-06 07:00:00+00:00"


def test_retest_horizons():
    m = minute_frame("2015-05-05 08:00", "2015-05-05 18:00", base=1205.0)
    m.loc["2015-05-05 10:20", ["ml"]] = 1202.9                         # back to the level 20 minutes after t0
    mk = M.Market("unused", m, M.bars15(m))
    tr = N.touched(mk, ms("2015-05-05 10:00"), 1203.0, 1)
    assert (tr[15], tr[30], tr[60], tr[240], tr["session"]) == (False, True, True, True, True)
    assert tr["minutes"] == pytest.approx(20.0)
    tr2 = N.touched(mk, ms("2015-05-05 10:00"), 1202.0, 1)
    assert not any(tr2[h] for h in (15, 30, 60, 240, "session")) and np.isnan(tr2["minutes"])


def band_market():
    """Flat 1201 before 10:00; a rise to 1207 by 10:10 (completed minutes); a decline to 1200 by 10:40."""
    m = minute_frame("2015-05-05 08:00", "2015-05-05 18:00", base=1201.0, half=0.05)
    t = pd.date_range("2015-05-05 10:00", "2015-05-05 10:59", freq="1min", tz=UTC)
    path = np.r_[np.linspace(1201.5, 1207.0, 11), np.linspace(1206.8, 1200.0, 30), np.full(19, 1200.0)]
    for k, ts in enumerate(t):
        m.loc[ts, ["mo", "mc"]] = path[k]
        m.loc[ts, "mh"], m.loc[ts, "ml"] = path[k] + 0.05, path[k] - 0.05
    return m


def band_event(L=1203.0, origin=1199.0):
    return {"t_bar": pd.Timestamp("2015-05-05 09:45", tz=UTC), "i": None, "side": 1, "level": L, "origin": origin,
            "high": 1201.05, "low": 1200.95, "close": 1201.0, "s": 1201.0 / 3600, "bar_ms": 900000}


def test_band_limit_price_and_causal_extreme():
    m = band_market()
    mk = M.Market("unused", m, M.bars15(m))
    ev = band_event()
    ev["i"] = int(np.searchsorted(mk.b15.index, ev["t_bar"]))
    k, px = N.band_fill(mk, ev, 0.5)
    E = 1207.05                                                        # the completed minutes' highest mid high
    assert px == pytest.approx(E - 0.5 * (E - 1199.0))
    half = M.spread_today(np.array([10]))[0] / 2 * ev["s"]
    t_fill = pd.Timestamp(int(mk.t[k]), unit="s", tz=UTC)
    assert m.loc[t_fill, "ml"] + half <= px                             # the ask reached the buy limit in that minute
    prev = pd.Timestamp(int(mk.t[k - 1]), unit="s", tz=UTC)
    assert m.loc[prev, "ml"] + half > px                                # and not one minute earlier
    k2, px2 = N.band_fill(mk, ev, 0.55)
    assert k2 > k and px2 < px                                          # deeper: later and lower
    assert N.cancel_ms(mk, ev) == ms("2015-05-05 10:30")                # the 10:15 bar closes back below 1203
    assert N.band_fill(mk, ev, 0.786) is None                           # 0.786 would be reached after the cancel
    assert N.band_fill(mk, {**ev, "origin": 1204.0}, 0.5) is None       # no leg (origin above the level)


def test_band_limit_cancelled_by_a_close_back_through_the_level():
    m = band_market()
    m.loc["2015-05-05 10:14", ["mo", "mc"]] = 1202.0                   # the 10:00 bar closes back below 1203
    mk = M.Market("unused", m, M.bars15(m))
    ev = band_event()
    ev["i"] = int(np.searchsorted(mk.b15.index, ev["t_bar"]))
    assert N.cancel_ms(mk, ev) == ms("2015-05-05 10:15")
    assert N.band_fill(mk, ev, 0.5) is None                             # fills at 10:28 otherwise; cancelled at 10:15


def test_sealed_years_are_locked(tmp_path):
    with pytest.raises(N.SealedError):
        N.run("sealed", str(tmp_path), dev_path="x", validation=None)
    v = tmp_path / "v.json"
    v.write_text(json.dumps({"verdicts": {"E0|15": {"verdict": "FAIL"}}}))
    with pytest.raises(N.SealedError):
        N.run("sealed", str(tmp_path), dev_path="x", validation=str(v))
    v.write_text(json.dumps({"verdicts": {"B500|15": {"verdict": "PASS"}}}))
    assert N._unlock("sealed", str(v)) == {"B500|15"}


def fake_rows(seed=4, days=200):
    rng = np.random.default_rng(seed)
    rows = []
    for fam, entries in N.FAMILIES.items():
        for e in entries:
            for k in range(days * 2):
                good = e == "B500"
                for T in N.TPS:
                    win = float(rng.random() < (0.62 if good else 0.45))
                    rows.append({"ev": k, "entry": e, "family": fam, "T": T, "taken": True, "filled": True,
                                 "day": k // 2, "win": win, "r": (1.2 if win else -1.0) * (1 if good else 0.9) - (0 if good else 0.1),
                                 "r2": 0.0, "r_sig": 0.0, "ctrl_win": 0.45, "ctrl_r": -0.1, "ctrl_status": "+-60"})
    return pd.DataFrame(rows)


def test_family_verdicts_and_insufficient():
    v = N.verdicts(fake_rows())
    assert v["B500|15"]["verdict"] == "PASS" and v["B500|15"]["family"] == "PB"
    assert v["E0|15"]["verdict"] == "FAIL" and v["R1|20"]["family"] == "CD"
    assert len(v) == 2 * sum(len(x) for x in N.FAMILIES.values())
    s = N.verdicts(fake_rows(days=100), sealed=True, passed={"B500|15"})
    assert list(s) == ["B500|15"] and s["B500|15"]["verdict"] == "UNDERPOWERED"      # 200 decided < 600
    tiny = N.verdicts(fake_rows(days=10))
    assert tiny["B500|15"]["verdict"] == "INSUFFICIENT"


def synthetic_cache(tmp_path):
    cache = str(tmp_path / "c")
    rng = np.random.default_rng(21)
    t = np.arange(ms("2015-05-03 21:00"), ms("2015-05-15 20:00"), 4000)
    t = t + rng.integers(1, 999, len(t))
    mid = 1200 + np.cumsum(rng.normal(0, 0.07, len(t)))
    write_ticks(cache, t, mid - 0.15, mid + 0.15)
    for y in range(2010, 2016):
        D.build_minutes(cache, y)
    return cache


def test_development_run_end_to_end_and_worker_invariance(tmp_path):
    cache = synthetic_cache(tmp_path)
    mk = M.load_market(cache, [2015])
    br, sw = N.detect(mk.b15)
    events = [(e, "break") for e in br] + [(e, "sweep") for e in sw]
    events.sort(key=lambda x: (x[0]["i"], x[1]))
    assert len(br) > 5
    df1, rec1 = N.simulate(mk, events, (2015, 2015))
    df2, rec2 = N.simulate(mk, events, (2015, 2015), workers=2)
    pd.testing.assert_frame_equal(df1, df2)
    assert len(rec1) == len(rec2)
    # a wait entry is never taken when the level was retested within the wait
    for H in N.WAITS:
        retested = set(rec1.loc[rec1[f"noretest_{H}"] == 0, "ev"])
        w = df1[(df1["entry"] == f"W{H}") & df1["ev"].isin(retested)]
        assert not w["filled"].any()
    res = N.run("develop", cache)
    assert set(res["verdicts"]) == {f"{e}|{T:g}" for es in N.FAMILIES.values() for e in es for T in N.TPS}
    assert "all" in res["tables"]["retest"] and res["ninety"]["wording"] == "90% is not supported by this data"
    path = str(tmp_path / "trials.jsonl")
    assert N.trial_lines(res, path) == 26
    json.dumps(res, default=M._json)
    # the results document is generated from the result file, never typed by hand
    from quantum.research import qpee_nr1_report as R
    (tmp_path / "r").mkdir()
    json.dump(res, open(tmp_path / "r" / "qpee_nr1_development.json", "w"), default=M._json)
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert R.main(["--results", str(tmp_path / "r")]) == 0
    md = buf.getvalue()
    assert "## Development 2010" in md and "Not run yet" in md and md.count("| E0 immediate") == 2
    assert f"{100 * res['verdicts']['E0|15']['tp_first']:.1f}%" in md
