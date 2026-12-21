"""FIRELINE Shared API Contract v1.0.0 — Authoritative Pydantic v2 Schemas.

Derived directly from the implemented repository codebase:
- fireline/core/constants.py
- fireline/data/schema.py
- fireline/react/environment.py
- fireline/react/interventions.py
- fireline/react/models.py
- fireline/predictive/forecast.py
- fireline/predictive/inputs.py
- fireline/predictive/prevent.py

Field provenance markers in docstrings:
- [IMPLEMENTED]: Directly exists in Phase 1–3 repository code.
- [DERIVED]: Computed deterministically from implemented outputs.
- [PROPOSED]: New REST/WebSocket integration wrapper field.
- [PROVISIONAL]: Future Phase 4 CONTAIN field (synthetic/placeholder only).
"""

from __future__ import annotations

from enum import Enum, IntEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Official competition & contract constants
# ---------------------------------------------------------------------------

CONTRACT_VERSION: str = "1.0.0"
API_VERSION: str = "v1"
API_PREFIX: str = "/api/v1"

GRID_HEIGHT: int = 64
GRID_WIDTH: int = 64
GRID_CELL_COUNT: int = GRID_HEIGHT * GRID_WIDTH  # 4096
SPATIAL_RESOLUTION_M: float = 100.0
TIME_STEP_MINUTES: int = 10
CELL_AREA_KM2: float = (SPATIAL_RESOLUTION_M * SPATIAL_RESOLUTION_M) / 1_000_000.0  # 0.01
SIMULATION_AREA_KM2: float = GRID_CELL_COUNT * CELL_AREA_KM2  # 40.96
CANONICAL_CRS: str = "EPSG:5070"
SUPPORTED_FORECAST_HORIZONS_H: tuple[int, ...] = (12, 24, 36, 48)

# ---------------------------------------------------------------------------
# Type aliases for grids
# ---------------------------------------------------------------------------

# Row-major 64x64 nested arrays (nullable cells represented as None / JSON null)
GridFloat2D = list[list[float | None]]
GridInt2D = list[list[int | None]]
GridBool2D = list[list[bool]]

# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class DataOrigin(str, Enum):
    """Explicit provenance tag separating real model outputs from synthetic mock data."""

    HISTORICAL_OBSERVATION = "historical_observation"
    MODEL_GENERATED = "model_generated"
    SIMULATION_GENERATED = "simulation_generated"
    HYBRID_FORECAST = "hybrid_forecast"
    SYNTHETIC_MOCK = "synthetic_mock"
    PROVISIONAL_SYNTHETIC = "provisional_synthetic"


class TemporalOrigin(str, Enum):
    """Distinguishes native observations from interpolated or simulated steps."""

    OBSERVED_NATIVE = "observed_native"
    INTERPOLATED_NON_GROUND_TRUTH = "interpolated_non_ground_truth"
    SIMULATED_STEP = "simulated_step"


class InitializationMode(str, Enum):
    """Mirrors fireline.data.schema.InitializationMode."""

    EARLIEST_OBSERVATION_CENTROID = "earliest_observation_centroid"
    EARLIEST_OBSERVED_PIXEL = "earliest_observed_pixel"
    TRUE_IGNITION_POINT = "true_ignition_point"
    EXTERNAL_INITIAL_POINT = "external_initial_point"
    RASTER_CENTER_FALLBACK = "raster_center_fallback"


class ObservationMode(str, Enum):
    """Mirrors fireline.data.schema.ObservationMode."""

    HISTORICAL_HINDCAST = "historical_hindcast"
    OPERATIONAL_FORECAST = "operational_forecast"


class BurnStateCode(IntEnum):
    """Discrete simulation cell states from fireline.react.environment."""

    UNBURNED = 0
    BURNING = 1
    BURNED = 2
    NON_BURNABLE = 3
    INVALID = 4


class ForecastHorizonHours(IntEnum):
    """Supported AI REACT forecast horizons (hours). Distinct from 10-min physics steps."""

    H12 = 12
    H24 = 24
    H36 = 36
    H48 = 48


class WeatherMode(str, Enum):
    """How weather forcing is supplied over a forecast or simulation rollout."""

    ISSUE_PERSISTENCE = "issue_persistence"
    HOURLY_SERIES = "hourly_series"
    HOURLY_REPLAY_ORACLE = "hourly_replay_oracle"


class ReactModelId(str, Enum):
    """Available physics engines and frozen Phase 3 predictive models."""

    GATED = "logistic+guided_net"
    GATED_CA = "logistic+anisotropic_ca"
    GUIDED_NET = "guided_net"
    DIRECT_NET = "direct_net"
    GUIDED_TREE = "guided_tree"
    DIRECT_TREE = "direct_tree"
    ANISOTROPIC_CA = "anisotropic_ca"
    ISOTROPIC_CA = "isotropic_ca"
    ROTHERMEL = "rothermel_travel_time"
    PERSISTENCE = "persistence"


class InterventionActionType(str, Enum):
    """Mirrors fireline.react.interventions.InterventionActionType.

    NOTE: 'burnout' currently raises NotImplementedError in WildfireSimEnv.
    """

    CONTROL_LINE = "control_line"
    RETARDANT = "retardant"
    WATER = "water"
    BURNOUT = "burnout"


class ModelAvailability(str, Enum):
    AVAILABLE = "available"
    LIMITED = "limited"
    UNAVAILABLE = "unavailable"
    PROVISIONAL = "provisional"


class PreventRiskClass(str, Enum):
    """Derived qualitative bands from within-grid relative percentile (NOT ignition probability)."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"
    EXTREME = "extreme"
    INVALID = "invalid"


class RiskClassificationMethod(str, Enum):
    WITHIN_GRID_PERCENTILE_BANDS = "within_grid_percentile_bands_v1"


class SimulationStatus(str, Enum):
    CREATED = "created"
    INITIALIZED = "initialized"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"
    FAILED = "failed"


class SimulationMode(str, Enum):
    PHYSICS_BASELINE = "physics_baseline"
    PHYSICS_WITH_INTERVENTION = "physics_with_intervention"
    CONTAIN_SIMULATION = "contain_simulation"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentType(str, Enum):
    """[PROVISIONAL] Phase 4 firefighting agent types."""

    HAND_CREW = "hand_crew"
    ENGINE = "engine"
    AIR_TANKER = "air_tanker"
    HELICOPTER = "helicopter"
    DOZER = "dozer"


class AgentStatus(str, Enum):
    """[PROVISIONAL] Phase 4 agent operational states."""

    IDLE = "idle"
    DISPATCHED = "dispatched"
    EN_ROUTE = "en_route"
    WORKING = "working"
    REFILLING = "refilling"
    COOLDOWN = "cooldown"
    EXHAUSTED = "exhausted"
    OUT_OF_SERVICE = "out_of_service"


class ContainTaskType(str, Enum):
    """[PROVISIONAL] Phase 4 tactical task types."""

    BUILD_CONTROL_LINE = "build_control_line"
    DROP_RETARDANT = "drop_retardant"
    DROP_WATER = "drop_water"
    PATROL_HOLD = "patrol_hold"
    REFILL = "refill"
    REPOSITION = "reposition"


class ContainTaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABORTED = "aborted"
    INFEASIBLE = "infeasible"


class WsEventType(str, Enum):
    """Real-time WebSocket simulation event types."""

    SIMULATION_INITIALIZED = "simulation.initialized"
    SIMULATION_STARTED = "simulation.started"
    SIMULATION_STEP_COMPLETED = "simulation.step_completed"
    FIRE_STATE_UPDATED = "fire.state_updated"
    WEATHER_UPDATED = "weather.updated"
    AGENT_DEPLOYED = "agent.deployed"
    AGENT_MOVED = "agent.moved"
    AGENT_TASK_ASSIGNED = "agent.task_assigned"
    INTERVENTION_APPLIED = "intervention.applied"
    RESOURCE_DEPLETED = "resource.depleted"
    SIMULATION_PAUSED = "simulation.paused"
    SIMULATION_RESUMED = "simulation.resumed"
    SIMULATION_COMPLETED = "simulation.completed"
    SIMULATION_FAILED = "simulation.failed"
    ERROR = "error"
    HEARTBEAT = "heartbeat"


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _assert_grid_shape(grid: list[list[Any]], name: str) -> list[list[Any]]:
    if len(grid) != GRID_HEIGHT:
        raise ValueError(f"{name} must have exactly {GRID_HEIGHT} rows, got {len(grid)}")
    for r_idx, row in enumerate(grid):
        if len(row) != GRID_WIDTH:
            raise ValueError(
                f"{name}[{r_idx}] must have exactly {GRID_WIDTH} columns, got {len(row)}"
            )
    return grid


# ---------------------------------------------------------------------------
# Common & error schemas
# ---------------------------------------------------------------------------


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class ApiErrorDetail(ApiModel):
    code: str
    message: str
    field: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ApiErrorResponse(ApiModel):
    error: ApiErrorDetail
    request_id: str
    timestamp_utc: str
    contract_version: str = CONTRACT_VERSION


class ModelInfo(ApiModel):
    """Metadata describing one model/capability exposed by the API."""

    model_id: str
    module: Literal["prevent", "react", "contain", "physics"]
    version: str
    availability: ModelAvailability
    description: str
    supported_horizons_h: list[int] | None = None
    limitations: list[str] = Field(default_factory=list)
    is_provisional: bool = False


class HealthResponse(ApiModel):
    status: Literal["ok", "degraded"]
    service: str
    is_mock: bool = Field(
        description="[PROPOSED] True when served by the standalone mock server."
    )
    contract_version: str = CONTRACT_VERSION
    timestamp_utc: str
    models_loaded: bool
    warnings: list[str] = Field(default_factory=list)


class CapabilitiesResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    api_prefix: str = API_PREFIX
    is_mock: bool
    grid_height: int = GRID_HEIGHT
    grid_width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_minutes: int = TIME_STEP_MINUTES
    simulation_area_km2: float = SIMULATION_AREA_KM2
    canonical_crs: str = CANONICAL_CRS
    supported_forecast_horizons_h: list[int] = Field(
        default_factory=lambda: list(SUPPORTED_FORECAST_HORIZONS_H)
    )
    supported_interventions: dict[str, bool] = Field(
        description="Whether each InterventionActionType is implemented in WildfireSimEnv."
    )
    models: list[ModelInfo]
    locked_holdout_note: str = (
        "2024 chronological holdout (104 wildfire incidents) remains strictly locked."
    )


class JobStatusResponse(ApiModel):
    """[PROPOSED] Asynchronous job tracking for CPU-intensive simulations or optimization."""

    job_id: str
    job_type: Literal["react_forecast", "simulation_rollout", "contain_optimization"]
    status: JobStatus
    progress: float = Field(ge=0.0, le=1.0)
    submitted_at_utc: str
    started_at_utc: str | None = None
    completed_at_utc: str | None = None
    result_url: str | None = None
    error: ApiErrorDetail | None = None
    data_origin: DataOrigin = DataOrigin.SYNTHETIC_MOCK


# ---------------------------------------------------------------------------
# GeoJSON helper schemas (ALWAYS EPSG:4326 [lon, lat])
# ---------------------------------------------------------------------------


class FireFrontFeatureProperties(ApiModel):
    layer: str
    crs_original: str = CANONICAL_CRS
    time_min: float | None = None
    horizon_h: int | None = None
    data_origin: DataOrigin = DataOrigin.SYNTHETIC_MOCK


class GeoJsonFeature(ApiModel):
    type: Literal["Feature"] = "Feature"
    id: str | None = None
    geometry: dict[str, Any]
    properties: dict[str, Any] = Field(default_factory=dict)


class GeoJsonFeatureCollection(ApiModel):
    """RFC 7946 GeoJSON FeatureCollection strictly in WGS84 (EPSG:4326, [lon, lat])."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    crs_standard: Literal["EPSG:4326"] = "EPSG:4326"
    source_crs: str = CANONICAL_CRS
    features: list[GeoJsonFeature]


# ---------------------------------------------------------------------------
# Environment schemas
# ---------------------------------------------------------------------------


class SpatialMetadataModel(ApiModel):
    """[IMPLEMENTED] Mirrors fireline.data.schema.SpatialMetadata."""

    crs: str = CANONICAL_CRS
    height: int = GRID_HEIGHT
    width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    transform: tuple[float, float, float, float, float, float] = Field(
        description="Rasterio north-up affine coefficients (a, b, c, d, e, f). "
        "Row-major origin (c, f) is top-left corner; pixel center (r, c) = "
        "(x0 + (col + 0.5)*a, y0 + (row + 0.5)*e)."
    )
    bounds: tuple[float, float, float, float] = Field(
        description="Projected CRS bounds (left, bottom, right, top) in meters."
    )
    bounds_wgs84: tuple[float, float, float, float] | None = Field(
        default=None,
        description="[DERIVED] Approximate WGS84 bounding box (min_lon, min_lat, max_lon, max_lat).",
    )
    grid_north_offset_deg: float | None = Field(
        default=None,
        description="[DERIVED] Clockwise rotation from projected +y axis to true north (deg).",
    )
    window_anchor_strategy: str = "initial_ignition"
    anchor_x: float | None = None
    anchor_y: float | None = None


class DomainIntegrityMetrics(ApiModel):
    """[IMPLEMENTED] Mirrors fireline.data.schema.DomainIntegrityMetrics."""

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


class LayerProvenanceModel(ApiModel):
    """[IMPLEMENTED] Mirrors fireline.data.schema.LayerProvenance."""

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
    fill_policy: str = "none"


class EnvironmentWeatherStep(ApiModel):
    """One hourly weather snapshot (native ERA5-Land 9km / RTMA 600m upsampled to 100m)."""

    timestamp_utc: str
    temporal_origin: TemporalOrigin = TemporalOrigin.OBSERVED_NATIVE
    wind_convention: Literal["meteorological_from_true_north_deg"] = (
        "meteorological_from_true_north_deg"
    )
    wind_speed_ms: GridFloat2D
    wind_dir_from_deg: GridFloat2D
    dead_fm_1h_pct: GridFloat2D
    dead_fm_10h_pct: GridFloat2D
    dead_fm_100h_pct: GridFloat2D
    live_herb_fm_pct: GridFloat2D
    live_woody_fm_pct: GridFloat2D
    temperature_c: GridFloat2D
    dewpoint_c: GridFloat2D | None = None
    surface_pressure_hpa: GridFloat2D | None = None
    precipitation_24h_mm: GridFloat2D | None = Field(
        default=None,
        description="24h precipitation depth in mm (note: repo ERA5 tp is daily cum resetting 01:00 UTC).",
    )
    valid_mask: GridBool2D

    @field_validator(
        "wind_speed_ms",
        "wind_dir_from_deg",
        "dead_fm_1h_pct",
        "dead_fm_10h_pct",
        "dead_fm_100h_pct",
        "live_herb_fm_pct",
        "live_woody_fm_pct",
        "temperature_c",
        "valid_mask",
    )
    @classmethod
    def check_weather_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "weather_grid")


class ScenarioSummary(ApiModel):
    """Compact metadata for scenario discovery listing."""

    scenario_id: str
    title: str
    description: str
    category: str
    data_origin: DataOrigin
    is_synthetic: bool
    is_provisional: bool = False
    year: int | None = None
    incident_id: str | None = None
    region: str | None = None
    crs: str = CANONICAL_CRS
    bounds_wgs84: tuple[float, float, float, float] | None = None
    grid_height: int = GRID_HEIGHT
    grid_width: int = GRID_WIDTH
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_minutes: int = TIME_STEP_MINUTES
    initial_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    initial_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    valid_domain_fraction: float = Field(ge=0.0, le=1.0)
    missing_fields: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class ScenarioListResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    is_mock: bool
    count: int = Field(ge=0)
    scenarios: list[ScenarioSummary]


class EnvironmentResponse(ApiModel):
    """Complete environment payload for one 64x64 @ 100m scenario."""

    contract_version: str = CONTRACT_VERSION
    scenario_id: str
    incident_id: str
    source_dataset: str
    data_origin: DataOrigin
    observation_mode: ObservationMode = ObservationMode.HISTORICAL_HINDCAST
    initialization_mode: InitializationMode = InitializationMode.EARLIEST_OBSERVATION_CENTROID
    forecast_issue_time_utc: str | None = None
    year: int
    region: str | None = None
    split: str | None = None
    spatial: SpatialMetadataModel
    domain_integrity: DomainIntegrityMetrics | None = None
    time_step_minutes: int = TIME_STEP_MINUTES

    # Static 64x64 grids (row-major, null = missing/nodata)
    elevation_m: GridFloat2D
    slope_deg: GridFloat2D
    aspect_deg: GridFloat2D
    canopy_cover_pct: GridFloat2D | None = None
    fuel_model_40: GridInt2D
    fuel_model_13: GridInt2D | None = None
    existing_veg_type: GridInt2D | None = None
    burnable_mask: GridBool2D
    valid_domain_mask: GridBool2D
    roads_mask: GridInt2D | None = Field(
        default=None, description="Optional roads raster class (unavailable in Alaska)."
    )
    water_sources_mask: GridBool2D | None = Field(
        default=None,
        description="[PROPOSED] Optional boolean water source mask derived from fuel NB8 (code 98) or GIS.",
    )
    water_sources_geojson: GeoJsonFeatureCollection | None = Field(
        default=None, description="[PROPOSED] Water source point/polygon features in EPSG:4326."
    )

    # Dynamic fire initial state and weather sequence
    initial_fire_mask: GridBool2D
    initial_frp_w_m2: GridFloat2D | None = None
    weather_issue_index: int = Field(ge=0)
    weather_sequence: list[EnvironmentWeatherStep] = Field(min_length=1)

    layer_provenance: dict[str, LayerProvenanceModel] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)

    @field_validator(
        "elevation_m",
        "slope_deg",
        "aspect_deg",
        "fuel_model_40",
        "burnable_mask",
        "valid_domain_mask",
        "initial_fire_mask",
    )
    @classmethod
    def check_static_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "static_grid")


# ---------------------------------------------------------------------------
# PREVENT schemas
# ---------------------------------------------------------------------------


class PreventFactorBreakdown(ApiModel):
    """[IMPLEMENTED] Six equal-weight midrank percentile factor grids (0..100 or null)."""

    heat: GridFloat2D
    dry_day: GridFloat2D
    wind: GridFloat2D
    slope: GridFloat2D
    dryness: GridFloat2D
    fine_load: GridFloat2D

    @field_validator("heat", "dry_day", "wind", "slope", "dryness", "fine_load")
    @classmethod
    def check_factor_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "factor_percentile")


class PreventAnalysisRequest(ApiModel):
    """[PROPOSED] Request to run within-grid relative environmental susceptibility."""

    scenario_id: str | None = None
    timestamp_utc: str | None = None
    include_factors: bool = True
    # Optional inline override grids (must be 64x64 if provided)
    override_temperature_c: GridFloat2D | None = None
    override_precipitation_24h_mm: GridFloat2D | None = None
    override_wind_speed_ms: GridFloat2D | None = None
    override_dead_fm_1h_pct: GridFloat2D | None = None


class PreventAnalysisResponse(ApiModel):
    """[IMPLEMENTED + DERIVED] PREVENT relative susceptibility output.

    CRITICAL SCIENTIFIC GUARDRAIL:
    `ignition_probability` MUST ALWAYS be `null` under `within_grid_rank_v1`.
    Relative percentile susceptibility is NOT calibrated ignition probability.
    """

    contract_version: str = CONTRACT_VERSION
    scenario_id: str
    data_origin: DataOrigin
    model: str = "within_grid_rank_v1"
    model_availability: ModelAvailability = ModelAvailability.AVAILABLE
    timestamp_utc: str | None = None
    spatial: SpatialMetadataModel

    # [IMPLEMENTED] Direct Vulnerability dataclass fields
    relative_percentile: GridFloat2D = Field(
        description="Within-grid midrank percentile (0–100) over valid burnable cells. "
        "NOT comparable across different grids or dates; NOT ignition probability."
    )
    valid_mask: GridBool2D = Field(
        description="True for cells with finite inputs, 0<=slope<90, valid burnable FBFM40."
    )
    sensitivity_points: GridFloat2D = Field(
        description="Leave-one-factor-out maximum absolute percentile shift (points)."
    )
    factor_percentiles: PreventFactorBreakdown | None = None

    # [DERIVED] Qualitative banding for visualization only
    risk_class: GridInt2D = Field(
        description="Derived qualitative class: 0=invalid, 1=low (<20), 2=moderate (20-40), "
        "3=high (40-60), 4=very_high (60-80), 5=extreme (>=80)."
    )
    risk_class_method: RiskClassificationMethod = (
        RiskClassificationMethod.WITHIN_GRID_PERCENTILE_BANDS
    )
    risk_class_counts: dict[str, int]
    valid_cell_count: int = Field(ge=0, le=GRID_CELL_COUNT)
    mean_relative_percentile: float | None = Field(default=None, ge=0.0, le=100.0)
    max_relative_percentile: float | None = Field(default=None, ge=0.0, le=100.0)
    mean_sensitivity_points: float | None = Field(default=None, ge=0.0)

    # STRICT SCIENTIFIC GUARDRAIL
    ignition_probability: None = Field(
        default=None,
        description="ALWAYS null in phase3_v1. True calibrated ignition probability is blocked "
        "(Alberta registry HTTP 403; no discovery-independent negative weather days).",
    )
    ignition_probability_availability: ModelAvailability = ModelAvailability.UNAVAILABLE
    ignition_probability_blocker: str = (
        "Authoritative ignition dataset with true start dates and negative weather days "
        "is unavailable (Alberta registry returned HTTP 403)."
    )
    limitations: list[str] = Field(default_factory=list)

    @field_validator("relative_percentile", "valid_mask", "sensitivity_points", "risk_class")
    @classmethod
    def check_prevent_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "prevent_grid")


class PreventProxyRequest(ApiModel):
    """[IMPLEMENTED] Diagnostic request for UCI #547 lagged fire-day proxy."""

    model: Literal["logistic", "prevent_lightgbm", "prevent_xgboost", "logistic_weather"] = (
        "logistic"
    )
    calibrated: bool = Field(
        default=False,
        description="WARNING: Platt calibration on prevent_xgboost has negative slope (-0.3315) "
        "and reverses ranking. Defaults to raw scores (False).",
    )
    temp_c: float
    rh_pct: float = Field(ge=0.0, le=100.0)
    wind_kmh: float = Field(ge=0.0)
    rain_mm: float = Field(ge=0.0)
    ffmc: float | None = None
    dmc: float | None = None


class PreventProxyResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    target: Literal["uci547_next_day_fire_label"] = "uci547_next_day_fire_label"
    model: str
    calibrated: bool
    fire_day_score: float = Field(ge=0.0, le=1.0)
    is_ignition_probability: Literal[False] = False
    warning: str = (
        "Diagnostic next-day fire-day proxy trained on UCI #547 (Algeria 2012). "
        "Not calibrated ignition probability."
    )


# ---------------------------------------------------------------------------
# REACT schemas
# ---------------------------------------------------------------------------


class ReactForecastRequest(ApiModel):
    """[PROPOSED] Request for offline issue-time REACT forecast."""

    scenario_id: str
    issue_time_utc: str
    max_horizon_hours: ForecastHorizonHours = ForecastHorizonHours.H48
    model_id: ReactModelId = ReactModelId.GATED
    include_physics_arrival: bool = True
    include_geojson_perimeters: bool = True


class ReactHorizonForecast(ApiModel):
    """Prediction slice at one supported AI forecast horizon (12, 24, 36, or 48 h)."""

    horizon_hours: ForecastHorizonHours
    equivalent_sim_steps_10min: int = Field(
        description="horizon_hours * 6 (clarifies relation to 10-minute physics steps)."
    )
    target_time_utc: str

    # [IMPLEMENTED] Direct Prediction dataclass outputs
    growth_probability: float = Field(
        ge=0.0, le=1.0, description="Incident-level probability of new burn growth by horizon."
    )
    growth_gate_threshold: float = Field(ge=0.0, le=1.0)
    growth_gate_open: bool
    spatial_probability_threshold: float = Field(ge=0.0, le=1.0)
    new_burn_probability: GridFloat2D = Field(
        description="Per-cell calibrated probability of newly burned status [0,1]; 0 on initial fire."
    )
    new_burn_mask: GridBool2D = Field(
        description="History-safe binary newly burned mask gated by growth_gate_open."
    )
    cumulative_mask: GridBool2D = Field(
        description="Cumulative fire mask = initial_fire_mask OR new_burn_mask (monotonically non-decreasing)."
    )
    uncertainty_entropy_bits: GridFloat2D = Field(
        description="Per-cell binary Shannon entropy H(p) in bits [0, 1]."
    )

    # [DERIVED] Area & summary metrics consistent with masks
    new_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    new_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    cumulative_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    cumulative_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    mean_uncertainty_bits: float = Field(ge=0.0, le=1.0)
    max_uncertainty_bits: float = Field(ge=0.0, le=1.0)

    # [DERIVED] Optional WGS84 perimeter polygon(s)
    perimeter_geojson: GeoJsonFeatureCollection | None = None

    @field_validator(
        "new_burn_probability", "new_burn_mask", "cumulative_mask", "uncertainty_entropy_bits"
    )
    @classmethod
    def check_react_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "react_horizon_grid")


class ReactForecastResponse(ApiModel):
    """Complete REACT forecast response aligned with fireline.predictive.forecast.Prediction."""

    contract_version: str = CONTRACT_VERSION
    scenario_id: str
    data_origin: DataOrigin
    model_id: str = "logistic+guided_net"
    model_version: str = "phase3_v1"
    model_availability: ModelAvailability = ModelAvailability.AVAILABLE
    weather_mode: WeatherMode = WeatherMode.ISSUE_PERSISTENCE
    issue_time_utc: str
    spatial: SpatialMetadataModel

    # Distinction between AI horizons and physics timesteps
    supported_horizons_h: list[ForecastHorizonHours]
    physics_time_step_minutes: int = TIME_STEP_MINUTES

    initial_fire_mask: GridBool2D
    initial_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    initial_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)

    horizons: list[ReactHorizonForecast]

    # Optional underlying physics arrival-time grids (minutes; null = unreached / inf)
    physics_arrival_time_min: dict[str, GridFloat2D] | None = Field(
        default=None,
        description="Optional per-engine arrival time in minutes from issue time "
        "(null represents unreached / numpy +inf). Keys e.g. 'isotropic_ca', "
        "'anisotropic_ca', 'rothermel_travel_time'.",
    )
    inference_latency_ms: float | None = Field(default=None, ge=0.0)
    notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    @field_validator("initial_fire_mask")
    @classmethod
    def check_init_mask(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "initial_fire_mask")


# ---------------------------------------------------------------------------
# Simulation lifecycle & physics state schemas
# ---------------------------------------------------------------------------


class InterventionRecordModel(ApiModel):
    """[IMPLEMENTED] Mirrors fireline.react.interventions.InterventionRecord."""

    step_index: int = Field(ge=0)
    timestamp_utc: str | None = None
    agent_id: str | None = None
    action_type: InterventionActionType
    rows: list[int]
    cols: list[int]
    strength: float = Field(ge=0.0)
    cells_modified: int = Field(ge=0)


class FireStateSnapshot(ApiModel):
    """[IMPLEMENTED] Serialized observation from WildfireSimEnv.get_observation()."""

    step_index: int = Field(ge=0)
    simulation_time_min: float = Field(ge=0.0)
    simulation_timestamp_utc: str | None = None
    state_grid: GridInt2D = Field(
        description="Discrete cell codes: 0=UNBURNED, 1=BURNING, 2=BURNED, 3=NON_BURNABLE, 4=INVALID."
    )
    arrival_time_min: GridFloat2D = Field(
        description="Continuous arrival time in minutes from t=0 (null = unreached / +inf)."
    )
    burned_mask: GridBool2D
    active_front_mask: GridBool2D
    firebreak_mask: GridBool2D | None = None
    retardant_damping: GridFloat2D | None = None
    water_moisture_bonus_pct: GridFloat2D | None = None

    burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burning_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    active_front_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    boundary_crossed: bool = False
    boundary_contact_steps: int = Field(default=0, ge=0)
    perimeter_geojson: GeoJsonFeatureCollection | None = None

    @field_validator("state_grid", "arrival_time_min", "burned_mask", "active_front_mask")
    @classmethod
    def check_state_grid(cls, v: Any) -> Any:
        return _assert_grid_shape(v, "fire_state_grid")


class SimulationDeltaUpdate(ApiModel):
    """[PROPOSED] Bandwidth-efficient sparse delta update (never resends static terrain)."""

    step_index: int = Field(ge=0)
    simulation_time_min: float = Field(ge=0.0)
    simulation_timestamp_utc: str | None = None
    changed_cells: list[tuple[int, int, int, float | None]] = Field(
        description="Tuples of (row, col, new_state_code, arrival_time_min_or_null)."
    )
    active_front_cells_rc: list[tuple[int, int]] = Field(default_factory=list)
    burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burning_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    boundary_crossed: bool = False


class ResourceConfig(ApiModel):
    """[PROVISIONAL] Initial resource budgets for a simulation or CONTAIN run."""

    max_hand_crews: int = Field(default=2, ge=0)
    max_engines: int = Field(default=2, ge=0)
    max_air_tankers: int = Field(default=1, ge=0)
    max_helicopters: int = Field(default=1, ge=0)
    max_dozers: int = Field(default=1, ge=0)
    total_water_liters: float = Field(default=40000.0, ge=0.0)
    total_retardant_liters: float = Field(default=20000.0, ge=0.0)
    max_control_line_cells: int = Field(default=120, ge=0)
    is_provisional: bool = True


class ResourceConfigUpdateRequest(ApiModel):
    resources: ResourceConfig


class SimulationCreateRequest(ApiModel):
    scenario_id: str
    model_id: ReactModelId = ReactModelId.ANISOTROPIC_CA
    mode: SimulationMode = SimulationMode.PHYSICS_BASELINE
    max_steps: int = Field(default=72, ge=1, le=1008, description="72 steps = 12 h at 10 min/step.")
    playback_speed: float = Field(default=1.0, gt=0.0, le=60.0)
    weather_mode: WeatherMode = WeatherMode.ISSUE_PERSISTENCE
    seed: int = 2026
    stochastic_sigma: float = Field(default=0.0, ge=0.0, le=1.0)
    n_substeps: int = Field(default=1, ge=1, le=10)
    burn_duration_min: float = Field(default=120.0, gt=0.0)
    resources: ResourceConfig | None = None


class SimulationSession(ApiModel):
    contract_version: str = CONTRACT_VERSION
    session_id: str
    scenario_id: str
    data_origin: DataOrigin
    model_id: str
    mode: SimulationMode
    status: SimulationStatus
    weather_mode: WeatherMode
    created_at_utc: str
    updated_at_utc: str
    wall_clock_elapsed_s: float = Field(default=0.0, ge=0.0)
    playback_speed: float = Field(default=1.0, gt=0.0, le=60.0)

    # Simulation clock (distinct from wall-clock time!)
    time_step_minutes: int = TIME_STEP_MINUTES
    current_step: int = Field(ge=0)
    max_steps: int = Field(ge=1)
    simulation_time_min: float = Field(ge=0.0)
    simulation_timestamp_utc: str | None = None

    seed: int
    latest_seq: int = Field(default=0, ge=0)
    spatial: SpatialMetadataModel
    state: FireStateSnapshot | None = None
    interventions_applied: list[InterventionRecordModel] = Field(default_factory=list)
    resources: ResourceConfig | None = None
    error: ApiErrorDetail | None = None


class SimActionResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    session_id: str
    action: Literal["start", "pause", "resume", "reset", "stop"]
    previous_status: SimulationStatus
    status: SimulationStatus
    current_step: int = Field(ge=0)
    simulation_time_min: float = Field(ge=0.0)
    message: str
    updated_at_utc: str


class FireHistoryPoint(ApiModel):
    """Lightweight summary entry for historical playback timeline scrubbing."""

    step_index: int = Field(ge=0)
    simulation_time_min: float = Field(ge=0.0)
    simulation_timestamp_utc: str | None = None
    burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burning_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    active_front_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    interventions_at_step: int = Field(default=0, ge=0)
    delta: SimulationDeltaUpdate | None = None


class SimulationStepHistoryResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    session_id: str
    scenario_id: str
    data_origin: DataOrigin
    time_step_minutes: int = TIME_STEP_MINUTES
    total_steps: int = Field(ge=0)
    points: list[FireHistoryPoint]


class InterventionApplyRequest(ApiModel):
    action_type: InterventionActionType
    rows: list[int] = Field(min_length=1)
    cols: list[int] = Field(min_length=1)
    strength: float = Field(default=1.0, ge=0.0)
    agent_id: str | None = None

    @model_validator(mode="after")
    def validate_pairs(self) -> "InterventionApplyRequest":
        if len(self.rows) != len(self.cols):
            raise ValueError("rows and cols must have identical length")
        for r, c in zip(self.rows, self.cols):
            if not (0 <= r < GRID_HEIGHT and 0 <= c < GRID_WIDTH):
                raise ValueError(f"Coordinate ({r}, {c}) out of 64x64 bounds")
        return self


class InterventionApplyResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    session_id: str
    step_index: int = Field(ge=0)
    action_type: InterventionActionType
    cells_requested: int = Field(ge=0)
    cells_modified: int = Field(ge=0)
    effective_strength: float = Field(ge=0.0)
    data_origin: DataOrigin
    message: str


# ---------------------------------------------------------------------------
# [PROVISIONAL] Phase 4 CONTAIN schemas (synthetic/extensible only)
# ---------------------------------------------------------------------------


class ContainTask(ApiModel):
    """[PROVISIONAL] Assigned tactical task for a firefighting agent."""

    task_id: str
    agent_id: str
    task_type: ContainTaskType
    status: ContainTaskStatus
    target_cells: list[tuple[int, int]] = Field(default_factory=list)
    assigned_step: int = Field(ge=0)
    estimated_duration_min: float = Field(ge=0.0)
    progress: float = Field(ge=0.0, le=1.0)
    priority: int = Field(ge=1, le=5)
    rationale: str | None = None


class AgentState(ApiModel):
    """[PROVISIONAL] Live state of a firefighting resource agent."""

    agent_id: str
    agent_type: AgentType
    name: str
    status: AgentStatus
    row: float = Field(ge=0.0, lt=float(GRID_HEIGHT))
    col: float = Field(ge=0.0, lt=float(GRID_WIDTH))
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    speed_cells_per_step: float = Field(ge=0.0)
    capacity_water_l: float = Field(ge=0.0)
    remaining_water_l: float = Field(ge=0.0)
    capacity_retardant_l: float = Field(ge=0.0)
    remaining_retardant_l: float = Field(ge=0.0)
    capacity_line_cells: int = Field(ge=0)
    remaining_line_cells: int = Field(ge=0)
    cooldown_remaining_min: float = Field(default=0.0, ge=0.0)
    task_progress: float = Field(default=0.0, ge=0.0, le=1.0)
    active_task: ContainTask | None = None
    planned_route: list[tuple[float, float]] = Field(
        default_factory=list, description="Sequence of (row, col) grid waypoints."
    )
    planned_route_wgs84: list[tuple[float, float]] | None = Field(
        default=None, description="Sequence of [lon, lat] WGS84 waypoints."
    )
    is_provisional: bool = True

    @model_validator(mode="after")
    def validate_non_negative_resources(self) -> "AgentState":
        if self.remaining_water_l > self.capacity_water_l + 1e-6:
            raise ValueError("remaining_water_l exceeds capacity_water_l")
        if self.remaining_retardant_l > self.capacity_retardant_l + 1e-6:
            raise ValueError("remaining_retardant_l exceeds capacity_retardant_l")
        if self.remaining_line_cells > self.capacity_line_cells:
            raise ValueError("remaining_line_cells exceeds capacity_line_cells")
        return self


class ResourceAllocationRecommendation(ApiModel):
    """[PROVISIONAL] Suggested Phase 4 resource dispatch assignment."""

    recommendation_id: str
    agent_id: str
    agent_type: AgentType
    action_type: InterventionActionType
    target_cells: list[tuple[int, int]]
    start_step: int = Field(ge=0)
    estimated_cost_water_l: float = Field(default=0.0, ge=0.0)
    estimated_cost_retardant_l: float = Field(default=0.0, ge=0.0)
    estimated_area_saved_km2: float | None = Field(default=None, ge=0.0)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    rationale: str


class ContainConstraintViolation(ApiModel):
    """[PROVISIONAL] Reports infeasible assignments or resource shortfalls."""

    code: str
    severity: Literal["warning", "error"]
    message: str
    agent_id: str | None = None
    task_id: str | None = None
    shortfall_amount: float | None = Field(default=None, ge=0.0)
    shortfall_unit: str | None = None


class ContainComparisonMetrics(ApiModel):
    """[PROVISIONAL] Baseline (unmitigated) vs intervention comparison."""

    horizon_steps: int = Field(ge=0)
    horizon_hours: float = Field(ge=0.0)
    baseline_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    baseline_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    intervention_burned_cells: int = Field(ge=0, le=GRID_CELL_COUNT)
    intervention_burned_area_km2: float = Field(ge=0.0, le=SIMULATION_AREA_KM2)
    burned_area_avoided_km2: float
    burned_area_avoided_pct: float
    containment_progress_pct: float = Field(ge=0.0, le=100.0)
    water_utilization_pct: float = Field(ge=0.0, le=100.0)
    retardant_utilization_pct: float = Field(ge=0.0, le=100.0)
    line_utilization_pct: float = Field(ge=0.0, le=100.0)
    resource_exhausted: bool = False


class ContainOptimizationRequest(ApiModel):
    """[PROVISIONAL] Request for future Phase 4 CONTAIN optimization."""

    scenario_id: str
    session_id: str | None = None
    horizon_hours: float = Field(default=6.0, gt=0.0, le=48.0)
    objective: Literal[
        "minimize_burned_area", "protect_assets", "balanced_resource_cost"
    ] = "minimize_burned_area"
    resources: ResourceConfig = Field(default_factory=ResourceConfig)
    use_react_uncertainty: bool = True
    seed: int = 2026


class ContainOptimizationResponse(ApiModel):
    """[PROVISIONAL] Synthetic Phase 4 CONTAIN contract placeholder."""

    contract_version: str = CONTRACT_VERSION
    plan_id: str
    scenario_id: str
    session_id: str | None = None
    data_origin: Literal[DataOrigin.PROVISIONAL_SYNTHETIC] = DataOrigin.PROVISIONAL_SYNTHETIC
    is_provisional: Literal[True] = True
    model_availability: ModelAvailability = ModelAvailability.PROVISIONAL
    status: Literal["feasible", "partial_feasible", "infeasible", "resource_exhausted"]
    agents: list[AgentState]
    recommendations: list[ResourceAllocationRecommendation]
    interventions_planned: list[InterventionRecordModel]
    metrics: ContainComparisonMetrics
    constraint_violations: list[ContainConstraintViolation] = Field(default_factory=list)
    agents_geojson: GeoJsonFeatureCollection | None = None
    routes_geojson: GeoJsonFeatureCollection | None = None
    interventions_geojson: GeoJsonFeatureCollection | None = None
    disclaimer: str = (
        "PROVISIONAL PHASE 4 CONTRACT: All CONTAIN recommendations, agents, and metrics "
        "in v1.0.0 fixtures are synthetic placeholders. Phase 4 CONTAIN algorithms are not implemented."
    )


class SimulationComparisonResponse(ApiModel):
    contract_version: str = CONTRACT_VERSION
    scenario_id: str
    baseline_session_id: str
    intervention_session_id: str
    data_origin: DataOrigin
    is_provisional: bool = True
    metrics: ContainComparisonMetrics
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# WebSocket Event Envelope
# ---------------------------------------------------------------------------


class WsEnvelope(ApiModel):
    """Standard envelope for every WebSocket message."""

    event_id: str
    event_type: WsEventType
    session_id: str
    seq: int = Field(ge=0, description="Monotonically increasing sequence number per session.")
    wall_clock_utc: str = Field(description="Server wall-clock ISO-8601 UTC emit time.")
    simulation_time_min: float = Field(ge=0.0, description="Elapsed simulated minutes.")
    simulation_timestamp_utc: str | None = None
    playback_speed: float = Field(default=1.0, gt=0.0, le=60.0)
    data_origin: DataOrigin = DataOrigin.SYNTHETIC_MOCK
    is_provisional: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)
