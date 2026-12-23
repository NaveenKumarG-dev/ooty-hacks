"""Georeferenced satellite & forecast overlay generators (EPSG:3857 nearest/bilinear)."""

from __future__ import annotations

from typing import Any

import numpy as np
from rasterio.transform import Affine
from rasterio.warp import Resampling

from fireline.react_historical.geospatial import warp_rgba_to_leaflet


def _stretch_uint8(band: np.ndarray, valid: np.ndarray, lo: float = 0.0, hi: float = 3500.0) -> np.ndarray:
    scaled = (np.clip(band.astype(np.float32), lo, hi) - lo) / max(1.0, hi - lo)
    out = np.clip(np.round(scaled * 255.0), 0, 255).astype(np.uint8)
    out[~valid] = 0
    return out


def colorize_s2_true_color(arr6: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """True-color RGB (B04, B03, B02) preview stretched [0, 3500] DN for human inspection only."""
    h, w = valid.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 0] = _stretch_uint8(arr6[2], valid, 0.0, 3500.0)  # B04 Red
    rgba[..., 1] = _stretch_uint8(arr6[1], valid, 0.0, 3500.0)  # B03 Green
    rgba[..., 2] = _stretch_uint8(arr6[0], valid, 0.0, 3500.0)  # B02 Blue
    rgba[..., 3] = np.where(valid, 255, 0).astype(np.uint8)
    return rgba


def colorize_s2_swir_false_color(arr6: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """SWIR active-fire highlight composite (R=B12, G=B11, B=B04) — vivid orange/red on hot flames."""
    h, w = valid.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 0] = _stretch_uint8(arr6[5], valid, 0.0, 8000.0)  # B12 SWIR-2
    rgba[..., 1] = _stretch_uint8(arr6[4], valid, 0.0, 6000.0)  # B11 SWIR-1
    rgba[..., 2] = _stretch_uint8(arr6[2], valid, 0.0, 3500.0)  # B04 Red
    rgba[..., 3] = np.where(valid, 255, 0).astype(np.uint8)
    return rgba


def colorize_cloud_invalid(cloud_mask: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Show SCL cloud/shadow pixels (cool translucent slate-blue) and NoData borders."""
    h, w = valid_mask.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[cloud_mask & valid_mask] = (140, 180, 220, 130)
    rgba[~valid_mask] = (40, 48, 62, 120)
    return rgba


def build_detection_overlays(
    *,
    arr6: np.ndarray,
    fire_mask: np.ndarray,
    low_conf_mask: np.ndarray,
    prob_map: np.ndarray,
    valid_mask: np.ndarray,
    observable_mask: np.ndarray,
    cloud_mask: np.ndarray,
    src_crs: str,
    src_transform: tuple[float, float, float, float, float, float],
    max_dim: int = 640,
) -> dict[str, Any]:
    """Warp all native 20 m detection rasters into north-up EPSG:3857 Leaflet overlays."""
    tr = Affine(*src_transform)
    # 1. True-color preview
    rgb_ov = warp_rgba_to_leaflet(
        colorize_s2_true_color(arr6, valid_mask), tr, src_crs, max_dim=max_dim, resampling=Resampling.bilinear
    )
    # 2. SWIR false-color composite
    swir_ov = warp_rgba_to_leaflet(
        colorize_s2_swir_false_color(arr6, valid_mask), tr, src_crs, max_dim=max_dim, resampling=Resampling.bilinear
    )
    # 3. Confirmed active-fire mask (bright crimson-magenta to stand out from forecast orange/yellow!)
    h, w = fire_mask.shape
    det_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    det_rgba[fire_mask > 0] = (255, 45, 85, 240)
    det_ov = warp_rgba_to_leaflet(det_rgba, tr, src_crs, max_dim=max_dim, resampling=Resampling.nearest)

    # 4. Low-confidence watchlist [0.30, 0.60)
    lc_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    lc_rgba[low_conf_mask > 0] = (255, 196, 61, 210)
    lc_ov = warp_rgba_to_leaflet(lc_rgba, tr, src_crs, max_dim=max_dim, resampling=Resampling.nearest)

    # 5. Fire probability map (floor at 0.08 to keep crisp sparse fire visibility)
    from fireline.react_historical.geospatial import colorize_probability

    prob_ov = warp_rgba_to_leaflet(
        colorize_probability(prob_map, observable_mask, floor=0.08),
        tr,
        src_crs,
        max_dim=max_dim,
        resampling=Resampling.nearest,
    )

    # 6. Cloud / invalid pixels
    cld_ov = None
    if cloud_mask.any() or (~valid_mask).any():
        cld_ov = warp_rgba_to_leaflet(
            colorize_cloud_invalid(cloud_mask, valid_mask), tr, src_crs, max_dim=max_dim, resampling=Resampling.nearest
        )

    return {
        "true_color_rgb": rgb_ov,
        "swir_false_color": swir_ov,
        "active_fire_mask": det_ov,
        "low_conf_watchlist": lc_ov,
        "fire_probability": prob_ov,
        "cloud_invalid_mask": cld_ov,
    }
