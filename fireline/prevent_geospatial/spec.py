"""Strict schemas, BBOX validation, UTM grid geometry, and compatibility metadata for Phase 10.2."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pyproj import Transformer

from fireline.demo_scenario import (
    MUDUMALAI_BBOX,
    MUDUMALAI_CENTER,
    MUDUMALAI_REGION_NAME,
    get_kelly_bbox,
    get_kelly_center,
)

DEFAULT_MUDUMALAI_CENTER: tuple[float, float] = MUDUMALAI_CENTER  # (lat, lon)
# [west, south, east, north] in WGS84 — proposed ~6.4 x 6.4 km forest-region selection,
# NOT an official Mudumalai protected-area boundary.
DEFAULT_MUDUMALAI_BBOX: tuple[float, float, float, float] = MUDUMALAI_BBOX
DEFAULT_REGION_NAME = MUDUMALAI_REGION_NAME

# Canonical Phase 10.8 unified historical replay BBOX sourced from default_scenario.json.
DEFAULT_KELLY_BBOX: tuple[float, float, float, float] = get_kelly_bbox()
DEFAULT_KELLY_CENTER: tuple[float, float] = get_kelly_center()
DEFAULT_KELLY_REGION_NAME = "Kelly Fire (Smith River Complex, Del Norte County, California, USA)"

PREPROCESSING_VERSION = "prevent_geo_v2.0.0"
DATA_SOURCES_VERSION = "copdem30+wc2021v200+om_cffdrs+s2l2a_ndmi"
LEGACY_MODEL_ID = "within_grid_rank_v1"
MODEL_ID = "cffdrs_fwi_v3"
SUPPORTED_HORIZONS_HOURS: tuple[int, ...] = (0, 24, 48, 72, 96)
DEFAULT_SPINUP_DAYS = 120
MAX_SPINUP_DAYS = 365

IGNITION_PROBABILITY_MESSAGE = "Calibrated ignition probability is not available for this region."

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
    "archive-api.open-meteo.com",
    "previous-runs-api.open-meteo.com",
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
    "SCIENTIFIC SCOPE & LIMITATIONS FOR INDIA: Primary fire-weather danger uses the independently "
    "implemented Canadian Forest Fire Weather Index System (CFFDRS/FWI, Van Wagner 1987) driven by "
    "Open-Meteo ERA5 reanalysis, previous-runs gap bridge, and forecast weather (~9–11 km native resolution) "
    "at 12:00 local solar time with trailing 24 h precipitation, classified with fixed EFFIS/GWIS 2021 "
    "thresholds. These externally established thresholds have NOT been locally calibrated for Indian "
    "vegetation and climate, and FWI is NOT an ignition probability. Local landscape (DEM/slope, ESA "
    "WorldCover 10 m, Sentinel-2 NDVI/NDMI) is presented separately without unvalidated multiplication. "
    "Legacy relative susceptibility (within_grid_rank_v1) remains optional and uses a provisional, "
    "unvalidated WorldCover -> USDA FBFM40 crosswalk."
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
    horizon_hours: int = Field(
        default=0,
        description="Requested forecast horizon in hours: 0 (current), 24, 48, 72, or 96.",
    )
    analysis_date: str | None = Field(
        default=None,
        description="Optional historical target date (YYYY-MM-DD) for causal historical assessment.",
    )
    spinup_days: int = Field(
        default=DEFAULT_SPINUP_DAYS,
        ge=15,
        le=MAX_SPINUP_DAYS,
        description="Historical spin-up days used to initialize FFMC/DMC/DC before target date.",
    )
    include_sentinel_context: bool = Field(default=True)
    include_legacy_relative: bool = Field(default=True)
    force_recompute_inference: bool = Field(
        default=False,
        description="When true, re-execute PREVENT v3 calculations on cached/live inputs.",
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

    @field_validator("horizon_hours")
    @classmethod
    def valid_horizon(cls, v: int) -> int:
        if v not in SUPPORTED_HORIZONS_HOURS:
            raise ValueError(f"Unsupported forecast horizon {v}h. Allowed: {list(SUPPORTED_HORIZONS_HOURS)}.")
        return int(v)

    @field_validator("analysis_date")
    @classmethod
    def valid_date(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        from datetime import date as _date
        _date.fromisoformat(v)
        return v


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
        "Weather fields from Open-Meteo (~9–25 km native resolution) are assigned from the nearest native weather grid cell (never fabricated sub-grid ripples) and do NOT represent independent 100 m measurements."
    )

    is_india = 6.0 <= lat_c <= 37.5 and 68.0 <= lon_c <= 97.5
    if is_india:
        warnings.append(
            "India region detected: EFFIS/GWIS fire-weather thresholds are externally established and NOT locally calibrated for Indian vegetation and climate."
        )

    is_default = all(
        abs(a - b) <= 1e-4 for a, b in zip((west, south, east, north), DEFAULT_MUDUMALAI_BBOX)
    )
    is_default_kelly = all(
        abs(a - b) <= 1e-4 for a, b in zip((west, south, east, north), DEFAULT_KELLY_BBOX)
    )
    is_conus = 24.0 <= lat_c <= 50.0 and -125.5 <= lon_c <= -66.0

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
        "is_default_kelly": is_default_kelly,
        "is_india_region": is_india,
        "is_conus_region": is_conus,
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
    """Return authoritative PREVENT v3 feature provenance & India compatibility matrix."""
    return [
        {
            "feature": "fwi_ffmc_dmc_dc_isi_bui",
            "original_source": "Not computed in within_grid_rank_v1",
            "original_units": "N/A",
            "proposed_source": "Open-Meteo ERA5 archive + previous-runs gap bridge + forecast (12:00 LST, 24 h rain)",
            "proposed_units": "CFFDRS dimensionless indices (Van Wagner 1987)",
            "resampling": "native model cell (uniform when BBOX < 1 model cell; nearest cell otherwise)",
            "verdict": "PHYSICS_BASED_UNLOCALIZED_THRESHOLDS",
            "limitation": "EFFIS/GWIS thresholds are not locally calibrated for India; ~9–11 km coarse weather resolution.",
        },
        {
            "feature": "slope_deg & aspect_deg",
            "original_source": "PyroStack / USGS DEM (30 m -> 100 m)",
            "original_units": "degrees [0, 90)",
            "proposed_source": "Copernicus DEM GLO-30 (30 m AWS Open Data COG)",
            "proposed_units": "degrees derived in UTM meters",
            "resampling": "bilinear elevation -> central-difference gradient",
            "verdict": "COMPATIBLE_LOCAL_LANDSCAPE",
            "limitation": "DSM includes canopy top height offset (~5–20 m over dense forest).",
        },
        {
            "feature": "worldcover_class (land cover)",
            "original_source": "LANDFIRE FBFM40 (US CONUS, 30 m)",
            "original_units": "Scott & Burgan (2005) code",
            "proposed_source": "ESA WorldCover 10 m v200 (2021) native classes (NOT treated as validated FBFM40)",
            "proposed_units": "ESA WorldCover categorical code",
            "resampling": "nearest-neighbour (categorical)",
            "verdict": "COMPATIBLE_LAND_COVER_ONLY",
            "limitation": "Used for non-burnable masks & WUI caution in v3; legacy FBFM40 mapping kept strictly in legacy layer.",
        },
        {
            "feature": "ndmi (Sentinel-2 L2A)",
            "original_source": "Not used by within_grid_rank_v1",
            "original_units": "unitless [-1, 1]",
            "proposed_source": "Sentinel-2 L2A B08 (10 m) & B11 (20 m) via Element84 STAC (SCL cloud-masked)",
            "proposed_units": "unitless [-1, 1]",
            "resampling": "bilinear COG window",
            "verdict": "CANOPY_MOISTURE_CONTEXT",
            "limitation": "Reflects optical canopy water at scene acquisition date only; NOT dead fine fuel moisture.",
        },
        {
            "feature": "ndvi (Sentinel-2 L2A)",
            "original_source": "Not used by within_grid_rank_v1",
            "original_units": "unitless [-1, 1]",
            "proposed_source": "Sentinel-2 L2A B04 (10 m) & B08 (10 m) via Element84 STAC (SCL cloud-masked)",
            "proposed_units": "unitless [-1, 1]",
            "resampling": "bilinear COG window",
            "verdict": "VEGETATION_CONTEXT_ONLY",
            "limitation": "Greenness context only; never multiplied into FWI or substituted for dead fuel moisture.",
        },
        {
            "feature": "temperature_2m / RH_2m / wind_10m / precip_24h",
            "original_source": "GridMET / HRRR (~3–4 km)",
            "original_units": "°C, %, m/s, mm/24 h",
            "proposed_source": "Open-Meteo ERA5 reanalysis (~25 km), previous-runs & forecast (~9–11 km)",
            "proposed_units": "°C, %, km/h (display & CFFDRS) / m/s, mm/24 h trailing to 12:00 LST",
            "resampling": "native weather cell (no micro-ripple IDW amplification)",
            "verdict": "COMPATIBLE_COARSE_RES",
            "limitation": "Coarse model weather does not resolve local ridge/valley winds or convective rain cells.",
        },
        {
            "feature": "dead_fm_1h_pct (legacy layer only)",
            "original_source": "HRRR / NFDRS fuel moisture (~3 km)",
            "original_units": "% dry weight",
            "proposed_source": "Simard (1968) EMC proxy (retained for legacy within_grid_rank_v1 only)",
            "proposed_units": "% dry weight (EMC proxy)",
            "resampling": "nearest/uniform from weather inputs",
            "verdict": "LEGACY_PROXY_ONLY",
            "limitation": "Approximates equilibrium only; primary v3 uses CFFDRS FFMC/DFMC instead.",
        },
        {
            "feature": "ignition_probability",
            "original_source": "Unavailable in Phase 10.2",
            "original_units": "probability [0, 1]",
            "proposed_source": "None (not enabled in Option A)",
            "proposed_units": "null",
            "resampling": "N/A",
            "verdict": "UNAVAILABLE",
            "limitation": "Calibrated ignition probability is not available for this region; FWI is NOT a probability.",
        },
    ]
