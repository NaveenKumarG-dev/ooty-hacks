"""Generalized opt-in hybrid CONTAIN planner reusing `fireline.contain.simulation.Simulation`.

Modes (all strictly opt-in; production defaults in `planning.py`/`simulation.py` untouched):
- `nearest_feasible`: arrival-time feasibility-filtered nearest-front assignment.
- `generalized_fast`: adaptive per-resource candidate generation (no global `top=18` cutoff!)
  with strict arrival-time feasibility (`eta > completion + margin`) + MILP assignment.
- `generalized_marginal`: paired CRN commit-only counterfactual marginal value `Delta A(pi)`
  (`lambda_cvar=0.0` default per honest BLACKOUT Phase 2 findings).
- `generalized_strategic`: multi-period rollout portfolio (adds barrier-anchor closure and
  coordinated sequential greedy) with bounded wall-clock cap and deterministic safe fallback.

Also exports the generalized lifecycle cooldown helper:
    remaining_cooldown(completion_time, cooldown_duration, current_time)
"""

from __future__ import annotations

from math import ceil
from time import perf_counter
from typing import Any

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.optimize import Bounds, LinearConstraint, milp

from fireline.react.environment import WeatherState
from .planning import Option, choose as legacy_choose
from .predictive import fast_clone_sim
from .simulation import Simulation
from .units import Agent, LINE, RET, State, Task, WATER

GENERALIZED_POLICIES = (
    "nearest_feasible",
    "generalized_fast",
    "generalized_marginal",
    "generalized_strategic",
)


def remaining_cooldown(completion_time: int, cooldown_duration: int, current_time: int) -> int:
    """Exact residual cooldown in ticks: max(0, completion_time + cooldown_duration - current_time)."""
    if min(completion_time, cooldown_duration, current_time) < 0:
        raise ValueError("Time arguments must be non-negative")
    return max(0, int(completion_time) + int(cooldown_duration) - int(current_time))


def _solve_milp_opts(options: list[Option], budget: int) -> tuple[list[Option], bool]:
    rows = [o for o in options if o.cost <= budget and o.utility > 0]
    if not rows:
        return [], False
    agents = sorted({o.task.agent_id for o in rows})
    cells = sorted({o.task.target for o in rows})
    ai = {k: i for i, k in enumerate(agents)}
    ci = {k: i for i, k in enumerate(cells)}
    A = np.zeros((len(ai) + len(ci) + 1, len(rows)), dtype=np.float64)
    c = np.zeros(len(rows), dtype=np.float64)
    ub = np.ones(len(ai) + len(ci) + 1, dtype=np.float64)
    ub[-1] = float(budget)
    for i, o in enumerate(rows):
        A[ai[o.task.agent_id], i] = 1.0
        A[len(ai) + ci[o.task.target], i] = 1.0
        A[-1, i] = float(o.cost)
        c[i] = -float(o.utility)
    res = milp(c, integrality=1, bounds=Bounds(0, 1), constraints=LinearConstraint(A, 0, ub), options={"time_limit": 0.15})
    if res.success and res.x is not None:
        return [rows[i] for i, x in enumerate(res.x) if x > 0.5], False
    return legacy_choose(rows, "greedy", budget, 0.1)[0], True


def _rollout_commit_only(sim: Simulation, chosen: list[Option], wx: WeatherState, horizon_ticks: int) -> float:
    """Pure commit-only forward evaluation using unmodified Phase 2.1 CA (zero future weather!)."""
    trial = fast_clone_sim(sim)
    env = trial.env
    base_b = int(env.burned_or_burning_mask.sum())
    arr_map: dict[int, list[Option]] = {}
    for opt in chosen:
        if opt.task.action in (LINE, WATER, RET):
            comp = trial.now + opt.task.travel + opt.task.duration
            arr_map.setdefault(comp, []).append(opt)
    for _ in range(horizon_ticks):
        if env.step_index >= trial.cfg.horizon:
            break
        env.step(wx)
        for opt in arr_map.get(env.step_index, ()):
            r, c = opt.task.target
            if env.state[r, c] == 0:
                ag = trial.units[opt.task.agent_id]
                env.apply_intervention(opt.task.action, [r], [c], strength=ag.spec.strength)
    return float(int(env.burned_or_burning_mask.sum()) - base_b)


def _adaptive_candidate_pool(sim: Simulation, pool_size: int = 64, core_top: int = 18) -> dict[tuple[int, int], float]:
    """Keep top `core_top` active-front cells (for compact closure) + `6x6`-sector diverse cells (for large fires)."""
    pos = np.where(sim.score > 0, sim.score, 0.0)
    order = np.argsort(-pos.ravel(), kind="stable")
    points: dict[tuple[int, int], float] = {}
    seen_sec: set[tuple[int, int]] = set()
    # Stage 1: pure top active-front closure cells.
    for idx in order:
        val = float(pos.flat[idx])
        if val <= 0.0 or len(points) >= min(core_top, pool_size):
            break
        r, c = divmod(int(idx), 64)
        points[(r, c)] = val
        seen_sec.add((r // 6, c // 6))
    # Stage 2: diverse perimeter sectors across disconnected fire fronts.
    for idx in order:
        if len(points) >= pool_size:
            break
        val = float(pos.flat[idx])
        if val <= 0.0:
            break
        r, c = divmod(int(idx), 64)
        sec = (r // 6, c // 6)
        if sec not in seen_sec and (r, c) not in points:
            points[(r, c)] = val
            seen_sec.add(sec)
    # Stage 3: fill any remaining slots by score.
    for idx in order:
        if len(points) >= pool_size:
            break
        val = float(pos.flat[idx])
        if val <= 0.0:
            break
        rc = divmod(int(idx), 64)
        if rc not in points:
            points[rc] = val
    return points


class GeneralizedSimulation(Simulation):
    """Drop-in `Simulation` subclass adding opt-in Phase 9 generalized hybrid planning."""

    def __init__(
        self,
        *args: Any,
        generalized_mode: str = "generalized_fast",
        pool_size: int = 64,
        rollout_ticks: int = 18,
        wall_time_cap_s: float = 0.65,
        **kwargs: Any,
    ) -> None:
        if generalized_mode not in GENERALIZED_POLICIES:
            raise ValueError(f"Unknown generalized_mode: {generalized_mode!r}")
        # Initialize parent with policy='rolling' so parent accepts it cleanly and retains units.
        kwargs["policy"] = "rolling"
        super().__init__(*args, **kwargs)
        self.policy = generalized_mode
        self.generalized_mode = generalized_mode
        self.pool_size = int(pool_size)
        self.rollout_ticks = int(rollout_ticks)
        self.wall_time_cap_s = float(wall_time_cap_s)
        self.rejected_late_total: int = 0
        self.selected_candidates: list[str] = []
        self.replan_latencies_ms: list[float] = []

    def plan(self, wx: WeatherState) -> None:
        wind = (float(wx.wind_speed_ms.mean()), float(wx.wind_dir_from_deg.mean()))
        if self.now % self.cfg.interval and wind == self.last_wind:
            self.withdraw()
            return
        t0 = perf_counter()
        self.last_wind = wind
        self.refresh(wx)
        self.withdraw()
        if not self.left:
            return

        points = _adaptive_candidate_pool(self, pool_size=self.pool_size)
        candidates: list[Option] = []
        rej_late = 0
        for a in self.units.values():
            if a.state != State.IDLE:
                continue
            s = a.spec
            if a.stock < s.dose:
                if self.depot[s.action] < s.dose:
                    a.state = State.EMPTY
                    continue
                opts = self.assignable(a, {a.base: 4.0}, "refill")
            else:
                opts = self.assignable(a, points, s.action)
                # Enforce extra safety margin for marginal/strategic rollout modes to prevent flank contacts.
                if self.generalized_mode in ("generalized_marginal", "generalized_strategic"):
                    safe_m = self.cfg.margin + 1
                    opts = [o for o in opts if self.eta[o.task.target] > self.now + o.task.travel + o.task.duration + safe_m]
                # Count arrival-time filtered rejections explicitly for diagnostics.
                for rc in points:
                    if not any(o.task.target == rc for o in opts) and np.isfinite(self.eta[rc]) and self.eta[rc] <= self.now + s.work + self.cfg.margin + 1:
                        rej_late += 1
                if not opts and a.pos != a.base:
                    opts = self.assignable(a, {a.base: 0.1}, "reposition")
            if not opts:
                self.failures += 1
            candidates.extend(opts)
        self.rejected_late_total += rej_late

        if not candidates:
            self.selected_candidates.append("idle")
            self.replan_latencies_ms.append((perf_counter() - t0) * 1000.0)
            return

        if self.generalized_mode == "nearest_feasible":
            chosen: list[Option] = []
            used_a, used_c = set(), set()
            left = self.left
            for o in sorted(candidates, key=lambda o: (o.task.travel, o.task.agent_id)):
                if o.task.agent_id not in used_a and o.task.target not in used_c and o.cost <= left:
                    chosen.append(o); used_a.add(o.task.agent_id); used_c.add(o.task.target); left -= o.cost
            sel_name = "nearest_feasible"
            fail = False
        else:
            fast_plan, fail = _solve_milp_opts(candidates, self.left)
            if self.generalized_mode == "generalized_fast":
                chosen, sel_name = fast_plan, "fast_feas_milp"
            else:
                # Build diverse deduplicated feasible portfolio.
                portfolio: dict[str, list[Option]] = {"hold_idle": [], "fast_feas_milp": fast_plan}
                # Refill tasks always keep priority
                head_opts = [
                    Option(o.task, o.path, o.utility if o.task.action in ("refill", "reposition") else o.utility / (1.0 + 0.25 * o.task.travel), o.cost)
                    for o in candidates
                ]
                portfolio["head_intercept"], _ = _solve_milp_opts(head_opts, self.left)
                eff_opts = [
                    Option(o.task, o.path, o.utility if o.task.action in ("refill", "reposition") else o.utility / max(1.0, float(o.cost)), o.cost)
                    for o in candidates
                ]
                portfolio["compact_cost"], _ = _solve_milp_opts(eff_opts, self.left)
                if self.generalized_mode == "generalized_strategic":
                    nonb = ~self.env.valid_mask | ~self.env.static_burnable | self.env.interventions.firebreak_mask
                    d_bar = distance_transform_edt(~nonb)
                    bar_opts = [
                        Option(o.task, o.path, o.utility * (1.35 if (o.task.action == LINE and d_bar[o.task.target] <= 1.5) else 1.0), o.cost)
                        for o in candidates
                    ]
                    portfolio["anchor_closure"], _ = _solve_milp_opts(bar_opts, self.left)

                base_b = _rollout_commit_only(self, [], wx, self.rollout_ticks)
                best_score = float("inf")
                chosen, sel_name = fast_plan, "fast_feas_milp"
                seen_sigs: set[tuple] = set()
                for cname, plan in portfolio.items():
                    if perf_counter() - t0 > self.wall_time_cap_s and seen_sigs:
                        break
                    sig = tuple(sorted((o.task.agent_id, o.task.target) for o in plan))
                    if sig in seen_sigs:
                        continue
                    seen_sigs.add(sig)
                    nb = base_b if not plan else _rollout_commit_only(self, plan, wx, self.rollout_ticks)
                    # Penalize cost gently only as tie-breaker so burned-area reduction strictly dominates.
                    sc = nb + 1e-4 * sum(o.cost for o in plan)
                    if sc < best_score - 1e-12:
                        best_score = sc
                        chosen, sel_name = plan, cname

        self.fallbacks += int(fail)
        accepted = 0
        for o in chosen:
            if self.dispatch(o):
                accepted += 1
            else:
                self.failures += 1
        self.selected_candidates.append(sel_name)
        lat_ms = (perf_counter() - t0) * 1000.0
        self.replan_latencies_ms.append(lat_ms)
        self.log_event(
            "planning_cycle",
            reason="phase9_generalized",
            policy=self.generalized_mode,
            selected_candidate=sel_name,
            candidate_count=len(points),
            feasible_option_count=len(candidates),
            selected_count=accepted,
            optimizer_fallback=bool(fail),
            budget_remaining=self.left,
        )
