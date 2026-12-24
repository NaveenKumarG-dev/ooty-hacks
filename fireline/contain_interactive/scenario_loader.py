"""Scenario loaders for Phase 10.4 interactive CONTAIN.

Supports four strictly provenance-tagged sources without duplicating catalogues:
1. Historical REACT handover (`ho-*`) via public `HistoricalReactService.get_handover_context`.
2. Satellite REACT handover (`sho-*`) via public `SatelliteReactService.get_handover_context`.
3. Eligible historical incident via existing `fireline.react_historical.loader.load_causal_checkpoint`.
4. Existing synthetic CONTAIN fixture via `fireline.contain.scenarios.build` (clearly labelled synthetic).

Zero future historical ground-truth labels ever enter CONTAIN optimization inputs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from affine import Affine
from pyproj import Transformer

from fireline.contain.navigation import Terrain
from fireline.contain.scenarios import SYNTH, build as build_synth_case
from fireline.react.environment import SimulationScenario, WeatherState
from fireline.react_historical.geospatial import build_wind_vectors_geojson
from fireline.react_historical.loader import load_causal_checkpoint

from .geospatial import GridGeoContext, build_grid_geo_context, build_static_env_pngs

# Representative synthetic display anchor (only for non-georeferenced synthetic fixtures!)
_SYNTH_ANCHOR_LON, _SYNTH_ANCHOR_LAT = -120.5, 39.2


@dataclass
class InteractiveScenario:
    """Validated self-contained 64x64 @ 100 m CONTAIN scenario."""

    scenario_ref: str
    source_type: str  # "react_historical_handover" | "react_satellite_handover" | "historical_incident" | "synthetic_fixture"
    display_name: str
    incident_id: str
    handover_id: str | None
    forecast_id: str | None
    origin_timestamp_utc: str | None  # Effective simulation start time (t0 for T0, +12h/+24h timestamp for forecast frame)
    selected_horizon_hours: int | None
    state_semantics: str
    state_semantics_label: str
    initial_fire_mask: np.ndarray  # (64, 64) bool
    simulation_scenario: SimulationScenario
    terrain: Terrain
    weather_issue: WeatherState
    weather_issue_raw_wd: np.ndarray
    geo: GridGeoContext
    wind_vectors_geojson: dict[str, Any]
    static_pngs: dict[str, bytes]
    environmental_summary: dict[str, Any]
    provenance: dict[str, Any]
    warnings: list[str] = field(default_factory=list)
    default_physics_params: dict[str, Any] = field(default_factory=dict)
    is_synthetic: bool = False
    causal_weather_available: bool = True
    satellite_meta: dict[str, Any] | None = None
    fuel_validated: bool = True
    observation_timestamp_utc: str | None = None  # Underlying observation/issue timestamp before forecast lead offset

    def public_summary(self) -> dict[str, Any]:
        init_cells = int(self.initial_fire_mask.sum())
        valid_cells = int(self.terrain.valid.sum())
        return {
            "scenario_ref": self.scenario_ref,
            "source_type": self.source_type,
            "display_name": self.display_name,
            "incident_id": self.incident_id,
            "handover_id": self.handover_id,
            "forecast_id": self.forecast_id,
            "origin_timestamp_utc": self.origin_timestamp_utc,
            "observation_timestamp_utc": self.observation_timestamp_utc or self.origin_timestamp_utc,
            "effective_start_timestamp_utc": self.origin_timestamp_utc,
            "selected_horizon_hours": self.selected_horizon_hours,
            "state_semantics": self.state_semantics,
            "state_semantics_label": self.state_semantics_label,
            "is_synthetic": self.is_synthetic,
            "causal_weather_available": self.causal_weather_available,
            "fuel_validated": self.fuel_validated,
            "future_ground_truth_included": False,
            "grid": {
                "height": 64,
                "width": 64,
                "resolution_m": 100.0,
                "time_step_min": 10.0,
                "crs": self.geo.crs,
                "transform": list(self.geo.transform_tuple),
                "bounds_wgs84": self.geo.bounds_wgs84,
                "bounds_bbox_wgs84": self.geo.bounds_bbox_wgs84,
                "window_geojson": self.geo.window_geojson,
                "is_synthetic_local_anchor": self.geo.is_synthetic_local,
            },
            "initial_state": {
                "affected_cells_100m": init_cells,
                "affected_area_km2": round(init_cells * 0.01, 4),
                "valid_cell_count": valid_cells,
                "valid_fraction": round(valid_cells / 4096.0, 4),
                "burn_duration_min": float(self.simulation_scenario.burn_duration_min),
                "state_semantics": self.state_semantics,
            },
            "environmental_summary": self.environmental_summary,
            "wind_vectors_geojson": self.wind_vectors_geojson,
            "available_overlays": sorted(self.static_pngs.keys()),
            "satellite_meta": self.satellite_meta,
            "provenance": self.provenance,
            "warnings": list(dict.fromkeys(self.warnings)),
        }


def _load_physics_params(repo_root: Path) -> dict[str, Any]:
    path = repo_root / "reports/phase_3/training.json"
    return json.loads(path.read_text(encoding="utf-8"))["config"]["physics"]


def _weather_summary(wx: WeatherState, raw_wd: np.ndarray, valid: np.ndarray) -> dict[str, Any]:
    sel = valid & np.isfinite(wx.wind_speed_ms)
    ws = wx.wind_speed_ms[sel]
    wd = raw_wd[valid & np.isfinite(raw_wd)]
    mean_wd: float | None = None
    if wd.size:
        rad = np.deg2rad(wd)
        mean_wd = round(float(np.rad2deg(np.arctan2(np.mean(np.sin(rad)), np.mean(np.cos(rad)))) % 360.0), 1)
    m1 = wx.dead_fm_1h_pct[valid & np.isfinite(wx.dead_fm_1h_pct)]
    temp = wx.temperature_c[valid & np.isfinite(wx.temperature_c)] if wx.temperature_c is not None else np.array([])
    return {
        "wind_speed_ms_mean": round(float(ws.mean()), 2) if ws.size else None,
        "wind_speed_kmh_mean": round(float(ws.mean()) * 3.6, 2) if ws.size else None,
        "wind_dir_from_deg_mean": mean_wd,
        "dead_fm_1h_pct_mean": round(float(m1.mean()), 1) if m1.size else None,
        "temperature_c_mean": round(float(temp.mean()), 1) if temp.size else None,
    }


def _env_summary(
    elevation_m: np.ndarray,
    slope_deg: np.ndarray,
    fuel_code_40: np.ndarray,
    valid: np.ndarray,
    wx: WeatherState,
    raw_wd: np.ndarray,
) -> dict[str, Any]:
    elev_f = elevation_m[valid & np.isfinite(elevation_m)]
    slp_f = slope_deg[valid & np.isfinite(slope_deg)]
    fuel_f = fuel_code_40[valid]
    water_pct = round(100.0 * float((fuel_f == 98).sum()) / max(1, fuel_f.size), 2)
    nonburn_pct = round(100.0 * float(np.isin(fuel_f, [91, 92, 93, 98, 99]).sum()) / max(1, fuel_f.size), 2)
    return {
        "elevation_m_min": round(float(elev_f.min()), 1) if elev_f.size else None,
        "elevation_m_max": round(float(elev_f.max()), 1) if elev_f.size else None,
        "slope_deg_mean": round(float(slp_f.mean()), 1) if slp_f.size else None,
        "slope_deg_max": round(float(slp_f.max()), 1) if slp_f.size else None,
        "water_cell_pct": water_pct,
        "non_burnable_fuel_pct": nonburn_pct,
        "weather_at_origin": _weather_summary(wx, raw_wd, valid),
    }


def _build_terrain(
    slope_deg: np.ndarray,
    elevation_m: np.ndarray,
    fuel_code_40: np.ndarray,
    valid_mask: np.ndarray,
    *,
    roads: np.ndarray | None = None,
    blocked: np.ndarray | None = None,
    assets: np.ndarray | None = None,
) -> Terrain:
    valid = valid_mask.astype(bool) & np.isfinite(slope_deg) & np.isfinite(elevation_m)
    water = (fuel_code_40 == 98) & valid
    roads_m = np.zeros((64, 64), dtype=bool) if roads is None else roads.astype(bool)
    blocked_m = np.zeros((64, 64), dtype=bool) if blocked is None else blocked.astype(bool)
    assets_m = np.zeros((64, 64), dtype=np.float32) if assets is None else assets.astype(np.float32)
    return Terrain(
        slope=np.where(np.isfinite(slope_deg), slope_deg, 90.0).astype(np.float32),
        valid=valid,
        roads=roads_m,
        water=water,
        blocked=blocked_m,
        assets=assets_m,
    )


def _semantics_label(sem: str, horizon_h: int | None) -> str:
    if sem == "active_fire_lower_bound_proxy":
        return "Satellite-detected active-fire proxy (20 m→100 m lower bound)"
    if sem == "observed_initial_state":
        return "Observed cumulative affected-area mask at t0 (PyroStack farea)"
    if sem == "simulated_predicted_state":
        h = f"+{horizon_h}h" if horizon_h is not None else "future"
        return f"Simulated REACT forecast state ({h}, NOT observed)"
    if sem == "synthetic_fixture":
        return "Synthetic research ignition fixture"
    return sem


def _init_state_warning(sem: str, init_cells: int) -> list[str]:
    w = []
    if init_cells == 0:
        w.append("Initial fire mask contains zero active cells — containment optimization cannot run.")
    if sem == "observed_initial_state":
        w.append(
            "Initial state comes from cumulative historical affected area (farea). "
            "WildfireSimEnv initializes all cells in initial_fire_mask with arrival_time=0 (burning for burn_duration_min=120 min) "
            "because true pixel-level active-flame masks are unavailable; treat interior persistence as a modeling limitation."
        )
    elif sem == "active_fire_lower_bound_proxy":
        w.append(
            "Initial state is a 20 m→100 m satellite active_fire_lower_bound_proxy, NOT a complete cumulative burned-area perimeter. "
            "Smoke/cloud-obscured fire pixels may be absent; interior vs advancing edge separation is not reconstructed."
        )
    elif sem == "simulated_predicted_state":
        w.append(
            "Simulation starts from a SIMULATED future REACT forecast frame, NOT an observed wildfire perimeter. "
            "Forecast uncertainty compounds into containment simulation outputs."
        )
    return w


def load_from_historical_handover(
    hist_service: Any,
    handover_id: str,
    owner: str,
    repo_root: Path,
) -> InteractiveScenario:
    ctx = hist_service.get_handover_context(handover_id, owner)
    meta = ctx.public_metadata
    mask = ctx.state_mask_100m.astype(bool)
    valid = ctx.valid_mask_100m.astype(bool) & np.isfinite(ctx.elevation_m) & np.isfinite(ctx.slope_deg)
    terrain = _build_terrain(ctx.slope_deg, ctx.elevation_m, ctx.fuel_code_40, valid)
    sim_sc = SimulationScenario(
        elevation_m=ctx.elevation_m.astype(np.float32),
        slope_deg=ctx.slope_deg.astype(np.float32),
        aspect_deg=ctx.aspect_deg.astype(np.float32),
        fuel_code_40=ctx.fuel_code_40.astype(np.int32),
        initial_fire_mask=mask,
        operational_valid_mask=valid,
        canopy_cover_pct=ctx.canopy_cover_pct.astype(np.float32) if ctx.canopy_cover_pct is not None else None,
    )
    geo = build_grid_geo_context("EPSG:5070", ctx.model_transform)
    wind_gj = build_wind_vectors_geojson(
        ctx.weather_issue.wind_speed_ms, ctx.weather_issue_raw_wd, ctx.model_transform, src_crs="EPSG:5070", step=16
    )
    static_pngs = build_static_env_pngs(
        geo, mask, valid, ctx.elevation_m, ctx.slope_deg, ctx.fuel_code_40,
        ctx.canopy_cover_pct, terrain.water, terrain.blocked,
    )
    sem = str(meta.get("state_semantics", "observed_initial_state"))
    h = meta.get("selected_horizon_hours")
    warnings = list(meta.get("warnings", [])) + _init_state_warning(sem, int(mask.sum()))
    warnings.append(
        "CONTAIN runs matched uncontrolled and controlled branches on the selected physics engine (aniso/grouped) "
        "using constant issue-time weather persistence; learned REACT hybrid models cannot simulate suppression."
    )
    return InteractiveScenario(
        scenario_ref="cs-" + uuid4().hex[:16],
        source_type="react_historical_handover",
        display_name=str(meta.get("display_name", meta.get("incident_id", "Historical Incident"))),
        incident_id=str(meta.get("incident_id", "")),
        handover_id=handover_id,
        forecast_id=str(meta.get("forecast_id", "")),
        origin_timestamp_utc=meta.get("selected_frame_timestamp_utc") or meta.get("forecast_origin_utc"),
        observation_timestamp_utc=meta.get("forecast_origin_utc"),
        selected_horizon_hours=int(h) if h is not None else 0,
        state_semantics=sem,
        state_semantics_label=_semantics_label(sem, h),
        initial_fire_mask=mask,
        simulation_scenario=sim_sc,
        terrain=terrain,
        weather_issue=ctx.weather_issue,
        weather_issue_raw_wd=ctx.weather_issue_raw_wd,
        geo=geo,
        wind_vectors_geojson=wind_gj,
        static_pngs=static_pngs,
        environmental_summary=_env_summary(
            ctx.elevation_m, ctx.slope_deg, ctx.fuel_code_40, valid, ctx.weather_issue, ctx.weather_issue_raw_wd
        ),
        provenance={
            "source_handover_contract": meta.get("contract_version"),
            "forecast_model_id": meta.get("model_id"),
            "weather_causality": meta.get("weather_causality"),
            "dataset_source": meta.get("dataset_source", "PyroStack"),
            "terrain_source": "PyroStack 100 m resampled (EPSG:5070)",
            "fuel_source": "PyroStack CONUS FBFM40",
            "roads_note": "No real road vector layer loaded; ground units traverse terrain with slope-based cost.",
        },
        warnings=warnings,
        default_physics_params=_load_physics_params(repo_root),
        is_synthetic=False,
        causal_weather_available=bool(meta.get("causal_weather_available", True)),
        fuel_validated=True,
    )


def load_from_satellite_handover(
    sat_service: Any,
    handover_id: str,
    owner: str,
    repo_root: Path,
) -> InteractiveScenario:
    ctx = sat_service.get_handover_context(handover_id, owner)
    meta = ctx.public_metadata
    win = meta["computation_domain"]
    src_crs = str(win["crs"])
    tr_tuple = tuple(float(v) for v in win["transform"])
    mask = ctx.state_mask_100m.astype(bool)
    valid = ctx.valid_mask_100m.astype(bool) & np.isfinite(ctx.elevation_m) & np.isfinite(ctx.slope_deg)
    terrain = _build_terrain(ctx.slope_deg, ctx.elevation_m, ctx.fuel_code_40, valid)
    raw_wd = np.asarray(
        ctx.environment_dict["weather_issue"]["wind_dir_from_deg"], dtype=np.float32
    )
    sim_sc = SimulationScenario(
        elevation_m=ctx.elevation_m.astype(np.float32),
        slope_deg=ctx.slope_deg.astype(np.float32),
        aspect_deg=ctx.aspect_deg.astype(np.float32),
        fuel_code_40=ctx.fuel_code_40.astype(np.int32),
        initial_fire_mask=mask,
        operational_valid_mask=valid,
        canopy_cover_pct=ctx.canopy_cover_pct.astype(np.float32) if ctx.canopy_cover_pct is not None else None,
    )
    geo = build_grid_geo_context(src_crs, tr_tuple)
    wind_gj = build_wind_vectors_geojson(
        ctx.weather_issue.wind_speed_ms, raw_wd, tr_tuple, src_crs=src_crs, step=16
    )
    static_pngs = build_static_env_pngs(
        geo, mask, valid, ctx.elevation_m, ctx.slope_deg, ctx.fuel_code_40,
        ctx.canopy_cover_pct, terrain.water, terrain.blocked,
    )
    raw_sem = str(meta.get("state_semantics", "active_fire_lower_bound_proxy"))
    h = meta.get("selected_horizon_hours")
    sem = "active_fire_lower_bound_proxy" if (h in (None, 0) or raw_sem == "observed_active_fire_proxy") else "simulated_predicted_state"
    warnings = list(meta.get("warnings", [])) + _init_state_warning(sem, int(mask.sum()))
    warnings.append(
        "CONTAIN runs matched uncontrolled and controlled branches on the selected physics engine (aniso/grouped) "
        "using constant issue-time weather persistence; learned REACT hybrid models cannot simulate suppression."
    )
    return InteractiveScenario(
        scenario_ref="cs-" + uuid4().hex[:16],
        source_type="react_satellite_handover",
        display_name=str(meta.get("display_name", "Satellite Wildfire Replay")),
        incident_id=str(meta.get("scenario_id", handover_id)),
        handover_id=handover_id,
        forecast_id=str(meta.get("forecast_id", "")),
        origin_timestamp_utc=meta.get("selected_frame_timestamp_utc") or meta.get("forecast_origin_utc"),
        observation_timestamp_utc=meta.get("forecast_origin_utc"),
        selected_horizon_hours=int(h) if h is not None else 0,
        state_semantics=sem,
        state_semantics_label=_semantics_label(sem, h),
        initial_fire_mask=mask,
        simulation_scenario=sim_sc,
        terrain=terrain,
        weather_issue=ctx.weather_issue,
        weather_issue_raw_wd=raw_wd,
        geo=geo,
        wind_vectors_geojson=wind_gj,
        static_pngs=static_pngs,
        environmental_summary=_env_summary(
            ctx.elevation_m, ctx.slope_deg, ctx.fuel_code_40, valid, ctx.weather_issue, raw_wd
        ),
        provenance={
            "source_handover_contract": meta.get("contract_version"),
            "satellite_product_id": meta.get("satellite_product_id"),
            "satellite_acquisition_utc": meta.get("satellite_acquisition_utc"),
            "detection_model_id": meta.get("detection_model_id"),
            "forecast_model_id": meta.get("forecast_model_id"),
            "fuel_source_tier": meta.get("fuel_source_tier"),
            "weather_causality": meta.get("weather_causality"),
            "selected_bbox_wgs84": meta.get("selected_bbox_wgs84"),
            "roads_note": "No real road vector layer loaded; ground units traverse terrain with slope-based cost.",
        },
        warnings=warnings,
        default_physics_params=_load_physics_params(repo_root),
        is_synthetic=False,
        causal_weather_available=bool(meta.get("causal_weather_available", True)),
        fuel_validated=bool(meta.get("fuel_validated", False)),
        satellite_meta={
            "satellite_product_id": meta.get("satellite_product_id"),
            "satellite_acquisition_utc": meta.get("satellite_acquisition_utc"),
            "detection_model_id": meta.get("detection_model_id"),
            "selected_bbox_wgs84": meta.get("selected_bbox_wgs84"),
            "detection_id": meta.get("detection_id"),
            "fuel_source_tier": meta.get("fuel_source_tier"),
            "initial_state_semantics": meta.get("initial_state_semantics"),
        },
    )


def load_from_historical_incident(
    hist_service: Any,
    incident_id: str,
    checkpoint_index: int,
    repo_root: Path,
) -> InteractiveScenario:
    rec = hist_service.catalogue.get_incident(incident_id)
    if rec is None:
        raise KeyError(f"Unknown historical incident: {incident_id}")
    if not rec.get("eligible_for_inference"):
        raise ValueError(f"Incident '{incident_id}' is not eligible for simulation initialization.")
    bundle = load_causal_checkpoint(
        repo_root,
        incident_id,
        int(checkpoint_index),
        fire_type=rec.get("fire_type"),
        macro_region=rec.get("macro_region"),
        weather_forcing_mode="issue_persistence",
        max_horizon_hours=12,
    )
    sc = bundle.scenario
    mask = sc.initial_fire_mask.astype(bool)
    valid = (
        (sc.operational_valid_mask.astype(bool) if sc.operational_valid_mask is not None else np.ones((64, 64), dtype=bool))
        & np.isfinite(sc.elevation_m)
        & np.isfinite(sc.slope_deg)
    )
    terrain = _build_terrain(sc.slope_deg, sc.elevation_m, sc.fuel_code_40, valid)
    geo = build_grid_geo_context("EPSG:5070", bundle.model_transform_tuple)
    wind_gj = build_wind_vectors_geojson(
        bundle.weather_issue.wind_speed_ms,
        bundle.weather_issue_raw_wd,
        bundle.model_transform_tuple,
        src_crs="EPSG:5070",
        step=16,
    )
    static_pngs = build_static_env_pngs(
        geo, mask, valid, sc.elevation_m, sc.slope_deg, sc.fuel_code_40,
        sc.canopy_cover_pct, terrain.water, terrain.blocked,
    )
    warnings = list(bundle.warnings) + _init_state_warning("observed_initial_state", int(mask.sum()))
    warnings.append(
        "Direct historical initialization uses causal issue-time weather persistence with ZERO future fire bands read."
    )
    return InteractiveScenario(
        scenario_ref="cs-" + uuid4().hex[:16],
        source_type="historical_incident",
        display_name=f"{rec['display_name']} (cp #{checkpoint_index})",
        incident_id=incident_id,
        handover_id=None,
        forecast_id=None,
        origin_timestamp_utc=bundle.issue_time_utc,
        selected_horizon_hours=0,
        state_semantics="observed_initial_state",
        state_semantics_label=_semantics_label("observed_initial_state", 0),
        initial_fire_mask=mask,
        simulation_scenario=sc,
        terrain=terrain,
        weather_issue=bundle.weather_issue,
        weather_issue_raw_wd=bundle.weather_issue_raw_wd,
        geo=geo,
        wind_vectors_geojson=wind_gj,
        static_pngs=static_pngs,
        environmental_summary=_env_summary(
            sc.elevation_m, sc.slope_deg, sc.fuel_code_40, valid, bundle.weather_issue, bundle.weather_issue_raw_wd
        ),
        provenance={
            "dataset_source": "PyroStack",
            "year": int(rec["year"]),
            "checkpoint_index": int(checkpoint_index),
            "fire_bands_read": bundle.fire_bands_read,
            "weather_causality": "causal_issue_persistence",
            "roads_note": "No real road vector layer loaded; ground units traverse terrain with slope-based cost.",
        },
        warnings=warnings,
        default_physics_params=_load_physics_params(repo_root),
        is_synthetic=False,
        causal_weather_available=True,
        fuel_validated=True,
    )


def load_from_synthetic_fixture(name: str, repo_root: Path) -> InteractiveScenario:
    if name not in SYNTH:
        raise ValueError(f"Unknown synthetic fixture '{name}'. Supported: {list(SYNTH)}")
    case = build_synth_case(name, models=None)
    sc = case.scenario
    mask = sc.initial_fire_mask.astype(bool)
    terrain = case.terrain
    # Place synthetic fixture on a representative EPSG:5070 tile (clearly labelled non-georeferenced fixture)
    to_5070 = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    cx, cy = to_5070.transform(_SYNTH_ANCHOR_LON, _SYNTH_ANCHOR_LAT)
    tr_tuple = (100.0, 0.0, float(cx - 3200.0), 0.0, -100.0, float(cy + 3200.0))
    geo = build_grid_geo_context("EPSG:5070", tr_tuple, is_synthetic_local=True)
    raw_wd = case.weather[0].wind_dir_from_deg.astype(np.float32)
    wind_gj = build_wind_vectors_geojson(
        case.weather[0].wind_speed_ms, raw_wd, tr_tuple, src_crs="EPSG:5070", step=16
    )
    static_pngs = build_static_env_pngs(
        geo, mask, terrain.valid, sc.elevation_m, sc.slope_deg, sc.fuel_code_40,
        sc.canopy_cover_pct, terrain.water, terrain.blocked,
    )
    warnings = [
        f"SYNTHETIC RESEARCH FIXTURE ('{name}'): Not a real wildfire observation. Map placement uses an arbitrary local display anchor.",
    ]
    if name == "infeasible":
        warnings.append("This fixture intentionally blocks terrain traversal to demonstrate honest infeasibility reporting.")
    elif name == "exhaustion":
        warnings.append("This fixture restricts depot reserves to zero to demonstrate honest resource exhaustion.")
    elif name == "inaccessible":
        warnings.append("This fixture introduces steep impassable slopes/water barriers to demonstrate unreachable targets.")
    return InteractiveScenario(
        scenario_ref="cs-" + uuid4().hex[:16],
        source_type="synthetic_fixture",
        display_name=f"Synthetic · {name}",
        incident_id=f"synth-{name}",
        handover_id=None,
        forecast_id=None,
        origin_timestamp_utc=None,
        selected_horizon_hours=0,
        state_semantics="synthetic_fixture",
        state_semantics_label=_semantics_label("synthetic_fixture", 0),
        initial_fire_mask=mask,
        simulation_scenario=sc,
        terrain=terrain,
        weather_issue=case.weather[0],
        weather_issue_raw_wd=raw_wd,
        geo=geo,
        wind_vectors_geojson=wind_gj,
        static_pngs=static_pngs,
        environmental_summary=_env_summary(
            sc.elevation_m, sc.slope_deg, sc.fuel_code_40, terrain.valid, case.weather[0], raw_wd
        ),
        provenance={
            "source": "fireline.contain.scenarios.SYNTH",
            "fixture_name": name,
            "is_real_wildfire": False,
            "roads_note": "Synthetic grid includes nominal row-36 / col-28 access road.",
        },
        warnings=warnings,
        default_physics_params=case.params,
        is_synthetic=True,
        causal_weather_available=True,
        fuel_validated=False,
    )
