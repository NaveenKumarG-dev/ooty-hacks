"""Strict schemas, BBOX validation, UTM grid geometry, and compatibility metadata for Phase 10.2."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pyproj import Transformer

DEFAULT_MUDUMALAI_CENTER: tuple[float, float] = (11.5800, 76.5700)  # (lat, lon)
# [west, south, east, north] in WGS84 — proposed ~6.4 x 6.4 km forest-region selection,
# NOT an official Mudumalai protected-area boundary.
DEFAULT_MUDUMALAI_BBOX: tuple[float, float, float, float] = (
    76.5407,
    11.5512,
    76.5993,
    11.6088,
)
DEFAULT_REGION_NAME = "Mudumalai Forest Region (Proposed Selection, Tamil Nadu, India)"

PREPROCESSING_VERSION = "prevent_geo_v1.0.0"
DATA_SOURCES_VERSION = "copdem30+wc2021v200+openmeteo+s2l2a_opt"
MODEL_ID = "within_grid_rank_v1"

MIN_SIDE_KM = 0.5
MAX_AREA_KM2 = 2500.0
MAX_ASPECT_RATIO = 6.0
DEFAULT_GRID_DIM = 64
MIN_GRID_DIM = 16
MAX_GRID_DIM = 128

# Copernicus DEM GLO-30 and ESA WorldCover coverage bounds (conservative).
MIN_LAT = -60.0
MAX_LAT = 83.0

# Strict provider allowlist (prevents SSRF / arbitrary URL fetching).
ALLOWED_HOSTS: frozenset[str] = frozenset({
    "copernicus-dem-30m.s3.amazonaws.com",
    "esa-worldcover.s3.eu-central-1.amazonaws.com",
    "api.open-meteo.com",
    "earth-search.aws.element84.com",
    "sentinel-cogs.s3.us-west-2.amazonaws.com",
})

WORLDCOVER_LABELS: dict[int, str] = {
    0: "No data",
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}

# PROVISIONAL, UNVALIDATED crosswalk from global ESA WorldCover 10 m land cover
# to USDA Scott & Burgan (2005) FBFM40 surface fuel model codes.
# NEVER represent this as a validated Indian fuel model map!
WORLDCOVER_TO_FBFM40_PROVISIONAL: dict[int, tuple[int, str]] = {
    10: (161, "TU1 (provisional understory timber)"),
    20: (142, "SH2 (provisional moderate load shrub)"),
    30: (102, "GR2 (provisional low load dry climate grass)"),
    40: (101, "GR1 (provisional sparse agricultural/short grass)"),
    50: (91, "NB1 (non-burnable urban/built-up)"),
    60: (99, "NB9 (non-burnable bare/rock/sparse)"),
    70: (92, "NB2 (non-burnable snow/ice)"),
    80: (98, "NB8 (non-burnable water)"),
    90: (103, "GR3 (provisional coarse wetland grass)"),
    95: (98, "NB8 (non-burnable mangrove/tidal)"),
    100: (181, "TL1 (provisional low compact litter)"),
}

INDIA_COMPATIBILITY_NOTICE = (
    "EXPERIMENTAL / GEOGRAPHICALLY UNVALIDATED FOR INDIA: within_grid_rank_v1 is executed on "
    "real Copernicus DEM GLO-30 terrain, real Open-Meteo weather (with Simard 1968 NFDRS EMC "
    "proxy for 1-h dead fuel moisture), and a PROVISIONAL ESA WorldCover 10 m -> USDA FBFM40 "
    "crosswalk. This is NOT a validated Indian fuel model map or an absolute ignition probability."
)

BAND_NAMES = ("invalid", "low", "moderate", "high", "very_high", "extreme")
BAND_COLORS_RGBA: dict[int, tuple[int, int, int, int]] = {
    0: (90, 102, 118, 120),    # invalid / non-burnable / nodata
    1: (44, 185, 155, 195),    # low (0-20th pct)
    2: (193, 213, 97, 195),    # moderate (20-40th)
    3: (255, 202, 69, 200),    # high (40-60th)
    4: (250, 121, 38, 210),    # very high (60-80th)
    5: (228, 56, 34, 220),     # extreme (80-100th)
}


class RegionValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: list[float] = Field(..., min_length=4, max_length=4, description="[west, south, east, north] in WGS84")
    grid_size: int | None = Field(default=DEFAULT_GRID_DIM, ge=MIN_GRID_DIM, le=MAX_GRID_DIM)

    @field_validator("bbox")
    @classmethod
    def finite_bbox(cls, v: list[float]) -> list[float]:
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in v):
            raise ValueError("Bounding box coordinates must be finite numbers.")
        return [float(x) for x in v]


class RegionAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: list[float] = Field(..., min_length=4, max_length=4, description="[west, south, east, north] in WGS84")
    grid_size: int | None = Field(default=DEFAULT_GRID_DIM, ge=MIN_GRID_DIM, le=MAX_GRID_DIM)
    include_sentinel_context: bool = Field(default=True)
    force_recompute_inference: bool = Field(
        default=False,
        description="When true, re-execute PREVENT on cached/live inputs instead of returning cached inference output.",
    )
    offline_only: bool = Field(
        default=False,
        description="When true, forbid outbound HTTP calls and rely strictly on validated local disk cache.",
    )
    sync: bool = Field(default=False, description="Optional synchronous execution for testing.")

    @field_validator("bbox")
    @classmethod
    def finite_bbox(cls, v: list[float]) -> list[float]:
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in v):
            raise ValueError("Bounding box coordinates must be finite numbers.")
        return [float(x) for x in v]


def select_utm_epsg(lat_center: float, lon_center: float) -> int:
    """Return WGS84 UTM EPSG code covering (lat_center, lon_center)."""
    zone = max(1, min(60, int((lon_center + 180.0) // 6.0) + 1))
    return (32600 + zone) if lat_center >= 0.0 else (32700 + zone)


def normalize_bbox(bbox: list[float] | tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    return tuple(round(float(x), 6) for x in bbox)  # type: ignore[return-value]


def validate_bbox(bbox: list[float] | tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Validate WGS84 [west, south, east, north] bounds strictly."""
    if len(bbox) != 4:
        raise ValueError("Expected exactly 4 coordinates: [west, south, east, north].")
    west, south, east, north = (float(x) for x in bbox)
    if any(not math.isfinite(x) for x in (west, south, east, north)):
        raise ValueError("Bounding box coordinates must be finite numbers.")
    if not (-180.0 <= west <= 180.0 and -180.0 <= east <= 180.0):
        raise ValueError("Longitude must be within [-180, 180] degrees.")
    if not (-90.0 <= south <= 90.0 and -90.0 <= north <= 90.0):
        raise ValueError("Latitude must be within [-90, 90] degrees.")
    if west > east:
        raise ValueError("Antimeridian crossing or inverted longitude is unsupported (west must be < east).")
    if west == east or south == north:
        raise ValueError("Zero-area bounding box is invalid.")
    if south > north:
        raise ValueError("Inverted latitude is invalid (south must be < north).")
    if south < MIN_LAT or north > MAX_LAT:
        raise ValueError(
            f"Latitude [{south:.4f}, {north:.4f}] outside supported Copernicus DEM / WorldCover range [{MIN_LAT}, {MAX_LAT}]."
        )
    return (west, south, east, north)


def compute_grid_geometry(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int = DEFAULT_GRID_DIM,
) -> dict[str, Any]:
    """Validate BBOX and compute exact projected metric grid geometry (no degree-as-meter distortion)."""
    west, south, east, north = validate_bbox(bbox)
    grid_size = max(MIN_GRID_DIM, min(MAX_GRID_DIM, int(grid_size)))
    lat_c = 0.5 * (south + north)
    lon_c = 0.5 * (west + east)
    epsg = select_utm_epsg(lat_c, lon_c)
    crs = f"EPSG:{epsg}"

    to_utm = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    # Sample perimeter corners + midpoints for accurate projected bounding extent.
    sample_lons = [west, lon_c, east, east, east, lon_c, west, west]
    sample_lats = [south, south, south, lat_c, north, north, north, lat_c]
    xs, ys = to_utm.transform(sample_lons, sample_lats)
    xmin, xmax = float(min(xs)), float(max(xs))
    ymin, ymax = float(min(ys)), float(max(ys))
    width_m = xmax - xmin
    height_m = ymax - ymin
    area_km2 = (width_m * height_m) / 1e6

    if width_m < MIN_SIDE_KM * 1000.0 or height_m < MIN_SIDE_KM * 1000.0:
        raise ValueError(
            f"Selected region is too small ({width_m/1000:.2f} × {height_m/1000:.2f} km); "
            f"minimum side length is {MIN_SIDE_KM:.1f} km."
        )
    if area_km2 > MAX_AREA_KM2:
        raise ValueError(
            f"Selected region is too large ({area_km2:.1f} km²); maximum supported area is {MAX_AREA_KM2:.0f} km²."
        )
    aspect = max(width_m, height_m) / max(1.0, min(width_m, height_m))
    if aspect > MAX_ASPECT_RATIO:
        raise ValueError(
            f"Bounding box aspect ratio ({aspect:.1f}:1) exceeds maximum supported ratio ({MAX_ASPECT_RATIO:.0f}:1)."
        )

    # Preserve exact non-distorted projected cell sizes on the requested grid_size × grid_size mesh.
    grid_w = grid_size
    grid_h = grid_size
    dx_m = width_m / grid_w
    dy_m = height_m / grid_h

    # Note any deviation from canonical 100 m × 100 m square cells.
    warnings: list[str] = []
    rel_aniso = abs(dx_m - dy_m) / max(dx_m, dy_m)
    if rel_aniso > 0.10:
        warnings.append(
            f"Non-square grid cells ({dx_m:.1f} m × {dy_m:.1f} m) due to rectangular BBOX mapped to {grid_h}×{grid_w}."
        )
    if abs(dx_m - 100.0) > 15.0 or abs(dy_m - 100.0) > 15.0:
        warnings.append(
            f"Actual cell resolution ({dx_m:.1f} m × {dy_m:.1f} m) differs from the canonical 100 m Phase 6 resolution."
        )
    if dx_m < 30.0 or dy_m < 30.0:
        warnings.append(
            f"Cell size ({dx_m:.1f} m × {dy_m:.1f} m) is finer than native 30 m Copernicus DEM GLO-30 resolution; terrain is bilinearly interpolated."
        )
    warnings.append(
        "Weather fields from Open-Meteo (~9–11 km native resolution) are interpolated over this grid and do NOT represent independent 100 m measurements."
    )

    is_india = 6.0 <= lat_c <= 37.5 and 68.0 <= lon_c <= 97.5
    if is_india:
        warnings.append(
            "India region detected: fuel codes use an experimental, unvalidated ESA WorldCover 10 m -> FBFM40 crosswalk."
        )

    is_default = all(
        abs(a - b) <= 1e-4 for a, b in zip((west, south, east, north), DEFAULT_MUDUMALAI_BBOX)
    )

    # Required tile identifiers for preflight validation & provenance.
    dem_tiles = [
        f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
        for lat in range(math.floor(south), math.floor(north) + 1)
        for lon in range(math.floor(west), math.floor(east) + 1)
    ]
    wc_tiles = [
        f"{'N' if lat0 >= 0 else 'S'}{abs(lat0):02d}{'E' if lon0 >= 0 else 'W'}{abs(lon0):03d}"
        for lat0 in range(3 * math.floor(south / 3), 3 * math.floor(north / 3) + 1, 3)
        for lon0 in range(3 * math.floor(west / 3), 3 * math.floor(east / 3) + 1, 3)
    ]

    return {
        "bbox_wgs84": [west, south, east, north],
        "center_wgs84": [round(lat_c, 6), round(lon_c, 6)],
        "is_default_mudumalai": is_default,
        "is_india_region": is_india,
        "projected_crs": crs,
        "projected_bounds": [round(xmin, 2), round(ymin, 2), round(xmax, 2), round(ymax, 2)],
        "width_m": round(width_m, 2),
        "height_m": round(height_m, 2),
        "area_km2": round(area_km2, 4),
        "grid_height": grid_h,
        "grid_width": grid_w,
        "cell_count": grid_h * grid_w,
        "resolution_x_m": round(dx_m, 2),
        "resolution_y_m": round(dy_m, 2),
        "cell_area_ha": round((dx_m * dy_m) / 10000.0, 4),
        "dem_tiles": dem_tiles,
        "worldcover_tiles": wc_tiles,
        "orientation": "row_0_north_col_0_west",
        "warnings": warnings,
        "compatibility_status": "experimental_geographically_unvalidated",
        "compatibility_notice": INDIA_COMPATIBILITY_NOTICE,
    }


def get_feature_compatibility_matrix() -> list[dict[str, str]]:
    """Return authoritative PREVENT feature compatibility matrix for API & docs."""
    return [
        {
            "feature": "fuel_model_40",
            "original_source": "LANDFIRE FBFM40 (US CONUS, 30 m)",
            "original_units": "Scott & Burgan (2005) code",
            "proposed_source": "ESA WorldCover 10 m v200 (2021) provisional crosswalk",
            "proposed_units": "Mapped FBFM40 code (provisional)",
            "resampling": "nearest-neighbour (categorical)",
            "verdict": "PROVISIONAL_UNVALIDATED",
            "limitation": "Land cover != calibrated surface fuel model; unvalidated for Indian forests.",
        },
        {
            "feature": "slope_deg",
            "original_source": "PyroStack / USGS DEM (30 m -> 100 m)",
            "original_units": "degrees [0, 90)",
            "proposed_source": "Copernicus DEM GLO-30 (30 m AWS Open Data COG)",
            "proposed_units": "degrees [0, 90) derived in UTM meters",
            "resampling": "bilinear elevation -> central-difference gradient",
            "verdict": "COMPATIBLE",
            "limitation": "DSM includes canopy top height offset (~5-20 m over dense forest).",
        },
        {
            "feature": "dead_fm_1h_pct",
            "original_source": "HRRR / NFDRS fuel moisture (~3 km)",
            "original_units": "% dry weight",
            "proposed_source": "Simard (1968) NFDRS Equilibrium Moisture Content proxy from Open-Meteo T/RH",
            "proposed_units": "% dry weight (EMC proxy)",
            "resampling": "bilinear weather -> point/grid EMC formula",
            "verdict": "PROXY_APPROXIMATION",
            "limitation": "Approximates equilibrium only; omits rain-saturation lag, solar heating, and canopy shading.",
        },
        {
            "feature": "wind_speed_ms",
            "original_source": "HRRR / GridMET 10 m wind (~3-4 km)",
            "original_units": "m/s",
            "proposed_source": "Open-Meteo 10 m wind speed (~9-11 km IFS/ICON/GFS)",
            "proposed_units": "m/s",
            "resampling": "IDW interpolation across 5 BBOX sample points",
            "verdict": "COMPATIBLE_COARSE_RES",
            "limitation": "Coarser native grid (~9-11 km); not independent 100 m wind observations.",
        },
        {
            "feature": "temperature_c",
            "original_source": "GridMET / HRRR 2 m air temperature",
            "original_units": "°C",
            "proposed_source": "Open-Meteo 2 m temperature (~9-11 km)",
            "proposed_units": "°C",
            "resampling": "IDW interpolation across 5 BBOX sample points",
            "verdict": "COMPATIBLE_COARSE_RES",
            "limitation": "Uniform or near-uniform across small 6.4 km BBOX (midrank ~50).",
        },
        {
            "feature": "precipitation_24h_mm",
            "original_source": "GridMET / HRRR 24 h cumulative precip",
            "original_units": "mm / 24 h",
            "proposed_source": "Open-Meteo trailing 24 completed hourly precipitation sum",
            "proposed_units": "mm / 24 h",
            "resampling": "IDW interpolation across 5 BBOX sample points",
            "verdict": "COMPATIBLE_COARSE_RES",
            "limitation": "Coarse model reanalysis/nowcast precipitation, not local rain gauges.",
        },
        {
            "feature": "ndvi (optional context)",
            "original_source": "Not used by within_grid_rank_v1",
            "original_units": "unitless [-1, 1]",
            "proposed_source": "Sentinel-2 L2A (Element84 Earth Search STAC, B04/B08, cloud < 25%)",
            "proposed_units": "unitless [-1, 1]",
            "resampling": "bilinear COG window",
            "verdict": "CONTEXT_ONLY",
            "limitation": "Displayed for vegetation context only; NEVER substituted for dead_fm_1h_pct.",
        },
    ]
