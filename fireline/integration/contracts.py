"""Transport-independent requests. No client-supplied file locations or model paths."""

from datetime import datetime, timezone
from functools import wraps
from typing import Annotated, Literal
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

VERSION = "1.1.0"
STABLE = "logistic+guided_net"
SHA = "5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346"
ENGINE = ("isotropic_ca", "anisotropic_ca", "rothermel_travel_time")


def utc(t=None):
    return (t or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class IntegrationError(Exception):
    """Map status and body directly to a transport response."""

    def __init__(self, status, code, message, field=None):
        super().__init__(message)
        self.status = status
        self.body = dict(
            error=dict(code=code, message=message, field=field, details={}),
            request_id="req-" + uuid4().hex,
            timestamp_utc=utc(),
            contract_version=VERSION,
        )


def require(ok, message, field=None, code="INVALID_INPUT", status=422):
    if not ok:
        raise IntegrationError(status, code, message, field)


def boundary(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except IntegrationError:
            raise
        except ValidationError as exc:
            e = exc.errors(include_url=False, include_input=False)[0]
            key = ".".join(map(str, e["loc"]))
            code = "UNSUPPORTED_FORECAST_HORIZON" if key == "max_horizon_hours" else "INVALID_INPUT"
            raise IntegrationError(422, code, e["msg"], key or None) from exc
        except (ValueError, TypeError, OverflowError, IndexError, KeyError) as exc:
            raise IntegrationError(
                422, "INVALID_INPUT", "Check scenario, timestamps, units and resources."
            ) from exc
        except Exception as exc:
            raise IntegrationError(
                500, "PIPELINE_FAILURE", "Processing failed. Inspect the server exception."
            ) from exc

    return call


def guard(name):
    require(isinstance(name, str), "Expected an ID.")
    require(
        "2024" not in name and "holdout" not in name.lower(),
        "Locked split.",
        "scenario_id",
        "LOCKED_HOLDOUT",
        403,
    )


def instant(value):
    require(isinstance(value, str) and "T" in value, "Expected an ISO timestamp with UTC offset.")
    t = datetime.fromisoformat(value)
    require(t.tzinfo is not None, "UTC offset required.")
    t = t.astimezone(timezone.utc)
    require(t.year != 2024, "Locked year.", "timestamp_utc", "LOCKED_HOLDOUT", 403)
    return t


class Wire(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")]
Time = Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\dT.+(Z|[+-]\d\d:\d\d)$")]
Index = Annotated[int, Field(ge=0, lt=64)]
Cell = Annotated[list[Index], Field(min_length=2, max_length=2)]
Count = Annotated[int, Field(ge=0, le=8)]
Speed = Annotated[float, Field(ge=0, le=60)]
Moist = Annotated[float, Field(ge=0, le=500)]
Temp = Annotated[float, Field(gt=-100, lt=80)]
Rain = Annotated[float, Field(ge=0, le=5000)]
Angle = Annotated[float, Field(ge=0, le=360)]


def grid(item):
    row = Annotated[list[item], Field(min_length=64, max_length=64)]
    return Annotated[list[row], Field(min_length=64, max_length=64)]


Mask = grid(bool)
Layer = grid(float | None)
ModelID = Literal[
    "logistic+guided_net",
    "phase5_v2",
    "adaptive",
    "fusion",
    "direct_cal",
    "joint",
    "history",
    "single",
    "native_rank",
    "native_fixed",
    "native_open",
    "context_rank",
    "context_fixed",
    "context_open",
    "augment_rank",
    "augment_fixed",
    "augment_open",
]
Policy = Literal[
    "both",
    "rolling",
    "greedy",
    "static",
    "hungarian",
    "milp",
    "physics_only",
    "nearest",
    "none",
    "top64",
    "sequence",
    "linked",
    "wide",
    "timed",
    "line",
    "portfolio",
    "constrained",
    "scheduler_v1",
    "predictive_rollout_no_react",
    "predictive_rollout_v1",
    "predictive_robust_v1",
    "predictive_mcts_v1",
]
Engine = Literal["anisotropic_ca", "isotropic_ca", "rothermel_travel_time"]


class Settings(Wire):
    react: ModelID = STABLE
    physics: Engine = "anisotropic_ca"
    contain: Policy = "both"
    weather: Literal["issue_persistence"] = "issue_persistence"
    prevent: Literal["within_grid_rank_v1"] = "within_grid_rank_v1"


class Spatial(Wire):
    crs: Literal["EPSG:5070"] = "EPSG:5070"
    height: Literal[64] = 64
    width: Literal[64] = 64
    resolution_m: Literal[100.0] = 100.0
    transform: list[float] = Field(
        min_length=6, max_length=6, description="North-up affine [100,0,left,0,-100,top] in metres."
    )
    bounds: list[float] = Field(
        min_length=4, max_length=4, description="West, south, east, north in projected metres."
    )
    bounds_wgs84: list[float] | None = None
    grid_north_offset_deg: float | None = None
    window_anchor_strategy: str = "initial_ignition"
    anchor_x: float | None = None
    anchor_y: float | None = None


class Weather(Wire):
    timestamp_utc: Time
    temporal_origin: Literal["observed_native", "synthetic", "forecast", "historical_observation"] = (
        "observed_native"
    )
    wind_convention: Literal["meteorological_from_true_north_deg"] = "meteorological_from_true_north_deg"
    wind_speed_ms: grid(Speed)
    wind_dir_from_deg: grid(Angle)
    dead_fm_1h_pct: grid(Moist)
    dead_fm_10h_pct: grid(Moist)
    dead_fm_100h_pct: grid(Moist)
    live_herb_fm_pct: grid(Moist)
    live_woody_fm_pct: grid(Moist)
    temperature_c: grid(Temp | None) | None = None
    precipitation_24h_mm: grid(Rain | None) | None = None
    dewpoint_c: Layer | None = None
    surface_pressure_hpa: Layer | None = None
    valid_mask: Mask | None = None


class Context(Wire):
    detections: Mask
    line: Mask
    timestamps: list[Time] = Field(min_length=7, max_length=7)
    temperature_c: list[Temp] = Field(min_length=7, max_length=7)
    dewpoint_c: list[Temp] = Field(min_length=7, max_length=7)


class Environment(Wire):
    contract_version: Literal["1.0.0", "1.1.0"] = VERSION
    scenario_id: ID
    incident_id: ID
    source_dataset: str
    data_origin: Literal["synthetic_mock", "provisional_synthetic", "historical_observation"]
    year: int
    region: str
    split: Literal["train", "val", "mock", "development"]
    forecast_issue_time_utc: Time
    spatial: Spatial
    time_step_minutes: Literal[10] = 10
    weather_issue_index: int = Field(0, ge=0)
    weather_sequence: list[Weather] = Field(min_length=1, max_length=48)
    elevation_m: grid(Annotated[float, Field(ge=-500, le=9000)] | None)
    slope_deg: grid(Annotated[float, Field(ge=0, lt=90)] | None)
    aspect_deg: grid(Annotated[float, Field(ge=-1, le=360)] | None)
    canopy_cover_pct: grid(Annotated[float, Field(ge=0, le=100)] | None) | None = None
    fuel_model_40: grid(Annotated[int, Field(ge=0, le=255)] | None)
    valid_domain_mask: Mask
    initial_fire_mask: Mask | None = None
    initial_frp_w_m2: grid(Annotated[float, Field(ge=0, le=1e7)] | None) | None = None
    roads_mask: grid(int | None) | None = None
    water_sources_mask: Mask | None = None
    blocked_mask: Mask | None = None
    asset_weights: grid(Annotated[float, Field(ge=0, le=1e5)]) | None = None
    context: Context | None = None
    notes: list[str] = []
    observation_mode: str = "operational_forecast"
    initialization_mode: str = "earliest_observed_pixel"
    burnable_mask: Mask | None = None
    fuel_model_13: Layer | None = None
    existing_veg_type: Layer | None = None
    layer_provenance: dict = {}
    domain_integrity: dict | None = None
    water_sources_geojson: dict | None = None


class Scenario(Wire):
    scenario_id: ID


class Prevent(Scenario):
    timestamp_utc: Time | None = None
    include_factors: bool = True
    override_temperature_c: Temp | None = None
    override_precipitation_24h_mm: Rain | None = None
    override_wind_speed_ms: Speed | None = None
    override_dead_fm_1h_pct: Moist | None = None


class Hourly(Wire):
    initialized: Time
    available: Time
    source: str = Field(min_length=1)
    states: list[Weather] = Field(min_length=12, max_length=48)


class Forecast(Scenario):
    issue_time_utc: Time | None = None
    max_horizon_hours: Literal[12, 24, 36, 48] = 48
    model_id: ModelID | None = None
    include_physics_arrival: bool = False
    include_geojson_perimeters: bool = False
    previous: Mask | None = None
    previous_at: Time | None = None
    hourly: Hourly | None = None


class Proxy(Wire):
    model: Literal["logistic", "lightgbm", "xgboost"] = "logistic"
    calibrated: bool = False
    temp_c: Temp
    rh_pct: float = Field(ge=0, le=100)
    wind_kmh: float = Field(ge=0, le=216)
    rain_mm: Rain
    ffmc: float = Field(ge=0, le=101)
    dmc: float = Field(ge=0, le=5000)


class Daily(Wire):
    date: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    T2M_MAX: Temp
    RH2M: float = Field(ge=0, le=100)
    WS10M: Speed
    PRECTOTCORR: Rain


class Recorded(Wire):
    site: ID
    day: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    weather: list[Daily] = Field(min_length=30, max_length=30)
    model: Literal["site_weather", "adapted", "original"] = "site_weather"


class Resources(Wire):
    max_hand_crews: Count = 1
    max_dozers: Count = 1
    max_engines: Count = 1
    max_helicopters: Count = 1
    max_air_tankers: Count = 1
    total_water_liters: float = Field(12600, ge=0, le=1e8, multiple_of=1)
    total_retardant_liters: float = Field(8000, ge=0, le=1e8, multiple_of=1)
    max_control_line_cells: int = Field(28, ge=0, le=4096)
    is_provisional: Literal[True] = True


class Update(Wire):
    resources: Resources
    bases: dict[str, list[Cell]] | None = None


class Create(Scenario):
    model_id: Engine | None = None
    mode: Literal["contain_simulation", "physics_only", "baseline", "simulation"] = "contain_simulation"
    max_steps: int = Field(72, ge=1, le=288)
    playback_speed: float = Field(1, ge=0.25, le=60)
    weather_mode: Literal["issue_persistence"] = "issue_persistence"
    seed: int = Field(2026, ge=0, le=2**32 - 1)
    stochastic_sigma: float = Field(0, ge=0, le=1)
    n_substeps: int = Field(1, ge=1, le=12)
    burn_duration_min: Literal[120.0] = 120.0
    resources: Resources | None = None
    bases: dict[str, list[Cell]] | None = None
    policy: Policy | None = None
    react_model: ModelID | None = None


class Optimize(Scenario):
    session_id: ID | None = None
    horizon_hours: float = Field(12, gt=0, le=48)
    objective: Literal["minimize_burned_area"] = "minimize_burned_area"
    resources: Resources | None = None
    use_react_uncertainty: bool = False
    seed: int = Field(2026, ge=0, le=2**32 - 1)


class Intervention(Wire):
    action_type: Literal["control_line", "water", "retardant", "burnout", "refill", "reposition"]
    rows: list[Index] = Field(min_length=1, max_length=4096)
    cols: list[Index] = Field(min_length=1, max_length=4096)
    strength: float | None = Field(None, gt=0, le=150)
    agent_id: ID | None = None

    @model_validator(mode="after")
    def paired(self):
        if len(self.rows) != len(self.cols) or len(set(zip(self.rows, self.cols))) != len(self.rows):
            raise ValueError("Expected distinct row and column pairs.")
        return self


class Advance(Wire):
    steps: int = Field(1, ge=1, le=288)


class Transition(Wire):
    action: Literal["start", "pause", "resume", "reset", "stop"]


class Restore(Wire):
    checkpoint_id: ID


class Outage(Wire):
    agent_id: ID
