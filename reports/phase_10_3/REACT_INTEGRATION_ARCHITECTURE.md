# FIRELINE — Phase 10.3: REACT Integration Architecture

**Date:** 2026-12-23  
**Branch:** `feat/phase-10.3-interactive-react`

## 1. End-to-End Architecture

Phase 10.3 adds a thin, additive historical forecasting integration layer (`fireline/react_historical/`) over the existing frozen production `fireline.integration.Pipeline` (`releases/phase52_v4.zip`, SHA-256 `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`) and exposes it through the refactored interactive `Forecast` page (`frontend/src/ReactForecast.jsx`).

No existing module was rewritten or broken: `/api/v1/react/forecast`, `/api/v1/prevent/*`, `/api/v1/contain/*`, `/api/v1/simulations/*`, `/api/v1/blackout/*`, and `/api/v1/prevent/region/*` remain intact.

```mermaid
flowchart TB
    UI["frontend/src/ReactForecast.jsx (React + Vite + Leaflet)"]
    CONTAIN["frontend/src/main.jsx Contain Handover Banner"]
    API["fireline/react_historical/api.py (/api/v1/react/historical/* + WS)"]
    SVC["HistoricalReactService (ThreadPoolExecutor, cache, cancel, handovers)"]
    CAT["HistoricalIncidentCatalogue (allowlist + JSON index)"]
    LOAD["loader.py (causal GeoTIFF band reader, LOCAL_CS->EPSG:5070)"]
    GEO["geospatial.py (EPSG:5070->EPSG:3857 warp + PNG + GeoJSON)"]
    PIPE["app.state.pipeline (frozen releases/phase52_v4.zip, RLock)"]
    EVAL["evaluator.py (isolated post-forecast 300 m overlap + metrics.py)"]
    DATA["Allowlisted PyroStack 2019 & 2023 cubes ONLY"]

    UI <-->|"REST + WebSocket"| API
    UI -->|"Open in CONTAIN (handover_id)"| CONTAIN
    API --> CAT
    API --> SVC
    API --> EVAL
    CAT --> DATA
    SVC --> LOAD
    LOAD --> DATA
    SVC --> PIPE
    SVC --> GEO
    EVAL -.->|"strictly after forecast completes"| DATA
```

## 2. Module Responsibilities

| Module | Path | Responsibility |
|---|---|---|
| Allowlist & guards | `fireline/react_historical/allowlist.py` | Enforces `ALLOWED_YEARS = (2019, 2023)`, regex ID check `^[A-Z]{2}\d+(2019\|2023)\d{4}$`, rejects `2024`/`holdout`/`blind`, prevents path traversal. |
| Schemas | `fireline/react_historical/schemas.py` | Strict Pydantic v2 models (`extra="forbid"`, `allow_inf_nan=False`) for requests, catalogue pages, checkpoints, and job lifecycle. |
| Catalogue | `fireline/react_historical/catalogue.py` | Indexes 850 allowlisted 2019/2023 incidents into gitignored `artifacts/react_historical_cache/incident_catalogue_v1.json`; separates `eligible_for_inference` from `eligible_for_evaluation`; reads `fire_times.csv` only for checkpoint discovery. |
| Causal loader | `fireline/react_historical/loader.py` | Reads ONLY `farea` band `checkpoint_index + 1` (plus optional previous 12 h band for `history`), preserves native 300 m metadata, anchors north-up `64×64 @ 100 m` model window strictly on origin `t_k`, separates `issue_persistence` weather from `retrospective_historical_weather`. |
| Geospatial | `fireline/react_historical/geospatial.py` | Warps RGBA rasters from `EPSG:5070` to north-up `EPSG:3857` via `rasterio.warp.reproject` (nearest-neighbor), encodes PNGs via stdlib `zlib`+`struct`, emits densified `EPSG:4326` GeoJSON polygons & wind arrows. |
| Service | `fireline/react_historical/service.py` | Reuses single `app.state.pipeline` instance (`RLock`), bounded `ThreadPoolExecutor(max_workers=2)`, bounded LRU stores (`max_results=32`, `max_cache=32`, `max_handovers=32`), real stage progress, cooperative cancellation, WS push, CONTAIN handover builder. |
| Isolated evaluator | `fireline/react_historical/evaluator.py` | Opens future `farea.tif` bands strictly post-forecast; projects `64×64 @ 100 m` predictions to native `300 m` interior via `fireline.predictive.inputs.overlap()`/`project()`; computes verified `fireline.evaluation.metrics` scores & `TP`/`FP`/`FN` overlay PNGs. |
| FastAPI router | `fireline/react_historical/api.py` | Mounts `/api/v1/react/historical/*` and `/api/v1/ws/react/historical/forecasts/{forecast_id}` reusing the loopback/`FIRELINE_API_TOKEN` auth convention from `backend/app.py`. |
| Frontend workspace | `frontend/src/ReactForecast.jsx` | Compact dark-theme Leaflet workspace with incident browser, capability-driven config, live progress, discrete timeline, SVG growth chart, tabbed analysis (`Summary`/`Env`/`Model`/`Eval`), and `Open in CONTAIN`. |

## 3. Concurrency, Reuse & Lifecycle

- **Single model instance:** `backend/app.py` lifespan initializes `Pipeline("releases/phase52_v4.zip")` once; `HistoricalReactService` receives that exact instance (zero duplicate extraction or weight loading; `+1.8 MB` RSS delta).
- **Non-blocking async I/O:** Raster reading, `Pipeline._predict` CPU inference, PNG reprojection, and retrospective evaluation execute inside `ThreadPoolExecutor(max_workers=2)` — never on the FastAPI event loop.
- **Stale-response protection:** Frontend tracks a monotonically increasing `selectionGenRef` counter; switching incidents or checkpoints increments the counter, closes any active WebSocket/poll timer, and drops late responses from prior selections.
- **Cache provenance:** Cache keys hash `incident_id`, `checkpoint_index`, `issue_time_utc`, `model_id`, `max_horizon_hours`, `weather_forcing_mode`, `release_sha256`, and `adapter_version`. Cached responses explicitly set `is_cached: true` and `cached_from_forecast_id`.
- **Stage-based progress (no fake percentages):** `queued` → `validating_inputs` → `preparing_environment` → `running_inference` → `processing_geospatial` → `completed` / `failed` / `cancelled`.
