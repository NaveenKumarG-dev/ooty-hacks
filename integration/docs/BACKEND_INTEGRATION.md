# FIRELINE Backend Integration Guide (`v1.0.0`)

## 1. Endpoints & Response Shapes

Implement the `/api/v1/` routes listed in [`API_REFERENCE.md`](API_REFERENCE.md) matching the exact field names, nullability, and status codes in `mocks/requests/`, `mocks/responses/`, and `mocks/scenarios/`.

## 2. Connect Existing AI Modules

- **REACT:** `fireline.predictive.forecast.Predictor("artifacts/models/phase3_v1").predict(...)` (~`229 ms` median CPU). Load once at startup.
- **Standard NPZ loading:** `fireline.data.preprocess.load_canonical_sample_npz` + `from_canonical`.
- **Compact NPZ loading:** Use `fireline.react.benchmark._load_incident_for_sim` (`predict_phase3.py` rejects compact archives).
- **PREVENT:** `fireline.predictive.prevent.environmental_vulnerability(...)` (always return `ignition_probability: null`).
- **PREVENT proxy:** `FireDayProxy.score(..., calibrated=False)` (diagnostic only; XGBoost Platt slope is `-0.3315`).
- **Simulation:** `fireline.react.environment.WildfireSimEnv` (`reset`, `step`, `apply_intervention`, `serialize`, `deserialize`).

## 3. Serialization & Errors

- Convert `NaN` / `Inf` to JSON `null` (never emit non-RFC-8259 numbers).
- Convert `EPSG:5070` geometries to WGS84 `EPSG:4326` `[lon, lat]` for all GeoJSON outputs.
- Error mapping: `burnout` → `501`, invalid shape/coords/horizon → `422`, unknown ID → `404`, bad lifecycle transition → `409`, locked `2024` holdout → `403`.
- Stream simulation updates as sparse deltas over WebSocket (see [`../contracts/websocket.md`](../contracts/websocket.md)) and run CPU-heavy rollouts off the main async event loop.

## 4. Going Live

Swap `data_origin` from `"synthetic_mock"` to `"model_generated"` or `"simulation_generated"`. Keep `"provisional_synthetic"` on CONTAIN endpoints until Phase 4 ships.
