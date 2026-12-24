"""Satellite-driven geographical REACT orchestration service.

Connects:
    BBOX + date -> causal Sentinel-2 L2A acquisition -> extracted Pyro Gaurd
    SegFormer-B0 v1.1 active-fire detection -> conservative 20 m -> 100 m handover ->
    validated environmental inputs -> compatible REACT forecasting -> EPSG:3857 overlays ->
    validated CONTAIN handover public interface.
"""

from __future__ import annotations

import asyncio
import json
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine

from fireline.detection import ActiveFireDetector, DetectionOutput, DetectionStatus
from fireline.integration import contracts as c
from fireline.integration.scenario import layer as to_json_layer
from fireline.predictive.inputs import HOURS, engines
from fireline.react.benchmark import grid_north_offset
from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
from fireline.react_historical.geospatial import (
    bounds_to_geojson_polygon_4326,
    build_wind_vectors_geojson,
    colorize_canopy,
    colorize_elevation,
    colorize_entropy,
    colorize_fuel_group,
    colorize_mask,
    colorize_probability,
    colorize_slope,
    warp_rgba_to_leaflet,
)

from .acquisition import (
    S2_BAND_NAMES,
    SatelliteAcquisitionError,
    acquire_scene_subset,
    compute_satellite_bbox_geometry,
    find_cached_scene_metadata,
    list_local_demo_scenes,
    search_sentinel2_scenes,
)
from .compatibility import (
    BLOCKED_ENGINES,
    ENGINE_COMPATIBILITY_META,
    aggregate_active_fire_to_model_grid,
    build_model_window_spec,
    evaluate_engine_compatibility,
)
from .env_provider import (
    fetch_causal_weather_for_window,
    fetch_global_terrain_and_provisional_fuel,
    try_match_conus_static_fbfm40,
)
from .overlays import (
    DEFAULT_OVERLAY_OPACITY,
    build_detection_overlays,
    build_native_comparison_artifacts,
    composite_annotated_rgb_png,
)
from .schemas import SatelliteDetectRequest, SatelliteForecastRequest, SatelliteSearchRequest

DETECT_STAGE_LABELS = {
    "queued": "Queued satellite detection",
    "searching_imagery": "Searching Sentinel-2 imagery",
    "acquiring_imagery": "Retrieving 6-band spectral imagery & SCL",
    "preparing_spectral_inputs": "Preparing spectral inputs",
    "running_detection": "Running active-fire detection model",
    "validating_detected_fire": "Validating detections & building map overlays",
    "completed": "Completed",
    "failed": "Failed",
}

FORECAST_STAGE_LABELS = {
    "queued": "Queued spread forecast",
    "acquiring_environment": "Acquiring environmental inputs",
    "checking_compatibility": "Checking forecasting compatibility",
    "running_forecast": "Running wildfire spread forecasting",
    "processing_geospatial": "Processing geographical forecast outputs",
    "completed": "Completed",
    "failed": "Failed",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _grid_stats(arr: np.ndarray, mask: np.ndarray | None = None) -> dict[str, float | None]:
    sel = arr[mask] if mask is not None else arr
    fin = sel[np.isfinite(sel)]
    if fin.size == 0:
        return {"mean": None, "min": None, "max": None}
    return {"mean": round(float(fin.mean()), 2), "min": round(float(fin.min()), 2), "max": round(float(fin.max()), 2)}


@dataclass(frozen=True)
class SatelliteContainHandoverContext:
    """Validated public server-side handover object for Phase 10.4 CONTAIN consumers."""

    public_metadata: dict[str, Any]
    state_mask_100m: np.ndarray
    valid_mask_100m: np.ndarray
    burnable_mask_100m: np.ndarray
    elevation_m: np.ndarray
    slope_deg: np.ndarray
    aspect_deg: np.ndarray
    fuel_code_40: np.ndarray
    canopy_cover_pct: np.ndarray
    weather_issue: WeatherState
    environment_dict: dict[str, Any]


class SatelliteReactService:
    """Thread-safe service coordinating satellite wildfire detection and REACT spread forecasting."""

    def __init__(
        self,
        pipeline,
        repo_root: Path | None = None,
        *,
        cache_dir: Path | None = None,
        max_workers: int = 2,
        max_records: int = 24,
        detection_device: str | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.repo_root = (repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.cache_dir = cache_dir or (self.repo_root / "artifacts" / "react_satellite_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._detection_device = detection_device or "cpu"
        self._detector: ActiveFireDetector | None = None
        self._detector_lock = Lock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="react-sat")
        self._lock = Lock()
        self._max_records = max_records
        self._event_loop: asyncio.AbstractEventLoop | None = None

        self._search_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._detect_jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._detections: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._forecast_jobs: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._forecasts: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._handovers: OrderedDict[str, SatelliteContainHandoverContext] = OrderedDict()
        self._owners: dict[str, str] = {}
        self._sockets: dict[str, set[Any]] = {}

    def close(self) -> None:
        with self._lock:
            self._sockets.clear()
        self._executor.shutdown(wait=True)

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._event_loop = loop

    def _get_detector(self) -> ActiveFireDetector:
        with self._detector_lock:
            if self._detector is None:
                self._detector = ActiveFireDetector(
                    repo_root=self.repo_root,
                    device=self._detection_device,
                )
            return self._detector

    def _evict_lru(self, store: OrderedDict[str, Any]) -> None:
        while len(store) > self._max_records:
            old_k, _ = store.popitem(last=False)
            self._owners.pop(old_k, None)

    def _notify(self, job_id: str, payload: dict[str, Any]) -> None:
        loop = self._event_loop
        if loop is None:
            return
        with self._lock:
            targets = list(self._sockets.get(job_id, ()))
        if not targets:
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
                    ss = self._sockets.get(job_id)
                    if ss:
                        for ws in dead:
                            ss.discard(ws)

        try:
            asyncio.run_coroutine_threadsafe(_send(), loop)
        except Exception:
            pass

    def register_socket(self, job_id: str, ws: Any) -> None:
        with self._lock:
            self._sockets.setdefault(job_id, set()).add(ws)

    def unregister_socket(self, job_id: str, ws: Any) -> None:
        with self._lock:
            ss = self._sockets.get(job_id)
            if ss:
                ss.discard(ws)
                if not ss:
                    self._sockets.pop(job_id, None)

    # ---------- Capabilities ----------

    def default_scenario(self) -> dict[str, Any]:
        path = Path(__file__).resolve().parent / "default_scenario.json"
        if not path.is_file():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        data["source_imagery_cached"] = bool(
            find_cached_scene_metadata(
                self.cache_dir,
                data["bbox"],
                data["satellite_product_id"],
                bool(data.get("pb04_offset_applied", True)),
            )
            is not None
        )
        return data

    def capabilities(self) -> dict[str, Any]:
        from fireline.detection import load_manifest

        mf = load_manifest()
        return {
            "contract_version": "react_satellite_v1",
            "default_scenario": self.default_scenario(),
            "detection_model": {
                "manifest_id": mf.manifest_id,
                "model_name": mf.model_name,
                "experiment_name": mf.experiment_name,
                "checkpoint_sha256": mf.checkpoint_sha256,
                "output_semantics": "active_fire_binary_segmentation",
                "bands": list(S2_BAND_NAMES),
                "native_resolution_m": [20.0, 20.0],
                "patch_size": mf.input_spec["patch_size"],
                "operating_threshold": mf.postprocessing["operating_threshold"],
                "low_conf_threshold": mf.postprocessing["low_conf_threshold"],
                "temperature": mf.postprocessing["temperature"],
                "provenance": mf.raw["provenance"],
                "limitations": mf.raw["limitations"],
                "device": self._detection_device,
            },
            "satellite_acquisition": {
                "stac_collection": "sentinel-2-l2a",
                "provider": "Element84 Earth Search STAC (AWS Open Data COGs)",
                "temporal_causality_enforced": True,
                "l1c_note": "Element84 sentinel-2-l1c points to requester-pays s3:// JP2; offline L1C GeoTIFF stacks remain supported.",
                "pb04_offset_handling": "Subtracts +1000 DN offset on valid pixels for processing baseline >= 04.00.",
                "cloud_masking": "Sen2Cor SCL classes {0,3,8,9,10,11} masked unobservable; class 1 (saturated) kept observable.",
            },
            "bbox_constraints": {
                "min_side_km": 0.5,
                "max_area_km2": 900.0,
                "max_aspect_ratio": 6.0,
                "react_model_window_km": [6.4, 6.4],
                "react_model_grid": [64, 64],
                "react_model_res_m": 100.0,
            },
            "forecast_engines": list(ENGINE_COMPATIBILITY_META.values()),
            "blocked_engines": BLOCKED_ENGINES,
            "local_demo_scenes": [
                {k: v for k, v in s.items() if k != "tif_path"}
                for s in list_local_demo_scenes()
            ],
            "disclaimer": (
                "Experimental satellite-initialized research workflow. Active-fire masks are NOT complete cumulative "
                "burn scars, and historical REACT accuracy metrics do NOT apply to this end-to-end pipeline."
            ),
        }

    # ---------- Scene Search ----------

    def search_scenes(self, req: SatelliteSearchRequest) -> dict[str, Any]:
        if req.offline_only:
            geom = compute_satellite_bbox_geometry(req.bbox)
            local = [
                {k: v for k, v in s.items() if k != "tif_path"}
                for s in list_local_demo_scenes()
            ]
            cached_scenes = []
            ds = self.default_scenario()
            for entry in ds.get("documented_sentinel2_dates", []):
                cm = find_cached_scene_metadata(self.cache_dir, req.bbox, entry["scene_id"], True)
                if cm is not None and cm.get("acquisition_date", "") <= req.requested_date:
                    cached_scenes.append(cm)
            return {
                "geometry": geom,
                "requested_date": req.requested_date,
                "offline_only": True,
                "temporal_causality_enforced": True,
                "availability_status": "cached_source_available" if cached_scenes else "offline_local_only",
                "availability_message": (
                    f"{len(cached_scenes)} cached raw Sentinel-2 L2A scene(s) available locally (live inference will run)."
                    if cached_scenes
                    else "Offline mode enabled; showing read-only local Sentinel-2 subsets only."
                ),
                "recommended_scene_id": cached_scenes[0]["scene_id"] if cached_scenes else None,
                "scenes": cached_scenes,
                "local_demo_scenes": local,
            }
        res = search_sentinel2_scenes(
            bbox=req.bbox,
            requested_date=req.requested_date,
            lookback_days=req.lookback_days,
            max_cloud_cover_pct=req.max_cloud_cover_pct,
            limit=req.limit,
            collection=req.collection,
            cache_dir=self.cache_dir,
        )
        # Store raw scene lookup privately for subsequent acquisition (strip private hrefs from API output).
        with self._lock:
            for sc in res["scenes"]:
                key = f"{sc['scene_id']}|{','.join(f'{x:.4f}' for x in res['geometry']['bbox_wgs84'])}"
                self._search_cache[key] = sc
                self._search_cache.move_to_end(key)
            while len(self._search_cache) > 128:
                self._search_cache.popitem(last=False)
        clean_res = dict(res)
        clean_res["scenes"] = [{k: v for k, v in sc.items() if not k.startswith("_")} for sc in res["scenes"]]
        clean_res["local_demo_scenes"] = [
            {k: v for k, v in s.items() if k != "tif_path"}
            for s in list_local_demo_scenes()
        ]
        return clean_res

    def _find_cached_stac_scene(self, scene_id: str, bbox: list[float]) -> dict[str, Any] | None:
        geom = compute_satellite_bbox_geometry(bbox)
        key = f"{scene_id}|{','.join(f'{x:.4f}' for x in geom['bbox_wgs84'])}"
        with self._lock:
            sc = self._search_cache.get(key)
            if sc is not None:
                return sc
            for item in reversed(self._search_cache.values()):
                if item.get("scene_id") == scene_id:
                    return item
        return None

    # ---------- Detection Execution ----------

    def submit_detection(self, req: SatelliteDetectRequest, owner: str) -> dict[str, Any]:
        # Validate BBOX immediately before queueing
        compute_satellite_bbox_geometry(req.bbox)
        det_id = "det-" + uuid4().hex[:16]
        job = {
            "detection_id": det_id,
            "status": "queued",
            "stage_label": DETECT_STAGE_LABELS["queued"],
            "created_at_utc": _utc_now(),
            "updated_at_utc": _utc_now(),
            "requested_date": req.requested_date,
            "bbox_wgs84": req.bbox,
            "error": None,
            "inference_duration_ms": None,
        }
        with self._lock:
            self._detect_jobs[det_id] = job
            self._owners[det_id] = owner
            self._evict_lru(self._detect_jobs)

        if req.sync:
            self._execute_detection(det_id, req, owner)
            return self.get_detection_job(det_id, owner)
        self._executor.submit(self._execute_detection, det_id, req, owner)
        return dict(job)

    def _set_detect_stage(self, det_id: str, status: str, **extra: Any) -> None:
        with self._lock:
            job = self._detect_jobs.get(det_id)
            if job is None:
                return
            job["status"] = status
            job["stage_label"] = DETECT_STAGE_LABELS.get(status, status)
            job["updated_at_utc"] = _utc_now()
            job.update(extra)
            snap = dict(job)
        self._notify(det_id, snap)

    def _execute_detection(self, det_id: str, req: SatelliteDetectRequest, owner: str) -> None:
        try:
            if req.local_scene_id:
                self._set_detect_stage(det_id, "acquiring_imagery")
                local_matches = [s for s in list_local_demo_scenes() if s["local_scene_id"] == req.local_scene_id]
                if not local_matches:
                    raise FileNotFoundError(f"Unknown local demo scene: {req.local_scene_id}")
                ls = local_matches[0]
                tif_path = Path(ls["tif_path"])
                scl_path = None
                scene_meta = {
                    "scene_id": ls["stac_id"],
                    "collection": "sentinel-2-l2a (local read-only cache)",
                    "product": "Sentinel-2 L2A 6-band GeoTIFF (read-only)",
                    "acquisition_timestamp_utc": ls["acquisition_timestamp_utc"],
                    "acquisition_date": str(ls["acquisition_timestamp_utc"])[:10] if ls["acquisition_timestamp_utc"] else req.requested_date,
                    "requested_date": req.requested_date,
                    "is_exact_date": str(ls["acquisition_timestamp_utc"])[:10] == req.requested_date if ls["acquisition_timestamp_utc"] else False,
                    "observation_age_days": 0,
                    "cloud_cover_pct": ls["cloud_cover_pct"],
                    "bbox_coverage_fraction": 1.0,
                    "available_bands": list(S2_BAND_NAMES),
                    "missing_required_bands": [],
                    "has_scl": False,
                    "processing_baseline": ls["processing_baseline"],
                    "pb04_offset_applied": ls["pb04_offset_applied"],
                    "is_cached": True,
                    "source_provider": ls["source_note"],
                }
                bbox_for_geom = ls["bbox_wgs84"] or req.bbox
                with rasterio.open(tif_path) as src:
                    arr = src.read()
                    crs_str = src.crs.to_string()
                    tr = src.transform
                    scl = None
                    bbox_geom = {
                        "bbox_wgs84": bbox_for_geom,
                        "center_wgs84": [
                            round(0.5 * (bbox_for_geom[1] + bbox_for_geom[3]), 6),
                            round(0.5 * (bbox_for_geom[0] + bbox_for_geom[2]), 6),
                        ],
                        "projected_crs": crs_str,
                        "projected_bounds": [float(src.bounds.left), float(src.bounds.bottom), float(src.bounds.right), float(src.bounds.top)],
                        "width_m": round(abs(tr.a) * src.width, 1),
                        "height_m": round(abs(tr.e) * src.height, 1),
                        "width_km": round(abs(tr.a) * src.width / 1000.0, 2),
                        "height_km": round(abs(tr.e) * src.height / 1000.0, 2),
                        "area_km2": round(abs(tr.a * tr.e) * src.width * src.height / 1e6, 2),
                        "resolution_m": abs(float(tr.a)),
                        "grid_width": src.width,
                        "grid_height": src.height,
                        "exceeds_react_window": bool(abs(tr.a) * src.width > 6400.0 or abs(tr.e) * src.height > 6400.0),
                        "is_india_region": bool(6.0 <= 0.5 * (bbox_for_geom[1] + bbox_for_geom[3]) <= 37.5 and 68.0 <= 0.5 * (bbox_for_geom[0] + bbox_for_geom[2]) <= 97.5),
                        "is_conus_region": bool(24.0 <= 0.5 * (bbox_for_geom[1] + bbox_for_geom[3]) <= 50.0 and -126.0 <= 0.5 * (bbox_for_geom[0] + bbox_for_geom[2]) <= -66.0),
                    }
                from_cache = True
            else:
                scene_raw = self._find_cached_stac_scene(req.scene_id, req.bbox) if req.scene_id else None
                if scene_raw is None and req.scene_id:
                    scene_raw = find_cached_scene_metadata(
                        self.cache_dir, req.bbox, req.scene_id, req.apply_pb04_offset
                    )
                if scene_raw is None:
                    if req.offline_only:
                        raise SatelliteAcquisitionError(
                            "OFFLINE_SCENE_UNAVAILABLE",
                            "Scene not found in session cache with offline_only=true.",
                            404,
                        )
                    self._set_detect_stage(det_id, "searching_imagery")
                    sr = search_sentinel2_scenes(
                        bbox=req.bbox,
                        requested_date=req.requested_date,
                        lookback_days=req.lookback_days,
                        max_cloud_cover_pct=req.max_cloud_cover_pct,
                        collection="sentinel-2-l2a",
                        cache_dir=self.cache_dir,
                    )
                    if req.scene_id:
                        scene_raw = next((s for s in sr["scenes"] if s["scene_id"] == req.scene_id), None)
                    elif sr["recommended_scene_id"]:
                        scene_raw = next((s for s in sr["scenes"] if s["scene_id"] == sr["recommended_scene_id"]), None)
                    if scene_raw is None:
                        raise SatelliteAcquisitionError(
                            "NO_ELIGIBLE_IMAGERY",
                            sr["availability_message"],
                            404,
                        )

                self._set_detect_stage(det_id, "acquiring_imagery")
                acq = acquire_scene_subset(
                    bbox=req.bbox,
                    scene_meta=scene_raw,
                    cache_dir=self.cache_dir,
                    res_m=20.0,
                    apply_pb04_offset=req.apply_pb04_offset,
                    offline_only=req.offline_only,
                )
                tif_path = Path(acq["tif_path"])
                scl_path = Path(acq["scl_path"]) if acq.get("scl_path") else None
                bbox_geom = acq["geometry"]
                scene_meta = acq["scene"]
                scene_meta["pb04_offset_applied"] = acq["pb04_offset_applied"]
                scene_meta["is_cached"] = acq["from_cache"]
                from_cache = bool(acq["from_cache"])
                with rasterio.open(tif_path) as src:
                    arr = src.read()
                    crs_str = src.crs.to_string()
                    tr = src.transform
                scl = None
                if scl_path and scl_path.is_file():
                    with rasterio.open(scl_path) as s_src:
                        scl = s_src.read(1)

            self._set_detect_stage(det_id, "preparing_spectral_inputs")
            detector = self._get_detector()
            ref_dt = datetime.fromisoformat(f"{req.requested_date}T23:59:59+00:00")

            self._set_detect_stage(det_id, "running_detection")
            det_out: DetectionOutput = detector.detect_array(
                arr,
                source_path=str(tif_path),
                crs=crs_str,
                transform=tr,
                acquisition_timestamp_utc=scene_meta.get("acquisition_timestamp_utc"),
                scl=scl,
                product_label=scene_meta.get("product"),
                pb04_offset_applied=scene_meta.get("pb04_offset_applied"),
                threshold=req.threshold,
                min_observable_fraction=req.min_observable_fraction,
                reference_date_utc=ref_dt,
            )

            self._set_detect_stage(det_id, "validating_detected_fire")
            overlays = build_detection_overlays(
                arr6=arr,
                fire_mask=det_out.fire_mask,
                low_conf_mask=det_out.low_conf_mask,
                prob_map=det_out.probability_map,
                valid_mask=det_out.valid_mask,
                observable_mask=det_out.observable_mask,
                cloud_mask=det_out.cloud_mask,
                src_crs=crs_str,
                src_transform=det_out.transform,
                max_dim=640,
            )
            bbox_geojson = bounds_to_geojson_polygon_4326(
                bbox_geom["projected_bounds"],
                src_crs=crs_str,
                layer="selected_bbox",
            )

            # Default recommended forecast window centered on largest detected region (if any).
            default_window = None
            default_compat = None
            if det_out.status == DetectionStatus.FIRE_DETECTED and det_out.detected_regions:
                top_reg = det_out.detected_regions[0]
                if top_reg.centroid_lon is not None and top_reg.centroid_lat is not None:
                    win_crs = "EPSG:5070" if bbox_geom.get("is_conus_region") else crs_str
                    default_window = build_model_window_spec(
                        anchor_lon=top_reg.centroid_lon,
                        anchor_lat=top_reg.centroid_lat,
                        target_crs=win_crs,
                    )
                    default_window["extent_geojson"] = bounds_to_geojson_polygon_4326(
                        default_window["bounds_proj"],
                        src_crs=win_crs,
                        layer="react_model_window",
                    )

            # Build authentic native-CRS RGB & active-fire segmentation comparison artifacts.
            # Wrapped in try/except so any visualization failure never invalidates detection inference.
            viz_t0 = perf_counter()
            comparison_assets: dict[str, Any] | None = None
            comp_urls = {
                "comparison": f"/api/v1/react/satellite/detections/{det_id}/comparison",
                "original_rgb": f"/api/v1/react/satellite/detections/{det_id}/images/original-rgb.png",
                "fire_overlay": f"/api/v1/react/satellite/detections/{det_id}/images/fire-overlay.png",
                "annotated_rgb": f"/api/v1/react/satellite/detections/{det_id}/images/annotated-rgb.png",
            }
            comp_base = {
                "detection_id": det_id,
                "scene_id": scene_meta.get("scene_id"),
                "bbox_wgs84": bbox_geom["bbox_wgs84"],
                "acquisition_timestamp_utc": det_out.acquisition_timestamp_utc,
                "requested_date": req.requested_date,
                "platform": scene_meta.get("platform"),
                "product_type": scene_meta.get("product"),
                "collection": scene_meta.get("collection"),
                "rgb_bands": ["B04", "B03", "B02"],
                "native_rgb_resolution_m": [10.0, 10.0],
                "display_rgb_resolution_m": list(det_out.pixel_resolution_m) if det_out.pixel_resolution_m else [20.0, 20.0],
                "detection_resolution_m": list(det_out.pixel_resolution_m) if det_out.pixel_resolution_m else [20.0, 20.0],
                "rgb_resampling_note": (
                    "Source Sentinel-2 B02/B03/B04 are 10 m native; reused from the acquired 20 m "
                    "6-band detection stack (bilinear) for exact 1:1 alignment with the 20 m mask."
                ),
                "crs": crs_str,
                "transform": list(det_out.transform) if det_out.transform else None,
                "image_shape": [int(det_out.image_shape[0]), int(det_out.image_shape[1])],
                "observable_pixel_fraction": det_out.quality_indicators.get("observable_pixel_fraction"),
                "valid_pixel_fraction": det_out.quality_indicators.get("valid_pixel_fraction"),
                "local_scl_cloud_fraction": det_out.quality_indicators.get("cloud_fraction_scl"),
                "scene_cloud_cover_pct": scene_meta.get("cloud_cover_pct"),
                "bbox_coverage_fraction": scene_meta.get("bbox_coverage_fraction"),
                "partial_coverage": bool(
                    (scene_meta.get("bbox_coverage_fraction") is not None and scene_meta["bbox_coverage_fraction"] < 0.95)
                    or (det_out.quality_indicators.get("valid_pixel_fraction", 1.0) < 0.95)
                ),
                "total_fire_pixels": det_out.total_fire_pixels,
                "total_estimated_area_ha": det_out.total_estimated_area_ha,
                "detected_region_count": len(det_out.detected_regions),
                "detection_status": det_out.status.value,
                "model_id": det_out.model_id,
                "model_name": det_out.model_name,
                "checkpoint_sha256": det_out.checkpoint_sha256,
                "source_imagery_from_cache": from_cache,
                "prediction_is_cached": False,
                "radiometric_regime": det_out.radiometric_regime,
                "provider_boa_offset_applied": bool(scene_meta.get("provider_boa_offset_applied", False)),
                "local_pb04_offset_subtracted": bool(scene_meta.get("pb04_offset_applied", False)),
                "urls": comp_urls,
            }
            try:
                if arr.shape[0] < 3:
                    raise ValueError("Missing required Sentinel-2 RGB bands (B02/B03/B04).")
                rad_tag = (
                    "pboa1"
                    if scene_meta.get("provider_boa_offset_applied")
                    else f"lpb{int(bool(scene_meta.get('pb04_offset_applied')))}"
                )
                comparison_assets = build_native_comparison_artifacts(
                    arr6=arr,
                    valid_mask=det_out.valid_mask,
                    fire_mask=det_out.fire_mask,
                    cache_dir=self.cache_dir,
                    scene_id=str(scene_meta.get("scene_id") or "") or None,
                    bbox_wgs84=bbox_geom["bbox_wgs84"],
                    rad_tag=rad_tag,
                )
                comp_status = (
                    "insufficient_usable_imagery"
                    if det_out.status == DetectionStatus.INSUFFICIENT_USABLE_IMAGERY
                    else ("no_fire_detected" if det_out.status == DetectionStatus.NO_FIRE_DETECTED else "ready")
                )
                comparison_summary = {
                    **comp_base,
                    "status": comp_status,
                    "error": None,
                    "segmentation_result_id": comparison_assets["segmentation_result_id"],
                    "rgb_composite_from_cache": comparison_assets["rgb_composite_from_cache"],
                    "image_config": comparison_assets["image_config"],
                    "render_duration_ms": round((perf_counter() - viz_t0) * 1000.0, 2),
                }
            except Exception as viz_exc:
                err_msg = str(viz_exc)
                comp_err_status = (
                    "missing_rgb_bands"
                    if "missing required" in err_msg.lower() and "rgb" in err_msg.lower()
                    else (
                        "insufficient_usable_imagery"
                        if det_out.status == DetectionStatus.INSUFFICIENT_USABLE_IMAGERY
                        else "failed"
                    )
                )
                comparison_summary = {
                    **comp_base,
                    "status": comp_err_status,
                    "error": err_msg,
                    "segmentation_result_id": None,
                    "rgb_composite_from_cache": False,
                    "image_config": None,
                    "render_duration_ms": round((perf_counter() - viz_t0) * 1000.0, 2),
                }

            public = {
                "detection_id": det_id,
                "requested_date": req.requested_date,
                "scene": scene_meta,
                "from_cache": from_cache,
                "source_imagery_from_cache": from_cache,
                "prediction_is_cached": False,
                "geometry": bbox_geom,
                "bbox_geojson": bbox_geojson,
                "default_model_window": default_window,
                "detection": det_out.to_summary_dict(),
                "comparison": comparison_summary,
                "overlays": overlays,
                "completed_at_utc": _utc_now(),
            }
            record = {
                "public": public,
                "owner": owner,
                "output": det_out,
                "bbox_geom": bbox_geom,
                "scene": scene_meta,
                "requested_date": req.requested_date,
                "comparison_summary": comparison_summary,
                "comparison_assets": comparison_assets,
            }
            with self._lock:
                self._detections[det_id] = record
                self._owners[det_id] = owner
                self._evict_lru(self._detections)

            self._set_detect_stage(
                det_id,
                "completed",
                detection_status=det_out.status.value,
                total_fire_pixels=det_out.total_fire_pixels,
                inference_duration_ms=round(det_out.inference_duration_ms, 2),
            )
        except Exception as exc:
            code = getattr(exc, "code", type(exc).__name__)
            self._set_detect_stage(
                det_id,
                "failed",
                error={"code": code, "message": str(exc)},
            )

    def get_detection_job(self, det_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            job = self._detect_jobs.get(det_id)
            if job is None or self._owners.get(det_id) != owner:
                raise KeyError(f"Unknown detection job: {det_id}")
            return dict(job)

    def get_detection_result(self, det_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            rec = self._detections.get(det_id)
            if rec is None or rec["owner"] != owner:
                raise KeyError(f"Unknown detection result: {det_id}")
            return rec["public"]

    def get_detection_comparison(self, det_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            rec = self._detections.get(det_id)
            if rec is None or rec["owner"] != owner:
                raise KeyError(f"Unknown detection result: {det_id}")
            return dict(rec["comparison_summary"])

    def get_detection_image(
        self,
        det_id: str,
        owner: str,
        kind: str,
        *,
        opacity: float = DEFAULT_OVERLAY_OPACITY,
    ) -> tuple[bytes, str, dict[str, str]]:
        """Serve authentic native-CRS comparison PNGs for a completed detection job."""
        with self._lock:
            rec = self._detections.get(det_id)
            if rec is None or rec["owner"] != owner:
                raise KeyError(f"Unknown detection result: {det_id}")
            assets = rec.get("comparison_assets")
            summary = rec["comparison_summary"]
            fire_mask = rec["output"].fire_mask
        if assets is None:
            raise FileNotFoundError(
                summary.get("error") or f"Comparison imagery unavailable for {det_id} ({summary.get('status')})."
            )
        safe_scene = "".join(ch for ch in str(summary.get("scene_id") or det_id) if ch.isalnum() or ch in ("_", "-"))
        headers = {
            "Cache-Control": "private, max-age=300",
            "X-Detection-Id": det_id,
            "X-Scene-Id": str(summary.get("scene_id") or ""),
            "X-Segmentation-Result-Id": str(summary.get("segmentation_result_id") or ""),
            "X-Prediction-Cached": "false",
            "X-Source-Cached": str(bool(summary.get("source_imagery_from_cache"))).lower(),
        }
        if kind == "original_rgb":
            return assets["original_rgb_png"], f"{safe_scene}_original_rgb.png", headers
        if kind == "fire_overlay":
            return assets["fire_overlay_png"], f"{safe_scene}_active_fire_overlay.png", headers
        if kind == "annotated_rgb":
            if not (0.0 <= float(opacity) <= 1.0):
                raise ValueError("opacity must be within [0.0, 1.0].")
            png = composite_annotated_rgb_png(assets["rgb_rgba"], fire_mask, opacity=float(opacity))
            return png, f"{safe_scene}_fire_detected_rgb.png", headers
        raise ValueError(f"Unsupported image kind: {kind!r}")

    # ---------- Environmental Prep + Compatibility Preview + Forecast ----------

    def _prepare_forecast_inputs(
        self,
        det_rec: dict[str, Any],
        region_id: int | None,
        weather_forcing_mode: str,
        horizon_hours: int,
        *,
        offline_only: bool = False,
    ) -> dict[str, Any]:
        det_out: DetectionOutput = det_rec["output"]
        bbox_geom = det_rec["bbox_geom"]

        if det_out.status != DetectionStatus.FIRE_DETECTED or not det_out.detected_regions:
            raise ValueError(
                f"Cannot prepare spread forecast when detection status is '{det_out.status.value}'."
            )

        selected_reg = None
        if region_id is not None:
            selected_reg = next((r for r in det_out.detected_regions if r.region_id == region_id), None)
            if selected_reg is None:
                raise ValueError(f"Detected region_id {region_id} not found.")
        else:
            selected_reg = det_out.detected_regions[0]

        if selected_reg.centroid_lon is None or selected_reg.centroid_lat is None:
            raise ValueError("Selected fire region lacks georeferenced coordinates.")

        target_crs = "EPSG:5070" if bbox_geom.get("is_conus_region") else str(det_out.crs)
        window = build_model_window_spec(
            anchor_lon=selected_reg.centroid_lon,
            anchor_lat=selected_reg.centroid_lat,
            target_crs=target_crs,
        )
        window["extent_geojson"] = bounds_to_geojson_polygon_4326(
            window["bounds_proj"], src_crs=target_crs, layer="react_model_window"
        )

        agg = aggregate_active_fire_to_model_grid(
            fire_mask_src=det_out.fire_mask,
            observable_mask_src=det_out.observable_mask,
            src_crs=str(det_out.crs),
            src_transform=det_out.transform,
            window=window,
            selected_region_bbox_lonlat=selected_reg.bbox_lonlat,
        )

        # Acquire terrain & fuel: prefer validated static-only US PyroStack FBFM40 if inside CONUS cube.
        env_static = try_match_conus_static_fbfm40(self.repo_root, window)
        if env_static is None:
            if offline_only:
                raise RuntimeError("No local validated terrain/fuel coverage and offline_only=true.")
            env_static = fetch_global_terrain_and_provisional_fuel(window)

        # Weather strictly <= satellite acquisition timestamp unless retrospective requested.
        origin_utc = det_out.acquisition_timestamp_utc or f"{det_rec['requested_date']}T12:00:00Z"
        wx_available = False
        wx_error = None
        wx_bundle = None
        try:
            wx_bundle = fetch_causal_weather_for_window(
                window,
                origin_utc,
                horizon_hours=horizon_hours,
                include_retrospective_hourly=(weather_forcing_mode == "retrospective_historical_weather"),
                cache_dir=self.cache_dir,
                offline_only=offline_only,
            )
            wx_available = True
        except Exception as exc:
            wx_error = str(exc)

        valid_mask = env_static["valid_mask"]
        burnable_mask = env_static["burnable_mask"]
        seed_100m = agg["seed_mask_100m"] & valid_mask
        seed_on_burnable = int((seed_100m & burnable_mask).sum())

        compatibility = evaluate_engine_compatibility(
            detection_status=det_out.status.value,
            seed_cells_100m=int(seed_100m.sum()),
            fuel_source_tier=env_static["fuel_source_tier"],
            target_crs=target_crs,
            is_conus=bool(bbox_geom.get("is_conus_region")),
            weather_available=wx_available,
            terrain_valid_cells=int(valid_mask.sum()),
            seed_on_burnable_cells=seed_on_burnable,
            weather_forcing_mode=weather_forcing_mode,
            retrospective_weather_available=bool(wx_bundle and wx_bundle["retrospective_weather_available"]),
        )

        # Build environmental overlays aligned to the 64x64 @ 100 m model window.
        w_tr = Affine(*window["transform"])
        elev_rgba, elev_lo, elev_hi = colorize_elevation(env_static["elevation_m"], valid_mask)
        slp_rgba, slp_lo, slp_hi = colorize_slope(env_static["slope_deg"], valid_mask)
        fuel_rgba, fuel_counts = colorize_fuel_group(env_static["fuel_code_40"], valid_mask)
        can_rgba = colorize_canopy(env_static["canopy_cover_pct"], valid_mask)
        seed_rgba = colorize_mask(seed_100m, (255, 59, 31, 235))

        env_overlays: dict[str, Any] = {
            "elevation_m": warp_rgba_to_leaflet(elev_rgba, w_tr, target_crs),
            "slope_deg": warp_rgba_to_leaflet(slp_rgba, w_tr, target_crs),
            "fuel_group": warp_rgba_to_leaflet(fuel_rgba, w_tr, target_crs),
            "canopy_cover_pct": warp_rgba_to_leaflet(can_rgba, w_tr, target_crs),
            "seed_fire_100m": warp_rgba_to_leaflet(seed_rgba, w_tr, target_crs),
            "wind_vectors_geojson": (
                build_wind_vectors_geojson(
                    wx_bundle["weather_issue"].wind_speed_ms,
                    wx_bundle["weather_issue_raw_wd"],
                    w_tr,
                    src_crs=target_crs,
                    step=16,
                )
                if wx_bundle is not None
                else {"type": "FeatureCollection", "features": []}
            ),
        }

        return {
            "selected_region_id": selected_reg.region_id,
            "window": window,
            "aggregation": agg,
            "seed_100m": seed_100m,
            "env_static": env_static,
            "wx_bundle": wx_bundle,
            "wx_error": wx_error,
            "origin_utc": origin_utc,
            "compatibility": compatibility,
            "overlays": env_overlays,
            "env_summary": {
                "elevation_m": _grid_stats(env_static["elevation_m"], valid_mask),
                "slope_deg": _grid_stats(env_static["slope_deg"], valid_mask),
                "fuel_group_counts": fuel_counts,
                "fuel_source_tier": env_static["fuel_source_tier"],
                "fuel_validated": env_static["fuel_validated"],
                "valid_domain_cells": int(valid_mask.sum()),
                "burnable_domain_cells": int(burnable_mask.sum()),
                "seed_cells_100m": int(seed_100m.sum()),
                "seed_on_burnable_cells": seed_on_burnable,
                "weather_at_origin": wx_bundle["summary"] if wx_bundle else None,
                "weather_from_cache": bool(wx_bundle.get("from_cache")) if wx_bundle else False,
                "weather_error": wx_error,
                "provenance": {
                    "terrain_and_fuel": env_static["provenance"],
                    "weather": wx_bundle["provenance"] if wx_bundle else None,
                },
            },
        }

    def preview_compatibility(
        self,
        det_id: str,
        owner: str,
        *,
        region_id: int | None = None,
        weather_forcing_mode: str = "issue_persistence",
        horizon_hours: int = 24,
        offline_only: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            det_rec = self._detections.get(det_id)
            if det_rec is None or det_rec["owner"] != owner:
                raise KeyError(f"Unknown detection result: {det_id}")
        prep = self._prepare_forecast_inputs(
            det_rec, region_id, weather_forcing_mode, horizon_hours, offline_only=offline_only
        )
        return {
            "detection_id": det_id,
            "selected_region_id": prep["selected_region_id"],
            "origin_utc": prep["origin_utc"],
            "window": prep["window"],
            "aggregation": {k: v for k, v in prep["aggregation"].items() if not isinstance(v, np.ndarray)},
            "environment_summary": prep["env_summary"],
            "engine_compatibility": prep["compatibility"],
            "blocked_engines": BLOCKED_ENGINES,
            "overlays": prep["overlays"],
            "warnings": prep["aggregation"]["warnings"],
        }

    def submit_forecast(self, req: SatelliteForecastRequest, owner: str) -> dict[str, Any]:
        with self._lock:
            det_rec = self._detections.get(req.detection_id)
            if det_rec is None or det_rec["owner"] != owner:
                raise KeyError(f"Unknown detection result: {req.detection_id}")
        if req.model_id not in ENGINE_COMPATIBILITY_META:
            raise ValueError(
                f"Engine {req.model_id!r} is not supported for satellite active-fire initialization."
            )
        fid = "sf-" + uuid4().hex[:16]
        job = {
            "forecast_id": fid,
            "detection_id": req.detection_id,
            "model_id": req.model_id,
            "horizon_hours": req.horizon_hours,
            "weather_forcing_mode": req.weather_forcing_mode,
            "status": "queued",
            "stage_label": FORECAST_STAGE_LABELS["queued"],
            "created_at_utc": _utc_now(),
            "updated_at_utc": _utc_now(),
            "inference_duration_ms": None,
            "error": None,
        }
        with self._lock:
            self._forecast_jobs[fid] = job
            self._owners[fid] = owner
            self._evict_lru(self._forecast_jobs)

        if req.sync:
            self._execute_forecast(fid, det_rec, req, owner)
            return self.get_forecast_job(fid, owner)
        self._executor.submit(self._execute_forecast, fid, det_rec, req, owner)
        return dict(job)

    def _set_forecast_stage(self, fid: str, status: str, **extra: Any) -> None:
        with self._lock:
            job = self._forecast_jobs.get(fid)
            if job is None:
                return
            job["status"] = status
            job["stage_label"] = FORECAST_STAGE_LABELS.get(status, status)
            job["updated_at_utc"] = _utc_now()
            job.update(extra)
            snap = dict(job)
        self._notify(fid, snap)

    def _execute_forecast(
        self, fid: str, det_rec: dict[str, Any], req: SatelliteForecastRequest, owner: str
    ) -> None:
        try:
            self._set_forecast_stage(fid, "acquiring_environment")
            prep = self._prepare_forecast_inputs(
                det_rec,
                req.region_id,
                req.weather_forcing_mode,
                req.horizon_hours,
                offline_only=req.offline_only,
            )

            self._set_forecast_stage(fid, "checking_compatibility")
            spec = next((e for e in prep["compatibility"] if e["model_id"] == req.model_id), None)
            if spec is None or not spec["compatible"]:
                reasons = "; ".join(spec["blocking_reasons"]) if spec else "Engine unavailable."
                raise RuntimeError(f"Engine '{req.model_id}' incompatible with inputs: {reasons}")
            if "acknowledge_active_fire_proxy" in spec["required_acknowledgements"] and not req.acknowledge_active_fire_proxy:
                raise ValueError(
                    "Explicit acknowledgement required (`acknowledge_active_fire_proxy=true`): "
                    "active-fire detections are a lower-bound proxy for cumulative affected area."
                )
            if "acknowledge_provisional_fuels" in spec["required_acknowledgements"] and not req.acknowledge_provisional_fuels:
                raise ValueError(
                    "Explicit acknowledgement required (`acknowledge_provisional_fuels=true`): "
                    "fuel layer uses the provisional, unvalidated ESA WorldCover → FBFM40 crosswalk."
                )

            env_st = prep["env_static"]
            wx_b = prep["wx_bundle"]
            assert wx_b is not None
            seed_100m = prep["seed_100m"]
            valid_mask = env_st["valid_mask"]
            win = prep["window"]
            target_crs = win["crs"]
            w_tr = Affine(*win["transform"])

            scenario = SimulationScenario(
                elevation_m=np.nan_to_num(env_st["elevation_m"], nan=0.0).astype(np.float32),
                slope_deg=np.nan_to_num(env_st["slope_deg"], nan=0.0).astype(np.float32),
                aspect_deg=env_st["aspect_deg"].astype(np.float32),
                fuel_code_40=env_st["fuel_code_40"].astype(np.float32),
                initial_fire_mask=seed_100m.astype(bool),
                operational_valid_mask=valid_mask.astype(bool),
                canopy_cover_pct=env_st["canopy_cover_pct"].astype(np.float32),
            )
            wx_issue: WeatherState = wx_b["weather_issue"]
            is_causal_wx = req.weather_forcing_mode == "issue_persistence"
            series = [wx_issue] if is_causal_wx else (wx_b["weather_hourly_series"] or [wx_issue])

            self._set_forecast_stage(fid, "running_forecast")
            t0 = perf_counter()
            lead_hours = tuple(h for h in HOURS if h <= req.horizon_hours)
            prob_stack = None
            ent_stack = None
            growth_probs = None
            model_version = "phase2_1"

            if req.model_id == "logistic+guided_net":
                frp_zero = np.zeros_like(scenario.elevation_m, dtype=np.float32)
                with self.pipeline._lock:
                    model = self.pipeline._model("logistic+guided_net")
                    if is_causal_wx:
                        pred = model.predict(scenario, wx_issue, frp_zero, hours=req.horizon_hours)
                    else:
                        from fireline.predictive.inputs import features, simulate

                        arr = simulate(scenario, series, model.config["physics"], req.horizon_hours)
                        x = np.stack([features(scenario, wx_issue, frp_zero, arr, h) for h in lead_hours])
                        pred = model.result(x, model.probabilities(x))
                cum_masks = [pred.cumulative_mask[i].astype(bool) for i in range(len(lead_hours))]
                new_masks = [pred.new_burn_mask[i].astype(bool) for i in range(len(lead_hours))]
                prob_stack = pred.new_burn_probability
                ent_stack = pred.uncertainty
                growth_probs = [round(float(g), 4) for g in pred.growth_probability]
                model_version = "phase3_v1"
            else:
                idx = c.ENGINE.index(req.model_id)
                with self.pipeline._lock:
                    engine = engines(self.pipeline._physics)[idx]
                sim = WildfireSimEnv(scenario, engine)
                for step_i in range(6 * req.horizon_hours):
                    sim.step(series[0 if len(series) == 1 else step_i // 6])
                arr_min = sim.arrival_time_min.copy()
                cum_masks = [(np.isfinite(arr_min) & (arr_min <= 60.0 * h)) | seed_100m for h in lead_hours]
                new_masks = [cm & ~seed_100m for cm in cum_masks]

            infer_ms = (perf_counter() - t0) * 1000.0

            self._set_forecast_stage(fid, "processing_geospatial")
            origin_dt = datetime.fromisoformat(prep["origin_utc"].replace("Z", "+00:00"))
            init_cells = int(seed_100m.sum())

            frames: list[dict[str, Any]] = [
                {
                    "frame_index": 0,
                    "horizon_hours": 0,
                    "target_time_utc": origin_dt.isoformat().replace("+00:00", "Z"),
                    "state_semantics": "observed_active_fire_proxy",
                    "cumulative_burned_cells_100m": init_cells,
                    "cumulative_burned_area_km2": round(init_cells * 0.01, 4),
                    "new_burned_cells_100m": 0,
                    "new_burned_area_km2": 0.0,
                    "growth_probability": None,
                    "overlays": {
                        "cumulative_mask": warp_rgba_to_leaflet(
                            colorize_mask(seed_100m, (255, 59, 31, 235)), w_tr, target_crs
                        ),
                    },
                }
            ]
            frame_masks = [seed_100m.copy()]
            for i, h in enumerate(lead_hours):
                cm = cum_masks[i]
                nm = new_masks[i]
                frame_masks.append(cm.copy())
                ov_dict: dict[str, Any] = {
                    "cumulative_mask": warp_rgba_to_leaflet(
                        colorize_mask(cm, (255, 146, 28, 190)), w_tr, target_crs
                    ),
                    "new_burn_mask": warp_rgba_to_leaflet(
                        colorize_mask(nm, (255, 214, 72, 230)), w_tr, target_crs
                    ),
                }
                if prob_stack is not None:
                    ov_dict["new_burn_probability"] = warp_rgba_to_leaflet(
                        colorize_probability(prob_stack[i], valid_mask), w_tr, target_crs
                    )
                if ent_stack is not None:
                    ov_dict["entropy_bits"] = warp_rgba_to_leaflet(
                        colorize_entropy(ent_stack[i], valid_mask), w_tr, target_crs
                    )
                frames.append({
                    "frame_index": i + 1,
                    "horizon_hours": h,
                    "target_time_utc": (origin_dt + timedelta(hours=h)).isoformat().replace("+00:00", "Z"),
                    "state_semantics": "simulated_predicted_state",
                    "cumulative_burned_cells_100m": int(cm.sum()),
                    "cumulative_burned_area_km2": round(int(cm.sum()) * 0.01, 4),
                    "new_burned_cells_100m": int(nm.sum()),
                    "new_burned_area_km2": round(int(nm.sum()) * 0.01, 4),
                    "growth_probability": growth_probs[i] if growth_probs is not None else None,
                    "overlays": ov_dict,
                })

            det_out: DetectionOutput = det_rec["output"]
            warnings = list(dict.fromkeys([
                *det_out.warnings,
                *prep["aggregation"]["warnings"],
                *spec["warnings"],
            ]))

            public = {
                "forecast_id": fid,
                "detection_id": req.detection_id,
                "selected_region_id": prep["selected_region_id"],
                "model_id": req.model_id,
                "model_version": model_version,
                "validation_status": "experimental_not_separately_validated",
                "initial_state_semantics": "active_fire_lower_bound_proxy",
                "weather_forcing_mode": req.weather_forcing_mode,
                "is_causal_weather": is_causal_wx,
                "horizon_hours": req.horizon_hours,
                "forecast_origin_utc": origin_dt.isoformat().replace("+00:00", "Z"),
                "inference_duration_ms": round(infer_ms, 2),
                "prediction_is_cached": False,
                "source_data_cached": {
                    "satellite_imagery": bool(det_rec["public"].get("from_cache")),
                    "weather_inputs": bool(wx_b.get("from_cache")),
                },
                "window": win,
                "aggregation": {k: v for k, v in prep["aggregation"].items() if not isinstance(v, np.ndarray)},
                "environment_summary": prep["env_summary"],
                "env_overlays": prep["overlays"],
                "frames": frames,
                "ground_truth_evaluation_available": False,
                "ground_truth_note": "No independently labelled future perimeter ground truth exists for custom satellite scenarios; metrics are not fabricated.",
                "provenance": {
                    "detection_model_id": det_out.model_id,
                    "detection_checkpoint_sha256": det_out.checkpoint_sha256,
                    "satellite_scene_id": det_rec["scene"].get("scene_id"),
                    "satellite_product": det_rec["scene"].get("product"),
                    "satellite_acquisition_utc": det_out.acquisition_timestamp_utc,
                    "forecast_release_archive": "releases/phase52_v4.zip",
                    "forecast_release_sha256": c.SHA,
                },
                "warnings": warnings,
                "completed_at_utc": _utc_now(),
            }

            with self._lock:
                self._forecasts[fid] = {
                    "public": public,
                    "owner": owner,
                    "frame_masks": frame_masks,
                    "prep": prep,
                    "det_rec": det_rec,
                    "model_id": req.model_id,
                    "model_version": model_version,
                    "weather_forcing_mode": req.weather_forcing_mode,
                    "is_causal_weather": is_causal_wx,
                    "origin_utc": origin_dt.isoformat().replace("+00:00", "Z"),
                }
                self._owners[fid] = owner
                self._evict_lru(self._forecasts)

            self._set_forecast_stage(
                fid,
                "completed",
                inference_duration_ms=round(infer_ms, 2),
                final_cumulative_km2=frames[-1]["cumulative_burned_area_km2"],
            )
        except Exception as exc:
            self._set_forecast_stage(
                fid,
                "failed",
                error={"code": getattr(exc, "code", type(exc).__name__), "message": str(exc)},
            )

    def get_forecast_job(self, fid: str, owner: str) -> dict[str, Any]:
        with self._lock:
            job = self._forecast_jobs.get(fid)
            if job is None or self._owners.get(fid) != owner:
                raise KeyError(f"Unknown satellite forecast job: {fid}")
            return dict(job)

    def get_forecast_result(self, fid: str, owner: str) -> dict[str, Any]:
        with self._lock:
            rec = self._forecasts.get(fid)
            if rec is None or rec["owner"] != owner:
                raise KeyError(f"Unknown satellite forecast result: {fid}")
            return rec["public"]

    # ---------- Validated CONTAIN Handover (Public Service Interface) ----------

    def create_contain_handover(
        self, fid: str, owner: str, *, frame_index: int = 0
    ) -> dict[str, Any]:
        with self._lock:
            rec = self._forecasts.get(fid)
            if rec is None or rec["owner"] != owner:
                raise KeyError(f"Unknown satellite forecast result: {fid}")
        frames = rec["public"]["frames"]
        if frame_index < 0 or frame_index >= len(frames):
            raise ValueError(f"frame_index {frame_index} out of range (0..{len(frames)-1}).")

        prep = rec["prep"]
        env_st = prep["env_static"]
        wx_b = prep["wx_bundle"]
        win = prep["window"]
        det_out: DetectionOutput = rec["det_rec"]["output"]
        det_scene = rec["det_rec"]["scene"]
        mask = rec["frame_masks"][frame_index].astype(bool)
        sel_frame = frames[frame_index]
        ho_id = "sho-" + uuid4().hex[:16]

        wx_issue: WeatherState = wx_b["weather_issue"]
        environment_dict = {
            "contract_version": "1.0.0",
            "scenario_id": f"sat-{fid}-f{frame_index}",
            "incident_id": f"{det_scene.get('scene_id', 's2')}-r{prep['selected_region_id']}",
            "data_origin": "satellite_detected_experimental",
            "forecast_issue_time_utc": rec["origin_utc"],
            "spatial": {
                "crs": win["crs"],
                "height": win["height"],
                "width": win["width"],
                "resolution_m": win["resolution_m"],
                "transform": win["transform"],
                "bounds": win["bounds_proj"],
                "bounds_wgs84": win["bounds_wgs84"],
            },
            "initial_fire_mask": mask.tolist(),
            "operational_valid_mask": env_st["valid_mask"].tolist(),
            "elevation_m": to_json_layer(env_st["elevation_m"]),
            "slope_deg": to_json_layer(env_st["slope_deg"]),
            "aspect_deg": to_json_layer(env_st["aspect_deg"]),
            "fuel_model_40": to_json_layer(env_st["fuel_code_40"]),
            "canopy_cover_pct": to_json_layer(env_st["canopy_cover_pct"]),
            "weather_issue": {
                "timestamp_utc": wx_b["origin_weather_timestamp_utc"],
                "wind_speed_ms": to_json_layer(wx_issue.wind_speed_ms),
                "wind_dir_from_deg": to_json_layer(wx_b["weather_issue_raw_wd"]),
                "dead_fm_1h_pct": to_json_layer(wx_issue.dead_fm_1h_pct),
                "dead_fm_10h_pct": to_json_layer(wx_issue.dead_fm_10h_pct),
                "dead_fm_100h_pct": to_json_layer(wx_issue.dead_fm_100h_pct),
                "live_herb_fm_pct": to_json_layer(wx_issue.live_herb_fm_pct),
                "live_woody_fm_pct": to_json_layer(wx_issue.live_woody_fm_pct),
            },
        }

        public_meta = {
            "contract_version": "react_contain_handover_v2_satellite",
            "handover_id": ho_id,
            "scenario_id": environment_dict["scenario_id"],
            "source_mode": "satellite_active_fire_detection",
            "forecast_id": fid,
            "detection_id": rec["public"]["detection_id"],
            "display_name": f"Satellite {det_scene.get('acquisition_date', '')} · R{prep['selected_region_id']}",
            "selected_bbox_wgs84": rec["det_rec"]["bbox_geom"]["bbox_wgs84"],
            "satellite_product_id": det_scene.get("scene_id"),
            "satellite_product": det_scene.get("product"),
            "satellite_acquisition_utc": det_out.acquisition_timestamp_utc,
            "detection_model_id": det_out.model_id,
            "detection_checkpoint_sha256": det_out.checkpoint_sha256,
            "detected_fire_state_representation": "binary_active_fire_20m_aggregated_any_hit_100m",
            "initial_state_semantics": "active_fire_lower_bound_proxy",
            "detection_quality_indicators": det_out.quality_indicators,
            "forecast_model_id": rec["model_id"],
            "forecast_model_version": rec["model_version"],
            "forecast_origin_utc": rec["origin_utc"],
            "selected_frame_index": frame_index,
            "selected_horizon_hours": sel_frame["horizon_hours"],
            "selected_frame_timestamp_utc": sel_frame["target_time_utc"],
            "state_semantics": sel_frame["state_semantics"],
            "state_affected_area_km2": sel_frame["cumulative_burned_area_km2"],
            "state_affected_cells_100m": sel_frame["cumulative_burned_cells_100m"],
            "computation_domain": win,
            "native_spatial_resolutions": {
                "satellite_detection_m": 20.0,
                "terrain_dem_m": env_st["provenance"].get("native_resolution_m", 30.0),
                "landcover_fuel_m": 10.0 if env_st["fuel_source_tier"] != "validated_conus_fbfm40" else 30.0,
                "model_grid_m": 100.0,
                "weather_km": "9–25 km",
            },
            "fuel_source_tier": env_st["fuel_source_tier"],
            "fuel_validated": env_st["fuel_validated"],
            "environmental_inputs_summary": prep["env_summary"],
            "causal_weather_available": rec["is_causal_weather"],
            "weather_forcing_mode": rec["weather_forcing_mode"],
            "weather_causality": "causal_operational_style" if rec["is_causal_weather"] else "retrospective_non_causal",
            "valid_forecast_frames": [
                {
                    "frame_index": f["frame_index"],
                    "horizon_hours": f["horizon_hours"],
                    "target_time_utc": f["target_time_utc"],
                    "state_semantics": f["state_semantics"],
                    "cumulative_burned_area_km2": f["cumulative_burned_area_km2"],
                    "new_burned_area_km2": f["new_burned_area_km2"],
                }
                for f in frames
            ],
            "future_ground_truth_included": False,
            "retrospective_outcome_derived": False,
            "phase_10_4_ready": True,
            "warnings": list(dict.fromkeys([
                *rec["public"]["warnings"],
                *(
                    [f"Selected frame +{sel_frame['horizon_hours']}h is a simulated prediction, NOT an observed satellite perimeter."]
                    if frame_index > 0
                    else []
                ),
            ])),
            "created_at_utc": _utc_now(),
        }

        ctx = SatelliteContainHandoverContext(
            public_metadata=public_meta,
            state_mask_100m=mask.copy(),
            valid_mask_100m=env_st["valid_mask"].copy(),
            burnable_mask_100m=env_st["burnable_mask"].copy(),
            elevation_m=env_st["elevation_m"].copy(),
            slope_deg=env_st["slope_deg"].copy(),
            aspect_deg=env_st["aspect_deg"].copy(),
            fuel_code_40=env_st["fuel_code_40"].copy(),
            canopy_cover_pct=env_st["canopy_cover_pct"].copy(),
            weather_issue=wx_issue,
            environment_dict=environment_dict,
        )
        with self._lock:
            self._handovers[ho_id] = ctx
            self._owners[ho_id] = owner
            self._evict_lru(self._handovers)
        return dict(public_meta)

    def get_handover_context(self, handover_id: str, owner: str) -> SatelliteContainHandoverContext:
        """Public validated service interface for Phase 10.4 CONTAIN consumers."""
        with self._lock:
            ctx = self._handovers.get(handover_id)
            if ctx is None or self._owners.get(handover_id) != owner:
                raise KeyError(f"Unknown satellite handover: {handover_id}")
            return ctx

    def get_handover_metadata(self, handover_id: str, owner: str) -> dict[str, Any]:
        return dict(self.get_handover_context(handover_id, owner).public_metadata)
