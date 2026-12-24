"""Production REACT historical forecasting service.

Reuses the single frozen `fireline.integration.Pipeline` instance initialized by
FastAPI lifespan startup (`releases/phase52_v4.zip`, SHA-256 verified) — zero
duplicate weight loading, zero parallel forecasting architecture.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
import hashlib
import json
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import numpy as np
import torch

from fireline.integration import contracts as c
from fireline.integration.scenario import Scene
from fireline.predictive.forecast import Prediction, cumulative
from fireline.predictive.inputs import HOURS, engines, features, simulate, summaries
from fireline.refinement.spatial import assemble
from fireline.release_profiles import RELEASE_PROFILES
from fireline.selection.forecast import design, head, decide, raw_gate

from .allowlist import (
    ALLOWED_YEARS,
    HoldoutAccessError,
    InvalidIdentifierError,
    validate_forecast_id,
    validate_handover_id,
    validate_incident_id,
)
from .catalogue import HistoricalIncidentCatalogue
from .evaluator import evaluate_completed_forecast
from .geospatial import (
    bounds_to_geojson_polygon_4326,
    build_wind_vectors_geojson,
    colorize_canopy,
    colorize_elevation,
    colorize_entropy,
    colorize_fuel_group,
    colorize_mask,
    colorize_probability,
    colorize_slope,
    mask_to_geojson_4326,
    warp_rgba_to_leaflet,
)
from .loader import CausalCheckpointBundle, load_causal_checkpoint
from .schemas import HistoricalForecastRequest

STAGE_LABELS = {
    "queued": "Queued forecast request",
    "validating_inputs": "Validating incident & origin checkpoint",
    "preparing_environment": "Loading causal rasters & weather inputs",
    "running_inference": "Executing frozen REACT engine",
    "processing_geospatial": "Reprojecting overlays to EPSG:3857 & GeoJSON",
    "completed": "Completed",
    "failed": "Failed",
    "cancelled": "Cancelled",
}

MODEL_REGISTRY: dict[str, dict[str, Any]] = {
    "logistic+guided_net": {
        "model_id": "logistic+guided_net",
        "label": "Production Hybrid · logistic+guided_net (phase3_v1)",
        "kind": "hybrid",
        "version": "phase3_v1",
        "tier": "production_default",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": True,
        "supports_entropy": True,
        "requires_prev_12h": False,
        "description": "Canonical default frozen hybrid engine (Phase 2.1 physics arrival guidance + U-Net + logistic growth gate).",
    },
    "phase5_v2": {
        "model_id": "phase5_v2",
        "label": "Candidate Hybrid · expanded_fusion (phase5_v2)",
        "kind": "hybrid",
        "version": "phase5_v2",
        "tier": "candidate_alternative",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": True,
        "supports_entropy": True,
        "requires_prev_12h": False,
        "description": "Phase 5 soft-gated fusion U-Net retained for comparison (lower false growth, lower growth IoU vs default).",
    },
    "adaptive": {
        "model_id": "adaptive",
        "label": "Candidate Hybrid · adaptive (phase51_v3)",
        "kind": "hybrid",
        "version": "phase51_v3",
        "tier": "candidate_alternative",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": True,
        "supports_entropy": True,
        "requires_prev_12h": False,
        "description": "Phase 5.1 calibrated adaptive growth-gating head over frozen Phase 3 networks.",
    },
    "native_rank": {
        "model_id": "native_rank",
        "label": "Experimental · native_rank (phase52_v4)",
        "kind": "hybrid",
        "version": "phase52_v4",
        "tier": "experimental",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": False,
        "supports_probabilities": True,
        "supports_entropy": True,
        "requires_prev_12h": False,
        "description": "Experimental Phase 5.2 native-300 m-loss U-Net without physics arrival inputs (4-rotation averaged).",
    },
    "history": {
        "model_id": "history",
        "label": "Second-Issue · history (phase51_v3)",
        "kind": "hybrid",
        "version": "phase51_v3",
        "tier": "candidate_alternative",
        "supported_horizons_h": [12, 24, 36],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": False,
        "supports_probabilities": True,
        "supports_entropy": True,
        "requires_prev_12h": True,
        "description": "Second-issue head conditioned on an observed footprint exactly 12 h before the origin (max +36 h).",
    },
    "anisotropic_ca": {
        "model_id": "anisotropic_ca",
        "label": "Physics-Only · Anisotropic CA (Phase 2.1)",
        "kind": "physics_only",
        "version": "phase2_1",
        "tier": "physics_baseline",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "requires_prev_12h": False,
        "description": "Deterministic wind/slope/fuel-aware travel-time cellular automaton (calibrated Phase 2.1 params).",
    },
    "isotropic_ca": {
        "model_id": "isotropic_ca",
        "label": "Physics-Only · Isotropic CA (Phase 2.1)",
        "kind": "physics_only",
        "version": "phase2_1",
        "tier": "physics_baseline",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "requires_prev_12h": False,
        "description": "Deterministic fuel-gated isotropic travel-time spread baseline (no wind/slope bias).",
    },
    "rothermel_travel_time": {
        "model_id": "rothermel_travel_time",
        "label": "Physics-Only · Rothermel Travel-Time (Phase 2.1)",
        "kind": "physics_only",
        "version": "phase2_1",
        "tier": "physics_baseline",
        "supported_horizons_h": [12, 24, 36, 48],
        "supports_issue_persistence": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "requires_prev_12h": False,
        "description": "Rothermel (1972) + Scott & Burgan (2005) FBFM40 surface ROS with 16-neighbor wavefront solver.",
    },
}


@dataclass(frozen=True)
class HistoricalContainHandoverContext:
    """Read-only public server-side handover context for Phase 10.4 CONTAIN consumers."""

    public_metadata: dict[str, Any]
    state_mask_100m: np.ndarray
    valid_mask_100m: np.ndarray
    elevation_m: np.ndarray
    slope_deg: np.ndarray
    aspect_deg: np.ndarray
    fuel_code_40: np.ndarray
    canopy_cover_pct: np.ndarray | None
    weather_issue: Any
    weather_issue_raw_wd: np.ndarray
    temperature_c: np.ndarray | None
    precipitation_24h_mm: np.ndarray | None
    frp_w_m2: np.ndarray
    model_transform: tuple[float, float, float, float, float, float]
    model_bounds_5070: tuple[float, float, float, float]
    model_bounds_wgs84: list[float]
    grid_north_offset_deg: float
    environment_dict: dict[str, Any]


def _utc_now() -> str:
    return c.utc()


def _grid_stats(arr: np.ndarray, mask: np.ndarray | None = None) -> dict[str, float | None]:
    sel = arr[mask] if mask is not None else arr
    finite = sel[np.isfinite(sel)]
    if finite.size == 0:
        return {"mean": None, "min": None, "max": None}
    return {
        "mean": round(float(np.mean(finite)), 2),
        "min": round(float(np.min(finite)), 2),
        "max": round(float(np.max(finite)), 2),
    }


def _run_retrospective_hybrid(pipeline, model_id: str, bundle: CausalCheckpointBundle, hours: int):
    """Run hybrid model using explicit retrospective hourly observed/reanalysis weather.

    Strictly separated from operational/forecast forcing (`is_causal_weather=False`).
    """
    from scipy.special import expit

    sc = bundle.scenario
    wx = bundle.weather_issue
    frp = bundle.frp_w_m2
    series = bundle.weather_hourly_series
    assert series is not None and len(series) == hours

    with pipeline._lock:
        model = pipeline._model(model_id)
        if model_id == "logistic+guided_net":
            arr = simulate(sc, series, model.config["physics"], hours)
            x = np.stack([features(sc, wx, frp, arr, h) for h in HOURS if h <= hours])
            pred = model.result(x, model.probabilities(x))
            k = model.config["parameters"]
            cuts = [(k[model.spatial]["threshold"], k[model.event]["threshold"])] * len(pred.hours)
            return pred, cuts, "phase3_v1"
        if model_id == "phase5_v2":
            arr = simulate(sc, series, model.physics, hours)
            x = np.stack([features(sc, wx, frp, arr, h) for h in HOURS if h <= hours])
            with torch.inference_mode():
                raw = model.net(torch.from_numpy(x)).numpy()
            cfg = model.cfg
            import pandas as pd

            table = pd.DataFrame([summaries(v) for v in x])
            g = cumulative(expit(table[cfg["fields"]].to_numpy() @ cfg["beta"] + cfg["bias"]))
            init = sc.initial_fire_mask.astype(bool)
            p = assemble(raw, g, init, cfg)
            new = p >= cfg["threshold"]
            z = np.clip(p, 1e-10, 1 - 1e-10)
            pred = Prediction(
                HOURS[: len(x)], g, p, new, new | init, -z * np.log2(z) - (1 - z) * np.log2(1 - z),
                model.name, "retrospective_historical_weather",
            )
            cuts = [(cfg["threshold"], 0.0)] * len(pred.hours)
            return pred, cuts, "phase5_v2"
        if model_id == "adaptive":
            arr = simulate(sc, series, model.base.config["physics"], hours)
            x = np.stack([features(sc, wx, frp, arr, h) for h in HOURS if h <= hours])
            with torch.inference_mode():
                direct = model.direct(torch.from_numpy(x)).numpy()
                guided = model.base.models["guided_net"](torch.from_numpy(x)).numpy()
            u = raw_gate(model.base, x)
            p, g = head(design(model.mode, x, direct, guided, None), u, x[0, 0] > 0, model.cfg)
            new = decide(p, g, model.cfg)
            q = np.clip(p, 1e-10, 1 - 1e-10)
            pred = Prediction(
                HOURS[: len(x)], g, p, new, new | (x[0, 0] > 0), -q * np.log2(q) - (1 - q) * np.log2(1 - q),
                model.mode, "retrospective_historical_weather",
            )
            cuts = [(float(t), float(gt)) for t, gt in model.cfg["cuts"][: len(pred.hours)]]
            return pred, cuts, "phase51_v3"
    raise ValueError(f"Model {model_id!r} does not support retrospective hourly weather forcing.")


def _run_physics_only(pipeline, model_id: str, bundle: CausalCheckpointBundle, hours: int):
    """Execute authoritative Phase 2.1 physics-only engine from embedded release parameters."""
    from fireline.react.environment import WildfireSimEnv

    idx = c.ENGINE.index(model_id)
    with pipeline._lock:
        engine = engines(pipeline._physics)[idx]
    env = WildfireSimEnv(bundle.scenario, engine)
    series = bundle.weather_hourly_series if not bundle.is_causal_weather else [bundle.weather_issue]
    assert series is not None
    for i in range(6 * hours):
        env.step(series[0 if len(series) == 1 else i // 6])
    arr_min = env.arrival_time_min.copy()
    init = bundle.scenario.initial_fire_mask.astype(bool)
    lead_hours = tuple(h for h in HOURS if h <= hours)
    cum_masks = []
    new_masks = []
    for h in lead_hours:
        cm = (np.isfinite(arr_min) & (arr_min <= 60.0 * h)) | init
        nm = cm & ~init
        cum_masks.append(cm)
        new_masks.append(nm)
    return lead_hours, cum_masks, new_masks, arr_min


class HistoricalReactService:
    """Thread-safe service managing catalogue, causal inference, caching, evaluation & handover."""

    def __init__(
        self,
        pipeline,
        repo_root: Path | None = None,
        *,
        max_workers: int = 2,
        max_results: int = 32,
        max_cache: int = 32,
        max_handovers: int = 32,
    ) -> None:
        self.pipeline = pipeline
        self.repo_root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.catalogue = HistoricalIncidentCatalogue(self.repo_root)
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="react-hist")
        self._lock = Lock()
        self._max_results = max_results
        self._max_cache = max_cache
        self._max_handovers = max_handovers
        self._jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._job_owners: dict[str, str] = {}
        self._results: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._handovers: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._handover_owners: dict[str, str] = {}
        self._cancel_flags: set[str] = set()
        self._sockets: dict[str, set[Any]] = {}
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._env_cache: OrderedDict[tuple[str, int], dict[str, Any]] = OrderedDict()

    def close(self) -> None:
        with self._lock:
            self._sockets.clear()
        self._executor.shutdown(wait=True)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._event_loop = loop

    # ---------- Capabilities ----------

    def capabilities(self) -> dict[str, Any]:
        self.catalogue._load_or_build()
        return {
            "release_profile": "production_core_fireline",
            "release_archive": "releases/phase52_v4.zip",
            "release_archive_sha256": c.SHA,
            "default_model_id": "logistic+guided_net",
            "default_weather_forcing_mode": "issue_persistence",
            "allowed_datasets": [
                {"source": "PyroStack", "year": 2019, "split_role": "train / unexposed prescribed"},
                {"source": "PyroStack", "year": 2023, "split_role": "development validation"},
            ],
            "locked_holdout_excluded": True,
            "locked_holdout_note": "PyroStack 2024 holdout is strictly excluded and never accessed.",
            "catalogue_summary": self.catalogue._summary_counts,
            "models": list(MODEL_REGISTRY.values()),
            "weather_forcing_modes": [
                {
                    "mode_id": "issue_persistence",
                    "label": "Causal operational-style replay (issue weather persistence)",
                    "is_causal_weather": True,
                    "description": "Uses only weather observed at or before the selected forecast origin, held constant across the forecast horizon.",
                },
                {
                    "mode_id": "retrospective_historical_weather",
                    "label": "Retrospective forecasting using historical weather",
                    "is_causal_weather": False,
                    "description": "Uses observed/reanalysis hourly PyroStack weather AFTER the forecast origin for retrospective comparison. Not operationally available.",
                },
            ],
            "spatial": {
                "native_crs": "EPSG:5070",
                "native_fire_resolution_m": 300.0,
                "model_grid_shape": [64, 64],
                "model_grid_resolution_m": 100.0,
                "model_tile_extent_km": [6.4, 6.4],
                "display_reprojection": "EPSG:3857 (rasterio.warp nearest-neighbor)",
                "raster_orientation": "row 0 = North (core FIRELINE)",
            },
            "output_semantics": {
                "cumulative_affected_area": True,
                "newly_affected_area": True,
                "active_burning": False,
                "active_burning_reason": "PyroStack FEDS `farea` records cumulative affected area; `fline` is sparse/often NaN and frozen REACT does not predict active burning.",
                "pixel_probability": True,
                "event_growth_probability": True,
                "uncertainty_type": "binary_entropy_bits",
                "calibrated_confidence_intervals": False,
                "uncertainty_note": "Entropy measures pixel ambiguity only, not empirically calibrated confidence.",
            },
            "device": "cpu",
            "offline_inference_supported": True,
            "operational_readiness": False,
            "disclaimer": (
                "Research and retrospective wildfire forecasting workspace only. Not validated for live operational firefighting."
            ),
            "release_profile_meta": RELEASE_PROFILES["production_core_fireline"],
        }

    # ---------- Environment inspection at checkpoint (strictly causal) ----------

    def get_environment_payload(self, incident_id: str, checkpoint_index: int) -> dict[str, Any]:
        validate_incident_id(incident_id)
        key = (incident_id, int(checkpoint_index))
        with self._lock:
            cached = self._env_cache.get(key)
            if cached is not None:
                self._env_cache.move_to_end(key)
                return cached

        rec = self.catalogue.get_incident(incident_id)
        if not rec["eligible_for_inference"]:
            raise ValueError(rec["unavailable_reason"] or "Incident is ineligible for inference.")
        bundle = load_causal_checkpoint(
            self.repo_root,
            incident_id,
            checkpoint_index,
            fire_type=rec["fire_type"],
            macro_region=rec["macro_region"],
            weather_forcing_mode="issue_persistence",
            max_horizon_hours=12,
        )
        valid = bundle.scenario.operational_valid_mask
        assert valid is not None

        init_rgba = colorize_mask(bundle.scenario.initial_fire_mask, (255, 59, 31, 225))
        init_ov = warp_rgba_to_leaflet(init_rgba, bundle.model_transform, src_crs="EPSG:5070")
        native_init_rgba = colorize_mask(bundle.native_initial_mask, (255, 92, 54, 175))
        native_init_ov = warp_rgba_to_leaflet(
            native_init_rgba, bundle.native_transform, src_crs="EPSG:5070"
        )
        elev_rgba, elev_min, elev_max = colorize_elevation(bundle.scenario.elevation_m, valid)
        elev_ov = warp_rgba_to_leaflet(elev_rgba, bundle.model_transform, src_crs="EPSG:5070")
        slp_rgba, slp_min, slp_max = colorize_slope(bundle.scenario.slope_deg, valid)
        slp_ov = warp_rgba_to_leaflet(slp_rgba, bundle.model_transform, src_crs="EPSG:5070")
        fuel_rgba, fuel_counts = colorize_fuel_group(bundle.scenario.fuel_code_40, valid)
        fuel_ov = warp_rgba_to_leaflet(fuel_rgba, bundle.model_transform, src_crs="EPSG:5070")
        canopy_ov = None
        if bundle.scenario.canopy_cover_pct is not None and "canopy_cover_pct" in bundle.layer_provenance:
            can_rgba = colorize_canopy(bundle.scenario.canopy_cover_pct, valid)
            canopy_ov = warp_rgba_to_leaflet(can_rgba, bundle.model_transform, src_crs="EPSG:5070")

        wind_geojson = build_wind_vectors_geojson(
            bundle.weather_issue.wind_speed_ms,
            bundle.weather_issue_raw_wd,
            bundle.model_transform,
            src_crs="EPSG:5070",
            step=16,
        )

        # Circular mean meteorological wind direction FROM true north
        rad = np.deg2rad(bundle.weather_issue_raw_wd[valid])
        mean_wd = (
            round(float(np.rad2deg(np.arctan2(np.mean(np.sin(rad)), np.mean(np.cos(rad)))) % 360.0), 1)
            if rad.size
            else None
        )

        payload = {
            "incident_id": incident_id,
            "display_name": rec["display_name"],
            "checkpoint_index": checkpoint_index,
            "issue_time_utc": bundle.issue_time_utc,
            "observation_semantics": "cumulative_affected_area_only",
            "active_burning_available": bundle.fline_available_at_origin,
            "frp_available": bundle.frp_available,
            "anchor_source": bundle.native_anchor_source,
            "spatial": {
                "native_crs": bundle.native_crs,
                "native_shape": list(bundle.native_shape),
                "native_res_m": list(bundle.native_res_m),
                "native_bounds_5070": list(bundle.native_bounds_5070),
                "native_bounds_wgs84": bundle.native_bounds_wgs84,
                "native_extent_geojson": bounds_to_geojson_polygon_4326(
                    bundle.native_bounds_5070, layer="native_extent"
                ),
                "model_crs": "EPSG:5070",
                "model_shape": [64, 64],
                "model_res_m": 100.0,
                "model_bounds_5070": list(bundle.model_bounds_5070),
                "model_bounds_wgs84": bundle.model_bounds_wgs84,
                "model_extent_geojson": bounds_to_geojson_polygon_4326(
                    bundle.model_bounds_5070, layer="model_window_64x64"
                ),
                "grid_north_offset_deg": round(bundle.grid_north_offset_deg, 3),
                "raster_orientation": "row 0 = North",
            },
            "origin_fire": {
                "native_cells_300m": int(bundle.native_initial_mask.sum()),
                "native_area_km2": round(bundle.native_initial_area_km2, 4),
                "model_cells_100m": int(bundle.scenario.initial_fire_mask.sum()),
                "model_area_km2": round(bundle.in_domain_origin_area_km2, 4),
                "in_domain_coverage": round(bundle.in_domain_origin_coverage, 4),
                "geojson": mask_to_geojson_4326(
                    bundle.scenario.initial_fire_mask,
                    bundle.model_transform,
                    src_crs="EPSG:5070",
                    layer="initial_observed_affected_area",
                ),
            },
            "environment_summary": {
                "elevation_m": _grid_stats(bundle.scenario.elevation_m, valid),
                "slope_deg": _grid_stats(bundle.scenario.slope_deg, valid),
                "canopy_cover_pct": (
                    _grid_stats(bundle.scenario.canopy_cover_pct, valid)
                    if bundle.scenario.canopy_cover_pct is not None and "canopy_cover_pct" in bundle.layer_provenance
                    else None
                ),
                "fuel_group_counts_100m": fuel_counts,
                "valid_domain_cells": int(valid.sum()),
                "weather_at_issue": {
                    "timestamp_utc": bundle.issue_time_utc,
                    "wind_speed_ms": _grid_stats(bundle.weather_issue.wind_speed_ms, valid),
                    "wind_speed_kmh_mean": (
                        round(float(np.mean(bundle.weather_issue.wind_speed_ms[valid]) * 3.6), 1)
                        if valid.any()
                        else None
                    ),
                    "wind_dir_from_deg_mean": mean_wd,
                    "dead_fm_1h_pct": _grid_stats(bundle.weather_issue.dead_fm_1h_pct, valid),
                    "dead_fm_10h_pct": _grid_stats(bundle.weather_issue.dead_fm_10h_pct, valid),
                    "dead_fm_100h_pct": _grid_stats(bundle.weather_issue.dead_fm_100h_pct, valid),
                    "live_herb_fm_pct": _grid_stats(bundle.weather_issue.live_herb_fm_pct, valid),
                    "live_woody_fm_pct": _grid_stats(bundle.weather_issue.live_woody_fm_pct, valid),
                    "temperature_c": (
                        _grid_stats(bundle.temperature_c, valid) if bundle.temperature_c is not None else None
                    ),
                    "precipitation_24h_mm": (
                        _grid_stats(bundle.precipitation_24h_mm, valid)
                        if bundle.precipitation_24h_mm is not None
                        else None
                    ),
                },
            },
            "overlays": {
                "initial_fire_100m": init_ov,
                "initial_fire_native_300m": native_init_ov,
                "elevation_m": {**elev_ov, "min": round(elev_min, 1), "max": round(elev_max, 1)},
                "slope_deg": {**slp_ov, "min": round(slp_min, 1), "max": round(slp_max, 1)},
                "fuel_group": {**fuel_ov, "groups": fuel_counts},
                "canopy_cover_pct": canopy_ov,
                "wind_vectors_geojson": wind_geojson,
            },
            "layer_provenance": bundle.layer_provenance,
            "causal_audit": {
                "fire_bands_read": bundle.fire_bands_read,
                "weather_bands_read": bundle.weather_bands_read,
                "future_fire_bands_read": False,
            },
            "warnings": bundle.warnings,
        }
        with self._lock:
            self._env_cache[key] = payload
            while len(self._env_cache) > 16:
                self._env_cache.popitem(last=False)
        return payload

    # ---------- Forecasting lifecycle ----------

    def _cache_key(self, req: HistoricalForecastRequest, issue_time_utc: str) -> str:
        raw = json.dumps(
            {
                "incident_id": req.incident_id,
                "checkpoint_index": req.checkpoint_index,
                "issue_time_utc": issue_time_utc,
                "model_id": req.model_id,
                "max_horizon_hours": req.max_horizon_hours,
                "weather_forcing_mode": req.weather_forcing_mode,
                "release_sha256": c.SHA,
                "adapter_version": "react_hist_v1",
            },
            sort_keys=True,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def _validate_request_semantics(self, req: HistoricalForecastRequest) -> tuple[dict[str, Any], dict[str, Any]]:
        validate_incident_id(req.incident_id)
        rec = self.catalogue.get_incident(req.incident_id)
        if not rec["eligible_for_inference"]:
            raise ValueError(rec["unavailable_reason"] or "Incident is ineligible for inference.")
        spec = MODEL_REGISTRY[req.model_id]
        if req.max_horizon_hours not in spec["supported_horizons_h"]:
            raise ValueError(
                f"Model {req.model_id!r} supports horizons {spec['supported_horizons_h']} h, not {req.max_horizon_hours} h."
            )
        if req.weather_forcing_mode == "retrospective_historical_weather" and not spec["supports_retrospective_weather"]:
            raise ValueError(
                f"Model {req.model_id!r} does not support retrospective hourly weather forcing."
            )
        ckpts = self.catalogue.get_checkpoints(req.incident_id)["checkpoints"]
        if req.checkpoint_index >= len(ckpts):
            raise ValueError(
                f"checkpoint_index {req.checkpoint_index} out of range (0..{max(0, len(ckpts) - 1)})."
            )
        ck = ckpts[req.checkpoint_index]
        if not ck["eligible_for_inference"]:
            raise ValueError(ck["ineligible_reason"] or "Selected checkpoint is ineligible.")
        if spec["requires_prev_12h"] and not ck["prev_12h_available"]:
            raise ValueError("Model 'history' requires an observed fire footprint exactly 12 h prior to the origin.")
        if (
            req.weather_forcing_mode == "retrospective_historical_weather"
            and req.max_horizon_hours not in ck["retrospective_weather_horizons_h"]
        ):
            raise ValueError(
                f"Retrospective hourly weather is unavailable for full +{req.max_horizon_hours} h at this origin."
            )
        return rec, ck

    def _notify_ws(self, forecast_id: str, payload: dict[str, Any]) -> None:
        with self._lock:
            targets = tuple(self._sockets.get(forecast_id, ()))
        if not targets or self._event_loop is None:
            return

        async def _send() -> None:
            dead = []
            for ws in targets:
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            if dead:
                with self._lock:
                    ss = self._sockets.get(forecast_id)
                    if ss is not None:
                        for ws in dead:
                            ss.discard(ws)

        try:
            asyncio.run_coroutine_threadsafe(_send(), self._event_loop)
        except RuntimeError:
            pass

    def _set_stage(self, entry: dict[str, Any], stage: str) -> None:
        now = _utc_now()
        with self._lock:
            entry["stage"] = stage
            entry["status"] = stage
            entry["stage_label"] = STAGE_LABELS[stage]
            entry["updated_at_utc"] = now
            entry["stage_history"].append({"stage": stage, "label": STAGE_LABELS[stage], "timestamp_utc": now})
            snapshot = self._public_job(entry)
        self._notify_ws(entry["forecast_id"], snapshot)

    @staticmethod
    def _public_job(entry: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in entry.items() if not k.startswith("_")}

    def submit_forecast(self, req: HistoricalForecastRequest, owner: str) -> dict[str, Any]:
        rec, ck = self._validate_request_semantics(req)
        spec = MODEL_REGISTRY[req.model_id]
        ck_key = self._cache_key(req, ck["timestamp_utc"])
        forecast_id = "rf-" + uuid4().hex[:16]
        now = _utc_now()

        # Check verified inference cache first
        if req.use_cache:
            with self._lock:
                cached = self._cache.get(ck_key)
                if cached is not None:
                    self._cache.move_to_end(ck_key)
            if cached is not None:
                entry = {
                    "forecast_id": forecast_id,
                    "incident_id": req.incident_id,
                    "checkpoint_index": req.checkpoint_index,
                    "issue_time_utc": ck["timestamp_utc"],
                    "model_id": req.model_id,
                    "model_version": spec["version"],
                    "release_profile": "production_core_fireline",
                    "max_horizon_hours": req.max_horizon_hours,
                    "weather_forcing_mode": req.weather_forcing_mode,
                    "is_causal_weather": req.weather_forcing_mode == "issue_persistence",
                    "status": "completed",
                    "stage": "completed",
                    "stage_label": "Completed (cached verified inference)",
                    "stage_history": [
                        {"stage": "completed", "label": "Returned cached verified inference", "timestamp_utc": now}
                    ],
                    "is_cached": True,
                    "cache_key": ck_key,
                    "cached_from_forecast_id": cached["forecast_id"],
                    "cancel_requested": False,
                    "cancel_note": None,
                    "created_at_utc": now,
                    "updated_at_utc": now,
                    "inference_duration_ms": cached["inference_duration_ms"],
                    "total_duration_ms": 0.0,
                    "error": None,
                    "summary": cached["summary"],
                }
                clone_record = {**cached, "forecast_id": forecast_id, "is_cached": True, "cached_from_forecast_id": cached["forecast_id"]}
                with self._lock:
                    self._store_job_and_result(forecast_id, owner, entry, clone_record)
                return self._public_job(entry)

        entry = {
            "forecast_id": forecast_id,
            "incident_id": req.incident_id,
            "checkpoint_index": req.checkpoint_index,
            "issue_time_utc": ck["timestamp_utc"],
            "model_id": req.model_id,
            "model_version": spec["version"],
            "release_profile": "production_core_fireline",
            "max_horizon_hours": req.max_horizon_hours,
            "weather_forcing_mode": req.weather_forcing_mode,
            "is_causal_weather": req.weather_forcing_mode == "issue_persistence",
            "status": "queued",
            "stage": "queued",
            "stage_label": STAGE_LABELS["queued"],
            "stage_history": [{"stage": "queued", "label": STAGE_LABELS["queued"], "timestamp_utc": now}],
            "is_cached": False,
            "cache_key": ck_key,
            "cancel_requested": False,
            "cancel_note": None,
            "created_at_utc": now,
            "updated_at_utc": now,
            "inference_duration_ms": None,
            "total_duration_ms": None,
            "error": None,
            "summary": None,
        }
        with self._lock:
            self._jobs[forecast_id] = entry
            self._job_owners[forecast_id] = owner
            while len(self._jobs) > self._max_results:
                old_id, _ = self._jobs.popitem(last=False)
                self._job_owners.pop(old_id, None)
                self._results.pop(old_id, None)
                self._cancel_flags.discard(old_id)

        if req.sync:
            self._execute_forecast(forecast_id, req, rec, ck_key, entry)
            return self._public_job(entry)

        self._executor.submit(self._execute_forecast, forecast_id, req, rec, ck_key, entry)
        return self._public_job(entry)

    def _store_job_and_result(
        self, forecast_id: str, owner: str, entry: dict[str, Any], record: dict[str, Any]
    ) -> None:
        self._jobs[forecast_id] = entry
        self._job_owners[forecast_id] = owner
        self._results[forecast_id] = record
        while len(self._jobs) > self._max_results:
            old_id, _ = self._jobs.popitem(last=False)
            self._job_owners.pop(old_id, None)
            self._results.pop(old_id, None)
            self._cancel_flags.discard(old_id)

    def _is_cancelled(self, forecast_id: str) -> bool:
        with self._lock:
            return forecast_id in self._cancel_flags

    def _mark_cancelled(self, forecast_id: str, entry: dict[str, Any], note: str) -> None:
        with self._lock:
            entry["cancel_requested"] = True
            entry["cancel_note"] = note
        self._set_stage(entry, "cancelled")

    def _execute_forecast(
        self,
        forecast_id: str,
        req: HistoricalForecastRequest,
        rec: dict[str, Any],
        cache_key: str,
        entry: dict[str, Any],
    ) -> None:
        t_total = perf_counter()
        spec = MODEL_REGISTRY[req.model_id]
        try:
            self._set_stage(entry, "validating_inputs")
            if self._is_cancelled(forecast_id):
                self._mark_cancelled(forecast_id, entry, "Cancelled during input validation.")
                return

            self._set_stage(entry, "preparing_environment")
            bundle = load_causal_checkpoint(
                self.repo_root,
                req.incident_id,
                req.checkpoint_index,
                fire_type=rec["fire_type"],
                macro_region=rec["macro_region"],
                weather_forcing_mode=req.weather_forcing_mode,
                max_horizon_hours=req.max_horizon_hours,
                load_prev_12h=spec["requires_prev_12h"],
            )
            if self._is_cancelled(forecast_id):
                self._mark_cancelled(forecast_id, entry, "Cancelled before inference execution.")
                return

            self._set_stage(entry, "running_inference")
            t_inf = perf_counter()
            cuts: list[tuple[float, float]] | None = None
            pred: Prediction | None = None
            phys_arrival: np.ndarray | None = None
            model_version = spec["version"]
            if spec["kind"] == "physics_only":
                lead_hours, cum_masks, new_masks, phys_arrival = _run_physics_only(
                    self.pipeline, req.model_id, bundle, req.max_horizon_hours
                )
            elif not bundle.is_causal_weather:
                pred, cuts, model_version = _run_retrospective_hybrid(
                    self.pipeline, req.model_id, bundle, req.max_horizon_hours
                )
                lead_hours = pred.hours
                cum_masks = [pred.cumulative_mask[i].astype(bool) for i in range(len(lead_hours))]
                new_masks = [pred.new_burn_mask[i].astype(bool) for i in range(len(lead_hours))]
            else:
                scene = Scene(bundle.environment_dict)
                fc_req = c.Forecast(
                    scenario_id=scene.id,
                    model_id=req.model_id,
                    max_horizon_hours=req.max_horizon_hours,
                    previous=bundle.previous_12h_mask.tolist() if bundle.previous_12h_mask is not None else None,
                    previous_at=bundle.previous_12h_time_utc,
                )
                _, pred, spread_cuts, _ = self.pipeline._predict(scene, fc_req)
                lead_hours = pred.hours
                cum_masks = [pred.cumulative_mask[i].astype(bool) for i in range(len(lead_hours))]
                new_masks = [pred.new_burn_mask[i].astype(bool) for i in range(len(lead_hours))]
                if spread_cuts is not None:
                    cuts = [(float(a), float(b)) for a, b in spread_cuts]
                    model_version = "phase52_v4"
                elif req.model_id == "logistic+guided_net":
                    m_obj = self.pipeline._model(req.model_id)
                    k = m_obj.config["parameters"]
                    cuts = [(float(k[m_obj.spatial]["threshold"]), float(k[m_obj.event]["threshold"]))] * len(lead_hours)
                    model_version = "phase3_v1"
                elif req.model_id == "phase5_v2":
                    m_obj = self.pipeline._model(req.model_id)
                    cuts = [(float(m_obj.cfg["threshold"]), 0.0)] * len(lead_hours)
                    model_version = "phase5_v2"
                else:
                    m_obj = self.pipeline._model(req.model_id)
                    cuts = [(float(a), float(b)) for a, b in m_obj.cfg["cuts"][: len(lead_hours)]]
                    model_version = "phase51_v3"

            inf_ms = (perf_counter() - t_inf) * 1000.0
            if self._is_cancelled(forecast_id):
                self._mark_cancelled(
                    forecast_id,
                    entry,
                    "Cancelled after model kernel finished (active PyTorch/Numba execution could not be interrupted mid-kernel; result discarded).",
                )
                return

            self._set_stage(entry, "processing_geospatial")
            init_100m = bundle.scenario.initial_fire_mask.astype(bool)
            valid_100m = bundle.scenario.operational_valid_mask
            assert valid_100m is not None
            init_cells = int(init_100m.sum())
            init_area_km2 = round(init_cells * 0.01, 4)

            init_ov = warp_rgba_to_leaflet(
                colorize_mask(init_100m, (255, 59, 31, 225)), bundle.model_transform, src_crs="EPSG:5070"
            )
            init_geojson = mask_to_geojson_4326(
                init_100m, bundle.model_transform, src_crs="EPSG:5070", layer="initial_observed_affected_area"
            )

            # Frame 0 = Observed initial state
            frames: list[dict[str, Any]] = [
                {
                    "frame_index": 0,
                    "horizon_hours": 0,
                    "target_time_utc": bundle.issue_time_utc,
                    "state_semantics": "observed_initial_state",
                    "cumulative_burned_cells_100m": init_cells,
                    "cumulative_burned_area_km2": init_area_km2,
                    "new_burned_cells_100m": 0,
                    "new_burned_area_km2": 0.0,
                    "growth_probability": None,
                    "growth_gate_threshold": None,
                    "growth_gate_open": None,
                    "spatial_probability_threshold": None,
                    "mean_entropy_bits": None,
                    "max_entropy_bits": None,
                    "overlays": {
                        "cumulative_mask": init_ov,
                        "new_burn_mask": None,
                        "new_burn_probability": None,
                        "entropy_bits": None,
                        "perimeter_geojson": init_geojson,
                    },
                }
            ]

            pred_masks_for_eval: list[tuple[int, str, np.ndarray]] = []
            for i, h in enumerate(lead_hours):
                target_iso = c.utc(bundle.issue_ts + timedelta(hours=int(h)))
                cm = cum_masks[i]
                nm = new_masks[i]
                pred_masks_for_eval.append((int(h), target_iso, cm.copy()))
                c_cells = int(cm.sum())
                n_cells = int(nm.sum())
                c_ov = warp_rgba_to_leaflet(
                    colorize_mask(cm, (255, 146, 28, 185)), bundle.model_transform, src_crs="EPSG:5070"
                )
                n_ov = warp_rgba_to_leaflet(
                    colorize_mask(nm, (255, 214, 72, 215)), bundle.model_transform, src_crs="EPSG:5070"
                )
                p_ov = None
                e_ov = None
                g_prob = g_thr = s_thr = mean_ent = max_ent = None
                g_open = None
                if pred is not None:
                    p_grid = pred.new_burn_probability[i]
                    u_grid = pred.uncertainty[i]
                    p_ov = warp_rgba_to_leaflet(
                        colorize_probability(p_grid, valid_100m & (~init_100m)),
                        bundle.model_transform,
                        src_crs="EPSG:5070",
                    )
                    e_ov = warp_rgba_to_leaflet(
                        colorize_entropy(u_grid, valid_100m & (~init_100m)),
                        bundle.model_transform,
                        src_crs="EPSG:5070",
                    )
                    g_prob = round(float(pred.growth_probability[i]), 5)
                    s_thr, g_thr = cuts[i] if cuts else (None, None)
                    g_open = bool(g_prob >= g_thr) if g_thr is not None else None
                    free = valid_100m & (~init_100m)
                    mean_ent = round(float(np.mean(u_grid[free])), 5) if free.any() else 0.0
                    max_ent = round(float(np.max(u_grid[free])), 5) if free.any() else 0.0
                perim_geo = mask_to_geojson_4326(
                    cm,
                    bundle.model_transform,
                    src_crs="EPSG:5070",
                    layer="predicted_cumulative_affected_area",
                    horizon_hours=int(h),
                    model_id=req.model_id,
                )
                frames.append(
                    {
                        "frame_index": i + 1,
                        "horizon_hours": int(h),
                        "target_time_utc": target_iso,
                        "state_semantics": "simulated_predicted_state",
                        "cumulative_burned_cells_100m": c_cells,
                        "cumulative_burned_area_km2": round(c_cells * 0.01, 4),
                        "new_burned_cells_100m": n_cells,
                        "new_burned_area_km2": round(n_cells * 0.01, 4),
                        "growth_probability": g_prob,
                        "growth_gate_threshold": round(float(g_thr), 5) if g_thr is not None else None,
                        "growth_gate_open": g_open,
                        "spatial_probability_threshold": round(float(s_thr), 5) if s_thr is not None else None,
                        "mean_entropy_bits": mean_ent,
                        "max_entropy_bits": max_ent,
                        "overlays": {
                            "cumulative_mask": c_ov,
                            "new_burn_mask": n_ov,
                            "new_burn_probability": p_ov,
                            "entropy_bits": e_ov,
                            "perimeter_geojson": perim_geo,
                        },
                    }
                )

            total_ms = (perf_counter() - t_total) * 1000.0
            final_frame = frames[-1]
            summary = {
                "incident_id": req.incident_id,
                "display_name": rec["display_name"],
                "year": rec["year"],
                "fire_type": rec["fire_type"],
                "model_exposure": rec["model_exposure"],
                "issue_time_utc": bundle.issue_time_utc,
                "initial_area_model_km2": init_area_km2,
                "initial_area_native_km2": round(bundle.native_initial_area_km2, 4),
                "in_domain_origin_coverage": round(bundle.in_domain_origin_coverage, 4),
                "final_horizon_hours": final_frame["horizon_hours"],
                "final_predicted_area_km2": final_frame["cumulative_burned_area_km2"],
                "final_predicted_new_area_km2": final_frame["new_burned_area_km2"],
                "frame_count": len(frames),
                "supports_probabilities": spec["supports_probabilities"],
                "supports_entropy": spec["supports_entropy"],
                "output_semantics": "cumulative_and_newly_affected_area_only",
                "active_burning_predicted": False,
                "weather_forcing_mode": req.weather_forcing_mode,
                "weather_forcing_label": (
                    "Causal operational-style replay (issue persistence)"
                    if bundle.is_causal_weather
                    else "Retrospective forecasting using historical weather"
                ),
                "is_causal_weather": bundle.is_causal_weather,
                "model_id": req.model_id,
                "model_version": model_version,
                "release_profile": "production_core_fireline",
                "release_archive_sha256": c.SHA,
                "inference_duration_ms": round(inf_ms, 2),
                "total_duration_ms": round(total_ms, 2),
                "spatial": {
                    "native_crs": bundle.native_crs,
                    "native_shape": list(bundle.native_shape),
                    "native_res_m": list(bundle.native_res_m),
                    "native_bounds_5070": list(bundle.native_bounds_5070),
                    "native_bounds_wgs84": bundle.native_bounds_wgs84,
                    "model_crs": "EPSG:5070",
                    "model_shape": [64, 64],
                    "model_res_m": 100.0,
                    "model_bounds_5070": list(bundle.model_bounds_5070),
                    "model_bounds_wgs84": bundle.model_bounds_wgs84,
                    "model_transform": list(bundle.model_transform_tuple),
                    "grid_north_offset_deg": round(bundle.grid_north_offset_deg, 3),
                },
                "causal_audit": {
                    "fire_bands_read": bundle.fire_bands_read,
                    "weather_bands_read": bundle.weather_bands_read,
                    "future_fire_bands_read": False,
                    "future_weather_bands_read": not bundle.is_causal_weather,
                },
                "warnings": bundle.warnings,
                "limitations": [
                    "Predicted cumulative/newly affected area only; active-burning flame fronts unavailable.",
                    "Pixel entropy measures ambiguity only, not calibrated empirical confidence.",
                    "Excludes suppression interventions. Research/retrospective use only — not operational firefighting guidance.",
                ],
                "provenance": {
                    "source_dataset": "PyroStack (Kondur et al., CC BY 4.0)",
                    "model_archive": "releases/phase52_v4.zip",
                    "release_sha256": c.SHA,
                    "torch_version": torch.__version__,
                },
            }

            record = {
                "forecast_id": forecast_id,
                "incident_id": req.incident_id,
                "checkpoint_index": req.checkpoint_index,
                "issue_time_utc": bundle.issue_time_utc,
                "model_id": req.model_id,
                "model_version": model_version,
                "weather_forcing_mode": req.weather_forcing_mode,
                "is_causal_weather": bundle.is_causal_weather,
                "model_bounds_5070": list(bundle.model_bounds_5070),
                "is_cached": False,
                "cache_key": cache_key,
                "inference_duration_ms": round(inf_ms, 2),
                "total_duration_ms": round(total_ms, 2),
                "summary": summary,
                "frames": frames,
                # Private server-side arrays strictly for isolated evaluation & CONTAIN handover
                # (never serialized to REST responses, never contain future ground-truth labels!)
                "_initial_mask_100m": init_100m,
                "_predicted_masks_100m": pred_masks_for_eval,
                "_handover_bundle": {
                    "elevation_m": bundle.scenario.elevation_m.copy(),
                    "slope_deg": bundle.scenario.slope_deg.copy(),
                    "aspect_deg": bundle.scenario.aspect_deg.copy(),
                    "fuel_code_40": bundle.scenario.fuel_code_40.copy(),
                    "valid_domain_mask": valid_100m.copy(),
                    "canopy_cover_pct": bundle.scenario.canopy_cover_pct.copy() if bundle.scenario.canopy_cover_pct is not None else None,
                    "weather_issue": bundle.weather_issue,
                    "weather_issue_raw_wd": bundle.weather_issue_raw_wd.copy(),
                    "temperature_c": bundle.temperature_c.copy() if bundle.temperature_c is not None else None,
                    "precipitation_24h_mm": bundle.precipitation_24h_mm.copy() if bundle.precipitation_24h_mm is not None else None,
                    "frp_w_m2": bundle.frp_w_m2.copy(),
                    "model_transform": list(bundle.model_transform_tuple),
                    "model_bounds_5070": list(bundle.model_bounds_5070),
                    "model_bounds_wgs84": bundle.model_bounds_wgs84,
                    "grid_north_offset_deg": bundle.grid_north_offset_deg,
                    "environment_dict": bundle.environment_dict,
                },
                "_eval_cache": None,
                "_phys_arrival_present": phys_arrival is not None,
            }
            with self._lock:
                self._results[forecast_id] = record
                self._cache[cache_key] = record
                while len(self._cache) > self._max_cache:
                    self._cache.popitem(last=False)
                entry["inference_duration_ms"] = round(inf_ms, 2)
                entry["total_duration_ms"] = round(total_ms, 2)
                entry["summary"] = summary
            self._set_stage(entry, "completed")
        except Exception as exc:
            msg = str(exc) if isinstance(exc, (ValueError, FileNotFoundError, HoldoutAccessError, InvalidIdentifierError)) else "Forecast execution failed."
            with self._lock:
                entry["error"] = {"code": "FORECAST_FAILED", "message": msg}
                entry["total_duration_ms"] = round((perf_counter() - t_total) * 1000.0, 2)
            self._set_stage(entry, "failed")

    def get_job(self, forecast_id: str, owner: str) -> dict[str, Any]:
        validate_forecast_id(forecast_id)
        with self._lock:
            entry = self._jobs.get(forecast_id)
            if entry is None or self._job_owners.get(forecast_id) != owner:
                raise KeyError("Unknown forecast identifier.")
            return self._public_job(entry)

    def cancel_job(self, forecast_id: str, owner: str) -> dict[str, Any]:
        validate_forecast_id(forecast_id)
        with self._lock:
            entry = self._jobs.get(forecast_id)
            if entry is None or self._job_owners.get(forecast_id) != owner:
                raise KeyError("Unknown forecast identifier.")
            if entry["status"] in ("completed", "failed", "cancelled"):
                return {
                    **self._public_job(entry),
                    "cancel_note": f"Job already reached terminal state '{entry['status']}'.",
                }
            self._cancel_flags.add(forecast_id)
            entry["cancel_requested"] = True
            if entry["stage"] == "running_inference":
                entry["cancel_note"] = (
                    "Cancellation requested; active PyTorch/Numba kernel cannot be interrupted mid-execution. Result will be discarded on exit."
                )
            else:
                entry["cancel_note"] = "Cancellation requested; job will abort before next stage."
            entry["updated_at_utc"] = _utc_now()
            return self._public_job(entry)

    def get_frames(self, forecast_id: str, owner: str) -> dict[str, Any]:
        validate_forecast_id(forecast_id)
        with self._lock:
            entry = self._jobs.get(forecast_id)
            if entry is None or self._job_owners.get(forecast_id) != owner:
                raise KeyError("Unknown forecast identifier.")
            if entry["status"] != "completed":
                raise RuntimeError(f"Forecast is not completed (current stage: {entry['stage']}).")
            record = self._results.get(forecast_id)
            if record is None:
                raise KeyError("Forecast result expired from bounded memory cache.")
            return {
                "forecast_id": forecast_id,
                "incident_id": record["incident_id"],
                "issue_time_utc": record["issue_time_utc"],
                "model_id": record["model_id"],
                "model_version": record["model_version"],
                "weather_forcing_mode": record["weather_forcing_mode"],
                "is_causal_weather": record["is_causal_weather"],
                "is_cached": record["is_cached"],
                "cached_from_forecast_id": record.get("cached_from_forecast_id"),
                "spatial": record["summary"]["spatial"],
                "frames": record["frames"],
                "warnings": record["summary"]["warnings"],
                "limitations": record["summary"]["limitations"],
            }

    def get_evaluation(self, forecast_id: str, owner: str) -> dict[str, Any]:
        validate_forecast_id(forecast_id)
        with self._lock:
            entry = self._jobs.get(forecast_id)
            if entry is None or self._job_owners.get(forecast_id) != owner:
                raise KeyError("Unknown forecast identifier.")
            if entry["status"] != "completed":
                raise RuntimeError(f"Forecast is not completed (current stage: {entry['stage']}).")
            record = self._results.get(forecast_id)
            if record is None:
                raise KeyError("Forecast result expired from bounded memory cache.")
            if record.get("_eval_cache") is not None:
                return record["_eval_cache"]
        rec = self.catalogue.get_incident(record["incident_id"])
        # Architecturally isolated post-forecast evaluation call
        eval_payload = evaluate_completed_forecast(
            self.repo_root,
            record,
            model_exposure=rec["model_exposure"],
        )
        with self._lock:
            if forecast_id in self._results:
                self._results[forecast_id]["_eval_cache"] = eval_payload
        return eval_payload

    # ---------- Validated CONTAIN Handover (Phase 10.4 interface) ----------

    def create_contain_handover(
        self, forecast_id: str, owner: str, *, frame_index: int = 0
    ) -> dict[str, Any]:
        """Build a strict, ground-truth-free handover reference for Phase 10.4 CONTAIN."""
        validate_forecast_id(forecast_id)
        with self._lock:
            entry = self._jobs.get(forecast_id)
            if entry is None or self._job_owners.get(forecast_id) != owner:
                raise KeyError("Unknown forecast identifier.")
            if entry["status"] != "completed":
                raise RuntimeError(f"Forecast is not completed (current stage: {entry['stage']}).")
            record = self._results.get(forecast_id)
            if record is None:
                raise KeyError("Forecast result expired from bounded memory cache.")
            frames = record["frames"]
            if frame_index < 0 or frame_index >= len(frames):
                raise ValueError(f"frame_index {frame_index} out of range (0..{len(frames) - 1}).")
            selected_frame = frames[frame_index]
            hb = record["_handover_bundle"]
            summary = record["summary"]

            if frame_index == 0:
                state_mask = record["_initial_mask_100m"].copy()
                state_semantics = "observed_initial_state"
            else:
                h_target = selected_frame["horizon_hours"]
                match = [m for h, _, m in record["_predicted_masks_100m"] if h == h_target]
                if not match:
                    raise ValueError("Selected frame mask unavailable.")
                state_mask = match[0].copy()
                state_semantics = "simulated_predicted_state"

            handover_id = "ho-" + uuid4().hex[:16]
            warnings = list(summary["warnings"])
            if frame_index > 0:
                warnings.append(
                    f"Handover carries simulated predicted state at +{selected_frame['horizon_hours']} h — NOT a measured observation."
                )
            if not record["is_causal_weather"]:
                warnings.append(
                    "Forecast used retrospective historical weather (non-causal). Do NOT treat this handover as operational-style causal replay."
                )

            public_payload = {
                "contract_version": "react_contain_handover_v1",
                "handover_id": handover_id,
                "forecast_id": forecast_id,
                "incident_id": record["incident_id"],
                "display_name": summary["display_name"],
                "dataset_source": "PyroStack",
                "forecast_origin_utc": record["issue_time_utc"],
                "selected_checkpoint_index": record["checkpoint_index"],
                "selected_frame_index": frame_index,
                "selected_horizon_hours": selected_frame["horizon_hours"],
                "selected_frame_timestamp_utc": selected_frame["target_time_utc"],
                "state_semantics": state_semantics,
                "state_affected_area_km2": selected_frame["cumulative_burned_area_km2"],
                "state_affected_cells_100m": selected_frame["cumulative_burned_cells_100m"],
                "active_burning_available": False,
                "active_burning_state": None,
                "grid_dimensions": [64, 64],
                "crs": "EPSG:5070",
                "transform": hb["model_transform"],
                "bounds_5070": hb["model_bounds_5070"],
                "bounds_wgs84": hb["model_bounds_wgs84"],
                "cell_resolution_m": 100.0,
                "grid_north_offset_deg": round(hb["grid_north_offset_deg"], 3),
                "valid_cell_count": int(hb["valid_domain_mask"].sum()),
                "terrain_fuel_available": True,
                "causal_weather_available": record["is_causal_weather"],
                "weather_forcing_mode": record["weather_forcing_mode"],
                "weather_causality": (
                    "causal_operational_style" if record["is_causal_weather"] else "retrospective_non_causal"
                ),
                "model_id": record["model_id"],
                "model_version": record["model_version"],
                "release_profile": "production_core_fireline",
                "release_archive_sha256": c.SHA,
                "valid_forecast_frames": [
                    {
                        "frame_index": f["frame_index"],
                        "horizon_hours": f["horizon_hours"],
                        "target_time_utc": f["target_time_utc"],
                        "state_semantics": f["state_semantics"],
                        "cumulative_burned_area_km2": f["cumulative_burned_area_km2"],
                    }
                    for f in frames
                ],
                "output_semantics": "cumulative_and_newly_affected_area_only",
                "future_ground_truth_included": False,
                "retrospective_outcome_derived": False,
                "phase_10_4_ready": True,
                "data_provenance": summary["provenance"],
                "warnings": warnings,
                "created_at_utc": _utc_now(),
            }

            server_record = {
                "public": public_payload,
                # Server-side references strictly for Phase 10.4 CONTAIN consumption (zero future labels!)
                "_state_mask_100m": state_mask,
                "_environment_dict": hb["environment_dict"],
                "_valid_mask_100m": hb["valid_domain_mask"],
                "_elevation_m": hb["elevation_m"],
                "_slope_deg": hb["slope_deg"],
                "_aspect_deg": hb["aspect_deg"],
                "_fuel_code_40": hb["fuel_code_40"],
                "_canopy_cover_pct": hb["canopy_cover_pct"],
                "_weather_issue": hb["weather_issue"],
                "_weather_issue_raw_wd": hb["weather_issue_raw_wd"],
                "_temperature_c": hb["temperature_c"],
                "_precipitation_24h_mm": hb["precipitation_24h_mm"],
                "_frp_w_m2": hb["frp_w_m2"],
                "_model_transform": tuple(hb["model_transform"]),
                "_model_bounds_5070": tuple(hb["model_bounds_5070"]),
                "_model_bounds_wgs84": list(hb["model_bounds_wgs84"]),
                "_grid_north_offset_deg": float(hb["grid_north_offset_deg"]),
            }
            self._handovers[handover_id] = server_record
            self._handover_owners[handover_id] = owner
            while len(self._handovers) > self._max_handovers:
                old_h, _ = self._handovers.popitem(last=False)
                self._handover_owners.pop(old_h, None)
            return public_payload

    def get_handover(self, handover_id: str, owner: str) -> dict[str, Any]:
        validate_handover_id(handover_id)
        with self._lock:
            rec = self._handovers.get(handover_id)
            if rec is None or self._handover_owners.get(handover_id) != owner:
                raise KeyError("Unknown handover reference.")
            return dict(rec["public"])

    def get_handover_context(self, handover_id: str, owner: str) -> HistoricalContainHandoverContext:
        """Public validated read-only handover interface for Phase 10.4 CONTAIN consumers."""
        validate_handover_id(handover_id)
        with self._lock:
            rec = self._handovers.get(handover_id)
            if rec is None or self._handover_owners.get(handover_id) != owner:
                raise KeyError("Unknown handover reference.")
            return HistoricalContainHandoverContext(
                public_metadata=dict(rec["public"]),
                state_mask_100m=rec["_state_mask_100m"].copy(),
                valid_mask_100m=rec["_valid_mask_100m"].copy(),
                elevation_m=rec["_elevation_m"].copy(),
                slope_deg=rec["_slope_deg"].copy(),
                aspect_deg=rec["_aspect_deg"].copy(),
                fuel_code_40=rec["_fuel_code_40"].copy(),
                canopy_cover_pct=(
                    rec["_canopy_cover_pct"].copy() if rec["_canopy_cover_pct"] is not None else None
                ),
                weather_issue=rec["_weather_issue"],
                weather_issue_raw_wd=rec["_weather_issue_raw_wd"].copy(),
                temperature_c=(
                    rec["_temperature_c"].copy() if rec["_temperature_c"] is not None else None
                ),
                precipitation_24h_mm=(
                    rec["_precipitation_24h_mm"].copy()
                    if rec["_precipitation_24h_mm"] is not None
                    else None
                ),
                frp_w_m2=rec["_frp_w_m2"].copy(),
                model_transform=rec["_model_transform"],
                model_bounds_5070=rec["_model_bounds_5070"],
                model_bounds_wgs84=list(rec["_model_bounds_wgs84"]),
                grid_north_offset_deg=rec["_grid_north_offset_deg"],
                environment_dict=rec["_environment_dict"],
            )

    def register_socket(self, forecast_id: str, ws: Any) -> None:
        with self._lock:
            self._sockets.setdefault(forecast_id, set()).add(ws)

    def unregister_socket(self, forecast_id: str, ws: Any) -> None:
        with self._lock:
            ss = self._sockets.get(forecast_id)
            if ss is not None:
                ss.discard(ws)
