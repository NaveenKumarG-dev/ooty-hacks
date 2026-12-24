"""Georeferenced satellite & forecast overlay generators (EPSG:3857 nearest/bilinear)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
from rasterio.transform import Affine
from rasterio.warp import Resampling
from scipy.ndimage import binary_erosion

from fireline.react_historical.geospatial import encode_rgba_png, warp_rgba_to_leaflet

DEFAULT_FIRE_RGB: tuple[int, int, int] = (255, 69, 28)
DEFAULT_OVERLAY_OPACITY: float = 0.72
NATURAL_RGB_GAMMA: float = 1.0 / 2.2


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


def _natural_rgb_hi(rgb_f32: np.ndarray, valid_mask: np.ndarray) -> tuple[float, float]:
    """Compute display-only natural-color DN stretch bounds from valid RGB reflectance.

    Standard Sentinel-2 true-color scaling uses [0, 2500] DN (0.00–0.25 BOA reflectance)
    with sRGB gamma 1/2.2 for vegetated land. Bright cloud/snow/desert scenes (p98 > 3000)
    adaptively expand `hi` up to 12000 DN so bright structure stays distinguishable rather
    than clipping to uniform white. Never mutates model input tensors.
    """
    vals = rgb_f32[valid_mask]
    if vals.size == 0:
        return 0.0, 2500.0
    p98 = float(np.percentile(vals, 98.0))
    hi = 2500.0 if p98 <= 3000.0 else min(12000.0, max(2500.0, round(p98 * 1.05, 1)))
    return 0.0, hi


def render_native_natural_rgb_rgba(
    arr6: np.ndarray,
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Build exact native-grid north-up natural-color RGBA (R=B04, G=B03, B=B02) — display only."""
    if arr6.ndim != 3 or arr6.shape[0] < 3:
        raise ValueError(f"Missing required RGB bands (B02/B03/B04); got shape {arr6.shape}.")
    h, w = int(arr6.shape[1]), int(arr6.shape[2])
    if valid_mask.shape != (h, w):
        raise ValueError(f"valid_mask shape {valid_mask.shape} does not match raster {(h, w)}.")
    if not valid_mask.any():
        raise ValueError("No valid RGB pixels available for rendering.")

    rgb = np.stack([arr6[2], arr6[1], arr6[0]], axis=-1).astype(np.float32)  # B04, B03, B02
    lo, hi = _natural_rgb_hi(rgb, valid_mask)
    norm = np.clip((rgb - lo) / max(1.0, hi - lo), 0.0, 1.0)
    disp = np.clip(np.round((norm ** NATURAL_RGB_GAMMA) * 255.0), 0, 255).astype(np.uint8)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = disp
    rgba[..., 3] = np.where(valid_mask, 255, 0).astype(np.uint8)
    cfg = {
        "rgb_bands": ["B04", "B03", "B02"],
        "channel_indices_in_stack": [2, 1, 0],
        "stretch_mode": "sentinel2_natural_color_display_only",
        "display_dn_lo": lo,
        "display_dn_hi": hi,
        "gamma": round(NATURAL_RGB_GAMMA, 4),
        "mask_color_rgb": list(DEFAULT_FIRE_RGB),
        "mask_outline": "1px_inner_boundary_no_dilation",
        "default_overlay_opacity": DEFAULT_OVERLAY_OPACITY,
        "orientation": "row_0_north_native_projected_crs",
        "resampling_mask_to_display": "none (exact 1:1 native 20 m pixel grid)",
    }
    return rgba, cfg


def build_fire_overlay_rgba(
    fire_mask: np.ndarray,
    *,
    color_rgb: tuple[int, int, int] = DEFAULT_FIRE_RGB,
    fill_alpha: int = 185,
    outline_alpha: int = 255,
) -> np.ndarray:
    """Build exact native-grid RGBA active-fire overlay with ZERO dilation/enlargement.

    Uses 8-connected inner-boundary erosion (`mask & ~binary_erosion(mask)`) so thin outlines
    sit strictly inside predicted fire pixels without enlarging geographical footprints.
    """
    if fire_mask.ndim != 2:
        raise ValueError(f"Expected 2D fire_mask, got shape {fire_mask.shape}.")
    h, w = fire_mask.shape
    m = fire_mask > 0
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    if not m.any():
        return rgba
    interior = m & binary_erosion(m, structure=np.ones((3, 3), dtype=bool), border_value=0)
    boundary = m & (~interior)
    rgba[interior] = (color_rgb[0], color_rgb[1], color_rgb[2], int(np.clip(fill_alpha, 0, 255)))
    rgba[boundary] = (color_rgb[0], color_rgb[1], color_rgb[2], int(np.clip(outline_alpha, 0, 255)))
    return rgba


def composite_annotated_rgb_png(
    rgb_rgba: np.ndarray,
    fire_mask: np.ndarray,
    *,
    opacity: float = DEFAULT_OVERLAY_OPACITY,
    color_rgb: tuple[int, int, int] = DEFAULT_FIRE_RGB,
) -> bytes:
    """Alpha-composite native fire mask onto identical RGB composite at requested opacity."""
    op = float(np.clip(opacity, 0.0, 1.0))
    fill_a = int(round(255.0 * op))
    outline_a = int(round(255.0 * min(1.0, op + 0.28))) if op > 0.0 else 0
    ov = build_fire_overlay_rgba(fire_mask, color_rgb=color_rgb, fill_alpha=fill_a, outline_alpha=outline_a)

    out = rgb_rgba.astype(np.float32).copy()
    ov_f = ov.astype(np.float32)
    src_a = ov_f[..., 3:4] / 255.0
    dst_a = out[..., 3:4] / 255.0
    out_a = src_a + dst_a * (1.0 - src_a)
    safe_a = np.maximum(out_a, 1e-6)
    out[..., :3] = (ov_f[..., :3] * src_a + out[..., :3] * dst_a * (1.0 - src_a)) / safe_a
    out[..., 3:4] = out_a * 255.0
    return encode_rgba_png(np.clip(np.round(out), 0, 255).astype(np.uint8))


def build_native_comparison_artifacts(
    *,
    arr6: np.ndarray,
    valid_mask: np.ndarray,
    fire_mask: np.ndarray,
    cache_dir: Path | None = None,
    scene_id: str | None = None,
    bbox_wgs84: list[float] | None = None,
    rad_tag: str = "zbo1",
) -> dict[str, Any]:
    """Generate aligned original RGB PNG (disk-cached only) + live active-fire overlay PNG."""
    rgb_rgba, cfg = render_native_natural_rgb_rgba(arr6, valid_mask)
    rgb_from_cache = False
    rgb_png: bytes | None = None
    cache_path: Path | None = None

    if cache_dir is not None and scene_id:
        bkey = ",".join(f"{float(x):.5f}" for x in (bbox_wgs84 or []))
        ckey_raw = f"{scene_id}|{bkey}|{rad_tag}|{cfg['display_dn_lo']}|{cfg['display_dn_hi']}|{cfg['gamma']}|{arr6.shape[1]}x{arr6.shape[2]}"
        ckey = hashlib.sha256(ckey_raw.encode("utf-8")).hexdigest()[:20]
        cache_path = cache_dir / "rgb_composites" / f"{ckey}.png"
        if cache_path.is_file():
            rgb_png = cache_path.read_bytes()
            rgb_from_cache = True
        else:
            rgb_png = encode_rgba_png(rgb_rgba)
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(rgb_png)
    else:
        rgb_png = encode_rgba_png(rgb_rgba)

    overlay_rgba = build_fire_overlay_rgba(fire_mask)
    overlay_png = encode_rgba_png(overlay_rgba)
    seg_id = hashlib.sha256(np.ascontiguousarray(fire_mask, dtype=np.uint8).tobytes()).hexdigest()[:16]

    return {
        "rgb_rgba": rgb_rgba,
        "original_rgb_png": rgb_png,
        "fire_overlay_png": overlay_png,
        "image_config": cfg,
        "rgb_composite_from_cache": rgb_from_cache,
        "segmentation_result_id": seg_id,
    }
