# FIRELINE API Reference (`v1.0.0`)

Base path: `/api/v1/` | WebSocket guide: [`../contracts/websocket.md`](../contracts/websocket.md)

## Endpoints

| Method | Path | Module | Notes |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | System | Health, `contract_version`, `models_loaded` |
| `GET` | `/api/v1/capabilities` | System | Grid constants, horizons, intervention flags, model status |
| `GET` | `/api/v1/jobs/{job_id}` | System | Async job status (`queued/running/succeeded/failed/cancelled`) |
| `GET` | `/api/v1/scenarios` | Environment | List scenarios (`?category=&tag=&include_synthetic=`) |
| `GET` | `/api/v1/scenarios/{scenario_id}` | Environment | Scenario metadata summary |
| `GET` | `/api/v1/scenarios/{scenario_id}/environment` | Environment | Full `64×64` terrain, fuel, masks, roads, water, weather |
| `POST` | `/api/v1/prevent/analyze` | PREVENT | Within-grid susceptibility (`ignition_probability: null`) |
| `GET` | `/api/v1/prevent/scenarios/{scenario_id}` | PREVENT | Susceptibility JSON (`?include_factors=true`) |
| `POST` | `/api/v1/prevent/ignition-probability` | PREVENT | Always `501` (Alberta HTTP 403 blocker) |
| `POST` | `/api/v1/prevent/proxy/fire-day` | PREVENT | Diagnostic UCI #547 score (`is_ignition_probability: false`) |
| `POST` | `/api/v1/react/forecast` | REACT | Issue-time forecast (`12, 24, 36, 48 h`) |
| `GET` | `/api/v1/react/forecasts/{scenario_id}` | REACT | Cached/mock or real forecast (`?source=mock\|model_generated`) |
| `POST` | `/api/v1/simulations` | Simulation | Create session (`201`) |
| `GET` | `/api/v1/simulations` | Simulation | List sessions |
| `GET` | `/api/v1/simulations/{session_id}` | Simulation | Session metadata + latest snapshot |
| `POST` | `/api/v1/simulations/{session_id}/start` | Simulation | Start playback |
| `POST` | `/api/v1/simulations/{session_id}/pause` | Simulation | Pause |
| `POST` | `/api/v1/simulations/{session_id}/resume` | Simulation | Resume |
| `POST` | `/api/v1/simulations/{session_id}/reset` | Simulation | Reset to step `0` |
| `POST` | `/api/v1/simulations/{session_id}/stop` | Simulation | Stop |
| `GET` | `/api/v1/simulations/{session_id}/state` | Simulation | Latest `64×64` fire state snapshot |
| `GET` | `/api/v1/simulations/{session_id}/history` | Simulation | Playback timeline (`?include_deltas=true&from_step=&to_step=`) |
| `POST` | `/api/v1/simulations/{session_id}/interventions` | Simulation | `control_line`, `retardant`, `water` (`burnout` → `501`) |
| `GET` | `/api/v1/simulations/{session_id}/resources` | CONTAIN* | Resource budgets |
| `PUT` | `/api/v1/simulations/{session_id}/resources` | CONTAIN* | Update resource budgets |
| `GET` | `/api/v1/simulations/{session_id}/agents` | CONTAIN* | Agent positions, states, tasks, routes |
| `POST` | `/api/v1/contain/optimize` | CONTAIN* | Provisional containment plan |
| `GET` | `/api/v1/contain/plans/{scenario_id}` | CONTAIN* | Provisional CONTAIN fixture |
| `GET` | `/api/v1/simulations/compare` | CONTAIN* | Baseline vs intervention metrics |
| `WS` | `/api/v1/ws/simulations/{session_id}` | Real-Time | Event stream (see `websocket.md`) |

*\*All CONTAIN endpoints are provisional synthetic placeholders in `v1.0.0`.*

## Status Codes

`200` OK · `201` Created · `202` Accepted · `403` Locked 2024 holdout · `404` Not Found · `409` Invalid state transition · `422` Validation error · `501` Not Implemented (`burnout`, `ignition_probability`, live CONTAIN)

## Error Envelope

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
