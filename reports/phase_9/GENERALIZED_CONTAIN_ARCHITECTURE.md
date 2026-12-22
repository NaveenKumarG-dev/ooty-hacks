# Generalized CONTAIN Architecture (`fireline/contain/generalized.py`)

## Design Principle
Transfers every verified generic improvement from BLACKOUT Phase 2 into FIRELINE's core heterogeneous CONTAIN simulator (`fireline.contain.simulation.Simulation`) via `GeneralizedSimulation(Simulation)` — **without** altering legacy `Simulation` behavior, production defaults (`both` rolling MILP), or strict containment definitions.

## Three Execution Modes + Fallback

| Mode | Algorithm | Intended Use |
|---|---|---|
| `nearest_feasible` | Reachability + arrival-time filtered nearest front | Baseline |
| `generalized_fast` | Adaptive `6×6`-sector candidate pool (`pool_size=48–64`, removing `top=18` starvation) + `eta > completion + margin` filter + MILP | Real-time low-latency UI |
| `generalized_marginal` | Deduplicated portfolio (`hold_idle`, `fast_feas_milp`, `head_intercept`, `compact_cost`) evaluated via pure commit-only paired rollouts on unmodified Phase 2.1 CA (`λ_CVaR = 0.0` default!) | Offline/balanced decision support |
| `generalized_strategic` | Adds barrier-anchor closure (`distance_transform_edt` to non-burnable/firebreak cells) + multi-period bounded rollout cap (`0.55 s`) with deterministic fallback to greedy/idle | Strategic planning |

## Generalized Lifecycle Helper
`remaining_cooldown(completion_time, cooldown_duration, current_time) = max(0, completion_time + cooldown_duration - current_time)` ensures exact inter-checkpoint residual cooldown regardless of planning interval length.

## Heterogeneous Fleet Support
Supports all 6 verified resource categories (`hand_crew`, `dozer`, `engine`, `water_tender`, `helicopter`, `air_tanker`) through `Simulation` / `LogisticsSimulation`, **and** configures verbatim `U1`–`U6` constraints via `fireline/blackout/containment_v2.py` for BLACKOUT.
