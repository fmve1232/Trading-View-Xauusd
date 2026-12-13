"""QPEE Study A (research/registrations/QPEE-A.json). Synthetic data only: the end-to-end run on synthetic directories,
no look-ahead, the zero-cost race = b32.race, the second commission leg, the swap recovered from the simulator, the
statistics by hand, the session map."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b36
from quantum.research import harness as H
from quantum.research import qpee_a as A
from quantum.research import qpee_stats as Q


def walk(start="2026-09-28", days=70, seed=21):
    rng = H.seeded_rng(seed)
    idx = pd.date_range(start, periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    path = 3700 + np.cumsum(rng.normal(0, 2.0 / np.sqrt(m), (n, m)).ravel()).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3700.0, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(path.max(1), o), "low": np.minimum(path.min(1), o), "close": c},
                        index=idx)


def _write(df, d, sub):
    os.makedirs(os.path.join(d, sub), exist_ok=True)
    for (y, mo), g in df.groupby([df.index.year, df.index.month]):
        g2 = g.copy()
        g2["volume"] = ""
        g2.index = g2.index.strftime("%Y-%m-%d %H:%M:%S+00:00")
        g2.index.name = "datetime"
        g2.to_csv(os.path.join(d, sub, f"{y}-{mo:02d}.csv"))


def _trades(df):
    out = []
    t15 = df.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    for n, (ts, row) in enumerate(t15.iloc[400:1400:25].iterrows()):
        d = 1 if n % 2 == 0 else -1
        e = float(row["close"])
        sl, tp1, tp2 = e - d * 10, e + d * 12, e + d * 20
        ex_t = ts + pd.Timedelta(minutes=15 * 8)
        ex = float(df["close"].asof(ex_t))
        out.append({"bars": 8, "cost_pts": 0.83, "dir": "LONG" if d == 1 else "SHORT", "entry": e, "entry_time": ts.isoformat(),
                    "exit": ex, "exit_reason": "FLIP", "exit_time": ex_t.isoformat(), "freeze_key": "abcd1234abcd1234:ef",
                    "gross_pts": d * (ex - e), "pts": d * (ex - e) - 0.83, "r": d * (ex - e) / 10, "regime": "RANGE",
                    "session": "LONDON", "sl": sl, "tp1": tp1, "tp2": tp2, "tp1_hit": False, "price_source": "twelvedata"})
    return out


@pytest.fixture(scope="module")
def dirs(tmp_path_factory):
    base = tmp_path_factory.mktemp("qpee")
    df = walk()
    rd, store, ledger = str(base / "rd"), str(base / "store"), str(base / "ledger")
    _write(df[df.index < pd.Timestamp("2026-11-18 21:45", tz="UTC")], rd, "TD_XAU_USD_5min")
    _write(df[df.index >= pd.Timestamp("2026-11-01", tz="UTC")], store, "XAU_USD_5m")
    os.makedirs(os.path.join(ledger, "holdout", "archive"))
    os.makedirs(os.path.join(ledger, "trade_diag"))
    tr = _trades(df[df.index >= pd.Timestamp("2026-11-01", tz="UTC")])
    json.dump(tr, open(os.path.join(ledger, "holdout", "15m_h4.json"), "w"))
    return rd, store, ledger, df, len(tr)


def test_end_to_end_on_synthetic_directories(dirs, tmp_path):
    rd, store, ledger, _df, ntr = dirs
    out = str(tmp_path / "a.json")
    r = A.run(rd, store, ledger, out, pin_utc="2026-12-31T00:00:00+00:00")
    assert os.path.exists(out)
    assert len(r["A2_cells"]) == len(A.COLS) * len(A.SLS) * len(A.TPS) * 19          # every registered cell, none dropped
    assert r["A1_base_rates"]["verdict"] in ("REPRODUCED", "NOT REPRODUCIBLE FROM RECORDS")
    assert r["A1_base_rates"]["verdict"] == "NOT REPRODUCIBLE FROM RECORDS"            # synthetic bars: the hash differs
    a3 = r["A3_engine_setups"]
    assert a3["trades"] == ntr and a3["rows"] + a3["missing"] == ntr and a3["recomputed"] == a3["rows"]
    c = r["A2_cells"]["C2x1|S13|T15|pooled"]
    assert c["decided"] + c["timeouts"] == c["entries"]
    assert abs(c["share_tp"] + c["share_sl"] + c["share_neither"] - 1) < 1e-12
    c0 = r["A2_cells"]["C0|S13|T15|pooled"]
    assert c0["cost_oz_measured"]["mean"] == pytest.approx(0.0, abs=1e-12)          # C0 against itself
    assert c["cost_oz_measured"]["mean"] > 0                                          # every cost scenario costs money
    assert r["ninety"]["cells_scanned"] > 0 and r["ninety"]["verdict"].startswith("90% at S <= $30 is")


def test_zero_cost_races_equal_b32_race():
    X = B.build(walk(days=30))
    gi = np.arange(400, len(X.c) - 300, 97)
    R = A.race_all(X, gi, A.make_sim(X, "C0"))
    for a, i in enumerate(gi):
        for b, d in enumerate((1, -1)):
            E = X.o[i + 1]
            for si_, S in enumerate(A.SLS):
                for ti, T in enumerate(A.TPS):
                    ref = B.race(X, i + 1, i + 1, d, E, S, T)
                    assert R["out"][si_, ti, 2 * a + b] == A.OUT_CODE[ref[0]]
                    assert R["gross"][si_, ti, 2 * a + b] == pytest.approx(d * (ref[2] - E))


def test_no_look_ahead_truncation_leaves_earlier_races_unchanged():
    df = walk(days=40)
    X, Xc = B.build(df), B.build(df.iloc[: int(len(df) * 0.7)])
    gi = np.arange(300, len(Xc.c) - 2 - 300, 50)
    full, cut = A.race_all(X, gi, A.make_sim(X, "C2")), A.race_all(Xc, gi, A.make_sim(Xc, "C2"))
    for key in ("out", "r1", "pnl", "mfe", "mae", "bars"):
        np.testing.assert_array_equal(full[key], cut[key])


def test_second_commission_leg_and_swap_recovery():
    X = B.build(walk(days=30))
    gi = np.arange(400, len(X.c) - 300, 61)
    sim = A.make_sim(X, "C2")
    R = A.race_all(X, gi, sim)
    L2 = A.with_legs(R, 2)
    np.testing.assert_allclose(L2["r"], R["r1"] - R["lots"] * 100 * sim.comm * R["px"] / b36.RISK)
    np.testing.assert_allclose(L2["pnl"], R["pnl"] - sim.comm * R["px"])
    # the swap recovered in summarise equals Sim.swap_oz on the same races
    si_, ti = A.SLS.index(13.0), 0
    sw = []
    for a, i in enumerate(gi):
        for d in (1, -1):
            k, fill, _ = sim.market(int(i) + 1, d)
            oc, j, px = sim.exits(k, d, fill - d * 13.0, (fill + d * 15.0,), False)[0]
            sw.append(sim.swap_oz(k, j, d))
    m = np.ones(2 * len(gi), bool)
    s = A.summarise(R, 1, {"pnl": R["pnl"]}, si_, ti, 13.0, 15.0, m, np.repeat(np.arange(len(gi)), 2))
    assert s["mean_swap_oz"] == pytest.approx(float(np.mean(sw)), abs=1e-9)


def test_statistics_by_hand():
    y, cl = np.array([1, 0, 1, 1, 0, 0.0]), np.array([1, 1, 2, 2, 3, 3])
    r = Q.cr1(y, cl)
    # cluster sums of (y - 0.5): 0, 1, -1 -> CR1 var = 3/2 x 2 / 36
    assert r["mean"] == 0.5 and r["se"] == pytest.approx(np.sqrt(1.5 * 2 / 36))
    assert r["deff"] == pytest.approx((1.5 * 2 / 36) / (np.var(y, ddof=1) / 6))
    # ANOVA ICC: group means .5, 1, 0; MSB = 2 x (0 + .25 + .25) / 2 = .5; MSW = (.25 x 2 + 0 + 0) / 3 = 1/6; n0 = 2
    assert Q.icc(y, cl) == pytest.approx((0.5 - 1 / 6) / (0.5 + 1 / 6))
    assert Q.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert Q.holm([None, 0.2]) == [None, 0.2]
    b1, b2 = Q.boot(y, cl, seed=1, b=500), Q.boot(y, cl, seed=1, b=500)
    assert b1 == b2                                                                   # reproducible with its seed
    assert Q.wilson(5, 10) == pytest.approx([0.2366, 0.7634], abs=1e-4)


def test_session_map():
    assert [A.session_of(h) for h in (22, 3, 6, 7, 11, 12, 15, 16, 19, 20, 21)] == \
        ["asia", "asia", "asia", "london", "london", "overlap", "overlap", "newyork", "newyork", "late", "late"]
