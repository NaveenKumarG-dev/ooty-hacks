# Automated Test Results — Phase 9.1

Executed with `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m pytest -q` (Python `3.11.9`, SciPy `1.17.0`, PyTorch `2.5.1+cu121`) via background task `task-663` (exit code `0`).

## Outcome

- **Complete repository suite:** **`276 / 276 PASSED` (`0` failed, `0` errors)** (`72 + 72 + 72 + 60 = 276` test dots, `100%`)
  - Pre-existing FIRELINE + BLACKOUT P1 + P2 + Phase 9 tests: **`273 / 273 PASSED`**
  - New [`tests/test_phase9_1.py`](../../tests/test_phase9_1.py): **`3 / 3 PASSED`**

## New Coverage (`tests/test_phase9_1.py`)

1. **`test_hazard_conversion_and_temporal_spatial_scaling`**
   - Continuous-time hazard semigroup invariance: `1 - (1 - p(dt))^2 == p(2·dt)` (`atol=1e-12`).
   - Boundary cases (`h=0`, `dt=0`) and negative `dt` `ValueError`.
   - Spatial resolution scaling (`res_m = 100 m` vs `200 m`): halving hazard per unit time satisfies `1 - (1 - p_200)^2 == p_100` (`atol=1e-12`).
2. **`test_regime_weight_normalization_mass_conservation_nonburnable_and_mutation`**
   - Regime weights nonnegative and sum to `1.0` (`atol=1e-12`).
   - Mixture probability mass conservation: `state_probs_mix.sum(axis=0) == 1.0` (`atol=1e-9`).
   - Non-burnable mask stays identically `0.0` for burning, affected, and forecast targets.
   - Future-packet mutation invariance (both perturbation and full future packet drop produce bit-identical `p_affected` and `regime_weights`).
   - Paired forecast invariants: `burning_now <= affected_now`, `new_affected_h1 <= new_affected_h2`, `new_affected_h2 + affected_now <= 1.0`.
3. **`test_contain_compact_front_closure_and_frozen_outputs`**
   - Patched `GeneralizedSimulation` (`core_top=18` + sector diversity) on compact point ignition `slow` produces `violations == 0`.
   - Frozen blind submission integrity checks across all 3 separate output directories:
     - `outputs/blackout/blackout_submission.csv` (`A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A`) intact.
     - `outputs/blackout_generalized/blackout_submission.csv` (`5BEA649E3597E508...`) intact.
     - `outputs/blackout_phase_9_1/blackout_submission.csv` (`40,960` rows, zero NaN, unique `(scenario_id, cutoff_step, cell_id)` keys).
   - Frozen configuration exposure flags: `blackout_bundle_used_for_training_or_tuning == False`, `locked_2024_accessed == False`, `d20_2014_accessed == False`.

## Additional Verification Scripts Passed (Exit Code `0`)
- `scripts/p91_gate1_2_6_audit.py` — Gate 1/2/6 forensic trace & PyroStack metric decomposition (`BASELINE_REPRODUCTION.json`, `STATE_TRANSITION_TRACE.csv`).
- `scripts/p91_regime_benchmark.py` — Gate 3/4/7 dev selection + 4 held-out unseen regimes (`INDEPENDENT_MODEL_COMPARISON.csv`, `FROZEN_CONFIGURATION.json`).
- `scripts/p91_blackout_eval_only.py` — Gate 9 post-freeze evaluation-only run including **`15 / 15`** per-checkpoint future-packet mutation invariance checks (`blackout_p91_eval.json`).
- `scripts/p91_contain_recheck.py` — Gate 8 recheck across `synthetic_14` and `pyrostack_2023_val` (`contain_safety_recheck.json`, **`0`** simulated contacts across all three generalized modes).
- `scripts/p91_plot_figures.py` — Generated 3 PNG figures under `reports/phase_9_1/figures/`.
