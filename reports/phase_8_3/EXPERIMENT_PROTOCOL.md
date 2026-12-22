# Phase 8.3 Experiment Protocol (Preregistered Prior to Final Evaluation)

**Protocol ID:** `fireline_phase_8_3_v1`  
**Branch:** `research/phase-8-3-predictive-contain`  
**Frozen Base Commit:** `0b140f7` (`feat/phase-8.2-heterogeneous-containment`)  
**Frozen Archives (untouched):**
- `releases/phase52_v4.zip` (`5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346`)
- `releases/fireline_phase6_integration.zip` (`50d53f0f25c70fc92a735cf900d5fd68565d44be6d38cce6cd15c07c2b1be0c8`)
- `releases/phase3_v1.zip` (`5ef7eb4b232168fa0734205ec364bc889f081111a33619c6c120bbcdb06b2dcf`)

## 1. Dataset Boundaries & Prior Exposure Audit

- **Locked 2024 holdout:** Strictly untouched (`0` files opened, `0` IDs in manifest).
- **Phase 8.1 D20 cohort (`reports/phase_8_1/contain_panel_2014.csv`):** Strictly excluded from planning development, parameter calibration, candidate tuning, and benchmark selection (`0` overlap verified programmatically).
- **Authorized development cohort (`reports/phase_8_3/DATASET_AND_COHORT_MANIFEST.json`):**
  - **Synthetic panel (`n=14`):** All 14 predefined Phase 4/8.2 fixtures (`slow`, `wind`, `veer`, `clusters`, `limited`, `exhaustion`, `inaccessible`, `breach`, `assets`, `boundary`, `outage`, `infeasible`, `pocket`, `corridor`).
  - **Historical-input panel (`n=24`):** 4 Phase 4 named 2019 `train` wildfires + 10 randomly sampled (seed `2026`) remaining 2019 `train` wildfires + 10 randomly sampled (seed `2026`) 2023 `val` wildfires from `reports/phase_2_1/inputs.csv` (all SHA-256 verified against `artifacts/processed/compact_conus/historical/`).
  - **Exposure status:** Because 2019/2023 incidents were previously exposed during Phases 2.1, 3, and 5, this panel is strictly classified as a **controlled matched development benchmark** — NOT an independent held-out evaluation.
- **BurnMD 2019 retrospective assessment (`n=10` qualifying fires):** Used strictly offline for R10 (Gannon et al., 2020) held/breached/not-engaged/indeterminate line classification. Zero historical mitigation geometry is exposed to any planner.

## 2. Locked Objective & Optimizer Settings

All weights and budgets were locked in `fireline/contain/predictive.py` and `DATASET_AND_COHORT_MANIFEST.json` prior to executing `scripts/p83_benchmark.py`:

| Parameter | Locked Value | Rationale |
|---|---:|---|
| `wb_new_burned` | `0.79` | Primary damage term: new burned cells over rollout / issue-time uncontrolled growth `ref_new_burned` |
| `wa_remaining_active` | `0.20` | Active burning cells at rollout end / `ref_active` (discourages postponing front growth) |
| `wc_dispatch_budget` | `0.005` | Resource tie-breaker (dispatch ticks used); prevented from dominating 1-cell fire savings on large fires |
| `wr_travel_consumption` | `0.005` | Equal average of normalized travel distance and material consumption (tie-breaker) |
| `penalty_fire_contact` | `5.0` | Hard safety separation penalizing simulated active-fire contact |
| `penalty_boundary_escape` | `0.5` | Boundary crossing penalty |
| `robust_worst_weight` | `0.25` | `J(pi) = E[L] + 0.25 * max_omega L` across 3-scenario hand-designed weather ensemble |
| `top_k_cells` | `48` | Expanded perimeter shortlist (vs legacy `top=18`) |
| `max_candidates` | `7` | Bounded deduplicated candidate schedules including `rolling_baseline` |
| `rollout_horizon_ticks` | `18` | 3 simulation hours (captures delayed crew/dozer line construction and water/retardant decay) |
| `wall_time_cap_s` | `0.75` | Per-replanning cycle wall-clock cap with best-so-far verified fallback |
| `continuation_policy` | `"commit_only"` | Pure marginal causal rollout of committed candidate actions (eliminates confounding from `t+6` heuristic rescue of `hold_idle` and accelerates rollouts ~3×) |
| `simulation_seed` | `2026` | Shared deterministic seed across every matched comparison |

## 3. Matched Benchmark Matrix

- **Track A (`A_matched_legacy`, 38 cases × 7 policies = 266 episodes):** Identical legacy 5-unit fleet, depot, terrain, weather, Phase 2.1 `aniso` engine, 72 ticks (12 h). Policies: `none`, `physics_only`, `rolling` (legacy default `both` AI), `scheduler_v1`, `predictive_rollout_no_react`, `predictive_rollout_v1`, `predictive_robust_v1`.
- **Track A MCTS subset (`A_mcts_subset`, 14 synth + 4 named 2019 = 18 episodes):** True UCT-based `predictive_mcts_v1` (selection, expansion, simulation, backpropagation).
- **Track B (`B_logistics_ablation`, 14 synth + 8 hist × 3 configs × 2 policies):** Separates (L1) realistic logistics constraints without extra stock, (L2) mobile `water_tender` with **budget-neutral** water pool split, and (L3) mobile `water_tender` with **+12,000 L extra mobile reserve** (explicitly labeled as resource-quantity increase).
- **Track C (`C_weather_stress`, 10 cases × 4 policies):** Unannounced `+30%` wind speed, `+30°` veer, `−2%` 1-h moisture at tick 24 (unobserved by planners prior to tick 24).
- **Track D (`D_sensitivity`, 6 cases × 3 strength multipliers × 2 policies):** `0.6x` / `1.0x` / `1.3x` water/retardant strength & ±1 tick control-line work duration.

## 4. Promotion Gate (Prespecified)

Promote an experimental planner over frozen default `both` ONLY if ALL conditions hold on the 24-incident historical-input cohort:
1. Mean newly burned area reduction vs `rolling` ≥ `0.015 km²` (and 95% paired bootstrap CI excludes `0` or strong win rate).
2. Mean fire-contact violations do NOT increase (`Δ <= 0.0`).
3. Mean replanning latency ≤ `2.0 s / cycle`.
4. 100% resource conservation verification (`conservation_ok == 1`).
5. Zero holdout/future-weather leakage.
6. Note: Because this cohort is 2019/2023 development data (not 2024 holdout), passing triggers **CONDITIONAL GO** as an opt-in experimental mode — production default `both` remains frozen until authorized independent evaluation.
