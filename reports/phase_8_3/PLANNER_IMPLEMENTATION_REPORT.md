# Phase 8.3 Planner Implementation Report

## 1. Modules Added (Production Defaults Preserved)

| File | Purpose | Production Default Impact |
|---|---|---|
| `fireline/contain/capabilities.py` | 6-category `ResourceProfile` registry, provenance, uncertainty bounds, 9-state `LifecycleState` FSM, synthetic `Facility` queues, `audit_conservation()` | None (`SPECS` untouched) |
| `fireline/contain/logistics.py` | `LogisticsSimulation(Simulation)` with mobilization delays, endurance/recovery, exclusive `airtanker_base`, bay queues, aerial wind limits, `SupportAgent` (`water_tender`) | None (legacy `Simulation` untouched) |
| `fireline/contain/feasibility.py` | Conservative `assess_feasibility()` with `T_service[i]`, `capacity_ratio`, BFS closure screening, certified vs search infeasibility separation | None |
| `fireline/contain/predictive.py` | `fast_clone_sim()`, `scheduler_v1`, `predictive_rollout_no_react`, `predictive_rollout_v1`, `predictive_robust_v1`, true UCT `predictive_mcts_v1` | None (`planning.POLICIES` untouched) |
| `fireline/integration/contracts.py` & `session.py` & `backend/app.py` | Opt-in `Policy` literals + `GET /api/v1/contain/diagnostics/{scenario_id}` | None (`Settings.contain == "both"`, `contain_v1_1` & `Compare` schemas untouched) |

## 2. Candidate Selection Diversity (Eliminating Phase 8.2 Mode Collapse)

Unlike Phase 8.2 (where RL selected `rolling` on **168 / 168 = 100%** of decisions), `predictive_rollout_v1` genuinely selected across **11 distinct candidate schedule families** via forward CA simulation evaluation:

- **Synthetic (`n=14`):** `rolling_baseline` (47), `head_intercept` (44), `hold_idle` (30), `scheduler_balanced` (8), `compact_cost` (7), `react_growth` (6), `react_disagreement` (3), `ils_swap` (3), `anchor_closure` (3), `asset_protect` (2).
- **Historical 2019/2023 (`n=24`):** `rolling_baseline` (66), `head_intercept` (62), `hold_idle` (51), `scheduler_balanced` (28), `compact_cost` (19), `ils_swap` (16), `anchor_closure` (14), `react_disagreement` (11), `downstream_cutoff` (10), `asset_protect` (6), `react_growth` (5).

## 3. Key Implementation Defects Found & Fixed During Development

1. **`hold_idle` budget-penalty dominance:** Normalizing `new_burned` by `valid_cells = 4096` let `wc * budget_used` outscore saving cells on small fires, and later `wc = 0.06` outscored saving 1–2 cells on large historical fires (`AZ3326`). Fixed by normalizing by uncontrolled rollout reference `(ref_new_burned, ref_active)` from the already-computed `eta` field and setting damage weights `(0.79, 0.20)` vs resource tie-breakers `(0.005, 0.005)`.
2. **`WITHDRAWING -> INTERVENING` illegal FSM transition:** Caught immediately by our strict FSM validator during smoke profiling when a withdrawing unit reached its reposition dwell cell. Fixed to remain in `WITHDRAWING`.
3. **Transfer recipient abort double-return:** Caught by static review before running Track B; removed redundant `a.stock += t.quantity` before calling `self.abort()`.
4. **Recursive rollout planning:** Prevented via explicit `_in_rollout` guard on cloned `PredictiveSimulation` / `PredictiveLogisticsSimulation` instances.
5. **`fast_clone_sim()` missing predictive metadata:** Copied `planner_mode`, `pred_cfg`, and empty diagnostic containers cleanly (caught by unit test).
6. **`water_tender` slope staging:** Placed tender on nearest ≤ `18°` terrain cell in `scripts/p83_benchmark.py` rather than reusing `hand_crew-1`'s ≤ `42°` staging cell.
7. **Eliminating `greedy` rescue confounding:** Switched rollout continuation to `commit_only` (pure marginal causal evaluation of committed actions), accelerating rollouts ~3–4× while eliminating artificial `hold_idle` inflation.

## 4. RL Extension Decision (Section 19)

Extended RL training (50k–100k steps × 3 seeds) was **DEFERRED** per Sections 4, 19, and 27 because:
- The training-free predictive optimizer already delivers strong verified improvements in 169–270 ms/replan without sample-complexity risk.
- With the December 24, 2026 competition deadline close, verified training-free predictive optimization, logistics conservation, and integration reliability take priority.
- `ContainmentPlannerEnv` from Phase 8.2 is fully preserved and unaffected.
