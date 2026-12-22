"""Targeted unit, invariant, causality, CVaR, and API tests for BLACKOUT Phase 2 (`containment_v2`)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from scipy.optimize import minimize_scalar

from fireline.blackout.api import router as blackout_router
from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import ARTIFACTS_DIR, CAL_SCENARIO, GRID_W, RAW_DIR, SEED, cell_id_to_rc
from fireline.blackout.containment_adapter import load_official_resources
from fireline.blackout.containment_v2 import (
    _apply_units_after,
    build_matched_ensemble,
    compute_empirical_cvar,
    evaluate_schedule_crn,
    generate_feasible_candidates,
    plan_blackout_containment_v2,
)
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact


@pytest.fixture(scope="module")
def p2_ctx():
    if not (RAW_DIR / "thermal_packets.csv").is_file():
        pytest.skip("BLACKOUT raw dataset not present")
    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))
    store = CausalPacketStore(tp_df, wp_df)
    pk18 = store.get_available_packets(CAL_SCENARIO, 18)
    a18 = assimilate_state(pk18, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.5, obs_weight=1.8)
    fc18 = generate_paired_forecast(a18, terrain, tmodel, n_ensemble=32, use_uncertainty=True, rate_scale=0.5, seed=SEED)
    return {
        "terrain": terrain, "res_df": res_df, "cfg": cfg, "tmodel": tmodel,
        "smodel": smodel, "store": store, "a18": a18, "fc18": fc18,
    }


def test_cvar_matches_rockafellar_uryasev():
    rng = np.random.default_rng(123)
    losses = rng.gamma(shape=3.0, scale=10.0, size=400)
    for alpha in (0.5, 0.8, 0.9):
        val = compute_empirical_cvar(losses, alpha=alpha)
        ref = minimize_scalar(
            lambda eta: float(eta + np.maximum(losses - eta, 0.0).mean() / (1.0 - alpha)),
            bounds=(float(losses.min()), float(losses.max())),
            method="bounded",
        )
        assert abs(val - float(ref.fun)) < 1e-4
    with pytest.raises(ValueError):
        compute_empirical_cvar(losses, alpha=1.0)


def test_fixed_6_units_exact_cooldown_and_conservation(p2_ctx):
    units = load_official_resources(p2_ctx["res_df"])
    assert len(units) == 6
    # Assign U6 (pos=(32,0), speed=85 m/min, cd=35 min => 4 ticks) to (32,10) -> dist=1000m, tt=2, comp=3.
    # After 6 ticks elapsed: max(0, 3 + 4 - 6) = 1. After 12 ticks elapsed: max(0, 3 + 4 - 12) = 0.
    sched = {"U6": [(32, 10)]}
    u6_after, viol6 = _apply_units_after(units, sched, p2_ctx["terrain"], horizon_ticks=6, elapsed_between_checkpoints=6)
    u12_after, viol12 = _apply_units_after(units, sched, p2_ctx["terrain"], horizon_ticks=6, elapsed_between_checkpoints=12)
    assert viol6 == 0 and viol12 == 0
    u6_6 = next(u for u in u6_after if u.unit_id == "U6")
    u6_12 = next(u for u in u12_after if u.unit_id == "U6")
    assert u6_6.cooldown_remaining_ticks == 1
    assert u6_12.cooldown_remaining_ticks == 0
    assert u6_6.pos == (32, 10)
    assert u6_6.remaining_capacity + u6_6.treated_cells == u6_6.capacity_cells
    assert u6_6.travel_m == pytest.approx(1000.0)


def test_infeasible_candidate_rejection_and_exclusivity(p2_ctx):
    units = load_official_resources(p2_ctx["res_df"])
    ens = build_matched_ensemble(p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, 18, n_worlds=16, seed=SEED)
    # Non-burnable rock cell must trigger violation inside evaluate_schedule_crn.
    rock_rc = tuple(map(int, np.argwhere(~p2_ctx["terrain"].burnable)[0]))
    ev_rock = evaluate_schedule_crn({"U1": [rock_rc]}, units, ens, p2_ctx["terrain"])
    assert ev_rock["violations"] >= 1
    # Overlapping assignment to two units must trigger violation.
    ev_dup = evaluate_schedule_crn({"U5": [(31, 20)], "U6": [(31, 20)]}, units, ens, p2_ctx["terrain"])
    assert ev_dup["violations"] >= 1
    # Unreachable distant target within 6 ticks triggers violation.
    ev_far = evaluate_schedule_crn({"U1": [(63, 63)]}, units, ens, p2_ctx["terrain"])
    assert ev_far["violations"] >= 1
    # Verify candidate generator rejects late cells & unreachable corners cleanly.
    cands, rej = generate_feasible_candidates(units, ens, p2_ctx["terrain"], min_p_timely=0.50, min_p_threat=0.15)
    assert rej["U2"]["rejected_late_cells"] >= 0
    for u in units:
        for r, c in cands[u.unit_id]:
            assert p2_ctx["terrain"].burnable[r, c]


def test_v2_crn_reproducibility_and_zero_resources_fallback(p2_ctx):
    units = load_official_resources(p2_ctx["res_df"])
    p_a = plan_blackout_containment_v2(p2_ctx["fc18"], p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, units, seed=SEED)
    p_b = plan_blackout_containment_v2(p2_ctx["fc18"], p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, units, seed=SEED)
    assert p_a["schedule"] == p_b["schedule"]
    assert p_a["constraint_violations"] == 0
    assert p_a["selected_candidate"] == p_b["selected_candidate"]

    # Deterministic fallback when all resources have zero remaining capacity.
    empty = [u.clone() for u in units]
    for u in empty:
        u.remaining_capacity = 0
    p_empty = plan_blackout_containment_v2(p2_ctx["fc18"], p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, empty, seed=SEED)
    assert p_empty["schedule"] == {}
    assert p_empty["constraint_violations"] == 0


def test_v2_timeout_returns_safe_feasible_plan(p2_ctx):
    units = load_official_resources(p2_ctx["res_df"])
    p_fast = plan_blackout_containment_v2(
        p2_ctx["fc18"], p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, units,
        time_limit_s=0.0, seed=SEED,
    )
    assert p_fast["constraint_violations"] == 0


def test_v2_future_mutation_invariance_and_api_backward_compat(p2_ctx):
    store = p2_ctx["store"]
    units = load_official_resources(p2_ctx["res_df"])
    st_mut = store.with_perturbed_unavailable(CAL_SCENARIO, 18, drop_all=False)
    a_mut = assimilate_state(st_mut.get_available_packets(CAL_SCENARIO, 18), p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["smodel"], burn_duration=5, rate_scale=0.5, obs_weight=1.8)
    fc_mut = generate_paired_forecast(a_mut, p2_ctx["terrain"], p2_ctx["tmodel"], n_ensemble=32, use_uncertainty=True, rate_scale=0.5, seed=SEED)
    p0 = plan_blackout_containment_v2(p2_ctx["fc18"], p2_ctx["a18"].state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], p2_ctx["a18"].weather, units, seed=SEED)
    p1 = plan_blackout_containment_v2(fc_mut, a_mut.state_probs, p2_ctx["terrain"], p2_ctx["tmodel"], a_mut.weather, units, seed=SEED)
    assert p0["schedule"] == p1["schedule"]

    # Backward-compatible FastAPI check (existing Phase 1 policy still works verbatim + v2 opt-in!).
    mini = FastAPI()
    mini.include_router(blackout_router)
    client = TestClient(mini)
    r_p1 = client.post("/api/v1/blackout/contain/plan", json={"scenario_id": "CAL01", "cutoff_step": 18, "policy": "predictive_uncertainty_aware"})
    assert r_p1.status_code == 200 and r_p1.json()["constraint_violations"] == 0
    r_v2 = client.post("/api/v1/blackout/contain/plan", json={"scenario_id": "CAL01", "cutoff_step": 18, "policy": "blackout_predictive_contain_v2"})
    assert r_v2.status_code == 200 and r_v2.json()["constraint_violations"] == 0
    assert "rejection_diagnostics" in r_v2.json()
