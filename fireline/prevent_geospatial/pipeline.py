"""End-to-end PREVENT v3 orchestrator: acquire -> CFFDRS/FWI -> fixed EFFIS -> separate landscape.

Phase 10.2.2 implementation (Option A):
- Primary model: `cffdrs_fwi_v3` (Van Wagner 1987 CFFDRS + fixed EFFIS/GWIS 2021 thresholds).
- Separate local landscape layer (DEM slope, WorldCover native classes, Sentinel-2 NDMI/NDVI).
- Preserves untouched `within_grid_rank_v1` as an optional 7th legacy layer
  ("Relative susceptibility (within selected region)").
- Honest ignition probability unavailability (`ignition_probability = None`).
- Honest spatial resolution metadata and stale-forecast cache disclosures.
"""

from __future__ import annotations

import base64
import struct
import time
import zlib
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import numpy as np

from fireline.predictive.prevent import environmental_vulnerability

from .acquisition import (
    fetch_sentinel2_veg_indices_optional,
    fetch_terrain_and_derivatives,
    fetch_worldcover,
    simard_emc_pct,
)
from .cache import (
    load_static_v3_bundle,
    load_weather_v3_bundle,
    save_static_v3_bundle,
    save_weather_v3_bundle,
)
from .cffdrs import (
    EFFIS_BREAKPOINTS,
    EFFIS_CLASS_META,
    EFFIS_NODATA_META,
    EFFIS_SPEC_ID,
    classify_index_grid_effis,
    effis_colors_rgba,
    effis_legend,
)
from .landscape import LANDSCAPE_CLASSES, NDMI_CLASSES, assess_local_landscape
from .spec import (
    BAND_COLORS_RGBA,
    BAND_NAMES,
    DATA_SOURCES_VERSION,
    DEFAULT_SPINUP_DAYS,
    IGNITION_PROBABILITY_MESSAGE,
    INDIA_COMPATIBILITY_NOTICE,
    LEGACY_MODEL_ID,
    MODEL_ID,
    PREPROCESSING_VERSION,
    SUPPORTED_HORIZONS_HOURS,
    WORLDCOVER_LABELS,
    compute_grid_geometry,
    get_feature_compatibility_matrix,
)
from .weather_v3 import fetch_historical_and_forecast_weather, map_weather_cells_to_grid


def _encode_png_rgba(rgba: np.ndarray) -> str:
    """Zero-dependency PNG encoder returning a data:image/png;base64,... URL for Leaflet imageOverlay."""
    h, w, ch = rgba.shape
    assert ch == 4 and rgba.dtype == np.uint8
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _ramp_rgba(
    arr: np.ndarray,
    valid: np.ndarray,
    c_lo: tuple[int, int, int],
    c_hi: tuple[int, int, int],
    alpha: int = 210,
) -> np.ndarray:
    h, w = arr.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    if not valid.any():
        return out
    vals = arr[valid]
    vmin, vmax = float(np.nanmin(vals)), float(np.nanmax(vals))
    span = max(1e-6, vmax - vmin)
    t = np.clip((np.where(valid, arr, vmin) - vmin) / span, 0.0, 1.0)
    for c in range(3):
        out[..., c] = np.where(valid, (c_lo[c] + t * (c_hi[c] - c_lo[c])).astype(np.uint8), 0)
    out[..., 3] = np.where(valid, alpha, 0)
    return out


def _palette_rgba(cls_grid: np.ndarray, palette: dict[int, tuple[int, int, int, int]]) -> np.ndarray:
    h, w = cls_grid.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for code, rgba in palette.items():
        m = cls_grid == code
        if m.any():
            out[m] = rgba
    return out


def _worldcover_rgba(wc: np.ndarray) -> np.ndarray:
    palette = {
        10: (25, 115, 65, 200),
        20: (170, 145, 55, 200),
        30: (195, 205, 85, 200),
        40: (220, 165, 110, 200),
        50: (200, 65, 65, 210),
        60: (155, 145, 130, 190),
        70: (230, 240, 250, 210),
        80: (40, 110, 200, 210),
        90: (70, 170, 155, 200),
        95: (30, 95, 95, 210),
        100: (130, 165, 120, 200),
    }
    return _palette_rgba(wc, palette)


def _safe_grid(arr: np.ndarray | None, decimals: int = 2) -> list[list[float | None]] | None:
    if arr is None:
        return None
    rounded = np.round(arr.astype(np.float64), decimals)
    out: list[list[float | None]] = []
    for row in rounded:
        out.append([None if not np.isfinite(v) else float(v) for v in row])
    return out


def _effis_counts_and_areas(cls_grid: np.ndarray, cell_area_km2: float) -> tuple[dict[str, int], dict[str, float]]:
    raw = np.bincount(cls_grid.ravel(), minlength=7).tolist()
    keys = [EFFIS_NODATA_META["key"]] + [m["key"] for m in EFFIS_CLASS_META]
    counts = {k: int(raw[i]) for i, k in enumerate(keys)}
    areas = {k: round(v * cell_area_km2, 4) for k, v in counts.items()}
    return counts, areas


def run_region_analysis(
    bbox: list[float],
    grid_size: int = 64,
    *,
    horizon_hours: int = 0,
    analysis_date: str | None = None,
    spinup_days: int = DEFAULT_SPINUP_DAYS,
    include_sentinel_context: bool = True,
    include_legacy_relative: bool = True,
    force_recompute_inference: bool = False,
    offline_only: bool = False,
    on_stage: Callable[[str], None] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run full PREVENT v3 regional fire-weather & separate landscape pipeline."""
    timings: dict[str, float] = {}
    t_all = time.perf_counter()

    def stage(name: str) -> None:
        if on_stage is not None:
            on_stage(name)

    stage("validating")
    t0 = time.perf_counter()
    geom = compute_grid_geometry(bbox, grid_size=grid_size)
    timings["validate_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    t_acq = time.perf_counter()
    static_cached = load_static_v3_bundle(geom["bbox_wgs84"], geom["grid_height"], analysis_date=analysis_date)
    if static_cached is not None:
        static_arrays, static_meta = static_cached
        static_origin = "cached_real_data"
        static_sources = static_meta.get("sources") or {}
    elif offline_only:
        raise FileNotFoundError(
            f"Offline mode requested, but no cached v3 static terrain/land-cover bundle exists for BBOX {geom['bbox_wgs84']} (date={analysis_date or 'operational'})."
        )
    else:
        stage("acquiring_terrain")
        ter = fetch_terrain_and_derivatives(geom)
        stage("acquiring_landcover")
        lc = fetch_worldcover(geom)
        s2: dict[str, Any] = {"ndvi": None, "ndmi": None, "provenance": {"available": False, "reason": "Skipped by request."}}
        if include_sentinel_context:
            stage("acquiring_vegetation")
            # Strictly enforce causal date cap on Sentinel-2 context for historical replays!
            s2_cap = f"{analysis_date}T23:59:59Z" if analysis_date else None
            s2 = fetch_sentinel2_veg_indices_optional(geom, max_datetime_utc=s2_cap)
        static_arrays = {
            "elevation_m": ter["elevation_m"],
            "slope_deg": ter["slope_deg"],
            "aspect_deg": ter["aspect_deg"],
            "terrain_valid": ter["terrain_valid"],
            "worldcover_class": lc["worldcover_class"],
            "fuel_model_40_provisional": lc["fuel_model_40_provisional"],
            "landcover_valid": lc["landcover_valid"],
        }
        if s2["ndvi"] is not None:
            static_arrays["ndvi"] = s2["ndvi"]
        if s2["ndmi"] is not None:
            static_arrays["ndmi"] = s2["ndmi"]
        static_sources = {
            "terrain": ter["provenance"],
            "landcover": lc["provenance"],
            "vegetation_context": s2["provenance"],
        }
        save_static_v3_bundle(
            geom["bbox_wgs84"],
            geom["grid_height"],
            static_arrays,
            {"geom": geom, "sources": static_sources},
            analysis_date=analysis_date,
        )
        static_origin = "live_acquired"

    wx_cached = load_weather_v3_bundle(
        geom["bbox_wgs84"],
        geom["grid_height"],
        analysis_date=analysis_date,
        spinup_days=spinup_days,
        offline_only=offline_only,
    )
    if wx_cached is not None:
        wx_bundle, wx_cache_meta = wx_cached
        wx_origin = "cached_real_data"
    elif offline_only:
        raise FileNotFoundError(
            f"Offline mode requested, but no cached v3 historical+forecast weather bundle exists for BBOX {geom['bbox_wgs84']} (date={analysis_date or 'operational'}, spinup={spinup_days}d)."
        )
    else:
        stage("acquiring_weather")
        wx_bundle = fetch_historical_and_forecast_weather(
            geom,
            spinup_days=spinup_days,
            analysis_date=analysis_date,
        )
        save_weather_v3_bundle(
            geom["bbox_wgs84"],
            geom["grid_height"],
            wx_bundle,
            analysis_date=analysis_date,
            spinup_days=spinup_days,
        )
        wx_cache_meta = {
            "cached_at_utc": wx_bundle.get("retrieved_utc"),
            "age_hours": 0.0,
            "is_stale_forecast": False,
        }
        wx_origin = "live_acquired"
    timings["acquisition_ms"] = round((time.perf_counter() - t_acq) * 1000, 1)

    stage("executing_cffdrs")
    t_inf = time.perf_counter()
    # Always recompute CFFDRS fresh from raw daily inputs in offline mode or when forced.
    recompute_cffdrs = bool(offline_only or force_recompute_inference or wx_origin == "cached_real_data")
    mapped = map_weather_cells_to_grid(
        wx_bundle,
        geom,
        horizon_hours=horizon_hours,
        force_recompute_cffdrs=recompute_cffdrs,
    )
    wx_g = mapped["grids"]
    wx_sum = mapped["center_summary"]

    # Exact cell area derived from unrounded projected area to eliminate cumulative rounding drift.
    cell_area_km2 = float(geom["area_km2"]) / float(geom["cell_count"])
    ndvi_grid = static_arrays.get("ndvi")
    ndmi_grid = static_arrays.get("ndmi")
    landscape = assess_local_landscape(
        worldcover_class=static_arrays["worldcover_class"],
        slope_deg=static_arrays["slope_deg"],
        terrain_valid=static_arrays["terrain_valid"],
        landcover_valid=static_arrays["landcover_valid"],
        cell_area_km2=cell_area_km2,
        ndmi=ndmi_grid,
        ndvi=ndvi_grid,
    )
    # Mask clearly non-burnable water/snow/tidal + nodata from fire-weather danger overlays & stats.
    land_valid = (
        static_arrays["terrain_valid"].astype(bool)
        & static_arrays["landcover_valid"].astype(bool)
        & (~landscape["non_burnable_mask"])
    )

    fwi_cls_grid = classify_index_grid_effis("fwi", wx_g["fwi"], valid_mask=land_valid)
    ffmc_cls_grid = classify_index_grid_effis("ffmc", wx_g["ffmc"], valid_mask=land_valid)
    dc_cls_grid = classify_index_grid_effis("dc", wx_g["dc"], valid_mask=land_valid)
    isi_cls_grid = classify_index_grid_effis("isi", wx_g["isi"], valid_mask=land_valid)

    severity_counts, severity_areas = _effis_counts_and_areas(fwi_cls_grid, cell_area_km2)
    valid_count = int((fwi_cls_grid > 0).sum())
    invalid_count = int((fwi_cls_grid == 0).sum())

    # Optional preserved legacy relative layer (`within_grid_rank_v1`, untouched frozen math!)
    legacy_pct: np.ndarray | None = None
    legacy_bands: np.ndarray | None = None
    legacy_counts: dict[str, int] | None = None
    legacy_areas: dict[str, float] | None = None
    if include_legacy_relative:
        valid_legacy_in = static_arrays["terrain_valid"].astype(bool) & static_arrays["landcover_valid"].astype(bool)
        fm1_legacy = simard_emc_pct(wx_g["temperature_c"], wx_g["relative_humidity_pct"])
        vuln = environmental_vulnerability(
            fuel_model_40=static_arrays["fuel_model_40_provisional"],
            slope_deg=static_arrays["slope_deg"],
            dead_fm_1h_pct=fm1_legacy,
            wind_speed_ms=wx_g["wind_speed_ms"],
            temperature_c=wx_g["temperature_c"],
            precipitation_24h_mm=wx_g["precipitation_24h_mm"],
            valid_mask=valid_legacy_in,
        )
        legacy_pct = vuln.relative_percentile
        legacy_bands = np.where(vuln.valid, np.digitize(legacy_pct, [20, 40, 60, 80]) + 1, 0).astype(np.uint8)
        raw_lc = np.bincount(legacy_bands.ravel(), minlength=6).tolist()
        legacy_counts = dict(zip(BAND_NAMES, raw_lc))
        legacy_areas = {k: round(v * cell_area_km2, 4) for k, v in legacy_counts.items()}
    else:
        fm1_legacy = None

    timings["inference_ms"] = round((time.perf_counter() - t_inf) * 1000, 1)

    stage("building_overlay")
    t_ov = time.perf_counter()
    west, south, east, north = geom["bbox_wgs84"]
    leaflet_bounds = [[south, west], [north, east]]
    effis_pal = effis_colors_rgba()
    ls_pal = {k: v[2] for k, v in LANDSCAPE_CLASSES.items()}
    ndmi_pal = {k: v[2] for k, v in NDMI_CLASSES.items()}

    rasters: dict[str, Any] = {
        "fwi_danger": {
            "url": _encode_png_rgba(_palette_rgba(fwi_cls_grid, effis_pal)),
            "label": "Fire weather danger (FWI · EFFIS fixed)",
            "resolution_tag": "~9–25 km weather (masked to land)",
            "legend": effis_legend("fwi"),
        },
        "ffmc": {
            "url": _encode_png_rgba(_palette_rgba(ffmc_cls_grid, effis_pal)),
            "label": "Fine fuel moisture code (FFMC)",
            "resolution_tag": "~9–25 km weather",
            "legend": effis_legend("ffmc"),
        },
        "drought_dc": {
            "url": _encode_png_rgba(_palette_rgba(dc_cls_grid, effis_pal)),
            "label": "Drought conditions (DC)",
            "resolution_tag": "~9–25 km weather",
            "legend": effis_legend("dc"),
        },
        "isi": {
            "url": _encode_png_rgba(_palette_rgba(isi_cls_grid, effis_pal)),
            "label": "Initial spread index (ISI)",
            "resolution_tag": "~9–25 km weather",
            "legend": effis_legend("isi"),
        },
        "landscape": {
            "url": _encode_png_rgba(_palette_rgba(landscape["landscape_class_grid"], ls_pal)),
            "label": "Local landscape susceptibility (separate)",
            "resolution_tag": "10–30 m terrain & land cover",
            "legend": [
                {"id": k, "band": LANDSCAPE_CLASSES[k][0], "label": LANDSCAPE_CLASSES[k][1], "color": "#{:02x}{:02x}{:02x}".format(*LANDSCAPE_CLASSES[k][2][:3])}
                for k in (7, 6, 5, 4, 3, 2, 1, 0)
            ],
        },
        "elevation": {
            "url": _encode_png_rgba(_ramp_rgba(static_arrays["elevation_m"], static_arrays["terrain_valid"].astype(bool), (28, 56, 72), (225, 240, 232))),
            "label": "Elevation (Copernicus DEM GLO-30, m)",
            "resolution_tag": "30 m DEM",
            "min": round(float(np.nanmin(static_arrays["elevation_m"])), 1),
            "max": round(float(np.nanmax(static_arrays["elevation_m"])), 1),
        },
        "slope": {
            "url": _encode_png_rgba(_ramp_rgba(static_arrays["slope_deg"], static_arrays["terrain_valid"].astype(bool), (40, 120, 110), (245, 95, 45))),
            "label": "Terrain slope (degrees)",
            "resolution_tag": "30 m DEM derived",
            "min": round(float(np.nanmin(static_arrays["slope_deg"])), 1),
            "max": round(float(np.nanmax(static_arrays["slope_deg"])), 1),
        },
        "land_cover": {
            "url": _encode_png_rgba(_worldcover_rgba(static_arrays["worldcover_class"])),
            "label": "ESA WorldCover 10 m v200 (2021)",
            "resolution_tag": "10 m native",
        },
    }

    if landscape["ndmi_class_grid"] is not None:
        rasters["veg_moisture_ndmi"] = {
            "url": _encode_png_rgba(_palette_rgba(landscape["ndmi_class_grid"], ndmi_pal)),
            "label": "Vegetation moisture (Sentinel-2 NDMI)",
            "resolution_tag": "20 m optical canopy water (scene date only)",
            "legend": [
                {"id": k, "band": NDMI_CLASSES[k][0], "label": NDMI_CLASSES[k][1], "color": "#{:02x}{:02x}{:02x}".format(*NDMI_CLASSES[k][2][:3])}
                for k in (1, 2, 3, 4, 5, 0)
            ],
        }
    if ndvi_grid is not None:
        ndvi_ok = np.isfinite(ndvi_grid)
        if ndvi_ok.any():
            rasters["ndvi"] = {
                "url": _encode_png_rgba(_ramp_rgba(ndvi_grid, ndvi_ok, (165, 115, 70), (35, 175, 85))),
                "label": "Sentinel-2 L2A NDVI (greenness context)",
                "resolution_tag": "10 m optical context",
                "min": round(float(np.nanmin(ndvi_grid)), 3),
                "max": round(float(np.nanmax(ndvi_grid)), 3),
            }
    if legacy_bands is not None:
        rasters["legacy_relative"] = {
            "url": _encode_png_rgba(_palette_rgba(legacy_bands, BAND_COLORS_RGBA)),
            "label": "Relative susceptibility (within selected region)",
            "resolution_tag": "LEGACY within_grid_rank_v1 · relative only",
            "legend": [
                {"band": "extreme", "label": "Top 20% in BBOX (relative)", "color": "#e43822"},
                {"band": "very_high", "label": "60–80th pct in BBOX", "color": "#fa7926"},
                {"band": "high", "label": "40–60th pct in BBOX", "color": "#ffca45"},
                {"band": "moderate", "label": "20–40th pct in BBOX", "color": "#c1d561"},
                {"band": "low", "label": "Bottom 20% in BBOX", "color": "#2cb99b"},
                {"band": "invalid", "label": "Non-burnable / nodata", "color": "#5a6676"},
            ],
        }

    timings["overlay_ms"] = round((time.perf_counter() - t_ov) * 1000, 1)
    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000, 1)

    analysis_id = "prevv3-" + uuid4().hex[:12]
    now_utc = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    # Compute native weather-cell boundary edge segments in WGS84 for optional map overlay.
    nc_idx = wx_g["native_cell_index"]
    native_boundary_segments: list[list[list[float]]] = []
    if len(mapped.get("native_cells", [])) > 1:
        gh, gw = geom["grid_height"], geom["grid_width"]
        dlat = (north - south) / gh
        dlon = (east - west) / gw
        for r in range(gh):
            for c in range(gw):
                v = int(nc_idx[r, c])
                if c + 1 < gw and int(nc_idx[r, c + 1]) != v:
                    lon_e = west + (c + 1) * dlon
                    native_boundary_segments.append([[north - r * dlat, lon_e], [north - (r + 1) * dlat, lon_e]])
                if r + 1 < gh and int(nc_idx[r + 1, c]) != v:
                    lat_e = north - (r + 1) * dlat
                    native_boundary_segments.append([[lat_e, west + c * dlon], [lat_e, west + (c + 1) * dlon]])

    layers = {
        "analysis_id": analysis_id,
        "bounds_wgs84": leaflet_bounds,
        "bbox_wgs84": geom["bbox_wgs84"],
        "orientation": "row_0_north_col_0_west",
        "grid_height": geom["grid_height"],
        "grid_width": geom["grid_width"],
        "horizon_hours": int(horizon_hours),
        "default_layer": "fwi_danger",
        "native_weather_boundaries": native_boundary_segments,
        "native_cells": mapped.get("native_cells", []),
        "rasters": rasters,
    }

    # Combine warnings with honest stale-cache, threshold & resolution disclosures.
    warnings = list(geom["warnings"])
    if geom.get("is_default_kelly"):
        warnings = [
            w for w in warnings if "NOT locally calibrated for Indian" not in w
        ]
        warnings.append(
            "Kelly Fire historical replay: retrospective Open-Meteo ERA5 reanalysis (~25 km) for pre-fire conditions — NOT an archived operational forecast issued in August 2023."
        )
    if wx_cache_meta.get("is_stale_forecast"):
        warnings.append(
            f"STALE CACHED FORECAST: Weather bundle is {wx_cache_meta['age_hours']:.1f} h old (retrieved {wx_bundle.get('retrieved_utc')}); do NOT treat as current forecast."
        )
    if wx_bundle.get("distinct_native_cells", 1) == 1:
        warnings.append(
            "All probe points fall within one native Open-Meteo weather grid cell; fire-weather indices are intentionally uniform over burnable land (no fabricated sub-grid noise)."
        )
    elif "uniform_subthreshold" in mapped["spatial_mode"]:
        warnings.append(
            f"Spatial weather spread is negligible ({mapped['spatial_mode']}); fire-weather indices are displayed uniformly rather than amplifying minor ripples."
        )
    if not landscape["summary"]["ndmi"]["available"]:
        warnings.append("Sentinel-2 NDMI canopy moisture layer is unavailable for this region/date (cloud cover or fetch skipped).")

    overall_data_origin = (
        "live_acquired" if (static_origin == "live_acquired" and wx_origin == "live_acquired")
        else "cached_real_data"
    )
    veg_prov = static_sources.get("vegetation_context") or {}
    sources = {
        **static_sources,
        "weather": {
            "mode": wx_bundle.get("mode"),
            "endpoints_used": wx_bundle.get("endpoints_used"),
            "native_resolution": wx_bundle.get("native_resolution_description"),
            "observation_time_convention": wx_bundle.get("observation_time_convention"),
            "noon_utc_hour": wx_bundle.get("noon_utc_hour"),
            "exact_lst_utc_offset_hours": wx_bundle.get("exact_lst_utc_offset_hours"),
            "retrieved_utc": wx_bundle.get("retrieved_utc"),
            "forecast_issue_time_utc": None,
            "forecast_issue_time_note": (
                wx_bundle.get("forecast_issue_time_note")
                or "Upstream NWP issuance time is not supplied by Open-Meteo /v1/forecast; retrieved_utc records retrieval time only."
            ),
            "valid_time_utc": wx_sum.get("valid_time_utc"),
            "valid_time_status": mapped.get("valid_time_status"),
            "is_future_valid_time": mapped.get("is_future_valid_time"),
            "day_data_origin": wx_sum.get("data_origin"),
            "spinup_days": wx_bundle.get("spinup_days"),
            "spinup_start_date": wx_bundle.get("spinup_start_date"),
            "distinct_native_cells": wx_bundle.get("distinct_native_cells"),
            "spatial_mode": mapped["spatial_mode"],
            "cache_age_hours": wx_cache_meta.get("age_hours"),
            "is_stale_forecast": wx_cache_meta.get("is_stale_forecast"),
            "license": wx_bundle.get("license"),
        },
    }

    resolution_metadata = {
        "weather_resolution": wx_bundle.get("native_resolution_description"),
        "weather_spatial_mode": mapped["spatial_mode"],
        "distinct_native_weather_cells": wx_bundle.get("distinct_native_cells"),
        "terrain_resolution_m": 30,
        "landcover_resolution_m": 10,
        "vegetation_resolution_m": veg_prov.get("native_resolution_m") or {"ndvi": 10, "ndmi": 20},
        "output_visualization_resolution_m": [geom["resolution_x_m"], geom["resolution_y_m"]],
        "effective_analysis_resolution": (
            "Fire-weather indices: ~9–25 km native | Local landscape: 10–30 m native (layers kept separate)"
        ),
    }

    result: dict[str, Any] = {
        "analysis_id": analysis_id,
        "status": "succeeded",
        "analysis_timestamp_utc": now_utc,
        "analysis_mode": wx_bundle.get("mode"),
        "analysis_date_local": wx_sum.get("date"),
        "model_id": MODEL_ID,
        "model_version": "cffdrs_van_wagner_1987",
        "legacy_model_id": LEGACY_MODEL_ID if include_legacy_relative else None,
        "preprocessing_version": PREPROCESSING_VERSION,
        "data_sources_version": DATA_SOURCES_VERSION,
        "data_origin": overall_data_origin,
        "static_origin": static_origin,
        "weather_origin": wx_origin,
        "inference_origin": "newly_executed",
        "recomputed_cffdrs_from_raw": mapped["recomputed_from_raw_daily"],
        "is_stale_forecast": bool(wx_cache_meta.get("is_stale_forecast")),
        "weather_cache_age_hours": wx_cache_meta.get("age_hours"),
        "force_recompute_inference": force_recompute_inference,
        "forecast_horizon_hours": int(horizon_hours),
        "supported_horizons_hours": list(SUPPORTED_HORIZONS_HOURS),
        "horizon_availability": wx_bundle.get("horizon_availability"),
        "classification_spec": EFFIS_SPEC_ID,
        "classification_breakpoints": {k: list(v) for k, v in EFFIS_BREAKPOINTS.items()},
        "compatibility_status": (
            "physics_based_thresholds_unvalidated_for_india"
            if geom.get("is_india_region")
            else "physics_based_effis_thresholds"
        ),
        "compatibility_notice": (
            INDIA_COMPATIBILITY_NOTICE
            if geom.get("is_india_region")
            else (
                "Primary fire-weather danger uses the independently implemented Canadian Forest Fire "
                "Weather Index System (CFFDRS/FWI, Van Wagner 1987) with fixed EFFIS/GWIS 2021 thresholds. "
                "FWI is a fire-weather severity index, NOT an ignition probability. Local landscape "
                "(Copernicus DEM 30 m, ESA WorldCover 10 m, causal Sentinel-2 NDVI/NDMI) is displayed "
                "separately without unvalidated multiplication."
            )
        ),
        "ignition_probability": None,
        "ignition_probability_availability": "unavailable",
        "ignition_probability_message": IGNITION_PROBABILITY_MESSAGE,
        "ignition_probability_blocker": IGNITION_PROBABILITY_MESSAGE,
        "risk_class_method": EFFIS_SPEC_ID,
        "interpretation_note": (
            "Fire-weather danger uses FIXED EFFIS/GWIS 2021 thresholds on Van Wagner (1987) CFFDRS/FWI — "
            "identical FWI values ALWAYS map to the same class regardless of BBOX size, neighbors, or zoom. "
            + (
                "These thresholds are NOT locally calibrated for Indian ecosystems and are NOT ignition probabilities."
                if geom.get("is_india_region")
                else "FWI is NOT an ignition probability; historical replays use retrospective ERA5 reanalysis."
            )
        ),
        "geometry": geom,
        "resolution_metadata": resolution_metadata,
        "valid_cell_count": valid_count,
        "invalid_cell_count": invalid_count,
        "total_cell_count": geom["cell_count"],
        "risk_class_counts": severity_counts,
        "risk_class_areas_km2": severity_areas,
        "severity_class_counts": severity_counts,
        "severity_class_areas_km2": severity_areas,
        "legacy_relative_counts": legacy_counts,
        "legacy_relative_areas_km2": legacy_areas,
        "raw_fwi_indices": {
            "fwi": wx_sum.get("fwi"),
            "fwi_aggregation": wx_sum.get("fwi_aggregation", "center_native_cell"),
            "fwi_min": round(float(np.nanmin(wx_g["fwi"][land_valid])), 2) if np.isfinite(wx_g["fwi"][land_valid]).any() else None,
            "fwi_max": round(float(np.nanmax(wx_g["fwi"][land_valid])), 2) if np.isfinite(wx_g["fwi"][land_valid]).any() else None,
            "fwi_mean": round(float(np.nanmean(wx_g["fwi"][land_valid])), 2) if np.isfinite(wx_g["fwi"][land_valid]).any() else None,
            "fwi_median": round(float(np.nanmedian(wx_g["fwi"][land_valid])), 2) if np.isfinite(wx_g["fwi"][land_valid]).any() else None,
            "distinct_severity_classes": int(len([k for k, v in severity_counts.items() if k != "nodata" and v > 0])),
            "fwi_class": wx_sum.get("fwi_class"),
            "fwi_class_label": wx_sum.get("fwi_class_label"),
            "fwi_below_5_2_very_low": wx_sum.get("fwi_below_5_2_very_low"),
            "ffmc": wx_sum.get("ffmc"),
            "ffmc_class": wx_sum.get("ffmc_class"),
            "dmc": wx_sum.get("dmc"),
            "dmc_class": wx_sum.get("dmc_class"),
            "dc": wx_sum.get("dc"),
            "dc_class": wx_sum.get("dc_class"),
            "isi": wx_sum.get("isi"),
            "isi_class": wx_sum.get("isi_class"),
            "bui": wx_sum.get("bui"),
            "bui_class": wx_sum.get("bui_class"),
            "dfmc_pct": wx_sum.get("dfmc_pct"),
            "dsr": wx_sum.get("dsr"),
            "vpd_kpa": wx_sum.get("vpd_kpa"),
            "diag_afternoon_peak_fwi": wx_sum.get("diag_afternoon_peak_fwi"),
            "diag_afternoon_peak_tmax_c": wx_sum.get("diag_afternoon_peak_tmax_c"),
            "diag_afternoon_peak_rhmin_pct": wx_sum.get("diag_afternoon_peak_rhmin_pct"),
            "diag_afternoon_peak_note": (
                "Computed separately from daily T_max/RH_min for diagnostic comparison only; "
                "primary CFFDRS indices strictly use 12:00 LST standard observation time."
            ),
        },
        "recent_fwi_history": mapped["recent_history"],
        "spinup_metadata": {
            "spinup_days": wx_bundle.get("spinup_days"),
            "spinup_start_date": wx_bundle.get("spinup_start_date"),
            "init_defaults": {"ffmc": 85.0, "dmc": 6.0, "dc": 15.0},
            "note": f"{wx_bundle.get('spinup_days')}-day spin-up strongly converges FFMC and FWI; deep Drought Code (DC, ~52 d lag) may retain residual initialization bias during sustained dry seasons.",
        },
        "weather_summary": {
            "temperature_c_mean": wx_sum.get("temperature_c_mean"),
            "relative_humidity_pct_mean": wx_sum.get("relative_humidity_pct_mean"),
            "wind_speed_ms_mean": wx_sum.get("wind_speed_ms_mean"),
            "wind_speed_kmh_mean": wx_sum.get("wind_speed_kmh_mean"),
            "wind_dir_from_deg_mean": wx_sum.get("wind_dir_from_deg_mean"),
            "precipitation_24h_mm_mean": wx_sum.get("precipitation_24h_mm_mean"),
            "dead_fm_1h_pct_mean": wx_sum.get("dfmc_pct"),
            "vpd_kpa": wx_sum.get("vpd_kpa"),
            "representation": mapped["spatial_mode"],
            "native_resolution_km": "9-25",
            "observation_timestamp_utc": wx_sum.get("valid_time_utc"),
            "valid_time_status": mapped.get("valid_time_status"),
            "is_future_valid_time": mapped.get("is_future_valid_time"),
            "retrieved_utc": wx_bundle.get("retrieved_utc"),
            "forecast_issue_time_utc": None,
            "forecast_issue_time_note": "Upstream NWP issuance time is not supplied by Open-Meteo /v1/forecast.",
            "day_data_origin": wx_sum.get("data_origin"),
            "moisture_note": "Primary fine fuel moisture uses CFFDRS FFMC / DFMC (Van Wagner 1987) at 12:00 LST; legacy layer retains Simard (1968) EMC.",
        },
        "landscape_summary": landscape["summary"],
        "sources": sources,
        "feature_compatibility": get_feature_compatibility_matrix(),
        "warnings": warnings,
        "limitations": [
            INDIA_COMPATIBILITY_NOTICE,
            "EFFIS/GWIS 2021 fixed FWI thresholds are externally established and NOT locally calibrated for Indian vegetation and climate.",
            IGNITION_PROBABILITY_MESSAGE,
            "FWI is a fire-weather severity rating, NOT an ignition probability or spread forecast.",
            "Weather fields come from coarse ERA5 (~25 km) / operational NWP (~9–11 km) grids and do NOT represent independent 100 m measurements.",
            "Local landscape (10–30 m) and fire weather (~9–25 km) are intentionally NOT multiplied into an unvalidated composite score.",
        ],
        "timings_ms": timings,
        "worldcover_labels": {str(k): v for k, v in WORLDCOVER_LABELS.items()},
        "landscape_class_labels": {str(k): v[1] for k, v in LANDSCAPE_CLASSES.items()},
        "available_layer_keys": list(rasters.keys()),
        "default_layer": "fwi_danger",
        "native_cells": mapped.get("native_cells", []),
        "cells": {
            "fwi": _safe_grid(wx_g["fwi"], 2),
            "native_cell_index": wx_g["native_cell_index"].tolist(),
            "fwi_class": fwi_cls_grid.tolist(),
            "ffmc": _safe_grid(wx_g["ffmc"], 2),
            "dmc": _safe_grid(wx_g["dmc"], 2),
            "dc": _safe_grid(wx_g["dc"], 1),
            "isi": _safe_grid(wx_g["isi"], 2),
            "bui": _safe_grid(wx_g["bui"], 2),
            "dfmc_pct": _safe_grid(wx_g["dfmc_pct"], 1),
            "vpd_kpa": _safe_grid(wx_g["vpd_kpa"], 2),
            "temperature_c": _safe_grid(wx_g["temperature_c"], 1),
            "relative_humidity_pct": _safe_grid(wx_g["relative_humidity_pct"], 1),
            "wind_speed_ms": _safe_grid(wx_g["wind_speed_ms"], 2),
            "wind_speed_kmh": _safe_grid(wx_g["wind_speed_kmh"], 1),
            "wind_dir_from_deg": _safe_grid(wx_g["wind_dir_from_deg"], 0),
            "precipitation_24h_mm": _safe_grid(wx_g["precipitation_24h_mm"], 2),
            "elevation_m": _safe_grid(static_arrays["elevation_m"], 1),
            "slope_deg": _safe_grid(static_arrays["slope_deg"], 1),
            "aspect_deg": _safe_grid(static_arrays["aspect_deg"], 0),
            "worldcover_class": static_arrays["worldcover_class"].tolist(),
            "landscape_class": landscape["landscape_class_grid"].tolist(),
            "burnable_mask": landscape["burnable_mask"].tolist(),
            "valid_mask": land_valid.tolist(),
            "ndmi": _safe_grid(ndmi_grid, 3) if ndmi_grid is not None else None,
            "ndvi": _safe_grid(ndvi_grid, 3) if ndvi_grid is not None else None,
            "dead_fm_1h_pct": _safe_grid(fm1_legacy, 1) if fm1_legacy is not None else None,
            "legacy_relative_percentile": _safe_grid(legacy_pct, 1) if legacy_pct is not None else None,
            "legacy_risk_class": legacy_bands.tolist() if legacy_bands is not None else None,
        },
    }
    return result, layers
