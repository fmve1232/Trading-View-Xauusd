"""QPEE Study B (research/registrations/QPEE-B.json). Synthetic data only: ATR / sigma parity with B36, the matching rule
by hand, no look-ahead in a trade's own measures, the Part 3 identity and the loss attribution sum exactly, and the
end-to-end run on synthetic directories."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from quantum.research import b32 as B
from quantum.research import b36
from quantum.research import qpee_b as QB
from tests.test_qpee_a import _trades, _write, walk


def _ctx(df):
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b36.STEP)
    return QB.Ctx(X, gi)


def test_atr_sigma_equal_b36_features():
    df = walk(start="2020-04-06", days=60)                          # B36 fits its HMM on development-dated bars
    X = B.build(df)
    start = int(np.searchsorted(X.t, int((df.index[0] + B.WARMUP).timestamp())))
    gi = np.arange(start, len(X.c) - 2, b36.STEP)
    G = b36.features(X, gi, None, None)
    mine = QB.atr_sigma(X, gi)
    np.testing.assert_allclose(mine["atr"], G["atr"])
    np.testing.assert_allclose(mine["sigma"], G["sigma"])


def test_matching_rule_by_hand():
    C = _ctx(walk(days=70))
    X = C.X
    k = int(np.searchsorted(X.t, int(pd.Timestamp("2026-11-18 13:00", tz="UTC").timestamp())))
    js = QB.candidates(C, k)
    assert len(js)
    for j in js:
        assert C.week[j] == C.week[k] and C.day[j] != C.day[k]
        dm = abs(C.mod[j] - C.mod[k])
        assert min(dm, 1440 - dm) <= 60
        assert C.terc_of(int(j)) == C.terc_of(k)
    # every bar meeting the rule is a candidate (none silently dropped)
    allj = [j for j in range(len(X.t)) if C.week[j] == C.week[k] and C.day[j] != C.day[k] and X.t[j] >= C.t0
            and min(abs(C.mod[j] - C.mod[k]), 1440 - abs(C.mod[j] - C.mod[k])) <= 60 and C.terc_of(j) == C.terc_of(k)
            and j + 1 < len(X.c)]
    assert sorted(js.tolist()) == allj


def test_own_measures_have_no_look_ahead():
    df = walk(days=70)
    C, Cc = _ctx(df), _ctx(df.iloc[: int(len(df) * 0.8)])
    k = int(len(Cc.X.t) * 0.5)
    for d in (1, -1):
        E = C.X.o[k]
        a, b = QB.sym_and_dir(C, k, d, E), QB.sym_and_dir(Cc, k, d, E)
        assert a == b or all((np.isnan(a[x]) and np.isnan(b[x])) or a[x] == b[x] for x in a)
        oa, ob = QB.own_stop(C, k, d, E, 12.0), QB.own_stop(Cc, k, d, E, 12.0)
        assert all((np.isnan(oa[x]) and np.isnan(ob[x])) or oa[x] == pytest.approx(ob[x]) for x in oa)


@pytest.fixture(scope="module")
def dirs(tmp_path_factory):
    base = tmp_path_factory.mktemp("qpeeb")
    df = walk()
    rd, store, ledger = str(base / "rd"), str(base / "store"), str(base / "ledger")
    _write(df[df.index < pd.Timestamp("2026-11-18 21:45", tz="UTC")], rd, "TD_XAU_USD_5min")
    _write(df[df.index >= pd.Timestamp("2026-11-01", tz="UTC")], store, "XAU_USD_5m")
    for sub in ("holdout/archive", "trade_diag", "research_forward"):
        os.makedirs(os.path.join(ledger, sub))
    tr = _trades(df[df.index >= pd.Timestamp("2026-10-20", tz="UTC")])
    json.dump(tr, open(os.path.join(ledger, "holdout", "15m_h4.json"), "w"))
    json.dump(tr[:5], open(os.path.join(ledger, "holdout", "15m_treatment.json"), "w"))
    rows = []
    for n, x in enumerate(tr):
        t_close = int(pd.Timestamp(x["entry_time"]).timestamp()) + 900
        st = ("CONFIRMED", "INVALIDATED", "EXPIRED")[n % 3]
        rows.append({"status": st, "dir": 1 if x["dir"] == "LONG" else -1, "t_close": t_close, "kind": "BREAK", "tf": "15m",
                     "backfill": False, "t_conf": t_close + 1800 if st == "CONFIRMED" else None})
    json.dump({"rule": "x", "rows": rows}, open(os.path.join(ledger, "research_forward", "CONFIRM-LIVE.json"), "w"))
    json.dump({"id": "B9", "trades": [{"t_close": rows[0]["t_close"], "dir": 1, "entry": None}]},
              open(os.path.join(ledger, "research_forward", "B9-GRAB-FWD.json"), "w"))
    json.dump({"id": "B15e", "trades": []}, open(os.path.join(ledger, "research_forward", "B15e-ENGINE-FWD.json"), "w"))
    return rd, store, ledger


def test_end_to_end_identities_sum_exactly(dirs, tmp_path):
    rd, store, ledger = dirs
    r = QB.run(rd, store, ledger, str(tmp_path / "b.json"), "2026-12-31T00:00:00+00:00")
    blk = r["P1_h4"]["15m"]["all_keys"]
    assert blk["n"] >= 30
    for key, cell in blk["part3_entry_price"].items():
        if isinstance(cell, dict) and "identity" in cell:
            assert abs(cell["identity"]["sum_check"]) < 1e-9, key
    for key, cell in blk["loss_attribution"].items():
        assert cell["sum_check"] < 1e-9, key
    p2 = r["P2_confirm_panel"]
    assert p2["setups"] == len(json.load(open(os.path.join(ledger, "research_forward", "CONFIRM-LIVE.json")))["rows"]) - p2["excluded_no_bar"]
    for T in ("T15", "T20"):
        if "identity" in p2[T]:
            assert abs(p2[T]["identity"]["sum_check"]) < 1e-9
    assert r["P1b_arm_overlap"]["treatment|15m"]["share_coinciding_with_h4"] == 1.0
    assert r["ninety"]["verdict"] in ("90% is supported", "90% is not supported by this data")
    assert set(blk["part1_direction"]["holm"]) == {f"sym{x:g}|{c}" for x in (10, 15, 20) for c in ("vs50", "vs_matched")}
    assert len(blk["part2_timing"]["delay_counterfactual"]["holm"]) == 16
    assert len(blk["part3_entry_price"]["holm_anchored"]) == 10


def test_amendment_a1_full_freeze_key_and_reproduction_prefix(tmp_path):
    """QPEE-A-A1 / QPEE-B-A1: keys that share their first 16 characters stay separate; the reproduction check matches the
    ledger's three-part key by the report's two-part prefix."""
    led = tmp_path / "led"
    (led / "holdout" / "archive").mkdir(parents=True)
    base = {"dir": "LONG", "entry": 100.0, "sl": 90.0, "tp1": 110.0, "tp2": 120.0, "exit": 101.0, "exit_reason": "FLIP",
            "gross_pts": 1.0, "entry_time": "2026-11-20T10:00:00+00:00", "exit_time": "2026-11-20T11:00:00+00:00"}
    tr = [dict(base, freeze_key=QB.DIAG_KEY + ":090418672c210848", gross_pts=-0.37),
          dict(base, freeze_key="1f88aad357497da4:ffffffffffffffff:090418672c210848", gross_pts=5.0)]
    (led / "holdout" / "archive" / "5m_h4.json").write_text(json.dumps(tr))
    rep = QB.reproduce_diag(str(led))
    assert rep["5m"]["n"] == 1 and rep["5m"]["mean_gross_r"] == pytest.approx(-0.037)
    assert rep["5m"]["verdict"] == "REPRODUCED"
    keys = {t.get("freeze_key") for t in tr}
    assert len(keys) == 2 and len({k[:16] for k in keys}) == 1                     # the old grouping merged these
