# FIRELINE Contract Changelog

## `v1.0.0` — 2026-12-21

- Defined `/api/v1/` REST and WebSocket contracts from Phase 3 AI code.
- Enforced `64×64` @ `100 m` / `10 min` grid, `12/24/36/48 h` AI horizons, `ignition_probability: null`, `EPSG:4326` GeoJSON, `501` for `burnout`, and `403` for the locked `2024` holdout.
- Added 2 real `phase3_v1` model-generated dev outputs (`ar35846_2019`, `co38720_2023`), 10 mock scenarios, 2 error bundles, GeoJSON examples (`.json`), and WebSocket timeline JSON.
- Simplified kit to Markdown docs and mock JSON files only (removed code files, schemas, examples, tests, and mock server).

## v1.1.0 · Offline CONTAIN extension · 2026-12-21

- Added an opt-in [simulation response schema](../contracts/contain_v1_1.schema.json) accepting v1.0.0 and v1.1.0. New responses use `data_origin="simulated"`. Both retain the provisional flag for unvalidated effectiveness.
- Original JSON and ZIP remain unchanged. [Generated synthetic cases](../mocks/phase4/) use the original v1.0.0 envelope and pass its archived schema. See [the adapter guide](CONTAIN.md) for status, timing, metric and field semantics.
- No change to production endpoints or WebSocket events. The v1.0.0 server placeholder status does not describe the new offline Python implementation.

## Phase 5 · 21 December 2026 · additive offline selection

The original REACT 1.0.0 envelope accepts model_version=phase5_v2 and the model_id supplied by the checkpoint. In the [development example](../mocks/phase5/react.json), soft gating acts inside the supplied scores. The binary gate is always open with threshold 0. Consumers should render the provided masks. The default remains phase3_v1. An optional [ODF study record](../mocks/phase5/odf.json) exposes recorded_start_probability separately. It does not populate the general ignition_probability field. See the [offline guide](PHASE5.md). No routes or frontend behavior changed.
