"""Fixed 6-unit official BLACKOUT containment adapter & uncertainty-aware rollout optimizer.

Strictly preserves official constraints from `core_reference/resources.csv`:
- Exactly 6 units (U1..U6) at their official start cells.
- Exact speeds (m/min), capacities (cells), and conservative ceil(cooldown_min/10) ticks.
- Zero extra units, zero replenishment facilities, zero speed/capacity inflation.
- Continuous persistent resource state across sequential checkpoints.
- Strictly separates hypothetical containment simulations from blind forecast targets!
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

from .config import GRID_H, GRID_W, HORIZON_2, NEIGHBORS_8, cell_id_to_rc, rc_to_cell_id
from .forecasting import BlackoutForecast, _step_ensemble_noisy_or
from .terrain import TerrainGrid
from .transition_model import TransitionModelArtifact


@dataclass
class BlackoutUnit:
    unit_id: str
    start_cell: str
    pos: tuple[int, int]
    speed_m_per_min: float
    capacity_cells: int
    remaining_capacity: int
    cooldown_min: int
    cooldown_remaining_ticks: int = 0
    treated_cells: int = 0
    travel_m: float = 0.0
    assigned_target: tuple[int, int] | None = None
    tasks_completed: int = 0
    busy_ticks: int = 0

    def clone(self) -> "BlackoutUnit":
        return BlackoutUnit(
            unit_id=self.unit_id,
            start_cell=self.start_cell,
            pos=self.pos,
            speed_m_per_min=self.speed_m_per_min,
            capacity_cells=self.capacity_cells,
            remaining_capacity=self.remaining_capacity,
            cooldown_min=self.cooldown_min,
            cooldown_remaining_ticks=self.cooldown_remaining_ticks,
            treated_cells=self.treated_cells,
            travel_m=self.travel_m,
            assigned_target=self.assigned_target,
            tasks_completed=self.tasks_completed,
            busy_ticks=self.busy_ticks,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "start_cell": self.start_cell,
            "current_cell": rc_to_cell_id(*self.pos),
            "row": int(self.pos[0]),
            "col": int(self.pos[1]),
            "speed_m_per_min": float(self.speed_m_per_min),
            "capacity_cells": int(self.capacity_cells),
            "remaining_capacity": int(self.remaining_capacity),
            "cooldown_min": int(self.cooldown_min),
            "cooldown_remaining_ticks": int(self.cooldown_remaining_ticks),
            "treated_cells": int(self.treated_cells),
            "travel_m": float(self.travel_m),
            "assigned_target": None if self.assigned_target is None else rc_to_cell_id(*self.assigned_target),
            "tasks_completed": int(self.tasks_completed),
        }


def load_official_resources(resources_csv: pd.DataFrame) -> list[BlackoutUnit]:
    """Load and verify the 6 mandatory official firefighting units verbatim."""
    units: list[BlackoutUnit] = []
    for row in resources_csv.itertuples(index=False):
        rc = cell_id_to_rc(str(row.start_cell))
        cap = int(row.capacity_cells)
        spd = float(row.speed_m_per_min)
        cd = int(row.cooldown_min)
        if spd <= 0 or cap < 0 or cd < 0:
            raise ValueError(f"Invalid official resource spec: {row}")
        units.append(
            BlackoutUnit(
                unit_id=str(row.unit_id),
                start_cell=str(row.start_cell),
                pos=rc,
                speed_m_per_min=spd,
                capacity_cells=cap,
                remaining_capacity=cap,
                cooldown_min=cd,
            )
        )
    if len(units) != 6:
        raise ValueError(f"Expected exactly 6 official units, got {len(units)}")
    return units


def _travel_ticks(src: tuple[int, int], dst: tuple[int, int], speed_m_per_min: float) -> tuple[int, float]:
    dist_m = 100.0 * (abs(dst[0] - src[0]) + abs(dst[1] - src[1]))  # Manhattan grid route
    ticks = int(ceil(dist_m / max(1e-6, speed_m_per_min * 10.0)))
    return ticks, dist_m


def _eligible_targets(forecast: BlackoutForecast, terrain: TerrainGrid, top_k: int = 36) -> list[tuple[int, int]]:
    """Rank unburned burnable cells most at risk of near-term spread (strictly from forecast)."""
    score = (
        1.5 * forecast.new_affected_6
        + 1.0 * forecast.new_affected_3
        + 0.3 * forecast.uncertainty_new6_std
    )
    score = np.where(terrain.burnable & (forecast.affected_now < 0.75), score, 0.0)
    flat = np.argsort(-score.ravel(), kind="stable")[:top_k]
    out: list[tuple[int, int]] = []
    for idx in flat:
        if score.flat[idx] > 1e-4:
            out.append(divmod(int(idx), GRID_W))
    return out


def _solve_assignment_milp(
    units: list[BlackoutUnit],
    targets: list[tuple[int, int]],
    cell_score: np.ndarray,
    horizon_ticks: int = HORIZON_2,
) -> dict[str, tuple[int, int]]:
    """Hard-constrained MILP assignment (respects capacity, cooldown, travel feasibility, exclusivity)."""
    options: list[tuple[int, int, float]] = []
    for ui, u in enumerate(units):
        if u.remaining_capacity <= 0 or u.cooldown_remaining_ticks >= horizon_ticks:
            continue
        for ti, tgt in enumerate(targets):
            tt, _ = _travel_ticks(u.pos, tgt, u.speed_m_per_min)
            if u.cooldown_remaining_ticks + tt + 1 <= horizon_ticks:
                val = float(cell_score[tgt]) / (1.0 + 0.15 * (u.cooldown_remaining_ticks + tt))
                if val > 0:
                    options.append((ui, ti, val))
    if not options:
        return {}
    n_u, n_t = len(units), len(targets)
    A = np.zeros((n_u + n_t, len(options)), dtype=np.float64)
    c = np.zeros(len(options), dtype=np.float64)
    for k, (ui, ti, val) in enumerate(options):
        A[ui, k] = 1.0
        A[n_u + ti, k] = 1.0
        c[k] = -val
    res = milp(c, integrality=1, bounds=Bounds(0, 1), constraints=LinearConstraint(A, 0, 1), options={"time_limit": 0.1})
    assigned: dict[str, tuple[int, int]] = {}
    if res.success and res.x is not None:
        for k, x in enumerate(res.x):
            if x > 0.5:
                ui, ti, _ = options[k]
                assigned[units[ui].unit_id] = targets[ti]
    return assigned


def _simulate_plan_rollout(
    assignments: dict[str, tuple[int, int]],
    units: list[BlackoutUnit],
    init_ages: np.ndarray,  # (K, 64, 64)
    edge_probs: np.ndarray,  # (8, 64, 64)
    burn_duration: int,
    burnable: np.ndarray,
    rng: np.random.Generator,
    horizon_ticks: int = HORIZON_2,
) -> tuple[np.ndarray, float, int]:
    """Simulate fixed-unit barrier placement over `horizon_ticks` across `K` plausible states."""
    K = init_ages.shape[0]
    ages = init_ages.copy()
    start_aff = (ages >= 1).sum(axis=(1, 2)).astype(np.float64)
    # Schedule arrival ticks for each assigned unit (barrier placed at end of arrival tick).
    arrivals: dict[int, list[tuple[int, int]]] = {}
    total_travel_m = 0.0
    treated_count = 0
    for u in units:
        tgt = assignments.get(u.unit_id)
        if tgt is None or u.remaining_capacity <= 0:
            continue
        tt, dm = _travel_ticks(u.pos, tgt, u.speed_m_per_min)
        arr_tick = u.cooldown_remaining_ticks + tt + 1
        if arr_tick <= horizon_ticks:
            arrivals.setdefault(arr_tick, []).append(tgt)
            total_travel_m += dm
            treated_count += 1

    eff_burnable = np.broadcast_to(burnable, (K, GRID_H, GRID_W)).copy()
    for step in range(1, horizon_ticks + 1):
        # Advance fire first (causal: work completed at step cannot retroactively alter step).
        next_ages = np.empty_like(ages)
        for m in range(K):
            next_ages[m] = _step_ensemble_noisy_or(ages[m : m + 1], edge_probs, burn_duration, eff_burnable[m], rng)[0]
        ages = next_ages
        # Apply completed unit barrier placements only on still-unaffected cells.
        for r, c in arrivals.get(step, ()):
            eff_burnable[:, r, c] = np.where(ages[:, r, c] == 0, False, eff_burnable[:, r, c])

    new_burned = (ages >= 1).sum(axis=(1, 2)).astype(np.float64) - start_aff
    return new_burned, total_travel_m, treated_count


def _sample_states_from_posterior(
    state_probs: np.ndarray,
    burnable: np.ndarray,
    k_states: int,
    seed: int,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    cdf = np.cumsum(state_probs, axis=0)
    cdf[-1] = 1.0
    u = rng.random((k_states, GRID_H, GRID_W))
    ages = np.zeros((k_states, GRID_H, GRID_W), dtype=np.int16)
    for st in range(1, state_probs.shape[0]):
        ages += (u >= cdf[st - 1][None, :, :]).astype(np.int16)
    ages[:, ~burnable] = 0
    return ages


def plan_blackout_containment(
    forecast: BlackoutForecast,
    state_probs: np.ndarray,
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    u_grid: np.ndarray,
    v_grid: np.ndarray,
    units: list[BlackoutUnit],
    *,
    policy: str = "predictive_uncertainty_aware",
    burn_duration: int = 6,
    rate_scale: float = 1.0,
    n_eval_states: int = 8,
    lambda_risk: float = 0.25,
    lambda_cost: float = 0.02,
    seed: int = 2026,
) -> dict[str, Any]:
    """Select hard-constrained fixed-6-unit actions for one checkpoint (does not mutate `units`)."""
    t0 = perf_counter()
    edge_probs = np.clip(transition_model.predict_edge_matrix(terrain, u_grid, v_grid) * rate_scale, 0.0, 0.999999)
    targets = _eligible_targets(forecast, terrain, top_k=36)

    # Candidate 0: Rolling MILP baseline on expected near-term spread.
    cand_scores = {
        "rolling_expected": forecast.new_affected_6 + 0.5 * forecast.new_affected_3,
        "head_30min": 2.0 * forecast.new_affected_3 + 0.5 * forecast.new_affected_6,
        "risk_hedged": forecast.new_affected_6 + 0.8 * forecast.uncertainty_new6_std,
        "flank_high_fuel": (forecast.new_affected_6 + 0.4 * forecast.new_affected_3) * (0.5 + terrain.fuel_density),
    }

    assignments_map: dict[str, dict[str, tuple[int, int]]] = {}
    if policy == "none" or not targets:
        chosen_name = "none"
        chosen_assign: dict[str, tuple[int, int]] = {}
        eval_summary = []
    elif policy == "rolling_milp_fixed6":
        chosen_name = "rolling_expected"
        chosen_assign = _solve_assignment_milp(units, targets, cand_scores["rolling_expected"])
        assignments_map[chosen_name] = chosen_assign
        eval_summary = [{"candidate": chosen_name, "tasks": len(chosen_assign)}]
    else:
        seen: set[tuple[tuple[str, tuple[int, int]], ...]] = set()
        for cname, sc in cand_scores.items():
            a = _solve_assignment_milp(units, targets, sc)
            sig = tuple(sorted(a.items()))
            if sig not in seen:
                seen.add(sig)
                assignments_map[cname] = a
        if tuple() not in seen:
            assignments_map["hold_idle"] = {}

        # Choose single MAP/mean-like state vs K plausible posterior hidden states.
        if policy == "predictive_single_state":
            # Single representative state from posterior argmax/thresholded probabilities.
            ages = np.zeros((1, GRID_H, GRID_W), dtype=np.int16)
            ages[0] = np.argmax(state_probs, axis=0).astype(np.int16)
            ages[:, ~terrain.burnable] = 0
            eff_risk = 0.0
        elif policy == "predictive_uncertainty_aware":
            ages = _sample_states_from_posterior(state_probs, terrain.burnable, n_eval_states, seed + forecast.cutoff_step)
            eff_risk = lambda_risk
        else:
            raise ValueError(f"Unknown BLACKOUT containment policy: {policy!r}")

        eval_summary = []
        best_obj = float("inf")
        chosen_name = "hold_idle"
        chosen_assign = {}
        for cname, assign in assignments_map.items():
            nb, tm, tc = _simulate_plan_rollout(
                assign, units, ages, edge_probs, burn_duration, terrain.burnable, np.random.default_rng(seed + 17)
            )
            mean_nb = float(nb.mean())
            std_nb = float(nb.std())
            norm_cost = tm / max(1.0, 6.0 * 3000.0)
            obj = mean_nb + eff_risk * std_nb + lambda_cost * norm_cost
            eval_summary.append(
                {
                    "candidate": cname,
                    "tasks": int(len(assign)),
                    "expected_new_burned_cells": mean_nb,
                    "std_new_burned_cells": std_nb,
                    "travel_m": tm,
                    "objective": float(obj),
                }
            )
            if obj < best_obj - 1e-12:
                best_obj = obj
                chosen_name = cname
                chosen_assign = assign

    # Compute independent execution verification & updated persistent unit state copy.
    updated_units: list[BlackoutUnit] = []
    violations = 0
    for u in units:
        nu = u.clone()
        nu.assigned_target = None
        if nu.cooldown_remaining_ticks > 0:
            nu.cooldown_remaining_ticks = max(0, nu.cooldown_remaining_ticks - HORIZON_2)
        tgt = chosen_assign.get(u.unit_id)
        if tgt is not None:
            tt, dm = _travel_ticks(u.pos, tgt, u.speed_m_per_min)
            if not terrain.burnable[tgt] or u.remaining_capacity <= 0 or u.cooldown_remaining_ticks + tt + 1 > HORIZON_2:
                violations += 1
            else:
                nu.pos = tgt
                nu.travel_m += dm
                nu.remaining_capacity -= 1
                nu.treated_cells += 1
                nu.tasks_completed += 1
                nu.cooldown_remaining_ticks = int(ceil(u.cooldown_min / 10.0))
                nu.assigned_target = tgt
                nu.busy_ticks += tt + 1
        updated_units.append(nu)

    elapsed_ms = (perf_counter() - t0) * 1000.0
    return {
        "scenario_id": forecast.scenario_id,
        "cutoff_step": forecast.cutoff_step,
        "policy": policy,
        "selected_candidate": chosen_name,
        "assignments": {k: rc_to_cell_id(*v) for k, v in chosen_assign.items()},
        "candidate_evaluations": eval_summary,
        "constraint_violations": violations,
        "planning_latency_ms": float(elapsed_ms),
        "updated_units": updated_units,
        "unit_states_after": [u.to_dict() for u in updated_units],
    }


def evaluate_containment_sequence(
    forecasts: list[BlackoutForecast],
    assims: list[Any],
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    resources_df: pd.DataFrame,
    policies: tuple[str, ...] = ("none", "rolling_milp_fixed6", "predictive_single_state", "predictive_uncertainty_aware"),
    *,
    burn_duration: int = 6,
    rate_scale: float = 1.0,
    n_eval_worlds: int = 16,
    seed: int = 2026,
) -> dict[str, Any]:
    """Compare containment policies sequentially with persistent 6-unit state across checkpoints."""
    results: dict[str, Any] = {}
    for pol in policies:
        units = load_official_resources(resources_df)
        ckpt_logs = []
        tot_new = 0.0
        tot_viol = 0
        tot_lat = 0.0
        tot_treated = 0
        tot_travel = 0.0
        all_world_vars = []
        for fc, assim in zip(forecasts, assims):
            w = assim.weather.history[fc.cutoff_step]
            plan = plan_blackout_containment(
                fc, assim.state_probs, terrain, transition_model, w.u_grid, w.v_grid, units,
                policy=pol, burn_duration=burn_duration, rate_scale=rate_scale, seed=seed,
            )
            # Independently evaluate chosen assignment on `n_eval_worlds` shared posterior realizations!
            eval_ages = _sample_states_from_posterior(assim.state_probs, terrain.burnable, n_eval_worlds, seed + 500 + fc.cutoff_step)
            edge_probs = np.clip(transition_model.predict_edge_matrix(terrain, w.u_grid, w.v_grid) * rate_scale, 0.0, 0.999999)
            assign_rc = {k: cell_id_to_rc(v) for k, v in plan["assignments"].items()}
            nb, tm, tc = _simulate_plan_rollout(
                assign_rc, units, eval_ages, edge_probs, burn_duration, terrain.burnable, np.random.default_rng(seed + 900 + fc.cutoff_step)
            )
            tot_new += float(nb.mean())
            all_world_vars.append(float(nb.std()))
            tot_viol += int(plan["constraint_violations"])
            tot_lat += float(plan["planning_latency_ms"])
            tot_treated += tc
            tot_travel += tm
            ckpt_logs.append(
                {
                    "cutoff_step": fc.cutoff_step,
                    "selected_candidate": plan["selected_candidate"],
                    "assignments": plan["assignments"],
                    "eval_mean_new_burned_cells": float(nb.mean()),
                    "eval_std_new_burned_cells": float(nb.std()),
                    "travel_m": tm,
                    "treated_cells": tc,
                    "constraint_violations": int(plan["constraint_violations"]),
                    "latency_ms": float(plan["planning_latency_ms"]),
                    "units_after": plan["unit_states_after"],
                }
            )
            units = plan["updated_units"]

        total_cap = sum(int(u.capacity_cells) for u in units)
        results[pol] = {
            "sum_eval_mean_new_burned_cells": tot_new,
            "sum_eval_mean_new_burned_km2": tot_new * 0.01,
            "mean_outcome_std_cells": float(np.mean(all_world_vars)) if all_world_vars else 0.0,
            "total_treated_cells": tot_treated,
            "capacity_utilization_pct": 100.0 * tot_treated / max(1, total_cap),
            "total_travel_km": tot_travel / 1000.0,
            "total_constraint_violations": tot_viol,
            "mean_latency_ms": tot_lat / max(1, len(forecasts)),
            "checkpoints": ckpt_logs,
        }
    base_new = results.get("none", {}).get("sum_eval_mean_new_burned_cells", 0.0)
    for pol, d in results.items():
        d["simulated_cells_avoided"] = float(base_new - d["sum_eval_mean_new_burned_cells"])
        d["simulated_area_avoided_km2"] = float((base_new - d["sum_eval_mean_new_burned_cells"]) * 0.01)
    return results
