"""Phase 10.3.5 automated scientific, API, compatibility & regression tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from rasterio.transform import from_origin

from fireline.detection import (
    ActiveFireDetector,
    DetectionStatus,
    load_manifest,
    resolve_verified_artifacts,
    sha256_file,
)
from fireline.integration import Pipeline
from fireline.react_satellite.acquisition import (
    SatelliteAcquisitionError,
    acquire_scene_subset,
    compute_satellite_bbox_geometry,
    summarize_stac_feature,
)
from fireline.react_satellite.compatibility import (
    aggregate_active_fire_to_model_grid,
    build_model_window_spec,
    evaluate_engine_compatibility,
)
from fireline.react_satellite.schemas import SatelliteDetectRequest, SatelliteForecastRequest
from fireline.react_satellite.service import SatelliteReactService

REPO_ROOT = Path(__file__).resolve().parents[1]
INDIA_DEMO_TIF = Path(
    r"D:\Pyro Gaurd\dataset\cache\incident_replay_s2\EVT_IND_2021_22b3878183_during_12km.tif"
)
PYRO_GUARD_CKPT = Path(
    r"D:\Pyro Gaurd\models\react_stage1_v1_1\v1_1_exp02_skipv2_smallobj_hn\best_checkpoint.pt"
)


@pytest.fixture(scope="module")
def detector() -> ActiveFireDetector:
    return ActiveFireDetector(repo_root=REPO_ROOT, device="cpu")


@pytest.fixture(scope="module")
def pipeline():
    p = Pipeline(archive=REPO_ROOT / "releases" / "phase52_v4.zip")
    yield p
    p.close()


def test_detection_manifest_and_sha256_integrity():
    mf, ckpt_path, norm_path, norm_stats = resolve_verified_artifacts(repo_root=REPO_ROOT)
    assert mf.manifest_id == "pyro_guard_react_stage1_v1_1"
    assert sha256_file(ckpt_path) == mf.checkpoint_sha256
    assert sha256_file(norm_path) == mf.norm_stats_sha256
    assert norm_stats["channels"] == [0, 1, 2, 3, 4, 5]
    assert norm_stats["best_threshold"] == pytest.approx(0.6)
    assert norm_stats["temperature"] == pytest.approx(1.0047)
    if PYRO_GUARD_CKPT.is_file():
        assert sha256_file(PYRO_GUARD_CKPT) == mf.checkpoint_sha256


def test_detector_rejects_wrong_bands_and_normalized_0_1(detector: ActiveFireDetector):
    with pytest.raises(ValueError, match="Expected 6-band"):
        detector.preprocess(np.zeros((3, 64, 64), dtype=np.uint16))

    scaled = np.full((6, 64, 64), 0.25, dtype=np.float32)
    with pytest.raises(ValueError, match="normalized to \\[0, 1\\]"):
        detector.detect_array(scaled)


def test_no_fire_and_cloud_obscured_detection_semantics(detector: ActiveFireDetector):
    # Clean uniform vegetated-like DN values (no fire signal)
    bg = np.zeros((6, 64, 64), dtype=np.uint16)
    bg[0] = 600
    bg[1] = 850
    bg[2] = 750
    bg[3] = 2800
    bg[4] = 1600
    bg[5] = 800
    tr = from_origin(500000.0, 1300000.0, 20.0, 20.0)
    out = detector.detect_array(bg, crs="EPSG:32643", transform=tr)
    assert out.status == DetectionStatus.NO_FIRE_DETECTED
    assert out.total_fire_pixels == 0
    assert any("NOT proof" in w for w in out.warnings)

    # Full cloud cover via Sen2Cor SCL=9 -> insufficient usable imagery
    scl_cloud = np.full((64, 64), 9, dtype=np.uint8)
    out_cld = detector.detect_array(bg, crs="EPSG:32643", transform=tr, scl=scl_cloud)
    assert out_cld.status == DetectionStatus.INSUFFICIENT_USABLE_IMAGERY
    assert out_cld.quality_indicators["observable_pixel_fraction"] == 0.0
    assert out_cld.quality_indicators["cloud_fraction_scl"] == 1.0


def test_stac_metadata_missing_bands_and_temporal_causality():
    req_date = "2023-07-05"
    bbox = [-111.58, 31.42, -111.46, 31.54]
    base_geom = {
        "type": "Polygon",
        "coordinates": [[[-112.0, 31.0], [-111.0, 31.0], [-111.0, 32.0], [-112.0, 32.0], [-112.0, 31.0]]],
    }
    # Scene missing SWIR2 (B12) must be marked ineligible
    feat_missing = {
        "id": "S2A_MISSING_B12",
        "geometry": base_geom,
        "properties": {
            "datetime": "2023-07-03T18:00:00Z",
            "eo:cloud_cover": 2.0,
            "s2:processing_baseline": "05.09",
        },
        "assets": {k: {"href": f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/{k}.tif"} for k in ("blue", "green", "red", "nir08", "swir16")},
    }
    sm = summarize_stac_feature(feat_missing, bbox, req_date)
    assert sm["eligible"] is False
    assert sm["missing_required_bands"] == ["B12"]
    assert sm["observation_age_days"] == 2
    assert sm["pb04_offset_required"] is True

    # Acquiring a scene missing B12 raises structured MISSING_SPECTRAL_BANDS
    with pytest.raises(SatelliteAcquisitionError) as exc_info:
        acquire_scene_subset(bbox=bbox, scene_meta=sm, cache_dir=REPO_ROOT / "artifacts" / "react_satellite_cache")
    assert exc_info.value.code == "MISSING_SPECTRAL_BANDS"

    # Scene strictly AFTER requested date flagged non-causal
    feat_future = {
        "id": "S2A_FUTURE",
        "geometry": base_geom,
        "properties": {"datetime": "2023-07-06T18:00:00Z", "eo:cloud_cover": 0.0, "s2:processing_baseline": "05.09"},
        "assets": {k: {"href": f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/{k}.tif"} for k in ("blue", "green", "red", "nir08", "swir16", "swir22")},
    }
    sm_fut = summarize_stac_feature(feat_future, bbox, req_date)
    assert sm_fut["eligible"] is False
    assert sm_fut["observation_age_days"] == -1


def test_conservative_aggregation_clipping_and_engine_compatibility():
    # Build a 600x600 @ 20 m (12x12 km) synthetic mask with two distant active fire pixels
    fire = np.zeros((600, 600), dtype=np.uint8)
    fire[300, 300] = 1  # center pixel (inside 6.4x6.4 km window)
    fire[10, 10] = 1    # far corner pixel (outside 6.4x6.4 km window)
    obs = np.ones_like(fire, dtype=bool)
    tr = from_origin(500000.0, 1300000.0, 20.0, 20.0)
    win = build_model_window_spec(anchor_lon=75.055, anchor_lat=11.703, target_crs="EPSG:32643")
    agg = aggregate_active_fire_to_model_grid(
        fire_mask_src=fire,
        observable_mask_src=obs,
        src_crs="EPSG:32643",
        src_transform=tr,
        window=win,
    )
    # Center 1 px preserved by conservative max union; far corner reported clipped!
    assert agg["total_native_fire_pixels"] == 2
    assert agg["in_window_native_fire_pixels"] == 1
    assert agg["out_of_window_native_fire_pixels"] == 1
    assert agg["model_seed_cells_100m"] == 1
    assert agg["window_fire_coverage_fraction"] == pytest.approx(0.5)
    assert any("Clipping warning" in w for w in agg["warnings"])
    assert any("do not equate" in w.lower() for w in agg["warnings"])

    # Outside CONUS with provisional fuels -> hybrid BLOCKED, physics compatible!
    compat = evaluate_engine_compatibility(
        detection_status="fire_detected",
        seed_cells_100m=1,
        fuel_source_tier="provisional_worldcover_fbfm40",
        target_crs="EPSG:32643",
        is_conus=False,
        weather_available=True,
        terrain_valid_cells=4096,
        seed_on_burnable_cells=1,
    )
    by_id = {e["model_id"]: e for e in compat}
    assert by_id["logistic+guided_net"]["compatible"] is False
    assert by_id["rothermel_travel_time"]["compatible"] is True
    assert "acknowledge_provisional_fuels" in by_id["rothermel_travel_time"]["required_acknowledgements"]

    # Non-burnable seed -> ALL engines blocked!
    compat_nb = evaluate_engine_compatibility(
        detection_status="fire_detected",
        seed_cells_100m=4,
        fuel_source_tier="provisional_worldcover_fbfm40",
        target_crs="EPSG:32643",
        is_conus=False,
        weather_available=True,
        terrain_valid_cells=4096,
        seed_on_burnable_cells=0,
    )
    assert all(not e["compatible"] for e in compat_nb)

    # No-fire -> ALL engines blocked!
    compat_nf = evaluate_engine_compatibility(
        detection_status="no_fire_detected",
        seed_cells_100m=0,
        fuel_source_tier="validated_conus_fbfm40",
        target_crs="EPSG:5070",
        is_conus=True,
        weather_available=True,
        terrain_valid_cells=4096,
        seed_on_burnable_cells=0,
    )
    assert all(not e["compatible"] for e in compat_nf)


def test_oversized_bbox_validation():
    # ~111 km x 111 km (~12,000 km2) exceeds 900 km2 satellite detection limit
    with pytest.raises(SatelliteAcquisitionError) as exc_info:
        compute_satellite_bbox_geometry([76.0, 11.0, 77.0, 12.0])
    assert exc_info.value.code == "BBOX_TOO_LARGE"


@pytest.mark.skipif(not INDIA_DEMO_TIF.is_file(), reason="Read-only local Indian S2 demo scene not available")
def test_indian_local_scene_detection_and_tiled_regions(detector: ActiveFireDetector):
    out = detector.predict_geotiff(
        INDIA_DEMO_TIF,
        reference_date_utc=datetime(2021, 4, 1, tzinfo=timezone.utc),
    )
    assert out.status == DetectionStatus.FIRE_DETECTED
    assert out.image_shape == (600, 600)
    assert out.total_fire_pixels == 433
    assert len(out.detected_regions) == 16
    assert out.checkpoint_sha256 == load_manifest().checkpoint_sha256


def test_satellite_api_endpoints_and_validation(pipeline):
    from backend.app import create_app

    app = create_app(pipeline_factory=lambda archive: pipeline)
    with TestClient(app) as client:
        caps = client.get("/api/v1/react/satellite/capabilities")
        assert caps.status_code == 200
        body = caps.json()
        assert body["detection_model"]["manifest_id"] == "pyro_guard_react_stage1_v1_1"
        assert body["satellite_acquisition"]["temporal_causality_enforced"] is True
        ds = body["default_scenario"]
        assert ds["label"] == "Kelly Fire — Historical Satellite Replay"
        assert ds["bbox"] == [-123.884, 41.829, -123.807, 41.887]
        assert ds["default_date"] == "2023-08-15"
        assert ds["satellite_product_id"] == "S2B_10TDM_20230815_0_L2A"
        assert ds["exposure_status"]["locked_2024_holdout"] is False
        assert ds["exposure_status"]["is_independent_validation"] is False

        # Inverted BBOX rejected with 422
        bad = client.post(
            "/api/v1/react/satellite/scenes/search",
            json={"bbox": [77.0, 12.0, 76.0, 11.0], "requested_date": "2023-03-10"},
        )
        assert bad.status_code == 422

        # Unknown handover returns 404
        miss = client.get("/api/v1/react/satellite/handovers/sho-0000000000000000")
        assert miss.status_code == 404

        # Offline search succeeds without outbound HTTP
        off = client.post(
            "/api/v1/react/satellite/scenes/search",
            json={"bbox": [76.48, 11.52, 76.62, 11.66], "requested_date": "2023-03-10", "offline_only": True},
        )
        assert off.status_code == 200
        assert off.json()["offline_only"] is True
