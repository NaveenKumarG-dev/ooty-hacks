"""Scientific compatibility matrix and active-fire-to-REACT state conversion.

Key scientific invariants:
1. The extracted Pyro Gaurd SegFormer-B0 v1.1 detector predicts instantaneous **active fire**,
   NOT cumulative historical affected area (`farea`).
2. Mapping 20 m active-fire detections onto the 64x64 @ 100 m REACT grid uses **conservative
   binary union (any-hit)** via `rasterio.warp.reproject(..., Resampling.max)` PLUS exact
   per-cell **sub-pixel fire fraction** (`Resampling.average`). Bilinear interpolation of
   categorical fire masks is strictly forbidden.
3. Never silently relabel an active-fire mask as complete cumulative affected area:
   every handover explicitly marks `initial_state_semantics = "active_fire_lower_bound_proxy"`
   (previously burned cool interiors may be missing).
4. Never silently substitute forecasting engines:
   - `logistic+guided_net` (frozen `phase3_v1`) requires ALL of: CONUS `EPSG:5070`,
     validated US Scott & Burgan `FBFM40` fuel map (NOT provisional WorldCover crosswalk),
     and explicit user acknowledgement (`acknowledge_active_fire_proxy=True`).
   - `rothermel_travel_time`, `anisotropic_ca`, and `isotropic_ca` (Phase 2.1 physics engines)
     run globally on a local metric UTM 64x64 @ 100 m grid with explicit warnings when fuels
     come from the provisional ESA WorldCover crosswalk (`acknowledge_provisional_fuels=True`).
   - `phase5_v2`, `adaptive`, `native_rank`, and `history` are blocked for single-frame
     active-fire satellite initialization.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.crs import CRS as RioCRS
from rasterio.transform import Affine, from_origin
from rasterio.warp import Resampling, reproject

from fireline.core.constants import GRID_HEIGHT, GRID_WIDTH, SPATIAL_RESOLUTION_M

ENGINE_COMPATIBILITY_META: dict[str, dict[str, Any]] = {
    "rothermel_travel_time": {
        "model_id": "rothermel_travel_time",
        "label": "Physics-Only · Rothermel Travel-Time (Phase 2.1)",
        "kind": "physics_only",
        "requires_validated_fbfm40": False,
        "requires_conus_5070": False,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "tier": "experimental_physics",
        "description": "Rothermel (1972) + Scott & Burgan (2005) surface ROS with 16-neighbor Dijkstra-CA wavefront solver.",
    },
    "anisotropic_ca": {
        "model_id": "anisotropic_ca",
        "label": "Physics-Only · Anisotropic CA (Phase 2.1)",
        "kind": "physics_only",
        "requires_validated_fbfm40": False,
        "requires_conus_5070": False,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "tier": "experimental_physics",
        "description": "Empirical wind-, slope-, and fuel-aware anisotropic travel-time cellular automaton.",
    },
    "isotropic_ca": {
        "model_id": "isotropic_ca",
        "label": "Physics-Only · Isotropic CA (Phase 2.1)",
        "kind": "physics_only",
        "requires_validated_fbfm40": False,
        "requires_conus_5070": False,
        "supports_retrospective_weather": True,
        "supports_probabilities": False,
        "supports_entropy": False,
        "tier": "experimental_physics",
        "description": "Fuel-gated isotropic spread baseline (no wind/slope bias).",
    },
    "logistic+guided_net": {
        "model_id": "logistic+guided_net",
        "label": "Production Hybrid · logistic+guided_net (phase3_v1, experimental proxy)",
        "kind": "hybrid",
        "requires_validated_fbfm40": True,
        "requires_conus_5070": True,
        "supports_retrospective_weather": True,
        "supports_probabilities": True,
        "supports_entropy": True,
        "tier": "experimental_proxy_conus_only",
        "description": "Frozen Phase 3 hybrid U-Net + logistic gate. Trained on 300 m cumulative FEDS `farea` over CONUS FBFM40 — active-fire initialization is an experimental lower-bound approximation.",
    },
}

BLOCKED_ENGINES: list[dict[str, Any]] = [
    {
        "model_id": "history",
        "reason": "Requires an observed cumulative footprint exactly 12 h prior; unavailable from a single Sentinel-2 overpass.",
    },
    {
        "model_id": "native_rank",
        "reason": "Experimental 300 m native-loss network trained exclusively on PyroStack FEDS cumulative `farea`.",
    },
    {
        "model_id": "phase5_v2",
        "reason": "Retained candidate trained strictly on 300 m cumulative FEDS `farea` + PyroStack FRP; unvalidated on 20 m active-fire masks.",
    },
    {
        "model_id": "adaptive",
        "reason": "Retained candidate calibrated on cumulative FEDS growth gating; unvalidated on active-fire proxy masks.",
    },
]


def _rio_crs(crs_str: str) -> RioCRS:
    if crs_str.startswith("EPSG:"):
        epsg = int(crs_str.split(":", 1)[1])
        if 32601 <= epsg <= 32660:
            return RioCRS.from_proj4(f"+proj=utm +zone={epsg - 32600} +datum=WGS84 +units=m +no_defs")
        if 32701 <= epsg <= 32760:
            return RioCRS.from_proj4(f"+proj=utm +zone={epsg - 32700} +south +datum=WGS84 +units=m +no_defs")
    return RioCRS.from_string(crs_str)


def build_model_window_spec(
    *,
    anchor_lon: float,
    anchor_lat: float,
    target_crs: str,
    window_cells_hw: tuple[int, int] = (GRID_HEIGHT, GRID_WIDTH),
    cell_res_m: float = SPATIAL_RESOLUTION_M,
) -> dict[str, Any]:
    """Build a north-up 64x64 @ 100 m (6.4x6.4 km) model window centered on `(anchor_lon, anchor_lat)`."""
    h, w = window_cells_hw
    to_proj = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    to_wgs = Transformer.from_crs(target_crs, "EPSG:4326", always_xy=True)
    ax, ay = to_proj.transform(anchor_lon, anchor_lat)
    half_w = 0.5 * w * cell_res_m
    half_h = 0.5 * h * cell_res_m
    left = math.floor((ax - half_w) / cell_res_m) * cell_res_m
    top = math.ceil((ay + half_h) / cell_res_m) * cell_res_m
    right = left + w * cell_res_m
    bottom = top - h * cell_res_m
    tr = from_origin(left, top, cell_res_m, cell_res_m)
    bounds_wgs84 = list(to_wgs.transform_bounds(left, bottom, right, top, densify_pts=21, errcheck=True))
    return {
        "crs": target_crs,
        "height": h,
        "width": w,
        "resolution_m": cell_res_m,
        "transform": [float(tr.a), float(tr.b), float(tr.c), float(tr.d), float(tr.e), float(tr.f)],
        "bounds_proj": [float(left), float(bottom), float(right), float(top)],
        "bounds_wgs84": [round(float(x), 6) for x in bounds_wgs84],
        "extent_km": [round((w * cell_res_m) / 1000.0, 2), round((h * cell_res_m) / 1000.0, 2)],
        "anchor_lonlat": [round(float(anchor_lon), 6), round(float(anchor_lat), 6)],
    }


def aggregate_active_fire_to_model_grid(
    *,
    fire_mask_src: np.ndarray,
    observable_mask_src: np.ndarray,
    src_crs: str,
    src_transform: tuple[float, float, float, float, float, float] | Affine,
    window: dict[str, Any],
    selected_region_bbox_lonlat: tuple[float, float, float, float] | None = None,
) -> dict[str, Any]:
    """Conservatively aggregate native 20 m active-fire mask onto the 64x64 @ 100 m model grid.

    Uses:
    - `Resampling.max` (binary union / any-hit) so small valid detections are preserved without
      bilinear smearing.
    - `Resampling.average` to measure exact active-fire sub-cell fraction inside each 100 m cell.
    - Tracks exact in-window vs out-of-window native 20 m fire pixel counts to report clipping honestly.
    """
    src_tr = src_transform if isinstance(src_transform, Affine) else Affine(*src_transform)
    dst_tr = Affine(*window["transform"])
    dst_crs = _rio_crs(window["crs"])
    s_crs = _rio_crs(src_crs)
    h, w = int(window["height"]), int(window["width"])

    # Count native 20 m pixels inside vs outside the projected model window bounds.
    src_h, src_w = fire_mask_src.shape
    rr, cc = np.where(fire_mask_src > 0)
    total_native_fire_px = int(rr.size)
    in_win_native_fire_px = 0
    if total_native_fire_px > 0:
        xs = src_tr.c + (cc + 0.5) * src_tr.a
        ys = src_tr.f + (rr + 0.5) * src_tr.e
        if src_crs != window["crs"]:
            conv = Transformer.from_crs(src_crs, window["crs"], always_xy=True)
            xs, ys = conv.transform(xs, ys)
        left, bottom, right, top = window["bounds_proj"]
        inside = (xs >= left) & (xs < right) & (ys > bottom) & (ys <= top)
        in_win_native_fire_px = int(inside.sum())
    out_win_native_fire_px = total_native_fire_px - in_win_native_fire_px
    window_cov = float(in_win_native_fire_px / max(total_native_fire_px, 1)) if total_native_fire_px > 0 else 0.0

    # Conservative any-hit binary aggregation (categorical — NEVER bilinear!).
    fire_max = np.zeros((h, w), dtype=np.uint8)
    reproject(
        source=(fire_mask_src > 0).astype(np.uint8),
        destination=fire_max,
        src_transform=src_tr,
        src_crs=s_crs,
        src_nodata=None,
        dst_transform=dst_tr,
        dst_crs=dst_crs,
        dst_nodata=0,
        resampling=Resampling.max,
    )
    fire_frac = np.zeros((h, w), dtype=np.float32)
    reproject(
        source=(fire_mask_src > 0).astype(np.float32),
        destination=fire_frac,
        src_transform=src_tr,
        src_crs=s_crs,
        src_nodata=None,
        dst_transform=dst_tr,
        dst_crs=dst_crs,
        dst_nodata=0.0,
        resampling=Resampling.average,
    )
    obs_frac = np.zeros((h, w), dtype=np.float32)
    reproject(
        source=observable_mask_src.astype(np.float32),
        destination=obs_frac,
        src_transform=src_tr,
        src_crs=s_crs,
        src_nodata=None,
        dst_transform=dst_tr,
        dst_crs=dst_crs,
        dst_nodata=0.0,
        resampling=Resampling.average,
    )

    seed_mask_100m = fire_max > 0
    src_px_area_ha = (abs(float(src_tr.a)) * abs(float(src_tr.e))) / 10_000.0
    warnings: list[str] = []
    if out_win_native_fire_px > 0:
        warnings.append(
            f"Clipping warning: {out_win_native_fire_px} of {total_native_fire_px} detected active-fire pixels "
            f"({(1.0 - window_cov)*100:.1f}%) lie OUTSIDE the 6.4×6.4 km REACT computation window."
        )
    if seed_mask_100m.any():
        sub_ha = in_win_native_fire_px * src_px_area_ha
        grid_ha = int(seed_mask_100m.sum()) * 1.0  # 100 m x 100 m = 1.0 ha
        if grid_ha > sub_ha * 1.25:
            warnings.append(
                f"Resolution aggregation note: {in_win_native_fire_px} native 20 m fire pixel(s) "
                f"({sub_ha:.2f} ha footprint) map to {int(seed_mask_100m.sum())} 100 m cell(s) "
                f"({grid_ha:.2f} ha nominal grid area) via conservative any-hit union. "
                "Do not equate each tagged 100 m cell with a fully burning 1 ha physical patch."
            )

    return {
        "seed_mask_100m": seed_mask_100m,
        "fire_fraction_100m": np.clip(fire_frac, 0.0, 1.0),
        "observable_fraction_100m": np.clip(obs_frac, 0.0, 1.0),
        "total_native_fire_pixels": total_native_fire_px,
        "in_window_native_fire_pixels": in_win_native_fire_px,
        "out_of_window_native_fire_pixels": out_win_native_fire_px,
        "window_fire_coverage_fraction": round(window_cov, 4),
        "native_fire_area_in_window_ha": round(in_win_native_fire_px * src_px_area_ha, 4),
        "model_seed_cells_100m": int(seed_mask_100m.sum()),
        "model_seed_nominal_area_km2": round(int(seed_mask_100m.sum()) * 0.01, 4),
        "aggregation_method": "conservative_binary_union_max_with_subcell_fraction",
        "selected_region_bbox_lonlat": list(selected_region_bbox_lonlat) if selected_region_bbox_lonlat else None,
        "warnings": warnings,
    }


def evaluate_engine_compatibility(
    *,
    detection_status: str,
    seed_cells_100m: int,
    fuel_source_tier: str,
    target_crs: str,
    is_conus: bool,
    weather_available: bool,
    terrain_valid_cells: int,
    seed_on_burnable_cells: int,
    weather_forcing_mode: str = "issue_persistence",
    retrospective_weather_available: bool = False,
) -> list[dict[str, Any]]:
    """Return explicit per-engine compatibility decisions with zero silent substitution."""
    results: list[dict[str, Any]] = []
    has_validated_fbfm40 = fuel_source_tier == "validated_conus_fbfm40"

    for mid, meta in ENGINE_COMPATIBILITY_META.items():
        blockers: list[str] = []
        warnings: list[str] = [
            "Initial fire state is an active-fire lower-bound proxy (previously burned cool interior pixels may be missing from optical/SWIR detections)."
        ]
        requires_ack: list[str] = ["acknowledge_active_fire_proxy"]

        if detection_status != "fire_detected":
            blockers.append(f"Cannot run spread forecasting when detection status is '{detection_status}'.")
        if seed_cells_100m <= 0:
            blockers.append("No detected active-fire pixels intersect the 6.4×6.4 km computation window.")
        if terrain_valid_cells < 64:
            blockers.append("Insufficient valid terrain cells inside the computation window.")
        if not weather_available:
            blockers.append("Required origin weather fields are unavailable.")
        if seed_cells_100m > 0 and seed_on_burnable_cells == 0:
            blockers.append(
                "Detected fire pixel(s) fall entirely on non-burnable/water/invalid fuel cells in the mapped fuel layer."
            )
        if weather_forcing_mode == "retrospective_historical_weather" and not retrospective_weather_available:
            blockers.append("Retrospective hourly weather is unavailable for the requested forecast horizon.")

        if meta["requires_conus_5070"] and not (is_conus and target_crs == "EPSG:5070"):
            blockers.append(
                "Hybrid `logistic+guided_net` was trained exclusively on CONUS EPSG:5070 incidents and is not valid outside CONUS."
            )
        if meta["requires_validated_fbfm40"] and not has_validated_fbfm40:
            blockers.append(
                "Hybrid `logistic+guided_net` requires validated US Scott & Burgan FBFM40 fuels; global ESA WorldCover crosswalk is unvalidated and blocked for ML inference."
            )
        if not has_validated_fbfm40:
            warnings.append(
                "Fuel layer uses the provisional, UNVALIDATED ESA WorldCover 10 m → USDA FBFM40 crosswalk (experimental only, especially outside the US / in India)."
            )
            requires_ack.append("acknowledge_provisional_fuels")
        if mid == "logistic+guided_net":
            warnings.append(
                "FRP is unavailable from Sentinel-2 optical/SWIR detections and defaults to 0.0; historical REACT accuracy metrics do NOT apply to this satellite-initialized proxy run."
            )
        if weather_forcing_mode == "retrospective_historical_weather":
            warnings.append(
                "Retrospective weather uses observed reanalysis AFTER the satellite acquisition timestamp (non-causal hindcast)."
            )

        results.append({
            **meta,
            "compatible": len(blockers) == 0,
            "validation_status": "experimental_not_separately_validated",
            "initial_state_semantics": "active_fire_lower_bound_proxy",
            "fuel_source_tier": fuel_source_tier,
            "blocking_reasons": blockers,
            "required_acknowledgements": requires_ack,
            "warnings": warnings,
        })
    return results
