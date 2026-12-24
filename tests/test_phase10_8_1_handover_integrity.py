"""Phase 10.8.1 integrity tests for REACT -> CONTAIN handover semantics and timestamp propagation."""

from __future__ import annotations

import hashlib
from threading import Event
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.app import create_app
from fireline.contain_interactive.resources import validate_fleet_on_terrain
from fireline.contain_interactive.schemas import AutoPlaceRequest, FleetConfig, PlannerSettingsConfig, StartContainRunRequest
from fireline.react_satellite.schemas import SatelliteDetectRequest, SatelliteForecastRequest


def _sha(arr: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def test_kelly_handover_timestamps_masks_and_fresh_execution():
    app = create_app()
    with TestClient(app):
        sat = app.state.react_satellite
        ct = app.state.contain_interactive
        owner = "local"

        det_job = sat.submit_detection(
            SatelliteDetectRequest(
                bbox=[-123.884, 41.829, -123.807, 41.887],
                requested_date="2023-08-15",
                scene_id="S2B_10TDM_20230815_0_L2A",
                offline_only=True,
                sync=True,
            ),
            owner,
        )
        det_res = sat.get_detection_result(det_job["detection_id"], owner)
        reg_id = det_res["regions"][0]["region_id"] if det_res.get("regions") else 1
        sat.preview_compatibility(det_job["detection_id"], owner, region_id=reg_id)

        fc_job = sat.submit_forecast(
            SatelliteForecastRequest(
                detection_id=det_job["detection_id"],
                region_id=reg_id,
                model_id="logistic+guided_net",
                horizon_hours=48,
                weather_forcing_mode="issue_persistence",
                acknowledge_active_fire_proxy=True,
                acknowledge_provisional_fuels=True,
                offline_only=True,
                sync=True,
            ),
            owner,
        )
        fid = fc_job["forecast_id"]

        # Create explicit handovers for T0 (frame 0) and +12h (frame 1)
        ho0 = sat.create_contain_handover(fid, owner, frame_index=0)
        ho1 = sat.create_contain_handover(fid, owner, frame_index=1)
        assert ho0["handover_id"] != ho1["handover_id"]
        assert ho0["future_ground_truth_included"] is False
        assert ho1["future_ground_truth_included"] is False

        c0 = sat.get_handover_context(ho0["handover_id"], owner)
        c1 = sat.get_handover_context(ho1["handover_id"], owner)

        # CRS, transform, bounds, valid mask, terrain, and fuel must match identically
        assert c0.public_metadata["computation_domain"]["crs"] == c1.public_metadata["computation_domain"]["crs"]
        assert c0.public_metadata["computation_domain"]["transform"] == c1.public_metadata["computation_domain"]["transform"]
        assert c0.public_metadata["computation_domain"]["bounds_wgs84"] == c1.public_metadata["computation_domain"]["bounds_wgs84"]
        assert _sha(c0.valid_mask_100m) == _sha(c1.valid_mask_100m)
        assert _sha(c0.fuel_code_40) == _sha(c1.fuel_code_40)
        assert _sha(c0.elevation_m) == _sha(c1.elevation_m)

        # Masks MUST differ strictly (7 cells vs 224 cells)
        assert int(c0.state_mask_100m.sum()) == 7
        assert int(c1.state_mask_100m.sum()) == 224
        assert _sha(c0.state_mask_100m) != _sha(c1.state_mask_100m)

        # Import both into CONTAIN and verify effective start vs observation timestamps
        sc0 = ct.import_handover(ho0["handover_id"], owner)
        sc1 = ct.import_handover(ho1["handover_id"], owner)
        assert sc0["observation_timestamp_utc"] == "2023-08-15T19:13:02.783000Z"
        assert sc0["effective_start_timestamp_utc"] == "2023-08-15T19:13:02.783000Z"
        assert sc0["origin_timestamp_utc"] == "2023-08-15T19:13:02.783000Z"
        assert sc0["initial_state"]["affected_cells_100m"] == 7
        assert sc0["state_semantics"] == "active_fire_lower_bound_proxy"

        assert sc1["observation_timestamp_utc"] == "2023-08-15T19:13:02.783000Z"
        assert sc1["effective_start_timestamp_utc"] == "2023-08-16T07:13:02.783000Z"
        assert sc1["origin_timestamp_utc"] == "2023-08-16T07:13:02.783000Z"
        assert sc1["initial_state"]["affected_cells_100m"] == 224
        assert sc1["state_semantics"] == "simulated_predicted_state"

        # Verify genuine fresh execution reproduces T0 early-intervention baseline
        sref = sc0["scenario_ref"]
        sc_obj = ct._scenarios[sref]
        ap = ct.auto_place(sref, AutoPlaceRequest(preset="standard"), owner)
        fleet_cfg = FleetConfig(**ap["fleet"])
        val = validate_fleet_on_terrain(fleet_cfg, sc_obj.terrain, sc_obj.initial_fire_mask, geo=sc_obj.geo)
        req = StartContainRunRequest(
            scenario_ref=sref,
            engine="aniso",
            strategy="rolling",
            fleet=fleet_cfg,
            planner=PlannerSettingsConfig(horizon_ticks=72),
            seed=2026,
        )
        run_id = "cr-test-p1081-t0"
        ct._runs[run_id] = {
            "run_id": run_id,
            "owner": owner,
            "status": "running",
            "stage": "configuring_scenario",
            "stage_label": "Starting",
            "current_step": 0,
            "total_steps": 72,
            "timings_ms": {},
        }
        ct._run_owners[run_id] = owner
        ct._execute_run(run_id, sc_obj, req, val, Event())
        res = ct.get_run_result(run_id, owner)
        cs = res["comparison_summary"]
        assert cs["initial_affected_area_km2"] == 0.07
        assert cs["uncontrolled_area_km2"] == 0.30
        assert cs["controlled_area_km2"] == 0.17
        assert cs["net_avoided_area_km2"] == 0.13
        assert cs["new_growth_reduction_pct"] == 56.52
        assert cs["intervention_count"] == 18
        assert cs["constraint_violations"] == 0
        assert cs["controlled_contained"] is False
        # Step 72 timestamp from T0 = 2023-08-16T07:13:02.783000Z
        assert res["frames_metrics"][-1]["timestamp_utc"] == "2023-08-16T07:13:02.783000Z"
