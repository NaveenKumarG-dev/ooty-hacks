# Fixture Integrity & Scientific Guardrail Validation Report (`v1.0.0`)

**Date:** 2026-12-21  
**Status:** **PASS (9/9 integration checks passed; 0 violations)**

## Verified Invariants

1. **Strict RFC 8259 JSON:** Every `.json` and `.geojson` file under `integration/` parsed cleanly with `parse_constant` rejecting `NaN`, `Infinity`, and `-Infinity`.
2. **Exact `64 × 64` (4,096-cell) grids:** Zero abbreviated arrays or ellipses across all 10 runnable scenarios and 2 real model-generated samples.
3. **PREVENT scientific honesty:** `ignition_probability` is strictly `null` across every scenario and both real model-generated PREVENT outputs (`ar35846_2019`, `co38720_2023`).
4. **REACT temporal monotonicity:** Cumulative burned masks never shrink across `12 → 24 → 36 → 48 h`; closed growth gate (`growth_probability < 0.67`) strictly produces `new_burned_cells == 0`; mask counts match `area_km2` (`cells × 0.01`).
5. **Physics simulation consistency:** All simulation snapshots and playback timelines come from real `WildfireSimEnv` rollouts (`AnisotropicCAModel` calibrated Phase 2.1 parameters); `simulation_time_min == step_index × 10.0`; burned area matches masks; burned cell counts never shrink.
6. **WGS84 GeoJSON integrity:** Every GeoJSON FeatureCollection declares `crs_standard: "EPSG:4326"` with all coordinates validated within `[-180, 180]` lon and `[-90, 90]` lat (no projected `EPSG:5070` meters misrepresented as WGS84).
7. **Provisional CONTAIN bounds:** All agents have `0 <= row, col < 64`, non-negative remaining water/retardant/line budgets ≤ capacity, and `is_provisional: true` + `data_origin: "provisional_synthetic"`.
8. **Real model reproduction:** `ar35846_2019_react_forecast.json` matched Phase 3 Consolidated Report verbatim (`growth_probability = [0.666937, 0.71472, 0.756619, 0.794268]`, `new_burned_cells = [0, 315, 407, 516]`).
9. **Locked 2024 holdout check:** Zero `*2024*` files exist in `integration/mocks/model_generated/`; mock server enforces HTTP `403 LOCKED_HOLDOUT_FORBIDDEN`.
