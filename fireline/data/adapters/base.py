"""Dataset adapter abstractions and YAML configuration models."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from pydantic import BaseModel, Field

from fireline.core.constants import (
    CANONICAL_CRS,
    CANONICAL_SCHEMA_VERSION,
    GRID_HEIGHT,
    GRID_WIDTH,
    SPATIAL_RESOLUTION_M,
    TIME_STEP_MINUTES,
)
from fireline.data.schema import CanonicalSampleMetadata


class FeatureMappingRule(BaseModel):
    """Maps a source dataset variable name to a canonical feature name and units."""

    canonical: str
    conversion: str = "identity"
    native_spatial_res_m: float | None = None
    native_temporal_res_hours: float | None = None


class AdapterGridConfig(BaseModel):
    target_crs: str = CANONICAL_CRS
    height: int = GRID_HEIGHT
    width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_minutes: int = TIME_STEP_MINUTES


class AdapterConfig(BaseModel):
    """Declarative mapping between any source dataset and FIRELINE canonical schema."""

    adapter_name: str
    dataset_name: str
    schema_version: str = CANONICAL_SCHEMA_VERSION
    grid: AdapterGridConfig = Field(default_factory=AdapterGridConfig)
    # Explicit override ONLY for known datasets whose GeoTIFFs serialize a named
    # projection as LOCAL_CS without EPSG authority tags (e.g. PyroStack NAD83 / Conus Albers).
    # Leave null for unseen datasets so invalid/missing CRS triggers a hard error.
    known_local_cs_crs_override: str | None = None
    known_local_cs_substring: str | None = None
    static_mapping: dict[str, FeatureMappingRule] = Field(default_factory=dict)
    weather_mapping: dict[str, FeatureMappingRule] = Field(default_factory=dict)
    fire_mapping: dict[str, FeatureMappingRule] = Field(default_factory=dict)
    required_fields: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "static": ["elevation_m", "slope_deg", "aspect_deg"],
            "weather": ["wind_speed_ms", "wind_dir_deg"],
            "fire": ["fire_area"],
        }
    )

    @classmethod
    def load(cls, path: str | Path) -> "AdapterConfig":
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(f"Adapter config not found: {p}")
        with p.open("r", encoding="utf-8") as fh:
            raw: dict[str, Any] = yaml.safe_load(fh) or {}
        return cls.model_validate(raw)


@dataclass(slots=True)
class CanonicalSample:
    """In-memory canonical wildfire sample with explicit validity masks and metadata."""

    metadata: CanonicalSampleMetadata
    static_data: np.ndarray  # (C_static, H, W) float32
    static_valid_mask: np.ndarray  # (C_static, H, W) bool
    weather_data: np.ndarray  # (T_w, C_weather, H, W) float32
    weather_valid_mask: np.ndarray  # (T_w, C_weather, H, W) bool
    fire_data: np.ndarray  # (T_f, C_fire, H, W) float32
    fire_valid_mask: np.ndarray  # (T_f, C_fire, H, W) bool
    valid_domain_mask: np.ndarray | None = None  # (H, W) bool: valid simulation domain


class BaseDatasetAdapter(ABC):
    """Interface separating dataset-specific ingestion from the canonical schema."""

    def __init__(self, config: AdapterConfig) -> None:
        self.config = config

    @abstractmethod
    def load_sample(self, source: Any, **kwargs: Any) -> CanonicalSample:
        """Load, validate, align, and normalize one incident into a CanonicalSample."""
