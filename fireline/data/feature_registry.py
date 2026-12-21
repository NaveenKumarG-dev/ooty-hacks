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
