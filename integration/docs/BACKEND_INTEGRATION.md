# FIRELINE Backend Integration Guide (FastAPI)

Use this guide when implementing the production FastAPI service under `backend/` (without breaking frontend contracts).

## 1. Reuse Shared Pydantic v2 Schemas

Import or copy `integration/schemas/python/models.py` and `geo.py` into `backend/app/contracts/`. They carry zero ML/PyTorch/rasterio dependencies and validate every request, response, grid shape (`64 × 64`), coordinate bound, and error envelope automatically.

## 2. Connecting Existing AI Interfaces

See [`../examples/backend/ai_adapter.py`](../examples/backend/ai_adapter.py) for clean wrappers around:
- `Predictor("artifacts/models/phase3_v1").predict_canonical(sample, issue_time, hours)`
- `environmental_vulnerability(...)` (always sets `ignition_probability=None`)
- `WildfireSimEnv` (10-minute physics steps, `serialize()`/`deserialize()`, `apply_intervention()`)

> **Compact NPZ caveat:** Standard samples (`artifacts/processed/historical/*.npz`) load via `load_canonical_sample_npz`. Compact archives (`artifacts/processed/compact_conus/historical/*.npz`) require `fireline.react.benchmark._load_incident_for_sim` because they split weather into `hr_weather_data` / `lr_weather_data`.

## 3. NumPy Serialization & Geospatial Conversion

Use [`../examples/backend/serializer.py`](../examples/backend/serializer.py):
- Always convert `NaN` / `Inf` to JSON `null` (`allow_nan=False`).
- Transform `EPSG:5070` perimeters/points/routes into WGS84 `EPSG:4326` `[lon, lat]` GeoJSON via `pyproj.Transformer(..., always_xy=True)`.
- Never emit raw `EPSG:5070` coordinates inside GeoJSON features.

## 4. CPU-Intensive Jobs & Session Management

- **Model loading:** Load `Predictor("artifacts/models/phase3_v1")` once at FastAPI `lifespan` startup (`torch.set_num_threads(2)`), ~`229 ms` median CPU per 48 h forecast.
- **Background execution:** Offload physics rollouts and `Predictor.predict()` calls via `asyncio.to_thread()` or a bounded worker pool so the event loop stays responsive for WebSockets.
- **Session store:** Manage lifecycle state machine (`created → initialized → running ↔ paused → completed | stopped | failed`) per [`../examples/backend/session_manager.py`](../examples/backend/session_manager.py). Keep an event ring buffer keyed by monotonic `seq` so reconnecting WebSocket clients can replay missed frames via `?last_seq=`.
- **Error mapping:** Map `NotImplementedError` (`burnout`) → `501`, `SchemaValidationError` / `ValueError` → `422`, unknown IDs → `404`, invalid transitions → `409`, and any `2024` holdout request → `403`.

## 5. Replacing Mock Fixtures With Real AI Outputs

1. Keep exact `/api/v1/` routes, field names, enums, and status codes identical to `contracts/openapi.yaml`.
2. Switch `data_origin` from `"synthetic_mock"` → `"model_generated"` (REACT/PREVENT) or `"simulation_generated"` (physics runs).
3. Remove `X-Fireline-Mock: true` (or set `is_mock: false` in `/health` and `/capabilities`).
4. Keep `is_provisional: true` and `"provisional_synthetic"` on CONTAIN routes until Phase 4 algorithms ship.
