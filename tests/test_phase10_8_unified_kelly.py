"""Phase 10.8 unit & temporal-causality verification for the unified Kelly Fire lifecycle demo."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fireline.demo_scenario import (
    MUDUMALAI_BBOX,
    get_kelly_bbox,
    get_unified_demo_scenario,
    load_kelly_scenario_raw,
)
from fireline.prevent_geospatial.acquisition import fetch_sentinel2_veg_indices_optional
from fireline.prevent_geospatial.api import router as prevent_geo_router
from fireline.prevent_geospatial.cache import describe_cached_region, make_static_v3_key
from fireline.prevent_geospatial.spec import compute_grid_geometry


def test_shared_kelly_scenario_matches_react_default():
    raw = load_kelly_scenario_raw()
    unified = get_unified_demo_scenario()
    mini = FastAPI()
    mini.include_router(prevent_geo_router)
    client = TestClient(mini)

    resp = client.get("/api/v1/prevent/region/default")
    assert resp.status_code == 200
    dj = resp.json()

    assert dj["bbox_wgs84"] == raw["bbox"] == unified["bbox_wgs84"] == list(get_kelly_bbox())
    assert dj["scenario_id"] == raw["scenario_id"] == "kelly_fire_smith_river_2023"
    assert dj["analysis_date"] == "2023-08-14"
    assert dj["ignition_probability"] is None
    assert dj["is_historical_replay"] is True
    assert dj["geometry"]["is_default_kelly"] is True
    assert dj["geometry"]["is_conus_region"] is True
    assert dj["geometry"]["is_india_region"] is False
    assert dj["geometry"]["projected_crs"] == "EPSG:32610"
    assert dj["mudumalai_preset"]["bbox_wgs84"] == list(MUDUMALAI_BBOX)
    assert any(p["id"] == "mudumalai_live" for p in dj["secondary_presets"])


def test_prefire_timestamp_strictly_precedes_satellite_overpass():
    unified = get_unified_demo_scenario()
    prefire_dt = datetime.fromisoformat(unified["prevent_prefire_valid_time_utc"].replace("Z", "+00:00"))
    sat_dt = datetime.fromisoformat(unified["satellite_acquisition_utc"].replace("Z", "+00:00"))
    assert prefire_dt < sat_dt
    delta_h = (sat_dt - prefire_dt).total_seconds() / 3600.0
    assert 20.0 <= delta_h <= 26.0  # 23.22 hours prior

    # Confirm 2023-08-15 12:00 LST (20:00Z) would be 47 min AFTER satellite overpass
    aug15_noon_lst = datetime(2023, 8, 15, 20, 0, tzinfo=timezone.utc)
    assert aug15_noon_lst > sat_dt


def test_static_cache_key_isolates_historical_dates():
    bbox = list(get_kelly_bbox())
    k_op = make_static_v3_key(bbox, 64, analysis_date=None)
    k_12 = make_static_v3_key(bbox, 64, analysis_date="2023-08-12")
    k_13 = make_static_v3_key(bbox, 64, analysis_date="2023-08-13")
    k_14 = make_static_v3_key(bbox, 64, analysis_date="2023-08-14")
    assert len({k_op, k_12, k_13, k_14}) == 4


def test_sentinel2_veg_rejects_post_cutoff_scene(monkeypatch):
    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "features": [
                    {
                        "id": "S2B_FAKE_POST_FIRE",
                        "properties": {"datetime": "2023-08-20T19:00:00Z", "eo:cloud_cover": 1.0},
                        "assets": {"red": {"href": "https://sentinel-cogs.s3.us-west-2.amazonaws.com/fake.tif"}},
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json=None):
            assert json["datetime"] == "../2023-08-14T23:59:59Z"
            return _FakeResp()

    import fireline.prevent_geospatial.acquisition as acq

    monkeypatch.setattr(acq.httpx, "Client", _FakeClient)
    geom = compute_grid_geometry(list(get_kelly_bbox()), 64)
    out = fetch_sentinel2_veg_indices_optional(geom, max_datetime_utc="2023-08-14T23:59:59Z")
    assert out["ndvi"] is None
    assert out["ndmi"] is None
    assert out["provenance"]["available"] is False
    assert "exceeds causal cutoff" in out["provenance"]["reason"]


@pytest.mark.parametrize("date_str", ["2023-08-12", "2023-08-13", "2023-08-14"])
def test_offline_recompute_cached_kelly_prefire_dates(date_str: str):
    bbox = list(get_kelly_bbox())
    ci = describe_cached_region(bbox, 64, analysis_date=date_str, spinup_days=120)
    if not (ci.get("cached") and ci.get("cache_version") == "v3"):
        pytest.skip(f"Offline Kelly cache not populated for {date_str}")

    mini = FastAPI()
    mini.include_router(prevent_geo_router)
    client = TestClient(mini)
    r = client.post(
        "/api/v1/prevent/region/analyze",
        json={
            "bbox": bbox,
            "analysis_date": date_str,
            "spinup_days": 120,
            "offline_only": True,
            "force_recompute_inference": True,
            "sync": True,
        },
    )
    assert r.status_code == 200
    rj = r.json()
    assert rj["analysis_mode"] == "historical_reanalysis"
    assert rj["analysis_date_local"] == date_str
    assert rj["data_origin"] == "cached_real_data"
    assert rj["inference_origin"] == "newly_executed"
    assert rj["recomputed_cffdrs_from_raw"] is True
    assert rj["ignition_probability"] is None
    assert rj["weather_summary"]["valid_time_status"] == "historical_reanalysis"
    # Forecast horizons MUST be disabled for historical dates
    for h in ("24", "48", "72", "96"):
        assert rj["horizon_availability"][h]["available"] is False
    # Causal vegetation check (never after analysis_date or satellite overpass!)
    veg = rj["sources"].get("vegetation_context") or {}
    if veg.get("available") and veg.get("datetime_utc"):
        assert veg["datetime_utc"] <= f"{date_str}T23:59:59Z"
        assert veg["datetime_utc"] < "2023-08-15T19:13:02.783000Z"
    assert "Indian" not in rj["interpretation_note"]
    assert all("Indian" not in w for w in rj["warnings"])
