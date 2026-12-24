"""Phase 10.8.1: Controlled Kelly Fire handover & simulation verification matrix.

Read-only verification against the exact production SatelliteReactService and
InteractiveContainService engines (zero modified weights, physics, or planners).
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from threading import Event
import time

import numpy as np

from fireline.contain_interactive.resources import validate_fleet_on_terrain
from fireline.contain_interactive.schemas import (
    AutoPlaceRequest,
    FleetConfig,
    PlannerSettingsConfig,
    StartContainRunRequest,
)
from fireline.contain_interactive.service import InteractiveContainService
from fireline.react_satellite.schemas import (
    SatelliteDetectRequest,
    SatelliteForecastRequest,
)
from fireline.react_satellite.service import SatelliteReactService


from fastapi.testclient import TestClient

from backend.app import create_app


def _sha_arr(arr: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()[:16]


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    out_dir = repo / "reports" / "phase_10_8_1_contain_verification"
    out_dir.mkdir(parents=True, exist_ok=True)

    app = create_app()
    with TestClient(app):
        _run_matrix(repo, out_dir, app.state.react_satellite, app.state.contain_interactive)


def _run_matrix(repo: Path, out_dir: Path, sat, ct) -> None:
    owner = "local"

    # 1. Run genuine Kelly Fire detection + 48h hybrid forecast (and physics-only comparators)
    det_req = SatelliteDetectRequest(
        bbox=[-123.884, 41.829, -123.807, 41.887],
        requested_date="2023-08-15",
        scene_id="S2B_10TDM_20230815_0_L2A",
        offline_only=True,
        sync=True,
    )
    det_job = sat.submit_detection(det_req, owner)
    det_id = det_job["detection_id"]
    det_res = sat.get_detection_result(det_id, owner)
    reg_id = det_res["regions"][0]["region_id"] if det_res.get("regions") else 1
    sat.preview_compatibility(det_id, owner, region_id=reg_id)

    fc_hybrid = sat.submit_forecast(
        SatelliteForecastRequest(
            detection_id=det_id,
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
    fid_h = fc_hybrid["forecast_id"]
    fc_h_res = sat.get_forecast_result(fid_h, owner)

    # Matching physics-only REACT rollouts for direct comparison with uncontrolled CONTAIN
    physics_cmp = {}
    for m_id in ("anisotropic_ca", "rothermel_travel_time", "isotropic_ca"):
        f_p = sat.submit_forecast(
            SatelliteForecastRequest(
                detection_id=det_id,
                region_id=reg_id,
                model_id=m_id,
                horizon_hours=24,
                weather_forcing_mode="issue_persistence",
                acknowledge_active_fire_proxy=True,
                acknowledge_provisional_fuels=True,
                offline_only=True,
                sync=True,
            ),
            owner,
        )
        r_p = sat.get_forecast_result(f_p["forecast_id"], owner)
        physics_cmp[m_id] = [
            {
                "horizon_hours": fr["horizon_hours"],
                "cells": fr["cumulative_burned_cells_100m"],
                "area_km2": fr["cumulative_burned_area_km2"],
            }
            for fr in r_p["frames"]
        ]

    # 2. Create explicit handovers for frame 0 (T0), frame 1 (+12h), frame 2 (+24h)
    ho_t0 = sat.create_contain_handover(fid_h, owner, frame_index=0)
    ho_12 = sat.create_contain_handover(fid_h, owner, frame_index=1)
    ho_24 = sat.create_contain_handover(fid_h, owner, frame_index=2)

    ctx_t0 = sat.get_handover_context(ho_t0["handover_id"], owner)
    ctx_12 = sat.get_handover_context(ho_12["handover_id"], owner)
    ctx_24 = sat.get_handover_context(ho_24["handover_id"], owner)

    consistency = {
        "crs_equal": ctx_t0.public_metadata["computation_domain"]["crs"] == ctx_12.public_metadata["computation_domain"]["crs"],
        "transform_equal": ctx_t0.public_metadata["computation_domain"]["transform"] == ctx_12.public_metadata["computation_domain"]["transform"],
        "bounds_equal": ctx_t0.public_metadata["computation_domain"]["bounds_wgs84"] == ctx_12.public_metadata["computation_domain"]["bounds_wgs84"],
        "valid_mask_sha_t0": _sha_arr(ctx_t0.valid_mask_100m),
        "valid_mask_sha_12h": _sha_arr(ctx_12.valid_mask_100m),
        "fuel_sha_t0": _sha_arr(ctx_t0.fuel_code_40),
        "fuel_sha_12h": _sha_arr(ctx_12.fuel_code_40),
        "elev_sha_t0": _sha_arr(ctx_t0.elevation_m),
        "elev_sha_12h": _sha_arr(ctx_12.elevation_m),
        "init_mask_sha_t0": _sha_arr(ctx_t0.state_mask_100m),
        "init_mask_sha_12h": _sha_arr(ctx_12.state_mask_100m),
        "init_mask_sha_24h": _sha_arr(ctx_24.state_mask_100m),
        "init_cells_t0": int(ctx_t0.state_mask_100m.sum()),
        "init_cells_12h": int(ctx_12.state_mask_100m.sum()),
        "init_cells_24h": int(ctx_24.state_mask_100m.sum()),
        "ho_t0_origin_utc": ho_t0["forecast_origin_utc"],
        "ho_t0_selected_ts": ho_t0["selected_frame_timestamp_utc"],
        "ho_12_origin_utc": ho_12["forecast_origin_utc"],
        "ho_12_selected_ts": ho_12["selected_frame_timestamp_utc"],
        "ho_24_selected_ts": ho_24["selected_frame_timestamp_utc"],
    }
    print("HANDOVER_CONSISTENCY:", json.dumps(consistency, indent=2), flush=True)

    # 3. Import handovers into CONTAIN and run controlled verification matrix
    sc_t0 = ct.import_handover(ho_t0["handover_id"], owner)
    sc_12 = ct.import_handover(ho_12["handover_id"], owner)
    print(
        f"IMPORTED sc_t0 origin_ts={sc_t0.get('origin_timestamp_utc')} "
        f"sem={sc_t0.get('state_semantics')}",
        flush=True,
    )
    print(
        f"IMPORTED sc_12 origin_ts={sc_12.get('origin_timestamp_utc')} "
        f"sem={sc_12.get('state_semantics')}",
        flush=True,
    )

    rows = []
    for ck_label, sc_pub in (("T0_observed", sc_t0), ("12h_simulated", sc_12)):
        sref = sc_pub["scenario_ref"]
        sc_obj = ct._scenarios[sref]
        for eng in ("aniso", "grouped"):
            for horizon_h in (12, 24):
                horizon_ticks = horizon_h * 6
                for preset in ("no_intervention", "limited", "standard", "expanded"):
                    if preset == "no_intervention":
                        strategy = "none"
                        fleet_dict = {
                            "preset": "no_intervention",
                            "units": [],
                            "depot": {"control_line": 0, "water": 0, "retardant": 0},
                        }
                    else:
                        strategy = "rolling"
                        ap = ct.auto_place(sref, AutoPlaceRequest(preset=preset), owner)
                        fleet_dict = ap["fleet"]

                    fleet_cfg = FleetConfig(**fleet_dict)
                    req = StartContainRunRequest(
                        scenario_ref=sref,
                        engine=eng,
                        strategy=strategy,
                        fleet=fleet_cfg,
                        planner=PlannerSettingsConfig(horizon_ticks=horizon_ticks),
                        seed=2026,
                    )
                    val = validate_fleet_on_terrain(
                        fleet_cfg, sc_obj.terrain, sc_obj.initial_fire_mask, geo=sc_obj.geo
                    )
                    run_id = f"mtx-{ck_label}-{eng}-{horizon_h}h-{preset}"
                    ct._runs[run_id] = {
                        "run_id": run_id,
                        "owner": owner,
                        "status": "running",
                        "stage": "configuring_scenario",
                        "stage_label": "Starting",
                        "current_step": 0,
                        "total_steps": horizon_ticks,
                        "timings_ms": {},
                    }
                    if hasattr(ct, "_run_owners"):
                        ct._run_owners[run_id] = owner
                    t0 = time.perf_counter()
                    ct._execute_run(run_id, sc_obj, req, val, Event())
                    wall_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                    res = ct.get_run_result(run_id, owner)
                    cs = res["comparison_summary"]
                    cons = res["conservation"]
                    feas = res.get("initial_feasibility") or {}
                    units_sum = res.get("unit_summaries") or []
                    exhausted = sum(
                        1
                        for u in units_sum
                        if str(u.get("final_state", "")).lower() in ("exhausted", "out_of_service")
                    )

                    row = {
                        "checkpoint": ck_label,
                        "handover_id": sc_pub["handover_id"],
                        "engine": eng,
                        "horizon_h": horizon_h,
                        "preset": preset,
                        "strategy": strategy,
                        "init_cells": int(sc_obj.initial_fire_mask.sum()),
                        "init_km2": cs.get("initial_affected_area_km2"),
                        "unc_final_km2": cs.get("uncontrolled_area_km2"),
                        "ctrl_final_km2": cs.get("controlled_area_km2"),
                        "avoided_km2": cs.get("net_avoided_area_km2"),
                        "avoided_ha": round(float(cs.get("net_avoided_area_km2") or 0.0) * 100.0, 2),
                        "new_growth_red_pct": cs.get("new_growth_reduction_pct"),
                        "total_area_red_pct": cs.get("total_area_reduction_pct"),
                        "travel_km": cs.get("total_travel_km"),
                        "interventions_exec": cs.get("successful_intervention_count"),
                        "interventions_total": cs.get("intervention_count"),
                        "fire_contact_violations": cs.get("constraint_violations"),
                        "conservation_ok": cons.get("ok"),
                        "units_exhausted_or_oos": exhausted,
                        "unc_boundary_crossed": cs.get("uncontrolled_boundary_crossed"),
                        "ctrl_boundary_crossed": cs.get("controlled_boundary_crossed"),
                        "strict_contained": cs.get("controlled_contained"),
                        "feasibility_status": feas.get("status", "N/A"),
                        "capacity_ratio": feas.get("capacity_ratio", "N/A"),
                        "runtime_ms": wall_ms,
                    }
                    rows.append(row)
                    print(
                        f"  {ck_label:13s} | {eng:7s} | {horizon_h:2d}h | {preset:15s} | "
                        f"{row['init_km2']:.2f} -> unc={row['unc_final_km2']:.2f} ctrl={row['ctrl_final_km2']:.2f} "
                        f"av={row['avoided_km2']:+.2f} ({row['new_growth_red_pct']}%) "
                        f"int={row['interventions_exec']}/{row['interventions_total']} "
                        f"viol={row['fire_contact_violations']} tr={row['travel_km']}km "
                        f"exh={exhausted} bnd={row['unc_boundary_crossed']}/{row['ctrl_boundary_crossed']} "
                        f"feas={row['feasibility_status']} ({row['capacity_ratio']}) {wall_ms:.0f}ms",
                        flush=True,
                    )

    # Write CSV
    csv_path = out_dir / "CONTAIN_VERIFICATION_MATRIX.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    json_out = {
        "detection_id": det_id,
        "forecast_hybrid_id": fid_h,
        "react_hybrid_frames": [
            {
                "frame_index": fr["frame_index"],
                "horizon_hours": fr["horizon_hours"],
                "target_time_utc": fr["target_time_utc"],
                "cells": fr["cumulative_burned_cells_100m"],
                "area_km2": fr["cumulative_burned_area_km2"],
                "semantics": fr["state_semantics"],
            }
            for fr in fc_h_res["frames"]
        ],
        "react_physics_comparators": physics_cmp,
        "handover_consistency": consistency,
        "matrix_rows": rows,
    }
    (out_dir / "verification_matrix_raw.json").write_text(json.dumps(json_out, indent=2), encoding="utf-8")
    print(f"MATRIX_COMPLETE rows={len(rows)} saved={csv_path}", flush=True)


if __name__ == "__main__":
    main()
