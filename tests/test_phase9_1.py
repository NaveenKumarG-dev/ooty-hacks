"""Targeted Phase 9.1 test suite: hazard math, scaling, mass conservation, regime weights, causality, and frozen output integrity."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fireline.contain.generalized import GeneralizedSimulation
from fireline.contain.scenarios import SYNTH, build as build_synth_case
from fireline.contain.simulation import Settings
from fireline.observability.corruption import CorruptionConfig, corrupt_trajectory
from fireline.observability.packet_store import GenericCausalPacketStore, normalize_thermal_packets, normalize_weather_packets
from fireline.observability.reconstruction import GenericSensorModel, build_generic_terrain
from fireline.observability.regime_adaptive import (
    DEFAULT_PHYSICAL_REGIMES,
    PhysicalRegime,
    forecast_multi_regime,
    hazard_to_prob,
    run_multi_regime_filter,
)


def test_hazard_conversion_and_temporal_spatial_scaling():
    # Exact semigroup property: two steps of dt compose to one step of 2*dt!
    h = 0.04
    p1 = hazard_to_prob(h, 10.0)
    p2 = hazard_to_prob(h, 20.0)
    assert np.isclose(1.0 - (1.0 - p1) ** 2, p2, atol=1e-12)
    assert hazard_to_prob(0.0, 10.0) == 0.0
    assert hazard_to_prob(h, 0.0) == 0.0
    with pytest.raises(ValueError):
        hazard_to_prob(h, -1.0)

    # Spatial scaling: doubling cell width halves hazard per unit time.
    ter_100 = build_generic_terrain(np.zeros((8, 8)), np.full((8, 8), 0.7), np.full((8, 8), 0.15), np.ones((8, 8), dtype=bool), res_m=100.0)
    ter_200 = build_generic_terrain(np.zeros((8, 8)), np.full((8, 8), 0.7), np.full((8, 8), 0.15), np.ones((8, 8), dtype=bool), res_m=200.0)
    reg = PhysicalRegime("test", 5.0, moisture_coeff=2.0, wind_coeff=0.05)
    u, v = np.full((8, 8), 4.0), np.zeros((8, 8))
    p_100 = reg.edge_probs(ter_100, u, v, dt_min=10.0)
    p_200 = reg.edge_probs(ter_200, u, v, dt_min=10.0)
    # 1 - (1 - p_200)^2 == p_100 for identical valid edges!
    assert np.allclose(1.0 - (1.0 - p_200[:, 4, 4]) ** 2, p_100[:, 4, 4], atol=1e-12)


def test_regime_weight_normalization_mass_conservation_nonburnable_and_mutation():
    H, W = 16, 16
    burn = np.ones((H, W), dtype=bool)
    burn[0:3, 0:3] = False
    ter = build_generic_terrain(np.zeros((H, W)), np.where(burn, 0.7, 0.0), np.full((H, W), 0.14), burn)
    states = np.zeros((15, H, W), dtype=np.uint8)
    states[:, ~burn] = 3
    states[:, 7:9, 7:9] = 1
    states[8:, 7:9, 7:9] = 2
    ws, wd = np.full(15, 6.0), np.full(15, 90.0)
    tp, wp, _ = corrupt_trajectory("P91_TEST", states, ws, wd, config=CorruptionConfig(seed=11))
    st = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
    sm = GenericSensorModel(known_reliability={}, r_unknown=0.60)
    init_m = states[0] == 1

    rf0 = run_multi_regime_filter(st.get_available("P91_TEST", 10), ter, init_m, sm)
    rf_c = run_multi_regime_filter(st.with_perturbed_unavailable("P91_TEST", 10, drop_all=False).get_available("P91_TEST", 10), ter, init_m, sm)
    rf_d = run_multi_regime_filter(st.with_perturbed_unavailable("P91_TEST", 10, drop_all=True).get_available("P91_TEST", 10), ter, init_m, sm)

    # Exact regime weight normalization & probability mass conservation!
    assert np.isclose(sum(rf0.regime_weights.values()), 1.0, atol=1e-12)
    assert all(w >= 0.0 for w in rf0.regime_weights.values())
    assert np.allclose(rf0.state_probs_mix.sum(axis=0), 1.0, atol=1e-9)
    assert (rf0.p_affected[~burn] == 0.0).all()
    assert (rf0.p_burning[~burn] == 0.0).all()

    # Exact future-packet mutation invariance!
    assert np.array_equal(rf0.p_affected, rf_c.p_affected)
    assert np.array_equal(rf0.p_affected, rf_d.p_affected)
    assert rf0.regime_weights == rf_c.regime_weights == rf_d.regime_weights

    # Paired forecast invariants!
    fc = forecast_multi_regime(rf0, ter, h1_steps=2, h2_steps=4, n_ensemble=32, seed=2026)
    assert (fc.burning_now <= fc.affected_now + 1e-12).all()
    assert (fc.new_affected_h1 <= fc.new_affected_h2 + 1e-12).all()
    assert (fc.new_affected_h2 + fc.affected_now <= 1.0 + 1e-12).all()
    assert (fc.new_affected_h2[~burn] == 0.0).all()


def test_contain_compact_front_closure_and_frozen_outputs():
    # Verify patched core_top + sector diversity runs cleanly on compact point ignition!
    cfg = Settings(horizon=36, interval=6, preview=18, margin=1, top=18, budget=220, timeout=0.3, confirm=3)
    case = build_synth_case("slow", None, cfg)
    sim = GeneralizedSimulation(case.start("aniso", "none").env, case.terrain, case.fleet, case.depot, cfg=cfg, generalized_mode="generalized_fast", record=False)
    for _ in range(36):
        sim.step(case.weather[0])
        if sim.contained:
            break
    m = sim.metrics()
    assert m["violations"] == 0

    # Verify ALL THREE frozen blind submission files exist & prior ones are byte-for-byte unchanged!
    assert hashlib.sha256(Path("outputs/blackout/blackout_submission.csv").read_bytes()).hexdigest().upper() == "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"
    assert hashlib.sha256(Path("outputs/blackout_generalized/blackout_submission.csv").read_bytes()).hexdigest().upper().startswith("5BEA649E3597E508")
    p91_sub = Path("outputs/blackout_phase_9_1/blackout_submission.csv")
    assert p91_sub.is_file()
    df = pd.read_csv(p91_sub)
    assert len(df) == 40960
    assert not df.isna().any().any()
    assert not df.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()
    fcfg = json.loads(Path("artifacts/phase_9_1/frozen_regime_config.json").read_text(encoding="utf-8"))
    assert fcfg["blackout_bundle_used_for_training_or_tuning"] is False
    assert fcfg["locked_2024_accessed"] is False
    assert fcfg["d20_2014_accessed"] is False
