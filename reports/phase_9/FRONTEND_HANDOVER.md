# Frontend Handover — Phase 9 Generalized FIRELINE

## New Capabilities Exposed (100% Backward-Compatible)

1. **Generalized Observability Engine (`fireline/observability/`):**
   - Outputs reconstructed `burning_now`, `affected_now`, `new_affected_h1` (`+30 min`), `new_affected_h2` (`+60 min`), `uncertainty_affected_std`, `entropy_affected`, `obs_count_map`, `conflict_map`, and `weather.detected_shifts`.
   - Handles **unseen/unknown sensor streams** via conservative prior `r_unknown = 0.60` (no hard-coded mission source names required).
2. **Generalized Opt-In CONTAIN Modes (`fireline/contain/generalized.py`):**
   - `nearest_feasible`, `generalized_fast`, `generalized_marginal`, `generalized_strategic` (drop-in via `GeneralizedSimulation`; legacy `both` rolling MILP API default untouched!).
   - Exposes `selected_candidates`, `rejected_late_total`, `replan_latencies_ms`, and exact residual cooldowns via `remaining_cooldown()`.
3. **Evaluation-Only BLACKOUT Generalized Output (`outputs/blackout_generalized/`):**
   - Separate from Phase 1 `outputs/blackout/blackout_submission.csv` (which remains byte-for-byte intact).

## UI Safety Rules
- Always label reconstructed probabilities separately from raw observation counts and conflict flags.
- Always label counterfactual avoided area (`avoided_km2`) as model-based simulation estimates, not observed real-world outcomes.
- Surface research-only synthetic benchmark disclaimer clearly.
