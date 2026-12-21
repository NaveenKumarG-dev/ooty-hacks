"""Compatibility view for the team's v1 synthetic scenario envelope."""

from .simulation import Simulation
from .units import State, Agent, LINE, WATER, RET, SUPPORT

TASKS = {
    LINE: "build_control_line",
    WATER: "drop_water",
    RET: "drop_retardant",
    "refill": "refill",
    "reposition": "reposition",
}


def agent_state(a: Agent) -> dict:
    t = a.task
    progress = t.progress / t.duration if t else 0.0
    active = None
    if t:
        active = dict(
            task_id=t.id,
            agent_id=a.id,
            task_type=TASKS[t.action],
            status=t.status,
            target_cells=[t.target],
            assigned_step=t.assigned,
            estimated_duration_min=(t.duration + t.travel) * 10,
            progress=progress,
            priority=max(1, min(5, round(t.priority))),
            rationale=t.purpose,
        )
    out = dict(
        agent_id=a.id,
        agent_type=a.kind,
        name=a.id,
        status=State.TRAVEL if a.state == State.RETURN else a.state,
        row=a.pos[0],
        col=a.pos[1],
        lon=None,
        lat=None,
        speed_cells_per_step=a.spec.speed,
        cooldown_remaining_min=10 * a.wait,
        task_progress=progress,
        active_task=active,
        planned_route=list(a.route),
        planned_route_wgs84=None,
        is_provisional=True,
    )
    for action, key in [(LINE, "line_cells"), (WATER, "water_l"), (RET, "retardant_l")]:
        out["capacity_" + key] = a.spec.capacity if a.spec.action == action else 0
        out["remaining_" + key] = a.stock if a.spec.action == action else 0
    return out


def response(
    sim: Simulation, baseline: Simulation, scenario_id: str, *, legacy_synthetic: bool = False
) -> dict:
    """Provide matched metrics. The legacy mode is only for simulated synthetic fixtures."""
    import numpy as np

    if (
        baseline.now != sim.now
        or baseline.policy != "none"
        or type(sim.env.model) != type(baseline.env.model)
        or not np.array_equal(sim.env.scenario.initial_fire_mask, baseline.env.scenario.initial_fire_mask)
    ):
        raise ValueError("Expected matched baseline")
    n = int(baseline.env.burned_or_burning_mask.sum())
    m = int(sim.env.burned_or_burning_mask.sum())
    units = list(sim.units.values())

    def pct(k):
        return 100 * sum(a.consumed for a in units if a.spec.action == k) / max(sim.initial[k], 1)

    empty = any(a.state == State.EMPTY for a in units)
    issues = []
    if sim.violations:
        issues.append(
            dict(
                code="FIRE_CONTACT",
                severity="error",
                message=f"{sim.violations} units removed after simulated fire contact",
                agent_id=None,
                task_id=None,
                shortfall_amount=None,
                shortfall_unit=None,
            )
        )
    status = (
        "resource_exhausted" if empty else "partial_feasible" if issues or sim.failures else "feasible"
    )
    if not sim.events and not any(a.task for a in units) and sim.contained is None and not empty:
        status = "infeasible"
    metrics = dict(
        horizon_steps=sim.now,
        horizon_hours=sim.now / 6,
        baseline_burned_cells=n,
        baseline_burned_area_km2=n * 0.01,
        intervention_burned_cells=m,
        intervention_burned_area_km2=m * 0.01,
        burned_area_avoided_km2=(n - m) * 0.01,
        burned_area_avoided_pct=100 * (n - m) / max(1, n),
        containment_progress_pct=100.0 if sim.contained else 0.0,
        water_utilization_pct=pct(WATER),
        retardant_utilization_pct=pct(RET),
        line_utilization_pct=pct(LINE),
        resource_exhausted=empty,
    )
    recs = []
    planned = []
    for a in units:
        t = a.task
        if t is None or t.action in SUPPORT:
            continue
        start = max(sim.now, t.assigned + t.travel)
        recs.append(
            dict(
                recommendation_id=t.id,
                agent_id=a.id,
                agent_type=a.kind,
                action_type=t.action,
                target_cells=[t.target],
                start_step=start,
                estimated_cost_water_l=t.quantity if t.action == WATER else 0,
                estimated_cost_retardant_l=t.quantity if t.action == RET else 0,
                estimated_area_saved_km2=None,
                confidence=None,
                rationale=t.purpose,
            )
        )
        planned.append(
            dict(
                step_index=start + t.duration - t.progress,
                timestamp_utc=None,
                agent_id=a.id,
                action_type=t.action,
                rows=[t.target[0]],
                cols=[t.target[1]],
                strength=a.spec.strength,
                cells_modified=0,
            )
        )
    return dict(
        contract_version="1.0.0" if legacy_synthetic else "1.1.0",
        plan_id=f"{scenario_id}-{sim.policy}-{sim.now}",
        scenario_id=scenario_id,
        session_id=None,
        data_origin="provisional_synthetic" if legacy_synthetic else "simulated",
        is_provisional=True,
        model_availability="provisional",
        status=status,
        agents=[agent_state(a) for a in units],
        recommendations=recs,
        interventions_planned=planned,
        metrics=metrics,
        constraint_violations=issues,
        agents_geojson=None,
        routes_geojson=None,
        interventions_geojson=None,
        disclaimer="Phase 4 simulated counterfactual with assumed units and effects. Research only.",
    )


def resources(config: dict, bases: dict, specs=None) -> tuple[list[Agent], dict[str, int]]:
    """Translate explicit v1 totals and caller-provided staging positions without creating stock."""
    from .units import SPECS
    from math import isfinite

    specs = SPECS if specs is None else specs
    totals = {}
    for action, key in [
        (WATER, "total_water_liters"),
        (RET, "total_retardant_liters"),
        (LINE, "max_control_line_cells"),
    ]:
        v = config[key]
        if not isfinite(v) or v < 0 or int(v) != v:
            raise ValueError("Whole units of inventory required")
        totals[action] = int(v)
    agents = []
    for kind in SPECS:
        count = config["max_" + kind + "s"]
        if type(count) != int or count < 0 or len(bases.get(kind, [])) > count:
            raise ValueError("Invalid fleet count")
        for i, pos in enumerate(bases.get(kind, []), 1):
            spec = specs[kind]
            totals[spec.action] -= spec.capacity
            if totals[spec.action] < 0:
                raise ValueError("Insufficient inventory for initial loads")
            agents.append(Agent(f"{kind}-{i}", kind, tuple(pos), spec))
    if set(bases) - set(SPECS):
        raise ValueError("Unknown unit")
    return agents, totals
