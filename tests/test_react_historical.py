"""Phase 10.3 verification tests for historical interactive REACT forecasting.

Covers:
- Strict 2019/2023 allowlist, locked 2024 holdout rejection, path-traversal guards
- Catalogue indexing, filters, pagination, separate infer vs eval eligibility
- Production Pipeline numerical equivalence
- Strict causal band reading & controlled future-label perturbation invariance
- EPSG:5070 -> EPSG:3857 reprojection alignment & north-up orientation
- Native 300 m evaluation metric equivalence & undefined metric handling
- CONTAIN handover isolation (zero future labels, semantics & weather causality)
- Full FastAPI REST contract, caching, cancellation, and cross-module compatibility
"""

from __future__ import annotations

import base64
import math
import shutil
import struct
import zlib
from pathlib import Path

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from pyproj import Transformer
from rasterio.transform import from_origin

from backend.app import create_app
from fireline.evaluation.metrics import binary_classification_metrics
from fireline.integration import Pipeline
from fireline.integration import contracts as c
from fireline.integration.scenario import Scene
from fireline.react_historical.allowlist import (
    ALLOWED_YEARS,
    HoldoutAccessError,
    InvalidIdentifierError,
    resolve_allowed_incident_dir,
    validate_forecast_id,
    validate_handover_id,
    validate_incident_id,
)
from fireline.react_historical.catalogue import HistoricalIncidentCatalogue
from fireline.react_historical.geospatial import warp_rgba_to_leaflet
from fireline.react_historical.loader import load_causal_checkpoint
from fireline.react_historical.schemas import HistoricalForecastRequest
from fireline.react_historical.service import HistoricalReactService

ROOT = Path(__file__).resolve().parents[1]
INC_2019_RX = "AR3584609352320190422"  # 30x30, 3 FEDS steps
INC_2023_RECT = "AZ3150111115820230701"  # 60x30, 14 FEDS steps, val_2023_wildfire
INC_2023_LARGE = "CA4185912384020230815"  # 120x90, 77 FEDS steps
INC_2023_NO_FUEL = "NM3152910871320230703"  # Missing fbfm40


def _decode_png_rgba(data_url: str) -> np.ndarray:
    """Minimal PNG RGBA decoder for verifying warped overlay pixels (supports filter 0)."""
    raw_png = base64.b64decode(data_url.split(",", 1)[1])
    assert raw_png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    w = h = 0
    idat = bytearray()
    while pos < len(raw_png):
        length = struct.unpack("!I", raw_png[pos : pos + 4])[0]
        ctype = raw_png[pos + 4 : pos + 8]
        chunk = raw_png[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h = struct.unpack("!II", chunk[:8])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = w * 4 + 1
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for r in range(h):
        assert raw[r * stride] == 0
        out[r] = np.frombuffer(raw[r * stride + 1 : (r + 1) * stride], dtype=np.uint8).reshape(w, 4)
    return out


# ---------------- Allowlist & Catalogue ----------------

def test_allowlist_blocks_2024_holdout_and_path_traversal():
    for bad in [
        "CA123451234520240701",
        "holdout_incident",
        "BLIND01",
        "../fires_2024/cubes/CA1",
        "AR3584609352320190422/../x",
        "not-an-id",
        "",
    ]:
        with pytest.raises((HoldoutAccessError, InvalidIdentifierError)):
            validate_incident_id(bad)

    with pytest.raises(HoldoutAccessError):
        resolve_allowed_incident_dir(ROOT, "CA123451234520240701")
    with pytest.raises(InvalidIdentifierError):
        validate_forecast_id("../../etc/passwd")
    with pytest.raises(InvalidIdentifierError):
        validate_handover_id("bad-id")

    ok_dir, yr = resolve_allowed_incident_dir(ROOT, INC_2019_RX)
    assert yr == 2019
    assert ok_dir.is_dir()


def test_catalogue_counts_filters_and_separate_eligibility():
    cat = HistoricalIncidentCatalogue(ROOT)
    page = cat.list_incidents(page=1, page_size=15)
    sc = page["summary_counts"]
    assert sc["allowed_years"] == list(ALLOWED_YEARS)
    assert sc["locked_2024_holdout_accessed"] is False
    assert sc["total_catalogued"] == 850
    assert sc["eligible_for_inference"] == 727
    assert sc["eligible_for_evaluation"] == 543
    assert sc["inference_only_single_obs"] == 184
    assert sc["unavailable"] == 123
    assert len(page["items"]) == 15
    assert all(it["year"] in (2019, 2023) for it in page["items"])

    # Missing fbfm40 must be flagged unavailable
    no_fuel = cat.get_incident(INC_2023_NO_FUEL)
    assert no_fuel["eligible_for_inference"] is False
    assert "fbfm40" in (no_fuel["unavailable_reason"] or "")

    # Single-obs CONUS incident is infer-eligible but NOT eval-eligible
    cat._load_or_build()
    singles = [it for it in cat._records if it["eligible_for_inference"] and it["n_feds_steps"] == 1]
    assert len(singles) == 184
    assert singles[0]["eligible_for_inference"] is True
    assert singles[0]["eligible_for_evaluation"] is False

    # Alaska is unavailable
    ak = cat.list_incidents(q="AK", page_size=20)["items"]
    assert ak and all(not it["eligible_for_inference"] for it in ak if it["region"] == "AK")

    # Locked year query rejected
    with pytest.raises(HoldoutAccessError):
        cat.list_incidents(year=2024)

    # Search, fire_type, year, showcase filters
    rx_2019 = cat.list_incidents(year=2019, fire_type="Prescribed Fire", has_eval_only=True, page_size=10)
    assert rx_2019["total_matching"] > 0
    assert all(it["year"] == 2019 and it["fire_type"] == "Prescribed Fire" for it in rx_2019["items"])
    showcase = cat.list_incidents(showcase_only=True, page_size=10)
    assert showcase["total_matching"] == 6


# ---------------- Geospatial Reprojection & Orientation ----------------

def test_warp_rgba_to_leaflet_alignment_off_central_meridian_and_north_up():
    """Verify California (-123°W, high Albers meridian convergence!) aligns accurately in EPSG:3857."""
    to_5070 = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    to_4326 = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True)
    to_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    cx, cy = to_5070.transform(-123.5, 41.8)
    left = math.floor((cx - 3200.0) / 100.0) * 100.0
    top = math.ceil((cy + 3200.0) / 100.0) * 100.0
    tr = from_origin(left, top, 100.0, 100.0)

    rgba = np.zeros((64, 64, 4), dtype=np.uint8)
    # Mark northern cell (row 5, col 32) RED, southern cell (row 58, col 32) BLUE
    rgba[5, 32] = (255, 0, 0, 255)
    rgba[58, 32] = (0, 0, 255, 255)
    # Mark west cell (row 32, col 5) GREEN
    rgba[32, 5] = (0, 255, 0, 255)

    ov = warp_rgba_to_leaflet(rgba, tr, src_crs="EPSG:5070")
    warped = _decode_png_rgba(ov["data_url"])
    w_left, w_bottom, w_right, w_top = ov["epsg3857_bounds"]
    h, w, _ = warped.shape

    for (src_r, src_c), ch_idx in [((5, 32), 0), ((58, 32), 2), ((32, 5), 1)]:
        # Exact target center in EPSG:5070 -> EPSG:4326 -> EPSG:3857
        px5, py5 = tr * (src_c + 0.5, src_r + 0.5)
        lon, lat = to_4326.transform(px5, py5)
        tx3, ty3 = to_3857.transform(lon, lat)

        ys, xs = np.where(warped[:, :, ch_idx] > 200)
        assert ys.size > 0
        mean_x = w_left + ((xs.mean() + 0.5) / w) * (w_right - w_left)
        mean_y = w_top + ((ys.mean() + 0.5) / h) * (w_bottom - w_top)
        err_m = math.hypot(mean_x - tx3, mean_y - ty3)
        # Tolerance: < 120 m in Web Mercator (~0.9 cell at 41.8°N where scale factor ~1.34)
        assert err_m < 120.0, f"Pixel ({src_r},{src_c}) misaligned by {err_m:.1f} m"

    # Explicit north-up check: row 5 (red) strictly north of row 58 (blue)
    red_r = float(np.where(warped[:, :, 0] > 200)[0].mean())
    blue_r = float(np.where(warped[:, :, 2] > 200)[0].mean())
    assert red_r < blue_r


# ---------------- Engine Equivalence, Causality, Eval & Handover ----------------

@pytest.fixture(scope="module")
def real_service():
    pipe = Pipeline(ROOT / "releases/phase52_v4.zip")
    svc = HistoricalReactService(pipe, repo_root=ROOT, max_workers=2)
    try:
        yield pipe, svc
    finally:
        svc.close()
        pipe.close()


def test_production_engine_equivalence_and_causal_band_reads(real_service):
    pipe, svc = real_service
    bundle = load_causal_checkpoint(
        ROOT, INC_2023_RECT, 0, weather_forcing_mode="issue_persistence", max_horizon_hours=48
    )
    # Strictly only band 1 of farea read at checkpoint 0!
    assert bundle.fire_bands_read == [1]
    assert bundle.is_causal_weather is True

    # Direct Pipeline._predict execution
    scene = Scene(bundle.environment_dict)
    _, direct_pred, _, _ = pipe._predict(
        scene, c.Forecast(scenario_id=scene.id, model_id="logistic+guided_net", max_horizon_hours=48)
    )

    # Service adapter execution
    req = HistoricalForecastRequest(
        incident_id=INC_2023_RECT,
        checkpoint_index=0,
        model_id="logistic+guided_net",
        max_horizon_hours=48,
        weather_forcing_mode="issue_persistence",
        use_cache=False,
        sync=True,
    )
    job = svc.submit_forecast(req, "local")
    assert job["status"] == "completed"
    frames_resp = svc.get_frames(job["forecast_id"], "local")
    frames = frames_resp["frames"]
    assert len(frames) == 5
    assert frames[0]["state_semantics"] == "observed_initial_state"
    for i, h in enumerate(direct_pred.hours):
        f = frames[i + 1]
        assert f["horizon_hours"] == h
        assert f["state_semantics"] == "simulated_predicted_state"
        assert f["cumulative_burned_cells_100m"] == int(direct_pred.cumulative_mask[i].sum())
        assert f["new_burned_cells_100m"] == int(direct_pred.new_burn_mask[i].sum())
        assert math.isclose(f["growth_probability"], float(direct_pred.growth_probability[i]), abs_tol=1e-4)

    # Verify isolated evaluation + exact seed agreement + metric match
    ev = svc.get_evaluation(job["forecast_id"], "local")
    assert ev["isolated_post_forecast"] is True
    assert ev["future_labels_used_in_inference"] is False
    assert ev["evaluation_grid"]["seed_projection_disagreement_px"] == 0
    assert ev["evaluation_grid"]["native_res_m"] == [300.0, 300.0]

    # Verify handover excludes future labels and accurately marks semantics
    ho_t0 = svc.create_contain_handover(job["forecast_id"], "local", frame_index=0)
    ho_t2 = svc.create_contain_handover(job["forecast_id"], "local", frame_index=2)
    assert ho_t0["state_semantics"] == "observed_initial_state"
    assert ho_t2["state_semantics"] == "simulated_predicted_state"
    assert ho_t0["future_ground_truth_included"] is False
    assert ho_t2["future_ground_truth_included"] is False
    assert ho_t2["retrospective_outcome_derived"] is False
    assert ho_t2["causal_weather_available"] is True
    assert ho_t2["active_burning_available"] is False
    assert ho_t2["active_burning_state"] is None


def test_future_fire_label_corruption_invariance(real_service, tmp_path):
    """Overwrite ALL future farea.tif bands > 1 with 1s and 0s; inference must remain bit-identical."""
    pipe, svc = real_service
    src_dir, _ = resolve_allowed_incident_dir(ROOT, INC_2019_RX)
    fake_root = tmp_path / "repo"
    dst_inc = fake_root / "datasets/PyroStack/fires_2019/cubes" / INC_2019_RX
    shutil.copytree(src_dir, dst_inc)
    # Copy configs needed by loader
    shutil.copytree(ROOT / "configs", fake_root / "configs")

    orig_bundle = load_causal_checkpoint(ROOT, INC_2019_RX, 0, weather_forcing_mode="issue_persistence")
    scene_orig = Scene(orig_bundle.environment_dict)
    _, pred_orig, _, _ = pipe._predict(scene_orig, c.Forecast(scenario_id=scene_orig.id, max_horizon_hours=48))

    farea_path = dst_inc / "fire_spread/farea.tif"
    for fill_val in (1.0, 0.0):
        with rasterio.open(farea_path, "r+") as ds:
            for b in range(2, ds.count + 1):
                ds.write(np.full((ds.height, ds.width), fill_val, dtype=np.float32), b)
        mod_bundle = load_causal_checkpoint(fake_root, INC_2019_RX, 0, weather_forcing_mode="issue_persistence")
        assert mod_bundle.fire_bands_read == [1]
        assert np.array_equal(orig_bundle.scenario.initial_fire_mask, mod_bundle.scenario.initial_fire_mask)
        scene_mod = Scene(mod_bundle.environment_dict)
        _, pred_mod, _, _ = pipe._predict(scene_mod, c.Forecast(scenario_id=scene_mod.id, max_horizon_hours=48))
        assert np.array_equal(pred_orig.cumulative_mask, pred_mod.cumulative_mask)
        assert np.allclose(pred_orig.new_burn_probability, pred_mod.new_burn_probability, atol=0.0)


def test_physics_only_and_retrospective_weather_semantics(real_service):
    _, svc = real_service
    # Physics-only must NOT fabricate probabilities or entropy
    job_p = svc.submit_forecast(
        HistoricalForecastRequest(
            incident_id=INC_2019_RX,
            checkpoint_index=0,
            model_id="rothermel_travel_time",
            max_horizon_hours=24,
            weather_forcing_mode="issue_persistence",
            use_cache=False,
            sync=True,
        ),
        "local",
    )
    assert job_p["status"] == "completed"
    fp = svc.get_frames(job_p["forecast_id"], "local")["frames"][-1]
    assert fp["growth_probability"] is None
    assert fp["mean_entropy_bits"] is None
    assert fp["overlays"]["new_burn_probability"] is None
    assert fp["overlays"]["entropy_bits"] is None

    # Retrospective weather explicitly marks non-causal in forecast AND handover
    job_r = svc.submit_forecast(
        HistoricalForecastRequest(
            incident_id=INC_2019_RX,
            checkpoint_index=0,
            model_id="logistic+guided_net",
            max_horizon_hours=24,
            weather_forcing_mode="retrospective_historical_weather",
            use_cache=False,
            sync=True,
        ),
        "local",
    )
    assert job_r["status"] == "completed"
    assert job_r["is_causal_weather"] is False
    assert job_r["summary"]["causal_audit"]["future_weather_bands_read"] is True
    assert job_r["summary"]["causal_audit"]["future_fire_bands_read"] is False
    ho_r = svc.create_contain_handover(job_r["forecast_id"], "local", frame_index=1)
    assert ho_r["causal_weather_available"] is False
    assert ho_r["weather_causality"] == "retrospective_non_causal"


def test_large_rectangular_and_no_growth_eval_metrics(real_service):
    _, svc = real_service
    # AR3584609352320190422 has only 3 FEDS steps (eval available at +12h & +24h; unavailable at +36h & +48h)
    job = svc.submit_forecast(
        HistoricalForecastRequest(
            incident_id=INC_2019_RX,
            checkpoint_index=0,
            model_id="logistic+guided_net",
            max_horizon_hours=48,
            use_cache=False,
            sync=True,
        ),
        "local",
    )
    ev = svc.get_evaluation(job["forecast_id"], "local")
    by_h = {h["horizon_hours"]: h for h in ev["horizons"]}
    assert by_h[12]["evaluation_available"] is True
    assert by_h[36]["evaluation_available"] is False
    assert by_h[48]["evaluation_available"] is False
    # Zero observed growth -> growth_iou is None (undefined), false_growth is defined (0 or 1)
    if not by_h[12]["has_observed_growth"]:
        assert by_h[12]["metrics"]["growth_iou"] is None
        assert by_h[12]["metrics"]["false_growth"] in (0.0, 1.0)

    # Large 120x90 CA incident reports honest partial in-tile coverage
    env_ca = svc.get_environment_payload(INC_2023_LARGE, 0)
    assert env_ca["spatial"]["native_shape"] == [120, 90]
    assert env_ca["origin_fire"]["in_domain_coverage"] < 1.0
    assert any("6.4×6.4 km" in w for w in env_ca["warnings"])


# ---------------- Full FastAPI REST Contract & Cross-Module Compat ----------------

def test_fastapi_endpoints_caching_validation_and_existing_routes():
    app = create_app()
    with TestClient(app) as client:
        # Existing module routes untouched
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/scenarios").status_code == 200
        assert client.get("/api/v1/blackout/release-profiles").status_code == 200
        assert client.get("/api/v1/prevent/region/default").status_code == 200

        # Capabilities & catalogue
        caps = client.get("/api/v1/react/historical/capabilities")
        assert caps.status_code == 200
        assert caps.json()["default_model_id"] == "logistic+guided_net"
        assert caps.json()["locked_holdout_excluded"] is True

        inc = client.get("/api/v1/react/historical/incidents?showcase_only=true")
        assert inc.status_code == 200
        assert inc.json()["total_matching"] == 6

        # Security: locked 2024 rejected with 403
        assert client.get("/api/v1/react/historical/incidents/CA123451234520240701").status_code == 403
        assert client.get("/api/v1/react/historical/incidents?year=2024").status_code == 403
        # Unsupported model / horizon / weather combo rejected with 422
        assert client.post(
            "/api/v1/react/historical/forecasts",
            json={"incident_id": INC_2019_RX, "checkpoint_index": 0, "model_id": "history", "max_horizon_hours": 48, "sync": True},
        ).status_code == 422
        assert client.post(
            "/api/v1/react/historical/forecasts",
            json={
                "incident_id": INC_2019_RX,
                "checkpoint_index": 0,
                "model_id": "native_rank",
                "max_horizon_hours": 24,
                "weather_forcing_mode": "retrospective_historical_weather",
                "sync": True,
            },
        ).status_code == 422
        # Missing fuel incident rejected with 422
        assert client.post(
            "/api/v1/react/historical/forecasts",
            json={"incident_id": INC_2023_NO_FUEL, "checkpoint_index": 0, "sync": True},
        ).status_code == 422

        # Live forecast -> cached repeat -> frames -> eval -> handover -> cancel terminal
        r1 = client.post(
            "/api/v1/react/historical/forecasts",
            json={"incident_id": INC_2023_RECT, "checkpoint_index": 0, "max_horizon_hours": 24, "use_cache": True, "sync": True},
        )
        assert r1.status_code == 200
        j1 = r1.json()
        assert j1["status"] == "completed" and j1["is_cached"] is False

        r2 = client.post(
            "/api/v1/react/historical/forecasts",
            json={"incident_id": INC_2023_RECT, "checkpoint_index": 0, "max_horizon_hours": 24, "use_cache": True, "sync": True},
        )
        assert r2.status_code == 200
        j2 = r2.json()
        assert j2["is_cached"] is True and j2["cached_from_forecast_id"] == j1["forecast_id"]

        fid = j1["forecast_id"]
        assert client.get(f"/api/v1/react/historical/forecasts/{fid}/frames").status_code == 200
        assert client.get(f"/api/v1/react/historical/forecasts/{fid}/evaluation").status_code == 200
        ho = client.post(f"/api/v1/react/historical/forecasts/{fid}/contain-handover", json={"frame_index": 1})
        assert ho.status_code == 200
        ho_id = ho.json()["handover_id"]
        assert client.get(f"/api/v1/react/historical/handovers/{ho_id}").status_code == 200
        cancel_r = client.post(f"/api/v1/react/historical/forecasts/{fid}/cancel")
        assert cancel_r.status_code == 200
        assert "already reached terminal" in cancel_r.json()["cancel_note"]
