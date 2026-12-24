"""Geospatially exact raster/vector helpers for Phase 10.4 interactive CONTAIN.

Reuses `fireline.react_historical.geospatial` so overlays are pixel-aligned with
REACT maps on Web Mercator (`EPSG:3857`). Precomputes ONE nearest-neighbor warp
index lookup per scenario so encoding 72x2 discrete frames takes <1 ms per frame.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Any

import numpy as np
from pyproj import Transformer
from rasterio.transform import Affine
from rasterio.warp import Resampling, calculate_default_transform, reproject

from fireline.react_historical.geospatial import (
    bounds_to_geojson_polygon_4326,
    build_wind_vectors_geojson,
    colorize_canopy,
    colorize_elevation,
    colorize_fuel_group,
    colorize_slope,
    warp_rgba_to_leaflet,
)

GRID_H = 64
GRID_W = 64

# Consistent fire-state colors across Uncontrolled & Controlled maps (RGBA)
COLOR_UNBURNED = (0, 0, 0, 0)
COLOR_BURNING = (255, 62, 36, 230)       # bright vermilion active burning
COLOR_BURNED = (158, 72, 42, 195)        # ember-rust cumulative affected/burned
COLOR_NON_BURNABLE = (70, 88, 108, 75)   # subtle slate
COLOR_INVALID = (30, 38, 50, 90)
COLOR_INITIAL_FIRE = (255, 52, 48, 235)
COLOR_CONTROL_LINE = (56, 232, 198, 245)  # crisp teal firebreak
COLOR_RETARDANT = (232, 92, 184, 185)     # magenta retardant drop
COLOR_WATER = (72, 186, 255, 165)         # cyan water drop

# Single-map diff colors
COLOR_BOTH_AFFECTED = (180, 96, 56, 175)
COLOR_AVOIDED_BY_CONTROL = (46, 230, 182, 230)   # green-teal saved cells
COLOR_WORSE_UNDER_CONTROL = (255, 86, 102, 230)  # coral-red worse cells
COLOR_INITIAL_DIFF = (139, 156, 181, 180)


def _encode_png_rgba(rgba: np.ndarray) -> bytes:
    """Pure-stdlib fast RGBA PNG encoder (zero PIL dependency)."""
    h, w, c = rgba.shape
    if c != 4:
        raise ValueError("Expected RGBA array")
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw, level=1)  # fast compression for snappy playback

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


@dataclass(frozen=True)
class GridGeoContext:
    """Precomputed CRS transforms and EPSG:3857 nearest-neighbor index lookup for one 64x64 grid."""

    crs: str
    transform: Affine
    transform_tuple: tuple[float, float, float, float, float, float]
    bounds_wgs84: list[float]  # [south, west, north, east] for Leaflet L.imageOverlay
    bounds_bbox_wgs84: list[float]  # [west, south, east, north]
    window_geojson: dict[str, Any]
    cell_centers_lat: np.ndarray  # (64, 64) float64
    cell_centers_lon: np.ndarray  # (64, 64) float64
    # Fast warp lookup: dst_flat_idx -> src_flat_idx (or -1 if outside grid)
    dst_h: int
    dst_w: int
    lookup_r: np.ndarray  # (dst_h, dst_w) int16
    lookup_c: np.ndarray  # (dst_h, dst_w) int16
    is_synthetic_local: bool = False

    def rc_to_latlon(self, row: int, col: int) -> tuple[float, float]:
        r = max(0, min(GRID_H - 1, int(row)))
        c = max(0, min(GRID_W - 1, int(col)))
        return (round(float(self.cell_centers_lat[r, c]), 6), round(float(self.cell_centers_lon[r, c]), 6))

    def latlon_to_rc(self, lat: float, lon: float) -> tuple[int, int] | None:
        """Inverse project WGS84 click point into (row, col) inside 64x64 grid (or None if outside)."""
        to_src = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        x, y = to_src.transform(lon, lat, errcheck=True)
        col_f, row_f = (~self.transform) * (x, y)
        r = int(np.floor(row_f))
        c = int(np.floor(col_f))
        if 0 <= r < GRID_H and 0 <= c < GRID_W:
            return (r, c)
        return None

    def encode_rgba_png(self, rgba_64: np.ndarray) -> bytes:
        """Warp (64, 64, 4) uint8 RGBA into north-up EPSG:3857 PNG bytes via O(1) precomputed lookup."""
        dst = np.zeros((self.dst_h, self.dst_w, 4), dtype=np.uint8)
        inside = (self.lookup_r >= 0) & (self.lookup_c >= 0)
        dst[inside] = rgba_64[self.lookup_r[inside], self.lookup_c[inside]]
        return _encode_png_rgba(dst)


def build_grid_geo_context(
    src_crs: str,
    transform_tuple: tuple[float, float, float, float, float, float],
    *,
    is_synthetic_local: bool = False,
) -> GridGeoContext:
    """Build exact Web Mercator lookup and cell-center WGS84 coordinates for a 64x64 @ 100 m grid."""
    tr = Affine(*transform_tuple)
    to_wgs = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    to_3857 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)

    # Projected bounds
    x0, y0 = tr * (0, 0)
    x1, y1 = tr * (GRID_W, GRID_H)
    left, right = min(x0, x1), max(x0, x1)
    bottom, top = min(y0, y1), max(y0, y1)

    dst_tr, dst_w, dst_h = calculate_default_transform(
        src_crs, "EPSG:3857", GRID_W, GRID_H, left, bottom, right, top, resolution=None
    )
    # Upsample slightly for crisp cell boundaries when zoomed in (min 256 px wide)
    scale = 1.0
    if dst_w < 256:
        scale = 256.0 / float(max(1, dst_w))
        dst_w = int(round(dst_w * scale))
        dst_h = int(round(dst_h * scale))
        dst_tr = Affine(dst_tr.a / scale, dst_tr.b, dst_tr.c, dst_tr.d, dst_tr.e / scale, dst_tr.f)

    # Encode (row * 64 + col + 1) into int32 raster and reproject with nearest neighbor
    src_idx = (np.arange(GRID_H * GRID_W, dtype=np.int32).reshape(GRID_H, GRID_W) + 1)
    dst_idx = np.zeros((dst_h, dst_w), dtype=np.int32)
    reproject(
        source=src_idx,
        destination=dst_idx,
        src_transform=tr,
        src_crs=src_crs,
        dst_transform=dst_tr,
        dst_crs="EPSG:3857",
        resampling=Resampling.nearest,
        dst_nodata=0,
    )
    valid = dst_idx > 0
    lookup_r = np.full((dst_h, dst_w), -1, dtype=np.int16)
    lookup_c = np.full((dst_h, dst_w), -1, dtype=np.int16)
    zero_based = dst_idx[valid] - 1
    lookup_r[valid] = (zero_based // GRID_W).astype(np.int16)
    lookup_c[valid] = (zero_based % GRID_W).astype(np.int16)

    # Warped EPSG:3857 bounds -> EPSG:4326 [[south, west], [north, east]]
    mx0, my_top = dst_tr * (0, 0)
    mx1, my_bot = dst_tr * (dst_w, dst_h)
    west, south = to_wgs_from_3857 = to_3857.transform(min(mx0, mx1), min(my_bot, my_top), errcheck=True)
    east, north = to_3857.transform(max(mx0, mx1), max(my_bot, my_top), errcheck=True)

    # Cell centers
    rr, cc = np.indices((GRID_H, GRID_W))
    cx, cy = tr * (cc + 0.5, rr + 0.5)
    lons, lats = to_wgs.transform(cx, cy, errcheck=True)

    # True rotated window polygon in WGS84
    corners_proj = [tr * (0, 0), tr * (GRID_W, 0), tr * (GRID_W, GRID_H), tr * (0, GRID_H), tr * (0, 0)]
    corners_wgs = [list(to_wgs.transform(px, py, errcheck=True)) for px, py in corners_proj]
    window_geojson = {
        "type": "FeatureCollection",
        "crs_standard": "EPSG:4326",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [corners_wgs]},
                "properties": {"role": "contain_simulation_domain", "grid": "64x64@100m", "src_crs": src_crs},
            }
        ],
    }

    return GridGeoContext(
        crs=src_crs,
        transform=tr,
        transform_tuple=tuple(float(v) for v in transform_tuple),
        bounds_wgs84=[float(south), float(west), float(north), float(east)],
        bounds_bbox_wgs84=[float(west), float(south), float(east), float(north)],
        window_geojson=window_geojson,
        cell_centers_lat=np.asarray(lats, dtype=np.float64),
        cell_centers_lon=np.asarray(lons, dtype=np.float64),
        dst_h=dst_h,
        dst_w=dst_w,
        lookup_r=lookup_r,
        lookup_c=lookup_c,
        is_synthetic_local=is_synthetic_local,
    )


def colorize_sim_state(
    state: np.ndarray,
    *,
    firebreak_mask: np.ndarray | None = None,
    water_mask: np.ndarray | None = None,
    retardant_mask: np.ndarray | None = None,
    show_non_burnable: bool = False,
) -> np.ndarray:
    """Render a (64,64) discrete WildfireSimEnv state plus active intervention buffers."""
    rgba = np.zeros((GRID_H, GRID_W, 4), dtype=np.uint8)
    if show_non_burnable:
        rgba[state == 3] = COLOR_NON_BURNABLE
        rgba[state == 4] = COLOR_INVALID
    rgba[state == 2] = COLOR_BURNED
    rgba[state == 1] = COLOR_BURNING
    if water_mask is not None and water_mask.any():
        rgba[water_mask & (state == 0)] = COLOR_WATER
    if retardant_mask is not None and retardant_mask.any():
        rgba[retardant_mask & (state == 0)] = COLOR_RETARDANT
    if firebreak_mask is not None and firebreak_mask.any():
        rgba[firebreak_mask] = COLOR_CONTROL_LINE
    return rgba


def colorize_diff_state(
    initial_mask: np.ndarray,
    uncontrolled_state: np.ndarray,
    controlled_state: np.ndarray,
    *,
    firebreak_mask: np.ndarray | None = None,
    mode: str = "diff",
) -> np.ndarray:
    """Compare uncontrolled vs controlled burned/burning masks over identical valid grid."""
    init = initial_mask.astype(bool)
    unc = (uncontrolled_state == 1) | (uncontrolled_state == 2)
    ctrl = (controlled_state == 1) | (controlled_state == 2)
    avoided = unc & ~ctrl
    worse = ctrl & ~unc
    both = (unc & ctrl) & ~init

    rgba = np.zeros((GRID_H, GRID_W, 4), dtype=np.uint8)
    if mode == "avoided":
        rgba[avoided] = COLOR_AVOIDED_BY_CONTROL
        rgba[worse] = COLOR_WORSE_UNDER_CONTROL
    else:
        rgba[init] = COLOR_INITIAL_DIFF
        rgba[both] = COLOR_BOTH_AFFECTED
        rgba[avoided] = COLOR_AVOIDED_BY_CONTROL
        rgba[worse] = COLOR_WORSE_UNDER_CONTROL
    if firebreak_mask is not None and firebreak_mask.any():
        rgba[firebreak_mask] = COLOR_CONTROL_LINE
    return rgba


def colorize_initial_fire(mask: np.ndarray) -> np.ndarray:
    rgba = np.zeros((GRID_H, GRID_W, 4), dtype=np.uint8)
    rgba[mask.astype(bool)] = COLOR_INITIAL_FIRE
    return rgba


def colorize_terrain_barriers(valid_mask: np.ndarray, water_mask: np.ndarray, blocked_mask: np.ndarray, slope_deg: np.ndarray) -> np.ndarray:
    rgba = np.zeros((GRID_H, GRID_W, 4), dtype=np.uint8)
    steep = np.isfinite(slope_deg) & (slope_deg > 25.0)
    rgba[steep & valid_mask] = (212, 168, 72, 105)
    rgba[(slope_deg > 42.0) & valid_mask] = (196, 86, 62, 145)
    rgba[water_mask] = (56, 132, 224, 175)
    rgba[blocked_mask] = (160, 74, 210, 175)
    rgba[~valid_mask] = (28, 36, 46, 130)
    return rgba


def build_static_env_pngs(
    geo: GridGeoContext,
    initial_fire: np.ndarray,
    valid_mask: np.ndarray,
    elevation_m: np.ndarray,
    slope_deg: np.ndarray,
    fuel_code_40: np.ndarray,
    canopy_cover_pct: np.ndarray | None,
    water_mask: np.ndarray,
    blocked_mask: np.ndarray,
) -> dict[str, bytes]:
    elev_rgba, _, _ = colorize_elevation(elevation_m, valid_mask)
    slp_rgba, _, _ = colorize_slope(slope_deg, valid_mask)
    fuel_rgba, _ = colorize_fuel_group(fuel_code_40, valid_mask)
    out = {
        "initial_fire": geo.encode_rgba_png(colorize_initial_fire(initial_fire)),
        "elevation_m": geo.encode_rgba_png(elev_rgba),
        "slope_deg": geo.encode_rgba_png(slp_rgba),
        "fuel_group": geo.encode_rgba_png(fuel_rgba),
        "terrain_barriers": geo.encode_rgba_png(
            colorize_terrain_barriers(valid_mask, water_mask, blocked_mask, slope_deg)
        ),
    }
    if canopy_cover_pct is not None:
        out["canopy_cover_pct"] = geo.encode_rgba_png(colorize_canopy(canopy_cover_pct, valid_mask))
    return out
