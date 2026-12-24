"""Additive FastAPI router for Phase 10.2 real-world geospatial PREVENT analysis."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from fireline.demo_scenario import get_unified_demo_scenario

from .acquisition import DataAcquisitionError
from .cache import describe_cached_region
from .pipeline import run_region_analysis
from .spec import (
    DEFAULT_GRID_DIM,
    DEFAULT_KELLY_BBOX,
    DEFAULT_KELLY_CENTER,
    DEFAULT_KELLY_REGION_NAME,
    DEFAULT_MUDUMALAI_BBOX,
    DEFAULT_MUDUMALAI_CENTER,
    DEFAULT_REGION_NAME,
    DEFAULT_SPINUP_DAYS,
    IGNITION_PROBABILITY_MESSAGE,
    INDIA_COMPATIBILITY_NOTICE,
    LEGACY_MODEL_ID,
    MAX_AREA_KM2,
    MAX_ASPECT_RATIO,
    MAX_GRID_DIM,
    MAX_SPINUP_DAYS,
    MIN_GRID_DIM,
    MIN_SIDE_KM,
    MODEL_ID,
    SUPPORTED_HORIZONS_HOURS,
    RegionAnalyzeRequest,
    RegionValidateRequest,
    compute_grid_geometry,
    get_feature_compatibility_matrix,
)
from .cffdrs import EFFIS_BREAKPOINTS, EFFIS_SPEC_ID, effis_legend

router = APIRouter(prefix="/api/v1/prevent/region", tags=["prevent-geospatial"])

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="prevent-geo")
_lock = Lock()
_jobs: dict[str, dict[str, Any]] = {}
_results: dict[str, dict[str, Any]] = {}
_layers: dict[str, dict[str, Any]] = {}
_MAX_STORED_RESULTS = 24
_MAX_ACTIVE_JOBS = 16


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _store_result(analysis_id: str, result: dict[str, Any], layers: dict[str, Any]) -> None:
    with _lock:
        _results[analysis_id] = result
        _layers[analysis_id] = layers
        if len(_results) > _MAX_STORED_RESULTS:
            oldest = next(iter(_results))
            _results.pop(oldest, None)
            _layers.pop(oldest, None)


@router.get("/default")
def get_default_region() -> dict[str, Any]:
    """Return canonical unified Kelly Fire default replay config (+ Mudumalai secondary preset)."""
    unified = get_unified_demo_scenario()
    kelly_bbox = unified["bbox_wgs84"]
    prefire_date = unified["prevent_prefire_date"]
    spinup = unified["prevent_spinup_days"]
    geom = compute_grid_geometry(kelly_bbox, DEFAULT_GRID_DIM)
    cache_info = describe_cached_region(
        kelly_bbox,
        DEFAULT_GRID_DIM,
        analysis_date=prefire_date,
        spinup_days=spinup,
    )
    mudumalai_cache = describe_cached_region(DEFAULT_MUDUMALAI_BBOX, DEFAULT_GRID_DIM)
    return {
        "scenario_id": unified["scenario_id"],
        "region_name": DEFAULT_KELLY_REGION_NAME,
        "label": unified["label"],
        "center_wgs84": unified["center_wgs84"],
        "bbox_wgs84": kelly_bbox,
        "bbox_convention": "[west, south, east, north] in WGS84",
        "is_official_boundary": False,
        "is_historical_replay": True,
        "analysis_date": prefire_date,
        "boundary_note": "Shared verified Kelly Fire WGS84 BBOX matching REACT Satellite default_scenario.json (PyroStack CA4185912384020230815).",
        "geometry": geom,
        "model_id": MODEL_ID,
        "legacy_model_id": LEGACY_MODEL_ID,
        "classification_spec": EFFIS_SPEC_ID,
        "classification_breakpoints": {k: list(v) for k, v in EFFIS_BREAKPOINTS.items()},
        "fwi_legend": effis_legend("fwi"),
        "supported_horizons_hours": list(SUPPORTED_HORIZONS_HOURS),
        "default_spinup_days": spinup,
        "max_spinup_days": MAX_SPINUP_DAYS,
        "ignition_probability": None,
        "ignition_probability_availability": "unavailable",
        "ignition_probability_message": IGNITION_PROBABILITY_MESSAGE,
        "limits": {
            "min_side_km": MIN_SIDE_KM,
            "max_area_km2": MAX_AREA_KM2,
            "max_aspect_ratio": MAX_ASPECT_RATIO,
            "min_grid_dim": MIN_GRID_DIM,
            "max_grid_dim": MAX_GRID_DIM,
            "default_grid_dim": DEFAULT_GRID_DIM,
        },
        "cache": cache_info,
        "unified_scenario": unified,
        "secondary_presets": unified["secondary_presets"],
        "mudumalai_preset": {
            "region_name": DEFAULT_REGION_NAME,
            "center_wgs84": list(DEFAULT_MUDUMALAI_CENTER),
            "bbox_wgs84": list(DEFAULT_MUDUMALAI_BBOX),
            "cache": mudumalai_cache,
        },
        "compatibility_status": "physics_based_effis_thresholds_historical_reanalysis",
        "compatibility_notice": INDIA_COMPATIBILITY_NOTICE,
        "feature_compatibility": get_feature_compatibility_matrix(),
    }


@router.post("/validate")
def post_validate_region(body: RegionValidateRequest) -> dict[str, Any]:
    """Validate a user-supplied WGS84 BBOX and return projected UTM metric grid metadata."""
    try:
        geom = compute_grid_geometry(body.bbox, grid_size=body.grid_size or DEFAULT_GRID_DIM)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    cache_info = describe_cached_region(geom["bbox_wgs84"], geom["grid_height"])
    return {
        "valid": True,
        "geometry": geom,
        "cache": cache_info,
    }


@router.post("/analyze")
def post_analyze_region(body: RegionAnalyzeRequest):
    """Execute real-world geospatial PREVENT pipeline for a user-defined WGS84 BBOX."""
    try:
        geom = compute_grid_geometry(body.bbox, grid_size=body.grid_size or DEFAULT_GRID_DIM)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if body.sync:
        try:
            result, layers = run_region_analysis(
                geom["bbox_wgs84"],
                grid_size=geom["grid_height"],
                horizon_hours=body.horizon_hours,
                analysis_date=body.analysis_date,
                spinup_days=body.spinup_days,
                include_sentinel_context=body.include_sentinel_context,
                include_legacy_relative=body.include_legacy_relative,
                force_recompute_inference=body.force_recompute_inference,
                offline_only=body.offline_only,
            )
            _store_result(result["analysis_id"], result, layers)
            return result
        except DataAcquisitionError as exc:
            raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)}) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail={"code": "CACHE_MISS_OFFLINE", "message": str(exc)}) from exc

    with _lock:
        active = sum(1 for j in _jobs.values() if j["status"] in ("queued", "running"))
        if active >= _MAX_ACTIVE_JOBS:
            raise HTTPException(status_code=429, detail="Too many concurrent geospatial analyses; please wait.")
        job_id = "pjob-" + uuid4().hex[:12]
        entry: dict[str, Any] = {
            "job_id": job_id,
            "status": "queued",
            "stage": "validating",
            "bbox_wgs84": geom["bbox_wgs84"],
            "horizon_hours": body.horizon_hours,
            "analysis_date": body.analysis_date,
            "spinup_days": body.spinup_days,
            "created_at_utc": _utc_now(),
            "updated_at_utc": _utc_now(),
            "analysis_id": None,
            "error": None,
        }
        _jobs[job_id] = entry

    def execute() -> None:
        with _lock:
            entry["status"] = "running"
            entry["updated_at_utc"] = _utc_now()

        def set_stage(st: str) -> None:
            with _lock:
                entry["stage"] = st
                entry["updated_at_utc"] = _utc_now()

        try:
            result, layers = run_region_analysis(
                geom["bbox_wgs84"],
                grid_size=geom["grid_height"],
                horizon_hours=body.horizon_hours,
                analysis_date=body.analysis_date,
                spinup_days=body.spinup_days,
                include_sentinel_context=body.include_sentinel_context,
                include_legacy_relative=body.include_legacy_relative,
                force_recompute_inference=body.force_recompute_inference,
                offline_only=body.offline_only,
                on_stage=set_stage,
            )
            _store_result(result["analysis_id"], result, layers)
            with _lock:
                entry["status"] = "succeeded"
                entry["stage"] = "succeeded"
                entry["analysis_id"] = result["analysis_id"]
                entry["data_origin"] = result["data_origin"]
                entry["timings_ms"] = result["timings_ms"]
                entry["updated_at_utc"] = _utc_now()
        except DataAcquisitionError as exc:
            with _lock:
                entry["status"] = "failed"
                entry["stage"] = "failed"
                entry["error"] = {"code": exc.code, "message": str(exc)}
                entry["updated_at_utc"] = _utc_now()
        except FileNotFoundError as exc:
            with _lock:
                entry["status"] = "failed"
                entry["stage"] = "failed"
                entry["error"] = {"code": "CACHE_MISS_OFFLINE", "message": str(exc)}
                entry["updated_at_utc"] = _utc_now()
        except Exception as exc:
            with _lock:
                entry["status"] = "failed"
                entry["stage"] = "failed"
                entry["error"] = {"code": "ANALYSIS_FAILED", "message": str(exc)}
                entry["updated_at_utc"] = _utc_now()

    _executor.submit(execute)
    return JSONResponse(status_code=202, content=dict(entry))


@router.get("/jobs/{job_id}")
def get_region_job(job_id: str) -> dict[str, Any]:
    with _lock:
        entry = _jobs.get(job_id)
        if entry is None:
            raise HTTPException(status_code=404, detail=f"Unknown geospatial PREVENT job: {job_id}")
        return dict(entry)


@router.get("/results/{analysis_id}")
def get_region_result(analysis_id: str) -> dict[str, Any]:
    with _lock:
        res = _results.get(analysis_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Unknown analysis_id: {analysis_id}")
    return res


@router.get("/results/{analysis_id}/layers")
def get_region_layers(analysis_id: str) -> dict[str, Any]:
    with _lock:
        lay = _layers.get(analysis_id)
    if lay is None:
        raise HTTPException(status_code=404, detail=f"Unknown analysis_id layers: {analysis_id}")
    return lay
