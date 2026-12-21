# FIRELINE Shared API Contract & Mock JSON (`v1.0.0`)

Markdown documentation and mock JSON fixtures for the **Frontend (Vite + React)**, **Backend (FastAPI)**, and **AI Pipeline (Python)** teams.

> **Status:** Aligned to **Phase 3 Complete (`phase3_v1`)**. Phase 4 (`CONTAIN`) data is **provisional synthetic placeholder JSON**. The **2024 holdout** remains strictly locked.

## Contents

| Path | Description |
| :--- | :--- |
| `contracts/websocket.md` | Real-time WebSocket event protocol and delta format |
| `docs/API_REFERENCE.md` | All `/api/v1/` endpoints, methods, status codes, error format |
| `docs/DATA_DICTIONARY.md` | Fields, types, shapes, units, coordinate & wind conventions |
| `docs/FRONTEND_INTEGRATION.md` | Concise frontend guide for loading mock JSON and rendering layers |
| `docs/BACKEND_INTEGRATION.md` | Concise backend guide for endpoints, AI connection, and errors |
| `docs/AI_INTEGRATION.md` | Existing AI entry points, versioning, and pending CONTAIN decisions |
| `docs/CONTRACT_CHANGELOG.md` | Contract version history |
| `mocks/scenarios/` | 10 runnable `64×64` scenarios + 2 error reference bundles |
| `mocks/model_generated/` | Real `phase3_v1` outputs from 2019 & 2023 dev samples |
| `mocks/requests/` & `responses/` | Example request and response JSON payloads |
| `mocks/websocket/` | Multi-step WebSocket event sequence and delta example |
| `mocks/geojson/` | WGS84 (`EPSG:4326`) GeoJSON examples saved as `.json` |

## Core Rules

1. **Grid:** `64 × 64` (4,096 cells), `100 m`, `40.96 km²`, row-major (`row 0` = north/top, `col 0` = west/left).
2. **Clocks:** AI forecast horizons (`12, 24, 36, 48 h`) ≠ physics step (`10 min`) ≠ wall-clock playback speed.
3. **PREVENT:** `ignition_probability` is always `null` under `within_grid_rank_v1`.
4. **Coordinates:** GeoJSON overlays are strictly WGS84 `EPSG:4326` `[lon, lat]`.
5. **Missing values:** Represented as JSON `null` (no `NaN` or `Infinity`).
6. **Provenance:** Check `data_origin` (`model_generated`, `synthetic_mock`, `provisional_synthetic`) and `is_provisional`.
