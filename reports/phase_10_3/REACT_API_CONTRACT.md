# FIRELINE — Phase 10.3: Historical REACT API Contract

**Date:** 2026-12-23  
**Base Prefix:** `/api/v1/react/historical` (REST) · `/api/v1/ws/react/historical` (WebSocket)  
**Auth:** Reuses `backend/app.py` convention — loopback allowed without token on localhost; `Authorization: Bearer <FIRELINE_API_TOKEN>` (or `fireline_token` cookie) required when `FIRELINE_API_TOKEN` is configured or remote.  
**Backward Compatibility:** Legacy `/api/v1/react/forecast` and `/api/v1/react/forecasts/{scenario_id}` are preserved unchanged.

## 1. Endpoints

| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/react/historical/capabilities` | Release profile, supported models/horizons/weather modes, spatial/output semantics, catalogue summary | `200`, `401`, `503` |
| `GET` | `/api/v1/react/historical/incidents` | Searchable, paginated incident catalogue (`q`, `year`, `fire_type`, `macro_region`, `exposure`, `eligible_only`, `has_eval_only`, `showcase_only`, `page`, `page_size`) | `200`, `403` (year=2024), `422` |
| `GET` | `/api/v1/react/historical/incidents/{incident_id}` | Full verified metadata, exposure, warnings, native grid & resolution | `200`, `403`, `404`, `422` |
| `GET` | `/api/v1/react/historical/incidents/{incident_id}/checkpoints` | Valid forecast origins from `fire_times.csv` only (no future fire rasters read) | `200`, `403`, `404`, `422` |
| `GET` | `/api/v1/react/historical/incidents/{incident_id}/environment?checkpoint_index=0` | Causal origin terrain/fuel/weather summaries, `EPSG:3857` PNG overlays, GeoJSON extents & wind vectors, causal band audit | `200`, `403`, `404`, `422` |
| `POST` | `/api/v1/react/historical/forecasts` | Start forecast job (`202` async default; `200` on cache hit or `sync=true`) | `200`, `202`, `403`, `404`, `422` |
| `GET` | `/api/v1/react/historical/forecasts/{forecast_id}` | Job execution state, real stage history, latency, summary | `200`, `404`, `422` |
| `POST` | `/api/v1/react/historical/forecasts/{forecast_id}/cancel` | Cooperative cancellation (honestly reports if kernel cannot be interrupted mid-run) | `200`, `404`, `422` |
| `GET` | `/api/v1/react/historical/forecasts/{forecast_id}/frames` | Discrete forecast frames (`0`, `+12h`..`+48h`) with `EPSG:3857` PNG overlays, GeoJSON perimeters, native/model area stats | `200`, `404`, `409`, `422` |
| `GET` | `/api/v1/react/historical/forecasts/{forecast_id}/evaluation` | Isolated post-forecast evaluation vs native `300 m` FEDS observations + `TP`/`FP`/`FN` overlay PNGs | `200`, `404`, `409`, `422` |
| `POST`/`GET` | `/api/v1/react/historical/forecasts/{forecast_id}/contain-handover` | Validate & persist Phase 10.4 reference handover (`frame_index` `0..4`, zero future labels) | `200`, `404`, `409`, `422` |
| `GET` | `/api/v1/react/historical/handovers/{handover_id}` | Retrieve validated handover reference by ID | `200`, `404`, `422` |
| `WS` | `/api/v1/ws/react/historical/forecasts/{forecast_id}` | Real-time stage transition push (`ping` → `heartbeat`) | Close `4401`/`4404` on auth/miss |

## 2. Forecast Request Schema (`HistoricalForecastRequest`)

```json
{
  "incident_id": "AZ3150111115820230701",
  "checkpoint_index": 0,
  "model_id": "logistic+guided_net",
  "max_horizon_hours": 48,
  "weather_forcing_mode": "issue_persistence",
  "use_cache": true,
  "sync": false
}
```

- `model_id`: `"logistic+guided_net"` (default production hybrid), `"phase5_v2"`, `"adaptive"`, `"native_rank"` (experimental), `"history"` (requires `prev_12h_available`, max `+36h`), `"anisotropic_ca"`, `"isotropic_ca"`, `"rothermel_travel_time"`.
- `max_horizon_hours`: `12 | 24 | 36 | 48` (`history` rejects `48` with `422`).
- `weather_forcing_mode`: `"issue_persistence"` (causal default) or `"retrospective_historical_weather"` (non-causal; rejected with `422` for `native_rank` and `history`).
- `extra="forbid"` rejects unknown fields; raw filesystem paths are never accepted or returned.

## 3. Lifecycle Stages

`queued` → `validating_inputs` → `preparing_environment` → `running_inference` → `processing_geospatial` → `completed` | `failed` | `cancelled`.

No fabricated percentage completion values are emitted.
