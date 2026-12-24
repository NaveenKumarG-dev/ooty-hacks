"""Phase 10.3.7 unit & API tests for authentic Sentinel-2 RGB and active-fire segmentation comparison."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from rasterio.transform import from_origin

from fireline.detection import ActiveFireDetector, DetectionStatus
from fireline.integration import Pipeline
from fireline.react_satellite.acquisition import summarize_stac_feature
from fireline.react_satellite.overlays import (
    DEFAULT_FIRE_RGB,
    build_fire_overlay_rgba,
    build_native_comparison_artifacts,
    composite_annotated_rgb_png,
    render_native_natural_rgb_rgba,
)
from fireline.react_satellite.schemas import SatelliteDetectRequest
from fireline.react_satellite.service import SatelliteReactService

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = REPO_ROOT / "artifacts" / "react_satellite_cache"
KELLY_BBOX = [-123.884, 41.829, -123.807, 41.887]


@pytest.fixture(scope="module")
def pipeline():
    p = Pipeline(archive=REPO_ROOT / "releases" / "phase52_v4.zip")
    yield p
    p.close()


def _decode_png_rgba(png_bytes: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(png_bytes)).convert("RGBA"))


def test_earthsearch_boa_offset_already_applied_prevents_double_subtraction():
    bbox = KELLY_BBOX
    geom = {
        "type": "Polygon",
        "coordinates": [[[-124.0, 41.0], [-123.0, 41.0], [-123.0, 42.0], [-124.0, 42.0], [-124.0, 41.0]]],
    }
    assets = {
        k: {"href": f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/{k}.tif"}
        for k in ("blue", "green", "red", "nir08", "swir16", "swir22", "scl")
    }
    feat_es = {
        "id": "S2B_10TDM_20230815_0_L2A",
        "geometry": geom,
        "properties": {
            "datetime": "2023-08-15T19:13:02.783Z",
            "eo:cloud_cover": 0.35,
            "s2:processing_baseline": "05.09",
            "earthsearch:boa_offset_applied": True,
            "platform": "sentinel-2b",
        },
        "assets": assets,
    }
    sm_es = summarize_stac_feature(feat_es, bbox, "2023-08-15")
    assert sm_es["provider_boa_offset_applied"] is True
    assert sm_es["pb04_offset_required"] is False

    feat_raw_esa = {
        "id": "S2B_10TDM_20230815_RAW",
        "geometry": geom,
        "properties": {
            "datetime": "2023-08-15T19:13:02.783Z",
            "eo:cloud_cover": 0.35,
            "s2:processing_baseline": "05.09",
            "earthsearch:boa_offset_applied": False,
        },
        "assets": assets,
    }
    sm_raw = summarize_stac_feature(feat_raw_esa, bbox, "2023-08-15")
    assert sm_raw["provider_boa_offset_applied"] is False
    assert sm_raw["pb04_offset_required"] is True


def test_rgb_channel_order_exact_no_dilation_and_missing_bands():
    # Build synthetic 6-band stack with distinct R, G, B channels (B02=100, B03=500, B04=1200)
    arr6 = np.zeros((6, 40, 48), dtype=np.uint16)
    arr6[0] = 100   # B02 Blue
    arr6[1] = 500   # B03 Green
    arr6[2] = 1200  # B04 Red
    arr6[3] = 2600  # B8A
    arr6[4] = 1100  # B11
    arr6[5] = 450   # B12
    # Leave a 2-col NoData border on left
    arr6[:, :, :2] = 0
    valid = np.any(arr6 > 0, axis=0)

    rgb_rgba, cfg = render_native_natural_rgb_rgba(arr6, valid)
    assert rgb_rgba.shape == (40, 48, 4)
    assert cfg["rgb_bands"] == ["B04", "B03", "B02"]
    assert cfg["display_dn_lo"] == 0.0
    assert cfg["display_dn_hi"] == 2500.0
    # Valid pixel must have R > G > B matching B04=1200 > B03=500 > B02=100
    assert rgb_rgba[10, 10, 0] > rgb_rgba[10, 10, 1] > rgb_rgba[10, 10, 2]
    assert rgb_rgba[10, 10, 3] == 255
    # NoData pixel stays alpha=0
    assert rgb_rgba[10, 0, 3] == 0

    # Fire mask with a 3x3 block + isolated 1 px -> ZERO dilation outside predicted mask
    mask = np.zeros((40, 48), dtype=np.uint8)
    mask[10:13, 20:23] = 1  # 9 px block (1 interior + 8 boundary)
    mask[30, 35] = 1        # 1 isolated px (boundary)
    ov = build_fire_overlay_rgba(mask)
    nonzero_mask = ov[..., 3] > 0
    assert np.array_equal(nonzero_mask, mask > 0)
    assert int(nonzero_mask.sum()) == 10
    # Interior pixel uses semi-transparent fill (<255), boundary uses opaque 1-px inner outline (255)
    assert ov[11, 21, 3] < 255
    assert ov[10, 20, 3] == 255
    assert ov[30, 35, 3] == 255
    assert tuple(ov[30, 35, :3]) == DEFAULT_FIRE_RGB

    # Annotated composite differs strictly inside fire_mask pixels only!
    ann = _decode_png_rgba(composite_annotated_rgb_png(rgb_rgba, mask, opacity=0.72))
    outside = mask == 0
    assert np.array_equal(ann[outside], rgb_rgba[outside])
    assert not np.array_equal(ann[mask > 0], rgb_rgba[mask > 0])

    # Missing RGB bands raises clean ValueError
    with pytest.raises(ValueError, match="Missing required RGB bands"):
        render_native_natural_rgb_rgba(np.zeros((2, 16, 16), dtype=np.uint16), np.ones((16, 16), dtype=bool))


def test_kelly_fire_comparison_endpoints_alignment_and_offline_cache(pipeline):
    from backend.app import create_app

    app = create_app(pipeline_factory=lambda archive: pipeline)
    with TestClient(app) as client:
        # 1. Verified Kelly Fire Day 0 offline source -> LIVE inference
        r = client.post(
            "/api/v1/react/satellite/detections",
            json={
                "bbox": KELLY_BBOX,
                "requested_date": "2023-08-15",
                "scene_id": "S2B_10TDM_20230815_0_L2A",
                "offline_only": True,
                "sync": True,
            },
        )
        assert r.status_code == 200
        job = r.json()
        assert job["status"] == "completed"
        det_id = job["detection_id"]

        res = client.get(f"/api/v1/react/satellite/detections/{det_id}/result").json()
        comp = res["comparison"]
        assert comp["status"] == "ready"
        assert comp["scene_id"] == "S2B_10TDM_20230815_0_L2A"
        assert comp["platform"] == "sentinel-2b"
        assert comp["rgb_bands"] == ["B04", "B03", "B02"]
        assert comp["native_rgb_resolution_m"] == [10.0, 10.0]
        assert comp["display_rgb_resolution_m"] == [20.0, 20.0]
        assert comp["detection_resolution_m"] == [20.0, 20.0]
        assert comp["source_imagery_from_cache"] is True
        assert comp["prediction_is_cached"] is False
        assert comp["provider_boa_offset_applied"] is True
        assert comp["local_pb04_offset_subtracted"] is False
        assert comp["total_fire_pixels"] == res["detection"]["total_fire_pixels"]
        assert comp["total_fire_pixels"] > 0

        # Ensure metadata endpoint matches summary and stays lightweight (no base64 blobs)
        comp_api = client.get(f"/api/v1/react/satellite/detections/{det_id}/comparison")
        assert comp_api.status_code == 200
        assert comp_api.json()["segmentation_result_id"] == comp["segmentation_result_id"]
        assert "data:image" not in comp_api.text

        # Fetch all 3 PNGs and verify exact shape, unannotated RGB vs overlay alignment, and headers
        orig_resp = client.get(comp["urls"]["original_rgb"])
        ov_resp = client.get(comp["urls"]["fire_overlay"])
        ann_resp = client.get(comp["urls"]["annotated_rgb"] + "?opacity=0.8&download=1")
        assert orig_resp.status_code == 200 and orig_resp.headers["content-type"] == "image/png"
        assert orig_resp.headers["x-prediction-cached"] == "false"
        assert orig_resp.headers["x-source-cached"] == "true"
        assert orig_resp.headers["x-segmentation-result-id"] == comp["segmentation_result_id"]
        assert "attachment;" in ann_resp.headers["content-disposition"]

        orig = _decode_png_rgba(orig_resp.content)
        ov = _decode_png_rgba(ov_resp.content)
        ann = _decode_png_rgba(ann_resp.content)
        h, w = comp["image_shape"]
        assert orig.shape == (h, w, 4)
        assert ov.shape == (h, w, 4)
        assert ann.shape == (h, w, 4)

        # Ensure RGB is authentic vegetation/terrain (NOT crushed black from PB04 double-subtraction!)
        green_median = float(np.median(orig[..., 1][orig[..., 3] > 0]))
        assert green_median > 50.0, f"Expected authentic green reflectance, got median G={green_median}"

        # Overlay positive pixel count MUST match detection output exactly
        ov_pos = ov[..., 3] > 0
        assert int(ov_pos.sum()) == comp["total_fire_pixels"]
        # Unmarked pixels must be byte-identical between original RGB and annotated RGB
        assert np.array_equal(orig[~ov_pos], ann[~ov_pos])
        # Marked pixels must visibly change in annotated RGB
        assert not np.array_equal(orig[ov_pos], ann[ov_pos])

        # 2. Cloud-obscured 2023-08-18 scene -> authentic cloud RGB, ZERO overlay markings
        r_cld = client.post(
            "/api/v1/react/satellite/detections",
            json={
                "bbox": KELLY_BBOX,
                "requested_date": "2023-08-18",
                "scene_id": "S2B_10TDM_20230818_0_L2A",
                "offline_only": True,
                "sync": True,
            },
        )
        assert r_cld.status_code == 200
        cld_res = client.get(f"/api/v1/react/satellite/detections/{r_cld.json()['detection_id']}/result").json()
        assert cld_res["detection"]["status"] == "insufficient_usable_imagery"
        assert cld_res["comparison"]["status"] == "insufficient_usable_imagery"
        cld_ov = _decode_png_rgba(client.get(cld_res["comparison"]["urls"]["fire_overlay"]).content)
        assert int((cld_ov[..., 3] > 0).sum()) == 0
        cld_rgb = _decode_png_rgba(client.get(cld_res["comparison"]["urls"]["original_rgb"]).content)
        assert float(np.median(cld_rgb[..., 0][cld_rgb[..., 3] > 0])) > 180.0  # bright cloud deck

        # 3. Unknown detection_id returns 404
        assert client.get("/api/v1/react/satellite/detections/det-0000000000000000/comparison").status_code == 404
        assert client.get("/api/v1/react/satellite/detections/det-0000000000000000/images/original-rgb.png").status_code == 404


def test_viz_render_failure_does_not_invalidate_detection(pipeline, tmp_path):
    svc = SatelliteReactService(pipeline, repo_root=REPO_ROOT, cache_dir=CACHE_DIR, detection_device="cpu")
    try:
        with patch(
            "fireline.react_satellite.service.build_native_comparison_artifacts",
            side_effect=RuntimeError("Simulated PNG encoder failure"),
        ):
            job = svc.submit_detection(
                SatelliteDetectRequest(
                    bbox=KELLY_BBOX,
                    requested_date="2023-08-15",
                    scene_id="S2B_10TDM_20230815_0_L2A",
                    offline_only=True,
                    sync=True,
                ),
                "local",
            )
            assert job["status"] == "completed"
            res = svc.get_detection_result(job["detection_id"], "local")
            assert res["detection"]["status"] == "fire_detected"
            assert res["comparison"]["status"] == "failed"
            assert "Simulated PNG encoder failure" in res["comparison"]["error"]
            with pytest.raises(FileNotFoundError):
                svc.get_detection_image(job["detection_id"], "local", "original_rgb")
    finally:
        svc.close()


def test_no_fire_comparison_returns_clean_empty_overlay(tmp_path):
    det = ActiveFireDetector(repo_root=REPO_ROOT, device="cpu")
    bg = np.zeros((6, 64, 64), dtype=np.uint16)
    bg[0] = 350
    bg[1] = 550
    bg[2] = 320
    bg[3] = 2800
    bg[4] = 1400
    bg[5] = 600
    out = det.detect_array(bg, crs="EPSG:32610", transform=from_origin(426580.0, 4637620.0, 20.0, 20.0))
    assert out.status == DetectionStatus.NO_FIRE_DETECTED
    arts = build_native_comparison_artifacts(
        arr6=bg,
        valid_mask=out.valid_mask,
        fire_mask=out.fire_mask,
        cache_dir=tmp_path,
        scene_id="SYNTH_NO_FIRE",
        bbox_wgs84=KELLY_BBOX,
    )
    ov = _decode_png_rgba(arts["fire_overlay_png"])
    assert int((ov[..., 3] > 0).sum()) == 0
    rgb = _decode_png_rgba(arts["original_rgb_png"])
    assert rgb.shape == (64, 64, 4)
    assert rgb[10, 10, 1] > rgb[10, 10, 2]
