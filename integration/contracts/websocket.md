# FIRELINE WebSocket Real-Time Simulation Protocol (`v1.0.0`)

Because OpenAPI 3.1 does not fully capture stateful WebSocket message streams, this document defines the authoritative real-time protocol for FIRELINE simulations.

- **Endpoint:** `ws://<host>:<port>/api/v1/ws/simulations/{session_id}`
- **Optional query parameters:**
  - `playback_speed` (`float`, `0.25` to `60.0`, default `1.0`) — wall-clock acceleration factor.
  - `last_seq` (`int`, `>= 0`) — replay buffered events after this sequence number on reconnect.
  - `update_mode` (`"delta"` | `"full"`, default `"delta"`) — sparse cell diffs vs full 64×64 snapshots.
  - `scenario_id` (`str`, mock server convenience) — binds directly to a fixture timeline if session wasn't pre-created.
- **Machine-readable envelope schema:** [`websocket_events.schema.json`](./websocket_events.schema.json)
- **TypeScript discriminated union:** [`../schemas/typescript/websocket.ts`](../schemas/typescript/websocket.ts)
- **Example event stream:** [`../mocks/websocket/simulation_timeline_events.json`](../mocks/websocket/simulation_timeline_events.json)

---

## 1. Envelope Format

Every server-to-client frame is a UTF-8 JSON object matching `WsEnvelope`:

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
  "payload": { }
}
```

### Clock Separation (Mandatory)

| Field | Meaning | Example |
| :--- | :--- | :--- |
| `wall_clock_utc` | Server real-world emit timestamp | `2026-12-21T09:30:07Z` |
| `simulation_time_min` | Simulated elapsed time (`step_index × 10 min`) | `20.0` |
| `simulation_timestamp_utc` | Simulated scenario calendar time | `2023-07-15T18:20:00Z` |
| `playback_speed` | Multiplier controlling emit cadence (`1.0` = nominal 1 s/step in mock) | `2.0` |

Never derive simulation time from wall-clock elapsed time on the frontend.

---

## 2. Event Type Inventory

| `event_type` | Category | Provisional? | Payload Summary |
| :--- | :--- | :---: | :--- |
| `simulation.initialized` | Lifecycle | No | `scenario_id`, `model_id`, `max_steps`, `time_step_minutes`, `spatial`, initial burned metrics |
| `simulation.started` | Lifecycle | No | `status: "running"`, `playback_speed` |
| `simulation.step_completed` | Simulation | No | `step_index`, `burned_cells`, `burning_cells`, `active_front_cells`, `burned_area_km2`, `boundary_crossed`, `step_compute_ms` |
| `fire.state_updated` | Fire | No | `update_mode: "delta" \| "full"`, either sparse `delta` or full `snapshot` |
| `weather.updated` | Environment | No | Mean `wind_speed_mean_ms`, `wind_dir_from_deg`, `temperature_mean_c`, `dead_fm_1h_mean_pct`, `source` |
| `agent.deployed` | CONTAIN | **Yes** | `agent` (`AgentState`) |
| `agent.moved` | CONTAIN | **Yes** | `agent` (`AgentState`), `previous_row`, `previous_col` |
| `agent.task_assigned` | CONTAIN | **Yes** | `agent` (`AgentState`), `task` (`ContainTask`) |
| `intervention.applied` | Simulation | No | `agent_id`, `action_type`, `rows`, `cols`, `cells_modified`, `strength` |
| `resource.depleted` | CONTAIN | **Yes** | `agent_id`, `resource_type`, `remaining`, `capacity`, `severity` |
| `simulation.paused` | Lifecycle | No | `status: "paused"`, `current_step` |
| `simulation.resumed` | Lifecycle | No | `status: "running"`, `playback_speed` |
| `simulation.completed` | Lifecycle | No | `final_step`, `final_burned_cells`, `final_burned_area_km2`, `boundary_crossed`, `containment_progress_pct`, `status` |
| `simulation.failed` | Lifecycle | No | `error` (`ApiErrorDetail`), `failed_at_step`, `status: "failed"` |
| `error` | Protocol | No | `error` (`ApiErrorDetail`) |
| `heartbeat` | Keepalive | No | `server_time_utc` (recommended every 15–30 s when idle) |

---

## 3. Bandwidth Strategy: Static Grids & Sparse Delta Updates

1. **Static terrain & fuel grids are NEVER re-sent over WebSocket.** Clients fetch `/api/v1/scenarios/{scenario_id}/environment` once on load and cache elevation, slope, aspect, fuel, roads, and `valid_domain_mask`.
2. **Default `fire.state_updated` sends sparse deltas (`update_mode: "delta"`):**
   ```json
   {
     "step_index": 3,
     "simulation_time_min": 30.0,
     "simulation_timestamp_utc": "2023-07-15T18:30:00Z",
     "changed_cells": [[31, 35, 1, 24.75], [32, 35, 1, 28.10]],
     "active_front_cells_rc": [[29, 32], [30, 34], [31, 35]],
     "burned_cells": 44,
     "burning_cells": 44,
     "burned_area_km2": 0.44,
     "boundary_crossed": false
   }
   ```
   Each entry in `changed_cells` is `[row, col, new_state_code, arrival_time_min_or_null]`.
3. **Full snapshot recovery:** Clients may pass `?update_mode=full`, send `{"command": "request_snapshot"}`, or call `GET /api/v1/simulations/{session_id}/state`.

---

## 4. Ordering, Sequence Numbers & Reconnection

- Every session maintains a strictly increasing integer `seq` (`1, 2, 3, ...`).
- Clients should track `lastSeq` for every processed frame and **ignore duplicates (`ev.seq <= lastSeq`)**.
- If a gap is detected (`ev.seq > lastSeq + 1`), reconnect with `?last_seq={lastSeq}` or issue `{"command": "resume_from_seq", "last_seq": lastSeq}`.
- If the server's ring buffer no longer holds events from `last_seq + 1`, the server emits a `fire.state_updated` with `update_mode: "full"` to resynchronize client state.
- Recommended exponential backoff on disconnect: `0.5 s → 1 s → 2 s → 4 s → 8 s` (capped at `15 s`), stopping when `simulation.completed` or `simulation.failed` has been received.

---

## 5. Client-to-Server Commands

Optional JSON commands accepted over an open WebSocket:

- `{"command": "ping"}` → server replies with `heartbeat`.
- `{"command": "resume_from_seq", "last_seq": 12}` → replay missed events.
- `{"command": "set_playback_speed", "playback_speed": 4.0}` → adjust playback cadence.
- `{"command": "pause"}` / `{"command": "resume"}` → toggle playback.
- `{"command": "request_snapshot"}` → request latest `fire.state_updated` (`update_mode: "full"`).

---

## 6. Valid Lifecycle State Transitions

```text
created -> initialized -> running -> paused -> running -> completed
                            |         |
                            v         v
                         stopped   stopped
                            |
                         (any) -> failed
(paused | completed | stopped | failed) -> initialized (via /reset)
```
