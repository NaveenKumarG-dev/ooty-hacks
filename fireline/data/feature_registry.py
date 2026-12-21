"""Canonical feature registry definition and unit normalization helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import yaml
from pydantic import BaseModel, Field

from fireline.core.config import resolve_repo_root
from fireline.core.constants import KELVIN_OFFSET, M_TO_MM, MPH_TO_MS, PA_TO_HPA


class FeatureSpec(BaseModel):
    """Canonical definition for one scientific variable across all datasets."""

    canonical_name: str
    group: str  # "static", "weather", "fire"
    canonical_units: str
    description: str
    is_categorical: bool = False
    resampling: str = "bilinear"  # "nearest" for categorical/binary, "bilinear" for continuous
    required_for_simulation: bool = False
    valid_min: float | None = None
    valid_max: float | None = None
    native_spatial_res_m: float | None = None
    native_temporal_res_hours: float | None = None
    notes: str = ""


class FeatureRegistry(BaseModel):
    """Versioned registry mapping canonical variables and dataset unit conversions."""

    version: str = "1.0.0"
    features: dict[str, FeatureSpec] = Field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path | None = None) -> "FeatureRegistry":
        target = Path(path) if path else (resolve_repo_root() / "configs" / "feature_registry.yaml")
        with target.open("r", encoding="utf-8") as fh:
            raw: dict[str, Any] = yaml.safe_load(fh) or {}
        return cls.model_validate(raw)

    def by_group(self, group: str) -> list[FeatureSpec]:
        return [spec for spec in self.features.values() if spec.group == group]


def convert_units(values: np.ndarray, conversion: str) -> np.ndarray:
    """Apply an explicit, named scientific unit conversion."""
    arr = values.astype(np.float32, copy=True)
    if conversion == "identity":
        return arr
    if conversion == "kelvin_to_celsius":
        return arr - np.float32(KELVIN_OFFSET)
    if conversion == "mph_to_ms":
        return arr * np.float32(MPH_TO_MS)
    if conversion == "m_to_mm":
        return arr * np.float32(M_TO_MM)
    if conversion == "pa_to_hpa":
        return arr * np.float32(PA_TO_HPA)
    if conversion == "tenths_m_to_m":
        return arr * np.float32(0.1)
    if conversion == "landfire_cbd_to_kg_m3":
        # LANDFIRE CBD is stored as kg/m^3 * 100 (e.g. 12 -> 0.12 kg/m^3)
        return arr * np.float32(0.01)
    if conversion == "binary_gt_zero":
        return (arr > 0).astype(np.float32)
    raise ValueError(f"Unknown unit conversion: {conversion!r}")


def wind_met_to_uv(speed_ms: np.ndarray, dir_from_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert meteorological wind (speed m/s, direction FROM deg clockwise from N) to (u, v).

    Per RTMA/WMO convention:
    - 0/360 deg (from North) -> blowing South: u = 0, v = -V
    - 90 deg (from East) -> blowing West: u = -V, v = 0
    - 180 deg (from South) -> blowing North: u = 0, v = +V
    - 270 deg (from West) -> blowing East: u = +V, v = 0
    """
    phi = np.deg2rad(dir_from_deg.astype(np.float64))
    v = speed_ms.astype(np.float64)
    u_east = -v * np.sin(phi)
    v_north = -v * np.cos(phi)
    return u_east.astype(np.float32), v_north.astype(np.float32)


def deaccumulate_era5_tp(
    cum_tp: np.ndarray,
    hours_utc: np.ndarray,
    reset_hour_utc: int = 1,
) -> np.ndarray:
    """Convert ERA5-Land daily cumulative precipitation (resetting at 01:00 UTC) to hourly depth.

    Preserves NaN at `t=0` when the series starts after the reset hour because the
    prior accumulated depth is unknown (never invents an increment). Negative numeric
    rounding artifacts within `-1e-6` are clamped to 0; larger unexplained drops become NaN.
    """
    arr = cum_tp.astype(np.float32, copy=True)
    out = np.full_like(arr, np.nan, dtype=np.float32)
    if arr.shape[0] == 0:
        return out
    if int(hours_utc[0]) == reset_hour_utc:
        out[0] = arr[0]
    for t in range(1, arr.shape[0]):
        if int(hours_utc[t]) == reset_hour_utc:
            out[t] = arr[t]
        else:
            diff = arr[t] - arr[t - 1]
            # Handle tiny floating-point jitter around zero
            diff = np.where((diff < 0.0) & (diff >= -1e-6), 0.0, diff)
            diff = np.where(diff < -1e-6, np.nan, diff)
            out[t] = diff
    return out


# Authoritative LANDFIRE categorical fuel model code sets
VALID_FBFM13_CODES: frozenset[int] = frozenset(
    list(range(1, 14)) + [91, 92, 93, 98, 99]
)
VALID_FBFM40_CODES: frozenset[int] = frozenset(
    [91, 92, 93, 98, 99]
    + list(range(101, 110))
    + list(range(121, 125))
    + list(range(141, 150))
    + list(range(161, 166))
    + list(range(181, 190))
    + list(range(201, 205))
)
