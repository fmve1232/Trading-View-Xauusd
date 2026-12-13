"""QPEE Phase 2, operator requirement 1: independent validation of the cost, break-even and executable-price formulas
(quantum/research/qpee_formulas.py; docs/qpee/FORMULA_VALIDATION.md). Synthetic data only; no outcome of either study.

Three kinds of check:
  * algebra: each closed form against its definition, on random parameters;
  * mechanics: a simulation that trades literally (buy at the ask plus slippage, close on the bid, stops fill beyond the
    level, commission per leg) on driftless paths, against the closed forms; paired with the frictionless race on the
    SAME paths so the comparison is not swamped by sampling noise;
  * parity: the B36 simulator with every cost at zero equals b32.race (the BASE-RATES race) at the same levels.
"""
import math

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b36
from quantum.research import harness as H
from quantum.research import qpee_formulas as F

RNG = np.random.default_rng(20261210)


# ------------------------------------------------------------------------------------------------------------ algebra
@pytest.mark.parametrize("seed", range(25))
def test_algebra_identities(seed):
    r = np.random.default_rng(seed)
    S, T = r.uniform(5, 40), r.uniform(5, 40)
    s, si, ss = r.uniform(0, 1.5), r.uniform(0, 0.6), r.uniform(0, 0.3)
    c, legs, w = r.uniform(0, 0.2), int(r.integers(1, 3)), -r.uniform(0, 2)
    p0, q0 = F.exec_null(S, T, s, si), 1 - F.exec_null(S, T, s, si)
    win, loss = F.win_oz(T, c, legs), F.loss_oz(S, ss, c, legs)
    # the expected value at the no-edge rate is the probability-weighted payoff, and equals minus the cost
    assert F.null_ev_oz(S, T, s, si, ss, c, legs, w) == pytest.approx(p0 * win - q0 * loss + w, abs=1e-12)
    # break-even: zero expectancy on decided trades
    pb = F.breakeven(S, T, ss, c, legs)
    assert pb * win - (1 - pb) * loss == pytest.approx(0.0, abs=1e-12)
    # the required lift is the expected cost over (win + loss)
    cost = s + si + legs * c + ss * q0
    assert F.required_lift(S, T, s, si, ss, c, legs) == pytest.approx(cost / (win + loss), abs=1e-12)
    # Delta* is the expected round-trip cost (swap included)
    assert F.entry_improvement_needed(S, T, s, si, ss, c, legs, w) == pytest.approx(cost - w, abs=1e-12)
    # the stop for a given rate inverts the executable null
    assert F.exec_null(F.stop_for_rate(0.9, T, s, si), T, s, si) == pytest.approx(0.9, abs=1e-12)
    # with no cost everything collapses to the driftless race
    assert F.exec_null(S, T, 0, 0) == F.mid_null(S, T)
    assert F.breakeven(S, T, 0, 0) == pytest.approx(F.mid_null(S, T), abs=1e-12)


def test_worked_numbers_by_hand():
    # $13 stop, +$15 target, London spread $0.37, B36 entry slip $0.20, stop slip $0.07, 0.0016% at $3,814
    c = 0.000016 * 3814.0
    assert c == pytest.approx(0.061024)
    assert F.mid_null(13, 15) == pytest.approx(13 / 28)                                # 46.43 %
    assert F.exec_null(13, 15, 0.37, 0.20) == pytest.approx(12.43 / 28)                # 44.39 %
    assert F.breakeven(13, 15, 0.07, c) == pytest.approx((13.07 + c) / 28.07)          # 46.78 %
    assert F.breakeven(13, 15, 0.07, c, legs=2) == pytest.approx((13.07 + 2 * c) / 28.07)
    q0 = 15.57 / 28
    assert F.entry_improvement_needed(13, 15, 0.37, 0.20, 0.07, c) == pytest.approx(0.57 + c + 0.07 * q0)
    assert F.lots(13, 0.07, c) == 0.49                                                 # 650 / (100 x 13.131) = 0.495
    assert F.lots(135, 0.07, c) == 0.04
    assert F.stop_for_rate(0.9, 15) == pytest.approx(135.0)                            # 90 % needs S = 9 T


def test_lots_rounds_down_and_is_bounded():
    assert F.lots(0.001, 0, 0) == 50.0
    assert F.lots(10_000, 0, 0) == 0.01
    for S in (8, 10, 13, 15, 20, 30, 90, 135):
        lot = F.lots(S, 0.07, 0.06)
        assert lot * 100 * F.r_unit_oz(S, 0.07, 0.06) <= 650 + 1e-9                   # never risks more than $650


# ---------------------------------------------------------------------------------------------- literal mechanics
def _paths(n, steps, sigma, rng):
    return np.cumsum(rng.normal(0.0, sigma, (n, steps)), axis=1, dtype=np.float64)


def _first(mask):
    hit = mask.any(axis=1)
    return np.where(hit, mask.argmax(axis=1), mask.shape[1])


def _trade_literally(m, d, S, T, s, si, ss, c, legs):
    """Trade each mid path m (entry mid 0) in direction d with real order mechanics; returns (won, lost, pnl per oz)."""
    bid, ask = m - s / 2, m + s / 2
    if d == 1:
        E = s / 2 + si                                   # buy at the ask (mid 0 + s/2) plus slippage
        tp, sl = E + T, E - S
        t_hit, s_hit = _first(bid >= tp), _first(bid <= sl)     # a buy closes on the bid
    else:
        E = -s / 2 - si                                  # sell at the bid minus slippage
        tp, sl = E - T, E + S
        t_hit, s_hit = _first(ask <= tp), _first(ask >= sl)     # a sell closes on the ask
    won, lost = t_hit < s_hit, s_hit < t_hit
    end = np.where(d == 1, bid[:, -1], ask[:, -1])
    pnl = np.where(won, T, np.where(lost, -(S + ss), d * (end - E))) - legs * c
    return won, lost, pnl


@pytest.mark.parametrize("d", (1, -1))
def test_mechanics_match_the_closed_forms_on_driftless_paths(d):
    S, T, s, si, ss, c, legs = 13.0, 15.0, 1.0, 0.5, 0.2, 0.06, 2           # costs inflated so their effect is visible
    m = _paths(4000, 6000, 0.35, np.random.default_rng(7 + d))
    won0, lost0, pnl0 = _trade_literally(m, d, S, T, 0, 0, 0, 0, legs)     # the frictionless race, same paths
    won, lost, pnl = _trade_literally(m, d, S, T, s, si, ss, c, legs)
    dec0, dec = won0 | lost0, won | lost
    assert dec0.mean() > 0.98 and dec.mean() > 0.98                       # almost every race decided
    # the frictionless rate is the driftless race (overshoot of the discrete steps is ~1 point; sampling ~0.8 point)
    assert won0[dec0].mean() == pytest.approx(F.mid_null(S, T), abs=0.035)
    # the cost shift: paired on the same paths, so the noise is small
    shift = won[dec].mean() - won0[dec0].mean()
    assert shift == pytest.approx(F.exec_null(S, T, s, si) - F.mid_null(S, T), abs=0.012)
    # the expected cost per oz: paired difference of pnl against the frictionless race
    cost_measured = (pnl0 - pnl).mean()
    q0 = 1 - F.exec_null(S, T, s, si)
    assert cost_measured == pytest.approx(s + si + legs * c + ss * q0, abs=0.35)


def test_break_even_rate_gives_zero_expectancy_by_simulation():
    """Plant a drift that lifts the executable rate to p*; the mean pnl per oz is then ~0."""
    S, T, s, si, ss, c, legs = 13.0, 15.0, 0.37, 0.20, 0.07, 0.061, 1
    pb = F.breakeven(S, T, ss, c, legs)
    r = np.random.default_rng(11)
    n = 200_000
    won = r.random(n) < pb                                                   # outcome drawn at the break-even rate
    pnl = np.where(won, F.win_oz(T, c, legs), -F.loss_oz(S, ss, c, legs))
    assert abs(pnl.mean()) < 3 * pnl.std() / math.sqrt(n)


# ------------------------------------------------------------------------------------------------------------ parity
def _walk(days=40, seed=5):
    rng = H.seeded_rng(seed)
    idx = pd.date_range("2026-01-05", periods=days * 288, freq="5min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    n, m = len(idx), 10
    path = 3600 + np.cumsum(rng.normal(0, 2.0 / np.sqrt(m), (n, m)).ravel()).reshape(n, m)
    c = path[:, -1]
    o = np.r_[3600.0, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(path.max(1), o), "low": np.minimum(path.min(1), o), "close": c}, index=idx)


def test_b36_simulator_at_zero_cost_equals_the_base_rates_race():
    X = B.build(_walk())
    sim = b36.Sim(X, 0.0, swap_mult=0.0)
    checked = 0
    for k in range(400, len(X.o) - 300, 37):
        for d in (1, -1):
            E = X.o[k]
            for S, T in ((8, 15), (13, 15), (13, 20), (30, 20)):
                ref = B.race(X, k, k, d, E, S, T)
                got = sim.exits(k, d, E - d * S, (E + d * T,), False)[0]
                assert got[0] == ref[0] and got[1] == ref[1] and got[2] == pytest.approx(ref[2]), (k, d, S, T)
                checked += 1
    assert checked > 400
