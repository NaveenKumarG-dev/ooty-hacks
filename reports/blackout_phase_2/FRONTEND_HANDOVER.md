# Frontend Handover — BLACKOUT Phase 2 Opt-In Containment (`blackout_predictive_contain_v2`)

All existing Phase 1 `/api/v1/blackout/...` endpoints and all core FIRELINE PREVENT/REACT/CONTAIN APIs remain **100% backward-compatible**. The default `policy` on `POST /api/v1/blackout/contain/plan` remains `"predictive_uncertainty_aware"` until promoted.

## Opt-In Request

`POST /api/v1/blackout/contain/plan`

```json
{
  "scenario_id": "CAL01",
  "cutoff_step": 30,
  "policy": "blackout_predictive_contain_v2"
}
```

Supported `policy` values:
- Legacy Phase 1 (unchanged): `none`, `rolling_milp_fixed6`, `predictive_single_state`, `predictive_uncertainty_aware`
- Phase 2 opt-in: `nearest_feasible`, `v2_candidate_gen_only`, `v2_multiperiod_only`, `v2_marginal_expected`, `blackout_predictive_contain_v2`

## Additive Response Fields (Returned for Phase 2 Policies)

- `schedule`: `{unit_id: [cell_id, ...]}` — verified ordered task sequence per unit.
- `candidate_evaluations`: array of shortlisted portfolio evaluations with `mean_new_burned_cells`, `mean_avoided_cells`, `mean_avoided_km2`, `cvar80_new_burned_cells`, `travel_m`, `mean_failure_risk`, `violations`, `objective`.
- `rejection_diagnostics`: per-unit audit showing `reachable_cells`, `threatened_reachable_cells`, `rejected_late_cells`, `timely_feasible_cells`, `selected_candidates`, and `status` (`eligible`, `unavailable`, or `no_timely_threatened_target`).
- `unit_states_after`: persistent `U1`–`U6` states (`current_cell`, `remaining_capacity`, `cooldown_remaining_ticks`, `treated_cells`, `travel_m`, `assigned_target`, `tasks_completed`).

## UI Labelling & Safety Rules

1. **Counterfactual vs Observed:** Render simulated avoided area (`mean_avoided_km2`) and `cvar80_new_burned_cells` as **model-based counterfactual estimates**, never as observed wildfire outcomes.
2. **Rejection Transparency:** Surface `rejected_late_cells` and `status: "no_timely_threatened_target"` so judges see why distant corner units remain idle rather than being sent on late no-op trips.
3. **Official Fleet Disclosure:** Display the fixed 6-unit (`U1`–`U6`) capacities and cooldowns and note that this is a synthetic research benchmark (not operational firefighting guidance).
