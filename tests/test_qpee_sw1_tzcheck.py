"""The clock check (quantum/research/qpee_sw1_tzcheck.py) on synthetic minutes: a release spike at 08:30 New York time
is found at 12:30 UTC in summer and 13:30 UTC in winter only under the right clock."""
import numpy as np
import pandas as pd

from quantum.research import qpee_sw1_tzcheck as TZ


def minutes_with_spikes(stamp_is_new_york: bool) -> pd.DataFrame:
    idx = pd.date_range("2015-01-05", "2015-08-29", freq="1min", tz="UTC")
    idx = idx[(idx.dayofweek < 5) & (idx.hour >= 10) & (idx.hour < 17)]
    rng = np.random.default_rng(1)
    c = 1200 + np.cumsum(rng.normal(0, 0.01, len(idx)))
    ny = idx.tz_convert("America/New_York")
    true_release = (ny.hour == 8) & (ny.minute == 30)
    jump = np.where(true_release, 5.0, 0.0)
    c = c + np.cumsum(jump)
    if stamp_is_new_york:                                  # cached as fixed EST although the stamps were New York time
        summer = (ny.tz_localize(None) - idx.tz_localize(None)) == pd.Timedelta(hours=-4)
        idx = idx + pd.to_timedelta(np.where(summer, 3600, 0), unit="s")
    return pd.DataFrame({"mc": c}, index=idx)


def test_the_release_minute_identifies_the_clock():
    m = minutes_with_spikes(stamp_is_new_york=True)
    a = TZ.release_minutes(m, TZ.shifted(m.index, "fixed_est"))
    b = TZ.release_minutes(m, TZ.shifted(m.index, "new_york"))
    assert next(iter(a["ny_summer"]["top_minute_counts"])) == "13:30"       # wrong clock: summer an hour late
    assert next(iter(b["ny_summer"]["top_minute_counts"])) == "12:30"
    assert next(iter(b["ny_winter"]["top_minute_counts"])) == "13:30"
    m2 = minutes_with_spikes(stamp_is_new_york=False)
    c = TZ.release_minutes(m2, TZ.shifted(m2.index, "fixed_est"))
    assert next(iter(c["ny_summer"]["top_minute_counts"])) == "12:30"       # data that really is fixed EST
