"""End-to-end Phase 10.2 orchestrator: acquire -> preprocess -> run existing PREVENT -> encode PNG overlays."""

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
    fetch_open_meteo_weather,
    fetch_sentinel2_ndvi_optional,
    fetch_terrain_and_derivatives,
    fetch_worldcover,
)
from .cache import load_env_bundle, save_env_bundle
from .spec import (
    BAND_COLORS_RGBA,
    BAND_NAMES,
    DATA_SOURCES_VERSION,
    INDIA_COMPATIBILITY_NOTICE,
    MODEL_ID,
    PREPROCESSING_VERSION,
    WORLDCOVER_LABELS,
    compute_grid_geometry,
    get_feature_compatibility_matrix,
)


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


def _ramp_rgba(arr: np.ndarray, valid: np.ndarray, c_lo: tuple[int, int, int], c_hi: tuple[int, int, int], alpha: int = 210) -> np.ndarray:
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
    h, w = wc.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for code, rgba in palette.items():
        m = wc == code
        if m.any():
            out[m] = rgba
    return out


def _bands_rgba(bands: np.ndarray) -> np.ndarray:
    h, w = bands.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for k, rgba in BAND_COLORS_RGBA.items():
        m = bands == k
        if m.any():
            out[m] = rgba
    return out


def _safe_grid(arr: np.ndarray | None, decimals: int = 2) -> list[list[float | None]] | None:
    if arr is None:
        return None
    rounded = np.round(arr.astype(np.float64), decimals)
    out: list[list[float | None]] = []
    for row in rounded:
        out.append([None if not np.isfinite(v) else float(v) for v in row])
    return out


def run_region_analysis(
    bbox: list[float],
    grid_size: int = 64,
    *,
    include_sentinel_context: bool = True,
    force_recompute_inference: bool = False,
    offline_only: bool = False,
    on_stage: Callable[[str], None] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run full Phase 10.2 workflow returning `(result_payload, layers_payload)`.

    Executes the EXISTING `fireline.predictive.prevent.environmental_vulnerability()`
    (`within_grid_rank_v1`) directly on acquired/cached real-world inputs.
    """
    timings: dict[str, float] = {}
    t_all = time.perf_counter()

    def stage(name: str) -> None:
        if on_stage is not None:
            on_stage(name)

    stage("validating")
    t0 = time.perf_counter()
    geom = compute_grid_geometry(bbox, grid_size=grid_size)
    timings["validate_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    cached = load_env_bundle(geom["bbox_wgs84"], geom["grid_height"], require_current_hour=not offline_only)
    if cached is not None:
        arrays, env_meta = cached
        data_origin = "cached_real_data"
        sources = env_meta.get("sources") or {}
        timings["acquisition_ms"] = 0.0
    elif offline_only:
        raise FileNotFoundError(
            f"Offline mode requested, but no cached real environmental data exists for BBOX {geom['bbox_wgs84']}."
        )
    else:
        t_acq = time.perf_counter()
        stage("acquiring_terrain")
        ter = fetch_terrain_and_derivatives(geom)
        stage("acquiring_landcover")
        lc = fetch_worldcover(geom)
        stage("acquiring_weather")
        wx = fetch_open_meteo_weather(geom)
        s2 = {"ndvi": None, "provenance": {"available": False, "reason": "Skipped by request."}}
        if include_sentinel_context:
            stage("acquiring_vegetation")
            s2 = fetch_sentinel2_ndvi_optional(geom)
        timings["acquisition_ms"] = round((time.perf_counter() - t_acq) * 1000, 1)

        arrays = {
            "elevation_m": ter["elevation_m"],
            "slope_deg": ter["slope_deg"],
            "aspect_deg": ter["aspect_deg"],
            "terrain_valid": ter["terrain_valid"],
            "worldcover_class": lc["worldcover_class"],
            "fuel_model_40_provisional": lc["fuel_model_40_provisional"],
            "landcover_valid": lc["landcover_valid"],
            "temperature_c": wx["temperature_c"],
            "relative_humidity_pct": wx["relative_humidity_pct"],
            "dewpoint_c": wx["dewpoint_c"],
            "surface_pressure_hpa": wx["surface_pressure_hpa"],
            "wind_speed_ms": wx["wind_speed_ms"],
            "wind_dir_from_deg": wx["wind_dir_from_deg"],
            "precipitation_24h_mm": wx["precipitation_24h_mm"],
            "dead_fm_1h_pct": wx["dead_fm_1h_pct"],
        }
        if s2["ndvi"] is not None:
            arrays["ndvi"] = s2["ndvi"]
        sources = {
            "terrain": ter["provenance"],
            "landcover": lc["provenance"],
            "weather": wx["provenance"],
            "vegetation_context": s2["provenance"],
        }
        save_env_bundle(
            geom["bbox_wgs84"],
            geom["grid_height"],
            arrays,
            {"geom": geom, "sources": sources},
        )
        data_origin = "live_acquired"

    stage("preparing_grid")
    t_prep = time.perf_counter()
    valid_in = arrays["terrain_valid"].astype(bool) & arrays["landcover_valid"].astype(bool)
    fuel_grid = arrays["fuel_model_40_provisional"]
    slope_grid = arrays["slope_deg"]
    moisture_grid = arrays["dead_fm_1h_pct"]
    wind_grid = arrays["wind_speed_ms"]
    temp_grid = arrays["temperature_c"]
    rain_grid = arrays["precipitation_24h_mm"]
    ndvi_grid = arrays.get("ndvi")
    timings["preprocess_ms"] = round((time.perf_counter() - t_prep) * 1000, 1)

    stage("executing_prevent")
    t_inf = time.perf_counter()
    vuln = environmental_vulnerability(
        fuel_model_40=fuel_grid,
        slope_deg=slope_grid,
        dead_fm_1h_pct=moisture_grid,
        wind_speed_ms=wind_grid,
        temperature_c=temp_grid,
        precipitation_24h_mm=rain_grid,
        valid_mask=valid_in,
    )
    timings["inference_ms"] = round((time.perf_counter() - t_inf) * 1000, 1)

    stage("building_overlay")
    t_ov = time.perf_counter()
    q = vuln.relative_percentile
    bands = np.where(vuln.valid, np.digitize(q, [20, 40, 60, 80]) + 1, 0).astype(np.uint8)
    counts = np.bincount(bands.ravel(), minlength=6).tolist()
    valid_count = int(vuln.valid.sum())
    invalid_count = int((~vuln.valid).sum())
    cell_area_km2 = (geom["resolution_x_m"] * geom["resolution_y_m"]) / 1e6

    west, south, east, north = geom["bbox_wgs84"]
    leaflet_bounds = [[south, west], [north, east]]

    layers = {
        "bounds_wgs84": leaflet_bounds,
        "bbox_wgs84": geom["bbox_wgs84"],
        "orientation": "row_0_north_col_0_west",
        "grid_height": geom["grid_height"],
        "grid_width": geom["grid_width"],
        "rasters": {
            "susceptibility": {
                "url": _encode_png_rgba(_bands_rgba(bands)),
                "label": "Relative susceptibility bands (within-grid percentiles)",
                "legend": [
                    {"band": "extreme", "label": "Extreme (80–100)", "color": "#e43822"},
                    {"band": "very_high", "label": "Very high (60–80)", "color": "#fa7926"},
                    {"band": "high", "label": "High (40–60)", "color": "#ffca45"},
                    {"band": "moderate", "label": "Moderate (20–40)", "color": "#c1d561"},
                    {"band": "low", "label": "Low (0–20)", "color": "#2cb99b"},
                    {"band": "invalid", "label": "Non-burnable / nodata", "color": "#5a6676"},
                ],
            },
            "elevation": {
                "url": _encode_png_rgba(_ramp_rgba(arrays["elevation_m"], arrays["terrain_valid"].astype(bool), (28, 56, 72), (225, 240, 232))),
                "label": "Elevation (Copernicus DEM GLO-30, m)",
                "min": round(float(np.nanmin(arrays["elevation_m"])), 1),
                "max": round(float(np.nanmax(arrays["elevation_m"])), 1),
            },
            "slope": {
                "url": _encode_png_rgba(_ramp_rgba(slope_grid, arrays["terrain_valid"].astype(bool), (40, 120, 110), (245, 95, 45))),
                "label": "Terrain slope (degrees)",
                "min": round(float(np.nanmin(slope_grid)), 1),
                "max": round(float(np.nanmax(slope_grid)), 1),
            },
            "land_cover": {
                "url": _encode_png_rgba(_worldcover_rgba(arrays["worldcover_class"])),
                "label": "ESA WorldCover 10 m v200 (2021)",
            },
        },
    }
    if ndvi_grid is not None:
        ndvi_ok = np.isfinite(ndvi_grid)
        layers["rasters"]["ndvi"] = {
            "url": _encode_png_rgba(_ramp_rgba(ndvi_grid, ndvi_ok, (165, 115, 70), (35, 175, 85))),
            "label": "Sentinel-2 L2A NDVI (context only)",
            "min": round(float(np.nanmin(ndvi_grid)), 3),
            "max": round(float(np.nanmax(ndvi_grid)), 3),
        }

    timings["overlay_ms"] = round((time.perf_counter() - t_ov) * 1000, 1)
    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000, 1)

    analysis_id = "prevgeo-" + uuid4().hex[:12]
    layers["analysis_id"] = analysis_id
    now_utc = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    wx_summary = (sources.get("weather") or {}).get("summary") or {
        "temperature_c_mean": round(float(np.nanmean(temp_grid)), 2),
        "relative_humidity_pct_mean": round(float(np.nanmean(arrays["relative_humidity_pct"])), 1),
        "wind_speed_ms_mean": round(float(np.nanmean(wind_grid)), 2),
        "wind_dir_from_deg_mean": round(float(np.nanmean(arrays["wind_dir_from_deg"])), 1),
        "precipitation_24h_mm_mean": round(float(np.nanmean(rain_grid)), 2),
        "dead_fm_1h_pct_mean": round(float(np.nanmean(moisture_grid)), 2),
    }

    band_counts = dict(zip(BAND_NAMES, counts))
    band_areas_km2 = {name: round(cnt * cell_area_km2, 4) for name, cnt in band_counts.items()}

    result = {
        "analysis_id": analysis_id,
        "status": "succeeded",
        "analysis_timestamp_utc": now_utc,
        "model_id": MODEL_ID,
        "model_version": "phase3_v1",
        "preprocessing_version": PREPROCESSING_VERSION,
        "data_sources_version": DATA_SOURCES_VERSION,
        "data_origin": data_origin,
        "inference_origin": "newly_executed",
        "force_recompute_inference": force_recompute_inference,
        "compatibility_status": "experimental_geographically_unvalidated",
        "compatibility_notice": INDIA_COMPATIBILITY_NOTICE,
        "ignition_probability": None,
        "ignition_probability_availability": "unavailable",
        "ignition_probability_blocker": "No validated absolute cell ignition probability model exists.",
        "risk_class_method": "within_grid_percentile_bands_v1",
        "interpretation_note": (
            "Bands rank valid cells RELATIVE to this BBOX only (~20% per band by construction). "
            "Do NOT interpret percentile rank as an absolute probability of ignition or compare ranks directly across different BBOXes."
        ),
        "geometry": geom,
        "valid_cell_count": valid_count,
        "invalid_cell_count": invalid_count,
        "total_cell_count": geom["cell_count"],
        "risk_class_counts": band_counts,
        "risk_class_areas_km2": band_areas_km2,
        "mean_relative_percentile": round(float(np.nanmean(q)), 2) if valid_count else None,
        "max_relative_percentile": round(float(np.nanmax(q)), 2) if valid_count else None,
        "weather_summary": {
            **wx_summary,
            "representation": "interpolated_regional_model_estimate",
            "native_resolution_km": 10,
            "observation_timestamp_utc": (sources.get("weather") or {}).get("observation_timestamp_utc"),
            "moisture_note": "dead_fm_1h_pct is derived via Simard (1968) NFDRS EMC proxy from Open-Meteo T & RH (not observed fm1).",
        },
        "sources": sources,
        "feature_compatibility": get_feature_compatibility_matrix(),
        "warnings": geom["warnings"],
        "limitations": [
            INDIA_COMPATIBILITY_NOTICE,
            "Five percentile bands contain ~20% of valid cells each by mathematical construction; this does NOT imply 20% extreme absolute danger.",
            "Absolute wildfire ignition probability is unavailable (null).",
            "Open-Meteo weather (~9–11 km native grid) is interpolated onto the analysis grid, not independently measured at 100 m.",
        ],
        "timings_ms": timings,
        "worldcover_labels": {str(k): v for k, v in WORLDCOVER_LABELS.items()},
        # Compact cell grids for instant 0 ms client-side cell inspection.
        "cells": {
            "relative_percentile": _safe_grid(q, 1),
            "risk_class": bands.tolist(),
            "valid_mask": vuln.valid.tolist(),
            "elevation_m": _safe_grid(arrays["elevation_m"], 1),
            "slope_deg": _safe_grid(slope_grid, 1),
            "aspect_deg": _safe_grid(arrays["aspect_deg"], 1),
            "worldcover_class": arrays["worldcover_class"].tolist(),
            "fuel_model_40_provisional": fuel_grid.tolist(),
            "temperature_c": _safe_grid(temp_grid, 1),
            "relative_humidity_pct": _safe_grid(arrays["relative_humidity_pct"], 1),
            "wind_speed_ms": _safe_grid(wind_grid, 2),
            "wind_dir_from_deg": _safe_grid(arrays["wind_dir_from_deg"], 0),
            "precipitation_24h_mm": _safe_grid(rain_grid, 2),
            "dead_fm_1h_pct": _safe_grid(moisture_grid, 1),
            "ndvi": _safe_grid(ndvi_grid, 3) if ndvi_grid is not None else None,
        },
    }
    return result, layers
