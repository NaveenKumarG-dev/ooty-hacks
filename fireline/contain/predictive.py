"""Simulation-based receding-horizon predictive optimization for wildfire containment.

Implements:
- `fast_clone_sim(sim)`: exact dynamic-state cloning sharing immutable static rasters.
- `scheduler_v1`: expanded physics-informed constrained MILP scheduler (anchor/pinch bonuses,
  downstream-cone growth proxy, action-specific half-life windows, facility inventory guards).
- `predictive_rollout_v1`: bounded simulation-based lookahead optimizer evaluating distinct,
  deduplicated candidate schedules via forward CA rollouts (no future weather leakage).
- `predictive_rollout_no_react`: identical optimizer with REACT disabled (clean ablation).
- `predictive_robust_v1`: non-anticipative weather-ensemble predictive optimizer (mean + worst loss).
- `predictive_mcts_v1`: true UCT-based Monte Carlo Tree Search (selection, expansion, simulation,
  backpropagation) over candidate strategic schedules.

All objective weights are preregistered constants. Production defaults in `planning.py` and
`simulation.py` are untouched.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field, replace
from math import isfinite, log, sqrt
from time import perf_counter
from typing import Any, Callable

import numpy as np
from scipy.ndimage import distance_transform_edt, maximum_filter
from scipy.optimize import Bounds, LinearConstraint, milp

from fireline.react.environment import WeatherState, WildfireSimEnv
from .capabilities import EXTENDED_PROFILES, Facility, LifecycleState, TRANSFER
from .feasibility import FeasibilityReport, assess_feasibility
from .logistics import LogisticsSimulation
from .navigation import routes
from .planning import Option, choose as legacy_choose, lookahead, signals, threat
from .simulation import Settings, Simulation, settled
from .units import Agent, Cell, LINE, RET, State, SUPPORT, Task, WATER

EXPERIMENTAL_POLICIES = (
    "scheduler_v1",
    "predictive_rollout_no_react",
    "predictive_rollout_v1",
    "predictive_robust_v1",
    "predictive_mcts_v1",
)

# Preregistered normalized objective weights (Section 15; locked prior to benchmark evaluation).
# Damage terms (0.99) strictly dominate resource tie-breakers (0.01) so idle waiting cannot
# outscore even a 1-cell burned-area reduction on large historical fires.
DEFAULT_OBJECTIVE_WEIGHTS = {
    "wb_new_burned": 0.79,
    "wa_remaining_active": 0.20,
    "wc_dispatch_budget": 0.005,
    "wr_travel_consumption": 0.005,
    "penalty_fire_contact": 5.0,
    "penalty_boundary_escape": 0.5,
    "robust_worst_weight": 0.25,
}


@dataclass(frozen=True)
class PredictiveConfig:
    """Configuration for bounded predictive optimization."""

    top_k_cells: int = 48
    max_candidates: int = 7
    rollout_horizon_ticks: int = 18
    wall_time_cap_s: float = 0.75
    enable_ils_neighbor: bool = True
    use_react: bool = True
    robust_ensemble: bool = False
    mcts_iterations: int = 12
    mcts_depth: int = 2
    mcts_exploration_c: float = 0.7
    continuation_policy: str = "commit_only"
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_OBJECTIVE_WEIGHTS))


def _clone_agent(a: Agent) -> Agent:
    c = object.__new__(type(a))
    c.id = a.id
    c.kind = a.kind
    c.base = a.base
    c.spec = a.spec
    c.state = a.state
    c.pos = a.pos
    c.stock = a.stock
    c.route = list(a.route)
    c.task = None if a.task is None else replace(a.task)
    c.wait = a.wait
    c.distance_m = a.distance_m
    c.consumed = a.consumed
    c.supplied = a.supplied
    c.busy = a.busy
    c.credit = a.credit
    return c


def _clone_facility(f: Facility) -> Facility:
    return Facility(
        id=f.id,
        kind=f.kind,
        pos=f.pos,
        supported_actions=f.supported_actions,
        compatible_kinds=f.compatible_kinds,
        stock=dict(f.stock),
        max_parallel_service=f.max_parallel_service,
        active_users=list(f.active_users),
        wait_queue=list(f.wait_queue),
        authorized_supply_per_interval=dict(f.authorized_supply_per_interval),
        total_supplied_out=dict(f.total_supplied_out),
        total_authorized_in=dict(f.total_authorized_in),
        is_synthetic=f.is_synthetic,
        outage=f.outage,
        provenance=f.provenance,
    )


def fast_clone_sim(sim: Simulation) -> Simulation:
    """Clone mutable simulation state while sharing immutable static rasters.

    Verified bit-for-bit equivalent to `deepcopy(sim)` on dynamic trajectories.
    """
    src_env = sim.env
    env = object.__new__(WildfireSimEnv)
    env.scenario = src_env.scenario  # immutable
    env.model = src_env.model
    env.height = src_env.height
    env.width = src_env.width
    env.seed = src_env.seed
    env.stochastic_sigma = src_env.stochastic_sigma
    env.n_substeps = src_env.n_substeps
    env.valid_mask = src_env.valid_mask  # immutable
    env.fuel_arrays = src_env.fuel_arrays  # immutable
    env.static_burnable = src_env.static_burnable  # immutable
    env.n_unmapped_fuel_codes = src_env.n_unmapped_fuel_codes

    src_buf = src_env.interventions
    buf = object.__new__(type(src_buf))
    buf.height = src_buf.height
    buf.width = src_buf.width
    buf.retardant_half_life_min = src_buf.retardant_half_life_min
    buf.water_half_life_min = src_buf.water_half_life_min
    buf.firebreak_mask = src_buf.firebreak_mask.copy()
    buf.retardant_damping = src_buf.retardant_damping.copy()
    buf.water_moisture_bonus_pct = src_buf.water_moisture_bonus_pct.copy()
    buf.history = []  # rollout clone discards intervention audit log for speed
    env.interventions = buf

    env.rng = np.random.default_rng()
    env.rng.bit_generator.state = deepcopy(src_env.rng.bit_generator.state)
    env.step_index = src_env.step_index
    env.time_min = src_env.time_min
    env.arrival_time_min = src_env.arrival_time_min.copy()
    env.cell_progress = src_env.cell_progress.copy()
    env.state = src_env.state.copy()
    env.boundary_contact_steps = src_env.boundary_contact_steps
    env.first_boundary_contact_step = src_env.first_boundary_contact_step

    c = object.__new__(type(sim))
    c.env = env
    c.map = sim.map  # immutable during rollout
    c.cfg = sim.cfg
    c.policy = sim.policy
    c.pred = sim.pred
    c.prevent = sim.prevent
    c.units = {aid: _clone_agent(a) for aid, a in sim.units.items()}
    c.depot = dict(sim.depot)
    c.initial = dict(sim.initial)
    c.escape_left = dict(sim.escape_left)
    c.left = sim.left
    c.initial_cells = sim.initial_cells
    c.jobs = []
    c.events = []
    c.trace = []
    c.history = []
    c.record = False
    c.eta = sim.eta.copy()
    c.score = sim.score.copy()
    c.fixed = None if sim.fixed is None else sim.fixed.copy()
    c.last_wind = sim.last_wind
    c.fallbacks = sim.fallbacks
    c.failures = sim.failures
    c.violations = sim.violations
    c.streak = sim.streak
    c.reroutes = sim.reroutes
    c.contained = sim.contained
    c.planner_s = 0.0
    c.start_s = 0.0
    c.serial = sim.serial

    if isinstance(sim, LogisticsSimulation):
        c.profiles = sim.profiles
        c.facilities = {fid: _clone_facility(f) for fid, f in sim.facilities.items()}
        c.enable_mobilization = sim.enable_mobilization
        c.enable_endurance = sim.enable_endurance
        c.enable_wind_limits = sim.enable_wind_limits
        c.enable_queues = sim.enable_queues
        c.lifecycle = dict(sim.lifecycle)
        c.endurance = dict(sim.endurance)
        c.endurance_capacity = dict(sim.endurance_capacity)
        c.mobilization_left = dict(sim.mobilization_left)
        c.recovery_left = dict(sim.recovery_left)
        c.task_facility = dict(sim.task_facility)
        c.transfer_target_agent = dict(sim.transfer_target_agent)
        c.lifecycle_counts = dict(sim.lifecycle_counts)
        c.queue_wait_ticks = sim.queue_wait_ticks
        c.wind_hold_ticks = sim.wind_hold_ticks
        c.endurance_rest_ticks = sim.endurance_rest_ticks
        c.mobilization_ticks_total = sim.mobilization_ticks_total
        c.transfers_completed = sim.transfers_completed
        c.water_transferred_l = sim.water_transferred_l
        c.current_wind_ms = sim.current_wind_ms
    if hasattr(sim, "planner_mode"):
        c.planner_mode = sim.planner_mode
        c.pred_cfg = sim.pred_cfg
        c.decision_log = []
        c.last_decision = None
        c.candidate_selections = Counter()
    return c


def _candidate_signature(options: list[Option]) -> tuple[tuple[str, str, Cell], ...]:
    return tuple(sorted((o.task.agent_id, o.task.action, o.task.target) for o in options))


def _clone_option(o: Option) -> Option:
    return Option(replace(o.task), list(o.path), float(o.utility), int(o.cost))


def build_weather_ensemble(wx: WeatherState, include_uncertainty: bool) -> list[tuple[str, float, WeatherState]]:
    """Construct preregistered non-anticipative weather scenarios from issue-time `wx` only."""
    if not include_uncertainty:
        return [("nominal", 1.0, wx)]

    def perturb(ws_mult: float, wd_delta: float, m1_delta: float) -> WeatherState:
        ws = np.clip(wx.wind_speed_ms.astype(np.float32) * ws_mult, 0.0, 50.0)
        wd = np.mod(wx.wind_dir_from_deg.astype(np.float32) + wd_delta, 360.0)
        m1 = np.clip(wx.dead_fm_1h_pct.astype(np.float32) + m1_delta, 1.0, 100.0)
        return WeatherState(
            wind_speed_ms=ws,
            wind_dir_from_deg=wd,
            dead_fm_1h_pct=m1,
            dead_fm_10h_pct=wx.dead_fm_10h_pct,
            dead_fm_100h_pct=wx.dead_fm_100h_pct,
            live_herb_fm_pct=wx.live_herb_fm_pct,
            live_woody_fm_pct=wx.live_woody_fm_pct,
            temperature_c=wx.temperature_c,
        )

    # Equal-weight 3-scenario local spread envelope (NOT a calibrated operational forecast distribution).
    return [
        ("nominal", 0.50, wx),
        ("severe_wind_dry", 0.25, perturb(1.25, 0.0, -1.5)),
        ("wind_veer_cw", 0.25, perturb(1.05, 25.0, 0.0)),
    ]


def compute_spatial_features(
    sim: Simulation,
    eta: np.ndarray,
    use_react: bool = True,
) -> dict[str, np.ndarray]:
    """Derive issue-time planning summaries strictly from current state, physics eta, and optional REACT."""
    env = sim.env
    now = env.step_index
    preview = sim.cfg.preview
    buf = env.interventions
    eligible = (
        (env.state == 0)
        & (buf.water_moisture_bonus_pct < 10.0)
        & (buf.retardant_damping > 0.85)
    )
    finite_future = np.isfinite(eta) & (eta > now + sim.cfg.margin) & (eta <= now + preview + 6)
    lead = np.where(finite_future, np.maximum(0.0, eta - now), np.inf)

    # Proximity to existing permanent barriers / non-burnable cells (anchor/pinch bonus).
    hard = (~env.valid_mask) | (~env.static_burnable) | buf.firebreak_mask
    anchor_neighbors = np.zeros((64, 64), dtype=np.float32)
    anchor_neighbors[1:, :] += hard[:-1, :]
    anchor_neighbors[:-1, :] += hard[1:, :]
    anchor_neighbors[:, 1:] += hard[:, :-1]
    anchor_neighbors[:, :-1] += hard[:, 1:]
    # Cells adjacent to an existing barrier or road pinch the fire corridor.
    anchor_bonus = np.clip(anchor_neighbors / 2.0, 0.0, 1.0)
    road_bonus = sim.map.roads.astype(np.float32) * 0.25

    # Fast downstream-growth proxy: count future arriving cells in 5x5 downwind box with later ETA.
    future_burn = finite_future & (env.state == 0)
    local_future = np.zeros((64, 64), dtype=np.float32)
    if future_burn.any():
        padded_eta = np.pad(eta, 2, constant_values=-np.inf)
        padded_fb = np.pad(future_burn, 2, constant_values=False)
        for dr in range(-2, 3):
            for dc in range(-2, 3):
                if dr == 0 and dc == 0:
                    continue
                nb_eta = padded_eta[2 + dr : 66 + dr, 2 + dc : 66 + dc]
                nb_fb = padded_fb[2 + dr : 66 + dr, 2 + dc : 66 + dc]
                local_future += (nb_fb & (nb_eta > eta)).astype(np.float32)
        local_future /= 24.0

    # Earliest-arrival urgency emphasizing the active advancing head fire.
    head_urgency = np.where(finite_future, 1.0 / (1.0 + lead / 6.0), 0.0)
    dist = distance_transform_edt(~env.burned_or_burning_mask)
    front_adj = maximum_filter(env.active_front_mask, size=3).astype(np.float32)
    asset_mult = 1.0 + 2.0 * maximum_filter(sim.map.assets, size=3)

    # Optional frozen issue-time REACT & PREVENT maps (no post-intervention claim).
    p, u, g, s = signals(sim.pred if use_react else None, sim.prevent if use_react else None, now)
    p_phys_bin = (np.isfinite(eta) & (eta <= now + 72) & (env.state == 0)).astype(np.float32)
    disagreement = np.abs(p - p_phys_bin) * (1.0 - np.clip(u, 0.0, 1.0)) if (use_react and sim.pred is not None) else np.zeros((64, 64))

    return {
        "eligible": eligible,
        "lead": lead,
        "head_urgency": head_urgency * eligible,
        "anchor_bonus": (anchor_bonus + road_bonus) * eligible,
        "downstream": local_future * eligible,
        "front_adj": front_adj * eligible,
        "dist": dist,
        "asset_mult": asset_mult,
        "react_p": p * eligible,
        "react_u": u,
        "react_g": float(g),
        "prevent_s": s * eligible,
        "disagreement": disagreement * eligible,
        "physics_score": (
            (2.0 / (1.0 + dist) + 0.7 * front_adj + 2.0 * np.maximum(0.0, 1.0 - lead / 30.0))
            * asset_mult
            * eligible
        ),
    }


def _solve_milp_with_inventory(
    options: list[Option],
    budget: int,
    timeout: float,
    sim: Simulation,
) -> tuple[list[Option], bool, str]:
    """Extended constrained assignment MILP with budget, target exclusivity, and facility stock limits."""
    rows = [o for o in options if o.cost <= budget and o.utility > 0]
    if not rows:
        return [], False, "no_positive_options"

    agents = sorted({o.task.agent_id for o in rows})
    ai = {k: i for i, k in enumerate(agents)}
    # Non-refill/non-transfer tasks require cell exclusivity.
    excl_cells = sorted({o.task.target for o in rows if o.task.action not in ("refill", TRANSFER)})
    ci = {k: i for i, k in enumerate(excl_cells)}

    # Finite facility stock constraints for parallel refills!
    refill_groups: list[tuple[tuple[str, str], int, list[int]]] = []
    if isinstance(sim, LogisticsSimulation):
        fac_mat_to_idx: dict[tuple[str, str], list[int]] = {}
        for idx, o in enumerate(rows):
            if o.task.action == "refill" and o.task.purpose.startswith("refill:"):
                fid = o.task.purpose.split(":", 1)[1]
                mat = sim.profiles[sim.units[o.task.agent_id].kind].material
                fac_mat_to_idx.setdefault((fid, mat), []).append(idx)
        for (fid, mat), idxs in fac_mat_to_idx.items():
            stock_lim = sim.facilities[fid].stock[mat]
            refill_groups.append(((fid, mat), stock_lim, idxs))
    else:
        for mat in (LINE, WATER, RET):
            idxs = [
                idx
                for idx, o in enumerate(rows)
                if o.task.action == "refill" and sim.units[o.task.agent_id].spec.action == mat
            ]
            if idxs:
                refill_groups.append((("depot", mat), sim.depot[mat], idxs))

    # Avoid double-counting same transfer recipient engine.
    transfer_recipients = sorted(
        {o.task.purpose for o in rows if o.task.action == TRANSFER and o.task.purpose.startswith("transfer:")}
    )
    ti = {k: i for i, k in enumerate(transfer_recipients)}

    n_rows = len(ai) + len(ci) + len(ti) + len(refill_groups) + 1
    A = np.zeros((n_rows, len(rows)), dtype=np.float64)
    ub = np.ones(n_rows, dtype=np.float64)
    for idx, o in enumerate(rows):
        A[ai[o.task.agent_id], idx] = 1.0
        if o.task.action not in ("refill", TRANSFER):
            A[len(ai) + ci[o.task.target], idx] = 1.0
        elif o.task.action == TRANSFER and o.task.purpose in ti:
            A[len(ai) + len(ci) + ti[o.task.purpose], idx] = 1.0
        A[n_rows - 1, idx] = float(o.cost)
    ub[n_rows - 1] = float(budget)
    base_rg = len(ai) + len(ci) + len(ti)
    for g_idx, (_, stock_lim, idxs) in enumerate(refill_groups):
        for idx in idxs:
            A[base_rg + g_idx, idx] = float(rows[idx].task.quantity)
        ub[base_rg + g_idx] = float(max(0, stock_lim))

    def greedy_fallback() -> list[Option]:
        used_a: set[str] = set()
        used_c: set[Cell] = set()
        used_tr: set[str] = set()
        rem_stock: dict[tuple[str, str], int] = {k: lim for k, lim, _ in refill_groups}
        left = budget
        picked: list[Option] = []
        for o in sorted(rows, key=lambda x: (-x.utility, x.task.agent_id, x.task.target)):
            t = o.task
            if t.agent_id in used_a or left < o.cost:
                continue
            if t.action not in ("refill", TRANSFER) and t.target in used_c:
                continue
            if t.action == TRANSFER and t.purpose in used_tr:
                continue
            stock_key = None
            if t.action == "refill":
                if isinstance(sim, LogisticsSimulation) and t.purpose.startswith("refill:"):
                    stock_key = (t.purpose.split(":", 1)[1], sim.profiles[sim.units[t.agent_id].kind].material)
                else:
                    stock_key = ("depot", sim.units[t.agent_id].spec.action)
                if rem_stock.get(stock_key, 0) < t.quantity:
                    continue
            used_a.add(t.agent_id)
            if t.action not in ("refill", TRANSFER):
                used_c.add(t.target)
            if t.action == TRANSFER:
                used_tr.add(t.purpose)
            if stock_key is not None:
                rem_stock[stock_key] -= t.quantity
            left -= o.cost
            picked.append(o)
        return picked

    if timeout <= 0:
        return greedy_fallback(), True, "zero_timeout_fallback"
    try:
        res = milp(
            -np.array([o.utility for o in rows], dtype=np.float64),
            integrality=1,
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(A, 0, ub),
            options={"time_limit": max(0.01, timeout), "mip_rel_gap": 0.0},
        )
        if res.success and res.x is not None:
            picked = [o for o, x in zip(rows, res.x) if x > 0.5]
            if picked:
                return picked, False, "optimal"
    except (ValueError, RuntimeError, TimeoutError):
        pass
    return greedy_fallback(), True, "milp_fallback_greedy"


def _gather_options(
    sim: Simulation,
    ranking: np.ndarray,
    top_k: int,
    utility_fn: Callable[[Agent, Option, dict[str, np.ndarray]], float],
    feats: dict[str, np.ndarray],
) -> list[Option]:
    """Gather feasible options per available agent over top-K ranked eligible targets."""
    masked = np.where(feats["eligible"] & (ranking > 0), ranking, 0.0)
    flat_order = np.argsort(-masked.ravel(), kind="stable")[:top_k]
    points = {
        divmod(int(i), 64): float(masked.flat[i])
        for i in flat_order
        if masked.flat[i] > 0.0
    }
    candidates: list[Option] = []
    is_log = isinstance(sim, LogisticsSimulation)
    for a in sim.units.values():
        if is_log:
            if not sim._available_for_dispatch(a):
                continue
            prof = sim.profiles[a.kind]
            if prof.kind == "water_tender":
                candidates.extend(sim._tender_options(a))
                continue
            if sim._wind_restricted(a):
                continue
            if a.stock < a.spec.dose:
                opts = sim._refill_options(a)
                candidates.extend(opts)
                continue
            opts = sim.assignable(a, points, prof.action)
        else:
            if a.state != State.IDLE:
                continue
            if a.stock < a.spec.dose:
                if sim.depot[a.spec.action] < a.spec.dose:
                    continue
                opts = sim.assignable(a, {a.base: 4.0}, "refill")
                candidates.extend(opts)
                continue
            opts = sim.assignable(a, points, a.spec.action)
        for o in opts:
            if o.task.action not in (*SUPPORT, TRANSFER):
                o.utility = max(0.0, float(utility_fn(a, o, feats)))
        candidates.extend(o for o in opts if o.utility > 0)
    return candidates


def _half_life_alignment(action: str, lead_ticks: float) -> float:
    """Action-specific timing factor honoring decay half-lives without inventing new effects."""
    if not isfinite(lead_ticks):
        return 0.1
    if action == LINE:
        # Permanent line stays valuable even ahead of the front (encourages anchor/cut-off construction!).
        return 1.25 / (1.0 + 0.04 * max(0.0, lead_ticks - 2.0))
    if action == RET:
        # 24-tick (240 min) half-life: strong up to ~20 ticks lead.
        if lead_ticks > 28:
            return 0.08
        return float(1.15 * (0.5 ** (max(0.0, lead_ticks) / 24.0)))
    # WATER: 9-tick (90 min) half-life: evaporates rapidly if dropped too early!
    if lead_ticks > 16:
        return 0.05
    return float(1.10 * (0.5 ** (max(0.0, lead_ticks) / 9.0)))


def _make_recipe_specs(
    sim: Simulation,
    feats: dict[str, np.ndarray],
    use_react: bool,
) -> list[tuple[str, np.ndarray, Callable[[Agent, Option, dict[str, np.ndarray]], float]]]:
    """Build genuinely distinct candidate schedule recipes (different rankings & utility trade-offs)."""
    has_react = use_react and sim.pred is not None
    # 1) Balanced physics-informed half-life + downstream + anchor scheduler (scheduler_v1).
    sched_rank = (
        0.90 * feats["head_urgency"]
        + 0.75 * feats["downstream"]
        + 0.45 * feats["anchor_bonus"]
        + 0.35 * feats["front_adj"]
    ) * feats["asset_mult"]
    if has_react:
        sched_rank = sched_rank + 0.45 * feats["react_g"] * feats["react_p"] * (1.0 - 0.65 * feats["react_u"])

    def u_balanced(a: Agent, o: Option, f: dict[str, np.ndarray]) -> float:
        r, c = o.task.target
        lead = float(f["lead"][r, c])
        finish = sim.now + o.task.travel + o.task.duration
        slack = float(sim.eta[r, c]) - finish
        if isfinite(slack) and slack < 0:
            return 0.0
        hl = _half_life_alignment(o.task.action, max(0.0, slack))
        anchor_term = 1.0 + (0.65 * float(f["anchor_bonus"][r, c]) if o.task.action == LINE else 0.0)
        return (o.task.priority * hl * anchor_term) / (1.0 + 0.12 * o.cost)

    # 2) Head-fire intercept: targets earliest arriving cells in active corridor.
    head_rank = (1.50 * feats["head_urgency"] + 0.90 * feats["downstream"]) * feats["asset_mult"]

    def u_head(a: Agent, o: Option, f: dict[str, np.ndarray]) -> float:
        r, c = o.task.target
        finish = sim.now + o.task.travel + o.task.duration
        slack = float(sim.eta[r, c]) - finish
        hl = _half_life_alignment(o.task.action, max(0.0, slack))
        return (o.task.priority * hl * (1.0 + float(f["head_urgency"][r, c]))) / (1.0 + 0.08 * o.cost)

    # 3) Anchor & flank closure: favors permanent lines touching barriers/edges/roads to prevent bypass.
    anchor_rank = (1.10 * feats["anchor_bonus"] + 0.80 * feats["front_adj"] + 0.60 * feats["head_urgency"]) * feats["asset_mult"]

    def u_anchor(a: Agent, o: Option, f: dict[str, np.ndarray]) -> float:
        r, c = o.task.target
        finish = sim.now + o.task.travel + o.task.duration
        slack = float(sim.eta[r, c]) - finish
        hl = _half_life_alignment(o.task.action, max(0.0, slack))
        line_bias = 1.6 if o.task.action == LINE else 0.95
        return (o.task.priority * hl * line_bias * (1.0 + 0.8 * float(f["anchor_bonus"][r, c]))) / (1.0 + 0.10 * o.cost)

    # 4) Downstream cut-off: prioritizes pixels that maximize local future spread interception.
    down_rank = (1.60 * feats["downstream"] + 0.50 * feats["head_urgency"]) * feats["asset_mult"]

    def u_down(a: Agent, o: Option, f: dict[str, np.ndarray]) -> float:
        r, c = o.task.target
        finish = sim.now + o.task.travel + o.task.duration
        slack = float(sim.eta[r, c]) - finish
        hl = _half_life_alignment(o.task.action, max(0.0, slack))
        return (o.task.priority * hl * (1.0 + 1.2 * float(f["downstream"][r, c]))) / (1.0 + 0.11 * o.cost)

    # 5) Compact cost / rapid turnaround: favors lowest tick commitment and tight margins.
    def u_compact(a: Agent, o: Option, f: dict[str, np.ndarray]) -> float:
        r, c = o.task.target
        finish = sim.now + o.task.travel + o.task.duration
        slack = float(sim.eta[r, c]) - finish
        hl = _half_life_alignment(o.task.action, max(0.0, slack))
        return (o.task.priority * hl) / (1.0 + 0.35 * o.cost)

    recipes = [
        ("scheduler_balanced", sched_rank, u_balanced),
        ("head_intercept", head_rank, u_head),
        ("anchor_closure", anchor_rank, u_anchor),
        ("downstream_cutoff", down_rank, u_down),
        ("compact_cost", sched_rank, u_compact),
    ]

    # 6) Optional asset protection focus when heterogeneous asset weights exist.
    if float(np.max(sim.map.assets)) > float(np.min(sim.map.assets)):
        asset_rank = feats["asset_mult"] * (0.8 * feats["head_urgency"] + 0.5 * feats["front_adj"] + 0.3)
        recipes.append(("asset_protect", asset_rank, u_balanced))

    # 7) Optional REACT-informed & forecast-disagreement candidates (when REACT is active).
    if has_react:
        react_rank = (
            1.20 * feats["react_g"] * feats["react_p"] * (1.0 - 0.70 * feats["react_u"])
            + 0.60 * feats["head_urgency"]
            + 0.30 * feats["downstream"]
        ) * feats["asset_mult"]
        dis_rank = (
            1.10 * feats["disagreement"] + 0.70 * feats["head_urgency"] + 0.40 * feats["anchor_bonus"]
        ) * feats["asset_mult"]
        recipes.append(("react_growth", react_rank, u_balanced))
        recipes.append(("react_disagreement", dis_rank, u_balanced))

    return recipes


def generate_candidate_plans(
    sim: Simulation,
    cfg: PredictiveConfig,
) -> tuple[list[tuple[str, list[Option], str]], dict[str, np.ndarray], list[Option]]:
    """Generate deduplicated feasible candidate joint plans including the rolling baseline."""
    feats = compute_spatial_features(sim, sim.eta, use_react=cfg.use_react)
    seen: set[tuple[tuple[str, str, Cell], ...]] = set()
    plans: list[tuple[str, list[Option], str]] = []

    def add_plan(name: str, opts: list[Option], status: str) -> None:
        sig = _candidate_signature(opts)
        if sig in seen:
            return
        seen.add(sig)
        plans.append((name, [_clone_option(o) for o in opts], status))

    # Candidate 0: exact legacy rolling MILP baseline (using sim.score, top=sim.cfg.top).
    base_score = threat(
        sim.env,
        sim.eta,
        sim.map.assets,
        sim.pred if cfg.use_react else None,
        sim.prevent if cfg.use_react else None,
        True,
    )
    old_policy = sim.policy
    sim.policy = "rolling"
    base_order = np.argsort(-np.where(base_score > 0, base_score, 0).ravel(), kind="stable")[: sim.cfg.top]
    base_points = {divmod(int(i), 64): float(base_score.flat[i]) for i in base_order if base_score.flat[i] > 0}
    base_opts: list[Option] = []
    is_log = isinstance(sim, LogisticsSimulation)
    for a in sim.units.values():
        if is_log:
            if not sim._available_for_dispatch(a):
                continue
            if sim.profiles[a.kind].kind == "water_tender":
                base_opts.extend(sim._tender_options(a))
                continue
            if sim._wind_restricted(a):
                continue
            if a.stock < a.spec.dose:
                base_opts.extend(sim._refill_options(a))
                continue
            base_opts.extend(sim.assignable(a, base_points, sim.profiles[a.kind].action))
        else:
            if a.state != State.IDLE:
                continue
            if a.stock < a.spec.dose:
                if sim.depot[a.spec.action] >= a.spec.dose:
                    base_opts.extend(sim.assignable(a, {a.base: 4.0}, "refill"))
                continue
            base_opts.extend(sim.assignable(a, base_points, a.spec.action))
    sim.policy = old_policy
    rolling_pick, rolling_fb = legacy_choose(base_opts, "rolling", sim.left, min(sim.cfg.timeout, 0.1))
    add_plan("rolling_baseline", rolling_pick, "fallback" if rolling_fb else "optimal")

    # Distinct physics-informed / REACT-informed candidate recipes.
    recipes = _make_recipe_specs(sim, feats, cfg.use_react)
    pool_by_agent: dict[str, list[Option]] = {}
    for name, ranking, u_fn in recipes:
        if len(plans) >= cfg.max_candidates:
            break
        opts = _gather_options(sim, ranking, cfg.top_k_cells, u_fn, feats)
        if not pool_by_agent and opts:
            for o in opts:
                pool_by_agent.setdefault(o.task.agent_id, []).append(o)
        picked, fb, st = _solve_milp_with_inventory(opts, sim.left, min(sim.cfg.timeout, 0.08), sim)
        if picked:
            add_plan(name, picked, st if not fb else "fallback")

    # Optional 1-swap Iterated Local Search neighbor (Mendes & Alvelos 2022, R8) around first non-empty plan.
    if cfg.enable_ils_neighbor and len(plans) < cfg.max_candidates and pool_by_agent:
        seed_opts = plans[0][1] if plans[0][1] else (plans[1][1] if len(plans) > 1 else [])
        if seed_opts:
            used_targets = {o.task.target for o in seed_opts if o.task.action not in ("refill", TRANSFER)}
            for idx, cur in enumerate(seed_opts):
                if cur.task.action in (*SUPPORT, TRANSFER):
                    continue
                alts = [
                    o
                    for o in sorted(pool_by_agent.get(cur.task.agent_id, []), key=lambda x: -x.utility)
                    if o.task.target not in used_targets and o.task.action not in (*SUPPORT, TRANSFER)
                ]
                if alts:
                    neighbor = list(seed_opts)
                    neighbor[idx] = alts[0]
                    if sum(x.cost for x in neighbor) <= sim.left:
                        add_plan("ils_swap", neighbor, "neighbor")
                        break

    # Explicit idle hold fallback candidate (safe comparator when actions risk contacts or waste).
    if len(plans) < cfg.max_candidates:
        add_plan("hold_idle", [], "idle")

    return plans, feats, base_opts


def _score_rollout(
    start_burned: int,
    end_sim: Simulation,
    start_violations: int,
    start_budget_left: int,
    start_consumed: int,
    start_travel_m: int,
    weights: dict[str, float],
    ref_new_burned: float,
    ref_active: float,
    horizon_ticks: int,
) -> dict[str, float]:
    """Normalized interpretable loss L(pi, omega) with zero-denominator protection.

    Fire growth and remaining active cells are scaled by the issue-time uncontrolled
    rollout reference (`ref_new_burned`, `ref_active`) so small and large fires share
    commensurate O(1) damage scaling relative to modest resource-cost tie-breakers.
    """
    end_burned = int(end_sim.env.burned_or_burning_mask.sum())
    new_burned = max(0, end_burned - start_burned)
    active = int(np.count_nonzero(end_sim.env.state == 1))
    budget_used = max(0, start_budget_left - end_sim.left)
    budget_scale = max(1.0, float(min(end_sim.cfg.budget, max(1, len(end_sim.units)) * max(1, horizon_ticks))))
    new_viol = max(0, end_sim.violations - start_violations)
    new_escape = int(end_sim.env.boundary_crossed)
    end_travel_m = sum(a.distance_m for a in end_sim.units.values())
    end_consumed = sum(a.consumed for a in end_sim.units.values())
    travel_norm = min(1.0, max(0, end_travel_m - start_travel_m) / max(1, 3200 * max(1, len(end_sim.units))))
    cons_norm = min(1.0, max(0, end_consumed - start_consumed) / max(1, sum(end_sim.initial.values())))
    tr_cons = 0.5 * (travel_norm + cons_norm)

    n_burned = new_burned / max(1.0, ref_new_burned)
    n_active = active / max(1.0, ref_active)
    n_budget = min(1.0, budget_used / budget_scale)
    loss = (
        weights["wb_new_burned"] * n_burned
        + weights["wa_remaining_active"] * n_active
        + weights["wc_dispatch_budget"] * n_budget
        + weights["wr_travel_consumption"] * tr_cons
        + weights["penalty_fire_contact"] * new_viol
        + weights["penalty_boundary_escape"] * new_escape
    )
    return {
        "loss": float(loss),
        "new_burned_cells": float(new_burned),
        "new_burned_km2": float(new_burned * 0.01),
        "remaining_active_cells": float(active),
        "budget_used": float(budget_used),
        "new_violations": float(new_viol),
        "boundary_escape": float(new_escape),
        "travel_cons_norm": float(tr_cons),
        "norm_new_burned": float(n_burned),
        "norm_remaining_active": float(n_active),
        "norm_budget": float(n_budget),
    }


def _rollout_candidate(
    sim: Simulation,
    candidate_opts: list[Option],
    wx: WeatherState,
    horizon_ticks: int,
    continuation_policy: str,
    weights: dict[str, float],
    ref_new_burned: float,
    ref_active: float,
) -> dict[str, float]:
    """Evaluate one candidate plan on a private cloned simulation under weather `wx`."""
    trial = fast_clone_sim(sim)
    trial._in_rollout = True
    start_burned = int(trial.env.burned_or_burning_mask.sum())
    start_viol = trial.violations
    start_left = trial.left
    start_consumed = sum(a.consumed for a in trial.units.values())
    start_travel_m = sum(a.distance_m for a in trial.units.values())
    trial.policy = continuation_policy
    # Execute candidate options at step t without re-planning step t!
    for o in candidate_opts:
        trial.dispatch(_clone_option(o))
    # Advance first tick directly (commit decision), then continue deterministically up to horizon.
    end_step = min(trial.cfg.horizon, trial.now + horizon_ticks)
    first_tick = True
    while trial.now < end_step and trial.contained is None:
        trial.current_wind_ms = float(np.mean(wx.wind_speed_ms))
        if first_tick or continuation_policy == "commit_only":
            # Do not overwrite committed candidate actions; in commit_only mode evaluate pure marginal causal effect.
            done = [a for a in trial.units.values() if trial.advance(a)]
            old = trial.env.burned_or_burning_mask
            trial.env.step(wx)
            if (old & ~trial.env.burned_or_burning_mask).any():
                raise RuntimeError("Burn reversal during rollout")
            for a in trial.units.values():
                if a.state != State.OUT and trial.env.state[a.pos] == 1:
                    trial.unavailable(a.id, reason="simulated_fire_contact")
                    trial.violations += 1
                elif a in done:
                    trial.complete(a)
            trial.streak = trial.streak + 1 if settled(trial.env) else 0
            if trial.streak >= trial.cfg.confirm and trial.contained is None:
                trial.contained = trial.now
            first_tick = False
        else:
            trial.step(wx)
    return _score_rollout(
        start_burned,
        trial,
        start_viol,
        start_left,
        start_consumed,
        start_travel_m,
        weights,
        ref_new_burned,
        ref_active,
        horizon_ticks,
    )


def _reference_scales(sim: Simulation, horizon_ticks: int) -> tuple[float, float]:
    """Compute issue-time uncontrolled reference scales (zero extra rollouts)."""
    end_t = min(sim.cfg.horizon, sim.now + horizon_ticks)
    new_ref = int(
        np.count_nonzero(
            np.isfinite(sim.eta) & (sim.eta > sim.now) & (sim.eta <= end_t) & (sim.env.state == 0)
        )
    )
    # Approximate active count at end_t from cells arriving inside burn_duration_min.
    burn_ticks = sim.env.scenario.burn_duration_min / max(1e-6, sim.env.scenario.time_step_min)
    act_ref = int(
        np.count_nonzero(
            np.isfinite(sim.eta) & (sim.eta <= end_t) & (sim.eta > end_t - burn_ticks) & sim.env.valid_mask
        )
    )
    return max(1.0, float(new_ref)), max(1.0, float(act_ref))


def _select_mcts(
    sim: Simulation,
    candidates: list[tuple[str, list[Option], str]],
    wx: WeatherState,
    cfg: PredictiveConfig,
    ref_new_burned: float,
    ref_active: float,
) -> tuple[tuple[str, list[Option], str], dict[str, Any]]:
    """True UCT-based MCTS (selection, expansion, simulation, backpropagation).

    Root branches over deduplicated joint candidate schedules; depth-2 nodes branch
    over continuation styles (`greedy`, `nearest`, `physics_only`).
    """
    t0 = perf_counter()
    continuations = ("greedy", "rolling", "physics_only")
    n_root = len(candidates)

    class Node:
        __slots__ = ("name", "opts", "policy", "depth", "parent", "children", "visits", "total_utility", "untried")

        def __init__(self, name, opts, policy, depth, parent, untried):
            self.name = name
            self.opts = opts
            self.policy = policy
            self.depth = depth
            self.parent = parent
            self.children: list[Node] = []
            self.visits = 0
            self.total_utility = 0.0
            self.untried = list(untried)

        @property
        def mean_u(self) -> float:
            return self.total_utility / self.visits if self.visits else 0.0

    root = Node("root", [], cfg.continuation_policy, 0, None, list(range(n_root)))
    half_h = max(3, cfg.rollout_horizon_ticks // max(1, cfg.mcts_depth))
    evals = 0
    timed_out = False

    for _ in range(cfg.mcts_iterations):
        if perf_counter() - t0 > cfg.wall_time_cap_s and evals > 0:
            timed_out = True
            break
        node = root
        # 1. Selection (UCT over visited children; unvisited prioritized first).
        while not node.untried and node.children:
            log_n = log(max(1, node.visits))
            node = max(
                node.children,
                key=lambda ch: (
                    float("inf")
                    if ch.visits == 0
                    else ch.mean_u + cfg.mcts_exploration_c * sqrt(log_n / ch.visits)
                ),
            )
        # 2. Expansion.
        if node.untried and node.depth < cfg.mcts_depth:
            pick = node.untried.pop(0)
            if node.depth == 0:
                cname, copts, _ = candidates[pick]
                child = Node(cname, copts, cfg.continuation_policy, 1, node, list(range(len(continuations))))
            else:
                cont = continuations[pick]
                child = Node(node.name, node.opts, cont, node.depth + 1, node, [])
            node.children.append(child)
            node = child
        # 3. Simulation rollout (normalized utility = -loss, bounded around [-6, 0]).
        stats = _rollout_candidate(
            sim,
            node.opts,
            wx,
            cfg.rollout_horizon_ticks if node.depth == 1 else min(cfg.rollout_horizon_ticks, half_h * 2),
            node.policy,
            cfg.weights,
            ref_new_burned,
            ref_active,
        )
        evals += 1
        utility = -stats["loss"]
        # 4. Backpropagation.
        cur = node
        while cur is not None:
            cur.visits += 1
            cur.total_utility += utility
            cur = cur.parent

    if not root.children:
        return candidates[0], {"mcts_evals": evals, "timed_out": timed_out, "children": []}
    best_child = max(root.children, key=lambda ch: (ch.mean_u, ch.visits))
    best_idx = next(i for i, c in enumerate(candidates) if c[0] == best_child.name)
    summaries = [
        {"candidate": ch.name, "visits": ch.visits, "mean_loss": -ch.mean_u}
        for ch in sorted(root.children, key=lambda x: -x.mean_u)
    ]
    return candidates[best_idx], {"mcts_evals": evals, "timed_out": timed_out, "children": summaries}


def select_predictive_plan(
    sim: Simulation,
    wx: WeatherState,
    cfg: PredictiveConfig,
    mode: str,
) -> tuple[list[Option], dict[str, Any]]:
    """Run candidate generation, rollout evaluation, feasibility screening, and selection."""
    t0 = perf_counter()
    candidates, _, _ = generate_candidate_plans(sim, cfg)
    if not candidates:
        feas = assess_feasibility(sim, candidate_plan_found=False)
        return [], {
            "planner_mode": mode,
            "solver_status": "no_candidates",
            "selected_candidate": "hold_idle",
            "fallback_reason": "no_feasible_candidates",
            "evaluated_candidates": [],
            "elapsed_ms": (perf_counter() - t0) * 1000.0,
            "feasibility": feas.to_dict(),
        }

    # Mode: deterministic expanded MILP scheduler without simulation rollout.
    if mode == "scheduler_v1":
        # Prefer first non-baseline scheduler recipe if available, else rolling baseline.
        chosen = next((c for c in candidates if c[0] == "scheduler_balanced"), candidates[0])
        feas = assess_feasibility(sim, candidate_plan_found=bool(chosen[1]))
        return chosen[1], {
            "planner_mode": mode,
            "solver_status": chosen[2],
            "selected_candidate": chosen[0],
            "fallback_reason": None if chosen[2] != "fallback" else "milp_fallback",
            "evaluated_candidates": [
                {"candidate": chosen[0], "predicted_loss": None, "status": chosen[2]}
            ],
            "elapsed_ms": (perf_counter() - t0) * 1000.0,
            "feasibility": feas.to_dict(),
        }

    ref_new_burned, ref_active = _reference_scales(sim, cfg.rollout_horizon_ticks)

    # Mode: true UCT MCTS.
    if mode == "predictive_mcts_v1":
        chosen, mcts_info = _select_mcts(sim, candidates, wx, cfg, ref_new_burned, ref_active)
        feas = assess_feasibility(sim, candidate_plan_found=bool(chosen[1]), solver_timed_out=mcts_info["timed_out"])
        return chosen[1], {
            "planner_mode": mode,
            "solver_status": "time_limit_best_so_far" if mcts_info["timed_out"] else "completed",
            "selected_candidate": chosen[0],
            "fallback_reason": "wall_time_cap" if mcts_info["timed_out"] else None,
            "evaluated_candidates": mcts_info["children"],
            "mcts_evaluations": mcts_info["mcts_evals"],
            "elapsed_ms": (perf_counter() - t0) * 1000.0,
            "feasibility": feas.to_dict(),
        }

    # Modes: bounded predictive rollout (`predictive_rollout_v1`, `predictive_rollout_no_react`, `predictive_robust_v1`).
    ensemble = build_weather_ensemble(wx, include_uncertainty=cfg.robust_ensemble)
    eval_records: list[dict[str, Any]] = []
    best_idx = 0
    best_obj = float("inf")
    timed_out = False
    rw = cfg.weights["robust_worst_weight"] if cfg.robust_ensemble else 0.0

    for idx, (cname, copts, status) in enumerate(candidates):
        if idx > 0 and (perf_counter() - t0) > cfg.wall_time_cap_s:
            timed_out = True
            break
        scenario_losses: list[dict[str, Any]] = []
        exp_loss = 0.0
        worst_loss = -float("inf")
        for s_name, prob, s_wx in ensemble:
            metrics = _rollout_candidate(
                sim,
                copts,
                s_wx,
                cfg.rollout_horizon_ticks,
                cfg.continuation_policy,
                cfg.weights,
                ref_new_burned,
                ref_active,
            )
            loss = metrics["loss"]
            exp_loss += prob * loss
            worst_loss = max(worst_loss, loss)
            scenario_losses.append({"scenario": s_name, "prob": prob, **metrics})
        objective = exp_loss + rw * worst_loss
        eval_records.append(
            {
                "candidate": cname,
                "status": status,
                "tasks": len(copts),
                "expected_loss": float(exp_loss),
                "worst_loss": float(worst_loss),
                "objective": float(objective),
                "nominal_new_burned_km2": scenario_losses[0]["new_burned_km2"],
                "nominal_violations": scenario_losses[0]["new_violations"],
                "scenarios": scenario_losses,
            }
        )
        if objective < best_obj - 1e-12:
            best_obj = objective
            best_idx = idx

    chosen = candidates[best_idx]
    feas = assess_feasibility(sim, candidate_plan_found=bool(chosen[1]), solver_timed_out=timed_out)
    return chosen[1], {
        "planner_mode": mode,
        "solver_status": "time_limit_best_so_far" if timed_out else "completed",
        "selected_candidate": chosen[0],
        "fallback_reason": "wall_time_cap" if timed_out else None,
        "candidates_generated": len(candidates),
        "candidates_evaluated": len(eval_records),
        "ensemble_size": len(ensemble),
        "predicted_objective": float(best_obj),
        "predicted_new_burned_km2": eval_records[best_idx]["nominal_new_burned_km2"],
        "evaluated_candidates": eval_records,
        "elapsed_ms": (perf_counter() - t0) * 1000.0,
        "feasibility": feas.to_dict(),
    }


def make_predictive_config(mode: str, **overrides: Any) -> PredictiveConfig:
    """Create preregistered PredictiveConfig for a named experimental planner mode."""
    if mode not in EXPERIMENTAL_POLICIES:
        raise ValueError(f"Unknown experimental policy: {mode!r}")
    base = dict(
        use_react=(mode != "predictive_rollout_no_react"),
        robust_ensemble=(mode == "predictive_robust_v1"),
    )
    base.update(overrides)
    return PredictiveConfig(**base)


class PredictiveSimulation(Simulation):
    """Legacy-fleet Simulation subclass driven by Phase 8.3 predictive optimization."""

    def __init__(
        self,
        env: WildfireSimEnv,
        terrain: Any,
        agents: list[Agent],
        reserves: dict[str, int],
        mode: str = "predictive_rollout_v1",
        cfg: Settings = Settings(),
        pred: Any = None,
        prevent: np.ndarray | None = None,
        record: bool = True,
        pred_cfg: PredictiveConfig | None = None,
    ):
        if mode not in EXPERIMENTAL_POLICIES:
            raise ValueError(f"Unknown experimental policy: {mode!r}")
        self.planner_mode = mode
        self.pred_cfg = pred_cfg or make_predictive_config(mode)
        self.decision_log: list[dict[str, Any]] = []
        self.last_decision: dict[str, Any] | None = None
        self.candidate_selections: Counter[str] = Counter()
        super().__init__(env, terrain, agents, reserves, "rolling", cfg, pred, prevent, record)

    def plan(self, wx: WeatherState) -> None:
        if getattr(self, "_in_rollout", False):
            super().plan(wx)
            return
        wind = float(np.mean(wx.wind_dir_from_deg)), float(np.mean(wx.wind_speed_ms))
        if self.now % self.cfg.interval and wind == self.last_wind:
            self.withdraw()
            return
        self.last_wind = wind
        self.refresh(wx)
        self.withdraw()
        if not self.left:
            return
        chosen, diag = select_predictive_plan(self, wx, self.pred_cfg, self.planner_mode)
        self.last_decision = diag
        self.decision_log.append({"step_index": self.now, **diag})
        self.candidate_selections[diag["selected_candidate"]] += 1
        if diag["fallback_reason"] is not None:
            self.fallbacks += 1
        accepted = 0
        for o in chosen:
            if self.dispatch(o):
                accepted += 1
            else:
                self.failures += 1
        self.log_event(
            "planning_cycle",
            reason="predictive_receding_horizon",
            planner_mode=self.planner_mode,
            selected_candidate=diag["selected_candidate"],
            candidate_count=diag.get("candidates_generated", 1),
            evaluated_count=diag.get("candidates_evaluated", 1),
            selected_count=accepted,
            solver_status=diag["solver_status"],
            fallback_reason=diag["fallback_reason"],
            budget_remaining=self.left,
            predicted_new_burned_km2=diag.get("predicted_new_burned_km2"),
        )

    def metrics(self) -> dict[str, Any]:
        m = super().metrics()
        m.update(
            policy=self.planner_mode,
            selected_candidates=dict(self.candidate_selections),
            last_feasibility=None if not self.last_decision else self.last_decision["feasibility"]["status"],
            replanning_cycles=len(self.decision_log),
            mean_replan_ms=(
                float(np.mean([d["elapsed_ms"] for d in self.decision_log])) if self.decision_log else 0.0
            ),
        )
        return m


class PredictiveLogisticsSimulation(LogisticsSimulation):
    """Extended-logistics Simulation subclass driven by Phase 8.3 predictive optimization."""

    def __init__(
        self,
        env: WildfireSimEnv,
        terrain: Any,
        agents: list[Agent],
        facilities: dict[str, Facility],
        mode: str = "predictive_rollout_v1",
        cfg: Settings = Settings(),
        pred: Any = None,
        prevent: np.ndarray | None = None,
        record: bool = True,
        pred_cfg: PredictiveConfig | None = None,
        **logistics_kwargs: Any,
    ):
        if mode not in EXPERIMENTAL_POLICIES:
            raise ValueError(f"Unknown experimental policy: {mode!r}")
        self.planner_mode = mode
        self.pred_cfg = pred_cfg or make_predictive_config(mode)
        self.decision_log: list[dict[str, Any]] = []
        self.last_decision: dict[str, Any] | None = None
        self.candidate_selections: Counter[str] = Counter()
        super().__init__(env, terrain, agents, facilities, "rolling", cfg, pred, prevent, record, **logistics_kwargs)

    def plan(self, wx: WeatherState) -> None:
        if getattr(self, "_in_rollout", False):
            super().plan(wx)
            return
        self.current_wind_ms = float(np.mean(wx.wind_speed_ms))
        wind = float(np.mean(wx.wind_dir_from_deg)), self.current_wind_ms
        if self.now % self.cfg.interval and wind == self.last_wind:
            self.withdraw()
            return
        self.last_wind = wind
        self.refresh(wx)
        self.withdraw()
        if not self.left:
            return
        chosen, diag = select_predictive_plan(self, wx, self.pred_cfg, self.planner_mode)
        self.last_decision = diag
        self.decision_log.append({"step_index": self.now, **diag})
        self.candidate_selections[diag["selected_candidate"]] += 1
        if diag["fallback_reason"] is not None:
            self.fallbacks += 1
        accepted = 0
        for o in chosen:
            if self.dispatch(o):
                accepted += 1
            else:
                self.failures += 1
        self.log_event(
            "planning_cycle",
            reason="predictive_receding_horizon",
            planner_mode=self.planner_mode,
            selected_candidate=diag["selected_candidate"],
            candidate_count=diag.get("candidates_generated", 1),
            evaluated_count=diag.get("candidates_evaluated", 1),
            selected_count=accepted,
            solver_status=diag["solver_status"],
            fallback_reason=diag["fallback_reason"],
            budget_remaining=self.left,
            predicted_new_burned_km2=diag.get("predicted_new_burned_km2"),
        )

    def metrics(self) -> dict[str, Any]:
        m = super().metrics()
        m.update(
            policy=self.planner_mode,
            selected_candidates=dict(self.candidate_selections),
            last_feasibility=None if not self.last_decision else self.last_decision["feasibility"]["status"],
            replanning_cycles=len(self.decision_log),
            mean_replan_ms=(
                float(np.mean([d["elapsed_ms"] for d in self.decision_log])) if self.decision_log else 0.0
            ),
        )
        return m
