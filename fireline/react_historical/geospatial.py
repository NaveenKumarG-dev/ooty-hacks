"""Geospatially exact EPSG:5070 -> EPSG:3857 raster overlays and WGS84 vector helpers.

CRITICAL GEOSPATIAL RULE:
Leaflet `L.imageOverlay` places pixels linearly in Web Mercator (`EPSG:3857`).
PyroStack uses `EPSG:5070` (Albers Equal Area Conic), which has significant meridian
convergence rotation relative to true north across CONUS. We therefore warp every
overlay raster from `EPSG:5070` into north-up `EPSG:3857` using `rasterio.warp.reproject`
(nearest-neighbor for masks/categories/crisp cells), and then transform the *warped*
EPSG:3857 bounding box into EPSG:4326 for Leaflet.
"""

from __future__ import annotations

import base64
import math
import struct
import zlib
from typing import Any

import numpy as np
from pyproj import Geod, Transformer
from rasterio.features import shapes
from rasterio.transform import Affine
from rasterio.warp import Resampling, calculate_default_transform, reproject
from shapely.geometry import mapping, shape
from shapely.ops import transform

_TO_WGS_FROM_5070 = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True)
_TO_WGS_FROM_3857 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)


def encode_rgba_png(rgba: np.ndarray) -> bytes:
    """Fast stdlib RGBA PNG encoder (no Pillow dependency required)."""
    if rgba.ndim != 3 or rgba.shape[2] != 4 or rgba.dtype != np.uint8:
        raise ValueError(f"Expected (H, W, 4) uint8 RGBA image, got {rgba.shape} {rgba.dtype}")
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[row].tobytes() for row in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


def warp_rgba_to_leaflet(
    rgba_src: np.ndarray,
    src_transform: Affine | tuple[float, float, float, float, float, float],
    src_crs: str = "EPSG:5070",
    *,
    max_dim: int = 384,
    resampling: Resampling = Resampling.nearest,
) -> dict[str, Any]:
    """Warp an RGBA uint8 raster in `src_crs` to north-up EPSG:3857 and return a Leaflet overlay spec."""
    tr = src_transform if isinstance(src_transform, Affine) else Affine(*src_transform)
    h, w, _ = rgba_src.shape
    left, top = tr.c, tr.f
    right = left + tr.a * w
    bottom = top + tr.e * h

    dst_tr, dst_w, dst_h = calculate_default_transform(
        src_crs, "EPSG:3857", w, h, left, bottom, right, top
    )
    # Keep crisp pixel alignment at reasonable payload size (upscale tiny native grids >= 2x? Keep crisp nearest!)
    scale = min(1.0, max_dim / max(dst_w, dst_h)) if max(dst_w, dst_h) > max_dim else (
        2.0 if max(dst_w, dst_h) <= 128 else 1.0
    )
    out_w = max(1, int(round(dst_w * scale)))
    out_h = max(1, int(round(dst_h * scale)))
    dst_tr = Affine(
        dst_tr.a * (dst_w / out_w),
        0.0,
        dst_tr.c,
        0.0,
        dst_tr.e * (dst_h / out_h),
        dst_tr.f,
    )

    dst = np.zeros((4, out_h, out_w), dtype=np.uint8)
    src = np.moveaxis(rgba_src, -1, 0).copy()
    reproject(
        source=src,
        destination=dst,
        src_transform=tr,
        src_crs=src_crs,
        src_nodata=None,
        dst_transform=dst_tr,
        dst_crs="EPSG:3857",
        dst_nodata=0,
        resampling=resampling,
    )
    rgba_dst = np.moveaxis(dst, 0, -1)
    # Compute exact EPSG:4326 bounds of the WARPED EPSG:3857 raster
    w_left, w_top = dst_tr.c, dst_tr.f
    w_right = w_left + dst_tr.a * out_w
    w_bottom = w_top + dst_tr.e * out_h
    lon_w, lat_s = _TO_WGS_FROM_3857.transform(w_left, w_bottom, errcheck=True)
    lon_e, lat_n = _TO_WGS_FROM_3857.transform(w_right, w_top, errcheck=True)
    png_bytes = encode_rgba_png(rgba_dst)
    return {
        "data_url": "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii"),
        "bounds_leaflet": [[float(lat_s), float(lon_w)], [float(lat_n), float(lon_e)]],
        "epsg3857_bounds": [float(w_left), float(w_bottom), float(w_right), float(w_top)],
        "width": out_w,
        "height": out_h,
        "source_shape": [h, w],
        "source_res_m": [abs(float(tr.a)), abs(float(tr.e))],
        "resampling": "nearest" if resampling == Resampling.nearest else "bilinear",
        "bytes": len(png_bytes),
    }


def bounds_to_geojson_polygon_4326(
    bounds_5070: tuple[float, float, float, float] | list[float],
    *,
    src_crs: str = "EPSG:5070",
    steps_per_edge: int = 16,
    **properties: Any,
) -> dict[str, Any]:
    """Densify a projected rectangle along all 4 edges so Albers curvature is exact in WGS84."""
    left, bottom, right, top = map(float, bounds_5070)
    tr = _TO_WGS_FROM_5070 if src_crs == "EPSG:5070" else Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    ring_proj: list[tuple[float, float]] = []
    for i in range(steps_per_edge):
        f = i / steps_per_edge
        ring_proj.append((left + f * (right - left), bottom))
    for i in range(steps_per_edge):
        f = i / steps_per_edge
        ring_proj.append((right, bottom + f * (top - bottom)))
    for i in range(steps_per_edge):
        f = i / steps_per_edge
        ring_proj.append((right - f * (right - left), top))
    for i in range(steps_per_edge):
        f = i / steps_per_edge
        ring_proj.append((left, top - f * (top - bottom)))
    ring_proj.append(ring_proj[0])
    ring_wgs = [list(tr.transform(x, y, errcheck=True)) for x, y in ring_proj]
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [ring_wgs]},
        "properties": properties,
    }


def mask_to_geojson_4326(
    mask: np.ndarray,
    src_transform: Affine | tuple[float, float, float, float, float, float],
    *,
    src_crs: str = "EPSG:5070",
    **properties: Any,
) -> dict[str, Any]:
    """Convert a boolean raster mask in `src_crs` to an exact WGS84 GeoJSON FeatureCollection."""
    tr = src_transform if isinstance(src_transform, Affine) else Affine(*src_transform)
    proj_to_wgs = _TO_WGS_FROM_5070 if src_crs == "EPSG:5070" else Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    m = np.asarray(mask, dtype=bool)
    features = []
    if m.any():
        for geom, _ in shapes(m.astype(np.uint8), mask=m, transform=tr):
            wgs_geom = transform(proj_to_wgs.transform, shape(geom))
            features.append(
                {
                    "type": "Feature",
                    "id": None,
                    "geometry": mapping(wgs_geom),
                    "properties": properties,
                }
            )
    return {
        "type": "FeatureCollection",
        "crs_standard": "EPSG:4326",
        "source_crs": src_crs,
        "features": features,
    }


# ---------- Scientific RGBA Colorizers (honest discrete palettes) ----------

def _lerp_palette(values: np.ndarray, stops: list[tuple[float, tuple[int, int, int, int]]], valid: np.ndarray) -> np.ndarray:
    h, w = values.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    v = np.clip(values, stops[0][0], stops[-1][0])
    for i in range(len(stops) - 1):
        lo, c0 = stops[i]
        hi, c1 = stops[i + 1]
        sel = valid & (v >= lo) & (v <= hi if i == len(stops) - 2 else v < hi)
        if not sel.any():
            continue
        t = (v[sel] - lo) / max(1e-9, hi - lo)
        for ch in range(4):
            out[sel, ch] = np.clip(np.round(c0[ch] + t * (c1[ch] - c0[ch])), 0, 255).astype(np.uint8)
    return out


def colorize_mask(mask: np.ndarray, color: tuple[int, int, int, int]) -> np.ndarray:
    h, w = mask.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    m = np.asarray(mask, dtype=bool)
    rgba[m] = color
    return rgba


def colorize_probability(prob: np.ndarray, valid: np.ndarray | None = None, floor: float = 0.02) -> np.ndarray:
    """Colorize raw model probabilities [0, 1] without smoothing or hiding low values."""
    v = np.ones_like(prob, dtype=bool) if valid is None else valid.astype(bool)
    v = v & np.isfinite(prob) & (prob >= floor)
    stops = [
        (0.02, (98, 42, 130, 85)),
        (0.15, (186, 56, 98, 155)),
        (0.35, (238, 108, 44, 200)),
        (0.65, (255, 190, 56, 225)),
        (1.00, (255, 245, 175, 240)),
    ]
    return _lerp_palette(np.nan_to_num(prob, nan=0.0), stops, v)


def colorize_entropy(bits: np.ndarray, valid: np.ndarray | None = None, floor: float = 0.05) -> np.ndarray:
    v = np.ones_like(bits, dtype=bool) if valid is None else valid.astype(bool)
    v = v & np.isfinite(bits) & (bits >= floor)
    stops = [
        (0.05, (64, 52, 128, 70)),
        (0.35, (118, 88, 212, 150)),
        (0.70, (171, 138, 255, 205)),
        (1.00, (226, 204, 255, 235)),
    ]
    return _lerp_palette(np.nan_to_num(bits, nan=0.0), stops, v)


def colorize_elevation(elev_m: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, float, float]:
    ok = valid & np.isfinite(elev_m)
    if not ok.any():
        return np.zeros((*elev_m.shape, 4), dtype=np.uint8), 0.0, 0.0
    lo = float(np.nanmin(elev_m[ok]))
    hi = float(np.nanmax(elev_m[ok]))
    norm = (elev_m - lo) / max(1.0, hi - lo)
    stops = [
        (0.0, (28, 66, 62, 220)),
        (0.35, (72, 122, 82, 220)),
        (0.65, (158, 136, 92, 220)),
        (0.85, (176, 152, 136, 220)),
        (1.0, (232, 236, 240, 225)),
    ]
    return _lerp_palette(np.nan_to_num(norm, nan=0.0), stops, ok), lo, hi


def colorize_slope(slope_deg: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, float, float]:
    ok = valid & np.isfinite(slope_deg)
    if not ok.any():
        return np.zeros((*slope_deg.shape, 4), dtype=np.uint8), 0.0, 0.0
    stops = [
        (0.0, (32, 114, 116, 190)),
        (10.0, (112, 178, 96, 205)),
        (22.0, (255, 198, 72, 220)),
        (35.0, (238, 102, 42, 230)),
        (55.0, (194, 38, 42, 240)),
    ]
    return _lerp_palette(np.nan_to_num(slope_deg, nan=0.0), stops, ok), float(np.nanmin(slope_deg[ok])), float(np.nanmax(slope_deg[ok]))


def colorize_canopy(canopy_pct: np.ndarray, valid: np.ndarray) -> np.ndarray:
    ok = valid & np.isfinite(canopy_pct)
    stops = [
        (0.0, (24, 36, 48, 145)),
        (25.0, (44, 96, 78, 190)),
        (60.0, (40, 148, 92, 215)),
        (100.0, (22, 196, 112, 230)),
    ]
    return _lerp_palette(np.nan_to_num(canopy_pct, nan=0.0), stops, ok)


def colorize_fuel_group(fuel_code_40: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
    """Categorical Scott & Burgan FBFM40 group colorizer (strictly nearest-neighbor)."""
    codes = np.rint(np.nan_to_num(fuel_code_40, nan=99.0)).astype(np.int32)
    rgba = np.zeros((*codes.shape, 4), dtype=np.uint8)
    counts: dict[str, int] = {}
    groups = [
        ("non_burnable", (codes >= 91) & (codes <= 99), (82, 96, 114, 175)),
        ("grass", (codes >= 101) & (codes <= 109), (218, 202, 96, 210)),
        ("grass_shrub", (codes >= 121) & (codes <= 124), (218, 162, 74, 210)),
        ("shrub", (codes >= 141) & (codes <= 149), (206, 108, 62, 215)),
        ("timber_understory", (codes >= 161) & (codes <= 165), (72, 152, 96, 215)),
        ("timber_litter", (codes >= 181) & (codes <= 189), (38, 106, 78, 215)),
        ("slash_blowdown", (codes >= 201) & (codes <= 204), (156, 98, 142, 215)),
    ]
    for name, sel, col in groups:
        m = valid & sel
        cnt = int(m.sum())
        if cnt > 0:
            rgba[m] = col
            counts[name] = cnt
    return rgba, counts


def colorize_evaluation_diff(
    init_mask: np.ndarray,
    pred_cum: np.ndarray,
    obs_cum: np.ndarray,
    valid: np.ndarray,
) -> np.ndarray:
    """Colorize retrospective comparison classes on native 300 m valid cells.

    - Initial observed (t0): slate (#8b9cb5)
    - TP predicted new growth: emerald (#2ee6b6)
    - FP false-positive predicted growth: coral-red (#ff6b6b)
    - FN missed observed growth: sky-blue (#58a6ff)
    """
    h, w = valid.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    init = init_mask.astype(bool) & valid
    pred_new = pred_cum.astype(bool) & ~init_mask.astype(bool) & valid
    obs_new = obs_cum.astype(bool) & ~init_mask.astype(bool) & valid
    rgba[init] = (139, 156, 181, 185)
    rgba[pred_new & obs_new] = (46, 230, 182, 230)  # TP
    rgba[pred_new & ~obs_new] = (255, 107, 107, 220)  # FP
    rgba[~pred_new & obs_new] = (88, 166, 255, 225)  # FN
    return rgba


_GEOD_WGS84 = Geod(ellps="WGS84")


def build_wind_vectors_geojson(
    wind_speed_ms: np.ndarray,
    wind_dir_from_true_deg: np.ndarray,
    src_transform: Affine | tuple[float, float, float, float, float, float],
    *,
    src_crs: str = "EPSG:5070",
    step: int = 16,
) -> dict[str, Any]:
    """Build sparse WGS84 GeoJSON wind arrow features showing direction wind blows TOWARD.

    Advances the arrow tip along the true WGS84 geodesic at azimuth ``(wind_dir_from + 180) % 360``
    so projected-grid meridian convergence (e.g. ~17 deg in California for EPSG:5070) never skews
    displayed arrow orientation relative to true north on Web Mercator maps.
    """
    tr = src_transform if isinstance(src_transform, Affine) else Affine(*src_transform)
    proj_to_wgs = _TO_WGS_FROM_5070 if src_crs == "EPSG:5070" else Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    h, w = wind_speed_ms.shape
    features = []
    for r in range(step // 2, h, step):
        for c in range(step // 2, w, step):
            ws = float(wind_speed_ms[r, c])
            wd = float(wind_dir_from_true_deg[r, c])
            if not (math.isfinite(ws) and math.isfinite(wd)):
                continue
            cx, cy = tr * (c + 0.5, r + 0.5)
            lon0, lat0 = proj_to_wgs.transform(cx, cy, errcheck=True)
            # Meteorological FROM true north -> direction wind blows TOWARD true north
            wd_from = wd % 360.0
            wind_to_deg = (wd_from + 180.0) % 360.0
            length_m = min(900.0, max(280.0, ws * 85.0))
            lon1, lat1, _ = _GEOD_WGS84.fwd(lon0, lat0, wind_to_deg, length_m)
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [[lon0, lat0], [lon1, lat1]]},
                    "properties": {
                        "wind_speed_ms": round(ws, 2),
                        "wind_dir_from_deg": round(wd_from, 1),
                        "wind_to_deg": round(wind_to_deg, 1),
                    },
                }
            )
    return {"type": "FeatureCollection", "crs_standard": "EPSG:4326", "features": features}
