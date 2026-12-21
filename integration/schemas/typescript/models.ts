/**
 * FIRELINE Shared API Contract v1.0.0 — TypeScript Definitions.
 *
 * Strictly synchronized with `integration/schemas/python/models.py`.
 * Zero Python or ML dependencies required.
 *
 * Provenance legend:
 * - [IMPLEMENTED]: Exists directly in Phase 1–3 repository code.
 * - [DERIVED]: Computed deterministically from implemented outputs.
 * - [PROPOSED]: New REST/WebSocket integration wrapper field.
 * - [PROVISIONAL]: Future Phase 4 CONTAIN field (synthetic placeholder only).
 */

export const CONTRACT_VERSION = "1.0.0" as const;
export const API_VERSION = "v1" as const;
export const API_PREFIX = "/api/v1" as const;

export const GRID_HEIGHT = 64 as const;
export const GRID_WIDTH = 64 as const;
export const GRID_CELL_COUNT = 4096 as const;
export const SPATIAL_RESOLUTION_M = 100.0 as const;
export const TIME_STEP_MINUTES = 10 as const;
export const CELL_AREA_KM2 = 0.01 as const;
export const SIMULATION_AREA_KM2 = 40.96 as const;
export const CANONICAL_CRS = "EPSG:5070" as const;
export const SUPPORTED_FORECAST_HORIZONS_H = [12, 24, 36, 48] as const;

// Row-major 64x64 nested arrays (null = missing / nodata / unreached)
export type GridFloat2D = (number | null)[][];
export type GridInt2D = (number | null)[][];
export type GridBool2D = boolean[][];

// ---------------------------------------------------------------------------
// Enumerations (exact string/int values mirror Python models.py)
// ---------------------------------------------------------------------------

export enum DataOrigin {
  HISTORICAL_OBSERVATION = "historical_observation",
  MODEL_GENERATED = "model_generated",
  SIMULATION_GENERATED = "simulation_generated",
  HYBRID_FORECAST = "hybrid_forecast",
  SYNTHETIC_MOCK = "synthetic_mock",
  PROVISIONAL_SYNTHETIC = "provisional_synthetic",
}

export enum TemporalOrigin {
  OBSERVED_NATIVE = "observed_native",
  INTERPOLATED_NON_GROUND_TRUTH = "interpolated_non_ground_truth",
  SIMULATED_STEP = "simulated_step",
}

export enum InitializationMode {
  EARLIEST_OBSERVATION_CENTROID = "earliest_observation_centroid",
  EARLIEST_OBSERVED_PIXEL = "earliest_observed_pixel",
  TRUE_IGNITION_POINT = "true_ignition_point",
  EXTERNAL_INITIAL_POINT = "external_initial_point",
  RASTER_CENTER_FALLBACK = "raster_center_fallback",
}

export enum ObservationMode {
  HISTORICAL_HINDCAST = "historical_hindcast",
  OPERATIONAL_FORECAST = "operational_forecast",
}

export enum BurnStateCode {
  UNBURNED = 0,
  BURNING = 1,
  BURNED = 2,
  NON_BURNABLE = 3,
  INVALID = 4,
}

export type ForecastHorizonHours = 12 | 24 | 36 | 48;

export enum WeatherMode {
  ISSUE_PERSISTENCE = "issue_persistence",
  HOURLY_SERIES = "hourly_series",
  HOURLY_REPLAY_ORACLE = "hourly_replay_oracle",
}

export enum ReactModelId {
  GATED = "logistic+guided_net",
  GATED_CA = "logistic+anisotropic_ca",
  GUIDED_NET = "guided_net",
  DIRECT_NET = "direct_net",
  GUIDED_TREE = "guided_tree",
  DIRECT_TREE = "direct_tree",
  ANISOTROPIC_CA = "anisotropic_ca",
  ISOTROPIC_CA = "isotropic_ca",
  ROTHERMEL = "rothermel_travel_time",
  PERSISTENCE = "persistence",
}

export enum InterventionActionType {
  CONTROL_LINE = "control_line",
  RETARDANT = "retardant",
  WATER = "water",
  /** NOTE: Raises NotImplementedError in WildfireSimEnv v1. */
  BURNOUT = "burnout",
}

export enum ModelAvailability {
  AVAILABLE = "available",
  LIMITED = "limited",
  UNAVAILABLE = "unavailable",
  PROVISIONAL = "provisional",
}

export enum PreventRiskClass {
  LOW = "low",
  MODERATE = "moderate",
  HIGH = "high",
  VERY_HIGH = "very_high",
  EXTREME = "extreme",
  INVALID = "invalid",
}

export enum RiskClassificationMethod {
  WITHIN_GRID_PERCENTILE_BANDS = "within_grid_percentile_bands_v1",
}

export enum SimulationStatus {
  CREATED = "created",
  INITIALIZED = "initialized",
  RUNNING = "running",
  PAUSED = "paused",
  COMPLETED = "completed",
  STOPPED = "stopped",
  FAILED = "failed",
}

export enum SimulationMode {
  PHYSICS_BASELINE = "physics_baseline",
  PHYSICS_WITH_INTERVENTION = "physics_with_intervention",
  CONTAIN_SIMULATION = "contain_simulation",
}

export enum JobStatus {
  QUEUED = "queued",
  RUNNING = "running",
  SUCCEEDED = "succeeded",
  FAILED = "failed",
  CANCELLED = "cancelled",
}

/** [PROVISIONAL] Phase 4 firefighting agent types. */
export enum AgentType {
  HAND_CREW = "hand_crew",
  ENGINE = "engine",
  AIR_TANKER = "air_tanker",
  HELICOPTER = "helicopter",
  DOZER = "dozer",
}

/** [PROVISIONAL] Phase 4 agent operational states. */
export enum AgentStatus {
  IDLE = "idle",
  DISPATCHED = "dispatched",
  EN_ROUTE = "en_route",
  WORKING = "working",
  REFILLING = "refilling",
  COOLDOWN = "cooldown",
  EXHAUSTED = "exhausted",
  OUT_OF_SERVICE = "out_of_service",
}

/** [PROVISIONAL] Phase 4 tactical task types. */
export enum ContainTaskType {
  BUILD_CONTROL_LINE = "build_control_line",
  DROP_RETARDANT = "drop_retardant",
  DROP_WATER = "drop_water",
  PATROL_HOLD = "patrol_hold",
  REFILL = "refill",
  REPOSITION = "reposition",
}

export enum ContainTaskStatus {
  PENDING = "pending",
  IN_PROGRESS = "in_progress",
  COMPLETED = "completed",
  ABORTED = "aborted",
  INFEASIBLE = "infeasible",
}

// ---------------------------------------------------------------------------
// Common & error interfaces
// ---------------------------------------------------------------------------

export interface ApiErrorDetail {
  code: string;
  message: string;
  field: string | null;
  details: Record<string, unknown>;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
  request_id: string;
  timestamp_utc: string;
  contract_version: string;
}

export interface ModelInfo {
  model_id: string;
  module: "prevent" | "react" | "contain" | "physics";
  version: string;
  availability: ModelAvailability;
  description: string;
  supported_horizons_h: number[] | null;
  limitations: string[];
  is_provisional: boolean;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  is_mock: boolean;
  contract_version: string;
  timestamp_utc: string;
  models_loaded: boolean;
  warnings: string[];
}

export interface CapabilitiesResponse {
  contract_version: string;
  api_prefix: string;
  is_mock: boolean;
  grid_height: number;
  grid_width: number;
  resolution_m: number;
  time_step_minutes: number;
  simulation_area_km2: number;
  canonical_crs: string;
  supported_forecast_horizons_h: number[];
  supported_interventions: Record<string, boolean>;
  models: ModelInfo[];
  locked_holdout_note: string;
}

export interface JobStatusResponse {
  job_id: string;
  job_type: "react_forecast" | "simulation_rollout" | "contain_optimization";
  status: JobStatus;
  progress: number;
  submitted_at_utc: string;
  started_at_utc: string | null;
  completed_at_utc: string | null;
  result_url: string | null;
  error: ApiErrorDetail | null;
  data_origin: DataOrigin;
}

// ---------------------------------------------------------------------------
// GeoJSON (strictly WGS84 EPSG:4326, [lon, lat] order)
// ---------------------------------------------------------------------------

export interface GeoJsonFeature {
  type: "Feature";
  id?: string | null;
  geometry: {
    type: string;
    coordinates: unknown;
  };
  properties: Record<string, unknown>;
}

export interface GeoJsonFeatureCollection {
  type: "FeatureCollection";
  crs_standard: "EPSG:4326";
  source_crs: string;
  features: GeoJsonFeature[];
}

// ---------------------------------------------------------------------------
// Environment interfaces
// ---------------------------------------------------------------------------

export interface SpatialMetadataModel {
  crs: string;
  height: number;
  width: number;
  resolution_m: number;
  /** Rasterio affine transform: [a, b, c, d, e, f] */
  transform: [number, number, number, number, number, number];
  /** Projected bounds: [left, bottom, right, top] in meters */
  bounds: [number, number, number, number];
  /** WGS84 bounds: [min_lon, min_lat, max_lon, max_lat] */
  bounds_wgs84: [number, number, number, number] | null;
  grid_north_offset_deg: number | null;
  window_anchor_strategy: string;
  anchor_x: number | null;
  anchor_y: number | null;
}

export interface DomainIntegrityMetrics {
  in_domain_final_burned_px_64x64: number;
  in_domain_final_burned_area_km2: number;
  total_incident_final_burned_px_native: number;
  total_incident_final_burned_area_km2: number;
  in_domain_area_fraction: number;
  lost_outside_domain_area_km2: number;
  touches_domain_boundary: boolean;
  boundary_contact_steps: number;
  first_boundary_contact_step: number | null;
  valid_domain_fraction: number;
}

export interface LayerProvenanceModel {
  canonical_name: string;
  source_name: string | null;
  source_dataset: string;
  units: string;
  native_spatial_res_m: number | null;
  native_temporal_res_hours: number | null;
  grid_res_m: number;
  is_categorical: boolean;
  is_upsampled: boolean;
  is_downsampled: boolean;
  temporal_origin: TemporalOrigin;
  valid_fraction: number;
  fill_policy: string;
}

export interface EnvironmentWeatherStep {
  timestamp_utc: string;
  temporal_origin: TemporalOrigin;
  wind_convention: "meteorological_from_true_north_deg";
  wind_speed_ms: GridFloat2D;
  wind_dir_from_deg: GridFloat2D;
  dead_fm_1h_pct: GridFloat2D;
  dead_fm_10h_pct: GridFloat2D;
  dead_fm_100h_pct: GridFloat2D;
  live_herb_fm_pct: GridFloat2D;
  live_woody_fm_pct: GridFloat2D;
  temperature_c: GridFloat2D;
  dewpoint_c: GridFloat2D | null;
  surface_pressure_hpa: GridFloat2D | null;
  precipitation_24h_mm: GridFloat2D | null;
  valid_mask: GridBool2D;
}

export interface ScenarioSummary {
  scenario_id: string;
  title: string;
  description: string;
  category: string;
  data_origin: DataOrigin;
  is_synthetic: boolean;
  is_provisional: boolean;
  year: number | null;
  incident_id: string | null;
  region: string | null;
  crs: string;
  bounds_wgs84: [number, number, number, number] | null;
  grid_height: number;
  grid_width: number;
  resolution_m: number;
  time_step_minutes: number;
  initial_burned_cells: number;
  initial_burned_area_km2: number;
  valid_domain_fraction: number;
  missing_fields: string[];
  tags: string[];
}

export interface ScenarioListResponse {
  contract_version: string;
  is_mock: boolean;
  count: number;
  scenarios: ScenarioSummary[];
}

export interface EnvironmentResponse {
  contract_version: string;
  scenario_id: string;
  incident_id: string;
  source_dataset: string;
  data_origin: DataOrigin;
  observation_mode: ObservationMode;
  initialization_mode: InitializationMode;
  forecast_issue_time_utc: string | null;
  year: number;
  region: string | null;
  split: string | null;
  spatial: SpatialMetadataModel;
  domain_integrity: DomainIntegrityMetrics | null;
  time_step_minutes: number;

  elevation_m: GridFloat2D;
  slope_deg: GridFloat2D;
  aspect_deg: GridFloat2D;
  canopy_cover_pct: GridFloat2D | null;
  fuel_model_40: GridInt2D;
  fuel_model_13: GridInt2D | null;
  existing_veg_type: GridInt2D | null;
  burnable_mask: GridBool2D;
  valid_domain_mask: GridBool2D;
  roads_mask: GridInt2D | null;
  water_sources_mask: GridBool2D | null;
  water_sources_geojson: GeoJsonFeatureCollection | null;

  initial_fire_mask: GridBool2D;
  initial_frp_w_m2: GridFloat2D | null;
  weather_issue_index: number;
  weather_sequence: EnvironmentWeatherStep[];

  layer_provenance: Record<string, LayerProvenanceModel>;
  notes: string[];
}

// ---------------------------------------------------------------------------
// PREVENT interfaces
// ---------------------------------------------------------------------------

export interface PreventFactorBreakdown {
  heat: GridFloat2D;
  dry_day: GridFloat2D;
  wind: GridFloat2D;
  slope: GridFloat2D;
  dryness: GridFloat2D;
  fine_load: GridFloat2D;
}

export interface PreventAnalysisRequest {
  scenario_id?: string | null;
  timestamp_utc?: string | null;
  include_factors?: boolean;
  override_temperature_c?: GridFloat2D | null;
  override_precipitation_24h_mm?: GridFloat2D | null;
  override_wind_speed_ms?: GridFloat2D | null;
  override_dead_fm_1h_pct?: GridFloat2D | null;
}

export interface PreventAnalysisResponse {
  contract_version: string;
  scenario_id: string;
  data_origin: DataOrigin;
  model: string;
  model_availability: ModelAvailability;
  timestamp_utc: string | null;
  spatial: SpatialMetadataModel;

  relative_percentile: GridFloat2D;
  valid_mask: GridBool2D;
  sensitivity_points: GridFloat2D;
  factor_percentiles: PreventFactorBreakdown | null;

  risk_class: GridInt2D;
  risk_class_method: RiskClassificationMethod;
  risk_class_counts: Record<string, number>;
  valid_cell_count: number;
  mean_relative_percentile: number | null;
  max_relative_percentile: number | null;
  mean_sensitivity_points: number | null;

  /** ALWAYS null under phase3_v1. Never treat relative_percentile as ignition probability. */
  ignition_probability: null;
  ignition_probability_availability: ModelAvailability;
  ignition_probability_blocker: string;
  limitations: string[];
}

export interface PreventProxyRequest {
  model: "logistic" | "prevent_lightgbm" | "prevent_xgboost" | "logistic_weather";
  calibrated?: boolean;
  temp_c: number;
  rh_pct: number;
  wind_kmh: number;
  rain_mm: number;
  ffmc?: number | null;
  dmc?: number | null;
}

export interface PreventProxyResponse {
  contract_version: string;
  target: "uci547_next_day_fire_label";
  model: string;
  calibrated: boolean;
  fire_day_score: number;
  is_ignition_probability: false;
  warning: string;
}

// ---------------------------------------------------------------------------
// REACT interfaces
// ---------------------------------------------------------------------------

export interface ReactForecastRequest {
  scenario_id: string;
  issue_time_utc: string;
  max_horizon_hours?: ForecastHorizonHours;
  model_id?: ReactModelId;
  include_physics_arrival?: boolean;
  include_geojson_perimeters?: boolean;
}

export interface ReactHorizonForecast {
  horizon_hours: ForecastHorizonHours;
  equivalent_sim_steps_10min: number;
  target_time_utc: string;

  growth_probability: number;
  growth_gate_threshold: number;
  growth_gate_open: boolean;
  spatial_probability_threshold: number;
  new_burn_probability: GridFloat2D;
  new_burn_mask: GridBool2D;
  cumulative_mask: GridBool2D;
  uncertainty_entropy_bits: GridFloat2D;

  new_burned_cells: number;
  new_burned_area_km2: number;
  cumulative_burned_cells: number;
  cumulative_burned_area_km2: number;
  mean_uncertainty_bits: number;
  max_uncertainty_bits: number;

  perimeter_geojson: GeoJsonFeatureCollection | null;
}

export interface ReactForecastResponse {
  contract_version: string;
  scenario_id: string;
  data_origin: DataOrigin;
  model_id: string;
  model_version: string;
  model_availability: ModelAvailability;
  weather_mode: WeatherMode;
  issue_time_utc: string;
  spatial: SpatialMetadataModel;

  supported_horizons_h: ForecastHorizonHours[];
  physics_time_step_minutes: number;

  initial_fire_mask: GridBool2D;
  initial_burned_cells: number;
  initial_burned_area_km2: number;

  horizons: ReactHorizonForecast[];
  physics_arrival_time_min: Record<string, GridFloat2D> | null;
  inference_latency_ms: number | null;
  notes: string[];
  limitations: string[];
}

// ---------------------------------------------------------------------------
// Simulation lifecycle interfaces
// ---------------------------------------------------------------------------

export interface InterventionRecordModel {
  step_index: number;
  timestamp_utc: string | null;
  agent_id: string | null;
  action_type: InterventionActionType;
  rows: number[];
  cols: number[];
  strength: number;
  cells_modified: number;
}

export interface FireStateSnapshot {
  step_index: number;
  simulation_time_min: number;
  simulation_timestamp_utc: string | null;
  state_grid: GridInt2D;
  arrival_time_min: GridFloat2D;
  burned_mask: GridBool2D;
  active_front_mask: GridBool2D;
  firebreak_mask: GridBool2D | null;
  retardant_damping: GridFloat2D | null;
  water_moisture_bonus_pct: GridFloat2D | null;

  burned_cells: number;
  burning_cells: number;
  active_front_cells: number;
  burned_area_km2: number;
  boundary_crossed: boolean;
  boundary_contact_steps: number;
  perimeter_geojson: GeoJsonFeatureCollection | null;
}

export interface SimulationDeltaUpdate {
  step_index: number;
  simulation_time_min: number;
  simulation_timestamp_utc: string | null;
  /** Tuples of [row, col, new_state_code, arrival_time_min_or_null] */
  changed_cells: [number, number, BurnStateCode, number | null][];
  active_front_cells_rc: [number, number][];
  burned_cells: number;
  burning_cells: number;
  burned_area_km2: number;
  boundary_crossed: boolean;
}

export interface ResourceConfig {
  max_hand_crews: number;
  max_engines: number;
  max_air_tankers: number;
  max_helicopters: number;
  max_dozers: number;
  total_water_liters: number;
  total_retardant_liters: number;
  max_control_line_cells: number;
  is_provisional: boolean;
}

export interface ResourceConfigUpdateRequest {
  resources: ResourceConfig;
}

export interface SimulationCreateRequest {
  scenario_id: string;
  model_id?: ReactModelId;
  mode?: SimulationMode;
  max_steps?: number;
  playback_speed?: number;
  weather_mode?: WeatherMode;
  seed?: number;
  stochastic_sigma?: number;
  n_substeps?: number;
  burn_duration_min?: number;
  resources?: ResourceConfig | null;
}

export interface SimulationSession {
  contract_version: string;
  session_id: string;
  scenario_id: string;
  data_origin: DataOrigin;
  model_id: string;
  mode: SimulationMode;
  status: SimulationStatus;
  weather_mode: WeatherMode;
  created_at_utc: string;
  updated_at_utc: string;
  wall_clock_elapsed_s: number;
  playback_speed: number;

  time_step_minutes: number;
  current_step: number;
  max_steps: number;
  simulation_time_min: number;
  simulation_timestamp_utc: string | null;

  seed: number;
  latest_seq: number;
  spatial: SpatialMetadataModel;
  state: FireStateSnapshot | null;
  interventions_applied: InterventionRecordModel[];
  resources: ResourceConfig | null;
  error: ApiErrorDetail | null;
}

export interface SimActionResponse {
  contract_version: string;
  session_id: string;
  action: "start" | "pause" | "resume" | "reset" | "stop";
  previous_status: SimulationStatus;
  status: SimulationStatus;
  current_step: number;
  simulation_time_min: number;
  message: string;
  updated_at_utc: string;
}

export interface FireHistoryPoint {
  step_index: number;
  simulation_time_min: number;
  simulation_timestamp_utc: string | null;
  burned_cells: number;
  burning_cells: number;
  active_front_cells: number;
  burned_area_km2: number;
  interventions_at_step: number;
  delta: SimulationDeltaUpdate | null;
}

export interface SimulationStepHistoryResponse {
  contract_version: string;
  session_id: string;
  scenario_id: string;
  data_origin: DataOrigin;
  time_step_minutes: number;
  total_steps: number;
  points: FireHistoryPoint[];
}

export interface InterventionApplyRequest {
  action_type: InterventionActionType;
  rows: number[];
  cols: number[];
  strength?: number;
  agent_id?: string | null;
}

export interface InterventionApplyResponse {
  contract_version: string;
  session_id: string;
  step_index: number;
  action_type: InterventionActionType;
  cells_requested: number;
  cells_modified: number;
  effective_strength: number;
  data_origin: DataOrigin;
  message: string;
}

// ---------------------------------------------------------------------------
// [PROVISIONAL] Phase 4 CONTAIN interfaces
// ---------------------------------------------------------------------------

export interface ContainTask {
  task_id: string;
  agent_id: string;
  task_type: ContainTaskType;
  status: ContainTaskStatus;
  target_cells: [number, number][];
  assigned_step: number;
  estimated_duration_min: number;
  progress: number;
  priority: number;
  rationale: string | null;
}

export interface AgentState {
  agent_id: string;
  agent_type: AgentType;
  name: string;
  status: AgentStatus;
  row: number;
  col: number;
  lon: number | null;
  lat: number | null;
  speed_cells_per_step: number;
  capacity_water_l: number;
  remaining_water_l: number;
  capacity_retardant_l: number;
  remaining_retardant_l: number;
  capacity_line_cells: number;
  remaining_line_cells: number;
  cooldown_remaining_min: number;
  task_progress: number;
  active_task: ContainTask | null;
  planned_route: [number, number][];
  planned_route_wgs84: [number, number][] | null;
  is_provisional: boolean;
}

export interface ResourceAllocationRecommendation {
  recommendation_id: string;
  agent_id: string;
  agent_type: AgentType;
  action_type: InterventionActionType;
  target_cells: [number, number][];
  start_step: number;
  estimated_cost_water_l: number;
  estimated_cost_retardant_l: number;
  estimated_area_saved_km2: number | null;
  confidence: number | null;
  rationale: string;
}

export interface ContainConstraintViolation {
  code: string;
  severity: "warning" | "error";
  message: string;
  agent_id: string | null;
  task_id: string | null;
  shortfall_amount: number | null;
  shortfall_unit: string | null;
}

export interface ContainComparisonMetrics {
  horizon_steps: number;
  horizon_hours: number;
  baseline_burned_cells: number;
  baseline_burned_area_km2: number;
  intervention_burned_cells: number;
  intervention_burned_area_km2: number;
  burned_area_avoided_km2: number;
  burned_area_avoided_pct: number;
  containment_progress_pct: number;
  water_utilization_pct: number;
  retardant_utilization_pct: number;
  line_utilization_pct: number;
  resource_exhausted: boolean;
}

export interface ContainOptimizationRequest {
  scenario_id: string;
  session_id?: string | null;
  horizon_hours?: number;
  objective?: "minimize_burned_area" | "protect_assets" | "balanced_resource_cost";
  resources?: ResourceConfig;
  use_react_uncertainty?: boolean;
  seed?: number;
}

export interface ContainOptimizationResponse {
  contract_version: string;
  plan_id: string;
  scenario_id: string;
  session_id: string | null;
  data_origin: DataOrigin.PROVISIONAL_SYNTHETIC;
  is_provisional: true;
  model_availability: ModelAvailability;
  status: "feasible" | "partial_feasible" | "infeasible" | "resource_exhausted";
  agents: AgentState[];
  recommendations: ResourceAllocationRecommendation[];
  interventions_planned: InterventionRecordModel[];
  metrics: ContainComparisonMetrics;
  constraint_violations: ContainConstraintViolation[];
  agents_geojson: GeoJsonFeatureCollection | null;
  routes_geojson: GeoJsonFeatureCollection | null;
  interventions_geojson: GeoJsonFeatureCollection | null;
  disclaimer: string;
}

export interface SimulationComparisonResponse {
  contract_version: string;
  scenario_id: string;
  baseline_session_id: string;
  intervention_session_id: string;
  data_origin: DataOrigin;
  is_provisional: boolean;
  metrics: ContainComparisonMetrics;
  timeline: Record<string, unknown>[];
  notes: string[];
}
