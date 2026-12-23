"""Unit tests verifying meteorological wind-vector geodesic orientation."""

from __future__ import annotations

import math

import numpy as np
from affine import Affine
from pyproj import Geod, Transformer

from fireline.react_historical.geospatial import build_wind_vectors_geojson


_GEOD = Geod(ellps="WGS84")


def _angular_diff_deg(a: float, b: float) -> float:
    return ((a - b + 180.0) % 360.0) - 180.0


def test_wind_vectors_cardinal_and_intercardinal_true_north_kelly_fire() -> None:
    """EPSG:5070 meridian convergence in California (~17 deg) must not skew wind arrow bearing."""
    to_5070 = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    cx, cy = to_5070.transform(-123.845, 41.858)
    tr = Affine(100.0, 0.0, cx - 3200.0, 0.0, -100.0, cy + 3200.0)

    cases = [
        (0.0, 180.0),    # FROM North -> blowing South
        (45.0, 225.0),   # FROM NE -> blowing SW
        (90.0, 270.0),   # FROM East -> blowing West
        (135.0, 315.0),  # FROM SE -> blowing NW
        (180.0, 0.0),    # FROM South -> blowing North
        (225.0, 45.0),   # FROM SW -> blowing NE
        (270.0, 90.0),   # FROM West -> blowing East
        (315.0, 135.0),  # FROM NW -> blowing SE
        (360.0, 180.0),  # wrap-around North
    ]
    for wd_from, expected_to in cases:
        fc = build_wind_vectors_geojson(
            np.full((64, 64), 6.0, dtype=np.float32),
            np.full((64, 64), wd_from, dtype=np.float32),
            tr,
            src_crs="EPSG:5070",
            step=64,
        )
        assert len(fc["features"]) == 1
        feat = fc["features"][0]
        props = feat["properties"]
        assert abs(_angular_diff_deg(props["wind_to_deg"], expected_to)) < 0.05
        (lon0, lat0), (lon1, lat1) = feat["geometry"]["coordinates"]
        az_fwd, _, dist_m = _GEOD.inv(lon0, lat0, lon1, lat1)
        az_norm = az_fwd % 360.0
        assert abs(_angular_diff_deg(az_norm, expected_to)) < 0.05
        assert abs(dist_m - 510.0) < 1.0  # 6.0 m/s * 85 m/(m/s)


def test_wind_vectors_speed_scaling_and_nonfinite_skip() -> None:
    to_5070 = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    cx, cy = to_5070.transform(-105.0, 39.5)
    tr = Affine(100.0, 0.0, cx - 3200.0, 0.0, -100.0, cy + 3200.0)

    ws = np.full((32, 32), 0.5, dtype=np.float32)
    wd = np.full((32, 32), 270.0, dtype=np.float32)
    ws[8, 8] = float("nan")
    ws[8, 24] = 20.0
    fc = build_wind_vectors_geojson(ws, wd, tr, src_crs="EPSG:5070", step=16)
    assert len(fc["features"]) == 3  # (8,8) skipped
    dists = []
    for f in fc["features"]:
        (lon0, lat0), (lon1, lat1) = f["geometry"]["coordinates"]
        _, _, d = _GEOD.inv(lon0, lat0, lon1, lat1)
        dists.append(round(d, 1))
    assert min(dists) == 280.0
    assert max(dists) == 900.0
    assert all(math.isfinite(d) for d in dists)
