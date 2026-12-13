"""B36 (research/registrations/B36.json): the multi-bot research system. Synthetic data only: no look-ahead, replay,
no false discovery on a driftless walk, a planted trend found, the fill model (trade-through, gaps, missed orders kept at
0 R), ambiguity, the challenger's veto, commission and swap."""
import json

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b35, b36
from quantum.research import harness as H


def _walk(days=120, drift=0.0, seed=13):
    rng = H.seeded_rng(seed)
    idx = pd.date_range("2020-03-16", periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    regime = np.where(((np.arange(n) // 288) // 3) % 2 == 0, 1.0, -1.0)
    steps = rng.normal(0, 2.0 / np.sqrt(m), (n, m)) + (drift * regime / m)[:, None]
    path = 3600 + np.cumsum(steps.ravel()).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(path.max(1), o), "low": np.minimum(path.min(1), o), "close": c}, index=idx)


@pytest.fixture
def split(monkeypatch):
    for mod in (b35, b36):
        monkeypatch.setattr(mod, "VAL0", pd.Timestamp("2020-06-15", tz="UTC"))
        monkeypatch.setattr(mod, "OOS0", pd.Timestamp("2020-07-06", tz="UTC"))
        monkeypatch.setattr(mod, "FRESH0", pd.Timestamp("2020-07-30", tz="UTC"))
    monkeypatch.setattr(b35, "BOOT", 300)
    monkeypatch.setattr(b36, "BOOT", 300)


def test_no_look_ahead_every_bot_feature_before_the_cut_is_unchanged(split):
    df = _walk(70)
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b36.STEP)
    G = b36.features(X, gi, None, None)
    for cut in (start + 60 * b36.STEP, start + 300 * b36.STEP, int(len(df) * 0.8)):    # early cuts catch warm-up leaks
        _same_before_cut(df, gi, G, cut)


def _same_before_cut(df, gi, G, cut):
    gi2 = gi[gi < cut - 2]
    G2 = b36.features(B.build(df.iloc[:cut]), gi2, None, G["hmm"])
    k = len(gi2)
    for key in ("align", "s100_200", "momz", "exh", "rsi", "krule", "eqsweep", "failbo", "disp", "postsweep", "retest",
                "state4", "er", "f10", "sweep", "sweep_any", "phv", "cp_sign", "atr", "e5_20", "e5_100", "e20", "e100", "e200"):
        a, b = np.asarray(G[key][:k], float), np.asarray(G2[key], float)
        assert np.allclose(np.nan_to_num(a, nan=-9), np.nan_to_num(b, nan=-9)), (cut, key)
    for key in ("state", "bos", "choch", "sh", "sl"):
        assert np.allclose(np.nan_to_num(G["S1"][key][:k], nan=-9), np.nan_to_num(G2["S1"][key], nan=-9)), (cut, key)


def test_no_look_ahead_every_probability_and_veto_before_the_cut_is_unchanged(split):
    """Registered: every bot's p (and the aggregators', the ensemble's, the calibrated p and the vetoes) before a cut placed
    after development is identical without the data after the cut."""
    df = _walk(140)
    full = b36.analyse(df, None, light=True, log=lambda *_: None, keep_masks=True)["masks"]
    cut = pd.Timestamp("2020-07-20", tz="UTC")
    tr = b36.analyse(df[df.index < cut], None, light=True, log=lambda *_: None, keep_masks=True)["masks"]
    k = int(np.sum(tr["t"] < int(cut.timestamp()) - 600))
    assert k > 1000 and np.array_equal(full["t"][:k], tr["t"][:k])
    for name in full["probs"]:
        assert np.allclose(full["probs"][name][:k], tr["probs"][name][:k], atol=1e-12, equal_nan=True), name
    for name in ("vetoed", "ensemble", "ensemble_veto", "V1_reopen", "V2_conflict", "V3_abnormal_vol", "V4_infeasible", "V5_cost",
                 "V6_release_window"):
        assert np.array_equal(full[name][:k], tr[name][:k]), name


def test_replay_is_deterministic(split):
    df = _walk(110)
    a = json.dumps(b36.analyse(df, None, light=True, log=lambda *_: None), default=float, sort_keys=True)
    b = json.dumps(b36.analyse(df, None, light=True, log=lambda *_: None), default=float, sort_keys=True)
    assert a == b


def _passes_both(res, arm):
    return all(res["arms"][arm][p].get("bss_ci95", [0])[0] > 0 and res["arms"][arm][p].get("lift_ci95", [0])[0] > 0 for p in b36.SCORED)


def test_driftless_walk_no_bot_aggregator_or_entry_method_passes(split):
    """Registered: on a driftless walk no bot, aggregator or entry method passes any criterion. With costs no method has a
    positive net R per signal on both partitions; without costs (where every entry is a fair bet) no method beats market
    entry, so a pass could only come from the simulator, not from cost saving."""
    for cost in (1.0, 0.0):
        res = b36.analyse(_walk(140), None, log=lambda *_: None, cost=cost)
        assert res["scored"] == ["validation", "oos"]
        for arm in [f"bot_{b}" for b in b36.BOTS] + [f"agg_{a}" for a in b36.AGGS] + ["ensemble"]:
            assert not _passes_both(res, arm), (cost, arm)
        V = res["verdicts"]
        assert all(V[f"bot_{b}"] == "NO DEMONSTRATED PREDICTIVE VALUE" for b in b36.BOTS)
        assert V["edge"] == "NO DEMONSTRATED EDGE" and not V["ensemble_vs_best_bot"]["ensemble_carried_forward"]
        for m in b36.METHODS:
            assert not all(res["entry"]["S2"][m][p]["net_r_per_signal"]["ci95"][0] > 0 for p in b36.SCORED), (cost, m)
        if cost == 0.0:
            assert V["entry_optimisation"]["verdict"] == "NO IMPROVEMENT"
            for m in b36.FAMILY_ENTRY:
                assert not all(res["entry"]["S2"][m][p]["paired_vs_A"]["holm_p"] < 0.05 for p in b36.SCORED), m


def test_a_planted_trend_is_found_by_the_trend_bot(split):
    res = b36.analyse(_walk(140, drift=0.6), None, light=True, log=lambda *_: None)
    for arm in ("bot_B1", "ensemble"):                                      # registered: the trend bot and the ensemble
        for p in b36.SCORED:
            v = res["arms"][arm][p]
            assert v["bss"] > 0 and v["lift"] > 0, (arm, p)


def _writable(X):
    X.o, X.h, X.l, X.c = X.o.copy(), X.h.copy(), X.l.copy(), X.c.copy()
    return X


def _flat(n=400):
    idx = pd.date_range("2024-03-05 08:00", periods=n, freq="5min", tz="UTC")       # a Tuesday, London (spread 0.37)
    c = np.full(n, 3600.0)
    return pd.DataFrame({"open": c, "high": c + 0.1, "low": c - 0.1, "close": c}, index=idx)


def test_a_limit_touched_but_not_traded_through_does_not_fill_a_gap_fills_at_the_open():
    df = _flat()
    X = _writable(B.build(df))
    sim = b36.Sim(X)
    half = 0.37 / 2
    L = 3598.0
    X.l[11] = L - half                                       # the ask touches L exactly: not traded through
    assert sim.limit(10, 1, L) is None
    X.l[12] = L - half - 0.06                                # traded through by more than the $0.05 margin
    assert sim.limit(10, 1, L) == (12, L, True)
    X2 = _writable(B.build(df))
    X2.o[11], X2.l[11] = 3595.0, 3594.9                     # gap below the limit: filled at the open's ask
    j, px, amb = b36.Sim(X2).limit(10, 1, L)
    assert j == 11 and px == pytest.approx(3595.0 + half)


def test_a_stop_entry_triggers_on_the_ask_and_fills_at_the_level_plus_slippage():
    X = _writable(B.build(_flat()))
    sim = b36.Sim(X)
    half = 0.37 / 2
    lvl = 3601.0
    X.h[11] = lvl - half - 0.01                              # the ask stays below the level
    X.h[12] = lvl - half                                     # the ask reaches it
    j, px, amb = sim.stop_entry(10, 1, lvl)
    assert j == 12 and px == pytest.approx(lvl + b36.SLIP_IN) and amb
    X.o[11], X.h[11] = 3603.0, 3603.1                        # a gap above the level: the open's ask + slippage
    j, px, _ = sim.stop_entry(10, 1, lvl)
    assert j == 11 and px == pytest.approx(3603.0 + half + b36.SLIP_IN)


def test_a_gap_through_limit_and_stop_is_closed_at_once_at_a_small_loss_not_a_gain():
    X = _writable(B.build(_flat()))
    sim = b36.Sim(X)
    s = X.s[10]
    sl = X.o[11] - 13 * s                                    # anchored at the next open; the gap comes one bar later
    X.o[12], X.h[12], X.l[12], X.c[12] = sl - 5.0, sl - 4.9, sl - 5.1, sl - 5.0
    t = sim.trade(10, 1, "B", {"atr": np.full(len(X.c), 1.0)}, 0, b36.SL0, (b36.TP0,))
    assert t["filled"] and t["degenerate"] and t["ex"][0][0] == "LOSS"
    r = b36.per_signal_r(sim, t, 1)
    assert -0.15 < r < 0


def test_a_missed_order_stays_in_the_signal_accounting_at_zero():
    sim = b36.Sim(B.build(_flat()))
    assert b36.per_signal_r(sim, {"placed": True, "filled": False}, 1) == 0.0
    assert b36.per_signal_r(sim, {"placed": False, "filled": False}, 1) == 0.0


def test_a_bar_touching_both_levels_is_ambiguous_and_counts_as_the_stop():
    df = _flat()
    X = _writable(B.build(df))
    sim = b36.Sim(X)
    s = X.s[10]
    ref = X.o[11]
    sl, tp = ref - 13 * s, ref + 10 * s
    X.h[20], X.l[20] = tp + 1.0, sl - 1.0                    # one bar spans both; it opens in between
    f = sim.market(11, 1)
    ex = sim.exits(f[0], 1, sl, (tp,), False)
    assert ex[0][0] == "AMBIGUOUS"
    r, _ = sim.r_of(f[1], 1, sl, ex[0], f[0])
    assert r < -0.9


def test_commission_once_and_swap_only_past_the_rollover_tripled_on_wednesday():
    X = B.build(_flat(600))
    sim = b36.Sim(X)
    r, lot_oz = sim.r_of(3600.0, 1, 3587.0, ("TIMEOUT", 5, 3600.0), 5)       # flat exit, same trading day: only commission
    assert r == pytest.approx(-lot_oz * b36.COMM * 3600.0 / b36.RISK)
    td = X.f["tdate"]
    j = int(np.argmax(td > td[0]))                                          # the first bar of the next trading day
    assert sim.swap_oz(0, j - 1, 1) == 0.0
    wd = (int(td[0]) + 3) % 7
    assert sim.swap_oz(0, j, 1) == pytest.approx(b36.SWAP[1] * (3 if wd == 2 else 1))
    assert sim.swap_oz(0, j, -1) == pytest.approx(b36.SWAP[-1] * (3 if wd == 2 else 1))


def test_the_veto_removes_rows_whatever_the_bots_say(split):
    res = b36.analyse(_walk(110), None, light=True, log=lambda *_: None, keep_masks=True)
    M = res["masks"]
    assert not (M["ensemble_veto"] & M["vetoed"]).any()
    assert np.array_equal(M["ensemble_veto"], M["ensemble"] & ~M["vetoed"])
    assert M["V6_release_window"].any() and M["V1_reopen"].any()               # rule-based: no vote involved


def test_the_full_pipeline_produces_every_registered_output(split):
    res = b36.analyse(_walk(140), None, log=lambda *_: None)
    assert set(res["entry"]["S2"]) == set(b36.METHODS)
    assert len(res["target_test"]["random_all"]) == 9
    assert set(res["primary"]) <= set(b36.SCORED) and res["entry_best_method_dev"] in b36.NONMARKET
    for x in res["entry"]["S2"]["H"].values():
        assert x["net_r_per_signal"]["mean"] == 0.0 and x["fill_rate"] == 0.0
    row = res["entry"]["S2"]["C"]["validation"]
    for key in ("tp10_first_filled", "tp15_first_filled", "tp20_first_filled", "sl_first_filled", "mfe_usd_oz_median",
                "mae_usd_oz_median", "hold_bars_median", "relative_levels_net_r_per_signal", "missed_winners_share"):
        assert key in row, key
    assert set(res["sensitivity"]) == set(b36.SENS) and "diff_at_1_5x_cost" in res["P2"]["validation"]
    assert all("holm_p" in res["ablation"][b]["validation"] for b in b36.BOTS)
    assert {f"agg_{a}" for a in b36.AGGS} <= set(res["arms"]) and "at_1_5x_cost" in res["arms"]["ensemble_veto"]["validation"]
    assert "bss" not in res["arms"]["k_rule"]["validation"]                 # a rule has no Brier skill
    assert set(res["verdicts"]) >= {"edge", "entry_optimisation", "calibration", "ensemble_vs_best_bot"}
