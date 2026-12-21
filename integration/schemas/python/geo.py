"""Reference Python geospatial & array conversion utilities for FIRELINE.

Standardizes:
- Row-major 64x64 grid ordering (row 0 = northmost/top, col 0 = westmost/left)
- Rasterio affine transforms (a, b, c, d, e, f)
- Cell center coordinate mapping in projected CRS (EPSG:5070)
- WGS84 (EPSG:4326) coordinate conversion & RFC 7946 GeoJSON [lon, lat] ordering
- Meteorological FROM wind direction -> (u_east, v_north) vectors
- NumPy <-> JSON-safe 2D nested arrays (replacing NaN/Inf with null)
- Flattened row-major Float32Array buffer packing/unpacking
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


def array_to_json_grid(
    arr: np.ndarray,
    *,
    decimals: int | None = 4,
    as_int: bool = False,
    as_bool: bool = False,
) -> list[list[Any]]:
    """Convert a 2D NumPy array to JSON-safe row-major nested list (NaN/Inf -> None)."""
    if arr.ndim != 2:
        raise ValueError(f"Expected 2D array, got shape {arr.shape}")
    if as_bool:
        return [[bool(v) for v in row] for row in arr]
    out: list[list[Any]] = []
    for row in arr:
        out_row: list[Any] = []
        for val in row:
            fv = float(val)
            if not math.isfinite(fv):
                out_row.append(None)
            elif as_int:
                out_row.append(int(round(fv)))
            elif decimals is not None:
                out_row.append(round(fv, decimals))
            else:
                out_row.append(fv)
        out.append(out_row)
    return out


def json_grid_to_array(
    grid: list[list[float | int | bool | None]],
    dtype: Any = np.float32,
) -> np.ndarray:
    """Convert a JSON nested 2D array (with None for missing) back to a NumPy array."""
    if dtype == np.bool_ or dtype is bool:
        return np.array([[bool(v) if v is not None else False for v in row] for row in grid], dtype=bool)
    return np.array([[np.nan if v is None else float(v) for v in row] for row in grid], dtype=dtype)


def flatten_row_major(grid: np.ndarray) -> np.ndarray:
    """Flatten (H, W) array in C/row-major order -> length H*W buffer (index = row * W + col)."""
    if grid.ndim != 2:
        raise ValueError(f"Expected 2D array, got shape {grid.shape}")
    return np.ascontiguousarray(grid).ravel(order="C")


def unflatten_row_major(buf: np.ndarray, height: int = 64, width: int = 64) -> np.ndarray:
    """Restore row-major flat buffer of length height*width to (height, width)."""
    arr = np.asarray(buf)
    if arr.size != height * width:
        raise ValueError(f"Buffer length {arr.size} != {height * width}")
    return arr.reshape((height, width), order="C")


def cell_center_crs(
    row: float,
    col: float,
    transform: tuple[float, float, float, float, float, float],
) -> tuple[float, float]:
    """Return projected CRS (x, y) of cell center (row, col).

    Supports general rasterio affine tuples (a, b, c, d, e, f):
      x = c + (col + 0.5) * a + (row + 0.5) * b
      y = f + (col + 0.5) * d + (row + 0.5) * e
    For north-up 100 m grids: a = 100, b = 0, d = 0, e = -100.
    """
    a, b, c, d, e, f = transform
    x = c + (col + 0.5) * a + (row + 0.5) * b
    y = f + (col + 0.5) * d + (row + 0.5) * e
    return float(x), float(y)


def crs_to_cell_index(
    x: float,
    y: float,
    transform: tuple[float, float, float, float, float, float],
) -> tuple[float, float]:
    """Inverse affine transform: projected (x, y) -> fractional (row, col)."""
    a, b, c, d, e, f = transform
    det = a * e - b * d
    if abs(det) < 1e-12:
        raise ValueError("Singular affine transform")
    dx = x - c
    dy = y - f
    col = (e * dx - b * dy) / det - 0.5
    row = (-d * dx + a * dy) / det - 0.5
    return float(row), float(col)


def crs_to_wgs84(
    x: float,
    y: float,
    source_crs: str = "EPSG:5070",
) -> tuple[float, float]:
    """Transform projected (x, y) to WGS84 (lon, lat) — RFC 7946 GeoJSON order."""
    from pyproj import Transformer

    tr = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
    lon, lat = tr.transform(x, y)
    return float(lon), float(lat)


def bounds_to_wgs84(
    bounds: tuple[float, float, float, float],
    source_crs: str = "EPSG:5070",
) -> tuple[float, float, float, float]:
    """Convert projected bounds (left, bottom, right, top) to WGS84 (min_lon, min_lat, max_lon, max_lat)."""
    left, bottom, right, top = bounds
    corners = [
        crs_to_wgs84(left, bottom, source_crs),
        crs_to_wgs84(right, bottom, source_crs),
        crs_to_wgs84(right, top, source_crs),
        crs_to_wgs84(left, top, source_crs),
    ]
    lons = [p[0] for p in corners]
    lats = [p[1] for p in corners]
    return (min(lons), min(lats), max(lons), max(lats))


def cell_to_wgs84(
    row: float,
    col: float,
    transform: tuple[float, float, float, float, float, float],
    source_crs: str = "EPSG:5070",
) -> tuple[float, float]:
    """Convert grid cell coordinates (row, col) to WGS84 [lon, lat]."""
    x, y = cell_center_crs(row, col, transform)
    return crs_to_wgs84(x, y, source_crs)


def wind_met_from_to_uv(speed_ms: float, dir_from_deg: float) -> tuple[float, float]:
    """Convert meteorological FROM wind direction (deg CW from True North) to (u_east, v_north).

    - 0/360 deg (from North) -> blowing South: (0, -speed)
    - 90 deg (from East) -> blowing West: (-speed, 0)
    - 180 deg (from South) -> blowing North: (0, +speed)
    - 270 deg (from West) -> blowing East: (+speed, 0)
    """
    phi = math.radians(dir_from_deg)
    return -speed_ms * math.sin(phi), -speed_ms * math.cos(phi)


def mask_to_geojson_polygons(
    mask: np.ndarray,
    transform: tuple[float, float, float, float, float, float],
    source_crs: str = "EPSG:5070",
    properties: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert a binary 2D grid mask into an EPSG:4326 GeoJSON FeatureCollection of polygons."""
    from affine import Affine
    from pyproj import Transformer
    from rasterio.features import shapes
    from shapely.geometry import mapping, shape
    from shapely.ops import transform as shp_transform

    aff = Affine(*transform)
    tr = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
    features = []
    binary = (np.asarray(mask) > 0).astype(np.uint8)
    for geom, val in shapes(binary, mask=(binary == 1), transform=aff):
        if val == 1:
            poly = shp_transform(tr.transform, shape(geom))
            features.append(
                {
                    "type": "Feature",
                    "geometry": mapping(poly),
                    "properties": dict(properties or {}),
                }
            )
    return {
        "type": "FeatureCollection",
        "crs_standard": "EPSG:4326",
        "source_crs": source_crs,
        "features": features,
    }
