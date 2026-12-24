# BLACKOUT Release-Profile Separation Verification

**Phase 10.5 · Milestone 1** · Registry: [release_profiles.py](file:///D:/ooty-hacks/fireline/release_profiles.py)

## 1. Profile Registry

| Profile ID | Status | Scope / Constraint Guarantee |
|---|---|---|
| `mission_calibrated_blackout` | `selected_blackout_submission` | Phase 1 `F_full_uncertainty` + Phase 2 `v2_candidate_gen_only` (60 min) / `v2_marginal_expected` (120 min), fixed official `U1–U6`, `0` replenishment |
| `generalized_observability` | `general_purpose_research_engine` | Phase 9.2 `E_effective_n_weighted` (zero BLACKOUT fitting), configurable fleet |
| `production_core_fireline` | `preserved_production_default` | PREVENT v3, REACT `phase3_v1`/`phase52_v4`, core CONTAIN `rolling` MILP |
| `experimental_and_archived` | `archived_do_not_submit_as_primary` | Preserved historical outputs (`blackout_generalized`, `blackout_phase_9_1`, `blackout_phase_9_2`, RL pilot) |

## 2. Automated Compatibility Guard Verification

Verified in [test_blackout_phase10_5.py](file:///D:/ooty-hacks/tests/test_blackout_phase10_5.py):
- `mission_calibrated_blackout` + `v2_candidate_gen_only` → **ALLOWED**
- `mission_calibrated_blackout` + `v2_marginal_expected` → **ALLOWED**
- `generalized_observability` + `generalized_fast` → **ALLOWED**
- `mission_calibrated_blackout` + `rolling` → **BLOCKED (`ValueError`)**
- `generalized_observability` + `v2_candidate_gen_only` → **BLOCKED (`ValueError`)**

The API endpoint `GET /api/v1/blackout/release-profiles` and the BLACKOUT UI header badges explicitly surface `execution_profile`, `model_id`, `planner_tier`, and `resource_semantics` on every response.
