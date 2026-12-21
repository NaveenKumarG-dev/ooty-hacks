# FIRELINE Shared Integration Kit (`v1.0.0`)

Self-contained API contract, mock data, geospatial reference utilities, standalone mock server, and integration guides enabling **Frontend (Vite + React)**, **Backend (FastAPI)**, and **AI Pipeline (Python/PyTorch)** teams to develop independently.

> **Status:** Aligned to **Phase 3 Complete (`phase3_v1`)**. Phase 4 (`CONTAIN`) fields and fixtures are **provisional synthetic placeholders**. The **2024 chronological holdout** (104 wildfire incidents) remains strictly locked.

## Directory Layout

| Path | Purpose | Audience |
| :--- | :--- | :--- |
| `contracts/openapi.yaml` | Valid OpenAPI 3.1 REST specification (`/api/v1/`) | Backend, Frontend |
| `contracts/websocket.md` | Real-time WebSocket protocol, delta format, reconnection | Frontend, Backend |
| `contracts/json_schema/` | Draft 2020-12 JSON Schemas generated from Pydantic v2 | All |
| `schemas/python/` | Dependency-light Pydantic v2 models (`models.py`) + geo utils (`geo.py`) | Backend, AI |
| `schemas/typescript/` | Mirror TypeScript interfaces, enums, WS unions, geo utils | Frontend |
| `mocks/scenarios/` | 10 runnable 64×64 scenarios + 2 error/capability reference bundles | Frontend, Backend |
| `mocks/model_generated/` | **Real** `phase3_v1` outputs from eligible 2019 & 2023 dev samples | All |
| `mocks/requests/` & `responses/` | Example request & response payloads for every endpoint | Backend, Frontend |
| `mocks/websocket/` | Multi-step WebSocket event sequence (all 14 lifecycle types) + delta | Frontend, Backend |
| `mocks/geojson/` | WGS84 (`EPSG:4326`) GeoJSON FeatureCollections | Frontend |
| `mock_server/` | Standalone FastAPI mock server (zero PyTorch/CUDA/weights/datasets) | Frontend, Backend |
| `examples/frontend/` | React/TS reference hooks, API client & canvas renderer helpers | Frontend |
| `examples/backend/` | AI adapter, NumPy serializer & simulation session manager templates | Backend, AI |
| `docs/` | API Reference, Data Dictionary, Team Integration Guides, Changelog | All |
| `tests/` | Automated contract, schema, fixture, geo, REST & WebSocket test suite | All |

## Quick Start

### Start the Mock Server (PowerShell)

```powershell
C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m uvicorn integration.mock_server.main:app --reload --port 8000
```

Open Swagger UI at `http://localhost:8000/docs`.

### Frontend (Without Running Any Server)

Copy or import `integration/schemas/typescript/` and fetch static JSON from `integration/mocks/scenarios/<scenario_id>/*.json`. See [`docs/FRONTEND_INTEGRATION.md`](docs/FRONTEND_INTEGRATION.md).

### Backend

Import or copy `integration/schemas/python/models.py` and `geo.py`. See [`docs/BACKEND_INTEGRATION.md`](docs/BACKEND_INTEGRATION.md).

### AI Team

See [`docs/AI_INTEGRATION.md`](docs/AI_INTEGRATION.md) for adapter interfaces, versioning, and pending Phase 4 `CONTAIN` decisions.

## Non-Negotiable Scientific Invariants

1. **Grid:** `64 × 64` (4,096 cells), `100 m` resolution, `40.96 km²`, row-major (`row 0` = north/top, `col 0` = west/left).
2. **Clocks:** AI forecast horizons (`12, 24, 36, 48 h`) ≠ physics step (`10 min`) ≠ wall-clock playback speed.
3. **PREVENT:** `ignition_probability` MUST always be `null` under `within_grid_rank_v1`.
4. **Geospatial:** GeoJSON is ALWAYS WGS84 `EPSG:4326` `[lon, lat]` — never raw `EPSG:5070` meters.
5. **Provenance:** Inspect `data_origin` (`model_generated`, `synthetic_mock`, `provisional_synthetic`) and `is_provisional` on every response.
6. **JSON safety:** Strictly RFC 8259 — no `NaN`, `Infinity`, or comments; missing/unreached cells use `null`.
