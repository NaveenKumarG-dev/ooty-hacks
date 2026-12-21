# FIRELINE WebSocket Protocol (`v1.0.0`)

- **Endpoint:** `ws://<host>:<port>/api/v1/ws/simulations/{session_id}`
- **Query params:** `playback_speed` (`0.25–60.0`, default `1.0`), `last_seq` (`>= 0`), `update_mode` (`"delta"` | `"full"`, default `"delta"`)
- **Example event stream:** [`../mocks/websocket/simulation_timeline_events.json`](../mocks/websocket/simulation_timeline_events.json)
- **Delta example:** [`../mocks/websocket/delta_update_example.json`](../mocks/websocket/delta_update_example.json)
- **Failure example:** [`../mocks/websocket/simulation_failed_event.json`](../mocks/websocket/simulation_failed_event.json)

## Envelope

```json
{
  "event_id": "evt-0007",
  "event_type": "fire.state_updated",
  "session_id": "sim-firefighting_intervention-001",
  "seq": 7,
  "wall_clock_utc": "2026-12-21T09:30:07Z",
  "simulation_time_min": 20.0,
  "simulation_timestamp_utc": "2023-07-15T18:20:00Z",
  "playback_speed": 2.0,
  "data_origin": "synthetic_mock",
  "is_provisional": false,
  "payload": {}
}
```

Keep `wall_clock_utc`, `simulation_time_min` (`step_index × 10`), and `playback_speed` separate.

## Event Types

| `event_type` | Provisional? | Payload |
| :--- | :---: | :--- |
| `simulation.initialized` | No | `scenario_id`, `model_id`, `max_steps`, `time_step_minutes`, `spatial`, initial burn counts |
| `simulation.started` | No | `status`, `playback_speed` |
| `simulation.step_completed` | No | `step_index`, `burned_cells`, `burning_cells`, `active_front_cells`, `burned_area_km2`, `boundary_crossed`, `step_compute_ms` |
| `fire.state_updated` | No | `update_mode` (`"delta"` or `"full"`), `delta` or `snapshot` |
| `weather.updated` | No | `wind_speed_mean_ms`, `wind_dir_from_deg`, `temperature_mean_c`, `dead_fm_1h_mean_pct`, `source` |
| `agent.deployed` | Yes | `agent` |
| `agent.moved` | Yes | `agent`, `previous_row`, `previous_col` |
| `agent.task_assigned` | Yes | `agent`, `task` |
| `intervention.applied` | No | `agent_id`, `action_type`, `rows`, `cols`, `cells_modified`, `strength` |
| `resource.depleted` | Yes | `agent_id`, `resource_type`, `remaining`, `capacity`, `severity` |
| `simulation.paused` | No | `status`, `current_step` |
| `simulation.resumed` | No | `status`, `playback_speed` |
| `simulation.completed` | No | `final_step`, `final_burned_cells`, `final_burned_area_km2`, `boundary_crossed`, `containment_progress_pct`, `status` |
| `simulation.failed` | No | `error`, `failed_at_step`, `status` |
| `error` | No | `error` |
| `heartbeat` | No | `server_time_utc` |

## Delta Format & Reconnection

- Static terrain/fuel grids are fetched once from `/api/v1/scenarios/{scenario_id}/environment` and never resent over WebSocket.
- `changed_cells` entries are `[row, col, new_state_code, arrival_time_min_or_null]`.
- Track `last_seq` per session; ignore frames with `seq <= last_seq` and reconnect with `?last_seq={last_seq}` on disconnect.
- Client commands: `ping`, `resume_from_seq`, `set_playback_speed`, `pause`, `resume`, `request_snapshot`.

## Valid Transitions

`created → initialized → running ↔ paused → completed` (any active state can go to `stopped` or `failed`; `reset` returns to `initialized`).
