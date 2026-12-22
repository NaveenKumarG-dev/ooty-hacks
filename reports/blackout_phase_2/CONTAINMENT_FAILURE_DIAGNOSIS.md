# Containment Failure Diagnosis — Root Causes of Phase 1 Performance

## Summary Verdict (Gate 1)

Phase 1's negligible avoided area (`0.17–0.92` cells vs `1,285.58` new burned cells) was caused by **both severe optimizer defects AND fundamental physical resource constraints**. The simulator did **not** silently drop barrier effects, and unit positions/capacities **did** persist properly across checkpoints.

## Ranked Root Causes

### 1. Optimizer Defect (Primary Software Cause): Zero Arrival-Time Feasibility Filtering
- `_eligible_targets()` ranked cells by `1.5 * new_affected_6 + 1.0 * new_affected_3 + 0.3 * uncertainty_new6_std` with **no check of `P(T_fire_arrival > T_completion)`**.
- Cells with the highest `new_affected_3` are already burning or ~1 step from burning. Because travel + service takes `3–6` ticks (`30–60 min`), units systematically arrived **too late**:
  - `rolling_milp_fixed6`: **90.8%** mean probability that target was already burning before arrival (**12 / 14 tasks saved `0.000` cells**!).
  - `predictive_uncertainty_aware`: **82.1%** already burning (`5 / 13` zero-value).
  - `predictive_single_state`: **76.8%** already burning (`2 / 7` zero-value) — explaining why it accidentally outperformed the other two.
- Moreover, the fixed `top_k=36` shortlist excluded reachable slightly-further-ahead cells (2–4 cells ahead of the head fire) where units **could** arrive ahead of the flame front, leaving `10–18` unit-checkpoint slots idle.

### 2. Lifecycle Defect (Verified Bug): Cooldown Over-Charging Across Checkpoints
- In `fireline/blackout/containment_adapter.py`, `nu.cooldown_remaining_ticks = int(ceil(u.cooldown_min / 10.0))` unconditionally reset every treated unit to its **full** cooldown at the start of the next checkpoint window, ignoring both:
  1. Time elapsed between completion tick `arr_tick` and the end of the 6-tick window (over-charging `U6@18, U1@42, U3@42, U6@42, U2@54, U5@54` by 1–2 ticks!).
  2. The **60-minute gap (`6` ticks)** between checkpoints (`18 → 30 → 42 → 54 → 66` are `12` ticks apart, not `6`), meaning true residual cooldown at the next checkpoint is `max(0, arr_tick + cd_ticks - 12) = 0` for all 14 tasks!
- Each unit was also restricted to **at most 1 treatment per checkpoint**, capping max fleet usage at `30/59` cells across 5 checkpoints even when `U4` (`cd=25 min`) could finish multiple tasks over a 12-tick inter-checkpoint interval.

### 3. Spatial/Objective Defect: Local Threat Score vs Marginal Counterfactual Value
- Phase 1 selected among only 4 heuristic score variants rather than computing per-cell / multi-unit **counterfactual spread reduction** `ΔA(π)` and never anchored barriers to natural non-burnable rock pinch points (`206` rock cells) or contiguous downwind arcs.
- On an 8-neighbor CA, an isolated single-cell dot in open fuel is bypassed diagonally by neighboring burning cells; multi-cell coordinated barriers or strategic flank/pinch placement are required for downstream leverage.

### 4. Timing Semantics Audit
- In `_simulate_plan_rollout()`, fire advances at step `t`, then completed barriers at `arr_tick == t` are applied only to still-unaffected cells (`ages == 0`). This is **strictly causal** (no retroactive blocking) and preserves valid mechanics — it is **not** a bug, though it makes late-arrival targeting fatal.
- Common random numbers (`rng.random((1, 64, 64))`) inside `_simulate_plan_rollout()` draw identical random tensors regardless of `eff_burnable`, so paired counterfactual comparisons are valid.
- However, planning used static wind `weather.history[cutoff_step]` instead of `weather.forecast[cutoff_step + h]`.

### 5. Fundamental Physical Constraint: Fixed 6-Unit Fleet Scale
- Evaluated quantitatively in Gate 2 (`RESOURCE_FEASIBILITY_REPORT.md`): even fixing ALL optimizer & cooldown defects, `U1`–`U6` (`59` total cells across the entire episode, starting at map corners `2–5` ticks away) face `~1,285` cumulative newly burned cells across the 5 checkpoints (`2,750` total from `t=18` to `t=66`).
