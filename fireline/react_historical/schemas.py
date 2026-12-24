"""Pydantic request and response contracts for historical REACT forecasting."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SupportedModelId = Literal[
    "logistic+guided_net",
    "phase5_v2",
    "adaptive",
    "native_rank",
    "history",
    "anisotropic_ca",
    "isotropic_ca",
    "rothermel_travel_time",
]

WeatherForcingMode = Literal[
    "issue_persistence",
    "retrospective_historical_weather",
]

SupportedHorizon = Literal[12, 24, 36, 48]

ExecutionStage = Literal[
    "queued",
    "validating_inputs",
    "preparing_environment",
    "running_inference",
    "processing_geospatial",
    "completed",
    "failed",
    "cancelled",
]


class HistoricalForecastRequest(BaseModel):
    """Strict request contract for executing real historical REACT inference."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    incident_id: str = Field(min_length=12, max_length=40)
    checkpoint_index: int = Field(ge=0, le=500, description="0-indexed FEDS observation step at forecast origin.")
    model_id: SupportedModelId = "logistic+guided_net"
    max_horizon_hours: SupportedHorizon = 48
    weather_forcing_mode: WeatherForcingMode = "issue_persistence"
    use_cache: bool = True
    sync: bool = False


class HandoverCreateRequest(BaseModel):
    """Request to create a validated reference-based CONTAIN handover for a completed forecast."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    frame_index: int = Field(default=0, ge=0, le=4, description="0 = observed initial state; 1..4 = simulated predicted frame.")


class IncidentSummary(BaseModel):
    incident_id: str
    display_name: str
    incident_name: str | None
    has_reliable_name: bool
    year: int
    state: str
    region: str
    macro_region: str
    dataset_source: str = "PyroStack"
    fire_type: str
    centroid_wgs84: list[float] | None
    bbox_wgs84: list[float] | None
    native_crs: str
    native_shape: list[int]
    native_res_m: list[float]
    n_feds_steps: int
    n_weather_steps: int
    t_start_utc: str | None
    t_end_utc: str | None
    duration_hours: float | None
    feds_cadence_hours: float | None
    final_burned_area_native_km2: float | None
    eligible_for_inference: bool
    eligible_for_evaluation: bool
    unavailable_reason: str | None
    evaluation_unavailable_reason: str | None
    model_exposure: str
    overlaps_burnmd_2019: bool
    data_quality_status: str
    missing_layers: list[str]
    is_showcase_example: bool = False
    showcase_note: str | None = None
    warnings: list[str] = Field(default_factory=list)


class CataloguePage(BaseModel):
    total_matching: int
    page: int
    page_size: int
    total_pages: int
    summary_counts: dict[str, Any]
    items: list[IncidentSummary]
    disclaimer: str


class CheckpointInfo(BaseModel):
    checkpoint_index: int
    feds_band_index: int
    timestamp_utc: str
    elapsed_since_start_hours: float
    eligible_for_inference: bool
    ineligible_reason: str | None = None
    weather_ready_24h: bool
    prev_12h_available: bool
    prev_12h_timestamp_utc: str | None = None
    supported_horizons_h: list[int]
    history_supported_horizons_h: list[int]
    retrospective_weather_horizons_h: list[int]
    evaluation_available: bool
    evaluation_horizons_h: list[int]
    supported_weather_modes: list[str]


class IncidentCheckpointsResponse(BaseModel):
    incident_id: str
    display_name: str
    year: int
    feds_cadence_hours: float | None
    total_feds_observations: int
    eligible_checkpoint_count: int
    checkpoints: list[CheckpointInfo]
    observation_semantics: str
    note: str


class ForecastJobStatus(BaseModel):
    forecast_id: str
    incident_id: str
    checkpoint_index: int
    issue_time_utc: str | None = None
    model_id: str
    model_version: str
    release_profile: str
    max_horizon_hours: int
    weather_forcing_mode: str
    is_causal_weather: bool
    status: ExecutionStage
    stage: ExecutionStage
    stage_label: str
    stage_history: list[dict[str, str]]
    is_cached: bool = False
    cache_key: str | None = None
    cancel_requested: bool = False
    cancel_note: str | None = None
    created_at_utc: str
    updated_at_utc: str
    inference_duration_ms: float | None = None
    total_duration_ms: float | None = None
    error: dict[str, Any] | None = None
    summary: dict[str, Any] | None = None
