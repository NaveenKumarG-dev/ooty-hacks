"""Additive offline FastAPI router for THE BLACKOUT endpoints (preserves existing APIs)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..release_profiles import (
    assert_compatible_profile_combination,
    get_release_profiles_payload,
)
from .assimilation import assimilate_state
from .config import ALL_SCENARIOS, ARTIFACTS_DIR, CHECKPOINTS, GRID_H, GRID_W, RAW_DIR
from .containment_adapter import load_official_resources, plan_blackout_containment
from .containment_v2 import plan_blackout_containment_v2
from .forecasting import generate_paired_forecast
from .packet_store import CausalPacketStore
from .quality_control import clean_terrain, clean_thermal_packets, clean_weather_packets
from .sensor_fusion import SensorLikelihoodModel
from .terrain import build_terrain_grid
from .transition_model import TransitionModelArtifact

router = APIRouter(prefix="/api/v1/blackout", tags=["blackout"])


class BlackoutContainRequest(BaseModel):
    scenario_id: str
    cutoff_step: int
    policy: str = Field(default="predictive_uncertainty_aware")
    horizon_ticks: int | None = Field(default=None, ge=1, le=24)
    allow_multiperiod: bool | None = Field(default=None)


VALID_POLICIES = (
    "none",
    "rolling_milp_fixed6",
    "predictive_single_state",
    "predictive_uncertainty_aware",
    "nearest_feasible",
    "v2_candidate_gen_only",
    "v2_multiperiod_only",
    "v2_marginal_expected",
    "blackout_predictive_contain_v2",
)
V2_POLICIES = {
    "nearest_feasible",
    "v2_candidate_gen_only",
    "v2_multiperiod_only",
    "v2_marginal_expected",
    "blackout_predictive_contain_v2",
}


@lru_cache(maxsize=1)
def _load_runtime() -> dict[str, Any]:
    cfg_path = ARTIFACTS_DIR / "frozen_inference_config.json"
    if not cfg_path.exists():
        raise FileNotFoundError("BLACKOUT artifacts not generated yet; run scripts/blackout_evaluate_cal01.py first.")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    resources_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))
    return {"cfg": cfg, "terrain": terrain, "store": store, "tmodel": tmodel, "smodel": smodel, "resources_df": resources_df}


def _check_req(scenario_id: str, cutoff_step: int) -> None:
    if scenario_id not in ALL_SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Unknown BLACKOUT scenario: {scenario_id}")
    if cutoff_step not in CHECKPOINTS:
        raise HTTPException(status_code=422, detail=f"Invalid checkpoint {cutoff_step}; expected one of {CHECKPOINTS}")


@lru_cache(maxsize=32)
def _run_checkpoint(scenario_id: str, cutoff_step: int) -> tuple[Any, Any, dict[str, Any]]:
    rt = _load_runtime()
    cfg = rt["cfg"]
    pkts = rt["store"].get_available_packets(scenario_id, cutoff_step)
    assim = assimilate_state(
        pkts,
        rt["terrain"],
        rt["tmodel"],
        rt["smodel"],
        burn_duration=cfg["burn_duration"],
        rate_scale=cfg["rate_scale"],
        obs_weight=cfg["obs_weight"],
        max_step_llr=cfg["max_step_llr"],
        use_observations=cfg["use_observations"],
        use_reliability=cfg["use_reliability"],
        use_delayed=cfg["use_delayed"],
        use_robust_weather=cfg["use_robust_weather"],
        use_trend_forecast=cfg["use_trend_forecast"],
    )
    fc = generate_paired_forecast(
        assim,
        rt["terrain"],
        rt["tmodel"],
        n_ensemble=cfg["n_ensemble"],
        use_uncertainty=cfg["use_uncertainty"],
        rate_scale=cfg["rate_scale"],
        seed=cfg["seed"],
    )
    return assim, fc, rt


@router.get("/release-profiles")
def get_release_profiles() -> dict[str, Any]:
    """Expose separated mission-calibrated BLACKOUT vs generalized Phase 9.2 execution profiles."""
    return get_release_profiles_payload()


@router.get("/scenarios")
def list_scenarios() -> dict[str, Any]:
    return {
        "mission": "THE BLACKOUT",
        "grid": {"height": GRID_H, "width": GRID_W, "resolution_m": 100, "time_step_min": 10},
        "scenarios": [
            {"scenario_id": "CAL01", "split": "calibration", "checkpoints": list(CHECKPOINTS)},
            {"scenario_id": "BLIND01", "split": "blind", "checkpoints": list(CHECKPOINTS)},
            {"scenario_id": "BLIND02", "split": "blind", "checkpoints": list(CHECKPOINTS)},
        ],
        "disclaimer": "Synthetic research benchmark only; not operational firefighting guidance.",
    }


@router.get("/terrain")
def get_terrain() -> dict[str, Any]:
    """Expose static 64x64 BLACKOUT terrain metadata with explicit row_0=SOUTH orientation."""
    rt = _load_runtime()
    ter = rt["terrain"]
    return {
        "mission": "THE BLACKOUT",
        "grid": {"height": GRID_H, "width": GRID_W, "resolution_m": 100, "time_step_min": 10},
        "orientation": "row_0_south_col_0_west",
        "coordinate_note": "x_m = col * 100 (East, +u); y_m = row * 100 (North, +v). Flip vertically when drawing top-down.",
        "elevation_m": np.round(ter.elevation_m, 2).tolist(),
        "burnable": ter.burnable.astype(bool).tolist(),
        "land_cover": ter.land_cover.tolist(),
    }


@router.get("/resources")
def get_resources() -> dict[str, Any]:
    """Expose official fixed 6-unit BLACKOUT fleet (U1-U6) with zero replenishment."""
    rt = _load_runtime()
    units = [u.to_dict() for u in load_official_resources(rt["resources_df"])]
    return {
        "mission": "THE BLACKOUT",
        "resource_semantics": "fixed_official_U1_U6_no_replenishment",
        "replenishment_allowed": False,
        "extra_units_allowed": False,
        "units": units,
    }


@router.get("/checkpoints/{scenario_id}")
def get_checkpoints(scenario_id: str) -> dict[str, Any]:
    if scenario_id not in ALL_SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Unknown BLACKOUT scenario: {scenario_id}")
    return {
        "scenario_id": scenario_id,
        "checkpoints": [
            {"cutoff_step": c, "cutoff_minute": c * 10, "horizon_1_steps": 3, "horizon_2_steps": 6}
            for c in CHECKPOINTS
        ],
    }


def _build_wind_vectors(u_grid: np.ndarray, v_grid: np.ndarray, step: int = 16) -> list[dict[str, float | int]]:
    """Build sparse local-Cartesian wind vectors (+u East, +v North, row 0 = SOUTH)."""
    vectors: list[dict[str, float | int]] = []
    for r in range(step // 2, GRID_H, step):
        for c in range(step // 2, GRID_W, step):
            u = float(u_grid[r, c])
            v = float(v_grid[r, c])
            if not (np.isfinite(u) and np.isfinite(v)):
                continue
            spd = float(np.hypot(u, v))
            # Azimuth FROM true north & TOWARD true north
            to_deg = float((np.degrees(np.arctan2(u, v)) + 360.0) % 360.0)
            from_deg = float((to_deg + 180.0) % 360.0)
            vectors.append(
                {
                    "row": r,
                    "col": c,
                    "u_ms": round(u, 2),
                    "v_ms": round(v, 2),
                    "speed_ms": round(spd, 2),
                    "to_deg": round(to_deg, 1),
                    "from_deg": round(from_deg, 1),
                }
            )
    return vectors


@router.get("/state/{scenario_id}/{cutoff_step}")
def get_state(scenario_id: str, cutoff_step: int) -> dict[str, Any]:
    _check_req(scenario_id, cutoff_step)
    assim, fc, rt = _run_checkpoint(scenario_id, cutoff_step)
    burnable = rt["terrain"].burnable.astype(bool)
    obs_pos = assim.obs_count_map > 0
    w = assim.weather.history[cutoff_step]
    return {
        "scenario_id": scenario_id,
        "cutoff_step": cutoff_step,
        "layer_origin": "reconstructed_probabilistic_inference",
        "observed_vs_inferred_note": "Reconstructed probabilities are inferred under partial observability; NOT directly observed masks.",
        "burning_now": np.round(fc.burning_now, 4).tolist(),
        "affected_now": np.round(fc.affected_now, 4).tolist(),
        "uncertainty_affected_std": np.round(fc.uncertainty_affected_std, 4).tolist(),
        "entropy_affected": np.round(fc.entropy_affected, 4).tolist(),
        "observation_coverage_count": assim.obs_count_map.tolist(),
        "time_since_last_obs_steps": assim.time_since_obs.tolist(),
        "conflict_count": assim.conflict_map.tolist(),
        "burnable_total_cells": int(burnable.sum()),
        "burnable_observed_cells": int((burnable & obs_pos).sum()),
        "burnable_unobserved_cells": int((burnable & ~obs_pos).sum()),
        "wind_vectors": _build_wind_vectors(w.u_grid, w.v_grid, step=16),
        "wind_summary": {
            "u_ms": round(float(w.u_ms), 2),
            "v_ms": round(float(w.v_ms), 2),
            "speed_ms": round(float(w.speed_ms), 2),
            "wind_from_deg": round(float(w.wind_from_deg), 1),
            "sigma_uv_ms": round(float(w.sigma_uv_ms), 2),
            "n_valid_packets": int(w.n_valid_packets),
            "is_missing_fallback": bool(w.is_missing_fallback),
            "shift_detected": bool(w.shift_detected),
        },
        "diagnostics": assim.diagnostics,
        "execution_profile": "mission_calibrated_blackout",
        "model_id": "phase1_F_full_uncertainty",
    }


@router.get("/forecast/{scenario_id}/{cutoff_step}")
def get_forecast(scenario_id: str, cutoff_step: int) -> dict[str, Any]:
    _check_req(scenario_id, cutoff_step)
    _, fc, _ = _run_checkpoint(scenario_id, cutoff_step)
    return {
        "scenario_id": scenario_id,
        "cutoff_step": cutoff_step,
        "horizon_1_min": 30,
        "horizon_2_min": 60,
        "new_affected_3": np.round(fc.new_affected_3, 4).tolist(),
        "new_affected_6": np.round(fc.new_affected_6, 4).tolist(),
        "uncertainty_new6_std": np.round(fc.uncertainty_new6_std, 4).tolist(),
        "entropy_new6": np.round(fc.entropy_new6, 4).tolist(),
        "sampled_trajectories_count": fc.sampled_trajectories_count,
        "diagnostics": fc.diagnostics,
        "execution_profile": "mission_calibrated_blackout",
        "model_id": "phase1_F_full_uncertainty",
    }


@router.get("/diagnostics/{scenario_id}/{cutoff_step}")
def get_diagnostics(scenario_id: str, cutoff_step: int) -> dict[str, Any]:
    _check_req(scenario_id, cutoff_step)
    assim, fc, rt = _run_checkpoint(scenario_id, cutoff_step)
    return {
        "scenario_id": scenario_id,
        "cutoff_step": cutoff_step,
        "weather_diagnostics": assim.weather.diagnostics,
        "detected_wind_shifts": assim.weather.detected_shifts,
        "sensor_reliability": rt["smodel"].source_reliability,
        "sensor_diagnostics": rt["smodel"].source_diagnostics,
        "assimilation_diagnostics": assim.diagnostics,
        "forecast_diagnostics": fc.diagnostics,
    }


@router.post("/contain/plan")
def post_contain_plan(body: BlackoutContainRequest) -> dict[str, Any]:
    _check_req(body.scenario_id, body.cutoff_step)
    if body.policy not in VALID_POLICIES:
        raise HTTPException(status_code=422, detail=f"Unknown policy {body.policy!r}; expected one of {VALID_POLICIES}")
    assert_compatible_profile_combination("mission_calibrated_blackout", body.policy)
    assim, fc, rt = _run_checkpoint(body.scenario_id, body.cutoff_step)
    cfg = rt["cfg"]
    units = load_official_resources(rt["resources_df"])
    if body.policy in V2_POLICIES:
        v2_kwargs: dict[str, Any] = {
            "policy": body.policy,
            "burn_duration": cfg["burn_duration"],
            "rate_scale": cfg["rate_scale"],
            "seed": cfg["seed"],
        }
        if body.horizon_ticks is not None:
            v2_kwargs["horizon_ticks"] = int(body.horizon_ticks)
        if body.allow_multiperiod is not None:
            v2_kwargs["allow_multiperiod"] = bool(body.allow_multiperiod)
        tier = (
            "fast_containment"
            if body.policy == "v2_candidate_gen_only"
            else ("strategic_planning" if body.policy == "v2_marginal_expected" and bool(body.allow_multiperiod) else "experimental_v2")
        )
        plan = plan_blackout_containment_v2(
            fc,
            assim.state_probs,
            rt["terrain"],
            rt["tmodel"],
            assim.weather,
            units,
            **v2_kwargs,
        )
        return {
            "scenario_id": plan["scenario_id"],
            "cutoff_step": plan["cutoff_step"],
            "policy": plan["policy"],
            "execution_profile": "mission_calibrated_blackout",
            "model_id": "phase1_F_full_uncertainty",
            "planner_tier": tier,
            "resource_semantics": "fixed_official_U1_U6_no_replenishment",
            "selected_candidate": plan["selected_candidate"],
            "assignments": plan["assignments"],
            "schedule": plan["schedule"],
            "candidate_evaluations": plan["candidate_evaluations"],
            "rejection_diagnostics": plan["rejection_diagnostics"],
            "constraint_violations": plan["constraint_violations"],
            "planning_latency_ms": plan["planning_latency_ms"],
            "unit_states_after": plan["unit_states_after"],
            "note": "Opt-in v2 fixed official 6-unit counterfactual plan; does NOT alter blind prediction targets.",
        }
    w = assim.weather.history[body.cutoff_step]
    plan = plan_blackout_containment(
        fc,
        assim.state_probs,
        rt["terrain"],
        rt["tmodel"],
        w.u_grid,
        w.v_grid,
        units,
        policy=body.policy,
        burn_duration=cfg["burn_duration"],
        rate_scale=cfg["rate_scale"],
        seed=cfg["seed"],
    )
    return {
        "scenario_id": plan["scenario_id"],
        "cutoff_step": plan["cutoff_step"],
        "policy": plan["policy"],
        "execution_profile": "mission_calibrated_blackout",
        "model_id": "phase1_F_full_uncertainty",
        "planner_tier": "default_compat" if body.policy == "predictive_uncertainty_aware" else "legacy_phase1",
        "resource_semantics": "fixed_official_U1_U6_no_replenishment",
        "selected_candidate": plan["selected_candidate"],
        "assignments": plan["assignments"],
        "candidate_evaluations": plan["candidate_evaluations"],
        "constraint_violations": plan["constraint_violations"],
        "planning_latency_ms": plan["planning_latency_ms"],
        "unit_states_after": plan["unit_states_after"],
        "note": "Fixed official 6-unit simulated plan; does NOT alter blind prediction targets.",
    }
