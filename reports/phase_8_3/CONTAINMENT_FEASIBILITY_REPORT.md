# Phase 8.3 Containment Feasibility Intelligence Report

## 1. Methodology (`fireline/contain/feasibility.py`)

`assess_feasibility()` produces a conservative screening classification (`FeasibilityStatus`) over the remaining simulation horizon using:

- Optimistic per-resource service budget `T_service[i]` (capped by mobilization, minimum safe travel, endurance, and remaining dispatch budget).
- Separate accounting of **permanent line capacity** (`L_capacity` in meters, 100 m cell-equivalents) versus **temporary water/retardant doses** (never conflating wet drops with permanent containment lines).
- Zero-denominator-protected `capacity_ratio = L_capacity / L_required`.
- 4-connected BFS enclosure reachability diagnostic (consistent with the CA's conservative supercover).
- Explicit separation between `is_certified_infeasible` (proven zero units or zero reachable perimeter) and bounded search/timeout states (`no_feasible_plan_found_within_candidate_set`, `solver_or_search_time_limit`).
- `strict_containment_claimed` is **always `False`** in screening outputs.

## 2. Classification Distribution (Track A `predictive_rollout_v1`, End-of-Episode `t=72`)

| Cohort | Feasibility Classification | Count |
|---|---|---:|
| Historical 2019/2023 (`n=24`) | `resource_constrained` | **24 / 24 (100%)** |
| Synthetic (`n=14`) | `resource_constrained` | 10 / 14 |
| Synthetic (`n=14`) | `candidate_plan_feasible_under_model_assumptions` | 2 / 14 |
| Synthetic (`n=14`) | `accessibility_constrained` | 1 / 14 (`infeasible`) |
| Synthetic (`n=14`) | `time_constrained` | 1 / 14 (`boundary`) |

**Diagnostic nuance:** At episode end (`sim.now == 72`), `horizon_remaining_ticks == 0`, so `capacity_ratio == 0.0` reflects zero remaining horizon ticks on uncontained fires. Screening is intended to be called *during* planning (`t < 72`, as exposed by `GET /api/v1/contain/diagnostics/{scenario_id}`).

## 3. Verified Strict Confirmed Containments (Track A, `settled()` × 3 ticks)

Strict containment definition was **NOT** relaxed. In contrast to **`0 / 14`** for all legacy baselines (`none`, `physics_only`, `rolling`), Phase 8.3 achieved genuine strict confirmed containment on synthetic positive controls:

| Scenario | `scheduler_v1` | `predictive_rollout_no_react` | `predictive_rollout_v1` | `predictive_robust_v1` |
|---|---|---|---|---|
| `wind` | — | — | — | **Contained @ 500 min** (`0.04 km²`) |
| `limited` | — | **Contained @ 680 min** (`0.02 km²`) | **Contained @ 680 min** (`0.02 km²`) | **Contained @ 680 min** (`0.02 km²`) |
| `pocket` | **Contained @ 140 min** (`0.01 km²`) | **Contained @ 200 min** (`0.01 km²`) | **Contained @ 200 min** (`0.01 km²`) | **Contained @ 200 min** (`0.01 km²`) |
| `corridor` | **Contained @ 500 min** (`0.01 km²`) | **Contained @ 300 min** (`0.01 km²`) | **Contained @ 300 min** (`0.01 km²`) | **Contained @ 300 min** (`0.01 km²`) |
| **Synthetic Total** | **2 / 14 (14.3%)** | **3 / 14 (21.4%)** | **3 / 14 (21.4%)** | **4 / 14 (28.6%)** |
| **Historical Total** | **0 / 24 (0.0%)** | **0 / 24 (0.0%)** | **0 / 24 (0.0%)** | **0 / 24 (0.0%)** |

All 24 historical 2019/2023 wildfires (`mean no-intervention = 2.68 km²`) remain genuinely resource-insufficient under a 5-unit synthetic fleet over 12 hours; `feasibility.py` accurately flags them rather than claiming unrealistic containment.
