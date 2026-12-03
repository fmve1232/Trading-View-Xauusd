"""Amendment G (audit/PREREGISTRATION.md, 2026-11-30): the engine's 10-year yield input.

G1  the factor is the 10-year T-note future (ZN=F, hourly bars on the hour, ~23 h a day) read with the existing inversion;
G2  under inversion the 10-year momentum term uses the negated rate of change (rising yields score against gold);
G3  ^TNX gives the yield LEVEL for the display and the 2s10s curve only, never a vote, a weight or a score.
"""
import dataclasses

import numpy as np
import pandas as pd

from quantum import features
from quantum.config import DEFAULT, ENGINE_VERSION
from quantum.data.market import SYM, load_synthetic


def _F(m, cfg=DEFAULT):
    return features.compute(m, cfg)


def test_the_registered_inputs():
    assert SYM["us10y"] == "ZN=F" and SYM["us10y_level"] == "^TNX"
    assert DEFAULT.invert_yield is True                      # a futures price moves opposite to the yield
    assert ENGINE_VERSION == "Q7.2-web.11"   # Amendment I (Amendment G was web.9, H web.10)


def _inverse_of_gold_1h(m, minutes=0):
    """A 'T-note' that is exactly 1 / gold's own 1H closes, stamped `minutes` past the hour."""
    g = m.htf["60"]
    s = g.assign(**{c: 1e5 / g[c] for c in ("open", "high", "low", "close")})
    s.index = s.index + pd.Timedelta(minutes=minutes)
    return s


def test_on_the_hour_bars_pair_with_gold_and_bars_20_minutes_late_never_do():
    """The defect G1 removes: ^TNX's hourly bars were stamped 20 minutes past the hour, so on 15m (and 5m) charts their
    returns landed one chart bar after gold's hourly returns and the correlation read ~0 whatever the true link. The same series on the hour
    reads its true link (here r = -1 by construction, +1 after the inversion's sign)."""
    m = load_synthetic("15m", bars=3000, seed=11)
    tail = slice(-500, None)
    on = _F(dataclasses.replace(m, ext_macro={**m.ext_macro, "us10y": _inverse_of_gold_1h(m, 0)}))
    late = _F(dataclasses.replace(m, ext_macro={**m.ext_macro, "us10y": _inverse_of_gold_1h(m, 20)}))
    assert np.nanmedian(on["avg_corr"]["Yld"][tail]) < -0.9
    assert abs(np.nanmedian(late["avg_corr"]["Yld"][tail])) < 0.1


def _with_trend(m, step):
    """A T-note price (or a yield) that moves by a factor exp(step) per hour: a clean trend, always positive."""
    g = m.htf["60"]
    v = 110.0 * np.exp(step * np.arange(len(g)))
    s = pd.DataFrame({"open": v, "high": v + 0.01, "low": v - 0.01, "close": v, "volume": 0.0}, index=g.index)
    return dataclasses.replace(m, ext_macro={**m.ext_macro, "us10y": s})


def test_momentum_scores_rising_yields_against_gold_under_inversion():
    """G2: a falling T-note price is rising yields: -5 for gold. Before the fix it scored +5 (the Pine inversion flipped
    the votes and the correlation sign but not the momentum term)."""
    m = load_synthetic("15m", bars=2000, seed=5)
    tail = slice(-200, None)
    falling = _F(_with_trend(m, -0.0005))                   # price down 0.05%/h: ROC(10) about -0.5%
    rising = _F(_with_trend(m, +0.0005))
    # Amendment I (I1): the hour after the weekend reopening reads Friday's close, so the factor does not count there
    reopen = (m.base.index[tail] >= "2025-02-02 22:00") & (m.base.index[tail] < "2025-02-02 23:00")
    assert reopen.sum() == 4
    for F in (falling, rising):
        assert np.array_equal(F["yld_valid"][tail], ~reopen)
        assert (F["yld_momentum"][tail][reopen] == 0.0).all()
        assert not (F["yld_rising"][tail][reopen].any() or F["yld_falling"][tail][reopen].any())
    cur = ~reopen
    assert (falling["yld_momentum"][tail][cur] == -5.0).all()
    assert (rising["yld_momentum"][tail][cur] == 5.0).all()
    assert falling["yld_rising"][tail][cur].all() and not falling["yld_falling"][tail].any()   # the votes agree with it
    # the old reading (a yield, no inversion) is unchanged: a rising yield is still -5 for gold
    plain = dataclasses.replace(DEFAULT, invert_yield=False)
    yld_up = _F(_with_trend(m, +0.0005), plain)
    assert (yld_up["yld_momentum"][tail][cur] == -5.0).all() and yld_up["yld_rising"][tail][cur].all()
    assert (yld_up["yld_momentum"][tail][reopen] == 0.0).all()


def test_the_curve_uses_the_yield_level_never_the_futures_price():
    m = load_synthetic("15m", bars=2000, seed=5)
    F = _F(m)
    ok = F["y2_valid"]
    assert ok.any()
    lvl, cur = F["y10_level"][ok], F["curve_2s10s"][ok]
    assert np.nanmax(np.abs(lvl - 4.3)) < 3.0               # a yield in percent, not a price near 110
    assert np.nanmax(np.abs(cur)) < 5.0
    no_level = dataclasses.replace(m, ext_macro={k: v for k, v in m.ext_macro.items() if k != "us10y_level"})
    F2 = _F(no_level)
    assert np.isnan(F2["y10_level"]).all() and not F2["y2_valid"].any()   # no level: no curve, never the price


def test_no_factor_means_no_10y_vote_and_no_fallback_to_the_level():
    m = load_synthetic("15m", bars=2000, seed=5)
    no_zn = dataclasses.replace(m, ext_macro={k: v for k, v in m.ext_macro.items() if k != "us10y"})
    F = _F(no_zn)
    assert not F["yld_valid"].any() and not F["yld_rising"].any() and not F["yld_falling"].any()
    assert (F["yld_momentum"] == 0.0).all()
    assert np.isfinite(F["y10_level"][-100:]).all()        # the level is still shown


def test_the_level_series_never_changes_the_score():
    """G3: the macro score, votes and weights are identical whatever ^TNX's level does."""
    m = load_synthetic("15m", bars=2000, seed=5)
    a = _F(m)
    lv = m.ext_macro["us10y_level"].copy()
    lv[["open", "high", "low", "close"]] = lv[["open", "high", "low", "close"]][::-1].to_numpy()
    b = _F(dataclasses.replace(m, ext_macro={**m.ext_macro, "us10y_level": lv}))
    for k in ("macro_strength", "macro_bull_votes", "macro_bear_votes", "yld_momentum"):
        assert np.array_equal(np.nan_to_num(a[k]), np.nan_to_num(b[k])), k
    assert np.allclose(np.nan_to_num(a["avg_corr"]["Yld"]), np.nan_to_num(b["avg_corr"]["Yld"]))


def test_the_shown_level_carries_the_time_it_was_last_updated():
    """Display: ^TNX trades only in US hours, so report._level_asof gives the open of the last ^TNX bar that opened
    before the chart bar's close (when the close it shows became final); none when it has no earlier bar."""
    from quantum import report
    m = load_synthetic("15m", bars=600, seed=5)
    lv = m.ext_macro["us10y_level"]
    i = len(m.base) - 1
    close_t = int(m.base.index[i].timestamp()) + m.tf_sec
    want = max(int(x.timestamp()) for x in lv.index if int(x.timestamp()) < close_t)
    assert report._level_asof(m, i) == want
    cut = lv[lv.index < lv.index[-1] - pd.Timedelta(days=3)]                 # the level stopped 3 days ago
    m2 = dataclasses.replace(m, ext_macro={**m.ext_macro, "us10y_level": cut})
    assert report._level_asof(m2, i) == int(cut.index[-1].timestamp()) and close_t - report._level_asof(m2, i) > 3 * 86400
    m3 = dataclasses.replace(m, ext_macro={k: v for k, v in m.ext_macro.items() if k != "us10y_level"})
    assert report._level_asof(m3, i) is None
