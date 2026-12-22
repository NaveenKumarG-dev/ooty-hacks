# Automated Test Results — BLACKOUT Phase 2

Executed with `C:\Users\navee\AppData\Local\Programs\Python\Python311\python.exe -m pytest -q` (Python `3.11.9`, SciPy `1.17.0`).

## Outcome

- **Full regression suite + Phase 1 + Phase 2 tests:** **`268 / 268 PASSED` (`0` failed, `0` errors)**
  - Pre-existing FIRELINE + BLACKOUT Phase 1 suite: **`262 / 262 PASSED`**
  - New [`tests/test_blackout_phase2.py`](../../tests/test_blackout_phase2.py): **`6 / 6 PASSED`**

## Phase 2 Test Coverage (`tests/test_blackout_phase2.py`)

- `test_cvar_matches_rockafellar_uryasev` — verifies discrete `CVaR_alpha` matches `scipy.optimize.minimize_scalar` for `α ∈ {0.5, 0.8, 0.9}` and rejects `α = 1.0`.
- `test_fixed_6_units_exact_cooldown_and_conservation` — verifies `U6` exact `1,000 m` travel, `tt=2`, `comp=3`, residual cooldown (`1` after `6` ticks, `0` after `12` ticks), position carryover, and `remaining_capacity + treated_cells == capacity_cells`.
- `test_infeasible_candidate_rejection_and_exclusivity` — rejects rock targets, overlapping multi-unit targets, and unreachable corners (`U1→C4095`).
- `test_v2_crn_reproducibility_and_zero_resources_fallback` — bit-identical CRN replay, `0` violations, deterministic empty-schedule fallback when all units have `0` remaining capacity.
- `test_v2_timeout_returns_safe_feasible_plan` — `time_limit_s=0.0` returns a verified zero-violation feasible plan.
- `test_v2_future_mutation_invariance_and_api_backward_compat` — identical `v2` schedules under unavailable-packet corruption, HTTP `200` on both legacy `predictive_uncertainty_aware` and opt-in `blackout_predictive_contain_v2` endpoints with `rejection_diagnostics`.
