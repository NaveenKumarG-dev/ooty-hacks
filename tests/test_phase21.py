from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fireline.react.benchmark import weather_index, _load_incident_for_sim


@pytest.mark.parametrize("unit", ["us", "ns"])
def test_hourly_weather(unit):
    times = pd.date_range("2023-01-01", periods=4, freq="h", tz="UTC").as_unit(unit)
    assert weather_index(times, times[0] + pd.Timedelta(minutes=59)) == 0
    assert weather_index(times, times[1]) == 1
    with pytest.raises(ValueError):
        weather_index(times, times[0] - pd.Timedelta(minutes=1))


def test_year_guard_before_io():
    p = Path("pyrostack_CA12320240101_g64x64_100m.npz")
    with pytest.raises(RuntimeError, match="development"):
        _load_incident_for_sim(p, p.with_suffix(".json"))


def test_epsg5070_true_north_rotation():
    from fireline.react.benchmark import grid_north_offset
    from pyproj import Transformer

    tr = Transformer.from_crs(4326, 5070, always_xy=True)
    for lon in (-120, -96, -72):
        x, y = tr.transform(lon, 40.0)
        angle = grid_north_offset([x - 3200, y - 3200, x + 3200, y + 3200], "EPSG:5070")
        # Albers cone constant for the two standard parallels.
        assert angle == pytest.approx(-0.60290277 * (lon + 96), abs=1e-4)
