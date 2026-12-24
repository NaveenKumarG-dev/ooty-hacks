"""Strict Pydantic request/response schemas for satellite-driven REACT workflows."""

from __future__ import annotations

import math
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MIN_SIDE_KM = 0.5
MAX_AREA_KM2 = 900.0
MAX_ASPECT_RATIO = 6.0
MIN_LAT = -60.0
MAX_LAT = 83.0
SUPPORTED_SATELLITE_MODELS: tuple[str, ...] = (
    "rothermel_travel_time",
    "anisotropic_ca",
    "isotropic_ca",
    "logistic+guided_net",
)
SUPPORTED_HORIZONS_HOURS: tuple[int, ...] = (12, 24, 36, 48)


def _check_bbox(v: list[float]) -> list[float]:
    if len(v) != 4:
        raise ValueError("BBOX must have exactly 4 coordinates: [west, south, east, north].")
    if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in v):
        raise ValueError("BBOX coordinates must be finite numbers.")
    w, s, e, n = (float(x) for x in v)
    if not (-180.0 <= w <= 180.0 and -180.0 <= e <= 180.0 and -90.0 <= s <= 90.0 and -90.0 <= n <= 90.0):
        raise ValueError("BBOX coordinates out of WGS84 bounds.")
    if w >= e or s >= n:
        raise ValueError("BBOX must satisfy west < east and south < north (no antimeridian wrap).")
    if s < MIN_LAT or n > MAX_LAT:
        raise ValueError(f"Latitude must lie within [{MIN_LAT}, {MAX_LAT}].")
    return [w, s, e, n]


def _check_iso_date(v: str) -> str:
    d = date.fromisoformat(v)
    return d.isoformat()


class SatelliteSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: list[float] = Field(..., min_length=4, max_length=4)
    requested_date: str = Field(..., description="Target forecast date YYYY-MM-DD (UTC).")
    lookback_days: int = Field(default=30, ge=0, le=90)
    max_cloud_cover_pct: float = Field(default=80.0, ge=0.0, le=100.0)
    limit: int = Field(default=20, ge=1, le=40)
    collection: Literal["sentinel-2-l2a"] = "sentinel-2-l2a"
    offline_only: bool = False

    @field_validator("bbox")
    @classmethod
    def valid_bbox(cls, v: list[float]) -> list[float]:
        return _check_bbox(v)

    @field_validator("requested_date")
    @classmethod
    def valid_date(cls, v: str) -> str:
        return _check_iso_date(v)


class SatelliteDetectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: list[float] = Field(..., min_length=4, max_length=4)
    requested_date: str = Field(..., description="Requested forecast date YYYY-MM-DD (UTC).")
    scene_id: str | None = Field(default=None, max_length=160)
    local_scene_id: str | None = Field(default=None, max_length=160)
    lookback_days: int = Field(default=30, ge=0, le=90)
    max_cloud_cover_pct: float = Field(default=80.0, ge=0.0, le=100.0)
    threshold: float | None = Field(default=None, ge=0.1, le=0.95)
    min_observable_fraction: float = Field(default=0.05, ge=0.01, le=0.95)
    apply_pb04_offset: bool = True
    offline_only: bool = False
    sync: bool = False

    @field_validator("bbox")
    @classmethod
    def valid_bbox(cls, v: list[float]) -> list[float]:
        return _check_bbox(v)

    @field_validator("requested_date")
    @classmethod
    def valid_date(cls, v: str) -> str:
        return _check_iso_date(v)


class SatelliteForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    detection_id: str = Field(..., pattern=r"^det-[0-9a-f]{16}$")
    region_id: int | None = Field(default=None, ge=1, le=5000)
    model_id: str = Field(default="rothermel_travel_time", max_length=64)
    horizon_hours: int = Field(default=24)
    weather_forcing_mode: Literal["issue_persistence", "retrospective_historical_weather"] = "issue_persistence"
    acknowledge_active_fire_proxy: bool = False
    acknowledge_provisional_fuels: bool = False
    offline_only: bool = False
    sync: bool = False

    @field_validator("horizon_hours")
    @classmethod
    def valid_horizon(cls, v: int) -> int:
        if v not in SUPPORTED_HORIZONS_HOURS:
            raise ValueError(f"Unsupported horizon {v}h; allowed: {list(SUPPORTED_HORIZONS_HOURS)}.")
        return int(v)


class SatelliteHandoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_index: int = Field(default=0, ge=0, le=4)
