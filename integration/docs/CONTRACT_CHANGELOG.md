# FIRELINE Contract Changelog

## `v1.0.0` — 2026-12-21

- Defined `/api/v1/` REST and WebSocket contracts from Phase 3 AI code.
- Enforced `64×64` @ `100 m` / `10 min` grid, `12/24/36/48 h` AI horizons, `ignition_probability: null`, `EPSG:4326` GeoJSON, `501` for `burnout`, and `403` for the locked `2024` holdout.
- Added 2 real `phase3_v1` model-generated dev outputs (`ar35846_2019`, `co38720_2023`), 10 mock scenarios, 2 error bundles, GeoJSON examples (`.json`), and WebSocket timeline JSON.
- Simplified kit to Markdown docs and mock JSON files only (removed code files, schemas, examples, tests, and mock server).
