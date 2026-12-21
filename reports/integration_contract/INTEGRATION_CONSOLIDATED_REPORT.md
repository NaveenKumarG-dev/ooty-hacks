# FIRELINE — Shared API Contract & Mock JSON Summary (`v1.0.0`)

**Date:** 2026-12-21  
**Contents:** Markdown documentation + mock JSON only (no code files, schemas, examples, tests, or mock server)  
**Base AI Checkpoint:** `2a61387` (Phase 3 complete; 2024 holdout strictly locked)

## Inventory (`integration/`)

- **9 Markdown files (`.md`):**
  - `README.md`
  - `contracts/websocket.md`
  - `docs/API_REFERENCE.md`
  - `docs/DATA_DICTIONARY.md`
  - `docs/FRONTEND_INTEGRATION.md`
  - `docs/BACKEND_INTEGRATION.md`
  - `docs/AI_INTEGRATION.md`
  - `docs/CONTRACT_CHANGELOG.md`
  - `mocks/model_generated/README.md`
- **80 Mock JSON files (`.json`):**
  - `mocks/scenarios/` — 10 runnable `64×64` scenarios + `catalog.json` + 2 error reference bundles (`invalid_input_errors`, `unsupported_capability`)
  - `mocks/model_generated/` — real `phase3_v1` REACT & PREVENT outputs for `ar35846_2019` and `co38720_2023`
  - `mocks/requests/` — 7 example request JSON payloads
  - `mocks/responses/` — 5 example response JSON payloads
  - `mocks/websocket/` — event timeline, delta update, and failed event examples
  - `mocks/geojson/` — 5 WGS84 (`EPSG:4326`) GeoJSON files saved as `.json`

## Key Invariants

- Grid: `64 × 64` (4,096 cells), `100 m`, `40.96 km²`, row-major.
- AI forecast horizons (`12, 24, 36, 48 h`) kept distinct from `10-min` physics ticks.
- `PREVENT` `ignition_probability` is always `null`.
- GeoJSON coordinates are WGS84 `EPSG:4326` `[lon, lat]`.
- `burnout` returns `501`; locked `2024` holdout returns `403`.
- All CONTAIN data is marked `provisional_synthetic` / `is_provisional: true`.
- Strict RFC 8259 JSON (no `NaN` or `Infinity`).

## Archive

- **Path:** `releases/fireline_integration_kit_v1.0.0.zip`
- Contains strictly the 9 `.md` and 80 `.json` files under `integration/`.
