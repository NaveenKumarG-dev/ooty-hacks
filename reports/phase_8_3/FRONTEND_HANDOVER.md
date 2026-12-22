# Phase 8.3 Frontend & Backend Handover

## 1. Zero Breaking Changes

- Production defaults remain **frozen**: `prevent = "within_grid_rank_v1"`, `react = "logistic+guided_net"` (`phase3_v1`), `physics = "anisotropic_ca"` (Phase 2.1), `contain = "both"` (rolling MILP), `weather = "issue_persistence"`.
- Existing `/api/v1/contain/plans/{scenario_id}` response stays **strictly compliant** with `integration/contracts/contain_v1_1.schema.json` (`additionalProperties: false`).
- WebSocket `/api/v1/ws/simulations/{session_id}` frame format is **unchanged** and tested against experimental sessions (`tests/test_phase83_api.py`).

## 2. Opt-In Experimental Planner Modes

Pass any of the following optional `policy` values to `POST /api/v1/simulations`:

- `scheduler_v1` — expanded `top=48` half-life/anchor/downstream constrained MILP scheduler (no forward rollout).
- `predictive_rollout_no_react` — bounded simulation-based lookahead optimizer (`commit_only` 18-tick CA rollouts, REACT disabled).
- `predictive_rollout_v1` — bounded simulation-based lookahead optimizer with frozen issue-time `phase3_v1` REACT candidate generation.
- `predictive_robust_v1` — non-anticipative 3-scenario weather-ensemble optimizer minimizing `mean + 0.25 * worst` loss.
- `predictive_mcts_v1` — true UCT-based Monte Carlo Tree Search (selection, expansion, simulation, backpropagation).

## 3. New Read-Only Additive Diagnostics Endpoint

`GET /api/v1/contain/diagnostics/{scenario_id}?session_id={session_id}`

Clearly separates **predicted rollout metrics** from **observed realized simulation outcomes**, and exposes resource category, explicit lifecycle state, current assignment, remaining payload, replenishment status, provenance, feasibility screening classification, candidate evaluation summary, solver status, and fallback reason.

### Example JSON Response

```json
{
  "contract_extension": "phase_8_3_diagnostics_v1",
  "session_id": "sim-example",
  "scenario_id": "firefighting_intervention",
  "planner_mode": "predictive_rollout_v1",
  "solver_status": "completed",
  "fallback_reason": null,
  "feasibility": {
    "status": "resource_constrained",
    "horizon_remaining_ticks": 12,
    "estimated_required_line_m": 2400.0,
    "optimistic_line_capacity_m": 800.0,
    "capacity_ratio": 0.3333,
    "optimistic_water_doses": 6,
    "optimistic_retardant_doses": 2,
    "reachable_front_cells": 20,
    "unreachable_front_cells": 4,
    "predicted_perimeter_cells": 24,
    "active_front_cells": 18,
    "boundary_exposed": false,
    "closure_possible_in_screening": false,
    "is_certified_infeasible": false,
    "strict_containment_claimed": false,
    "per_resource_service_budget_ticks": {"hand_crew-1": 8, "dozer-1": 9},
    "notes": ["Optimistic screening diagnostic only; capacity_ratio >= 1 does NOT establish strict containment."]
  },
  "predicted_rollout_summary": {
    "selected_candidate": "head_intercept",
    "predicted_objective": 0.412,
    "predicted_window_new_burned_km2": 0.08,
    "candidates_evaluated": 7,
    "candidates_generated": 7,
    "elapsed_ms": 142.3
  },
  "candidate_evaluation_summary": [
    {"candidate": "rolling_baseline", "status": "optimal", "tasks": 4, "expected_loss": 0.489, "worst_loss": 0.489, "objective": 0.489, "nominal_new_burned_km2": 0.11, "nominal_violations": 0.0},
    {"candidate": "head_intercept", "status": "optimal", "tasks": 4, "expected_loss": 0.412, "worst_loss": 0.412, "objective": 0.412, "nominal_new_burned_km2": 0.08, "nominal_violations": 0.0}
  ],
  "observed_simulation_outcome": {
    "step_index": 6,
    "burned_km2": 0.14,
    "new_km2": 0.11,
    "avoided_km2": 0.09,
    "contained": false,
    "violations": 0
  },
  "agents": [
    {
      "agent_id": "air_tanker-1",
      "resource_category": "aerial",
      "resource_kind": "air_tanker",
      "lifecycle_state": "TRAVELLING",
      "current_assignment": {"task_id": "job-00001", "action": "retardant", "target": [32, 35], "purpose": "front"},
      "remaining_payload": 4000,
      "payload_capacity": 4000,
      "replenishment_status": "ready",
      "provenance": "Phase 4 SPECS + Phase 8.3 synthetic aviation assumption (no capacity inflation)"
    }
  ],
  "disclaimer": "Offline research simulation diagnostics only; predicted rollout metrics are distinct from realized simulation outcomes."
}
```

## 4. Existing `compare` Endpoint Compatibility

`GET /api/v1/simulations/compare?session_id={session_id}` remains **strictly unchanged** to satisfy Phase 6 `Compare.json` (`additionalProperties: false`). All additive Phase 8.3 fields (`feasibility`, `lifecycle_state`, `predicted_rollout_summary`, `observed_simulation_outcome`, `provenance`) live exclusively on `GET /api/v1/contain/diagnostics/{scenario_id}?session_id={session_id}`.

## 5. Recommended UI Wiring (Optional for Teammates)

- Keep default planner selector on `"both"` (labeled Production Default).
- Add experimental toggle listing `scheduler_v1`, `predictive_rollout_v1`, and `predictive_robust_v1` with badge `"Experimental — Research Only"`.
- Always render `predicted_rollout_summary.predicted_window_new_burned_km2` separately from `observed_simulation_outcome.new_km2`.
- Display `feasibility.status` and warn that `capacity_ratio` is a screening metric, not confirmed containment.
