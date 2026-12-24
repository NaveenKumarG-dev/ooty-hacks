# FIRELINE Phase 10.4 — CONTAIN Engine Capability Audit

**Milestone 10.4.1** · Branch: `feat/phase-10.4-interactive-contain` · Base: `6e633db` (wind arrow fix `2d5381c`)

## 1. Purpose

This audit catalogs all existing CONTAIN implementations, classifies each component as **frozen/protected**, **production-supported**, **reusable via adapter**, **experimental (opt-in)**, **deprecated**, or **missing integration**, and defines the exact capability matrix that constrains the Phase 10.4 interactive UI and API.

No existing scientific engine is duplicated, and no experimental optimizer is promoted to the production default.

## 2. Component Inventory & Classification

| Module / File | Role | Classification | Reuse Decision |
|---|---|---|---|
| [fireline/contain/units.py](file:///D:/ooty-hacks/fireline/contain/units.py) | Canonical 5-type fleet `SPECS`, `Spec`, `Agent`, `Task`, `State` | **Production-supported / Frozen base values** | Reuse verbatim (zero capacity inflation) |
| [fireline/contain/navigation.py](file:///D:/ooty-hacks/fireline/contain/navigation.py) | 4-connected terrain-aware Dijkstra `routes()`, `Terrain`, `move()` | **Production-supported** | Reuse verbatim |
| [fireline/contain/planning.py](file:///D:/ooty-hacks/fireline/contain/planning.py) | Candidate scoring `threat()`, `lookahead()`, `choose()`, `POLICIES` | **Production-supported** | Reuse verbatim |
| [fireline/contain/simulation.py](file:///D:/ooty-hacks/fireline/contain/simulation.py) | Closed-loop `Simulation`, `Settings`, `settled()`, inventory invariants | **Production-supported** | Reuse verbatim |
| [fireline/contain/contract.py](file:///D:/ooty-hacks/fireline/contain/contract.py) | Legacy v1/v1.1 envelope serialization (`response`, `agent_state`) | **Production-supported (legacy)** | Preserve unchanged for backward compatibility |
| [fireline/contain/scenarios.py](file:///D:/ooty-hacks/fireline/contain/scenarios.py) | 14 synthetic fixtures + 4 allow-listed 2019 historical cases | **Production-supported (fixtures)** | Reuse via adapter (clearly labelled synthetic) |
| [fireline/contain/feasibility.py](file:///D:/ooty-hacks/fireline/contain/feasibility.py) | Conservative screening `assess_feasibility()`, `FeasibilityReport` | **Reusable without modification** | Reuse directly in interactive analytics |
| [fireline/contain/capabilities.py](file:///D:/ooty-hacks/fireline/contain/capabilities.py) | Extended 6-type profiles (incl. `water_tender`), 9-state FSM, `Facility` | **Experimental / opt-in metadata** | Reuse metadata & provenance descriptions only; `water_tender` NOT promoted into core 5-unit default |
| [fireline/contain/logistics.py](file:///D:/ooty-hacks/fireline/contain/logistics.py) | `LogisticsSimulation`, finite facility bays, endurance, wind cutoffs | **Experimental / opt-in (Phase 8.3)** | Documented; not required for core Phase 4-compatible matched runs |
| [fireline/contain/predictive.py](file:///D:/ooty-hacks/fireline/contain/predictive.py) | `predictive_rollout_v1`, `predictive_robust_v1`, `predictive_mcts_v1`, `scheduler_v1` | **Experimental / opt-in (Phase 8.3)** | Not promoted (historical delta `−0.0050 km²` missed `−0.015 km²` gate) |
| [fireline/contain/generalized.py](file:///D:/ooty-hacks/fireline/contain/generalized.py) | `generalized_fast`, `generalized_marginal`, `generalized_strategic`, `remaining_cooldown()` | **Experimental / opt-in (Phase 9)** | Not promoted to production default |
| [fireline/contain/rl_env.py](file:///D:/ooty-hacks/fireline/contain/rl_env.py) | Phase 8.2 Gymnasium / Maskable PPO 4-action wrapper | **Deprecated / research archive** | Do NOT expose; mode-collapsed 168/168 (100%) to `rolling` |
| [fireline/react/environment.py](file:///D:/ooty-hacks/fireline/react/environment.py) | Authoritative `WildfireSimEnv` (64×64 @ 100 m, 10-min tick) | **Frozen & protected** | Reuse unmodified for BOTH uncontrolled and controlled branches |
| [fireline/react/interventions.py](file:///D:/ooty-hacks/fireline/react/interventions.py) | `InterventionBuffer` (`control_line`, `water`, `retardant`; `burnout` raises `NotImplementedError`) | **Frozen & protected** | Reuse unmodified |
| [fireline/predictive/inputs.py](file:///D:/ooty-hacks/fireline/predictive/inputs.py) | `engines(params)` returning `IsotropicCAModel`, `AnisotropicCAModel`, `RothermelTravelTimeModel` | **Frozen & protected** | Reuse `aniso` (default) & `grouped` |
| [fireline/blackout/containment_v2.py](file:///D:/ooty-hacks/fireline/blackout/containment_v2.py) | BLACKOUT fixed official U1–U6 planner | **Frozen & separate module** | Do NOT touch or mix with core CONTAIN fleet |
| [fireline/integration/pipeline.py](file:///D:/ooty-hacks/fireline/integration/pipeline.py) | Legacy synchronous `optimize()` & `Session` API | **Production-supported (legacy)** | Preserve unchanged for backward compatibility |
| [backend/app.py](file:///D:/ooty-hacks/backend/app.py) | FastAPI app + `/api/v1/contain/optimize` + WebSocket | **Production-supported** | Extend additively with `/api/v1/contain/interactive/*` |
| [frontend/src/main.jsx](file:///D:/ooty-hacks/frontend/src/main.jsx) | Existing static/minimal `Contain` widget | **Replaceable UI view** | Replace `#contain` view with `ContainWorkspace.jsx` |
| **Missing integration** | Handover importer, resource validator, dual-branch async runner, frame/overlay streaming, interactive map UI | **To build (Phase 10.4)** | Thin package `fireline/contain_interactive/` + `frontend/src/ContainWorkspace.jsx` |

## 3. Review of Prior Scientific Findings (Phases 4, 5.1, 8.3)

- **Phase 4 (`reports/phase_4/PHASE_4_CONSOLIDATED_REPORT.md`):** Rolling MILP reduced mean simulated burned area from `0.672` to `0.486 km²` (mean saving `0.187 km²`, 27.8% aggregate) across synthetic + 4 training historical cases, with `0` confirmed strict containments in 36 runs and `2` simulated unit contacts. Preferred research candidate: `rolling` (MILP with deterministic greedy fallback); simpler comparator: `hungarian`.
- **Phase 5.1 (`reports/phase_5_1/containment.md`):** Across 31 historical starts, `0 / 93` achieved strict containment. Minimum-cut analysis proved static geometric isolation infeasible on `20 / 30` fires under the 28-cell line inventory. Late arrival, temporary suppression decay (`water` 90 min half-life, `retardant` 240 min half-life), and narrow `top=18` shortlist limit effectiveness.
- **Phase 8.3 (`reports/phase_8_3/PHASE_8_3_CONSOLIDATED_REPORT.md`):** Replaced RL pilot (collapsed 168/168 to `rolling`) with training-free predictive optimization and conservative `feasibility.py` screening. Because historical delta vs `rolling` (`−0.0050 km²`) missed the preregistered `−0.015 km²` promotion gate, `rolling` remains the canonical production default.

Key invariants preserved into Phase 10.4:
1. Late arrival disqualifies infeasible tasks (`eta[p] > now + ticks + work + margin + 1 + cooldown`).
2. Travel time, service duration, cooldown ticks, and finite inventory are strictly enforced at every tick.
3. Uncontrolled baseline and controlled branch MUST share the identical physics engine (`aniso` or `grouped`). Learned REACT models (`logistic+guided_net`) cannot represent suppression effects and are NEVER compared directly against a physics-simulated controlled branch.
4. No claim of guaranteed containment unless `Simulation.contained` satisfies the strict 3-tick `settled()` condition (zero burning cells, zero in-flight outgoing edges, zero boundary contact).
5. Negative net avoided area (if an intervention ever yields a worse outcome) is preserved honestly and never clamped to zero.

## 4. Scientific Capability Matrix (Drives Frontend Controls)

### 4.1 Five Canonical Direct-Suppression Agent Types (`fireline.contain.units.SPECS`)

| Agent Type | Action | Speed (cells / 10 min) | Capacity | Dose / task | Work (ticks) | Cooldown (ticks) | Refill (ticks) | Slope Limit (°) | Aerial | Suppression Strength |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `hand_crew` | `control_line` | 2.0 | 6 cells | 1 cell | 3 | 1 | 2 | 42.0 | No | 1.0 (permanent firebreak) |
| `dozer` | `control_line` | 3.0 | 10 cells | 1 cell | 2 | 1 | 2 | 25.0 | No | 1.0 (permanent firebreak) |
| `engine` | `water` | 4.0 | 3,000 L | 1,000 L | 1 | 1 | 2 | 20.0 | No | +65.0 % moisture bonus (90 min half-life) |
| `helicopter` | `water` | 12.0 | 1,600 L | 800 L | 1 | 2 | 2 | 90.0 | Yes | +52.0 % moisture bonus (90 min half-life) |
| `air_tanker` | `retardant` | 20.0 | 4,000 L | 2,000 L | 1 | 3 | 2 | 90.0 | Yes | 0.91 damping (240 min half-life) |

> **BLACKOUT separation:** Core CONTAIN uses configurable fleets built from these 5 research profiles (plus depot reserves). BLACKOUT's fixed official U1–U6 constraints remain isolated in `fireline/blackout/`.
> **Note on `water_tender`:** Defined in Phase 8.3 experimental `capabilities.py` / `logistics.py` (`can_directly_suppress = False`). It is NOT included in the core 5-type production direct-suppression fleet.

### 4.2 Supported Strategy Matrix (`fireline.contain.planning.POLICIES`)

| Strategy ID | Status | Description |
|---|---|---|
| `rolling` | **Default (production)** | Receding-horizon binary MILP (SciPy HiGHS, 0.3 s cap, greedy fallback) with arrival-slack overlap bonus and entropy discount `α = 0.85`. |
| `milp` | Production-supported | Binary MILP maximizing utility subject to agent, cell, and tick-budget constraints. |
| `hungarian` | Production-supported | Rectangular `linear_sum_assignment` with idle columns followed by budget filter. |
| `greedy` | Production-supported | Descending feasible utility respecting agent, target, and budget exclusivity. |
| `static` | Production-supported | Frozen initial ranking; ignores travel in priority order (still enforces safety & stock). |
| `physics_only` | Production-supported | Greedy with REACT/PREVENT ranking signals disabled (physics ETA + front + assets only). |
| `nearest` | Production-supported | Greedy minimizing `travel + work + cooldown` within the ranked shortlist. |
| `none` | Production-supported | Uncontrolled baseline (zero agents dispatched). |

### 4.3 Domain, Timing & Physics Matrix

| Dimension | Supported Values | Notes |
|---|---|---|
| Spatial grid | `64 × 64` cells @ `100 m` (`40.96 km²`) | Required by `Simulation` and `WildfireSimEnv` |
| CRS | `EPSG:5070` (historical) or window projected CRS (e.g., `EPSG:32610` satellite) | Warped to north-up `EPSG:3857` for Leaflet display |
| Time step | `10 min` (`time_step_min = 10`) | Fixed canonical discrete tick |
| Simulation horizon | `6` to `144` ticks (`1 h` to `24 h`, default `72` ticks = `12 h`) | Bounded for interactive responsiveness |
| Replanning interval | `interval = 6` ticks (`60 min`) or mean wind change | Configurable `1..24` ticks in advanced settings |
| Lookahead preview | `preview = 18` ticks (`180 min`) | Constant current-weather hold on private copy |
| Propagation engines | `aniso` (`AnisotropicCAModel`, default), `grouped` (`RothermelTravelTimeModel`) | Parameters loaded verbatim from `reports/phase_3/training.json` |
| Intervention types | `control_line`, `water`, `retardant` | `burnout` NOT supported (`NotImplementedError`) |
| Replenishment | Single unit-base refill when depot reserve ≥ dose (`refill_ticks = 2`) | Conserved mass balance checked every step |
| Navigation | 4-connected orthogonal Dijkstra; `roads_only` flag available; no aerial terrain block | Strict `eta > now + ticks + margin` safety margin |
| Weather forcing | Constant issue-time `WeatherState` (causal persistence) | Future weather never passed to optimizer |
| Uncertainty | Single deterministic trajectory (`stochastic_sigma = 0.0`); feasibility screening notes optimistic bounds | No calibrated operational confidence interval claimed |
| Initial fire state | Historical `observed_initial_state` (`farea`), satellite `active_fire_lower_bound_proxy`, simulated `+Xh` forecast frame, or synthetic ignition | Cumulative masks cannot be assumed 100% actively burning; limitation explicitly surfaced |
| Locked holdout | `2024` PyroStack holdout strictly excluded | Enforced by allow-list |

## 5. Minimal Existing-File Extension Identified

`HistoricalReactService` stores handover arrays internally in `self._handovers` without a typed public getter (unlike `SatelliteReactService.get_handover_context`). We will add a minimal read-only `HistoricalContainHandoverContext` dataclass and `get_handover_context(handover_id, owner)` accessor to `fireline/react_historical/service.py` so CONTAIN never accesses private handover dictionaries.
