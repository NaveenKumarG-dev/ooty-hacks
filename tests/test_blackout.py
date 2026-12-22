"""Comprehensive unit, invariant, leakage, adversarial, and API tests for Mission 01: THE BLACKOUT."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fireline.blackout.api import router as blackout_router
from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ALL_SCENARIOS,
    ARTIFACTS_DIR,
    BLIND_SCENARIOS,
    CAL_SCENARIO,
    CHECKPOINTS,
    OUTPUTS_DIR,
    RAW_DIR,
    SEED,
    cell_id_to_rc,
    rc_to_cell_id,
)
from fireline.blackout.containment_adapter import load_official_resources, plan_blackout_containment
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import AvailablePackets, CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import SensorLikelihoodModel
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact
from fireline.blackout.weather import reconstruct_weather


@pytest.fixture(scope="module")
def blackout_ctx():
    if not (RAW_DIR / "thermal_packets.csv").is_file():
        pytest.skip("BLACKOUT raw dataset not present")
    ter_df, ter_audit = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, tp_audit = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, wp_audit = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    cfg = json.loads((ARTIFACTS_DIR / "frozen_inference_config.json").read_text(encoding="utf-8"))
    tmodel = TransitionModelArtifact.load(Path(cfg["transition_model_path"]))
    smodel = SensorLikelihoodModel.load(Path(cfg["sensor_model_path"]))
    store = CausalPacketStore(tp_df, wp_df)
    return {
        "ter_df": ter_df,
        "ter_audit": ter_audit,
        "terrain": terrain,
        "tp_df": tp_df,
        "tp_audit": tp_audit,
        "wp_df": wp_df,
        "wp_audit": wp_audit,
        "res_df": res_df,
        "cfg": cfg,
        "tmodel": tmodel,
        "smodel": smodel,
        "store": store,
    }


def test_cell_id_roundtrip_and_bounds():
    assert cell_id_to_rc("C0000") == (0, 0)
    assert cell_id_to_rc("C0063") == (0, 63)
    assert cell_id_to_rc("C4032") == (63, 0)
    assert cell_id_to_rc("C4095") == (63, 63)
    assert rc_to_cell_id(31, 31) == "C2015"
    with pytest.raises(ValueError):
        cell_id_to_rc("C4096")
    with pytest.raises(ValueError):
        cell_id_to_rc("X0000")


def test_terrain_dedup_units_and_rock_mask(blackout_ctx):
    ter_df = blackout_ctx["ter_df"]
    terrain = blackout_ctx["terrain"]
    assert len(ter_df) == 4096
    assert ter_df["cell_id"].nunique() == 4096
    assert blackout_ctx["ter_audit"].details["conflicting_duplicates"] == 0
    assert int((~terrain.burnable).sum()) == 206
    ft_rows = ter_df[ter_df["elevation_unit"].astype(str).str.lower() == "ft"]
    assert np.allclose(ft_rows["elevation_m"], ft_rows["elevation"] * 0.3048)


def test_packet_cleaning_units_and_dedup(blackout_ctx):
    tp = blackout_ctx["tp_df"]
    wp = blackout_ctx["wp_df"]
    assert not tp["packet_id"].duplicated().any()
    assert not wp["packet_id"].duplicated().any()
    pct_v = tp[(tp["thermal_unit"].astype(str).str.lower() == "pct") & tp["is_valid"]].head(20)
    assert np.allclose(pct_v["thermal_norm"], pct_v["thermal_value"] / 100.0)
    kmh_v = wp[(wp["speed_unit"].astype(str).str.lower() == "km/h") & wp["wind_valid"]].head(20)
    assert np.allclose(kmh_v["wind_speed_ms"], kmh_v["wind_speed"] / 3.6)


def test_causal_cutoff_and_delayed_packet_boundary(blackout_ctx):
    store = blackout_ctx["store"]
    pkts = store.get_available_packets(CAL_SCENARIO, 18)
    assert (pkts.thermal["scenario_id"] == CAL_SCENARIO).all()
    assert (pkts.weather["scenario_id"] == CAL_SCENARIO).all()
    assert (pkts.thermal["event_step"] <= 18).all()
    assert (pkts.thermal["available_step"] <= 18).all()
    assert (pkts.weather["event_step"] <= 18).all()
    assert (pkts.weather["available_step"] <= 18).all()
    # Explicitly verify delayed packets crossing boundary are excluded at 18 but included once arrived.
    delayed = blackout_ctx["tp_df"][
        (blackout_ctx["tp_df"]["scenario_id"] == CAL_SCENARIO)
        & (blackout_ctx["tp_df"]["event_step"] <= 18)
        & (blackout_ctx["tp_df"]["available_step"] > 18)
    ]
    assert len(delayed) > 0
    assert not pkts.thermal["packet_id"].isin(delayed["packet_id"]).any()
    # Invalid scenario raises ValueError.
    with pytest.raises(ValueError):
        store.get_available_packets("NO_SUCH_SCENARIO", 18)


def test_repeated_packet_ids_deduplicated(blackout_ctx):
    tp_raw = pd.read_csv(RAW_DIR / "thermal_packets.csv").head(50)
    dup = pd.concat([tp_raw, tp_raw], ignore_index=True)
    cleaned, audit = clean_thermal_packets(dup)
    assert len(cleaned) == 50
    assert audit.duplicates_removed == 50


@pytest.mark.parametrize("scen,ck", [(s, c) for s in ALL_SCENARIOS for c in CHECKPOINTS])
def test_future_packet_mutation_invariance_and_prob_invariants(blackout_ctx, scen, ck):
    store = blackout_ctx["store"]
    cfg = blackout_ctx["cfg"]
    terrain = blackout_ctx["terrain"]
    tmodel = blackout_ctx["tmodel"]
    smodel = blackout_ctx["smodel"]

    def run(st: CausalPacketStore):
        pkts = st.get_available_packets(scen, ck)
        assim = assimilate_state(
            pkts, terrain, tmodel, smodel,
            burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"],
            obs_weight=cfg["obs_weight"], max_step_llr=cfg["max_step_llr"],
            use_observations=cfg["use_observations"], use_reliability=cfg["use_reliability"],
            use_delayed=cfg["use_delayed"], use_robust_weather=cfg["use_robust_weather"],
        )
        return generate_paired_forecast(
            assim, terrain, tmodel, n_ensemble=32, use_uncertainty=True, rate_scale=cfg["rate_scale"], seed=SEED
        )

    base = run(store)
    corrupt = run(store.with_perturbed_unavailable(scen, ck, drop_all=False))
    dropped = run(store.with_perturbed_unavailable(scen, ck, drop_all=True))

    for col in ("burning_now", "affected_now", "new_affected_3", "new_affected_6"):
        b = getattr(base, col)
        assert np.array_equal(b, getattr(corrupt, col))
        assert np.array_equal(b, getattr(dropped, col))
        assert np.isfinite(b).all()
        assert (b >= 0.0).all() and (b <= 1.0).all()
        assert (b[~terrain.burnable] == 0.0).all()
    assert (base.burning_now <= base.affected_now + 1e-12).all()
    assert (base.new_affected_3 <= base.new_affected_6 + 1e-12).all()
    assert (base.new_affected_6 + base.affected_now <= 1.0 + 1e-12).all()


def test_adversarial_no_observations_and_missing_weather(blackout_ctx):
    terrain = blackout_ctx["terrain"]
    tmodel = blackout_ctx["tmodel"]
    smodel = blackout_ctx["smodel"]
    empty_t = blackout_ctx["tp_df"].iloc[0:0].copy()
    empty_w = blackout_ctx["wp_df"].iloc[0:0].copy()
    pkts = AvailablePackets(CAL_SCENARIO, 18, empty_t, empty_w)
    assim = assimilate_state(pkts, terrain, tmodel, smodel, burn_duration=5, rate_scale=0.55)
    fc = generate_paired_forecast(assim, terrain, tmodel, n_ensemble=32, rate_scale=0.55, seed=SEED)
    assert np.isfinite(fc.affected_now).all()
    assert (fc.affected_now[~terrain.burnable] == 0.0).all()
    assert assim.weather.history[18].is_missing_fallback is True


def test_adversarial_contradictory_thermals_and_abrupt_wind_shift(blackout_ctx):
    terrain = blackout_ctx["terrain"]
    tmodel = blackout_ctx["tmodel"]
    smodel = blackout_ctx["smodel"]
    # Contradictory readings at same cell/step from two sources.
    pkts = blackout_ctx["store"].get_available_packets(CAL_SCENARIO, 18)
    syn_t = pd.DataFrame([
        {"packet_id": "SYN1", "scenario_id": CAL_SCENARIO, "source_id": "GROUND_A", "event_step": 10, "available_step": 10,
         "cell_id": "C2015", "thermal_value": 0.99, "thermal_unit": "frac", "quality_hint": 0.95},
        {"packet_id": "SYN2", "scenario_id": CAL_SCENARIO, "source_id": "DRONE_B", "event_step": 10, "available_step": 10,
         "cell_id": "C2015", "thermal_value": 0.01, "thermal_unit": "frac", "quality_hint": 0.95},
    ])
    syn_tc, _ = clean_thermal_packets(syn_t)
    assert syn_tc["conflict_flag"].all()
    assim = assimilate_state(AvailablePackets(CAL_SCENARIO, 18, syn_tc, pkts.weather), terrain, tmodel, smodel)
    assert np.allclose(assim.state_probs.sum(axis=0), 1.0, atol=1e-9)

    # Abrupt 180-deg wind shift must be detected causally.
    rows = []
    for s in range(0, 25):
        wdir = 90.0 if s < 12 else 270.0
        for st in range(3):
            rows.append({
                "packet_id": f"W{s}_{st}", "scenario_id": CAL_SCENARIO, "station_id": f"S{st}",
                "event_step": s, "available_step": s, "x_m": 1000.0 * st, "y_m": 1000.0 * st,
                "wind_speed": 8.0, "speed_unit": "m/s", "wind_from_deg": wdir,
                "temp_c": 28.0, "humidity_pct": 30.0,
            })
    wp_s, _ = clean_weather_packets(pd.DataFrame(rows))
    tl = reconstruct_weather(wp_s, 24, robust=True)
    assert len(tl.detected_shifts) >= 1


def test_official_6_resources_constraints_continuity_and_zero_available(blackout_ctx):
    terrain = blackout_ctx["terrain"]
    tmodel = blackout_ctx["tmodel"]
    smodel = blackout_ctx["smodel"]
    cfg = blackout_ctx["cfg"]
    units = load_official_resources(blackout_ctx["res_df"])
    assert len(units) == 6
    assert [u.unit_id for u in units] == ["U1", "U2", "U3", "U4", "U5", "U6"]
    assert [u.capacity_cells for u in units] == [8, 10, 12, 6, 14, 9]

    pkts1 = blackout_ctx["store"].get_available_packets(CAL_SCENARIO, 18)
    a1 = assimilate_state(pkts1, terrain, tmodel, smodel, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"])
    fc1 = generate_paired_forecast(a1, terrain, tmodel, n_ensemble=32, rate_scale=cfg["rate_scale"], seed=SEED)
    w1 = a1.weather.history[18]
    p1 = plan_blackout_containment(fc1, a1.state_probs, terrain, tmodel, w1.u_grid, w1.v_grid, units, burn_duration=cfg["burn_duration"], rate_scale=cfg["rate_scale"])
    assert p1["constraint_violations"] == 0
    for u in p1["updated_units"]:
        assert u.remaining_capacity + u.treated_cells == u.capacity_cells
        assert u.cooldown_remaining_ticks >= 0

    # Adversarial: no available resources (all capacity == 0).
    empty_units = [u.clone() for u in units]
    for u in empty_units:
        u.remaining_capacity = 0
    p_empty = plan_blackout_containment(fc1, a1.state_probs, terrain, tmodel, w1.u_grid, w1.v_grid, empty_units)
    assert p_empty["assignments"] == {}
    assert p_empty["constraint_violations"] == 0


def test_submission_file_exact_40960_and_api(blackout_ctx):
    sub_path = OUTPUTS_DIR / "blackout_submission.csv"
    assert sub_path.is_file()
    sub = pd.read_csv(sub_path)
    assert len(sub) == 40960
    assert list(sub.columns) == ["scenario_id", "cutoff_step", "cell_id", "burning_now", "affected_now", "new_affected_3", "new_affected_6"]
    assert not sub.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()
    assert sorted(sub["scenario_id"].unique().tolist()) == sorted(BLIND_SCENARIOS)
    assert not sub.isna().any().any()

    mini = FastAPI()
    mini.include_router(blackout_router)
    client = TestClient(mini)
    assert client.get("/api/v1/blackout/scenarios").status_code == 200
    assert client.get("/api/v1/blackout/state/CAL01/18").status_code == 200
    assert client.get("/api/v1/blackout/forecast/BLIND02/54").status_code == 200
    assert client.get("/api/v1/blackout/diagnostics/BLIND01/30").status_code == 200
    r = client.post("/api/v1/blackout/contain/plan", json={"scenario_id": "BLIND01", "cutoff_step": 30, "policy": "rolling_milp_fixed6"})
    assert r.status_code == 200 and r.json()["constraint_violations"] == 0
    assert client.post("/api/v1/blackout/contain/plan", json={"scenario_id": "BLIND01", "cutoff_step": 30, "policy": "bad_policy"}).status_code == 422
    assert client.get("/api/v1/blackout/state/BAD/30").status_code == 404
