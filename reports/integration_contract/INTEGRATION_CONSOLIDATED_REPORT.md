# FIRELINE — Shared API Contract, Mock Data & Developer Integration Kit Consolidated Report

**Contract Version:** `1.0.0` (`/api/v1/`)  
**Date:** 2026-12-21  
**Base AI Checkpoint:** `2a61387` (`Phase 3 Complete`, 2024 Holdout Locked)  
**Distributable Archive:** [`releases/fireline_integration_kit_v1.0.0.zip`](file:///d:/ooty-hacks/releases/fireline_integration_kit_v1.0.0.zip) (`1.63 MB`, `115` files, SHA-256 `cc3c4313d95c7ff909cf6e9a739b8f66d5c911cdf1baaedd4a76ac59bd0f4fe4`)  
**Integration Readiness Verdict:** **GO — Frontend and Backend Teams Can Develop Independently Immediately**

---

## 1. Integration Architecture

The integration kit decouples **three independent teams** around a single versioned contract (`v1.0.0`):

```text
Frontend (Vite + React + TS)             Backend (FastAPI)                    AI Pipeline (Python/PyTorch)
  ├─ imports schemas/typescript/           ├─ imports schemas/python/          ├─ fireline/predictive/ (phase3_v1)
  ├─ static JSON OR mock_server            ├─ wraps Predictor & WildfireSimEnv ├─ fireline/react/ (Phase 2.1)
  └─ WebSocket delta consumer              └─ streams WsEnvelope events        └─ pending Phase 4 CONTAIN
```

- **Untouched repository areas:** `backend/`, `frontend/`, `fireline/`, `artifacts/models/`, `reports/phase_3/`, and locked `2024` holdout files were **never modified or accessed**.
- **Self-contained kit location:** [`integration/`](file:///d:/ooty-hacks/integration/) (mirrored in `releases/fireline_integration_kit_v1.0.0.zip`).

---

## 2. Actual vs. Derived vs. Proposed vs. Provisional Data Fields

| Domain | `[IMPLEMENTED]` (Real AI Code) | `[DERIVED]` | `[PROPOSED]` (API Wrapper) | `[PROVISIONAL]` (Phase 4 CONTAIN) |
| :--- | :--- | :--- | :--- | :--- |
| **Environment** | `elevation_m`, `slope_deg`, `aspect_deg`, `canopy_cover_pct`, `fuel_model_40`, `roads_mask`, `wind_speed_ms`, `wind_dir_deg`, fuel moistures, `temperature_c`, `dewpoint_c`, `surface_pressure_hpa`, `fire_area`, `frp_w_m2`, `SpatialMetadata`, `LayerProvenance`, `DomainIntegrityMetrics` | `burnable_mask`, `bounds_wgs84`, `grid_north_offset_deg`, `precipitation_24h_mm` | `water_sources_mask`, `water_sources_geojson`, `weather_issue_index` | — |
| **PREVENT** | `relative_percentile`, `valid_mask`, `factor_percentiles` (`heat`, `dry_day`, `wind`, `slope`, `dryness`, `fine_load`), `sensitivity_points`, `ignition_probability = null`, `model = "within_grid_rank_v1"`, `FireDayProxy` | `risk_class` (`0..5`), `risk_class_counts`, summary stats | `PreventAnalysisRequest`, `ignition_probability_blocker`, `model_availability` | — |
| **REACT** | `hours` (`12,24,36,48`), `growth_probability`, `new_burn_probability`, `new_burn_mask`, `cumulative_mask`, `uncertainty` (entropy bits), `model`, `weather_mode = "issue_persistence"` | `equivalent_sim_steps_10min`, `growth_gate_open`, cell/area metrics, `perimeter_geojson`, `physics_arrival_time_min` | `ReactForecastRequest`, `inference_latency_ms` | — |
| **Simulation** | `state` (`0..4`), `arrival_time_min`, `burned_mask`, `active_front_mask`, `burned_cells`, `burned_area_km2`, `boundary_crossed`, `InterventionRecord` (`control_line`, `retardant`, `water`; `burnout` = `501`) | `burning_cells`, `active_front_cells`, `SimulationDeltaUpdate`, `perimeter_geojson` | `session_id`, `status`, `playback_speed`, `wall_clock_elapsed_s`, `JobStatusResponse` | `resources` budget |
| **CONTAIN** | *(None — pending Phase 4)* | — | — | `AgentState`, `ContainTask`, `ResourceAllocationRecommendation`, `ContainConstraintViolation`, `ContainComparisonMetrics`, `*_geojson` |

---

## 3. API Endpoint Inventory (`/api/v1/`)

Full OpenAPI `3.1.0` spec: [`integration/contracts/openapi.yaml`](file:///d:/ooty-hacks/integration/contracts/openapi.yaml)  
Full tabular reference: [`integration/docs/API_REFERENCE.md`](file:///d:/ooty-hacks/integration/docs/API_REFERENCE.md)

- **System (3):** `GET /health`, `GET /capabilities`, `GET /jobs/{job_id}`
- **Scenarios & Environment (3):** `GET /scenarios`, `GET /scenarios/{scenario_id}`, `GET /scenarios/{scenario_id}/environment`
- **PREVENT (4):** `POST /prevent/analyze`, `GET /prevent/scenarios/{scenario_id}`, `POST /prevent/ignition-probability` (`501`), `POST /prevent/proxy/fire-day`
- **REACT (2):** `POST /react/forecast`, `GET /react/forecasts/{scenario_id}` (supports `source=mock|model_generated`)
- **Simulation Lifecycle & Interventions (10):** `POST/GET /simulations`, `GET /simulations/{id}`, `POST /start`, `/pause`, `/resume`, `/reset`, `/stop`, `GET /state`, `GET /history`, `POST /interventions`
- **CONTAIN Provisional (6):** `GET/PUT /simulations/{id}/resources`, `GET /simulations/{id}/agents`, `POST /contain/optimize`, `GET /contain/plans/{scenario_id}`, `GET /simulations/compare`
- **Real-Time WebSocket (1):** `WS /api/v1/ws/simulations/{session_id}` (documented in [`integration/contracts/websocket.md`](file:///d:/ooty-hacks/integration/contracts/websocket.md))

---

## 4. Shared Request/Response Schemas & Types

- **Python Pydantic v2 (zero ML/geo deps):** [`integration/schemas/python/models.py`](file:///d:/ooty-hacks/integration/schemas/python/models.py), [`geo.py`](file:///d:/ooty-hacks/integration/schemas/python/geo.py)
- **TypeScript (zero Python/ML deps):** [`integration/schemas/typescript/models.ts`](file:///d:/ooty-hacks/integration/schemas/typescript/models.ts), [`websocket.ts`](file:///d:/ooty-hacks/integration/schemas/typescript/websocket.ts), [`geo.ts`](file:///d:/ooty-hacks/integration/schemas/typescript/geo.ts)
- **JSON Schema Draft 2020-12:** [`integration/contracts/json_schema/`](file:///d:/ooty-hacks/integration/contracts/json_schema/) (7 bundles) + [`websocket_events.schema.json`](file:///d:/ooty-hacks/integration/contracts/websocket_events.schema.json)

---

## 5. Geospatial, Grid & Clock Conventions

- **Grid:** `64 × 64` (`4,096` cells), `100 m` resolution, `40.96 km²`, row-major (`row 0` = north/top, `col 0` = west/left, flat index = `row * 64 + col`).
- **Affine transform:** North-up Rasterio `(100.0, 0.0, left_m, 0.0, -100.0, top_m)` in `EPSG:5070`.
- **GeoJSON:** Strictly WGS84 `EPSG:4326` `[lon, lat]` (transformed via `pyproj.Transformer(..., always_xy=True)`).
- **Wind direction:** Meteorological **FROM** clockwise from True North (`0/360°`=N→blowing S, `270°`=W→blowing E). Grid-north rotation offset provided via `spatial.grid_north_offset_deg`.
- **Missing/unreached:** Always JSON `null` (never `NaN`/`Infinity`).
- **Clock separation:** AI forecast horizons (`12, 24, 36, 48 h`) ≠ physics step (`10 min`) ≠ `wall_clock_utc` / `playback_speed`.

---

## 6. Mock Scenario & Model-Generated Fixture Inventory

### 10 Runnable Scenarios (`integration/mocks/scenarios/<id>/`) + 2 Error Reference Bundles

1. `low_risk_env` (`synthetic_mock`, 6 steps, init 9 px)
2. `high_susceptibility` (`synthetic_mock`, 12 steps, init 13 px)
3. `active_slow_fire` (`synthetic_mock`, 12 steps, init 29 px)
4. `rapid_propagation` (`synthetic_mock`, 18 steps, init 21 px)
5. `no_observed_growth` (`synthetic_mock`, 6 steps, init 13 px, gate closed across all horizons)
6. `firefighting_intervention` (`provisional_synthetic`, 18 steps, control line + retardant + water + agents/routes)
7. `limited_resources` (`provisional_synthetic`, 12 steps, partial line budget + warning violation)
8. `resource_exhausted` (`provisional_synthetic`, 12 steps, 0 remaining water/retardant + error violations)
9. `missing_env_data` (`synthetic_mock`, 6 steps, partial `null` terrain/weather, `roads_mask=null`)
10. `completed_simulation` (`synthetic_mock`, 18 steps, `status="completed"`)
11. `invalid_input_errors/errors.json` (`403`, `404`, `409`, `422` reference error payloads)
12. `unsupported_capability/errors.json` (`501` `burnout`, `ignition_probability`, live CONTAIN)

### 2 Real Model-Generated Development Examples (`integration/mocks/model_generated/`)

- **`ar35846_2019`** (`pyrostack_AR3584609352320190422_g64x64_100m`, year `2019`, `data_origin="model_generated"`):
  - `growth_probability`: `[0.666937, 0.71472, 0.756619, 0.794268]` *(matches Phase 3 report verbatim)*
  - `new_burned_cells`: `[0, 315, 407, 516]` (`12 h` gated off since `0.666937 < 0.67`)
  - `PREVENT`: `ignition_probability = null`
- **`co38720_2023`** (`pyrostack_CO3872010707620230726_g64x64_100m`, year `2023`, `data_origin="model_generated"`):
  - `growth_probability`: `[0.640373, 0.688776, 0.732113, 0.773063]`
  - `new_burned_cells`: `[0, 264, 412, 580]`
  - `PREVENT`: `ignition_probability = null`

---

## 7. WebSocket Event Definitions

Documented in [`integration/contracts/websocket.md`](file:///d:/ooty-hacks/integration/contracts/websocket.md); example timeline in [`integration/mocks/websocket/simulation_timeline_events.json`](file:///d:/ooty-hacks/integration/mocks/websocket/simulation_timeline_events.json). Covers all 14 lifecycle event types (`simulation.initialized`, `simulation.started`, `simulation.step_completed`, `fire.state_updated`, `weather.updated`, `agent.deployed`, `agent.moved`, `agent.task_assigned`, `intervention.applied`, `resource.depleted`, `simulation.paused`, `simulation.resumed`, `simulation.completed`, `simulation.failed`) plus `error` and `heartbeat`. Default updates use sparse deltas so static terrain/fuel grids are never resent.

---

## 8. Existing AI Interface Mapping

| API Capability | Existing Repo Interface |
| :--- | :--- |
| Standard canonical loading | `fireline.data.preprocess.load_canonical_sample_npz` + `fireline.predictive.forecast.from_canonical` |
| Compact canonical loading | `fireline.react.benchmark._load_incident_for_sim` *(note: `predict_phase3.py` rejects compact NPZs)* |
| REACT forecasting | `fireline.predictive.forecast.Predictor("artifacts/models/phase3_v1").predict(...)` |
| PREVENT susceptibility | `fireline.predictive.prevent.environmental_vulnerability(...)` |
| PREVENT proxy (diagnostic) | `fireline.predictive.prevent.FireDayProxy.score(..., calibrated=False)` |
| Physics simulation | `fireline.react.environment.WildfireSimEnv` (`step`, `apply_intervention`, `serialize`, `deserialize`) |

---

## 9. Team Deliverables & Startup Commands

### Which Files Each Team Uses
- **Frontend team:** `integration/schemas/typescript/`, `integration/examples/frontend/`, `integration/mocks/`, `integration/docs/FRONTEND_INTEGRATION.md`, `integration/contracts/websocket.md`.
- **Backend team:** `integration/schemas/python/`, `integration/examples/backend/`, `integration/contracts/openapi.yaml`, `integration/docs/BACKEND_INTEGRATION.md`.
- **AI team:** `integration/docs/AI_INTEGRATION.md`, `integration/docs/DATA_DICTIONARY.md`, `integration/schemas/python/geo.py`.

### Mock Server Startup Command

```powershell
C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m uvicorn integration.mock_server.main:app --reload --port 8000
```

- Swagger UI: `http://localhost:8000/docs`
- WebSocket: `ws://localhost:8000/api/v1/ws/simulations/sim-firefighting_intervention-001?playback_speed=2.0`
- Zero PyTorch, CUDA, model weights, or raw datasets required (only `fastapi`, `uvicorn`, `pydantic`).

---

## 10. Validation & Automated Test Results

See individual validation reports:
- [`schema_parity_report.md`](file:///d:/ooty-hacks/reports/integration_contract/schema_parity_report.md)
- [`fixture_integrity_report.md`](file:///d:/ooty-hacks/reports/integration_contract/fixture_integrity_report.md)
- [`validation_summary.json`](file:///d:/ooty-hacks/reports/integration_contract/validation_summary.json)

| Check | Result |
| :--- | :---: |
| `pytest integration/tests/test_integration_kit.py -v` | **9 passed in 3.44 s** |
| `pytest -v` (full existing AI repository test suite) | **67 passed in 8.70 s** (0 regressions) |
| TypeScript syntax check (`node --experimental-transform-types`) | **PASS** (`1.0.0 4096 model_generated`) |
| OpenAPI 3.1 YAML + 8 Draft 2020-12 JSON Schemas | **PASS** |
| Distributable ZIP (`releases/fireline_integration_kit_v1.0.0.zip`) | **1.63 MB**, 115 files, verified SHA-256 |
| Locked 2024 holdout accessed? | **NO (strictly unopened)** |

---

## 11. Known Limitations & Pending Phase 4 Decisions

1. **Ignition probability unavailable:** `ignition_probability` is always `null` (Alberta registry HTTP 403).
2. **`burnout` intervention unsupported:** Raises `NotImplementedError` in `WildfireSimEnv`; API returns `501`.
3. **Compact NPZ CLI gap:** `scripts/predict_phase3.py` expects standard canonical NPZs; backend should use `_load_incident_for_sim` for compact archives.
4. **Pending Phase 4 `CONTAIN` decisions:** Agent speed/terrain traversal model, dose-to-suppression curves, `burnout` scope, canonical containment % formula, and uncertainty-aware dispatch policy.
5. **TypeScript `enum` note:** Vite/`tsc` compile TS `enum` natively; Node 24 strip-only mode requires `--experimental-transform-types` when importing `.ts` directly without a bundler.

---

## 12. Integration Readiness Verdict

**GO — Ready for Immediate Independent Frontend & Backend Development.**  
All REST, WebSocket, Pydantic v2, TypeScript, JSON Schema, GeoJSON, mock fixture, real `phase3_v1` reference output, and standalone mock server deliverables are complete and verified with zero regressions to the existing AI pipeline (`67/67` existing + `9/9` integration tests passing).
