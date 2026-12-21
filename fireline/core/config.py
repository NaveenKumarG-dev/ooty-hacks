"""Configuration loader using relative, portable paths."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from fireline.core.constants import (
    CANONICAL_CRS,
    GRID_HEIGHT,
    GRID_WIDTH,
    SIMULATION_AREA_KM2,
    SPATIAL_RESOLUTION_M,
    TIME_STEP_MINUTES,
)


def resolve_repo_root(start: Path | None = None) -> Path:
    """Locate repository root from env var, explicit path, or parent search."""
    env_root = os.environ.get("FIRELINE_ROOT")
    if env_root:
        return Path(env_root).resolve()

    candidate = (start or Path(__file__)).resolve()
    if candidate.is_file():
        candidate = candidate.parent
    for parent in [candidate, *candidate.parents]:
        if (parent / "pyproject.toml").is_file():
            return parent
    return Path.cwd().resolve()


class CompetitionConfig(BaseModel):
    grid_height: int = GRID_HEIGHT
    grid_width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_minutes: int = TIME_STEP_MINUTES
    area_km2: float = SIMULATION_AREA_KM2


class PathsConfig(BaseModel):
    datasets_root: str = "datasets"
    pyrostack_dir: str = "datasets/PyroStack"
    burnmd_dir: str = "datasets/BurnMD/BurnMD"
    processed_dir: str = "artifacts/processed"
    benchmarks_dir: str = "artifacts/benchmarks"
    eda_dir: str = "experiments/eda"
    reports_dir: str = "reports"
    docs_dir: str = "docs"

    def resolve(self, repo_root: Path, attr: str) -> Path:
        raw = Path(getattr(self, attr))
        return raw if raw.is_absolute() else (repo_root / raw).resolve()


class AuditConfig(BaseModel):
    ignore_names: list[str] = Field(
        default_factory=lambda: ["__MACOSX", ".DS_Store", "Thumbs.db"]
    )
    pixel_stats_sample_per_year: int = 40
    random_seed: int = 2026


class PreprocessConfig(BaseModel):
    target_crs: str = CANONICAL_CRS
    grid_height: int = GRID_HEIGHT
    grid_width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_minutes: int = TIME_STEP_MINUTES
    subset_size: int = 24
    min_valid_fraction: float = 0.70
    window_anchor_strategy: str = "initial_ignition"
    output_format: str = "npz"


class SplitsConfig(BaseModel):
    random_seed: int = 2026
    strategy: str = "chronological_with_spatial_audit"
    train_years: list[int] = Field(default_factory=lambda: [2019])
    val_years: list[int] = Field(default_factory=lambda: [2023])
    test_years: list[int] = Field(default_factory=lambda: [2024])
    generate_spatial_group_split: bool = True


class FirelineConfig(BaseModel):
    project: dict[str, Any] = Field(default_factory=dict)
    competition: CompetitionConfig = Field(default_factory=CompetitionConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    audit: AuditConfig = Field(default_factory=AuditConfig)
    preprocess: PreprocessConfig = Field(default_factory=PreprocessConfig)
    splits: SplitsConfig = Field(default_factory=SplitsConfig)

    @classmethod
    def load(cls, config_path: str | Path | None = None) -> "FirelineConfig":
        repo_root = resolve_repo_root()
        target = config_path or os.environ.get("FIRELINE_CONFIG", "configs/default.yaml")
        resolved = Path(target)
        if not resolved.is_absolute():
            resolved = repo_root / resolved
        if not resolved.is_file():
            raise FileNotFoundError(f"Configuration file not found: {resolved}")
        with resolved.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        return cls.model_validate(data)
