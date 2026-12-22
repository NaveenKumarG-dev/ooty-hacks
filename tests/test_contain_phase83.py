"""Comprehensive tests for Phase 8.3 heterogeneous capabilities, logistics, feasibility, and predictive optimizer."""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pytest

from fireline.contain.capabilities import (
    EXTENDED_PROFILES,
    Facility,
    LifecycleState,
    TRANSFER,
    build_synthetic_facilities,
    validate_transition,
)
from fireline.contain.feasibility import FeasibilityStatus, assess_feasibility
from fireline.contain.logistics import LogisticsSimulation, SupportAgent
from fireline.contain.predictive import (
    EXPERIMENTAL_POLICIES,
    PredictiveLogisticsSimulation,
    PredictiveSimulation,
    build_weather_ensemble,
    fast_clone_sim,
    generate_candidate_plans,
    make_predictive_config,
    select_predictive_plan,
)
from fireline.contain.scenarios import build
from fireline.contain.simulation import Settings
from fireline.contain.units import Agent, LINE, RET, State, WATER


def test_capability_registry_and_legacy_preservation():
    from fireline.contain.units import SPECS

    for kind, spec in SPECS.items():
        prof = EXTENDED_PROFILES[kind]
        assert prof.to_spec() == spec
        assert prof.provenance
        lo, hi = prof.strength_uncertainty_bounds
        assert lo <= prof.strength <= hi
    wt = EXTENDED_PROFILES["water_tender"]
    assert not wt.can_directly_suppress
    assert wt.action == TRANSFER
    assert wt.material == WATER
    assert EXTENDED_PROFILES["air_tanker"].compatible_facilities == ("airtanker_base",)
    assert "water_source" in EXTENDED_PROFILES["helicopter"].compatible_facilities


def test_lifecycle_fsm_validates_transitions():
    validate_transition(LifecycleState.AVAILABLE, LifecycleState.DISPATCHED, "assign")
    validate_transition(LifecycleState.DISPATCHED, LifecycleState.WITHDRAWING, "escape")
    validate_transition(LifecycleState.WITHDRAWING, LifecycleState.WAITING, "rest")
    with pytest.raises(ValueError, match="Illegal lifecycle transition"):
        validate_transition(LifecycleState.UNAVAILABLE, LifecycleState.AVAILABLE, "resurrect")
    with pytest.raises(ValueError, match="Illegal lifecycle transition"):
        validate_transition(LifecycleState.AVAILABLE, LifecycleState.INTERVENING, "teleport")
    with pytest.raises(ValueError, match="non-empty reason"):
        validate_transition(LifecycleState.AVAILABLE, LifecycleState.DISPATCHED, "")


def test_facility_queues_and_outage():
    fac = Facility(
        id="w-1",
        kind="water_source",
        pos=(10, 10),
        supported_actions=(WATER,),
        compatible_kinds=("engine", "helicopter"),
        stock={WATER: 4000},
        max_parallel_service=1,
    )
    assert fac.can_serve("engine", WATER)
    assert not fac.can_serve("air_tanker", RET)
    assert not fac.can_serve("air_tanker", WATER)
    assert fac.request_bay("engine-1") is True
    assert fac.request_bay("helicopter-1") is False
    assert fac.wait_queue == ["helicopter-1"]
    fac.release_bay("engine-1")
    assert fac.request_bay("helicopter-1") is True
    assert fac.wait_queue == []
    fac.outage = True
    assert not fac.can_serve("engine", WATER)


def test_logistics_conservation_with_water_tender_and_mobilization():
    case = build("wind", None, Settings(horizon=36, interval=6))
    src = case.start("aniso", "rolling", record=False)
    staging = src.units["hand_crew-1"].base
    facs = build_synthetic_facilities(src.map, src.depot, staging, src.env.scenario.initial_fire_mask)
    tender = SupportAgent("water_tender-1", "water_tender", staging, EXTENDED_PROFILES["water_tender"])
    lsim = LogisticsSimulation(
        src.env, src.map, list(src.units.values()) + [tender], facs, policy="rolling", cfg=src.cfg
    )
    # Mobilization holds agents initially before first dispatch.
    assert lsim.mobilization_left["dozer-1"] == EXTENDED_PROFILES["dozer"].mobilization_ticks
    for i in range(36):
        lsim.step(case.weather[int(i >= 18)])
        audit = lsim.verify_conservation()
        assert audit["ok"], f"Conservation failed at tick {i}: {audit}"
    assert lsim.mobilization_ticks_total > 0


def test_aerial_wind_limit_grounds_aircraft():
    case = build("wind", None, Settings(horizon=12, interval=6))
    # Set extreme wind above both helicopter (22 m/s) and air_tanker (25 m/s) limits.
    case.weather[0].wind_speed_ms[:] = 30.0
    src = case.start("aniso", "rolling", record=False)
    staging = src.units["hand_crew-1"].base
    facs = build_synthetic_facilities(src.map, src.depot, staging, src.env.scenario.initial_fire_mask)
    lsim = LogisticsSimulation(
        src.env, src.map, list(src.units.values()), facs, policy="rolling", cfg=src.cfg, enable_mobilization=False
    )
    lsim.step(case.weather[0])
    assert lsim.wind_hold_ticks >= 1
    assert lsim.units["helicopter-1"].task is None
    assert lsim.units["air_tanker-1"].task is None


def test_feasibility_adversarial_states():
    # 1. Infeasible blocked scenario -> accessibility constrained & certified infeasible.
    inf_case = build("infeasible", None, Settings(horizon=24, interval=6))
    inf_sim = inf_case.start("aniso", "rolling", record=False)
    inf_sim.refresh(inf_case.weather[0])
    rep = assess_feasibility(inf_sim)
    assert rep.status == FeasibilityStatus.ACCESSIBILITY_CONSTRAINED.value
    assert rep.is_certified_infeasible is True
    assert rep.strict_containment_claimed is False

    # 2. Zero operational resources -> resource constrained & certified infeasible.
    no_res = build("slow", None, Settings(horizon=24, interval=6))
    nr_sim = no_res.start("aniso", "rolling", record=False)
    for aid in list(nr_sim.units):
        nr_sim.unavailable(aid)
    nr_sim.refresh(no_res.weather[0])
    rep_nr = assess_feasibility(nr_sim)
    assert rep_nr.status == FeasibilityStatus.RESOURCE_CONSTRAINED.value
    assert rep_nr.is_certified_infeasible is True

    # 3. Solver timeout -> NOT certified infeasible!
    rep_to = assess_feasibility(nr_sim, solver_timed_out=True)
    assert rep_to.status == FeasibilityStatus.SOLVER_TIME_LIMIT.value
    assert rep_to.is_certified_infeasible is False

    # 4. Missing eta -> insufficient info.
    no_eta_sim = build("slow", None, Settings(horizon=24, interval=6)).start("aniso", "rolling", record=False)
    no_eta_sim.eta = None
    assert assess_feasibility(no_eta_sim).status == FeasibilityStatus.INSUFFICIENT_INFO.value


def test_fast_clone_matches_deepcopy_and_rollout_is_immutable():
    case = build("clusters", None, Settings(horizon=24, interval=6))
    wx = case.weather[0]
    src = case.start("aniso", "rolling", record=False)
    sim = PredictiveSimulation(
        src.env, src.map, list(src.units.values()), src.depot, mode="predictive_rollout_no_react", cfg=src.cfg
    )
    sim.step(wx)
    snap_arr = sim.env.arrival_time_min.copy()
    snap_left = sim.left
    c_deep = deepcopy(sim)
    c_fast = fast_clone_sim(sim)
    c_deep._in_rollout = True
    c_fast._in_rollout = True
    for _ in range(12):
        c_deep.step(wx)
        c_fast.step(wx)
    np.testing.assert_array_equal(c_deep.env.arrival_time_min, c_fast.env.arrival_time_min)
    assert c_deep.metrics()["burned_km2"] == c_fast.metrics()["burned_km2"]
    np.testing.assert_array_equal(sim.env.arrival_time_min, snap_arr)
    assert sim.left == snap_left


def test_predictive_modes_and_nonanticipativity():
    case_a = build("veer", None, Settings(horizon=18, interval=6))
    case_b = deepcopy(case_a)
    case_b.weather[1].wind_speed_ms[:] = 40.0
    case_b.weather[1].wind_dir_from_deg[:] = 45.0
    for mode in ("scheduler_v1", "predictive_rollout_no_react", "predictive_robust_v1", "predictive_mcts_v1"):
        sa = case_a.start("aniso", "rolling", record=False)
        sb = case_b.start("aniso", "rolling", record=False)
        pa = PredictiveSimulation(
            sa.env, sa.map, list(sa.units.values()), sa.depot, mode=mode, cfg=sa.cfg,
            pred_cfg=make_predictive_config(mode, mcts_iterations=6, rollout_horizon_ticks=12),
        )
        pb = PredictiveSimulation(
            sb.env, sb.map, list(sb.units.values()), sb.depot, mode=mode, cfg=sb.cfg,
            pred_cfg=make_predictive_config(mode, mcts_iterations=6, rollout_horizon_ticks=12),
        )
        pa.step(case_a.weather[0])
        pb.step(case_b.weather[0])
        assert pa.last_decision["selected_candidate"] == pb.last_decision["selected_candidate"]
        assert pa.last_decision["feasibility"]["strict_containment_claimed"] is False


def test_weather_ensemble_probabilities_sum_to_one():
    case = build("slow", None, Settings())
    ens = build_weather_ensemble(case.weather[0], include_uncertainty=True)
    assert len(ens) == 3
    assert np.isclose(sum(p for _, p, _ in ens), 1.0)
    assert ens[0][0] == "nominal"


def test_predictive_timeout_falls_back_cleanly():
    case = build("wind", None, Settings(horizon=12, interval=6))
    src = case.start("aniso", "rolling", record=False)
    sim = PredictiveSimulation(
        src.env, src.map, list(src.units.values()), src.depot, mode="predictive_rollout_no_react", cfg=src.cfg,
        pred_cfg=make_predictive_config("predictive_rollout_no_react", wall_time_cap_s=0.0, rollout_horizon_ticks=6),
    )
    sim.refresh(case.weather[0])
    chosen, diag = select_predictive_plan(sim, case.weather[0], sim.pred_cfg, "predictive_rollout_no_react")
    assert diag["solver_status"] == "time_limit_best_so_far"
    assert diag["candidates_evaluated"] == 1
    assert diag["fallback_reason"] == "wall_time_cap"
    assert diag["feasibility"]["is_certified_infeasible"] is False
    # Still safe to execute!
    for o in chosen:
        assert sim.dispatch(o)


def test_predictive_logistics_end_to_end_and_checkpoint():
    case = build("clusters", None, Settings(horizon=18, interval=6))
    src = case.start("aniso", "rolling", record=False)
    staging = src.units["hand_crew-1"].base
    facs = build_synthetic_facilities(src.map, src.depot, staging, src.env.scenario.initial_fire_mask)
    tender = SupportAgent("water_tender-1", "water_tender", staging, EXTENDED_PROFILES["water_tender"])
    sim = PredictiveLogisticsSimulation(
        src.env, src.map, list(src.units.values()) + [tender], facs,
        mode="predictive_rollout_no_react", cfg=src.cfg,
        pred_cfg=make_predictive_config("predictive_rollout_no_react", rollout_horizon_ticks=12),
    )
    sim.step(case.weather[0])
    cp = sim.checkpoint()
    for _ in range(11):
        sim.step(case.weather[0])
    expected_area = sim.metrics()["burned_km2"]
    expected_arr = sim.env.arrival_time_min.copy()
    assert sim.verify_conservation()["ok"]
    sim.restore(cp)
    for _ in range(11):
        sim.step(case.weather[0])
    assert sim.metrics()["burned_km2"] == expected_area
    np.testing.assert_array_equal(sim.env.arrival_time_min, expected_arr)
    assert sim.verify_conservation()["ok"]


def test_degenerate_empty_fleet_and_exhausted_stock():
    case = build("exhaustion", None, Settings(horizon=18, interval=6))
    src = case.start("aniso", "rolling", record=False)
    sim = PredictiveSimulation(
        src.env, src.map, list(src.units.values()), src.depot, mode="predictive_rollout_no_react", cfg=src.cfg
    )
    for _ in range(18):
        sim.step(case.weather[0])
    assert sim.metrics()["violations"] == 0
    # Empty fleet case.
    empty_src = case.start("aniso", "rolling", record=False)
    empty_sim = PredictiveSimulation(
        empty_src.env, empty_src.map, [], {}, mode="predictive_rollout_no_react", cfg=empty_src.cfg
    )
    empty_sim.step(case.weather[0])
    assert empty_sim.metrics()["tasks"] == 0
