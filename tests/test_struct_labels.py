"""TradingView's BOS / CHoCH / MSS chart labels on the website (operator 2026-12-09: "Add the TradingView chart markers
like BOS and sweep crosses"). report.struct_label_states copies the engine's per-bar structure LABEL states, which the
engine publishes for its last bar only (dashboard.struct). Parity: on runs truncated at many bars, the engine's own
last-bar flags equal the copy's flags at that bar. Display only; the engine is not changed."""
import dataclasses
import inspect
import sys

import numpy as np
import pytest

from quantum import engine, features, holdout, report
from quantum.config import DEFAULT
from quantum.data.market import load_synthetic

FLAGS = (("bos_b", "bos_label_bull"), ("bos_s", "bos_label_bear"), ("choch_b", "choch_bull"), ("choch_s", "choch_bear"),
         ("mss_b", "mss_bull"), ("mss_s", "mss_bear"))


def test_the_copy_is_outside_the_freeze_key():
    assert "report.py" not in holdout.ENGINE_SOURCES


@pytest.mark.parametrize("seed", [3, 7])
def test_every_state_equals_the_engines_own_flag_on_truncated_runs(seed):
    m = load_synthetic("15m", bars=900, seed=seed)
    st = report.struct_label_states(features.compute(m, DEFAULT))
    n = len(m.base)
    hot = [k for k in range(320, n + 1) if any(st[a][k - 1] for a, _ in FLAGS)]
    cold = [k for k in range(320, n + 1) if not any(st[a][k - 1] for a, _ in FLAGS)]
    cuts = sorted(set(hot[:: max(1, len(hot) // 6)][:6] + cold[:: max(1, len(cold) // 2)][:2]))
    assert len(hot) >= 10 and len(cuts) >= 6
    kinds = set()
    for k in cuts:
        r = engine.run(dataclasses.replace(m, base=m.base.iloc[:k]), DEFAULT)
        for a, b in FLAGS:
            assert bool(st[a][k - 1]) == bool(r.last["struct"][b]), (seed, k, a)
            if st[a][k - 1]:
                kinds.add(a)
    assert kinds                                         # at least one state was compared while true


def _engine_states_every_bar(m):
    """The engine's own local states on every bar of ONE ordinary run, read by a line tracer (the engine is not changed):
    at the statement right after the BOS labels, and the one right after the CHoCH / MSS labels."""
    lines, start = inspect.getsourcelines(engine.run)
    at = lambda stmt: start + next(k for k, ln in enumerate(lines) if ln.strip().startswith(stmt))   # noqa: E731
    l_bos = at("prev_bos_res_snap, prev_bos_sup_snap = bos_res_snap, bos_sup_snap")
    l_ch = at("prev_choch_lab_b, prev_choch_lab_s, prev_mss_lab_b, prev_mss_lab_s = choch_lab_b")
    rec = {}

    def local(fr, ev, _a):
        if ev == "line" and fr.f_lineno in (l_bos, l_ch):
            L = fr.f_locals
            row = rec.setdefault(L["i"], {})
            if fr.f_lineno == l_bos:
                row.update(bos_b=L["bos_lab_b"], bos_s=L["bos_lab_s"])
            else:
                row.update(choch_b=L["choch_lab_b"], choch_s=L["choch_lab_s"], mss_b=L["mss_lab_b"], mss_s=L["mss_lab_s"])
        return local

    def glob(fr, ev, _a):
        return local if fr.f_code is engine.run.__code__ else None
    sys.settrace(glob)
    try:
        engine.run(m, DEFAULT)
    finally:
        sys.settrace(None)
    return rec


@pytest.mark.parametrize("seed", [3, 7, 11])
def test_every_bar_equals_the_engines_own_states(seed):
    m = load_synthetic("15m", bars=900, seed=seed)
    st = report.struct_label_states(features.compute(m, DEFAULT))
    rec = _engine_states_every_bar(m)
    assert len(rec) == len(m.base)
    for a, _ in FLAGS:
        eng = np.array([bool(rec[i][a]) for i in range(len(m.base))])
        assert eng.sum() > 0, a                           # every state occurs, so each is really compared
        bad = np.flatnonzero(eng != st[a])
        assert bad.size == 0, (seed, a, bad[:5].tolist())


def test_labels_follow_the_visuals_priority_by_hand():
    z = lambda: np.zeros(6, dtype=bool)                  # noqa: E731
    st = {k: z() for k, _ in FLAGS}
    st["bos_b"][1] = True                                # BOS only -> BOS
    st["bos_b"][2] = st["choch_b"][2] = True             # BOS and the first CHoCH bar -> CHoCH
    st["choch_b"][3] = True                              # CHoCH continuing -> nothing
    st["choch_s"][4] = st["mss_s"][4] = True             # first CHoCH and MSS bar -> MSS
    st["mss_s"][5] = st["choch_s"][5] = True             # continuing -> nothing
    assert report.tv_struct_labels(st) == [[1, 1, "BOS"], [2, 1, "CHoCH"], [4, -1, "MSS"]]
    assert report.tv_struct_labels(st, 2) == [[0, 1, "CHoCH"], [2, -1, "MSS"]]   # offsets from the chart's first bar


def test_the_payload_carries_them_on_the_chart():
    src = open(report.__file__, encoding="utf-8").read()
    assert '"tv_struct": tv_struct_labels(struct_label_states(F), s),' in src


def test_a_close_exactly_at_the_level_then_above_is_a_break_by_hand():
    """Pine: close > snap and close[1] <= snap[1] and snap != lastBroken. Pivot highs 90 (bar 0) then 100 (bar 1, so 90
    becomes the last broken); bar 2 closes exactly at 100 and bar 3 above it: a BOS label on bar 3 only."""
    nan = float("nan")
    F = {"c": np.array([95.0, 96.0, 100.0, 101.0]), "v": np.zeros(4), "vol_sma20": np.ones(4), "aatr": np.ones(4),
         "piv_hi": np.array([90.0, 100.0, nan, nan]), "piv_lo": np.full(4, nan),
         "swing_piv_hi": np.full(4, nan), "swing_piv_lo": np.full(4, nan)}
    st = report.struct_label_states(F)
    assert st["bos_b"].tolist() == [False, False, False, True] and not st["bos_s"].any()
