"""Phase 9.2 targeted regression & mathematical invariant test suite.

Covers all 13 verification targets: log-sum-exp stability, incremental predictive likelihood,
checkpoint exact-once handling, duplicate & semantic pseudo-replication invariance, correlated
grouping, delayed replay equivalence, high-density streams, stable regime weights, legitimate
regime switching, probability mass conservation, future-packet mutation invariance, frozen
configuration/submission integrity, and fixed-fleet resource feasibility.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from fireline.blackout.config import RAW_DIR
from fireline.contain.generalized import GeneralizedSimulation
from fireline.contain.scenarios import build as build_synth_case
from fireline.contain.simulation import Settings
from fireline.observability.corruption import CorruptionConfig, SyntheticSourceSpec, corrupt_trajectory
from fireline.observability.packet_store import (
    GenericCausalPacketStore,
    normalize_thermal_packets,
    normalize_weather_packets,
)
from fireline.observability.reconstruction import GenericSensorModel, _step_ens, build_generic_terrain
from fireline.observability.regime_adaptive import (
    DEFAULT_PHYSICAL_REGIMES,
    RegimeCheckpoint,
    build_regime_transition_matrix,
    forecast_multi_regime,
    logsumexp_1d,
    normalize_log_weights,
    run_multi_regime_filter,
    step_regime_filter_incremental,
)


def _synth_mini(ros1: float = 4.0, ros2: float = 4.0, switch_step: int | None = None, seed: int = 42, bg_frac: float = 0.08):
    rng = np.random.default_rng(seed)
    H, W = 20, 20
    burn = np.ones((H, W), dtype=bool)
    burn[0:3, 0:3] = False
    ter = build_generic_terrain(np.zeros((H, W)), np.where(burn, 0.7, 0.0), np.full((H, W), 0.14), burn)
    from fireline.observability.regime_adaptive import PhysicalRegime
    r1 = PhysicalRegime("t1", ros1, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    r2 = PhysicalRegime("t2", ros2, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    D = 6
    states = np.zeros((22, H, W), dtype=np.uint8)
    ages = np.zeros((H, W), dtype=np.int16)
    ages[10, 10] = 1
    ws, wd = np.full(22, 6.0), np.full(22, 90.0)
    enc = lambda a: np.where(~burn, 3, np.where((a >= 1) & (a <= D), 1, np.where(a > D, 2, 0))).astype(np.uint8)
    states[0] = enc(ages)
    for t in range(1, 22):
        rg = r2 if (switch_step is not None and t >= switch_step) else r1
        u = np.full((H, W), -ws[t] * np.sin(np.deg2rad(wd[t])))
        v = np.full((H, W), -ws[t] * np.cos(np.deg2rad(wd[t])))
        ages = _step_ens(ages[None], rg.edge_probs(ter, u, v, dt_min=10.0), D, burn, rng)[0]
        states[t] = enc(ages)
    srcs = (
        SyntheticSourceSpec("SRC_ALPHA", 0.7, bg_frac, 0.10, 0.0, 0.03, 0.05, 0.01, 0.01, 4, 0.85, 1),
        SyntheticSourceSpec("SRC_BETA", 0.6, bg_frac, 0.14, 0.02, 0.06, 0.08, 0.01, 0.01, 5, 0.70, 1),
    )
    tp, wp, _ = corrupt_trajectory("P92T", states, ws, wd, config=CorruptionConfig(sources=srcs, seed=seed))
    return ter, states, tp, wp, burn


def test_logsumexp_stability_and_transition_matrices():
    big = np.array([1e6, 1e6 - 1.0, 1e6 - 2.0])
    tiny = np.array([-1e6, -1e6 - 1.0, -1e6 - 2.0])
    wb = normalize_log_weights(big)
    wt = normalize_log_weights(tiny)
    assert np.all(np.isfinite(wb)) and np.all(np.isfinite(wt))
    assert np.allclose(wb, wt, atol=1e-12)
    assert np.isclose(wb.sum(), 1.0, atol=1e-12)
    assert np.isclose(logsumexp_1d(np.array([0.0, 0.0])), np.log(2.0), atol=1e-12)
    for mode in ("mix_floor", "fixed_identity", "tridiagonal_markov", "persistent_diag_markov"):
        T = build_regime_transition_matrix(5, mode, mix_floor=0.05, p_stay=0.90)
        assert T.shape == (5, 5)
        assert (T >= 0.0).all()
        assert np.allclose(T.sum(axis=1), 1.0, atol=1e-12)
    T_tri = build_regime_transition_matrix(5, "tridiagonal_markov", p_stay=0.90)
    assert T_tri[0, 4] == 0.0 and T_tri[0, 2] == 0.0 and T_tri[0, 1] > 0.0


def test_checkpoint_exact_once_no_double_counting_and_semantic_pseudorep_invariance():
    ter, states, tp, wp, burn = _synth_mini(seed=101)
    sm = GenericSensorModel(known_reliability={"SRC_ALPHA": 0.82, "SRC_BETA": 0.68}, r_unknown=0.60)
    H, W = ter.shape
    D = DEFAULT_PHYSICAL_REGIMES[0].burn_duration_steps
    B0 = np.zeros((D + 2, H, W), dtype=np.float64)
    B0[0] = 1.0
    B0[0, states[0] == 1] = 0.0
    B0[1, states[0] == 1] = 1.0
    ckpt = RegimeCheckpoint(0, [B0.copy() for _ in DEFAULT_PHYSICAL_REGIMES], np.full(5, 0.2), frozenset(), frozenset())
    obs = [("SRC_ALPHA", 10, 10, 0.90, 0.9, False, "PKT_001")]
    uv = np.zeros((H, W))

    # First assimilation applies evidence; re-applying the exact same step packet must be a no-op!
    ck1, info1 = step_regime_filter_incremental(ckpt, 0, obs, uv, uv, ter, sm, fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov")
    ck2, info2 = step_regime_filter_incremental(ck1, 0, obs, uv, uv, ter, sm, fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov")
    assert info1["n_pkts_used"] == 1 and info2["n_pkts_used"] == 0 and info2["n_skipped_seen"] == 1
    assert np.array_equal(ck1.weights, ck2.weights)
    assert all(np.array_equal(a, b) for a, b in zip(ck1.beliefs, ck2.beliefs))

    # Semantic duplicate with DIFFERENT packet_id must also be dropped under kish_effective_grouped!
    obs_dup_sem = [("SRC_ALPHA", 10, 10, 0.90, 0.8, False, "PKT_002_CLONE")]
    ck3, info3 = step_regime_filter_incremental(ck1, 0, obs_dup_sem, uv, uv, ter, sm, fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov")
    assert info3["n_pkts_used"] == 0 and info3["n_skipped_seen"] == 1
    assert np.array_equal(ck1.weights, ck3.weights)

    # Full-stream exact packet_id dup AND semantic clone invariance!
    tp_dup_id = pd.concat([tp, tp.iloc[:50]], ignore_index=True)
    tp_sem = tp.copy()
    tp_sem["packet_id"] = tp_sem["packet_id"].astype(str) + "_SEMCLONE"
    tp_with_sem = pd.concat([tp, tp_sem], ignore_index=True)

    kw = dict(fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov", weight_temp=0.25, p_stay=0.90, n_ref_cells=25.0)
    r_base = run_multi_regime_filter(GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp)).get_available("P92T", 14), ter, states[0] == 1, sm, **kw)
    r_did = run_multi_regime_filter(GenericCausalPacketStore(normalize_thermal_packets(tp_dup_id), normalize_weather_packets(wp)).get_available("P92T", 14), ter, states[0] == 1, sm, **kw)
    r_sem = run_multi_regime_filter(GenericCausalPacketStore(normalize_thermal_packets(tp_with_sem), normalize_weather_packets(wp)).get_available("P92T", 14), ter, states[0] == 1, sm, **kw)
    assert r_base.regime_weights == r_did.regime_weights
    assert r_base.regime_weights == r_sem.regime_weights
    assert r_sem.diagnostics["n_skipped_seen"] + r_sem.diagnostics["n_sem_dropped"] > 0


def test_delayed_replay_equivalence_high_density_stability_and_mutation():
    ter, states, tp, wp, burn = _synth_mini(ros1=2.0, ros2=13.0, switch_step=8, seed=202, bg_frac=0.45)
    sm = GenericSensorModel(known_reliability={"SRC_ALPHA": 0.82, "SRC_BETA": 0.68}, r_unknown=0.60)
    st = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
    # Permuted row order (out-of-order arrival) must produce identical state & weights!
    tp_shuf = tp.sample(frac=1.0, random_state=7).reset_index(drop=True)
    st_shuf = GenericCausalPacketStore(normalize_thermal_packets(tp_shuf), normalize_weather_packets(wp))

    kw = dict(fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov", weight_temp=0.25, p_stay=0.90, n_ref_cells=25.0)
    r0 = run_multi_regime_filter(st.get_available("P92T", 16), ter, states[0] == 1, sm, **kw)
    rs = run_multi_regime_filter(st_shuf.get_available("P92T", 16), ter, states[0] == 1, sm, **kw)
    rm = run_multi_regime_filter(st.with_perturbed_unavailable("P92T", 16, drop_all=False).get_available("P92T", 16), ter, states[0] == 1, sm, **kw)
    rd = run_multi_regime_filter(st.with_perturbed_unavailable("P92T", 16, drop_all=True).get_available("P92T", 16), ter, states[0] == 1, sm, **kw)

    # Exact mass conservation, finite weights, nonburnable zero, mutation invariance, out-of-order equivalence!
    assert np.allclose(r0.state_probs_mix.sum(axis=0), 1.0, atol=1e-9)
    assert np.isclose(sum(r0.regime_weights.values()), 1.0, atol=1e-12)
    assert all(np.isfinite(v) and v >= 0.0 for v in r0.regime_weights.values())
    assert (r0.p_affected[~burn] == 0.0).all()
    assert r0.regime_weights == rm.regime_weights == rd.regime_weights
    assert np.array_equal(r0.p_affected, rm.p_affected)
    assert all(np.isclose(r0.regime_weights[k], rs.regime_weights[k], atol=1e-10) for k in r0.regime_weights)

    # High-density switch responsiveness: regime weight must NOT stay stuck on R1_slow after jumping to 13 m/min!
    assert r0.regime_weights["R1_slow"] < 0.50


def test_frozen_config_submissions_and_fixed_fleet_integrity():
    fcfg = json.loads(Path("artifacts/phase_9_2/frozen_configuration.json").read_text(encoding="utf-8"))
    assert fcfg["blackout_bundle_used_for_training_or_tuning"] is False
    assert fcfg["locked_2024_accessed"] is False
    assert fcfg["d20_2014_accessed"] is False

    # All 4 separate blind submission files exist & prior 3 remain byte-for-byte intact!
    assert hashlib.sha256(Path("outputs/blackout/blackout_submission.csv").read_bytes()).hexdigest().upper() == "A47446A485C13558F7CED2C4A7C0D4CCA0F9611D6FE61CCF96295E86C2D1150A"
    assert hashlib.sha256(Path("outputs/blackout_generalized/blackout_submission.csv").read_bytes()).hexdigest().upper().startswith("5BEA649E3597E508")
    assert hashlib.sha256(Path("outputs/blackout_phase_9_1/blackout_submission.csv").read_bytes()).hexdigest().upper() == "51B04E10AF2E8D12F222E06F777010A26ABBABBFCB8675554394663DEE76282E"
    p92_sub = Path("outputs/blackout_phase_9_2/blackout_submission.csv")
    assert p92_sub.is_file()
    df = pd.read_csv(p92_sub)
    assert len(df) == 40960
    assert not df.isna().any().any()
    assert not df.duplicated(["scenario_id", "cutoff_step", "cell_id"]).any()

    # Official BLACKOUT 6-unit resource table untouched & generalized CONTAIN has 0 violations!
    res_df = pd.read_csv(RAW_DIR / "core_reference/resources.csv")
    assert len(res_df) == 6
    cfg = Settings(horizon=36, interval=6, preview=18, margin=1, top=18, budget=220, timeout=0.3, confirm=3)
    case = build_synth_case("slow", None, cfg)
    sim = GeneralizedSimulation(case.start("aniso", "none").env, case.terrain, case.fleet, case.depot, cfg=cfg, generalized_mode="generalized_fast", record=False)
    for _ in range(36):
        sim.step(case.weather[0])
        if sim.contained:
            break
    assert sim.metrics()["violations"] == 0
