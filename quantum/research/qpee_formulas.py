"""QPEE Phase 2: the closed-form cost, break-even and executable-price formulas (docs/qpee/FORMULA_VALIDATION.md).

RESEARCH ONLY: never imported by production (tests/test_integrity.py). Pure functions; no data, no outcome.

Notation (all $ per oz of XAU/USD; one lot = 100 oz, DOCUMENTED):
  S, T   stop and target distance from the executable fill (the operator sets both in MT5 from the fill)
  s      spread (ask - bid); si entry slippage; ss stop slippage (a stop fills ss beyond the level)
  rate   commission rate (0.0016% = 0.000016 of the deal value, PUBLISHED / OBSERVED); P price; c = rate * P per leg
  legs   commission legs charged per round trip: 1 = opening only (OBSERVED on 7 positions), 2 = opening and closing
  w      swap per oz over the holding period (negative = a cost)

A buy fills at the ask plus slippage, E = m + s/2 + si, and closes on the bid (MT5). Its target fills when the bid
reaches E + T, i.e. when the mid has risen T + s + si above the entry mid m; its stop triggers when the mid has fallen
S - s - si. A sell mirrors this. For a driftless price (a martingale) that is continuous, the chance the target comes
first is the down distance over the total width (S - s - si) / (S + T): the spread and the entry slippage move both
barriers against the trade and cost (s + si) / (S + T) of probability.
"""
from __future__ import annotations

import math

RISK, OZ, STEP, MIN_LOT, MAX_LOT = 650.0, 100.0, 0.01, 0.01, 50.0


def mid_null(S: float, T: float) -> float:
    """P(target before stop) for a driftless continuous price, levels on the mid (BASE-RATES / B33): S / (S + T)."""
    return S / (S + T)


def exec_null(S: float, T: float, s: float, si: float) -> float:
    """The same with the executable fill and the closing side: (S - s - si) / (S + T)."""
    return (S - s - si) / (S + T)


def win_oz(T: float, c: float, legs: int = 1) -> float:
    """$ per oz when the target fills at its level (target fills OBSERVED at the level, n = 1)."""
    return T - legs * c


def loss_oz(S: float, ss: float, c: float, legs: int = 1) -> float:
    """$ per oz lost when the stop fills ss beyond its level (a positive number)."""
    return S + ss + legs * c


def breakeven(S: float, T: float, ss: float, c: float, legs: int = 1) -> float:
    """p* with p* x win = (1 - p*) x loss, decided trades, swap aside: (S + ss + legs c) / (S + T + ss)."""
    return loss_oz(S, ss, c, legs) / (win_oz(T, c, legs) + loss_oz(S, ss, c, legs))


def null_ev_oz(S: float, T: float, s: float, si: float, ss: float, c: float, legs: int = 1, w: float = 0.0) -> float:
    """Expected $ per oz of a trade on a driftless price with the levels anchored to the fill:
    -(s + si + legs c + ss q0) + w, q0 = 1 - exec_null = the stop's probability. Equals p0 x win - q0 x loss + w."""
    q0 = 1.0 - exec_null(S, T, s, si)
    return -(s + si + legs * c + ss * q0) + w


def entry_improvement_needed(S: float, T: float, s: float, si: float, ss: float, c: float, legs: int = 1,
                             w: float = 0.0) -> float:
    """Delta*: how much better than the immediate executable entry (in $ per oz, on average, with no adverse selection)
    a fill must be for a driftless price to break even. By optional stopping a fill Delta better is worth exactly
    Delta, so Delta* = -null_ev_oz = the expected round-trip cost per oz."""
    return -null_ev_oz(S, T, s, si, ss, c, legs, w)


def required_lift(S: float, T: float, s: float, si: float, ss: float, c: float, legs: int = 1) -> float:
    """Probability points above the executable no-edge rate needed to break even: p* - exec_null.
    Identity: equals the expected cost per oz divided by (win + loss) = (s + si + legs c + ss q0) / (S + T + ss)."""
    return breakeven(S, T, ss, c, legs) - exec_null(S, T, s, si)


def r_unit_oz(S: float, ss: float, c: float) -> float:
    """$ per oz at risk when the stop fills (B36's registered sizing): S + commission + stop slippage."""
    return S + c + ss


def lots(S: float, ss: float, c: float, risk: float = RISK) -> float:
    """The $650-including-cost rule (B36, registered): floor(650 / (100 x (S + c + ss)) / 0.01) x 0.01, 0.01..50."""
    raw = risk / (OZ * r_unit_oz(S, ss, c))
    return min(max(math.floor(raw / STEP + 1e-9) * STEP, MIN_LOT), MAX_LOT)


def stop_for_rate(rate: float, T: float, s: float = 0.0, si: float = 0.0) -> float:
    """The stop that gives a driftless price a target-first rate `rate`: solve (S - s - si) / (S + T) = rate."""
    return (rate * T + s + si) / (1.0 - rate)
