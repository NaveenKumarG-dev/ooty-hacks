"""Strict Pydantic v2 schemas for Phase 10.4 interactive CONTAIN API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


AgentKind = Literal["hand_crew", "dozer", "engine", "helicopter", "air_tanker"]
StrategyId = Literal[
    "rolling",
    "milp",
    "hungarian",
    "greedy",
    "static",
    "physics_only",
    "nearest",
    "none",
]
EngineId = Literal["aniso", "grouped"]
PresetId = Literal["limited", "standard", "expanded", "no_intervention", "custom"]


class ImportHandoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handover_id: str = Field(min_length=4, max_length=64, pattern=r"^(ho|sho)-[a-f0-9]{8,32}$")


class LoadHistoricalScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=4, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    checkpoint_index: int = Field(default=0, ge=0, le=200)


class LoadSyntheticScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")


class AgentSpecOverrides(BaseModel):
    """Optional overrides for scientifically supported `fireline.contain.units.Spec` parameters."""

    model_config = ConfigDict(extra="forbid")

    speed: float | None = Field(default=None, gt=0.1, le=40.0)
    capacity: int | None = Field(default=None, ge=1, le=50000)
    dose: int | None = Field(default=None, ge=1, le=20000)
    work: int | None = Field(default=None, ge=1, le=12)
    cooldown: int | None = Field(default=None, ge=0, le=12)
    refill: int | None = Field(default=None, ge=1, le=12)
    slope_limit: float | None = Field(default=None, ge=0.0, le=90.0)
    strength: float | None = Field(default=None, gt=0.0, le=150.0)
    roads_only: bool | None = None


class UnitConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9_-]+$")
    kind: AgentKind
    row: int = Field(ge=0, le=63)
    col: int = Field(ge=0, le=63)
    auto_placed: bool = False
    overrides: AgentSpecOverrides | None = None


class DepotReservesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    control_line: int = Field(default=12, ge=0, le=500)
    water: int = Field(default=8000, ge=0, le=500000)
    retardant: int = Field(default=4000, ge=0, le=500000)


class FleetConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset: PresetId = "standard"
    units: list[UnitConfig] = Field(default_factory=list, max_length=24)
    depot: DepotReservesConfig = Field(default_factory=DepotReservesConfig)


class ValidateResourcesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fleet: FleetConfig


class AutoPlaceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset: PresetId = "standard"
    counts: dict[AgentKind, int] | None = None
    depot: DepotReservesConfig | None = None


class PlannerSettingsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    horizon_ticks: int = Field(default=72, ge=6, le=144)
    interval_ticks: int = Field(default=6, ge=1, le=24)
    preview_ticks: int = Field(default=18, ge=6, le=36)
    safety_margin_ticks: int = Field(default=1, ge=0, le=6)
    top_candidates: int = Field(default=18, ge=4, le=64)
    dispatch_budget_ticks: int = Field(default=220, ge=10, le=2000)
    solver_timeout_s: float = Field(default=0.3, ge=0.05, le=2.0)
    withdrawal_ticks: int = Field(default=24, ge=0, le=120)

    @field_validator("horizon_ticks")
    @classmethod
    def check_horizon(cls, v: int) -> int:
        if v < 6 or v > 144:
            raise ValueError("horizon_ticks must be between 6 (1 h) and 144 (24 h).")
        return v


class StartContainRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_ref: str = Field(min_length=4, max_length=64, pattern=r"^cs-[a-f0-9]{8,32}$")
    strategy: StrategyId = "rolling"
    engine: EngineId = "aniso"
    seed: int = Field(default=2026, ge=0, le=2_147_483_647)
    fleet: FleetConfig = Field(default_factory=FleetConfig)
    planner: PlannerSettingsConfig = Field(default_factory=PlannerSettingsConfig)
