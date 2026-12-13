"""F4-WF (research/registrations/F4-WF.json): no look-ahead in the conditions, the S3 / S4 triggers, the race and its
costs, and walk-forward selection that never reads data after a fold's training window. Synthetic data only."""
import numpy as np
import pandas as pd
import pytest

from quantum.research import f4wf as W


def _m5(n_days=45, seed=1, start="2026-01-05"):
    idx = pd.date_range(start, periods=n_days * 288, freq="5min", tz="UTC")
    idx = idx[(idx.dayofweek < 5) & (idx.hour != 21)]
    rng = np.random.default_rng(seed)
    c = 2000 + np.cumsum(rng.normal(0, 1.5, len(idx)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + np.abs(rng.normal(0, 0.8, len(idx)))
    lo = np.minimum(o, c) - np.abs(rng.normal(0, 0.8, len(idx)))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c}, index=idx)


def _same(a, b):
    if isinstance(a, (int, np.integer)) or isinstance(b, (int, np.integer)):
        return a == b
    if a == b:
        return True
    if np.isnan(a) or np.isnan(b):
        return np.isnan(a) and np.isnan(b)
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))


TIMES = [t for t in list(pd.date_range("2026-02-02 00:15", "2026-03-06 18:00", freq="3h15min", tz="UTC")) +
         list(pd.date_range("2026-02-02 01:00", "2026-03-06 18:00", freq="5h", tz="UTC")) if t.dayofweek < 5]


@pytest.fixture(scope="module")
def market():
    m5 = _m5()
    full = W.bars15(m5)
    return m5, full, W.arrays(full)


@pytest.mark.parametrize("t", TIMES)
def test_conditions_read_no_later_bar(t, market):
    m5, full, Af = market
    cut = W.bars15(m5[m5.index + pd.Timedelta(minutes=5) <= t])
    Ac = W.arrays(cut)
    t_ns = t.value
    i_f, i_c = W.last_closed(Af, t_ns), W.last_closed(Ac, t_ns)
    assert Af["tn"][i_f] == Ac["tn"][i_c]
    for d in (1, -1):
        p = float(Ac["c"][i_c])
        sf = W.raw_state(Af, i_f, i_f - 2, d, p, t_ns)
        sc = W.raw_state(Ac, i_c, i_c - 2, d, p, t_ns)
        bad = {k: (sf[k], sc[k]) for k in sf if not _same(sf[k], sc[k])}
        assert not bad, bad


def _bars(rows, t0="2026-01-05 08:00"):
    idx = pd.date_range(t0, periods=len(rows), freq="5min", tz="UTC")
    return W.M5(pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx))


def test_retest_trigger_fail_and_none():
    t0 = pd.Timestamp("2026-01-05 08:00", tz="UTC").value
    # up-break of 100: away, back to 100.8 (retest), close 101.5 (>= 101) -> trigger at that bar's close
    M = _bars([(105, 106, 104, 105), (105, 105, 100.8, 101.5), (101.5, 103, 101, 102)])
    tr = W.trigger_retest(M, t0, 100.0, 1)
    assert tr == (M.tn[1] + 5 * W.NS_MIN, 101.5)
    # retest then a close below 98 first -> no trade
    M = _bars([(105, 106, 104, 105), (105, 105, 97, 97.5), (97.5, 103, 97, 102)])
    assert W.trigger_retest(M, t0, 100.0, 1) is None
    # never retested within 2 h -> no trade
    M = _bars([(105, 106, 104, 105)] * 30)
    assert W.trigger_retest(M, t0, 100.0, 1) is None


def test_mss_trigger_uses_a_fractal_known_before_the_sweep_close():
    rows = [(100, 101, 99, 100), (100, 102, 99, 101), (101, 105, 100, 102), (102, 103, 100, 101), (101, 102, 99, 100),
            (100, 100.5, 95, 96), (96, 104, 95.5, 103.8), (103.8, 106, 103, 105.5)]
    M = _bars(rows)
    t0 = M.tn[5] + 5 * W.NS_MIN                     # the sweep bar (low 95) has closed
    tr = W.trigger_mss(M, t0, 95.0, 1)              # fractal high 105 (bar 2), confirmed at bar 4's close
    assert tr == (M.tn[7] + 5 * W.NS_MIN, 105.5)
    rows2 = rows[:6] + [(96, 99, 94.5, 98)] + rows[7:]
    M2 = _bars(rows2)
    assert W.trigger_mss(M2, t0, 95.0, 1) is None   # a new low before the shift


def test_race_entry_delay_tie_and_net_cost():
    rows = [(2000, 2001, 1999, 2000), (2000, 2001, 1999, 2000), (2000, 2021, 1999, 2020), (2020, 2021, 2019, 2020)]
    M = _bars(rows)
    rc = W.race(M, M.tn[0], 1, delay=5)
    assert rc["i0"] == 1 and rc["code"] == [1, 1, 1]
    M = _bars([(2000, 2001, 1999, 2000), (2000, 2011, 1986, 2000)])
    assert W.race(M, M.tn[0], 1, delay=5)["code"][0] == 0        # +10 and the stop in one bar: the stop
    assert W.race(M, M.tn[0] - 30 * W.NS_MIN, 1, delay=5) is None
    M = _bars([(2000, 2001, 1999, 2000), (2000, 2021, 1999, 2020), (2020, 2021, 1980, 1985)])
    df = pd.DataFrame([{**{"i0": 1, "e": 2000.0, "d": 1, "mtm": 0.0}, **{f"c{t}": 1 for t in range(3)},
                        **{f"k{t}": 0 for t in range(3)}}])
    r = W.net_r(M, df, 2)[0]
    lots = W.F.lots(13.0, 0.07, W.COMM * 2000)
    assert 0 < r < 100 * lots * 20 / 650
    df.loc[0, ["c0", "c1", "c2"]] = 0
    assert W.net_r(M, df, 2)[0] < -100 * lots * 13 / 650


def test_wednesday_rollover_counts_three():
    assert W.CUMW[(19700 + 1) - W.D0] - W.CUMW[19700 - W.D0] in (0, 1, 3)
    wed = next(x for x in range(19700, 19710) if (x + 3) % 7 == 2)
    assert W.CUMW[wed + 1 - W.D0] - W.CUMW[wed - W.D0] == 3


def _synthetic_trades(seed=3):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2020-04-01", "2026-09-10", freq="7h", tz="UTC")
    t = t[t.dayofweek < 5]
    n = len(t)
    T = pd.DataFrame({"setup": "S1", "t": t, "t_ns": t.asi8, "tdate": (t.asi8 // 86400 // 10**9).astype(int),
                      "d": rng.choice([1, -1], n), "h1": rng.choice([1.0, -1.0], n), "h4": rng.choice([1.0, -1.0], n),
                      "room": rng.uniform(0, 40, n), "disp": rng.uniform(0, 2, n), "ext": rng.uniform(0, 3, n),
                      "struct": rng.choice([1.0, -1.0], n), "pd": rng.uniform(0, 1, n), "hour": t.hour})
    for ti in range(3):
        T[f"c{ti}"] = rng.choice([0, 1], n)
        T[f"r{ti}"] = np.where(T[f"c{ti}"] == 1, 1.0, -1.0) + rng.normal(0, 0.1, n)
    return T


def test_selection_never_reads_after_the_training_window():
    T = _synthetic_trades()
    Fl = W.flag_frame(T, "break")
    for f in W.folds()[:4]:
        tr = ((T["t"] >= f["train"][0]) & (T["t"] < f["train"][1])).to_numpy()
        a = W.select(T[tr], Fl[tr], "break", 0)
        T2 = T.copy()
        later = (T2["t"] >= f["train"][1]).to_numpy()
        T2.loc[later, "r0"] = -T2.loc[later, "r0"] * 7          # rewrite every later outcome
        Fl2 = W.flag_frame(T2, "break")
        b = W.select(T2[tr], Fl2[tr], "break", 0)
        assert a == b


def test_folds_cover_the_span_without_overlap():
    fs = W.folds()
    assert fs[0]["test"][0] == W.WF_START and fs[-1]["test"][1] == W.WF_END
    for a, b in zip(fs, fs[1:]):
        assert a["test"][1] == b["test"][0]
        assert a["train"][1] == a["test"][0]
    assert len(W.combos("break")) == 42 and len(W.combos("sweep")) == 42


def test_matched_control_is_unbiased_on_a_random_walk():
    """Amendment 1: on a driftless random walk every setup's matched lift must be near 0 (same-day matching gave
    about -13 points for breakouts and +12 for sweeps)."""
    idx = pd.date_range("2025-06-02", "2026-06-01", freq="5min", tz="UTC")
    ny = idx.tz_convert("America/New_York")
    idx = idx[~((ny.dayofweek == 5) | ((ny.dayofweek == 4) & (ny.hour >= 17)) | ((ny.dayofweek == 6) & (ny.hour < 18))
                | (ny.hour == 17))]
    rng = np.random.default_rng(12)        # seeds 11-16 gave month-matched lifts of -0.9 .. +6.3 (S1) and -0.8 .. +2.9
    c = 2000 + np.cumsum(rng.normal(0, 1.6, len(idx)))      # (S2); same-day matching gave -6.5 .. -13.4 and +10.2 .. +14.1
    o = np.r_[c[0], c[:-1]]
    m5 = pd.DataFrame({"open": o, "high": np.maximum(o, c) + np.abs(rng.normal(0, .9, len(idx))),
                       "low": np.minimum(o, c) - np.abs(rng.normal(0, .9, len(idx))), "close": c}, index=idx)
    B = W.build(m5)
    for s in ("S1", "S2"):
        X = W.matched(B["T"][(B["T"]["setup"] == s) & (B["T"]["c0"] >= 0)], B["R"], 0).dropna(subset=["rnd_hit"])
        assert len(X) > 300
        assert abs(100 * float((X["c0"] - X["rnd_hit"]).mean())) < 5.0, s
