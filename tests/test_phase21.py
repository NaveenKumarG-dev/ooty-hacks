from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fireline.react.benchmark import weather_index, _load_incident_for_sim


@pytest.mark.parametrize("unit", ["us", "ns"])
def test_hourly_weather(unit):
    times = pd.date_range("2023-01-01", periods=4, freq="h", tz="UTC").as_unit(unit)
    assert weather_index(times, times[0]+pd.Timedelta(minutes=59)) == 0
    assert weather_index(times, times[1]) == 1
    with pytest.raises(ValueError):
        weather_index(times, times[0]-pd.Timedelta(minutes=1))


def test_year_guard_before_io():
    p = Path("pyrostack_CA12320240101_g64x64_100m.npz")
    with pytest.raises(RuntimeError, match="development"):
        _load_incident_for_sim(p, p.with_suffix(".json"))
