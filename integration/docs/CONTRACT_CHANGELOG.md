# FIRELINE Contract Changelog

## `v1.0.0` — 2026-12-21 (Initial Shared Integration Kit)

- Derived REST, WebSocket, Pydantic v2, TypeScript, and Draft 2020-12 JSON Schema contracts directly from the Phase 3 complete AI codebase (`fireline/`).
- Enforced strict scientific invariants:
  - `64 × 64` grid, `100 m` resolution, `10 min` simulation timestep, `40.96 km²`.
  - AI forecast horizons (`12, 24, 36, 48 h`) explicitly separated from 10-minute physics ticks.
  - `PREVENT` `ignition_probability` strictly `null` under `within_grid_rank_v1`.
  - `EPSG:4326` `[lon, lat]` WGS84 GeoJSON standard with projected `EPSG:5070` metadata preserved.
  - `burnout` intervention explicitly documented as `501 Not Implemented`.
  - `2024` chronological holdout guarded with `403 Forbidden`.
- Added 2 **real** `phase3_v1` model-generated development fixtures (`ar35846_2019`, `co38720_2023`).
- Added 10 physics-backed synthetic scenarios + 2 error/unsupported-capability reference bundles.
- Added provisional, extensible Phase 4 `CONTAIN` contract & synthetic fixtures (`is_provisional: true`).
- Added standalone FastAPI mock server (`integration/mock_server/main.py`) with WebSocket replay.
