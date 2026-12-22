"""Comprehensive Phase 9 test suite covering observability, isolation, generalized CONTAIN, and frozen BLACKOUT adapter."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fireline.contain.generalized import GeneralizedSimulation, remaining_cooldown
from fireline.contain.scenarios import build as build_synth_case
from fireline.contain.simulation import Settings
from fireline.observability.blackout_adapter import (
    build_blackout_packet_store,
    load_blackout_terrain_adapter,
    run_frozen_generalized_blackout,
)
from fireline.observability.corruption import CorruptionConfig, corrupt_trajectory
from fireline.observability.packet_store import (
    GenericCausalPacketStore,
    normalize_thermal_packets,
    normalize_weather_packets,
)
from fireline.observability.reconstruction import (
    GenericSensorModel,
    GenericTransitionModel,
    build_generic_terrain,
    forecast_paired_generalized,
    reconstruct_state_generalized,
)

FROZEN_P9 = Path("artifacts/phase_9/generalized_frozen_config.json")


def test_remaining_cooldown_exact():
    assert remaining_cooldown(3, 4, 6) == 1
    assert remaining_cooldown(3, 4, 12) == 0
    assert remaining_cooldown(5, 5, 5) == 5
    with pytest.raises(ValueError):
        remaining_cooldown(-1, 2, 3)


def test_synthetic_corruption_reproducible_and_distinct_sources():
    states = np.zeros((10, 16, 16), dtype=np.uint8)
    states[:, 7:9, 7:9] = 1
    states[6:, 7:9, 7:9] = 2
    states[:, 0, :] = 3
    ws = np.full(10, 6.0)
    wd = np.full(10, 90.0)
    cfg = CorruptionConfig(spatial_blackout_box=(0, 3, 0, 3), abrupt_wind_shift_step=5, abrupt_wind_shift_deg=90.0, seed=42)
    tp1, wp1, s1 = corrupt_trajectory("SYN_TEST", states, ws, wd, config=cfg)
    tp2, wp2, _ = corrupt_trajectory("SYN_TEST", states, ws, wd, config=cfg)
    assert tp1.equals(tp2) and wp1.equals(wp2)
    assert s1["is_synthetic_stream"] is True
    assert set(tp1["source_id"].unique()).issubset({"SRC_ALPHA", "SRC_BETA", "SRC_GAMMA"})
    # Verify spatial blackout box removed rows [0..3, 0..3].
    if not tp1.empty:
        in_box = (tp1["row"] <= 3) & (tp1["col"] <= 3)
        assert not in_box.any()


def test_unknown_sensor_prior_and_bounded_replay_and_causality():
    states = np.zeros((10, 12, 12), dtype=np.uint8)
    states[:, 5, 5] = 1
    ws = np.full(10, 4.0)
    wd = np.full(10, 180.0)
    tp_raw, wp_raw, _ = corrupt_trajectory("ISO_TEST", states, ws, wd, config=CorruptionConfig(seed=7))
    tp_raw["source_id"] = "MYSTERY_UNSEEN_SENSOR"
    st = GenericCausalPacketStore(normalize_thermal_packets(tp_raw), normalize_weather_packets(wp_raw))
    snap = st.get_available("ISO_TEST", 5, replay_window=3)
    assert (snap.thermal["event_step"] >= 2).all()
    assert (snap.thermal["event_step"] <= 5).all()
    assert (snap.thermal["available_step"] <= 5).all()

    sm = GenericSensorModel(known_reliability={}, r_unknown=0.60)
    ll = sm.log_likelihood_single("MYSTERY_UNSEEN_SENSOR", 0.90, 0.85)
    assert ll[1] > ll[0]  # High thermal supports burning > unaffected even for unknown sensor!
    assert np.isfinite(ll).all()

    # Full reconstruction + mutation invariance + probability invariants.
    ter = build_generic_terrain(np.full((12, 12), 500.0), np.full((12, 12), 0.6), np.full((12, 12), 0.15), np.ones((12, 12), dtype=bool))
    tm = GenericTransitionModel(-1.5, np.array([2.5, -4.0, 0.0, 0.04, 0.12, -0.009]), 0.15)
    init_m = states[0] == 1
    rec0 = reconstruct_state_generalized(st.get_available("ISO_TEST", 5), ter, init_m, tm, sm, burn_duration=5)
    rec1 = reconstruct_state_generalized(st.with_perturbed_unavailable("ISO_TEST", 5, drop_all=False).get_available("ISO_TEST", 5), ter, init_m, tm, sm, burn_duration=5)
    assert np.array_equal(rec0.p_affected, rec1.p_affected)
    fc = forecast_paired_generalized(rec0, ter, tm, h1_steps=2, h2_steps=4, n_ensemble=32, seed=2026)
    assert (fc.burning_now <= fc.affected_now + 1e-12).all()
    assert (fc.new_affected_h1 <= fc.new_affected_h2 + 1e-12).all()
    assert (fc.new_affected_h2 + fc.affected_now <= 1.0 + 1e-12).all()


def test_generalized_contain_modes_conservation_and_fallback():
    cfg = Settings(horizon=24, interval=6, preview=12, margin=1, top=18, budget=120, timeout=0.3, confirm=3)
    case = build_synth_case("slow", None, cfg)
    base_env = case.start("aniso", "none").env
    for mode in ("nearest_feasible", "generalized_fast", "generalized_marginal", "generalized_strategic"):
        sim = GeneralizedSimulation(base_env, case.terrain, case.fleet, case.depot, cfg=cfg, generalized_mode=mode, pool_size=32, rollout_ticks=12, wall_time_cap_s=0.4, record=False)
        for _ in range(12):
            sim.step(case.weather[0])
        m = sim.metrics()
        assert m["violations"] == 0
        assert m["budget_used"] <= cfg.budget
        assert sim.left >= 0


def test_frozen_config_no_forbidden_exposure_and_blackout_output():
    obs_raw = json.loads(Path("reports/phase_9/observability_eval_raw.json").read_text(encoding="utf-8"))
    sa = obs_raw["split_audit"]
    assert sa["id_overlap"] == 0
    assert sa["spatial_bbox_overlaps"] == 0
    assert sa["locked_2024_overlap"] == 0
    assert sa["d20_2014_overlap"] == 0
    assert sa["blackout_overlap"] == 0

    cfg = json.loads(FROZEN_P9.read_text(encoding="utf-8"))
    assert cfg["blackout_bundle_used_for_training_or_tuning"] is False
    assert cfg["locked_2024_accessed"] is False
    assert cfg["d20_2014_accessed"] is False
    assert hashlib.sha256(Path(cfg["transition_model_path"]).read_bytes()).hexdigest().upper() == cfg["transition_model_sha256"]

    # Check BOTH original Phase 1 submission (intact!) and new Phase 9 generalized submission (40,960 rows!).
    p1_sub = Path("outputs/blackout/blackout_submission.csv")
    assert hashlib.sha256(p1_sub.read_bytes()).hexdigest().upper() == "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"
    p9_sub = Path("outputs/blackout_generalized/blackout_submission.csv")
    assert p9_sub.is_file()
    df = pd.read_csv(p9_sub)
    assert len(df) == 40960
    assert not df.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()
    assert not df.isna().any().any()
    arr = df[["burning_now", "affected_now", "new_affected_3", "new_affected_6"]].to_numpy()
    assert (arr >= 0.0).all() and (arr <= 1.0).all()
    assert (arr[:, 0] <= arr[:, 1] + 1e-12).all()
    assert (arr[:, 2] <= arr[:, 3] + 1e-12).all()
    assert (arr[:, 3] + arr[:, 1] <= 1.0 + 1e-12).all()
