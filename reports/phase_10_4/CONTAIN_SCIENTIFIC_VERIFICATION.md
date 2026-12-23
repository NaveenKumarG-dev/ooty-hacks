# CONTAIN Scientific Verification Report

**Milestone 10.4.8** · Source data: [science_verification_results.json](file:///D:/ooty-hacks/reports/phase_10_4/science_verification_results.json)

## 1. Direct-Engine Numerical Parity

`tests/test_contain_interactive.py::test_direct_engine_numerical_parity_on_synthetic_wind` executes `synth_wind` (24 ticks, `rolling`, `aniso`, seed `2026`) through both `InteractiveContainService` and direct `fireline.contain.simulation.Simulation`. Verified exact equality (`0` numerical difference) on:
- `uncontrolled_cells` (`> initial_affected_cells`)
- `controlled_cells`
- `net_avoided_cells`
- `water_used_l`, `retardant_used_l`, `line_built_m`
- `intervention_count`
- `conservation.ok == True`

## 2. Defect Discovered & Fixed During Verification

Initial execution of `scripts/p10_4_verify_science.py` revealed `unc == init` across all 15 scenarios. Root cause: `Simulation.__init__` deep-copies its input `env`, and `InteractiveContainService._execute_run` had captured pre-step states from the original `env_unc`/`env_ctrl` references instead of `sim_unc.env`/`sim_ctrl.env`. Fixing the references immediately restored exact physical fire growth (e.g. `synth_wind`: `0.01 → 0.76 km²` uncontrolled vs `0.11 km²` controlled, matching the published Phase 5.1 `size0` benchmark verbatim to 2 decimal places).

## 3. Verification Matrix Summary (15 Matched 12-Hour Runs)

- **Inventory conservation:** `15 / 15` runs passed exact mass balance (`initial = depot + onboard + consumed + in_transit_refill`).
- **Matched engine guarantee:** `15 / 15` runs used identical `SimulationScenario`, grid, valid mask, terrain, fuel, weather persistence, duration, seed, and physics engine (`aniso` or `grouped`) across uncontrolled and controlled branches. Learned REACT models were never compared against physics-controlled branches.
- **No-intervention sanity:** `kelly_no_intervention` produced `0.00 km²` net avoided, `0.0%` reduction, `0` interventions.
- **Zero-denominator handling:** `new_growth_reduction_pct` explicitly returns `null` (displayed `N/A`) whenever uncontrolled new growth `<= 0`.
- **Negative preservation:** `net_avoided_area_km2` and `new_growth_reduction_pct` are never clamped to zero.
- **No false containment claim:** Strict containment requires 3 consecutive settled ticks with zero burning cells, zero in-flight outgoing edges, and zero boundary contact.

## 4. Regression & Integrity Summary

- Full Python regression suite (`py -3.11 -m pytest -q`): **all tests passed** (includes prior 319 baseline + 2 wind-vector geodesic tests + 5 interactive CONTAIN tests).
- Protected files touched vs base `6e633db`: **`0`** (`releases/`, `artifacts/`, `outputs/`, `configs/`, `fireline/blackout/`, `fireline/detection/`, `fireline/react/`, core `fireline/contain/{units,simulation,planning,navigation,contract,scenarios}.py`).
- Pinned SHA-256 verification:
  - `releases/phase52_v4.zip`: `5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346` (intact)
  - `reports/phase_3/training.json`: `b2f00b6a60a02743d65a...` (`b2f00b6a60a02743d65f9bb1c28facb3ce0f080993bcb57c08d9544c9cc` — intact)
  - `pyro_guard_react_stage1_v1_1/best_checkpoint.pt`: `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` (**match = True**)
  - `pyro_guard_react_stage1_v1_1/norm_stats.json`: `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659` (**match = True**)
  - `outputs/blackout/blackout_submission.csv`: `a47446a485c13558f7ced2c4a7c0d4cca0f9611d6fe61ccf96295e86c2d1150a` (unchanged)
- Locked `2024` holdout: never accessed.
