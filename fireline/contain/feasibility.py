"""Conservative containment feasibility screening over a bounded simulation horizon.

Implements Section 12 diagnostics:
- Optimistic per-resource service budget T_service[i].
- Separate permanent line capacity vs temporary wet/retardant dose capacity.
- Capacity ratio L_capacity / L_required (protected against zero denominator).
- Graph-based closure connectivity diagnostic (does NOT imply strict containment).
- Distinguishes certified infeasibility from bounded-search failure.
"""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from enum import StrEnum
from math import ceil
from typing import Any

import numpy as np

from .capabilities import EXTENDED_PROFILES
from .navigation import routes
from .units import LINE, RET, State, WATER


class FeasibilityStatus(StrEnum):
    CANDIDATE_FEASIBLE = "candidate_plan_feasible_under_model_assumptions"
    CONDITIONALLY_FEASIBLE = "conditionally_feasible"
    RESOURCE_CONSTRAINED = "resource_constrained"
    TIME_CONSTRAINED = "time_constrained"
    ACCESSIBILITY_CONSTRAINED = "accessibility_constrained"
    NO_FEASIBLE_PLAN_FOUND = "no_feasible_plan_found_within_candidate_set"
    SOLVER_TIME_LIMIT = "solver_or_search_time_limit"
    INSUFFICIENT_INFO = "insufficient_information"


@dataclass(frozen=True)
class FeasibilityReport:
    status: str
    horizon_remaining_ticks: int
    estimated_required_line_m: float
    optimistic_line_capacity_m: float
    capacity_ratio: float | None
    optimistic_water_doses: int
    optimistic_retardant_doses: int
    reachable_front_cells: int
    unreachable_front_cells: int
    predicted_perimeter_cells: int
    active_front_cells: int
    boundary_exposed: bool
    closure_possible_in_screening: bool
    is_certified_infeasible: bool
    strict_containment_claimed: bool
    per_resource_service_budget_ticks: dict[str, int]
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _perimeter_outside(mask: np.ndarray, valid_burnable: np.ndarray) -> set[tuple[int, int]]:
    """Unburned burnable 4-neighbors of a predicted burn mask."""
    h, w = mask.shape
    out: set[tuple[int, int]] = set()
    rows, cols = np.where(mask)
    for r, c in zip(rows.tolist(), cols.tolist()):
        for y, x in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= y < h and 0 <= x < w and not mask[y, x] and valid_burnable[y, x]:
                out.add((y, x))
    return out


def _can_enclose_via_barrier(
    burning_or_burned: np.ndarray,
    hard_barrier: np.ndarray,
    candidate_line_cells: set[tuple[int, int]],
) -> bool:
    """BFS screening: can fire reach the grid edge without crossing existing+candidate barriers?"""
    h, w = burning_or_burned.shape
    blocked = hard_barrier.copy()
    for r, c in candidate_line_cells:
        if 0 <= r < h and 0 <= c < w:
            blocked[r, c] = True
    seeds = list(zip(*np.where(burning_or_burned)))
    if not seeds:
        return True
    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for r, c in seeds:
        if r in (0, h - 1) or c in (0, w - 1):
            return False
        visited[r, c] = True
        q.append((int(r), int(c)))
    while q:
        r, c = q.popleft()
        for y, x in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if not (0 <= y < h and 0 <= x < w):
                return False
            if visited[y, x] or blocked[y, x]:
                continue
            visited[y, x] = True
            q.append((y, x))
    return True


def assess_feasibility(
    sim: Any,
    *,
    eta: np.ndarray | None = None,
    candidate_plan_found: bool | None = None,
    solver_timed_out: bool = False,
) -> FeasibilityReport:
    """Compute a conservative feasibility screening report from current simulation state."""
    env = sim.env
    horizon_rem = max(0, int(sim.cfg.horizon - sim.now))
    notes: list[str] = [
        "Optimistic screening diagnostic only; capacity_ratio >= 1 does NOT establish strict containment."
    ]
    if eta is None:
        eta = getattr(sim, "eta", None)
    if eta is None or not hasattr(env, "burned_or_burning_mask"):
        return FeasibilityReport(
            status=FeasibilityStatus.INSUFFICIENT_INFO.value,
            horizon_remaining_ticks=horizon_rem,
            estimated_required_line_m=0.0,
            optimistic_line_capacity_m=0.0,
            capacity_ratio=None,
            optimistic_water_doses=0,
            optimistic_retardant_doses=0,
            reachable_front_cells=0,
            unreachable_front_cells=0,
            predicted_perimeter_cells=0,
            active_front_cells=0,
            boundary_exposed=False,
            closure_possible_in_screening=False,
            is_certified_infeasible=False,
            strict_containment_claimed=False,
            per_resource_service_budget_ticks={},
            notes=("Insufficient forecast or environment state for feasibility screening.",),
        )

    burnable = env.valid_mask & env.static_burnable & (~env.interventions.firebreak_mask)
    active_front = env.active_front_mask
    active_count = int(active_front.sum())
    # Predicted unmitigated perimeter inside preview window.
    pred_burn = env.burned_or_burning_mask | (np.isfinite(eta) & (eta <= sim.now + sim.cfg.preview))
    perim_cells = _perimeter_outside(pred_burn, burnable)
    # Also compute current immediate front ring (lower bound on required intervention work).
    now_ring = _perimeter_outside(env.burned_or_burning_mask, burnable)
    target_ring = perim_cells if perim_cells else now_ring
    required_line_m = float(len(target_ring) * env.scenario.resolution_m)
    boundary_exposed = bool(
        env.boundary_crossed
        or pred_burn[0, :].any()
        or pred_burn[-1, :].any()
        or pred_burn[:, 0].any()
        or pred_burn[:, -1].any()
    )

    per_res_budget: dict[str, int] = {}
    opt_line_cells = 0
    opt_water_doses = 0
    opt_ret_doses = 0
    reachable_cells: set[tuple[int, int]] = set()
    any_operational = False
    any_reachable_line = False
    any_reachable_any = False

    mob_map = getattr(sim, "mobilization_left", {})
    end_map = getattr(sim, "endurance", {})
    rec_map = getattr(sim, "recovery_left", {})

    for aid, unit in sim.units.items():
        if unit.state == State.OUT:
            per_res_budget[aid] = 0
            continue
        prof = EXTENDED_PROFILES.get(unit.kind)
        if prof is not None and not prof.can_directly_suppress:
            # Support units (e.g., water_tender) do not add direct containment capacity.
            per_res_budget[aid] = 0
            continue
        any_operational = True
        mob = int(mob_map.get(aid, 0)) + int(rec_map.get(aid, 0))
        cost_grid = sim.cost(unit)
        paths = routes(unit, target_ring, cost_grid, eta, sim.now, sim.cfg.margin) if target_ring else {}
        if paths:
            any_reachable_any = True
            reachable_cells.update(paths.keys())
            min_travel = min(t for _, t in paths.values())
            if unit.spec.action == LINE:
                any_reachable_line = True
        else:
            min_travel = horizon_rem + 1
        unavoidable_delay = int(unit.wait) + (0 if paths else 0)
        t_service = max(0, horizon_rem - mob - min_travel - unavoidable_delay)
        if aid in end_map:
            t_service = min(t_service, int(end_map[aid]) + max(0, horizon_rem // max(1, (prof.endurance_recovery_ticks if prof else 3))))
        # Cap by remaining dispatch budget.
        t_service = min(t_service, int(sim.left))
        per_res_budget[aid] = int(t_service)
        if t_service <= 0 or not paths:
            continue
        cycle_ticks = max(1, unit.spec.work + unit.spec.cooldown)
        max_by_time = t_service // cycle_ticks
        if unit.spec.action == LINE:
            pool_stock = unit.stock + int(sim.depot.get(LINE, 0))
            opt_line_cells += min(max_by_time, pool_stock // max(1, unit.spec.dose))
        elif unit.spec.action == WATER:
            pool_stock = unit.stock + int(sim.depot.get(WATER, 0))
            opt_water_doses += min(max_by_time, pool_stock // max(1, unit.spec.dose))
        elif unit.spec.action == RET:
            pool_stock = unit.stock + int(sim.depot.get(RET, 0))
            opt_ret_doses += min(max_by_time, pool_stock // max(1, unit.spec.dose))

    # Avoid double-counting shared depot across multiple agents of same action type.
    depot_line_cap = (
        sum(u.stock for u in sim.units.values() if u.state != State.OUT and u.spec.action == LINE)
        + int(sim.depot.get(LINE, 0))
    )
    opt_line_cells = min(opt_line_cells, depot_line_cap)
    opt_line_m = float(opt_line_cells * env.scenario.resolution_m)
    cap_ratio: float | None = (opt_line_m / required_line_m) if required_line_m > 0 else None

    hard_barrier = (~env.valid_mask) | (~env.static_burnable) | env.interventions.firebreak_mask
    closure_possible = _can_enclose_via_barrier(env.burned_or_burning_mask, hard_barrier, reachable_cells)
    unreach_count = len(target_ring - reachable_cells)

    certified_infeasible = False
    if solver_timed_out:
        status = FeasibilityStatus.SOLVER_TIME_LIMIT.value
        notes.append("Search hit configured time limit; NOT a proof of physical infeasibility.")
    elif candidate_plan_found is False:
        status = FeasibilityStatus.NO_FEASIBLE_PLAN_FOUND.value
        notes.append("No feasible plan found within bounded candidate set; NOT proof of infeasibility.")
    elif required_line_m == 0.0 and active_count == 0:
        status = FeasibilityStatus.CANDIDATE_FEASIBLE.value
        notes.append("No active unburned perimeter detected within screening preview.")
    elif not any_operational or (opt_line_m == 0 and opt_water_doses == 0 and opt_ret_doses == 0 and not any_reachable_any):
        if target_ring and not any_operational:
            status = FeasibilityStatus.RESOURCE_CONSTRAINED.value
            certified_infeasible = True
            notes.append("No operational direct-suppression units remain available.")
        elif target_ring and not any_reachable_any:
            status = FeasibilityStatus.ACCESSIBILITY_CONSTRAINED.value
            certified_infeasible = True
            notes.append("Zero candidate perimeter cells are safely reachable within remaining horizon.")
        else:
            status = FeasibilityStatus.RESOURCE_CONSTRAINED.value
            notes.append("Remaining consumable stock or dispatch budget cannot sustain new suppression tasks.")
    elif boundary_exposed:
        status = FeasibilityStatus.TIME_CONSTRAINED.value
        notes.append("Predicted or realized fire reaches grid boundary within screening horizon.")
    elif not any_reachable_line and unreach_count > 0:
        status = FeasibilityStatus.ACCESSIBILITY_CONSTRAINED.value
        notes.append("No ground line-building unit can safely reach the predicted perimeter.")
    elif cap_ratio is not None and cap_ratio < 1.0:
        status = FeasibilityStatus.RESOURCE_CONSTRAINED.value
        notes.append(
            f"Optimistic permanent-line capacity ({opt_line_m:.0f} m) is below estimated perimeter ({required_line_m:.0f} m)."
        )
    elif horizon_rem < 6:
        status = FeasibilityStatus.TIME_CONSTRAINED.value
        notes.append("Insufficient remaining simulation horizon to execute multi-cell closure.")
    elif closure_possible and cap_ratio is not None and cap_ratio >= 1.0:
        status = FeasibilityStatus.CANDIDATE_FEASIBLE.value
        notes.append("Screening suggests closure may be feasible under model assumptions; simulation still required.")
    else:
        status = FeasibilityStatus.CONDITIONALLY_FEASIBLE.value
        notes.append("Partial intervention appears feasible; full closure uncertain due to timing, geometry, or temporary suppression decay.")

    return FeasibilityReport(
        status=status,
        horizon_remaining_ticks=horizon_rem,
        estimated_required_line_m=required_line_m,
        optimistic_line_capacity_m=opt_line_m,
        capacity_ratio=cap_ratio,
        optimistic_water_doses=int(opt_water_doses),
        optimistic_retardant_doses=int(opt_ret_doses),
        reachable_front_cells=len(reachable_cells),
        unreachable_front_cells=unreach_count,
        predicted_perimeter_cells=len(perim_cells),
        active_front_cells=active_count,
        boundary_exposed=boundary_exposed,
        closure_possible_in_screening=closure_possible,
        is_certified_infeasible=certified_infeasible,
        strict_containment_claimed=False,
        per_resource_service_budget_ticks=per_res_budget,
        notes=tuple(notes),
    )
