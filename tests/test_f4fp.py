"""F4-FP (research/registrations/F4-FP.json): the criteria are the registered ones, are built only from entry-time
state, combine as registered, and the verdict follows the registered pass rule. Synthetic data only; the conditions
themselves (and their no-look-ahead property) are F4-WF's, tested in tests/test_f4wf.py."""
import json
import os

import numpy as np
import pandas as pd

from quantum.research import f4fp as P

REG = json.load(open(os.path.join(os.path.dirname(__file__), "..", "research", "registrations", "F4-FP.json")))


def test_criteria_are_the_registered_met_conditions():
    for k, c in (("1", "C1"), ("2", "C2"), ("3", "C3"), ("4", "C4")):
        st = REG["reference_states"][k]
        assert P.CRITERIA[c][0] == st["setup"]
        assert set(P.CRITERIA[c][1]) == set(st["met"])
        assert not set(P.CRITERIA[c][1]) & set(st["not_met"])
    assert P.UNITS == ("C1", "C2", "C3", "C4", "ALL")


def _row(setup, **kw):
    base = {"setup": setup, "h1": 1.0, "h4": 1.0, "room": 30.0, "disp": 1.5, "struct": 1.0, "hour": 9,
            "ext": 2.0, "pd": 0.1, "c0": 1, "c1": 0, "c2": -1}
    if setup in ("S2", "S4"):
        base["struct"] = -1.0
    base.update(kw)
    return base


def test_masks_require_every_met_condition_and_nothing_else():
    rows = [
        _row("S1"),                                    # 0: meets C1 and C3
        _row("S1", h4=-1.0),                           # 1: C1 only (C3 needs the 4h trend)
        _row("S1", h1=-1.0),                           # 2: C3 only (C1 needs the 1h trend)
        _row("S1", room=19.99),                        # 3: neither (both need room)
        _row("S1", hour=23),                           # 4: C1 only (C3 needs 07-20 UTC); hour is not a C1 condition
        _row("S2"),                                    # 5: C2 and C4
        _row("S2", room=5.0),                          # 6: C4 only (room is not a C4 condition)
        _row("S2", pd=0.5),                            # 7: neither (both need the outer 20%)
        _row("S3"), _row("S4"),                        # 8, 9: other setups never qualify
    ]
    m = P.criteria_masks(pd.DataFrame(rows))
    assert list(np.nonzero(m["C1"])[0]) == [0, 1, 4]
    assert list(np.nonzero(m["C3"])[0]) == [0, 2]
    assert list(np.nonzero(m["C2"])[0]) == [5]
    assert list(np.nonzero(m["C4"])[0]) == [5, 6]
    assert list(np.nonzero(m["ALL"])[0]) == [0, 1, 2, 4, 5, 6]


def test_masks_never_read_an_outcome():
    df = pd.DataFrame([_row("S1"), _row("S1", h4=-1.0), _row("S2"), _row("S2", room=5.0)])
    a = P.criteria_masks(df)
    df2 = df.copy()
    for c in ("c0", "c1", "c2"):
        df2[c] = -df2[c] + 1
    b = P.criteria_masks(df2)
    assert all((a[k] == b[k]).all() for k in a)


def test_verdict_is_the_registered_rule():
    ok = {"decided": 150, "lift_pts": 5.0, "net_r_ci95_3day": [0.01, 0.2]}
    assert P.verdict(ok, 0.01) == "PASS ON READ DATA"
    assert P.verdict({**ok, "decided": 99}, 0.01) == "INSUFFICIENT"
    assert P.verdict(ok, 0.06) == "FAIL"
    assert P.verdict({**ok, "lift_pts": -0.1}, 0.01) == "FAIL"
    assert P.verdict({**ok, "net_r_ci95_3day": [-0.01, 0.2]}, 0.01) == "FAIL"
