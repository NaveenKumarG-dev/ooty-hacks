# REACT → CONTAIN Handover Verification

**Milestone 10.4.2**

## 1. Supported Handover Contracts

| Source | Prefix | Public Service Interface | Initial State Semantics | Future Ground Truth |
|---|---|---|---|---|
| Historical REACT | `ho-*` | `HistoricalReactService.get_handover_context()` | `observed_initial_state` (`t0`) or `simulated_predicted_state` (`+Xh`) | Strictly `False` |
| Satellite REACT | `sho-*` | `SatelliteReactService.get_handover_context()` | `active_fire_lower_bound_proxy` (`t0`) or `simulated_predicted_state` (`+Xh`) | Strictly `False` |
| Historical catalogue direct | — | `load_causal_checkpoint(..., weather_forcing_mode="issue_persistence")` | `observed_initial_state` | Strictly `False` (`feds` band = `cp + 1` only) |
| Synthetic controls | — | `fireline.contain.scenarios.build(name, None)` | `synthetic_fixture` | N/A (synthetic) |

## 2. Active-Fire Initialization Semantics & Limitations

- **Historical `farea` masks (`observed_initial_state`)** represent cumulative affected area, not verified flaming pixel masks. Because `WildfireSimEnv` initializes all `initial_fire_mask` cells with `arrival_time = 0` (`burn_duration_min = 120 min`), interior persistence is explicitly surfaced as a warning. No unvalidated active-fire reconstruction model was introduced.
- **Satellite `active_fire_lower_bound_proxy` (`20 m → 100 m` any-hit union)** represents detected active-fire lower bound, not complete cumulative burned area. For Kelly Fire Day 0 (`S2B_10TDM_20230815_0_L2A`), 34 detected 20 m pixels (`1.36 ha` nominal pixel footprint) aggregate to `7` 100 m model cells (`0.07 km²`).
- **Simulated future frames (`frame_index > 0`)** are prominently flagged in the UI with a yellow pill (`Simulated REACT forecast state (+Xh, NOT observed)`), never labeled as observed wildfires.

## 3. Automated & Browser Verification

- `tests/test_contain_interactive.py::test_api_handovers_kelly_satellite_historical_and_grouped_engine` verified:
  - Historical incident → `POST /api/v1/react/historical/forecasts` → `POST .../contain-handover` (`ho-*`) → `POST /api/v1/contain/interactive/scenarios/import-handover` → matched `grouped` Rothermel run.
  - Kelly Fire satellite detection (`34 px`) → `logistic+guided_net` forecast → `POST .../contain-handover` (`sho-*`) → CONTAIN import preserving `state_semantics="active_fire_lower_bound_proxy"`, `future_ground_truth_included=False`, exact projected CRS, and PNG overlays.
- Browser E2E (`frontend/test/e2e_phase10_4.mjs`) verified live `Open in CONTAIN` button transfer from Kelly Fire T0 (`sho-ba8271fe495748c2` in latest run) with zero errors.
- Missing/expired handover IDs return HTTP `404` with actionable UI instructions to re-run REACT.
