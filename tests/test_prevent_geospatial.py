"""Phase 10.2 unit, geospatial correctness, cache isolation, and API integration tests."""

from __future__ import annotations

import base64

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fireline.prevent_geospatial.acquisition import _idw_grid, simard_emc_pct
from fireline.prevent_geospatial.api import router as prevent_geo_router
from fireline.prevent_geospatial.cache import describe_cached_region, make_env_cache_key, make_spatial_key
from fireline.prevent_geospatial.spec import (
    DEFAULT_MUDUMALAI_BBOX,
    compute_grid_geometry,
    select_utm_epsg,
    validate_bbox,
)


def test_bbox_validation_rejects_invalid_regions():
    # Valid default
    assert validate_bbox(DEFAULT_MUDUMALAI_BBOX) == DEFAULT_MUDUMALAI_BBOX
    # Zero area
    with pytest.raises(ValueError, match="Zero-area"):
        validate_bbox([76.5, 11.5, 76.5, 11.6])
    # Inverted latitude
    with pytest.raises(ValueError, match="Inverted latitude"):
        validate_bbox([76.5, 11.7, 76.6, 11.5])
    # Antimeridian crossing / inverted longitude
    with pytest.raises(ValueError, match="Antimeridian"):
        validate_bbox([179.0, 10.0, -179.0, 11.0])
    # Out of Copernicus DEM / WorldCover latitude coverage
    with pytest.raises(ValueError, match="outside supported"):
        validate_bbox([10.0, 84.0, 11.0, 85.0])
    # Too small (< 0.5 km)
    with pytest.raises(ValueError, match="too small"):
        compute_grid_geometry([76.57, 11.58, 76.571, 11.581])
    # Too large (> 2500 km2)
    with pytest.raises(ValueError, match="too large"):
        compute_grid_geometry([76.0, 11.0, 77.0, 12.0])
    # Excessive aspect ratio (> 6:1)
    with pytest.raises(ValueError, match="aspect ratio"):
        compute_grid_geometry([76.50, 11.58, 76.65, 11.59])


def test_utm_metric_geometry_and_mudumalai_resolution():
    assert select_utm_epsg(11.58, 76.57) == 32643
    assert select_utm_epsg(-33.86, 151.20) == 32756
    geom = compute_grid_geometry(DEFAULT_MUDUMALAI_BBOX, grid_size=64)
    assert geom["projected_crs"] == "EPSG:32643"
    assert geom["is_default_mudumalai"] is True
    assert geom["is_india_region"] is True
    assert 6300 < geom["width_m"] < 6600
    assert 6300 < geom["height_m"] < 6600
    assert 98.0 < geom["resolution_x_m"] < 103.0
    assert 98.0 < geom["resolution_y_m"] < 103.0
    assert geom["cell_count"] == 4096
    assert geom["orientation"] == "row_0_north_col_0_west"


def test_asymmetric_idw_north_up_orientation():
    # Place high value in NW corner, low value in SE corner -> row 0 col 0 MUST exceed row -1 col -1.
    bbox = (76.54, 11.55, 76.60, 11.61)
    pts = [(76.545, 11.605), (76.595, 11.555)]
    vals = [100.0, 0.0]
    grid = _idw_grid(pts, vals, bbox, 16, 16)
    assert grid[0, 0] > 90.0
    assert grid[-1, -1] < 10.0
    assert grid[0, 0] > grid[-1, 0]
    assert grid[0, 0] > grid[0, -1]


def test_simard_emc_monotonicity_and_bounds():
    low_rh = simard_emc_pct(30.0, 15.0)
    mid_rh = simard_emc_pct(30.0, 45.0)
    hi_rh = simard_emc_pct(30.0, 85.0)
    assert 1.0 <= float(low_rh) < float(mid_rh) < float(hi_rh) <= 40.0


def test_cache_key_isolation():
    k_a = make_env_cache_key(DEFAULT_MUDUMALAI_BBOX, 64, "20261223T07")
    k_b = make_env_cache_key([76.68, 11.38, 76.745, 11.44], 64, "20261223T07")
    k_c = make_env_cache_key(DEFAULT_MUDUMALAI_BBOX, 32, "20261223T07")
    k_d = make_env_cache_key(DEFAULT_MUDUMALAI_BBOX, 64, "20261223T08")
    assert len({k_a, k_b, k_c, k_d}) == 4
    assert make_spatial_key(DEFAULT_MUDUMALAI_BBOX, 64) != make_spatial_key([76.68, 11.38, 76.745, 11.44], 64)


def test_api_routes_validate_and_offline_cached_mudumalai():
    mini = FastAPI()
    mini.include_router(prevent_geo_router)
    client = TestClient(mini)

    d = client.get("/api/v1/prevent/region/default")
    assert d.status_code == 200
    dj = d.json()
    assert dj["scenario_id"] == "kelly_fire_smith_river_2023"
    assert dj["bbox_wgs84"] == [-123.884, 41.829, -123.807, 41.887]
    assert dj["analysis_date"] == "2023-08-14"
    assert dj["is_historical_replay"] is True
    assert dj["is_official_boundary"] is False
    assert dj["model_id"] == "cffdrs_fwi_v3"
    assert dj["legacy_model_id"] == "within_grid_rank_v1"
    assert dj["ignition_probability"] is None
    assert dj["mudumalai_preset"]["bbox_wgs84"] == list(DEFAULT_MUDUMALAI_BBOX)

    # Invalid BBOX -> 422
    bad = client.post("/api/v1/prevent/region/validate", json={"bbox": [76.5, 11.5, 76.5, 11.6]})
    assert bad.status_code == 422

    # Offline uncached custom BBOX -> honest 404 CACHE_MISS_OFFLINE
    miss = client.post(
        "/api/v1/prevent/region/analyze",
        json={"bbox": [78.00, 12.00, 78.06, 12.06], "offline_only": True, "sync": True},
    )
    assert miss.status_code == 404

    # Offline cached Mudumalai -> executes PREVENT v3 freshly when v3 cache exists!
    cache_info = describe_cached_region(DEFAULT_MUDUMALAI_BBOX, 64)
    if cache_info["cached"] and cache_info.get("cache_version") == "v3":
        r = client.post(
            "/api/v1/prevent/region/analyze",
            json={
                "bbox": list(DEFAULT_MUDUMALAI_BBOX),
                "offline_only": True,
                "force_recompute_inference": True,
                "sync": True,
            },
        )
        assert r.status_code == 200
        rj = r.json()
        assert rj["model_id"] == "cffdrs_fwi_v3"
        assert rj["legacy_model_id"] == "within_grid_rank_v1"
        assert rj["data_origin"] == "cached_real_data"
        assert rj["inference_origin"] == "newly_executed"
        assert rj["recomputed_cffdrs_from_raw"] is True
        assert rj["ignition_probability"] is None
        assert rj["valid_cell_count"] + rj["invalid_cell_count"] == 4096
        assert sum(rj["severity_class_counts"].values()) == 4096

        aid = rj["analysis_id"]
        lay = client.get(f"/api/v1/prevent/region/results/{aid}/layers")
        assert lay.status_code == 200
        lj = lay.json()
        assert lj["bounds_wgs84"] == [[DEFAULT_MUDUMALAI_BBOX[1], DEFAULT_MUDUMALAI_BBOX[0]], [DEFAULT_MUDUMALAI_BBOX[3], DEFAULT_MUDUMALAI_BBOX[2]]]
        data_url = lj["rasters"]["fwi_danger"]["url"]
        assert data_url.startswith("data:image/png;base64,")
        png_bytes = base64.b64decode(data_url.split(",", 1)[1])
        assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"
