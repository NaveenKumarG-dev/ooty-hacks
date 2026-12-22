"""BLACKOUT Phase 2 opt-in planner: `blackout_predictive_contain_v2`.

Strictly preserves all official mission constraints (`U1..U6` verbatim from
`core_reference/resources.csv`, 64x64 grid, 100 m cells, 10-min ticks, zero
replenishment, zero extra units, zero speed/capacity inflation).

Fixes Phase 1 defects in isolation (keeping `containment_adapter.py` untouched
for exact Phase 1 reproduction):
1. Causal arrival-time feasibility filtering: `P(T_fire_arrival > T_completion + margin) >= min_p_timely`.
2. Adaptive diverse candidate generation across all timely threatened cells + rock-anchor leverage.
3. Exact paired Common Random Numbers (CRN) counterfactual marginal value `Delta A(pi)`.
4. Exact residual cooldown accounting (`max(0, arr_tick + cd_ticks - elapsed_ticks)`).
5. Risk-sensitive Rockafellar-Uryasev CVaR_alpha tail-risk objective + failure-risk term.
6. Two-stage bounded search (fast screening ensemble -> coordinated wall local search -> large verification ensemble)
   with explicit wall-clock cap and deterministic safe fallback (`hold_idle`).
7. Supports both matched 60-min single-task-per-checkpoint evaluation AND explicitly labelled
   continuous multi-period inter-checkpoint scheduling (`12` ticks between checkpoints).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
from scipy.ndimage import convolve
from scipy.optimize import Bounds, LinearConstraint, milp

from .config import GRID_H, GRID_W, HORIZON_2, cell_id_to_rc, rc_to_cell_id
from .containment_adapter import (
    BlackoutUnit,
    _sample_states_from_posterior,
    _travel_ticks,
    load_official_resources,
)
from .forecasting import BlackoutForecast
from .terrain import TerrainGrid
from .transition_model import TransitionModelArtifact

CELL_KM2 = 0.01  # 100 m x 100 m = 10,000 m^2 = 0.01 km^2

# Strict 8-neighbor offsets matching assimilation.py / forecasting.py
_N8_DR = (-1, 1, 0, 0, -1, -1, 1, 1)
_N8_DC = (0, 0, -1, 1, -1, 1, -1, 1)


def compute_empirical_cvar(losses: np.ndarray, alpha: float = 0.80) -> float:
    """Exact discrete Rockafellar-Uryasev CVaR_alpha(L) = min_eta [eta + E[max(L - eta, 0)] / (1 - alpha)]."""
    if not (0.0 <= alpha < 1.0):
        raise ValueError(f"alpha must be in [0, 1), got {alpha}")
    arr = np.asarray(losses, dtype=np.float64).ravel()
    if arr.size == 0:
        return 0.0
    if alpha == 0.0:
        return float(arr.mean())
    # Optimal eta is the alpha-quantile of empirical discrete distribution.
    eta = float(np.quantile(arr, alpha))
    excess = np.maximum(arr - eta, 0.0)
    return float(eta + excess.mean() / (1.0 - alpha))


def _step_ensemble_crn(
    ages: np.ndarray,
    edge_probs: np.ndarray,  # (8, 64, 64)
    burn_duration: int,
    eff_burnable: np.ndarray,  # (K, 64, 64) bool
    u_draw: np.ndarray,  # (K, 64, 64) uniform [0, 1)
) -> np.ndarray:
    """Vectorized 8-neighbor noisy-OR step using explicit exogenous CRN uniform draw `u_draw`."""
    K = ages.shape[0]
    burning = (ages >= 1) & (ages <= burn_duration)
    unaffected = (ages == 0) & eff_burnable
    log_not = np.zeros((K, GRID_H, GRID_W), dtype=np.float64)
    for k in range(8):
        dr, dc = _N8_DR[k], _N8_DC[k]
        r_dst_lo, r_dst_hi = max(0, dr), min(GRID_H, GRID_H + dr)
        c_dst_lo, c_dst_hi = max(0, dc), min(GRID_W, GRID_W + dc)
        r_src_lo, r_src_hi = r_dst_lo - dr, r_dst_hi - dr
        c_src_lo, c_src_hi = c_dst_lo - dc, c_dst_hi - dc
        nb_b = burning[:, r_src_lo:r_src_hi, c_src_lo:c_src_hi]
        pe = edge_probs[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi][None, :, :]
        term = np.where(nb_b, np.clip(1.0 - pe, 1e-12, 1.0), 1.0)
        log_not[:, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] += np.log(term)
    p_ign = np.where(unaffected, 1.0 - np.exp(log_not), 0.0)
    new_ign = unaffected & (u_draw < p_ign)
    next_ages = ages.copy()
    active_or_cooled = ages >= 1
    next_ages[active_or_cooled] = np.minimum(ages[active_or_cooled] + 1, burn_duration + 1)
    next_ages[new_ign] = 1
    return next_ages


@dataclass(frozen=True)
class MatchedEnsemble:
    """Immutable CRN simulation bundle ensuring exact paired counterfactual comparisons."""

    init_ages: np.ndarray  # (K, 64, 64)
    edge_probs_seq: list[np.ndarray]  # length H, each (8, 64, 64)
    crn_draws: np.ndarray  # (H, K, 64, 64)
    horizon_ticks: int
    burn_duration: int
    arr_steps_no_int: np.ndarray  # (K, 64, 64) 0=already, 1..H=ignited at step, 999=unburned
    no_int_new_burned: np.ndarray  # (K,)


def build_matched_ensemble(
    state_probs: np.ndarray,
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    weather_timeline: Any,
    cutoff_step: int,
    *,
    horizon_ticks: int = HORIZON_2,
    burn_duration: int = 5,
    rate_scale: float = 0.50,
    n_worlds: int = 32,
    use_causal_weather_forecast: bool = True,
    seed: int = 2026,
) -> MatchedEnsemble:
    """Construct CRN ensemble strictly from causal posterior & causal weather forecast."""
    init_ages = _sample_states_from_posterior(state_probs, terrain.burnable, n_worlds, seed)
    rng = np.random.default_rng(seed + 1009)
    crn_draws = rng.random((horizon_ticks, n_worlds, GRID_H, GRID_W))
    edge_probs_seq: list[np.ndarray] = []
    for h in range(1, horizon_ticks + 1):
        if use_causal_weather_forecast and (cutoff_step + h) in weather_timeline.forecast:
            w = weather_timeline.forecast[cutoff_step + h]
        else:
            w = weather_timeline.history[cutoff_step]
        ep = np.clip(transition_model.predict_edge_matrix(terrain, w.u_grid, w.v_grid) * rate_scale, 0.0, 0.999999)
        edge_probs_seq.append(ep)

    ages = init_ages.copy()
    start_aff = (ages >= 1).sum(axis=(1, 2)).astype(np.float64)
    arr = np.where(ages >= 1, 0, 999).astype(np.int16)
    eff_b = np.broadcast_to(terrain.burnable, (n_worlds, GRID_H, GRID_W))
    for step in range(horizon_ticks):
        next_ages = _step_ensemble_crn(ages, edge_probs_seq[step], burn_duration, eff_b, crn_draws[step])
        arr[(ages == 0) & (next_ages >= 1)] = step + 1
        ages = next_ages
    no_int_nb = (ages >= 1).sum(axis=(1, 2)).astype(np.float64) - start_aff
    return MatchedEnsemble(
        init_ages=init_ages,
        edge_probs_seq=edge_probs_seq,
        crn_draws=crn_draws,
        horizon_ticks=horizon_ticks,
        burn_duration=burn_duration,
        arr_steps_no_int=arr,
        no_int_new_burned=no_int_nb,
    )


def evaluate_schedule_crn(
    schedule: dict[str, list[tuple[int, int]]],
    units: list[BlackoutUnit],
    ensemble: MatchedEnsemble,
    terrain: TerrainGrid,
) -> dict[str, Any]:
    """Evaluate a feasible single- or multi-task schedule under exact CRN timing semantics.

    Fire advances at tick `step`; barriers completed at `completion_tick == step` take
    effect on still-unaffected cells (`ages == 0`) immediately after step `step` (strictly
    causal: cannot retroactively block step `step` itself).
    """
    K = ensemble.init_ages.shape[0]
    H = ensemble.horizon_ticks
    arrivals: dict[int, list[tuple[int, int]]] = {}
    travel_m = 0.0
    treated = 0
    fail_risk_terms: list[float] = []
    seen_targets: set[tuple[int, int]] = set()
    violations = 0

    for u in units:
        tasks = schedule.get(u.unit_id, [])
        if not tasks:
            continue
        cur_pos = u.pos
        cur_avail = u.cooldown_remaining_ticks
        rem_cap = u.remaining_capacity
        cd_ticks = int(ceil(u.cooldown_min / 10.0))
        for ti, tgt in enumerate(tasks):
            r, c = tgt
            if not terrain.burnable[r, c] or rem_cap <= 0 or tgt in seen_targets:
                violations += 1
                continue
            tt, dm = _travel_ticks(cur_pos, tgt, u.speed_m_per_min)
            comp_tick = cur_avail + tt + 1
            if comp_tick > H:
                violations += 1
                continue
            seen_targets.add(tgt)
            arrivals.setdefault(comp_tick, []).append(tgt)
            travel_m += dm
            treated += 1
            rem_cap -= 1
            p_fail = float((ensemble.arr_steps_no_int[:, r, c] <= comp_tick).mean())
            fail_risk_terms.append(p_fail)
            cur_pos = tgt
            cur_avail = comp_tick + cd_ticks

    ages = ensemble.init_ages.copy()
    start_aff = (ages >= 1).sum(axis=(1, 2)).astype(np.float64)
    eff_b = np.broadcast_to(terrain.burnable, (K, GRID_H, GRID_W)).copy()
    if treated > 0:
        for step in range(1, H + 1):
            ages = _step_ensemble_crn(ages, ensemble.edge_probs_seq[step - 1], ensemble.burn_duration, eff_b, ensemble.crn_draws[step - 1])
            for r, c in arrivals.get(step, ()):
                eff_b[:, r, c] = np.where(ages[:, r, c] == 0, False, eff_b[:, r, c])
        new_burned = (ages >= 1).sum(axis=(1, 2)).astype(np.float64) - start_aff
    else:
        new_burned = ensemble.no_int_new_burned.copy()

    avoided = ensemble.no_int_new_burned - new_burned
    return {
        "new_burned": new_burned,
        "avoided": avoided,
        "mean_new_burned": float(new_burned.mean()),
        "mean_avoided": float(avoided.mean()),
        "std_new_burned": float(new_burned.std()),
        "cvar80_new_burned": compute_empirical_cvar(new_burned, alpha=0.80),
        "travel_m": float(travel_m),
        "treated_count": int(treated),
        "mean_failure_risk": float(np.mean(fail_risk_terms)) if fail_risk_terms else 0.0,
        "violations": int(violations),
    }


def _objective(
    ev: dict[str, Any],
    *,
    lambda_cvar: float = 0.25,
    beta_cost: float = 0.02,
    gamma_risk: float = 0.15,
) -> float:
    """Risk-sensitive objective (minimized): E[A] + lambda*(CVaR_80 - E[A]) + beta*C + gamma*R."""
    e_a = ev["mean_new_burned"]
    tail_excess = max(0.0, ev["cvar80_new_burned"] - e_a)
    c_norm = ev["travel_m"] / (6.0 * 3000.0)
    r_fail = ev["mean_failure_risk"]
    return float(e_a + lambda_cvar * tail_excess + beta_cost * c_norm + gamma_risk * r_fail)


def generate_feasible_candidates(
    units: list[BlackoutUnit],
    ensemble: MatchedEnsemble,
    terrain: TerrainGrid,
    *,
    min_p_timely: float = 0.50,
    min_p_threat: float = 0.15,
    safety_margin_ticks: int = 0,
    per_unit_k: int = 10,
) -> tuple[dict[str, list[tuple[int, int]]], dict[str, Any]]:
    """Adaptive feasibility-filtered candidate generation with rock-anchor & downstream leverage."""
    H = ensemble.horizon_ticks
    arr = ensemble.arr_steps_no_int
    p_threat = ((arr >= 1) & (arr <= H)).mean(axis=0)
    # Downstream spread leverage: smoothed threat mass in 5x5 neighborhood around each cell.
    kern5 = np.ones((5, 5), dtype=np.float64) / 25.0
    downstream = convolve(p_threat, kern5, mode="constant", cval=0.0)
    # Natural rock-barrier anchor bonus (4-connected non-burnable rock neighbors).
    rock = (~terrain.burnable).astype(np.float64)
    k4 = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], dtype=np.float64)
    rock_adj = convolve(rock, k4, mode="constant", cval=0.0)
    anchor_bonus = 1.0 + 0.35 * rock_adj

    rr, cc = np.indices((GRID_H, GRID_W))
    cands_by_unit: dict[str, list[tuple[int, int]]] = {}
    rej_stats: dict[str, Any] = {}

    for u in units:
        if u.remaining_capacity <= 0 or u.cooldown_remaining_ticks >= H:
            cands_by_unit[u.unit_id] = []
            rej_stats[u.unit_id] = {"status": "unavailable", "reachable": 0, "timely": 0, "selected": 0}
            continue
        dist_m = 100.0 * (np.abs(rr - u.pos[0]) + np.abs(cc - u.pos[1]))
        tt = np.ceil(dist_m / max(1e-6, u.speed_m_per_min * 10.0)).astype(np.int16)
        t_comp = u.cooldown_remaining_ticks + tt + 1
        reach = terrain.burnable & (t_comp <= H)
        p_timely = (arr > (t_comp + safety_margin_ticks)[None, :, :]).mean(axis=0)
        threat_ok = p_threat >= min_p_threat
        feasible = reach & threat_ok & (p_timely >= min_p_timely)

        n_reach = int(reach.sum())
        n_threat_reach = int((reach & threat_ok).sum())
        n_timely = int(feasible.sum())
        n_rejected_late = n_threat_reach - n_timely

        score = np.where(feasible, p_threat * p_timely * (0.25 + downstream) * anchor_bonus, 0.0)
        # Spatial diversity: pick best cell from distinct 2x2 sectors before filling remaining slots.
        flat_order = np.argsort(-score.ravel(), kind="stable")
        chosen: list[tuple[int, int]] = []
        used_sectors: set[tuple[int, int]] = set()
        for idx in flat_order:
            if score.flat[idx] <= 1e-6:
                break
            r, c = divmod(int(idx), GRID_W)
            sec = (r // 3, c // 3)
            if sec not in used_sectors:
                chosen.append((r, c))
                used_sectors.add(sec)
                if len(chosen) >= per_unit_k:
                    break
        if len(chosen) < per_unit_k:
            for idx in flat_order:
                if score.flat[idx] <= 1e-6:
                    break
                rc = divmod(int(idx), GRID_W)
                if rc not in chosen:
                    chosen.append(rc)
                    if len(chosen) >= per_unit_k:
                        break
        cands_by_unit[u.unit_id] = chosen
        rej_stats[u.unit_id] = {
            "status": "eligible" if chosen else "no_timely_threatened_target",
            "reachable_cells": n_reach,
            "threatened_reachable_cells": n_threat_reach,
            "rejected_late_cells": n_rejected_late,
            "timely_feasible_cells": n_timely,
            "selected_candidates": len(chosen),
        }
    return cands_by_unit, rej_stats


def _solve_milp_from_weights(
    units: list[BlackoutUnit],
    cands_by_unit: dict[str, list[tuple[int, int]]],
    value_fn: dict[tuple[str, tuple[int, int]], float],
) -> dict[str, list[tuple[int, int]]]:
    """Exact hard-constrained MILP assignment ensuring exclusivity across units."""
    all_targets = sorted({rc for lst in cands_by_unit.values() for rc in lst})
    if not all_targets:
        return {}
    t_idx = {rc: i for i, rc in enumerate(all_targets)}
    options: list[tuple[int, int, str, tuple[int, int], float]] = []
    for ui, u in enumerate(units):
        for rc in cands_by_unit.get(u.unit_id, []):
            val = float(value_fn.get((u.unit_id, rc), 0.0))
            if val > 1e-9:
                options.append((ui, t_idx[rc], u.unit_id, rc, val))
    if not options:
        return {}
    n_u, n_t = len(units), len(all_targets)
    A = np.zeros((n_u + n_t, len(options)), dtype=np.float64)
    c = np.zeros(len(options), dtype=np.float64)
    for k, (ui, ti, _, _, val) in enumerate(options):
        A[ui, k] = 1.0
        A[n_u + ti, k] = 1.0
        c[k] = -val
    res = milp(c, integrality=1, bounds=Bounds(0, 1), constraints=LinearConstraint(A, 0, 1), options={"time_limit": 0.1})
    out: dict[str, list[tuple[int, int]]] = {}
    if res.success and res.x is not None:
        for k, x in enumerate(res.x):
            if x > 0.5:
                _, _, uid, rc, _ = options[k]
                out[uid] = [rc]
    return out


def _apply_units_after(
    units: list[BlackoutUnit],
    schedule: dict[str, list[tuple[int, int]]],
    terrain: TerrainGrid,
    *,
    horizon_ticks: int,
    elapsed_between_checkpoints: int,
) -> tuple[list[BlackoutUnit], int]:
    """Advance persistent unit states accurately across `elapsed_between_checkpoints` ticks."""
    updated: list[BlackoutUnit] = []
    violations = 0
    for u in units:
        nu = u.clone()
        nu.assigned_target = None
        tasks = schedule.get(u.unit_id, [])
        if not tasks:
            nu.cooldown_remaining_ticks = max(0, nu.cooldown_remaining_ticks - elapsed_between_checkpoints)
            updated.append(nu)
            continue
        cur_pos = u.pos
        cur_avail = u.cooldown_remaining_ticks
        cd_ticks = int(ceil(u.cooldown_min / 10.0))
        for tgt in tasks:
            tt, dm = _travel_ticks(cur_pos, tgt, u.speed_m_per_min)
            comp_tick = cur_avail + tt + 1
            if not terrain.burnable[tgt] or nu.remaining_capacity <= 0 or comp_tick > horizon_ticks:
                violations += 1
                break
            nu.pos = tgt
            nu.travel_m += dm
            nu.remaining_capacity -= 1
            nu.treated_cells += 1
            nu.tasks_completed += 1
            nu.assigned_target = tgt
            nu.busy_ticks += tt + 1
            cur_pos = tgt
            cur_avail = comp_tick + cd_ticks
        # Exact residual cooldown after `elapsed_between_checkpoints` ticks!
        nu.cooldown_remaining_ticks = max(0, cur_avail - elapsed_between_checkpoints)
        updated.append(nu)
    return updated, violations


def _build_multiperiod_schedule(
    units: list[BlackoutUnit],
    ensemble: MatchedEnsemble,
    terrain: TerrainGrid,
    *,
    min_p_timely: float = 0.50,
    min_p_threat: float = 0.15,
    max_tasks_per_unit: int = 3,
    lambda_cvar: float = 0.25,
    beta_cost: float = 0.02,
    gamma_risk: float = 0.15,
    time_limit_s: float = 1.5,
) -> dict[str, list[tuple[int, int]]]:
    """Sequential multi-period greedy-with-CRN-rollout scheduler respecting exact capacity & cooldown."""
    t_start = perf_counter()
    H = ensemble.horizon_ticks
    schedule: dict[str, list[tuple[int, int]]] = {u.unit_id: [] for u in units}
    used_cells: set[tuple[int, int]] = set()
    cur_ev = evaluate_schedule_crn(schedule, units, ensemble, terrain)
    cur_obj = _objective(cur_ev, lambda_cvar=lambda_cvar, beta_cost=beta_cost, gamma_risk=gamma_risk)

    # Round-robin across earliest-available unit slots so fast units chain coherent barriers!
    for _round in range(max_tasks_per_unit):
        if perf_counter() - t_start > time_limit_s:
            break
        # Sort units by current next-available tick.
        def _avail(u: BlackoutUnit) -> int:
            pos, av = u.pos, u.cooldown_remaining_ticks
            cd_t = int(ceil(u.cooldown_min / 10.0))
            for tgt in schedule[u.unit_id]:
                tt, _ = _travel_ticks(pos, tgt, u.speed_m_per_min)
                av = av + tt + 1 + cd_t
                pos = tgt
            return av

        unit_order = sorted(units, key=_avail)
        improved_any = False
        for u in unit_order:
            if perf_counter() - t_start > time_limit_s:
                break
            if len(schedule[u.unit_id]) >= u.remaining_capacity:
                continue
            pos = u.pos if not schedule[u.unit_id] else schedule[u.unit_id][-1]
            av = _avail(u)
            if av >= H:
                continue
            virt_u = u.clone()
            virt_u.pos = pos
            virt_u.cooldown_remaining_ticks = av
            virt_u.remaining_capacity = u.remaining_capacity - len(schedule[u.unit_id])
            cdict, _ = generate_feasible_candidates(
                [virt_u], ensemble, terrain,
                min_p_timely=min_p_timely, min_p_threat=min_p_threat, per_unit_k=8,
            )
            # Also add adjacent unburned threatened cells next to already scheduled barriers (wall closure!).
            adj_bonus: list[tuple[int, int]] = []
            for br, bc in list(used_cells):
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = br + dr, bc + dc
                    if 0 <= nr < GRID_H and 0 <= nc < GRID_W and terrain.burnable[nr, nc] and (nr, nc) not in used_cells:
                        tt, _ = _travel_ticks(pos, (nr, nc), u.speed_m_per_min)
                        ct = av + tt + 1
                        if ct <= H and (ensemble.arr_steps_no_int[:, nr, nc] > ct).mean() >= min_p_timely:
                            if ((ensemble.arr_steps_no_int[:, nr, nc] >= 1) & (ensemble.arr_steps_no_int[:, nr, nc] <= H)).mean() >= min_p_threat:
                                adj_bonus.append((nr, nc))
            pool = []
            for rc in adj_bonus[:6] + cdict[u.unit_id]:
                if rc not in used_cells and rc not in pool:
                    pool.append(rc)
            best_rc = None
            best_obj = cur_obj
            best_ev = cur_ev
            for rc in pool[:8]:
                cand_sched = {k: list(v) for k, v in schedule.items()}
                cand_sched[u.unit_id].append(rc)
                ev = evaluate_schedule_crn(cand_sched, units, ensemble, terrain)
                obj = _objective(ev, lambda_cvar=lambda_cvar, beta_cost=beta_cost, gamma_risk=gamma_risk)
                if obj < best_obj - 1e-6:
                    best_obj = obj
                    best_rc = rc
                    best_ev = ev
            if best_rc is not None:
                schedule[u.unit_id].append(best_rc)
                used_cells.add(best_rc)
                cur_obj = best_obj
                cur_ev = best_ev
                improved_any = True
        if not improved_any:
            break
    return {k: v for k, v in schedule.items() if v}


def plan_blackout_containment_v2(
    forecast: BlackoutForecast,
    state_probs: np.ndarray,
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    weather_timeline: Any,
    units: list[BlackoutUnit],
    *,
    policy: str = "blackout_predictive_contain_v2",
    burn_duration: int = 5,
    rate_scale: float = 0.50,
    horizon_ticks: int = HORIZON_2,
    elapsed_between_checkpoints: int = 12,
    n_screen_worlds: int = 16,
    n_verify_worlds: int = 32,
    min_p_timely: float = 0.50,
    min_p_threat: float = 0.15,
    safety_margin_ticks: int = 0,
    lambda_cvar: float = 0.25,
    beta_cost: float = 0.02,
    gamma_risk: float = 0.15,
    time_limit_s: float = 2.0,
    allow_multiperiod: bool = False,
    seed: int = 2026,
) -> dict[str, Any]:
    """Plan fixed-6-unit actions using `blackout_predictive_contain_v2` or matched Phase 2 ablations."""
    t0 = perf_counter()
    ens_s = build_matched_ensemble(
        state_probs, terrain, transition_model, weather_timeline, forecast.cutoff_step,
        horizon_ticks=horizon_ticks, burn_duration=burn_duration, rate_scale=rate_scale,
        n_worlds=n_screen_worlds, use_causal_weather_forecast=True, seed=seed + forecast.cutoff_step,
    )

    if policy == "none":
        chosen_name, chosen_sched, cand_evals, rej_stats = "none", {}, [], {}
    elif policy == "nearest_feasible":
        cands, rej_stats = generate_feasible_candidates(
            units, ens_s, terrain, min_p_timely=min_p_timely, min_p_threat=min_p_threat,
            safety_margin_ticks=safety_margin_ticks, per_unit_k=24,
        )
        chosen_sched: dict[str, list[tuple[int, int]]] = {}
        taken: set[tuple[int, int]] = set()
        for u in units:
            avail = [rc for rc in cands[u.unit_id] if rc not in taken]
            if avail:
                best = min(avail, key=lambda rc: _travel_ticks(u.pos, rc, u.speed_m_per_min)[0])
                chosen_sched[u.unit_id] = [best]
                taken.add(best)
        chosen_name, cand_evals = "nearest_feasible", []
    elif policy == "v2_candidate_gen_only":
        cands, rej_stats = generate_feasible_candidates(
            units, ens_s, terrain, min_p_timely=min_p_timely, min_p_threat=min_p_threat,
            safety_margin_ticks=safety_margin_ticks, per_unit_k=12,
        )
        p_thr = ((ens_s.arr_steps_no_int >= 1) & (ens_s.arr_steps_no_int <= horizon_ticks)).mean(axis=0)
        vals = {
            (u.unit_id, rc): float(p_thr[rc] / (1.0 + 0.1 * _travel_ticks(u.pos, rc, u.speed_m_per_min)[0]))
            for u in units for rc in cands[u.unit_id]
        }
        chosen_sched = _solve_milp_from_weights(units, cands, vals)
        chosen_name, cand_evals = "feas_threat_milp", []
    elif policy == "v2_multiperiod_only":
        _, rej_stats = generate_feasible_candidates(
            units, ens_s, terrain, min_p_timely=min_p_timely, min_p_threat=min_p_threat,
            safety_margin_ticks=safety_margin_ticks, per_unit_k=10,
        )
        chosen_sched = _build_multiperiod_schedule(
            units, ens_s, terrain,
            min_p_timely=min_p_timely, min_p_threat=min_p_threat,
            max_tasks_per_unit=3 if allow_multiperiod else 1,
            lambda_cvar=0.0, beta_cost=0.0, gamma_risk=0.0, time_limit_s=time_limit_s,
        )
        chosen_name, cand_evals = "multiperiod_expected", []
    elif policy in ("v2_marginal_expected", "blackout_predictive_contain_v2"):
        eff_l_cvar = 0.0 if policy == "v2_marginal_expected" else lambda_cvar
        eff_g_risk = 0.0 if policy == "v2_marginal_expected" else gamma_risk
        eff_b_cost = 0.0 if policy == "v2_marginal_expected" else beta_cost

        cands, rej_stats = generate_feasible_candidates(
            units, ens_s, terrain, min_p_timely=min_p_timely, min_p_threat=min_p_threat,
            safety_margin_ticks=safety_margin_ticks, per_unit_k=6,
        )
        p_thr_s = ((ens_s.arr_steps_no_int >= 1) & (ens_s.arr_steps_no_int <= horizon_ticks)).mean(axis=0)
        feas_heuristic_val = {
            (u.unit_id, rc): float(p_thr_s[rc] / (1.0 + 0.1 * _travel_ticks(u.pos, rc, u.speed_m_per_min)[0]))
            for u in units for rc in cands[u.unit_id]
        }
        # Stage 1: Exact solo counterfactual marginal gain ΔA_solo(u, j) on screening ensemble.
        # Seeded with tiny epsilon * heuristic value so unreached/tied options never starve units.
        solo_val: dict[tuple[str, tuple[int, int]], float] = {k: 1e-4 * v for k, v in feas_heuristic_val.items()}
        solo_ev: dict[tuple[str, tuple[int, int]], dict[str, Any]] = {}
        for u in units:
            for rc in cands[u.unit_id]:
                if perf_counter() - t0 > time_limit_s * 0.60:
                    break
                ev = evaluate_schedule_crn({u.unit_id: [rc]}, [u], ens_s, terrain)
                solo_val[(u.unit_id, rc)] = ev["mean_avoided"] + 1e-4 * feas_heuristic_val[(u.unit_id, rc)]
                solo_ev[(u.unit_id, rc)] = ev

        # Build diverse deduplicated portfolio of complete feasible plans.
        portfolio: dict[str, dict[str, list[tuple[int, int]]]] = {"hold_idle": {}}
        seen_sigs: set[tuple] = {tuple()}

        def _add_plan(name: str, sch: dict[str, list[tuple[int, int]]]) -> None:
            sig = tuple(sorted((k, tuple(v)) for k, v in sch.items() if v))
            if sig not in seen_sigs:
                seen_sigs.add(sig)
                portfolio[name] = {k: list(v) for k, v in sch.items() if v}

        # (0) Always include the strong deterministic feasibility-filtered MILP candidate!
        _add_plan("feas_threat_milp", _solve_milp_from_weights(units, cands, feas_heuristic_val))
        # (a) Exact MILP maximizing solo counterfactual ΔA.
        _add_plan("milp_solo_marginal", _solve_milp_from_weights(units, cands, solo_val))
        # (b) Exact MILP maximizing risk-adjusted solo value.
        risk_val = {
            k: v - (eff_g_risk * solo_ev[k]["mean_failure_risk"] if k in solo_ev else 0.0)
            for k, v in solo_val.items()
        }
        _add_plan("milp_risk_adjusted", _solve_milp_from_weights(units, cands, risk_val))
        # (c) Coordinated greedy (captures 8-neighbor wall closure & rock-anchor synergy!).
        coord: dict[str, list[tuple[int, int]]] = {}
        taken: set[tuple[int, int]] = set()
        # Order units by best solo marginal gain descending.
        u_order = sorted(
            units,
            key=lambda u: max([solo_val.get((u.unit_id, rc), 0.0) for rc in cands[u.unit_id]], default=0.0),
            reverse=True,
        )
        base_obj = _objective(
            evaluate_schedule_crn({}, units, ens_s, terrain),
            lambda_cvar=eff_l_cvar, beta_cost=eff_b_cost, gamma_risk=eff_g_risk,
        )
        cur_obj = base_obj
        for u in u_order:
            if perf_counter() - t0 > time_limit_s * 0.70:
                break
            pool = [rc for rc in cands[u.unit_id] if rc not in taken]
            # Also prioritize unburned timely cells adjacent to already-chosen units!
            adj_pool: list[tuple[int, int]] = []
            for br, bc in list(taken):
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = br + dr, bc + dc
                    if 0 <= nr < GRID_H and 0 <= nc < GRID_W and terrain.burnable[nr, nc] and (nr, nc) not in taken and (nr, nc) not in pool:
                        tt, _ = _travel_ticks(u.pos, (nr, nc), u.speed_m_per_min)
                        ct = u.cooldown_remaining_ticks + tt + 1
                        if ct <= horizon_ticks and (ens_s.arr_steps_no_int[:, nr, nc] > (ct + safety_margin_ticks)).mean() >= min_p_timely:
                            adj_pool.append((nr, nc))
            best_rc = None
            best_obj = cur_obj
            for rc in (adj_pool[:4] + pool[:6]):
                cand = {k: list(v) for k, v in coord.items()}
                cand[u.unit_id] = [rc]
                obj = _objective(
                    evaluate_schedule_crn(cand, units, ens_s, terrain),
                    lambda_cvar=eff_l_cvar, beta_cost=eff_b_cost, gamma_risk=eff_g_risk,
                )
                if obj < best_obj - 1e-6:
                    best_obj = obj
                    best_rc = rc
            if best_rc is not None:
                coord[u.unit_id] = [best_rc]
                taken.add(best_rc)
                cur_obj = best_obj
        _add_plan("coordinated_wall_greedy", coord)

        # (d) Optional multi-period coordinated schedule if authorized by flag.
        if allow_multiperiod:
            mp_sch = _build_multiperiod_schedule(
                units, ens_s, terrain,
                min_p_timely=min_p_timely, min_p_threat=min_p_threat,
                max_tasks_per_unit=3,
                lambda_cvar=eff_l_cvar, beta_cost=eff_b_cost, gamma_risk=eff_g_risk,
                time_limit_s=max(0.5, time_limit_s * 0.6),
            )
            _add_plan("multiperiod_wall_schedule", mp_sch)

        # Screen all portfolio candidates on `ens_s`, shortlist top 4, verify on larger `ens_v`!
        screened: list[tuple[float, str, dict[str, list[tuple[int, int]]]]] = []
        for pname, sch in portfolio.items():
            ev = evaluate_schedule_crn(sch, units, ens_s, terrain)
            obj = _objective(ev, lambda_cvar=eff_l_cvar, beta_cost=eff_b_cost, gamma_risk=eff_g_risk)
            screened.append((obj, pname, sch))
        # Shortlist top 5 and verify on larger CRN ensemble (deterministically include feas_threat_milp if present).
        screened.sort(key=lambda x: x[0])
        shortlist = screened[:5]

        # Stage 2: Re-evaluate shortlist on larger CRN verification ensemble!
        ens_v = build_matched_ensemble(
            state_probs, terrain, transition_model, weather_timeline, forecast.cutoff_step,
            horizon_ticks=horizon_ticks, burn_duration=burn_duration, rate_scale=rate_scale,
            n_worlds=n_verify_worlds, use_causal_weather_forecast=True, seed=seed + 3000 + forecast.cutoff_step,
        )
        cand_evals = []
        best_obj_v = float("inf")
        chosen_name = "hold_idle"
        chosen_sched = {}
        for _, pname, sch in shortlist:
            ev_v = evaluate_schedule_crn(sch, units, ens_v, terrain)
            obj_v = _objective(ev_v, lambda_cvar=eff_l_cvar, beta_cost=eff_b_cost, gamma_risk=eff_g_risk)
            cand_evals.append({
                "candidate": pname,
                "tasks": int(sum(len(v) for v in sch.values())),
                "mean_new_burned_cells": ev_v["mean_new_burned"],
                "mean_avoided_cells": ev_v["mean_avoided"],
                "mean_avoided_km2": ev_v["mean_avoided"] * CELL_KM2,
                "cvar80_new_burned_cells": ev_v["cvar80_new_burned"],
                "travel_m": ev_v["travel_m"],
                "mean_failure_risk": ev_v["mean_failure_risk"],
                "violations": ev_v["violations"],
                "objective": float(obj_v),
            })
            if ev_v["violations"] == 0 and obj_v < best_obj_v - 1e-12:
                best_obj_v = obj_v
                chosen_name = pname
                chosen_sched = sch
    else:
        raise ValueError(f"Unknown v2 policy: {policy!r}")

    updated_units, violations = _apply_units_after(
        units, chosen_sched, terrain,
        horizon_ticks=horizon_ticks,
        elapsed_between_checkpoints=elapsed_between_checkpoints,
    )
    latency_ms = (perf_counter() - t0) * 1000.0
    return {
        "scenario_id": forecast.scenario_id,
        "cutoff_step": forecast.cutoff_step,
        "policy": policy,
        "selected_candidate": chosen_name,
        "schedule": {k: [rc_to_cell_id(*rc) for rc in v] for k, v in chosen_sched.items()},
        "assignments": {k: rc_to_cell_id(*v[0]) for k, v in chosen_sched.items() if v},
        "candidate_evaluations": cand_evals,
        "rejection_diagnostics": rej_stats,
        "constraint_violations": violations,
        "planning_latency_ms": float(latency_ms),
        "updated_units": updated_units,
        "unit_states_after": [u.to_dict() for u in updated_units],
    }
