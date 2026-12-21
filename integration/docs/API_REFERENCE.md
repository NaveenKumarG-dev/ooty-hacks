# FIRELINE API Reference (`v1.0.0`)

Machine-readable specification: [`../contracts/openapi.yaml`](../contracts/openapi.yaml)  
WebSocket protocol: [`../contracts/websocket.md`](../contracts/websocket.md)  
Base URL prefix: `/api/v1/`

## Endpoint Inventory

| Method | Path | Module | Status | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | System | Implemented (Mock) | Service health, `is_mock`, contract version, warnings |
| `GET` | `/api/v1/capabilities` | System | Implemented (Mock) | Grid constants, supported horizons, intervention flags, model availability |
| `GET` | `/api/v1/jobs/{job_id}` | System | Proposed | Async job status for CPU-intensive simulations/optimization |
| `GET` | `/api/v1/scenarios` | Environment | Implemented (Mock) | List scenarios (filter by `category`, `tag`, `include_synthetic`) |
| `GET` | `/api/v1/scenarios/{scenario_id}` | Environment | Implemented (Mock) | Compact scenario metadata summary |
| `GET` | `/api/v1/scenarios/{scenario_id}/environment` | Environment | Implemented (Mock) | Complete 64×64 terrain, fuel, masks, roads, water, weather sequence |
| `POST` | `/api/v1/prevent/analyze` | PREVENT | Implemented (Mock) | Within-grid relative susceptibility (`ignition_probability: null`) |
| `GET` | `/api/v1/prevent/scenarios/{scenario_id}` | PREVENT | Implemented (Mock) | Cached/dev PREVENT susceptibility (supports `ar35846_2019`, `co38720_2023`) |
| `POST` | `/api/v1/prevent/ignition-probability` | PREVENT | Unavailable (`501`) | Blocked by Alberta HTTP 403 / missing negative weather days |
| `POST` | `/api/v1/prevent/proxy/fire-day` | PREVENT | Diagnostic | UCI #547 lagged next-day fire-day score (`is_ignition_probability: false`) |
| `POST` | `/api/v1/react/forecast` | REACT | Implemented (Mock) | Run offline issue-time forecast (`12, 24, 36, 48 h`) |
| `GET` | `/api/v1/react/forecasts/{scenario_id}` | REACT | Implemented (Mock) | Retrieve mock or real `source=model_generated` forecast |
| `POST` | `/api/v1/simulations` | Simulation | Implemented (Mock) | Create physics simulation session (`201 Created`) |
| `GET` | `/api/v1/simulations` | Simulation | Implemented (Mock) | List simulation sessions |
| `GET` | `/api/v1/simulations/{session_id}` | Simulation | Implemented (Mock) | Get session metadata and latest `FireStateSnapshot` |
| `POST` | `/api/v1/simulations/{session_id}/start` | Simulation | Implemented (Mock) | Start playback (`created/initialized/paused → running`) |
| `POST` | `/api/v1/simulations/{session_id}/pause` | Simulation | Implemented (Mock) | Pause simulation (`running → paused`) |
| `POST` | `/api/v1/simulations/{session_id}/resume` | Simulation | Implemented (Mock) | Resume simulation (`paused → running`) |
| `POST` | `/api/v1/simulations/{session_id}/reset` | Simulation | Implemented (Mock) | Reset to step `0` (`→ initialized`) |
| `POST` | `/api/v1/simulations/{session_id}/stop` | Simulation | Implemented (Mock) | Stop simulation (`→ stopped`) |
| `GET` | `/api/v1/simulations/{session_id}/state` | Simulation | Implemented (Mock) | Full 64×64 `FireStateSnapshot` |
| `GET` | `/api/v1/simulations/{session_id}/history` | Simulation | Implemented (Mock) | Timeline playback points + optional sparse cell deltas |
| `POST` | `/api/v1/simulations/{session_id}/interventions` | Simulation | Implemented (Mock) | Apply `control_line`, `retardant`, `water`; **`501`** on `burnout` |
| `GET` | `/api/v1/simulations/{session_id}/resources` | CONTAIN | Provisional | Get resource budget configuration |
| `PUT` | `/api/v1/simulations/{session_id}/resources` | CONTAIN | Provisional | Update resource budget configuration |
| `GET` | `/api/v1/simulations/{session_id}/agents` | CONTAIN | Provisional | Track synthetic firefighting agents & routes |
| `POST` | `/api/v1/contain/optimize` | CONTAIN | Provisional | Provisional Phase 4 optimization fixture (`is_provisional: true`) |
| `GET` | `/api/v1/contain/plans/{scenario_id}` | CONTAIN | Provisional | Retrieve provisional CONTAIN plan fixture |
| `GET` | `/api/v1/simulations/compare` | CONTAIN | Provisional | Baseline vs intervention comparison metrics |
| `WS` | `/api/v1/ws/simulations/{session_id}` | Real-Time | Implemented (Mock) | Streaming simulation events with `seq` & delta support |

## Standard HTTP Status Codes

| Code | Meaning | Typical Trigger |
| :---: | :--- | :--- |
| `200` | OK | Successful read/action |
| `201` | Created | `POST /api/v1/simulations` |
| `202` | Accepted | Async forecast/optimization job queued |
| `403` | Forbidden | Attempting to access locked 2024 holdout |
| `404` | Not Found | Unknown `scenario_id`, `session_id`, or `job_id` |
| `409` | Conflict | Invalid simulation state transition (e.g., resuming a `completed` session) |
| `422` | Unprocessable Entity | Invalid grid shape, out-of-bounds `(r, c)`, unsupported horizon (e.g., `60h`) |
| `501` | Not Implemented | `burnout` action, calibrated `ignition_probability`, live Phase 4 CONTAIN |

## Standard Error Response Envelope

```json
{
  "error": {
    "code": "UNSUPPORTED_FORECAST_HORIZON",
    "message": "Requested horizon 60 h is not supported. Allowed values: [12, 24, 36, 48].",
    "field": "max_horizon_hours",
    "details": { "received": 60, "allowed": [12, 24, 36, 48] }
  },
  "request_id": "req-err-001",
  "timestamp_utc": "2026-12-21T09:30:00Z",
  "contract_version": "1.0.0"
}
```
