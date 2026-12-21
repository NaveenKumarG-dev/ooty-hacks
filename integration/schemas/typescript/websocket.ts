/**
 * FIRELINE Real-Time WebSocket Event Contract v1.0.0 — TypeScript Definitions.
 *
 * Strictly synchronized with `integration/schemas/python/models.py:WsEventType`
 * and `integration/contracts/websocket.md`.
 */

import type {
  AgentState,
  ApiErrorDetail,
  ContainTask,
  DataOrigin,
  FireStateSnapshot,
  InterventionActionType,
  SimulationDeltaUpdate,
  SimulationStatus,
  SpatialMetadataModel,
} from "./models";

export enum WsEventType {
  SIMULATION_INITIALIZED = "simulation.initialized",
  SIMULATION_STARTED = "simulation.started",
  SIMULATION_STEP_COMPLETED = "simulation.step_completed",
  FIRE_STATE_UPDATED = "fire.state_updated",
  WEATHER_UPDATED = "weather.updated",
  AGENT_DEPLOYED = "agent.deployed",
  AGENT_MOVED = "agent.moved",
  AGENT_TASK_ASSIGNED = "agent.task_assigned",
  INTERVENTION_APPLIED = "intervention.applied",
  RESOURCE_DEPLETED = "resource.depleted",
  SIMULATION_PAUSED = "simulation.paused",
  SIMULATION_RESUMED = "simulation.resumed",
  SIMULATION_COMPLETED = "simulation.completed",
  SIMULATION_FAILED = "simulation.failed",
  ERROR = "error",
  HEARTBEAT = "heartbeat",
}

export interface WsEnvelope<T extends WsEventType = WsEventType, P = Record<string, unknown>> {
  event_id: string;
  event_type: T;
  session_id: string;
  /** Monotonically increasing per-session sequence number (for reconnection & ordering). */
  seq: number;
  wall_clock_utc: string;
  /** Elapsed simulation minutes (distinct from wall clock!). */
  simulation_time_min: number;
  simulation_timestamp_utc: string | null;
  playback_speed: number;
  data_origin: DataOrigin;
  is_provisional: boolean;
  payload: P;
}

export interface SimulationInitializedPayload {
  scenario_id: string;
  model_id: string;
  max_steps: number;
  time_step_minutes: number;
  spatial: SpatialMetadataModel;
  initial_burned_cells: number;
  initial_burned_area_km2: number;
  status: SimulationStatus;
}

export interface SimulationStepCompletedPayload {
  step_index: number;
  burned_cells: number;
  burning_cells: number;
  active_front_cells: number;
  burned_area_km2: number;
  boundary_crossed: boolean;
  step_compute_ms: number;
}

export interface FireStateUpdatedPayload {
  update_mode: "full" | "delta";
  snapshot?: FireStateSnapshot | null;
  delta?: SimulationDeltaUpdate | null;
}

export interface WeatherUpdatedPayload {
  wind_speed_mean_ms: number;
  wind_dir_from_deg: number;
  temperature_mean_c: number;
  dead_fm_1h_mean_pct: number;
  source: "issue_persistence" | "hourly_series" | "hourly_replay_oracle";
}

export interface AgentEventPayload {
  agent: AgentState;
  previous_row?: number | null;
  previous_col?: number | null;
  task?: ContainTask | null;
}

export interface InterventionAppliedPayload {
  agent_id: string | null;
  action_type: InterventionActionType;
  rows: number[];
  cols: number[];
  cells_modified: number;
  strength: number;
}

export interface ResourceDepletedPayload {
  agent_id: string;
  resource_type: "water" | "retardant" | "control_line_budget";
  remaining: number;
  capacity: number;
  severity: "warning" | "depleted";
}

export interface SimulationCompletedPayload {
  final_step: number;
  final_burned_cells: number;
  final_burned_area_km2: number;
  boundary_crossed: boolean;
  containment_progress_pct: number | null;
  status: SimulationStatus;
}

export interface SimulationFailedPayload {
  error: ApiErrorDetail;
  failed_at_step: number;
  status: SimulationStatus;
}

export type FirelineWsEvent =
  | WsEnvelope<WsEventType.SIMULATION_INITIALIZED, SimulationInitializedPayload>
  | WsEnvelope<WsEventType.SIMULATION_STARTED, { status: SimulationStatus; playback_speed: number }>
  | WsEnvelope<WsEventType.SIMULATION_STEP_COMPLETED, SimulationStepCompletedPayload>
  | WsEnvelope<WsEventType.FIRE_STATE_UPDATED, FireStateUpdatedPayload>
  | WsEnvelope<WsEventType.WEATHER_UPDATED, WeatherUpdatedPayload>
  | WsEnvelope<WsEventType.AGENT_DEPLOYED, AgentEventPayload>
  | WsEnvelope<WsEventType.AGENT_MOVED, AgentEventPayload>
  | WsEnvelope<WsEventType.AGENT_TASK_ASSIGNED, AgentEventPayload>
  | WsEnvelope<WsEventType.INTERVENTION_APPLIED, InterventionAppliedPayload>
  | WsEnvelope<WsEventType.RESOURCE_DEPLETED, ResourceDepletedPayload>
  | WsEnvelope<WsEventType.SIMULATION_PAUSED, { status: SimulationStatus; current_step: number }>
  | WsEnvelope<WsEventType.SIMULATION_RESUMED, { status: SimulationStatus; playback_speed: number }>
  | WsEnvelope<WsEventType.SIMULATION_COMPLETED, SimulationCompletedPayload>
  | WsEnvelope<WsEventType.SIMULATION_FAILED, SimulationFailedPayload>
  | WsEnvelope<WsEventType.ERROR, { error: ApiErrorDetail }>
  | WsEnvelope<WsEventType.HEARTBEAT, { server_time_utc: string }>;

/** Client-to-server WebSocket control messages. */
export type WsClientCommand =
  | { command: "ping" }
  | { command: "resume_from_seq"; last_seq: number }
  | { command: "set_playback_speed"; playback_speed: number }
  | { command: "pause" }
  | { command: "resume" }
  | { command: "request_snapshot" };
