# BLACKOUT Capability Audit

**Phase 10.5 · Milestone 1** · Branch: `feat/phase-10.5-blackout-final-integration` · Base: `4486e74`

## 1. Existing Component Audit

| Component | Path | Status | Phase 10.5 Action |
|---|---|---|---|
| Frozen mission constants & `row 0 = SOUTH` coordinates | [config.py](file:///D:/ooty-hacks/fireline/blackout/config.py) | Protected / canonical | Reuse verbatim |
| Hard causal as-of packet store | [packet_store.py](file:///D:/ooty-hacks/fireline/blackout/packet_store.py) | Canonical & verified | Reuse verbatim |
| Quality control cleaners | [quality_control.py](file:///D:/ooty-hacks/fireline/blackout/quality_control.py) | Canonical | Reuse verbatim |
| Sensor reliability & likelihood model | [sensor_fusion.py](file:///D:/ooty-hacks/fireline/blackout/sensor_fusion.py) | Canonical (`DRONE_A`, `DRONE_B`, `SAT_A`, `GROUND_A`) | Surfaced in UI table |
| Vector wind reconstruction & shift detection | [weather.py](file:///D:/ooty-hacks/fireline/blackout/weather.py) | Canonical | Surfaced via sparse directional arrows |
| Age-structured Bayesian assimilation | [assimilation.py](file:///D:/ooty-hacks/fireline/blackout/assimilation.py) | Canonical (`F_full_uncertainty`) | Reuse verbatim |
| Paired stochastic forecasting (`+30/+60 min`) | [forecasting.py](file:///D:/ooty-hacks/fireline/blackout/forecasting.py) | Canonical (`M=256`, seed `2026`) | Reuse verbatim |
| Legacy Phase 1 containment adapter | [containment_adapter.py](file:///D:/ooty-hacks/fireline/blackout/containment_adapter.py) | Preserved compat | Untouched |
| Phase 2 tactical & strategic planners | [containment_v2.py](file:///D:/ooty-hacks/fireline/blackout/containment_v2.py) | Canonical (`v2_candidate_gen_only`, `v2_marginal_expected`) | Reuse verbatim |
| Release-profile registry & guards | [release_profiles.py](file:///D:/ooty-hacks/fireline/release_profiles.py) | Canonical | Verified via tests & UI |
| Additive FastAPI router | [api.py](file:///D:/ooty-hacks/fireline/blackout/api.py) | Production-supported | Added presentation-only `wind_vectors`, `wind_summary`, burnable observed/unobserved counts |
| BLACKOUT workspace UI | [Blackout.jsx](file:///D:/ooty-hacks/frontend/src/Blackout.jsx) | Refined | Added directional wind arrows, `Unobserved / stale` & `Entropy (bits)` layers, causal checkpoint playback, origin→target route fix, sensor reliability table, U1–U6 fleet/rejection table, honest `CAL01` vs `BLIND01/02` evaluation card |
| Official mission submission | `outputs/blackout/blackout_submission.csv` | Protected (`40,960` rows) | Verified read-only |

## 2. Official Supported Sensors

Only actual supplied sensor sources are exposed: `DRONE_A` (`0.797`), `DRONE_B` (`0.755`), `SAT_A` (`0.784`), and `GROUND_A` (`0.834`). No synthetic or fabricated sensor types were added.

## 3. Defects Found & Refined

1. **Zero-length route lines after planning:** Previously `Blackout.jsx` rendered `U1–U6` at `unit_states_after` while drawing dashed lines from `current` to `target`, collapsing routes to length 0. Fixed to originate routes at `baseUnits` start positions.
2. **Missing directional wind visualization:** Added sparse local-Cartesian wind arrows matching `windVectors.jsx` conventions (`+u` East = `+x`, `+v` North = `-y`).
3. **Missing unobserved/stale layer & reliability table:** Added `Unobserved / stale` (`time_since_last_obs_steps`), `Entropy (bits)` (`entropy_new6`), exact burnable coverage KPI, and empirical sensor reliability table.
4. **Missing checkpoint playback & evaluation clarity:** Added `Restart / Prev / Play-Pause / Next` stepping strictly over `[18, 30, 42, 54, 66]`, plus explicit `CAL01` historical benchmark disclaimer vs `BLIND01/02` hidden-label notice.
