"""Thread-safe asynchronous service wrapping the canonical FIRELINE CONTAIN engine.

Zero duplicated optimizers or physics engines:
- Uses `fireline.contain.simulation.Simulation` and `fireline.contain.planning.POLICIES` directly.
- Uses `fireline.react.environment.WildfireSimEnv` and `fireline.predictive.inputs.engines`
  identically for BOTH uncontrolled and controlled branches.
- Uses `fireline.contain.feasibility.assess_feasibility` for conservative screening.
- Preserves negative avoided-area results and explicit `null` for zero denominators.
- Executes long-running optimization off the FastAPI event loop with cooperative cancellation.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event, Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

import numpy as np

from fireline.contain.feasibility import assess_feasibility
from fireline.contain.planning import POLICIES
from fireline.contain.scenarios import SYNTH
from fireline.contain.simulation import Settings, Simulation
from fireline.contain.units import LINE, RET, SUPPORT, State, WATER
from fireline.predictive.inputs import engines
from fireline.react.environment import WildfireSimEnv

from .geospatial import colorize_diff_state, colorize_sim_state
from .resources import (
    AGENT_COLORS,
    AGENT_LABELS,
    PRESET_COUNTS,
    PRESET_DEPOTS,
    PRESET_DESCRIPTIONS,
    auto_place_fleet,
    build_agent_capability_catalog,
    validate_fleet_on_terrain,
)
from .scenario_loader import (
    InteractiveScenario,
    load_from_historical_handover,
    load_from_historical_incident,
    load_from_satellite_handover,
    load_from_synthetic_fixture,
)
from .schemas import AutoPlaceRequest, FleetConfig, StartContainRunRequest

STRATEGY_CATALOG: list[dict[str, Any]] = [
    {
        "id": "rolling",
        "label": "Rolling-Horizon MILP (Recommended)",
        "tier": "production_default",
        "uses_milp": True,
        "uses_lookahead": True,
        "description": (
            "Canonical Phase 4 production default. Receding-horizon binary MILP (SciPy HiGHS, "
            "greedy fallback) with arrival-slack overlap bonus and entropy discount."
        ),
    },
    {
        "id": "milp",
        "label": "Constrained MILP",
        "tier": "production_supported",
        "uses_milp": True,
        "uses_lookahead": True,
        "description": "Binary integer optimization maximizing utility subject to unit, target, and tick-budget constraints.",
    },
    {
        "id": "hungarian",
        "label": "Hungarian Assignment",
        "tier": "production_supported",
        "uses_milp": False,
        "uses_lookahead": True,
        "description": "Rectangular linear_sum_assignment with idle columns followed by budget filtering.",
    },
    {
        "id": "greedy",
        "label": "Greedy Heuristic",
        "tier": "production_supported",
        "uses_milp": False,
        "uses_lookahead": True,
        "description": "Descending feasible utility respecting agent, target, and budget exclusivity.",
    },
    {
        "id": "nearest",
        "label": "Nearest Feasible",
        "tier": "production_supported",
        "uses_milp": False,
        "uses_lookahead": True,
        "description": "Greedy selection minimizing travel + work + cooldown within ranked shortlist.",
    },
    {
        "id": "static",
        "label": "Static Priority",
        "tier": "production_supported",
        "uses_milp": False,
        "uses_lookahead": False,
        "description": "Frozen initial ranking ignoring travel time in priority order (safety & stock still enforced).",
    },
    {
        "id": "physics_only",
        "label": "Physics-Only Greedy",
        "tier": "production_supported",
        "uses_milp": False,
        "uses_lookahead": True,
        "description": "Greedy assignment with REACT/PREVENT ranking signals disabled (physics ETA + front only).",
    },
    {
        "id": "none",
        "label": "No Intervention (Baseline)",
        "tier": "baseline",
        "uses_milp": False,
        "uses_lookahead": False,
        "description": "Zero units dispatched. Both panels display uncontrolled fire progression.",
    },
]

ENGINE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "aniso",
        "label": "Anisotropic CA (Phase 2.1, default)",
        "description": "Frozen anisotropic 16-neighbor cellular automaton supporting control_line, water, and retardant interventions.",
    },
    {
        "id": "grouped",
        "label": "Grouped Rothermel Travel-Time",
        "description": "Frozen grouped Rothermel surface-spread model with canopy wind adjustment and InterventionBuffer coupling.",
    },
]

STAGE_LABELS: dict[str, str] = {
    "queued": "Queued simulation request",
    "configuring_scenario": "Configuring validated scenario",
    "validating_resources": "Validating firefighting resources & terrain access",
    "running_uncontrolled_baseline": "Running uncontrolled baseline simulation",
    "preparing_optimization": "Preparing containment optimizer & feasibility screen",
    "generating_candidate_tasks": "Generating feasible candidate tasks",
    "optimizing_assignments": "Optimizing multi-agent assignments",
    "running_controlled_simulation": "Running controlled containment simulation",
    "computing_comparison_metrics": "Computing matched comparison metrics",
    "completed": "Completed",
    "failed": "Failed",
    "cancelled": "Cancelled",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _format_step_timestamp(origin_utc: str | None, step_index: int) -> str | None:
    if not origin_utc:
        return None
    try:
        dt = datetime.fromisoformat(origin_utc.replace("Z", "+00:00"))
        return (dt + timedelta(minutes=10 * step_index)).isoformat().replace("+00:00", "Z")
    except Exception:
        return None


def _compute_metrics_pair(
    init_cells: int,
    unc_mask: np.ndarray,
    ctrl_mask: np.ndarray,
    *,
    unc_new_override: int | None = None,
) -> dict[str, Any]:
    unc_cells = int(unc_mask.sum())
    ctrl_cells = int(ctrl_mask.sum())
    unc_new = (unc_cells - init_cells) if unc_new_override is None else unc_new_override
    ctrl_new = ctrl_cells - init_cells
    net_avoided_cells = unc_cells - ctrl_cells
    avoided_spatial = int((unc_mask & ~ctrl_mask).sum())
    worse_spatial = int((ctrl_mask & ~unc_mask).sum())
    rel_new_red: float | None = None
    if unc_new > 0:
        rel_new_red = round(100.0 * (unc_new - ctrl_new) / float(unc_new), 2)
    rel_total_red: float | None = None
    if unc_cells > 0:
        rel_total_red = round(100.0 * net_avoided_cells / float(unc_cells), 2)
    return {
        "initial_affected_cells": init_cells,
        "initial_affected_area_km2": round(init_cells * 0.01, 4),
        "uncontrolled_cells": unc_cells,
        "uncontrolled_area_km2": round(unc_cells * 0.01, 4),
        "controlled_cells": ctrl_cells,
        "controlled_area_km2": round(ctrl_cells * 0.01, 4),
        "uncontrolled_new_growth_cells": unc_new,
        "uncontrolled_new_growth_km2": round(unc_new * 0.01, 4),
        "controlled_new_growth_cells": ctrl_new,
        "controlled_new_growth_km2": round(ctrl_new * 0.01, 4),
        "net_avoided_area_km2": round(net_avoided_cells * 0.01, 4),
        "net_avoided_cells": net_avoided_cells,
        "new_growth_reduction_pct": rel_new_red,
        "total_area_reduction_pct": rel_total_red,
        "spatially_avoided_cells": avoided_spatial,
        "spatially_avoided_area_km2": round(avoided_spatial * 0.01, 4),
        "spatially_worse_cells": worse_spatial,
        "spatially_worse_area_km2": round(worse_spatial * 0.01, 4),
    }


def _check_conservation(sim: Simulation) -> dict[str, Any]:
    pools: dict[str, Any] = {}
    all_ok = True
    for k in (LINE, WATER, RET):
        initial = int(sim.initial.get(k, 0))
        depot_stock = int(sim.depot.get(k, 0))
        onboard = 0
        consumed = 0
        in_transit = 0
        for a in sim.units.values():
            if a.spec.action != k:
                continue
            onboard += int(a.stock)
            consumed += int(a.consumed)
            if a.task is not None and a.task.action == "refill":
                in_transit += int(a.task.quantity)
        balance = depot_stock + onboard + consumed + in_transit
        ok = (balance == initial) and all(
            0 <= a.stock <= a.spec.capacity for a in sim.units.values() if a.spec.action == k
        )
        if not ok:
            all_ok = False
        pools[k] = {
            "initial": initial,
            "depot": depot_stock,
            "onboard": onboard,
            "consumed": consumed,
            "in_transit_refill": in_transit,
            "balance": balance,
            "ok": ok,
        }
    return {"ok": all_ok, "pools": pools}


def _build_explainability_cycles(sim: Simulation) -> list[dict[str, Any]]:
    """Extract genuine planner decision records strictly from Simulation.trace."""
    cycles: list[dict[str, Any]] = []
    dispatches_by_step: dict[int, list[dict[str, Any]]] = {}
    aborts_by_step: dict[int, list[dict[str, Any]]] = {}
    reroutes_by_step: dict[int, list[dict[str, Any]]] = {}
    for ev in sim.trace:
        st = int(ev.get("step_index", 0))
        et = ev.get("event_type")
        if et == "task_dispatched":
            dispatches_by_step.setdefault(st, []).append(ev)
        elif et == "task_aborted":
            aborts_by_step.setdefault(st, []).append(ev)
        elif et == "route_replanned":
            reroutes_by_step.setdefault(st, []).append(ev)
    for ev in sim.trace:
        if ev.get("event_type") != "planning_cycle":
            continue
        st = int(ev.get("step_index", 0))
        disp = dispatches_by_step.get(st, [])
        aborts = aborts_by_step.get(st, [])
        cycles.append(
            {
                "step_index": st,
                "time_min": st * 10,
                "trigger": ev.get("reason", "receding_horizon"),
                "policy": ev.get("policy"),
                "candidate_count": int(ev.get("candidate_count", 0)),
                "feasible_option_count": int(ev.get("feasible_option_count", 0)),
                "selected_count": int(ev.get("selected_count", 0)),
                "optimizer_fallback": bool(ev.get("optimizer_fallback", False)),
                "budget_remaining": int(ev.get("budget_remaining", 0)),
                "dispatched": [
                    {
                        "task_id": d.get("task_id"),
                        "agent_id": d.get("agent_id"),
                        "action_type": d.get("action_type"),
                        "target": d.get("target"),
                        "estimated_travel_ticks": d.get("estimated_travel_ticks"),
                        "service_ticks": d.get("service_ticks"),
                        "reserved_ticks": d.get("reserved_ticks"),
                        "quantity": d.get("quantity"),
                    }
                    for d in disp
                ],
                "aborted_reasons": [
                    {"agent_id": ab.get("agent_id"), "task_id": ab.get("task_id"), "reason": ab.get("reason")}
                    for ab in aborts
                ],
                "reroute_count": len(reroutes_by_step.get(st, [])),
            }
        )
    return cycles


class InteractiveContainService:
    """Manages validated scenarios, fleet configuration, and matched CONTAIN simulations."""

    def __init__(
        self,
        *,
        repo_root: Path,
        hist_service: Any | None = None,
        sat_service: Any | None = None,
        max_workers: int = 2,
        max_scenarios: int = 24,
        max_runs: int = 16,
    ) -> None:
        self._repo_root = Path(repo_root)
        self._hist = hist_service
        self._sat = sat_service
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="contain")
        self._lock = Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._max_scenarios = max_scenarios
        self._max_runs = max_runs
        self._scenarios: OrderedDict[str, InteractiveScenario] = OrderedDict()
        self._scenario_owners: dict[str, str] = {}
        self._runs: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._run_owners: dict[str, str] = {}
        self._run_cancels: dict[str, Event] = {}
        self._run_results: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._sockets: dict[str, set[Any]] = {}

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def close(self) -> None:
        for ev in list(self._run_cancels.values()):
            ev.set()
        self._executor.shutdown(wait=False, cancel_futures=True)
        with self._lock:
            self._sockets.clear()
            self._scenarios.clear()
            self._runs.clear()
            self._run_results.clear()

    def _evict_lru(self, cache: OrderedDict, owners: dict[str, str] | None, limit: int) -> None:
        while len(cache) > limit:
            old_k, _ = cache.popitem(last=False)
            if owners is not None:
                owners.pop(old_k, None)
            self._run_cancels.pop(old_k, None)

    def _broadcast(self, run_id: str, payload: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None:
            return
        with self._lock:
            targets = list(self._sockets.get(run_id, ()))
        if not targets:
            return

        async def _send() -> None:
            dead = []
            for ws in targets:
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append(ws)
            if dead:
                with self._lock:
                    ss = self._sockets.get(run_id)
                    if ss is not None:
                        for ws in dead:
                            ss.discard(ws)

        try:
            asyncio.run_coroutine_threadsafe(_send(), loop)
        except Exception:
            pass

    def _set_stage(self, entry: dict[str, Any], stage: str, *, step_index: int | None = None, message: str | None = None) -> None:
        with self._lock:
            entry["stage"] = stage
            entry["stage_label"] = STAGE_LABELS.get(stage, stage)
            if step_index is not None:
                entry["current_step"] = step_index
            if message is not None:
                entry["stage_message"] = message
            if stage in ("completed", "failed", "cancelled"):
                entry["status"] = stage
            elif stage == "queued":
                entry["status"] = "queued"
            else:
                entry["status"] = "running"
            entry["updated_at_utc"] = _utc_now()
            snapshot = {k: v for k, v in entry.items() if k != "result_ref"}
        self._broadcast(entry["run_id"], snapshot)

    def register_socket(self, run_id: str, ws: Any) -> None:
        with self._lock:
            self._sockets.setdefault(run_id, set()).add(ws)

    def unregister_socket(self, run_id: str, ws: Any) -> None:
        with self._lock:
            ss = self._sockets.get(run_id)
            if ss is not None:
                ss.discard(ws)

    # ---------- Capabilities ----------

    def capabilities(self) -> dict[str, Any]:
        return {
            "contract_version": "contain_interactive_v1",
            "release_profile": "production_core_fireline",
            "grid": {"height": 64, "width": 64, "resolution_m": 100.0, "time_step_min": 10.0},
            "horizon_bounds_ticks": [6, 144],
            "default_horizon_ticks": 72,
            "agent_types": build_agent_capability_catalog(),
            "presets": [
                {
                    "id": pid,
                    "label": pid.replace("_", " ").title(),
                    "description": PRESET_DESCRIPTIONS[pid],
                    "counts": PRESET_COUNTS.get(pid),
                    "depot": PRESET_DEPOTS[pid].model_dump() if pid in PRESET_DEPOTS else None,
                }
                for pid in ("limited", "standard", "expanded", "no_intervention", "custom")
            ],
            "strategies": STRATEGY_CATALOG,
            "default_strategy": "rolling",
            "engines": ENGINE_CATALOG,
            "default_engine": "aniso",
            "supported_interventions": ["control_line", "water", "retardant"],
            "unsupported_interventions": ["burnout"],
            "supported_handovers": ["react_contain_handover_v1 (ho-*)", "react_contain_handover_v2_satellite (sho-*)"],
            "synthetic_fixtures": list(SYNTH),
            "default_planner": {
                "horizon_ticks": 72,
                "interval_ticks": 6,
                "preview_ticks": 18,
                "safety_margin_ticks": 1,
                "top_candidates": 18,
                "dispatch_budget_ticks": 220,
                "solver_timeout_s": 0.3,
                "withdrawal_ticks": 24,
            },
            "disclaimer": (
                "Offline wildfire research simulation and decision-support prototype. "
                "NOT a validated operational firefighting system. Resource specs are research "
                "assumptions separate from BLACKOUT's fixed official U1–U6 constraints."
            ),
            "experimental_excluded": [
                "rl_env / Maskable PPO (mode-collapsed 168/168 to rolling in Phase 8.2)",
                "predictive_rollout_v1 / mcts_v1 (not promoted past Phase 8.3 gate)",
            ],
        }

    def list_synthetic_fixtures(self) -> list[dict[str, Any]]:
        notes = {
            "slow": "Low-wind slow spread (1 m/s) — baseline control check",
            "wind": "High wind (21 m/s) — rapid head-fire growth",
            "veer": "Mid-episode wind shift (270° → 0°)",
            "clusters": "Two separated ignition clusters",
            "limited": "Limited fleet (single hand crew, zero depot)",
            "exhaustion": "Single engine, zero depot — demonstrates honest resource exhaustion",
            "inaccessible": "Steep 55° slope + water barrier — demonstrates unreachable targets",
            "breach": "High wind + gapped existing control line",
            "assets": "High-value asset zone downwind",
            "boundary": "Ignition near eastern boundary — demonstrates domain clipping",
            "outage": "Simulated unit outage mid-episode",
            "infeasible": "Blocked traversal everywhere — demonstrates honest infeasibility",
            "pocket": "Small bounded fuel pocket",
            "corridor": "Narrow east-west fuel corridor",
        }
        return [{"name": n, "label": n.replace("_", " ").title(), "description": notes.get(n, "")} for n in SYNTH]

    # ---------- Scenario Loading ----------

    def _store_scenario(self, sc: InteractiveScenario, owner: str) -> dict[str, Any]:
        default_fleet = auto_place_fleet(sc.terrain, sc.initial_fire_mask, preset="standard")
        val = validate_fleet_on_terrain(default_fleet, sc.terrain, sc.initial_fire_mask, geo=sc.geo)
        val_public = {k: v for k, v in val.items() if not k.startswith("_")}
        with self._lock:
            self._scenarios[sc.scenario_ref] = sc
            self._scenario_owners[sc.scenario_ref] = owner
            self._evict_lru(self._scenarios, self._scenario_owners, self._max_scenarios)
        out = sc.public_summary()
        out["default_fleet"] = default_fleet.model_dump()
        out["default_fleet_validation"] = val_public
        return out

    def import_handover(self, handover_id: str, owner: str) -> dict[str, Any]:
        if handover_id.startswith("ho-"):
            if self._hist is None:
                raise RuntimeError("Historical REACT service is unavailable.")
            sc = load_from_historical_handover(self._hist, handover_id, owner, self._repo_root)
        elif handover_id.startswith("sho-"):
            if self._sat is None:
                raise RuntimeError("Satellite REACT service is unavailable.")
            sc = load_from_satellite_handover(self._sat, handover_id, owner, self._repo_root)
        else:
            raise ValueError(f"Unsupported handover identifier prefix: {handover_id}")
        return self._store_scenario(sc, owner)

    def load_historical(self, incident_id: str, checkpoint_index: int, owner: str) -> dict[str, Any]:
        if self._hist is None:
            raise RuntimeError("Historical REACT service is unavailable.")
        sc = load_from_historical_incident(self._hist, incident_id, checkpoint_index, self._repo_root)
        return self._store_scenario(sc, owner)

    def load_synthetic(self, name: str, owner: str) -> dict[str, Any]:
        sc = load_from_synthetic_fixture(name, self._repo_root)
        return self._store_scenario(sc, owner)

    def _get_scenario(self, scenario_ref: str, owner: str) -> InteractiveScenario:
        with self._lock:
            sc = self._scenarios.get(scenario_ref)
            if sc is None or self._scenario_owners.get(scenario_ref) != owner:
                raise KeyError(f"Unknown or expired scenario reference: {scenario_ref}")
            return sc

    def get_scenario_summary(self, scenario_ref: str, owner: str) -> dict[str, Any]:
        sc = self._get_scenario(scenario_ref, owner)
        return sc.public_summary()

    def get_scenario_overlay_png(self, scenario_ref: str, layer: str, owner: str) -> bytes:
        sc = self._get_scenario(scenario_ref, owner)
        if layer not in sc.static_pngs:
            raise KeyError(f"Overlay '{layer}' unavailable for scenario {scenario_ref}.")
        return sc.static_pngs[layer]

    def inspect_cell(self, scenario_ref: str, lat: float, lon: float, owner: str) -> dict[str, Any]:
        sc = self._get_scenario(scenario_ref, owner)
        rc = sc.geo.latlon_to_rc(lat, lon)
        if rc is None:
            return {"inside_grid": False, "lat": lat, "lon": lon}
        r, c = rc
        clat, clon = sc.geo.rc_to_latlon(r, c)
        return {
            "inside_grid": True,
            "row": r,
            "col": c,
            "lat": clat,
            "lon": clon,
            "valid": bool(sc.terrain.valid[r, c]),
            "on_initial_fire": bool(sc.initial_fire_mask[r, c]),
            "water": bool(sc.terrain.water[r, c]),
            "blocked": bool(sc.terrain.blocked[r, c]),
            "road": bool(sc.terrain.roads[r, c]),
            "slope_deg": round(float(sc.terrain.slope[r, c]), 1) if np.isfinite(sc.terrain.slope[r, c]) else None,
            "elevation_m": round(float(sc.simulation_scenario.elevation_m[r, c]), 1) if np.isfinite(sc.simulation_scenario.elevation_m[r, c]) else None,
            "fuel_code_40": int(sc.simulation_scenario.fuel_code_40[r, c]),
        }

    # ---------- Resource Validation & Auto-Placement ----------

    def auto_place(self, scenario_ref: str, req: AutoPlaceRequest, owner: str) -> dict[str, Any]:
        sc = self._get_scenario(scenario_ref, owner)
        fleet = auto_place_fleet(
            sc.terrain,
            sc.initial_fire_mask,
            preset=req.preset,
            counts={k: int(v) for k, v in req.counts.items()} if req.counts else None,
            depot=req.depot,
        )
        val = validate_fleet_on_terrain(fleet, sc.terrain, sc.initial_fire_mask, geo=sc.geo)
        return {
            "fleet": fleet.model_dump(),
            "validation": {k: v for k, v in val.items() if not k.startswith("_")},
        }

    def validate_resources(self, scenario_ref: str, fleet: FleetConfig, owner: str) -> dict[str, Any]:
        sc = self._get_scenario(scenario_ref, owner)
        val = validate_fleet_on_terrain(fleet, sc.terrain, sc.initial_fire_mask, geo=sc.geo)
        return {k: v for k, v in val.items() if not k.startswith("_")}

    # ---------- Async Matched Containment Run ----------

    def start_run(self, req: StartContainRunRequest, owner: str) -> dict[str, Any]:
        sc = self._get_scenario(req.scenario_ref, owner)
        if not sc.initial_fire_mask.any():
            raise ValueError("Scenario initial fire mask is empty; cannot execute containment simulation.")
        if req.strategy not in POLICIES:
            raise ValueError(f"Unsupported strategy: {req.strategy}")

        # Fail fast if manual resource deployment has invalid placements (NEVER silently reposition!)
        val = validate_fleet_on_terrain(req.fleet, sc.terrain, sc.initial_fire_mask, geo=sc.geo)
        if req.strategy != "none" and not val["valid"]:
            raise ValueError(
                "Invalid firefighting resource deployment: " + "; ".join(val["errors"][:4])
            )

        run_id = "cr-" + uuid4().hex[:16]
        cancel_ev = Event()
        entry: dict[str, Any] = {
            "run_id": run_id,
            "scenario_ref": req.scenario_ref,
            "strategy": req.strategy,
            "engine": req.engine,
            "seed": req.seed,
            "horizon_ticks": req.planner.horizon_ticks,
            "current_step": 0,
            "total_steps": req.planner.horizon_ticks,
            "status": "queued",
            "stage": "queued",
            "stage_label": STAGE_LABELS["queued"],
            "stage_message": None,
            "error": None,
            "created_at_utc": _utc_now(),
            "updated_at_utc": _utc_now(),
            "timings_ms": {},
        }
        with self._lock:
            self._runs[run_id] = entry
            self._run_owners[run_id] = owner
            self._run_cancels[run_id] = cancel_ev
            self._evict_lru(self._runs, self._run_owners, self._max_runs)

        self._executor.submit(self._execute_run, run_id, sc, req, val, cancel_ev)
        return dict(entry)

    def _execute_run(
        self,
        run_id: str,
        sc: InteractiveScenario,
        req: StartContainRunRequest,
        val: dict[str, Any],
        cancel_ev: Event,
    ) -> None:
        entry = self._runs[run_id]
        t_total0 = perf_counter()
        timings: dict[str, float] = {}
        try:
            self._set_stage(entry, "configuring_scenario")
            if cancel_ev.is_set():
                self._set_stage(entry, "cancelled", message="Cancelled before execution.")
                return

            self._set_stage(entry, "validating_resources")
            agents = val["_agents"] if req.strategy != "none" else []
            depot = val["_depot"] if req.strategy != "none" else {LINE: 0, WATER: 0, RET: 0}
            effective_policy = "none" if (req.strategy == "none" or not agents) else req.strategy
            if req.strategy != "none" and not agents:
                entry["stage_message"] = "Zero units configured; running uncontrolled baseline only."

            cfg = Settings(
                horizon=req.planner.horizon_ticks,
                interval=req.planner.interval_ticks,
                preview=req.planner.preview_ticks,
                margin=req.planner.safety_margin_ticks,
                top=req.planner.top_candidates,
                budget=req.planner.dispatch_budget_ticks,
                timeout=req.planner.solver_timeout_s,
                withdrawal_ticks=req.planner.withdrawal_ticks,
                confirm=3,
            )

            # Build IDENTICAL physics engine instances for both branches
            engine_idx = 1 if req.engine == "aniso" else 2
            model_unc = engines(sc.default_physics_params)[engine_idx]
            model_ctrl = engines(sc.default_physics_params)[engine_idx]
            env_unc = WildfireSimEnv(sc.simulation_scenario, model_unc, seed=req.seed)
            env_ctrl = WildfireSimEnv(sc.simulation_scenario, model_ctrl, seed=req.seed)

            # --- Branch 1: Uncontrolled Baseline ---
            t_b0 = perf_counter()
            self._set_stage(entry, "running_uncontrolled_baseline", step_index=0)
            sim_unc = Simulation(
                env_unc, sc.terrain, [], {LINE: 0, WATER: 0, RET: 0}, "none", cfg, None, None, record=True
            )
            unc_states: list[np.ndarray] = [sim_unc.env.state.copy()]
            for step_i in range(1, cfg.horizon + 1):
                if cancel_ev.is_set():
                    self._set_stage(entry, "cancelled", message=f"Cancelled during baseline step {step_i}/{cfg.horizon}.")
                    return
                sim_unc.step(sc.weather_issue)
                unc_states.append(sim_unc.env.state.copy())
            timings["uncontrolled_baseline_ms"] = round((perf_counter() - t_b0) * 1000.0, 2)

            # --- Branch 2: Controlled Containment ---
            self._set_stage(entry, "preparing_optimization", step_index=0)
            t_c0 = perf_counter()
            sim_ctrl = Simulation(
                env_ctrl, sc.terrain, agents, depot, effective_policy, cfg, None, None, record=True
            )
            # Initial feasibility screen using lookahead on t=0 state
            sim_ctrl.refresh(sc.weather_issue)
            initial_feasibility = assess_feasibility(sim_ctrl, eta=sim_ctrl.eta).to_dict()

            ctrl_states: list[np.ndarray] = [sim_ctrl.env.state.copy()]
            ctrl_fb: list[np.ndarray] = [sim_ctrl.env.interventions.firebreak_mask.copy()]
            ctrl_water: list[np.ndarray] = [(sim_ctrl.env.interventions.water_moisture_bonus_pct > 1.0).copy()]
            ctrl_ret: list[np.ndarray] = [(sim_ctrl.env.interventions.retardant_damping < 0.99).copy()]

            # Per-agent cumulative trajectory & duration trackers
            trajectories: dict[str, list[list[float]]] = {}
            agent_stats: dict[str, dict[str, int]] = {}
            for a in sim_ctrl.units.values():
                lat0, lon0 = sc.geo.rc_to_latlon(a.pos[0], a.pos[1])
                trajectories[a.id] = [[lat0, lon0]]
                agent_stats[a.id] = {"idle_ticks": 0, "travel_ticks": 0, "work_ticks": 0, "refill_ticks": 0, "cooldown_ticks": 0, "out_ticks": 0}

            frames_agents: list[list[dict[str, Any]]] = []
            timeline_agents: list[list[dict[str, Any]]] = []
            frames_depots: list[dict[str, int]] = []
            frames_metrics: list[dict[str, Any]] = []
            init_cells = int(sc.initial_fire_mask.sum())

            def _capture_frame(step_i: int) -> None:
                a_list = []
                for a in sim_ctrl.units.values():
                    lat, lon = sc.geo.rc_to_latlon(a.pos[0], a.pos[1])
                    if not trajectories[a.id] or trajectories[a.id][-1] != [lat, lon]:
                        trajectories[a.id].append([lat, lon])
                    if step_i > 0:
                        st_k = {
                            State.IDLE: "idle_ticks",
                            State.EMPTY: "idle_ticks",
                            State.ASSIGNED: "travel_ticks",
                            State.TRAVEL: "travel_ticks",
                            State.RETURN: "travel_ticks",
                            State.WORK: "work_ticks",
                            State.REFILL: "refill_ticks",
                            State.COOL: "cooldown_ticks",
                            State.OUT: "out_ticks",
                        }.get(a.state, "idle_ticks")
                        agent_stats[a.id][st_k] += 1
                    t = a.task
                    t_lat, t_lon = sc.geo.rc_to_latlon(t.target[0], t.target[1]) if t else (None, None)
                    route_wgs = [list(sc.geo.rc_to_latlon(p[0], p[1])) for p in a.route] if a.route else []
                    base_lat, base_lon = sc.geo.rc_to_latlon(a.base[0], a.base[1])
                    eta_ticks = max(0, (t.assigned + t.travel) - step_i) if (t and a.route) else None
                    a_list.append(
                        {
                            "id": a.id,
                            "kind": a.kind,
                            "label": AGENT_LABELS[a.kind],
                            "color": AGENT_COLORS[a.kind],
                            "action": a.spec.action,
                            "state": str(a.state.value if hasattr(a.state, "value") else a.state),
                            "row": a.pos[0],
                            "col": a.pos[1],
                            "lat": lat,
                            "lon": lon,
                            "base_row": a.base[0],
                            "base_col": a.base[1],
                            "base_lat": base_lat,
                            "base_lon": base_lon,
                            "stock": int(a.stock),
                            "capacity": int(a.spec.capacity),
                            "consumed": int(a.consumed),
                            "supplied": int(a.supplied),
                            "distance_m": int(a.distance_m),
                            "busy_ticks": int(a.busy),
                            "cooldown_remaining_ticks": int(a.wait),
                            "cooldown_remaining_min": int(a.wait) * 10,
                            "eta_arrival_ticks": eta_ticks,
                            "planned_route_wgs84": route_wgs,
                            "trajectory_wgs84": list(trajectories[a.id]),
                            "active_task": (
                                {
                                    "task_id": t.id,
                                    "action": t.action,
                                    "purpose": t.purpose,
                                    "target_row": t.target[0],
                                    "target_col": t.target[1],
                                    "target_lat": t_lat,
                                    "target_lon": t_lon,
                                    "progress": int(t.progress),
                                    "duration": int(t.duration),
                                    "deadline": int(t.deadline),
                                    "quantity": int(t.quantity),
                                    "priority": round(float(t.priority), 3),
                                    "status": t.status,
                                }
                                if t is not None
                                else None
                            ),
                        }
                    )
                frames_agents.append(a_list)
                # Lightweight per-frame snapshot (omits repeated cumulative trajectories) for zero-API playback.
                timeline_agents.append(
                    [
                        {
                            "id": item["id"],
                            "kind": item["kind"],
                            "label": item["label"],
                            "color": item["color"],
                            "action": item["action"],
                            "state": item["state"],
                            "row": item["row"],
                            "col": item["col"],
                            "lat": item["lat"],
                            "lon": item["lon"],
                            "base_lat": item["base_lat"],
                            "base_lon": item["base_lon"],
                            "stock": item["stock"],
                            "capacity": item["capacity"],
                            "consumed": item["consumed"],
                            "distance_m": item["distance_m"],
                            "cooldown_remaining_ticks": item["cooldown_remaining_ticks"],
                            "cooldown_remaining_min": item["cooldown_remaining_min"],
                            "eta_arrival_ticks": item["eta_arrival_ticks"],
                            "planned_route_wgs84": item["planned_route_wgs84"],
                            "active_task": item["active_task"],
                        }
                        for item in a_list
                    ]
                )
                frames_depots.append({k: int(v) for k, v in sim_ctrl.depot.items()})
                unc_m = (unc_states[step_i] == 1) | (unc_states[step_i] == 2)
                ctrl_m = (ctrl_states[step_i] == 1) | (ctrl_states[step_i] == 2)
                mp = _compute_metrics_pair(init_cells, unc_m, ctrl_m)
                mp.update(
                    {
                        "step_index": step_i,
                        "time_min": step_i * 10,
                        "timestamp_utc": _format_step_timestamp(sc.origin_timestamp_utc, step_i),
                        "water_used_l": int(sum(a.consumed for a in sim_ctrl.units.values() if a.spec.action == WATER)),
                        "retardant_used_l": int(sum(a.consumed for a in sim_ctrl.units.values() if a.spec.action == RET)),
                        "line_built_m": int(sum(a.consumed for a in sim_ctrl.units.values() if a.spec.action == LINE) * 100),
                        "interventions_so_far": sum(1 for ev in sim_ctrl.events if ev["step_index"] <= step_i),
                        "active_burning_uncontrolled": int((unc_states[step_i] == 1).sum()),
                        "active_burning_controlled": int((ctrl_states[step_i] == 1).sum()),
                        "contained_confirmed": bool(sim_ctrl.contained is not None and step_i >= sim_ctrl.contained),
                    }
                )
                frames_metrics.append(mp)

            _capture_frame(0)
            self._set_stage(entry, "running_controlled_simulation", step_index=0)
            for step_i in range(1, cfg.horizon + 1):
                if cancel_ev.is_set():
                    self._set_stage(entry, "cancelled", message=f"Cancelled during controlled step {step_i}/{cfg.horizon}.")
                    return
                sim_ctrl.step(sc.weather_issue)
                ctrl_states.append(sim_ctrl.env.state.copy())
                ctrl_fb.append(sim_ctrl.env.interventions.firebreak_mask.copy())
                ctrl_water.append((sim_ctrl.env.interventions.water_moisture_bonus_pct > 1.0).copy())
                ctrl_ret.append((sim_ctrl.env.interventions.retardant_damping < 0.99).copy())
                _capture_frame(step_i)
                if step_i % 6 == 0 or step_i == cfg.horizon:
                    self._set_stage(
                        entry,
                        "running_controlled_simulation",
                        step_index=step_i,
                        message=f"Simulated {step_i * 10}/{cfg.horizon * 10} min",
                    )

            timings["controlled_simulation_ms"] = round((perf_counter() - t_c0) * 1000.0, 2)
            timings["optimizer_planner_ms"] = round(sim_ctrl.planner_s * 1000.0, 2)

            # --- Comparison & Analytics ---
            self._set_stage(entry, "computing_comparison_metrics", step_index=cfg.horizon)
            t_m0 = perf_counter()

            final_feasibility = assess_feasibility(sim_ctrl, eta=sim_ctrl.eta).to_dict()
            conservation = _check_conservation(sim_ctrl)
            explainability = _build_explainability_cycles(sim_ctrl)

            # Executed interventions (genuine engine events)
            interventions_out: list[dict[str, Any]] = []
            for idx_ev, ev in enumerate(sim_ctrl.events, 1):
                r = int(ev["rows"][0])
                c = int(ev["cols"][0])
                lat, lon = sc.geo.rc_to_latlon(r, c)
                interventions_out.append(
                    {
                        "id": f"int-{idx_ev:04d}",
                        "step_index": int(ev["step_index"]),
                        "time_min": int(ev["step_index"]) * 10,
                        "timestamp_utc": _format_step_timestamp(sc.origin_timestamp_utc, int(ev["step_index"])),
                        "agent_id": ev["agent_id"],
                        "action_type": ev["action_type"],
                        "row": r,
                        "col": c,
                        "lat": lat,
                        "lon": lon,
                        "cells_modified": int(ev["cells_modified"]),
                        "strength": float(ev["strength"]),
                        "status": "executed",
                    }
                )

            # All assignments/jobs (including completed, aborted, expired, in_progress)
            assignments_out: list[dict[str, Any]] = []
            for j in sim_ctrl.jobs:
                lat, lon = sc.geo.rc_to_latlon(j.target[0], j.target[1])
                abort_reason = None
                for tr in sim_ctrl.trace:
                    if tr.get("event_type") == "task_aborted" and tr.get("task_id") == j.id:
                        abort_reason = tr.get("reason")
                        break
                disp_status = j.status
                if j.status == "aborted" and abort_reason == "deadline_expired":
                    disp_status = "expired"
                assignments_out.append(
                    {
                        "task_id": j.id,
                        "agent_id": j.agent_id,
                        "action": j.action,
                        "purpose": j.purpose,
                        "target_row": int(j.target[0]),
                        "target_col": int(j.target[1]),
                        "target_lat": lat,
                        "target_lon": lon,
                        "assigned_step": int(j.assigned),
                        "estimated_travel_ticks": int(j.travel),
                        "service_ticks": int(j.duration),
                        "deadline_step": int(j.deadline),
                        "quantity": int(j.quantity),
                        "priority": round(float(j.priority), 3),
                        "progress": int(j.progress),
                        "status": disp_status,
                        "abort_reason": abort_reason,
                    }
                )

            # Per-unit summary stats
            unit_summaries: list[dict[str, Any]] = []
            for a in sim_ctrl.units.values():
                a_jobs = [j for j in sim_ctrl.jobs if j.agent_id == a.id]
                a_ints = [ev for ev in sim_ctrl.events if ev["agent_id"] == a.id]
                st = agent_stats[a.id]
                unit_warnings: list[str] = []
                if a.state == State.OUT:
                    unit_warnings.append("Removed from service after simulated fire contact or outage.")
                if a.state == State.EMPTY:
                    unit_warnings.append("Payload exhausted with insufficient depot reserve to refill.")
                if sum(1 for j in a_jobs if j.status == "aborted") > 0:
                    unit_warnings.append(f"{sum(1 for j in a_jobs if j.status == 'aborted')} task(s) aborted due to fire arrival, deadline, or terrain constraint.")
                unit_summaries.append(
                    {
                        "id": a.id,
                        "kind": a.kind,
                        "label": AGENT_LABELS[a.kind],
                        "color": AGENT_COLORS[a.kind],
                        "action": a.spec.action,
                        "final_state": str(a.state.value if hasattr(a.state, "value") else a.state),
                        "distance_km": round(a.distance_m / 1000.0, 2),
                        "tasks_assigned": len(a_jobs),
                        "tasks_completed": sum(1 for j in a_jobs if j.status == "completed"),
                        "tasks_aborted": sum(1 for j in a_jobs if j.status == "aborted"),
                        "interventions_executed": len(a_ints),
                        "resource_consumed": int(a.consumed),
                        "resource_supplied": int(a.supplied),
                        "remaining_capacity": int(a.stock),
                        "onboard_capacity": int(a.spec.capacity),
                        "idle_ticks": st["idle_ticks"],
                        "travel_ticks": st["travel_ticks"],
                        "work_ticks": st["work_ticks"],
                        "refill_ticks": st["refill_ticks"],
                        "cooldown_ticks": st["cooldown_ticks"],
                        "out_ticks": st["out_ticks"],
                        "warnings": unit_warnings,
                    }
                )

            final_cmp = frames_metrics[-1]
            ctrl_m_final = sim_ctrl.metrics()
            unc_m_final = sim_unc.metrics()
            assignment_changes = sum(1 for tr in sim_ctrl.trace if tr.get("event_type") in ("task_dispatched", "route_replanned", "task_aborted"))

            # Build honest scientific warnings
            sci_warnings = list(sc.warnings)
            if final_cmp["net_avoided_area_km2"] < 0:
                sci_warnings.append(
                    f"Negative simulated net avoided area ({final_cmp['net_avoided_area_km2']:.3f} km²) — "
                    "controlled run exceeded uncontrolled area; value is preserved honestly without clamping."
                )
            elif final_cmp["net_avoided_area_km2"] == 0 and effective_policy != "none":
                sci_warnings.append(
                    "Zero net simulated area avoided. Units may have arrived too late, lacked capacity, "
                    "been blocked by terrain, or faced a tiny/contained fire."
                )
            if sim_ctrl.violations > 0:
                sci_warnings.append(
                    f"{sim_ctrl.violations} unit(s) experienced simulated fire contact and were removed from service."
                )
            if sim_unc.env.boundary_crossed or sim_ctrl.env.boundary_crossed:
                sci_warnings.append(
                    "Simulated fire reached the 6.4×6.4 km grid boundary (domain clipping active — perimeter beyond tile is unmodeled)."
                )
            if sim_ctrl.contained is None:
                sci_warnings.append(
                    "Strict containment criterion (3 consecutive settled ticks with zero active/in-flight edges and zero boundary contact) "
                    "was NOT satisfied by end of simulation. Fire is NOT declared contained."
                )
            if sim_ctrl.fallbacks > 0:
                sci_warnings.append(
                    f"Optimization solver fell back to deterministic greedy {sim_ctrl.fallbacks} time(s)."
                )
            if not conservation["ok"]:
                sci_warnings.append("INVENTORY CONSERVATION CHECK FAILED — inspect Resources tab.")

            timings["metrics_and_packaging_ms"] = round((perf_counter() - t_m0) * 1000.0, 2)
            timings["total_ms"] = round((perf_counter() - t_total0) * 1000.0, 2)

            result_bundle = {
                "run_id": run_id,
                "scenario_ref": sc.scenario_ref,
                "scenario_summary": sc.public_summary(),
                "configuration": {
                    "strategy": req.strategy,
                    "effective_policy": effective_policy,
                    "engine": req.engine,
                    "seed": req.seed,
                    "horizon_ticks": cfg.horizon,
                    "horizon_hours": round(cfg.horizon / 6.0, 2),
                    "time_step_min": 10,
                    "matched_branches": True,
                    "learned_react_used_as_baseline": False,
                    "planner": req.planner.model_dump(),
                    "fleet": req.fleet.model_dump(),
                },
                "comparison_summary": {
                    **final_cmp,
                    "intervention_count": len(sim_ctrl.events),
                    "successful_intervention_count": sum(1 for e in sim_ctrl.events if e["cells_modified"] > 0),
                    "aborted_task_count": sum(1 for j in sim_ctrl.jobs if j.status == "aborted"),
                    "expired_task_count": sum(1 for a in assignments_out if a["status"] == "expired"),
                    "total_tasks": len(sim_ctrl.jobs),
                    "completed_tasks": sum(1 for j in sim_ctrl.jobs if j.status == "completed"),
                    "refills_completed": int(ctrl_m_final["refills"]),
                    "total_travel_km": round(float(ctrl_m_final["travel_km"]), 2),
                    "assignment_changes": int(assignment_changes),
                    "reroutes": int(sim_ctrl.reroutes),
                    "constraint_violations": int(sim_ctrl.violations),
                    "optimizer_fallbacks": int(sim_ctrl.fallbacks),
                    "unreachable_attempts": int(sim_ctrl.failures),
                    "budget_used_ticks": int(cfg.budget - sim_ctrl.left),
                    "budget_total_ticks": int(cfg.budget),
                    "uncontrolled_boundary_crossed": bool(sim_unc.env.boundary_crossed),
                    "controlled_boundary_crossed": bool(sim_ctrl.env.boundary_crossed),
                    "uncontrolled_contained": bool(sim_unc.contained is not None),
                    "controlled_contained": bool(sim_ctrl.contained is not None),
                    "controlled_contain_min": None if sim_ctrl.contained is None else int(sim_ctrl.contained * 10),
                    "optimizer_time_ms": timings["optimizer_planner_ms"],
                    "uncontrolled_metrics": unc_m_final,
                    "controlled_metrics": ctrl_m_final,
                },
                "frames_metrics": frames_metrics,
                "frames_depots": frames_depots,
                "timeline_agents": timeline_agents,
                "unit_trajectories": trajectories,
                "unit_summaries": unit_summaries,
                "assignments": assignments_out,
                "interventions": interventions_out,
                "explainability_cycles": explainability,
                "conservation": conservation,
                "initial_feasibility": initial_feasibility,
                "final_feasibility": final_feasibility,
                "initial_depot": {k: int(v) for k, v in sim_ctrl.initial.items()},
                "warnings": list(dict.fromkeys(sci_warnings)),
                "timings_ms": timings,
                "disclaimer": (
                    "Matched research simulation comparing uncontrolled vs controlled runs on the exact same "
                    f"'{req.engine}' propagation engine with constant issue-time weather persistence. "
                    "NOT validated operational firefighting guidance."
                ),
                # Server-only dynamic frame buffers for fast <1ms PNG rendering during playback
                "_geo": sc.geo,
                "_init_mask": sc.initial_fire_mask,
                "_unc_states": unc_states,
                "_ctrl_states": ctrl_states,
                "_ctrl_fb": ctrl_fb,
                "_ctrl_water": ctrl_water,
                "_ctrl_ret": ctrl_ret,
                "_frames_agents": frames_agents,
                "_png_cache": OrderedDict(),
            }
            with self._lock:
                self._run_results[run_id] = result_bundle
                self._evict_lru(self._run_results, None, self._max_runs)
                entry["timings_ms"] = timings
            self._set_stage(entry, "completed", step_index=cfg.horizon, message="Simulation completed.")
        except Exception as exc:
            with self._lock:
                entry["error"] = str(exc)
            self._set_stage(entry, "failed", message=str(exc))

    # ---------- Run Queries ----------

    def get_run_status(self, run_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            entry = self._runs.get(run_id)
            if entry is None or self._run_owners.get(run_id) != owner:
                raise KeyError(f"Unknown simulation run: {run_id}")
            return dict(entry)

    def cancel_run(self, run_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            entry = self._runs.get(run_id)
            if entry is None or self._run_owners.get(run_id) != owner:
                raise KeyError(f"Unknown simulation run: {run_id}")
            ev = self._run_cancels.get(run_id)
            if ev is not None:
                ev.set()
            return dict(entry)

    def _get_result(self, run_id: str, owner: str) -> dict[str, Any]:
        with self._lock:
            if self._run_owners.get(run_id) != owner:
                raise KeyError(f"Unknown simulation run: {run_id}")
            res = self._run_results.get(run_id)
            if res is None:
                entry = self._runs.get(run_id)
                if entry is not None and entry["status"] != "completed":
                    raise RuntimeError(f"Run '{run_id}' is not completed (status: {entry['status']}).")
                raise KeyError(f"Simulation result expired or unavailable: {run_id}")
            return res

    def get_run_result(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {k: v for k, v in res.items() if not k.startswith("_")}

    def get_run_frames_manifest(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {
            "run_id": run_id,
            "total_frames": len(res["frames_metrics"]),
            "time_step_min": 10,
            "bounds_wgs84": res["scenario_summary"]["grid"]["bounds_wgs84"],
            "frames": res["frames_metrics"],
        }

    def get_run_frame(self, run_id: str, step_index: int, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        n = len(res["frames_metrics"])
        if step_index < 0 or step_index >= n:
            raise ValueError(f"step_index {step_index} out of range (0..{n - 1}).")
        return {
            "run_id": run_id,
            "step_index": step_index,
            "metrics": res["frames_metrics"][step_index],
            "depot": res["frames_depots"][step_index],
            "agents": res["_frames_agents"][step_index],
            "overlay_urls": {
                "uncontrolled": f"/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}/overlay/uncontrolled.png",
                "controlled": f"/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}/overlay/controlled.png",
                "diff": f"/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}/overlay/diff.png",
                "avoided": f"/api/v1/contain/interactive/runs/{run_id}/frames/{step_index}/overlay/avoided.png",
            },
        }

    def get_run_frame_png(self, run_id: str, step_index: int, kind: str, owner: str) -> bytes:
        res = self._get_result(run_id, owner)
        n = len(res["frames_metrics"])
        if step_index < 0 or step_index >= n:
            raise ValueError(f"step_index {step_index} out of range (0..{n - 1}).")
        if kind not in ("uncontrolled", "controlled", "diff", "avoided"):
            raise ValueError(f"Unsupported overlay kind: {kind}")
        key = (step_index, kind)
        cache: OrderedDict = res["_png_cache"]
        with self._lock:
            cached = cache.get(key)
            if cached is not None:
                cache.move_to_end(key)
                return cached
        geo = res["_geo"]
        if kind == "uncontrolled":
            rgba = colorize_sim_state(res["_unc_states"][step_index])
        elif kind == "controlled":
            rgba = colorize_sim_state(
                res["_ctrl_states"][step_index],
                firebreak_mask=res["_ctrl_fb"][step_index],
                water_mask=res["_ctrl_water"][step_index],
                retardant_mask=res["_ctrl_ret"][step_index],
            )
        else:
            rgba = colorize_diff_state(
                res["_init_mask"],
                res["_unc_states"][step_index],
                res["_ctrl_states"][step_index],
                firebreak_mask=res["_ctrl_fb"][step_index],
                mode=kind,
            )
        png = geo.encode_rgba_png(rgba)
        with self._lock:
            cache[key] = png
            while len(cache) > 400:
                cache.popitem(last=False)
        return png

    def get_run_agents(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {"run_id": run_id, "unit_summaries": res["unit_summaries"], "final_agents": res["_frames_agents"][-1]}

    def get_run_interventions(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {"run_id": run_id, "total": len(res["interventions"]), "interventions": res["interventions"]}

    def get_run_assignments(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {
            "run_id": run_id,
            "total": len(res["assignments"]),
            "assignments": res["assignments"],
            "explainability_cycles": res["explainability_cycles"],
        }

    def get_run_resources(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {
            "run_id": run_id,
            "initial_depot": res["initial_depot"],
            "frames_depots": res["frames_depots"],
            "conservation": res["conservation"],
            "unit_summaries": res["unit_summaries"],
        }

    def get_run_comparison(self, run_id: str, owner: str) -> dict[str, Any]:
        res = self._get_result(run_id, owner)
        return {
            "run_id": run_id,
            "comparison_summary": res["comparison_summary"],
            "frames_metrics": res["frames_metrics"],
            "initial_feasibility": res["initial_feasibility"],
            "final_feasibility": res["final_feasibility"],
            "warnings": res["warnings"],
        }
