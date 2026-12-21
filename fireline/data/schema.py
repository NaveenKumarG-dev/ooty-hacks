"""Versioned canonical wildfire data schema (v1.0.0).

Explicitly separates historical observations, interpolated fields, and
simulation-generated states, while preserving native spatial/temporal
resolutions so downsampling or interpolation is never misrepresented as
higher-resolution ground truth.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

import numpy as np
from pydantic import BaseModel, Field, model_validator

from fireline.core.constants import (
    CANONICAL_CRS,
    CANONICAL_SCHEMA_VERSION,
    GRID_HEIGHT,
    GRID_WIDTH,
    SPATIAL_RESOLUTION_M,
    TIME_STEP_MINUTES,
)


class SchemaValidationError(ValueError):
    """Raised when input data fails canonical scientific or structural validation."""


class SampleOrigin(str, Enum):
    """Strict provenance separation between observed and simulated data."""

    HISTORICAL_OBSERVATION = "historical_observation"
    SIMULATION_GENERATED = "simulation_generated"
    HYBRID_FORECAST = "hybrid_forecast"


class TemporalOrigin(str, Enum):
    """Distinguishes true observations from interpolated values."""

    OBSERVED_NATIVE = "observed_native"
    INTERPOLATED_NON_GROUND_TRUTH = "interpolated_non_ground_truth"
    SIMULATED_STEP = "simulated_step"


class InitializationMode(str, Enum):
    """Explicitly distinguishes earliest observed fire perimeter from true ignition."""

    EARLIEST_OBSERVATION_CENTROID = "earliest_observation_centroid"
    OBSERVED_PIXEL = "earliest_observed_pixel"
    TRUE_IGNITION_POINT = "true_ignition_point"
    EXTERNAL_INITIAL_POINT = "external_initial_point"
    RASTER_CENTER_FALLBACK = "raster_center_fallback"


class ObservationMode(str, Enum):
    """Enforces distinction between hindcast archives and operational forecast inputs."""

    HISTORICAL_HINDCAST = "historical_hindcast"
    OPERATIONAL_FORECAST = "operational_forecast"


class DomainIntegrityMetrics(BaseModel):
    """Quantifies simulation-domain clipping, boundary contact, and burned area loss."""

    in_domain_final_burned_px_64x64: int = Field(ge=0)
    in_domain_final_burned_area_km2: float = Field(ge=0.0)
    total_incident_final_burned_px_native: int = Field(ge=0)
    total_incident_final_burned_area_km2: float = Field(ge=0.0)
    in_domain_area_fraction: float = Field(ge=0.0, le=1.0)
    lost_outside_domain_area_km2: float = Field(ge=0.0)
    touches_domain_boundary: bool = False
    boundary_contact_steps: int = Field(default=0, ge=0)
    first_boundary_contact_step: int | None = None
    valid_domain_fraction: float = Field(ge=0.0, le=1.0)


class LayerProvenance(BaseModel):
    """Tracks true source resolution and missingness for one canonical channel."""

    canonical_name: str
    source_name: str | None = None
    source_dataset: str
    units: str
    native_spatial_res_m: float | None = None
    native_temporal_res_hours: float | None = None
    grid_res_m: float = SPATIAL_RESOLUTION_M
    is_categorical: bool = False
    is_upsampled: bool = False
    is_downsampled: bool = False
    temporal_origin: TemporalOrigin = TemporalOrigin.OBSERVED_NATIVE
    valid_fraction: float = Field(ge=0.0, le=1.0)
    fill_policy: str = "none"  # "none", "nan_masked", "nodata_mask"


class SpatialMetadata(BaseModel):
    """Geospatial reference metadata for one canonical grid."""

    crs: str = CANONICAL_CRS
    height: int = GRID_HEIGHT
    width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    # Rasterio affine transform coefficients: (a, b, c, d, e, f)
    transform: tuple[float, float, float, float, float, float]
    # Bounds in CRS units: (left, bottom, right, top)
    bounds: tuple[float, float, float, float]
    window_anchor_strategy: str = "initial_ignition"
    anchor_x: float | None = None
    anchor_y: float | None = None

    @model_validator(mode="after")
    def validate_bounds_and_res(self) -> "SpatialMetadata":
        left, bottom, right, top = self.bounds
        if right <= left or top <= bottom:
            raise SchemaValidationError(f"Invalid spatial bounds: {self.bounds}")
        if self.height <= 0 or self.width <= 0:
            raise SchemaValidationError(
                f"Grid dimensions must be positive, got ({self.height}, {self.width})"
            )
        if self.resolution_m <= 0:
            raise SchemaValidationError(f"Resolution must be positive, got {self.resolution_m}")
        return self


class InterventionEvent(BaseModel):
    """Schema slot for future CONTAIN interventions (optional; never fabricated)."""

    step_index: int = Field(ge=0)
    timestamp_utc: datetime | None = None
    agent_id: str | None = None
    action_type: str  # e.g., "control_line", "water_drop", "retardant_drop", "burnout"
    target_rows: list[int] = Field(default_factory=list)
    target_cols: list[int] = Field(default_factory=list)
    intensity: float | None = Field(default=None, ge=0.0)
    source: SampleOrigin = SampleOrigin.SIMULATION_GENERATED


class CanonicalSampleMetadata(BaseModel):
    """Full provenance, spatial, temporal, and feature metadata for one sample."""

    schema_version: str = CANONICAL_SCHEMA_VERSION
    sample_id: str
    incident_id: str
    source_dataset: str
    sample_origin: SampleOrigin
    observation_mode: ObservationMode = ObservationMode.HISTORICAL_HINDCAST
    forecast_issue_time_utc: str | None = None
    initialization_mode: InitializationMode = InitializationMode.EARLIEST_OBSERVATION_CENTROID
    year: int
    region: str | None = None
    split: str | None = None  # "train", "val", "test", or None before splitting

    spatial: SpatialMetadata
    domain_integrity: DomainIntegrityMetrics | None = None
    time_step_minutes: int = TIME_STEP_MINUTES

    # Dynamic observation timestamps (UTC ISO-8601 strings)
    fire_timestamps_utc: list[str]
    weather_timestamps_utc: list[str]
    fire_temporal_origin: TemporalOrigin = TemporalOrigin.OBSERVED_NATIVE
    weather_temporal_origin: TemporalOrigin = TemporalOrigin.OBSERVED_NATIVE

    static_channels: list[str]
    weather_channels: list[str]
    fire_channels: list[str]
    layer_provenance: dict[str, LayerProvenance]

    # Optional future intervention records (empty for historical PyroStack observations)
    interventions: list[InterventionEvent] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def validate_canonical_arrays(
    metadata: CanonicalSampleMetadata,
    static_data: np.ndarray,
    static_valid_mask: np.ndarray,
    weather_data: np.ndarray,
    weather_valid_mask: np.ndarray,
    fire_data: np.ndarray,
    fire_valid_mask: np.ndarray,
    required_static: tuple[str, ...] = ("elevation_m", "slope_deg", "aspect_deg"),
    required_weather: tuple[str, ...] = ("wind_speed_ms", "wind_dir_deg"),
    required_fire: tuple[str, ...] = ("fire_area",),
) -> None:
    """Validate array shapes, dtypes, masks, and required scientific fields."""
    h, w = metadata.spatial.height, metadata.spatial.width
    cs = len(metadata.static_channels)
    cw = len(metadata.weather_channels)
    cf = len(metadata.fire_channels)
    tw = len(metadata.weather_timestamps_utc)
    tf = len(metadata.fire_timestamps_utc)

    if static_data.shape != (cs, h, w):
        raise SchemaValidationError(
            f"static_data shape {static_data.shape} != expected ({cs}, {h}, {w})"
        )
    if static_valid_mask.shape != (cs, h, w) or static_valid_mask.dtype != np.bool_:
        raise SchemaValidationError(
            f"static_valid_mask must be bool ({cs}, {h}, {w}), got "
            f"{static_valid_mask.dtype} {static_valid_mask.shape}"
        )
    if weather_data.shape != (tw, cw, h, w):
        raise SchemaValidationError(
            f"weather_data shape {weather_data.shape} != expected ({tw}, {cw}, {h}, {w})"
        )
    if weather_valid_mask.shape != (tw, cw, h, w) or weather_valid_mask.dtype != np.bool_:
        raise SchemaValidationError(
            f"weather_valid_mask must be bool ({tw}, {cw}, {h}, {w}), got "
            f"{weather_valid_mask.dtype} {weather_valid_mask.shape}"
        )
    if fire_data.shape != (tf, cf, h, w):
        raise SchemaValidationError(
            f"fire_data shape {fire_data.shape} != expected ({tf}, {cf}, {h}, {w})"
        )
    if fire_valid_mask.shape != (tf, cf, h, w) or fire_valid_mask.dtype != np.bool_:
        raise SchemaValidationError(
            f"fire_valid_mask must be bool ({tf}, {cf}, {h}, {w}), got "
            f"{fire_valid_mask.dtype} {fire_valid_mask.shape}"
        )

    missing_static = [c for c in required_static if c not in metadata.static_channels]
    missing_weather = [c for c in required_weather if c not in metadata.weather_channels]
    missing_fire = [c for c in required_fire if c not in metadata.fire_channels]
    if missing_static or missing_weather or missing_fire:
        raise SchemaValidationError(
            "Missing required scientific fields — "
            f"static: {missing_static}, weather: {missing_weather}, fire: {missing_fire}"
        )

    # Verify finite values wherever valid_mask is True
    for name, arr, mask in (
        ("static_data", static_data, static_valid_mask),
        ("weather_data", weather_data, weather_valid_mask),
        ("fire_data", fire_data, fire_valid_mask),
    ):
        if mask.any() and not np.isfinite(arr[mask]).all():
            raise SchemaValidationError(
                f"{name} contains non-finite values inside positions marked valid=True"
            )
