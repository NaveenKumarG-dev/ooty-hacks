# FIRELINE — Phase 10.3: REACT-to-CONTAIN Handover Contract

**Contract Version:** `react_contain_handover_v1`  
**Date:** 2026-12-23  
**Phase Scope:** Prepares the validated reference-based handover interface for Phase 10.4 without starting full interactive CONTAIN optimizer integration.

## 1. API Endpoints

- `POST /api/v1/react/historical/forecasts/{forecast_id}/contain-handover` (`{"frame_index": 0..4}`) — creates & validates a server-side handover record and returns the compact public contract.
- `GET /api/v1/react/historical/forecasts/{forecast_id}/contain-handover?frame_index=0` — convenience GET equivalent.
- `GET /api/v1/react/historical/handovers/{handover_id}` — retrieves validated public metadata for a previously issued handover ID (`ho-[0-9a-f]{16}`, owner-scoped).

## 2. Public Handover Payload Fields

| Field | Type / Value | Description |
|---|---|---|
| `contract_version` | `"react_contain_handover_v1"` | Schema identifier |
| `handover_id` | `"ho-<16 hex>"` | Server-side reference key (no raw paths, regex-validated) |
| `forecast_id`, `incident_id`, `display_name` | `str` | Source forecast & incident identity |
| `dataset_source` | `"PyroStack"` | Source dataset provenance |
| `forecast_origin_utc`, `selected_checkpoint_index` | `str`, `int` | Causal origin checkpoint |
| `selected_frame_index`, `selected_horizon_hours`, `selected_frame_timestamp_utc` | `int`, `int`, `str` | Selected initial (`0`) or predicted frame (`1..4`) |
| `state_semantics` | `"observed_initial_state"` or `"simulated_predicted_state"` | Prevents mistaking predicted frames for measured observations |
| `state_affected_area_km2`, `state_affected_cells_100m` | `float`, `int` | Native 100 m model-grid area & cell count |
| `active_burning_available`, `active_burning_state` | `false`, `null` | Honestly marks active-burning state unavailable |
| `grid_dimensions`, `crs`, `transform`, `bounds_5070`, `bounds_wgs84`, `cell_resolution_m`, `grid_north_offset_deg` | geometry | Exact `64×64 @ 100 m` `EPSG:5070` spatial metadata |
| `valid_cell_count`, `terrain_fuel_available` | `int`, `true` | Valid terrain/fuel mask backed server-side |
| `causal_weather_available`, `weather_forcing_mode`, `weather_causality` | `bool`, `str`, `str` | Distinguishes `"causal_operational_style"` from `"retrospective_non_causal"` |
| `model_id`, `model_version`, `release_profile`, `release_archive_sha256` | `str` | Frozen engine provenance |
| `valid_forecast_frames` | `list[dict]` | Summary of discrete frames (`0`, `+12h`..`+48h`) |
| `future_ground_truth_included` | `false` | Hard invariant — zero future FEDS labels |
| `retrospective_outcome_derived` | `false` | Hard invariant — zero evaluation metrics/outcomes |
| `phase_10_4_ready` | `true` | Ready for Phase 10.4 interactive optimizer |
| `warnings` | `list[str]` | Includes explicit notices if `frame_index > 0` or retrospective weather |

## 3. Server-Side Reference Arrays (Phase 10.4 Integration Points)

Stored privately inside `HistoricalReactService._handovers[handover_id]` (bounded LRU `max_handovers=32`, owner-scoped, never serialized to client):
- `_state_mask_100m` (`(64, 64) bool`) — initial observed or selected simulated predicted mask
- `_environment_dict` (`Environment`-contract dict compatible with `Scene()` / `Pipeline.simulation()`)
- `_valid_mask_100m`, `_elevation_m`, `_slope_deg`, `_fuel_code_40`, `_weather_issue`

Phase 10.4 can construct a `Scene(rec["_environment_dict"])` (replacing `initial_fire_mask` with `_state_mask_100m` when `frame_index > 0`), feed it directly into `Pipeline.simulation()` / `Episode` / `WildfireSimEnv`, and attach user-configured heterogeneous fleets and interactive interventions without re-transmitting raw 64×64 rasters over HTTP.
