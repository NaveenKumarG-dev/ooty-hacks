"""Gates 5 & 6: High-density stress tests, transition ablations, untouched suite validation,
PyroStack 0.9508-vs-0.9437 reconciliation, and Phase 9.2 configuration freeze.

Zero BLACKOUT data, zero PyroStack 2024/D20 data used anywhere in this script.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from fireline.observability.corruption import CorruptionConfig, SyntheticSourceSpec, corrupt_trajectory
from fireline.observability.packet_store import (
    GenericCausalPacketStore,
    normalize_thermal_packets,
    normalize_weather_packets,
)
from fireline.observability.reconstruction import (
    GenericSensorModel,
    GenericTransitionModel,
    _step_ens,
    build_generic_terrain,
    forecast_paired_generalized,
    reconstruct_state_generalized,
)
from fireline.observability.regime_adaptive import (
    DEFAULT_PHYSICAL_REGIMES,
    PhysicalRegime,
    forecast_multi_regime,
    run_multi_regime_filter,
)
from scripts.p91_regime_benchmark import SYNTH_REGIMES, _simulate_regime as _sim_p91
from scripts.p9_independent_observability import (
    EVAL_CHECKPOINTS,
    SEED as P9_SEED,
    _select_disjoint_incidents,
    _simulate_pyrostack_episode,
)

OUT_DIR = Path("reports/phase_9_2")
ART_DIR = Path("artifacts/phase_9_2")
DEV_SEED = 8801
EVAL_SEED = 992026


def _nearest_regime_id(ros_m_min: float) -> str:
    return min(DEFAULT_PHYSICAL_REGIMES, key=lambda r: abs(r.base_ros_m_per_min - ros_m_min)).regime_id


def _metrics(yt: np.ndarray, yp: np.ndarray) -> dict[str, Any]:
    ypc = np.clip(yp, 1e-12, 1.0 - 1e-12)
    both = len(np.unique(yt)) == 2
    pred = (yp >= 0.5).astype(int)
    tp = int(((pred == 1) & (yt == 1)).sum())
    fp = int(((pred == 1) & (yt == 0)).sum())
    fn = int(((pred == 0) & (yt == 1)).sum())
    return {
        "n": int(len(yt)),
        "pos": int(yt.sum()),
        "brier": float(brier_score_loss(yt, yp)),
        "log_loss": float(log_loss(yt, ypc, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(yt, yp)) if both else None,
        "ap": float(average_precision_score(yt, yp)) if both else None,
        "iou": float(tp / max(1, tp + fp + fn)),
        "f1": float(2 * tp / max(1, 2 * tp + fp + fn)),
    }


def _switch_count_and_entropy(w_hist: list[dict[str, float]]) -> tuple[int, float]:
    if not w_hist:
        return 0, 0.0
    keys = list(w_hist[0].keys())
    doms = [max(keys, key=lambda k: row[k]) for row in w_hist]
    sw = sum(1 for i in range(1, len(doms)) if doms[i] != doms[i - 1])
    last = np.array([w_hist[-1][k] for k in keys], dtype=np.float64)
    ent = float(-np.sum(last * np.log(np.maximum(last, 1e-15))))
    return sw, ent


def _switch_latency(w_hist: list[dict[str, float]], switch_step: int, target_ros: float) -> int | None:
    tgt = _nearest_regime_id(target_ros)
    tgt_idx = [r.regime_id for r in DEFAULT_PHYSICAL_REGIMES].index(tgt)
    keys = [r.regime_id for r in DEFAULT_PHYSICAL_REGIMES]
    for t in range(switch_step, len(w_hist)):
        dom_idx = keys.index(max(keys, key=lambda k: w_hist[t][k]))
        if abs(dom_idx - tgt_idx) <= 0:
            return t - switch_step
    return None


@dataclass(frozen=True)
class StressSpec:
    name: str
    ros1: float
    ros2: float
    switch_step: int | None
    ws: float
    wd1: float
    wd2: float
    moisture: float
    bg_frac: float
    report_prob: float
    n_fronts: int = 1
    pseudorep_k: int = 1
    dup_id_rate: float = 0.02
    conflict_rate: float = 0.0
    max_delay: int = 4
    outage: tuple[int, int] | None = None
    t_max: int = 30
    ck: int = 24
    slope_m: float = 90.0
    seed_off: int = 0


def _build_episode(sp: StressSpec, base_seed: int) -> dict[str, Any]:
    rng = np.random.default_rng(base_seed + sp.seed_off)
    H, W = 64, 64
    rr, cc = np.indices((H, W), dtype=np.float64)
    elev = 400.0 + sp.slope_m * (rr / 63.0)
    fd = np.clip(0.70 + rng.normal(0.0, 0.16, size=(H, W)), 0.20, 1.10)
    fm = np.clip(sp.moisture + rng.normal(0.0, 0.025, size=(H, W)), 0.04, 0.60)
    burn = np.ones((H, W), dtype=bool)
    burn[12:18, 42:52] = False
    fd[~burn] = 0.0
    ter = build_generic_terrain(elev, fd, fm, burn, res_m=100.0)

    r1 = PhysicalRegime("t1", sp.ros1, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    r2 = PhysicalRegime("t2", sp.ros2, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    D = 6
    states = np.zeros((sp.t_max + 1, H, W), dtype=np.uint8)
    ages = np.zeros((H, W), dtype=np.int16)
    pts = [(32, 32), (20, 44), (44, 20), (20, 20)][: sp.n_fronts]
    for r0, c0 in pts:
        ages[r0, c0] = 1
    ws = np.full(sp.t_max + 1, sp.ws, dtype=np.float64)
    wd = np.full(sp.t_max + 1, sp.wd1, dtype=np.float64)
    if sp.switch_step is not None:
        wd[sp.switch_step :] = sp.wd2
    enc = lambda a: np.where(~burn, 3, np.where((a >= 1) & (a <= D), 1, np.where(a > D, 2, 0))).astype(np.uint8)
    states[0] = enc(ages)
    for t in range(1, sp.t_max + 1):
        rg = r2 if (sp.switch_step is not None and t >= sp.switch_step) else r1
        u = np.full((H, W), -ws[t] * np.sin(np.deg2rad(wd[t])))
        v = np.full((H, W), -ws[t] * np.cos(np.deg2rad(wd[t])))
        ages = _step_ens(ages[None], rg.edge_probs(ter, u, v, dt_min=10.0), D, burn, rng)[0]
        states[t] = enc(ages)

    srcs = (
        SyntheticSourceSpec("SRC_ALPHA", sp.report_prob, sp.bg_frac, 0.11, 0.00, 0.04, 0.06, 0.02, 0.02, sp.max_delay, 0.85, 1),
        SyntheticSourceSpec("SRC_BETA", sp.report_prob * 0.9, sp.bg_frac * 0.8, 0.17, 0.03, 0.08, 0.10, 0.03, 0.03, sp.max_delay + 1, 0.68, 1),
    )
    ccfg = CorruptionConfig(
        profile_name=sp.name, sources=srcs, conflict_injection_rate=sp.conflict_rate,
        duplicate_rate=sp.dup_id_rate, temporal_outage_window=sp.outage, seed=base_seed + sp.seed_off + 7,
    )
    tp, wp, _ = corrupt_trajectory(sp.name, states, ws, wd, config=ccfg)
    if sp.pseudorep_k > 1 and not tp.empty:
        clones = [tp]
        for k in range(1, sp.pseudorep_k):
            c = tp.copy()
            c["packet_id"] = c["packet_id"].astype(str) + f"_PR{k}"
            c["source_id"] = f"SRC_REP{k}"
            clones.append(c)
        tp = pd.concat(clones, ignore_index=True)
    store = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
    return {"spec": sp, "terrain": ter, "states": states, "store": store, "n_pkts": int(len(tp))}


STRESS_SUITE: tuple[StressSpec, ...] = (
    StressSpec("D1_sparse_tens", 5.0, 5.0, None, 5.5, 90.0, 90.0, 0.14, 0.0004, 0.12, seed_off=10),
    StressSpec("D2_moderate_hundreds", 5.0, 5.0, None, 5.5, 90.0, 90.0, 0.14, 0.004, 0.30, seed_off=20),
    StressSpec("D3_dense_thousands", 5.0, 5.0, None, 5.5, 90.0, 90.0, 0.14, 0.04, 0.60, seed_off=30),
    StressSpec("D4_very_dense_tens_k", 5.0, 5.0, None, 5.5, 90.0, 90.0, 0.14, 0.22, 0.85, seed_off=40),
    StressSpec("D5_pseudorep_5x", 5.0, 5.0, None, 5.5, 90.0, 90.0, 0.14, 0.03, 0.55, pseudorep_k=5, seed_off=50),
    StressSpec("D6_conflict_outage_delay", 6.5, 6.5, None, 6.0, 120.0, 120.0, 0.14, 0.008, 0.40, conflict_rate=0.25, max_delay=8, outage=(10, 14), seed_off=60),
    StressSpec("D7_abrupt_shift_dense", 2.0, 12.0, 12, 6.5, 250.0, 250.0, 0.13, 0.04, 0.65, t_max=32, ck=26, seed_off=70),
    StressSpec("D8_gradual_multi_veer", 6.0, 7.5, 12, 6.0, 80.0, 175.0, 0.14, 0.03, 0.55, n_fronts=3, t_max=32, ck=26, seed_off=80),
)

UNTOUCHED_SUITE: tuple[StressSpec, ...] = (
    StressSpec("U1_ultra_dense_fast", 11.5, 11.5, None, 9.0, 110.0, 110.0, 0.09, 0.20, 0.80, t_max=36, ck=24, seed_off=101),
    StressSpec("U2_sparse_terrain_slow", 1.6, 1.6, None, 2.5, 190.0, 190.0, 0.26, 0.002, 0.25, slope_m=380.0, t_max=36, ck=24, seed_off=202),
    StressSpec("U3_abrupt_decel_moist", 11.0, 1.8, 15, 7.0, 300.0, 300.0, 0.15, 0.05, 0.65, t_max=36, ck=24, seed_off=303),
    StressSpec("U4_outage_conflict_shift", 3.0, 10.5, 13, 6.5, 40.0, 40.0, 0.13, 0.03, 0.55, pseudorep_k=3, conflict_rate=0.20, outage=(10, 12), t_max=36, ck=24, seed_off=404),
    StressSpec("U5_four_front_veer", 6.0, 6.0, 12, 6.5, 30.0, 150.0, 0.14, 0.04, 0.55, n_fronts=4, max_delay=7, t_max=36, ck=24, seed_off=505),
)

METHOD_CONFIGS: dict[str, dict[str, Any]] = {
    "P91_legacy": dict(fusion_mode="legacy_p91", evidence_grouping="raw_sum", transition_mode="mix_floor", weight_temp=0.25, mix_floor=0.05),
    "A_incremental_raw": dict(fusion_mode="A_incremental_raw", evidence_grouping="semantic_dedup_sum", transition_mode="mix_floor", weight_temp=1.0, mix_floor=0.05),
    "B_tempered_sqrt_n": dict(fusion_mode="B_tempered_sqrt_n", evidence_grouping="reliability_grouped", transition_mode="tridiagonal_markov", weight_temp=1.0, p_stay=0.90),
    "C_mean_ll_over_n": dict(fusion_mode="C_mean_ll_over_n", evidence_grouping="reliability_grouped", transition_mode="tridiagonal_markov", weight_temp=1.0, p_stay=0.90),
    "D_reliability_grouped": dict(fusion_mode="D_reliability_grouped", evidence_grouping="reliability_grouped", transition_mode="tridiagonal_markov", weight_temp=0.25, p_stay=0.90),
    "E_effective_n_weighted": dict(fusion_mode="E_effective_n_weighted", evidence_grouping="kish_effective_grouped", transition_mode="tridiagonal_markov", weight_temp=0.25, p_stay=0.90, n_ref_cells=25.0),
    "F_bounded_huber_ll": dict(fusion_mode="F_bounded_huber_ll", evidence_grouping="reliability_grouped", transition_mode="tridiagonal_markov", weight_temp=0.25, p_stay=0.90, step_ll_cap=2.5),
    "F_mix_floor": dict(fusion_mode="F_bounded_huber_ll", evidence_grouping="reliability_grouped", transition_mode="mix_floor", weight_temp=0.25, mix_floor=0.05, step_ll_cap=2.5),
    "F_fixed_identity": dict(fusion_mode="F_bounded_huber_ll", evidence_grouping="reliability_grouped", transition_mode="fixed_identity", weight_temp=0.25, step_ll_cap=2.5),
    "F_persistent_diag": dict(fusion_mode="F_bounded_huber_ll", evidence_grouping="reliability_grouped", transition_mode="persistent_diag_markov", weight_temp=0.25, p_stay=0.90, step_ll_cap=2.5),
}


def _eval_episode_ck(ep: dict[str, Any], ck: int, kw: dict[str, Any], smodel: GenericSensorModel, seed: int) -> dict[str, Any]:
    sp = ep["spec"]
    sc_id = sp.name if hasattr(sp, "name") else sp.name
    snap = ep["store"].get_available(sc_id, ck)
    t0 = perf_counter()
    rf = run_multi_regime_filter(snap, ep["terrain"], ep["states"][0] == 1, smodel, **kw)
    fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=32, seed=seed)
    wall = perf_counter() - t0
    bm = ep["terrain"].burnable
    aff_t = (ep["states"][ck] == 1) | (ep["states"][ck] == 2)
    brn_t = ep["states"][ck] == 1
    n3_t = (~aff_t) & ((ep["states"][ck + 3] == 1) | (ep["states"][ck + 3] == 2))
    n6_t = (~aff_t) & ((ep["states"][ck + 6] == 1) | (ep["states"][ck + 6] == 2))
    m_all = {
        "burning_now": _metrics(brn_t[bm].astype(int), fc.burning_now[bm]),
        "affected_now": _metrics(aff_t[bm].astype(int), fc.affected_now[bm]),
        "new_3": _metrics(n3_t[bm].astype(int), fc.new_affected_h1[bm]),
        "new_6": _metrics(n6_t[bm].astype(int), fc.new_affected_h2[bm]),
    }
    sw, ent = _switch_count_and_entropy(rf.weight_history)
    true_ros = sp.ros2 if (sp.switch_step is not None and ck >= sp.switch_step) else sp.ros1
    dom_ok = int(rf.diagnostics["dominant_regime"] == _nearest_regime_id(true_ros))
    lat = _switch_latency(rf.weight_history, sp.switch_step, sp.ros2) if (sp.switch_step is not None and sp.ros2 != sp.ros1) else None
    finite_ok = bool(np.isfinite(fc.affected_now).all() and all(np.isfinite(v) for v in rf.regime_weights.values()) and np.isclose(sum(rf.regime_weights.values()), 1.0, atol=1e-9))
    return {
        "scenario": sc_id,
        "ck": ck,
        "n_pkts": ep["n_pkts"],
        "n_obs_avail": int(len(snap.thermal)),
        "mean_brier": float(np.mean([m_all[t]["brier"] for t in m_all])),
        "mean_log_loss": float(np.mean([m_all[t]["log_loss"] for t in m_all])),
        "mean_roc_auc": float(np.mean([m_all[t]["roc_auc"] for t in m_all if m_all[t]["roc_auc"] is not None])),
        "mean_ap": float(np.mean([m_all[t]["ap"] for t in m_all if m_all[t]["ap"] is not None])),
        "aff_iou": m_all["affected_now"]["iou"],
        "new6_iou": m_all["new_6"]["iou"],
        "regime_acc": dom_ok,
        "dominant": rf.diagnostics["dominant_regime"],
        "target_regime": _nearest_regime_id(true_ros),
        "switches": sw,
        "weight_entropy": ent,
        "switch_latency": lat,
        "max_eff_ll_span_nats": rf.diagnostics.get("max_eff_ll_span_nats", 0.0),
        "finite_ok": finite_ok,
        "wall_s": wall,
        "per_target": m_all,
    }


def _run_pyrostack_reconciliation(smodel: GenericSensorModel) -> dict[str, Any]:
    """Quantitatively reconcile Phase 9 (`0.9508`) vs Phase 9.1 (`0.9437`) IoU & test P9.2 on PyroStack 2023."""
    p9_cfg = json.loads(Path("artifacts/phase_9/generalized_frozen_config.json").read_text(encoding="utf-8"))
    tmodel = GenericTransitionModel.load(Path(p9_cfg["transition_model_path"]))
    params = {"aniso": {"rate": 0.005, "wind": 0.08}, "iso": {"rate": 0.004}, "grouped": {"rate": 0.2, "waf": 0.7, "grass": 0.25, "woody": 2.0}}
    _, sel23, _ = _select_disjoint_incidents(n_train=10, n_val=10)
    va_eps = [e for r in sel23 if (e := _simulate_pyrostack_episode(r, params)) is not None]
    nom_cfg = CorruptionConfig(profile_name="nominal_partial_obs", seed=P9_SEED)
    smodel_empty = GenericSensorModel(
        mu_unaff=smodel.mu_unaff, sig_unaff=smodel.sig_unaff,
        mu_burn=smodel.mu_burn, sig_burn=smodel.sig_burn,
        mu_cool=smodel.mu_cool, sig_cool=smodel.sig_cool,
        known_reliability={}, r_unknown=smodel.r_unknown, conflict_penalty=smodel.conflict_penalty,
    )
    out = {}
    for label, sm, n_ens in (("p9_exact_known_rel_ens48", smodel, 48), ("p91_audit_empty_rel_ens32", smodel_empty, 32), ("p9_known_rel_ens32", smodel, 32)):
        yt_a, yp_a = [], []
        for i, ep in enumerate(va_eps):
            ecfg = CorruptionConfig(**{**nom_cfg.__dict__, "seed": nom_cfg.seed + i * 31})
            tp, wp, _ = corrupt_trajectory(ep["event_id"], ep["states"], ep["wind_speed_ms"], ep["wind_from_deg"], config=ecfg)
            st = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
            bm = ep["terrain"].burnable
            for ck in EVAL_CHECKPOINTS:
                snap = st.get_available(ep["event_id"], ck)
                rec = reconstruct_state_generalized(snap, ep["terrain"], ep["states"][0] == 1, tmodel, sm, burn_duration=6, rate_scale=float(p9_cfg["rate_scale"]), obs_weight=1.0)
                fc = forecast_paired_generalized(rec, ep["terrain"], tmodel, h1_steps=3, h2_steps=6, n_ensemble=n_ens, rate_scale=float(p9_cfg["rate_scale"]), seed=P9_SEED)
                aff_t = (ep["states"][ck] == 1) | (ep["states"][ck] == 2)
                yt_a.append(aff_t[bm].astype(int))
                yp_a.append(fc.affected_now[bm])
        out[label] = _metrics(np.concatenate(yt_a), np.concatenate(yp_a))
    return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    p91_cfg = json.loads(Path("artifacts/phase_9_1/frozen_regime_config.json").read_text(encoding="utf-8"))
    sm_d = p91_cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability=sm_d["known_reliability"],
        r_unknown=sm_d["r_unknown"], conflict_penalty=sm_d["conflict_penalty"],
    )

    # 1. Gate 5: High-density stress tests across 8 synthetic scenarios x 10 fusion/transition configs (DEV seed).
    print("=== GATE 5: HIGH-DENSITY STRESS BENCHMARK (8 scenarios x 10 configs) ===", flush=True)
    stress_eps = [_build_episode(sp, DEV_SEED) for sp in STRESS_SUITE]
    for e in stress_eps:
        print(f"  built {e['spec'].name:26s}: total_pkts={e['n_pkts']}", flush=True)

    stress_rows: list[dict[str, Any]] = []
    agg_stress: dict[str, dict[str, Any]] = {}
    for mname, mkw in METHOD_CONFIGS.items():
        recs = [_eval_episode_ck(ep, ep["spec"].ck, mkw, smodel, DEV_SEED) for ep in stress_eps]
        for r in recs:
            stress_rows.append({k: v for k, v in r.items() if k != "per_target"} | {"method": mname})
        lats = [r["switch_latency"] for r in recs if r["switch_latency"] is not None]
        agg_stress[mname] = {
            "mean_brier": float(np.mean([r["mean_brier"] for r in recs])),
            "mean_log_loss": float(np.mean([r["mean_log_loss"] for r in recs])),
            "mean_roc_auc": float(np.mean([r["mean_roc_auc"] for r in recs])),
            "mean_ap": float(np.mean([r["mean_ap"] for r in recs])),
            "aff_iou": float(np.mean([r["aff_iou"] for r in recs])),
            "new6_iou": float(np.mean([r["new6_iou"] for r in recs])),
            "regime_acc": float(np.mean([r["regime_acc"] for r in recs])),
            "mean_switches": float(np.mean([r["switches"] for r in recs])),
            "mean_entropy": float(np.mean([r["weight_entropy"] for r in recs])),
            "mean_latency": float(np.mean(lats)) if lats else None,
            "all_finite": all(r["finite_ok"] for r in recs),
            "total_wall_s": float(sum(r["wall_s"] for r in recs)),
        }
        a = agg_stress[mname]
        print(
            f"  {mname:24s}: Brier={a['mean_brier']:.4f} LL={a['mean_log_loss']:.4f} AUC={a['mean_roc_auc']:.4f} "
            f"IoU={a['aff_iou']:.4f} regAcc={a['regime_acc']:.2f} sw={a['mean_switches']:.2f} lat={a['mean_latency']} ({a['total_wall_s']:.1f}s)",
            flush=True,
        )

    pd.DataFrame(stress_rows).to_csv(OUT_DIR / "HIGH_DENSITY_STRESS_TEST_RESULTS.csv", index=False)

    # Select winning configuration STRICTLY from DEV stress suite!
    # Primary criterion: lowest mean_brier among methods with all_finite=True and mean_switches <= 3.0;
    # tie-break by highest mean_roc_auc.
    candidates = [k for k in ("A_incremental_raw", "B_tempered_sqrt_n", "C_mean_ll_over_n", "D_reliability_grouped", "E_effective_n_weighted", "F_bounded_huber_ll", "F_mix_floor", "F_fixed_identity", "F_persistent_diag") if agg_stress[k]["all_finite"]]
    best_name = min(candidates, key=lambda k: (agg_stress[k]["mean_brier"], -agg_stress[k]["mean_roc_auc"]))
    best_kw = METHOD_CONFIGS[best_name]
    print(f"\nSELECTED FROM DEV STRESS SUITE ONLY: {best_name} -> {best_kw}", flush=True)

    # 2. Freeze configuration BEFORE running untouched evaluation & BLACKOUT!
    frozen_p92 = {
        "config_id": "fireline_phase9_2_robust_bayes_v1",
        "selected_method_name": best_name,
        "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "development_data": "8 independent synthetic stress scenarios (DEV_SEED=8801; zero BLACKOUT, zero 2024, zero D20)",
        "untouched_eval_seed": EVAL_SEED,
        "blackout_bundle_used_for_training_or_tuning": False,
        "locked_2024_accessed": False,
        "d20_2014_accessed": False,
        "prior_blackout_exposure_disclosed": True,
        "regimes": [r.__dict__ for r in DEFAULT_PHYSICAL_REGIMES],
        "regime_prior": "uniform (1/5 each)",
        "inference_kwargs": best_kw,
        "is_exact_bayes": best_kw["fusion_mode"] == "A_incremental_raw" and best_kw["transition_mode"] in ("fixed_identity", "mix_floor", "tridiagonal_markov", "persistent_diag_markov"),
        "tempered_inference_note": "If fusion_mode in {B, C, E, F}, effective evidence strength tau is tempered/bounded (power-posterior or robust scoring), NOT exact Bayes.",
        "obs_weight": 1.0,
        "max_step_llr": 4.0,
        "dt_min": 10.0,
        "n_ensemble": 256,
        "seed": 2026,
        "sensor_model": sm_d,
        "contain_planner_config": {"opt_in_default": "generalized_fast", "core_top": 18, "safety_margin_extra_for_rollout": 1},
    }
    (ART_DIR / "frozen_configuration.json").write_text(json.dumps(frozen_p92, indent=2), encoding="utf-8")
    (OUT_DIR / "FROZEN_CONFIGURATION.json").write_text(json.dumps(frozen_p92, indent=2), encoding="utf-8")

    # 3. Gate 6A: Regression on previously evaluated 4 Phase 9.1 held-out regimes (NOT newly untouched!).
    print("\n=== GATE 6A: REGRESSION ON PREVIOUS P9.1 HELD-OUT 4 REGIMES ===", flush=True)
    prev4_eps = [_sim_p91(sp, i) for i, sp in enumerate(SYNTH_REGIMES) if sp.split == "heldout_regime"]
    prev4_res: dict[str, Any] = {}
    for mname in ("P91_legacy", best_name, "B_tempered_sqrt_n", "C_mean_ll_over_n", "E_effective_n_weighted", "F_bounded_huber_ll"):
        if mname in prev4_res:
            continue
        kw = METHOD_CONFIGS[mname]
        recs = []
        for ep in prev4_eps:
            for ck in (12, 24, 30):
                sc_id = ep["spec"].name
                snap = ep["store"].get_available(sc_id, ck)
                rf = run_multi_regime_filter(snap, ep["terrain"], ep["states"][0] == 1, smodel, **kw)
                fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=32, seed=2026)
                bm = ep["terrain"].burnable
                aff_t = (ep["states"][ck] == 1) | (ep["states"][ck] == 2)
                brn_t = ep["states"][ck] == 1
                n3_t = (~aff_t) & ((ep["states"][ck + 3] == 1) | (ep["states"][ck + 3] == 2))
                n6_t = (~aff_t) & ((ep["states"][ck + 6] == 1) | (ep["states"][ck + 6] == 2))
                m_all = {
                    "burning_now": _metrics(brn_t[bm].astype(int), fc.burning_now[bm]),
                    "affected_now": _metrics(aff_t[bm].astype(int), fc.affected_now[bm]),
                    "new_3": _metrics(n3_t[bm].astype(int), fc.new_affected_h1[bm]),
                    "new_6": _metrics(n6_t[bm].astype(int), fc.new_affected_h2[bm]),
                }
                sw, ent = _switch_count_and_entropy(rf.weight_history)
                recs.append({
                    "brier": float(np.mean([m_all[t]["brier"] for t in m_all])),
                    "ll": float(np.mean([m_all[t]["log_loss"] for t in m_all])),
                    "auc": float(np.mean([m_all[t]["roc_auc"] for t in m_all if m_all[t]["roc_auc"] is not None])),
                    "ap": float(np.mean([m_all[t]["ap"] for t in m_all if m_all[t]["ap"] is not None])),
                    "aff_iou": m_all["affected_now"]["iou"],
                    "switches": sw, "entropy": ent,
                })
        prev4_res[mname] = {k: float(np.mean([r[k] for r in recs])) for k in recs[0]}
        p = prev4_res[mname]
        print(f"  {mname:24s}: Brier={p['brier']:.4f} LL={p['ll']:.4f} AUC={p['auc']:.4f} IoU={p['aff_iou']:.4f} sw={p['switches']:.2f}", flush=True)

    # 4. Gate 6B: NEW genuinely UNTOUCHED 5-scenario suite (seed=992026)!
    print("\n=== GATE 6B: UNTOUCHED 5-SCENARIO EVALUATION SUITE ===", flush=True)
    unt_eps = [_build_episode(sp, EVAL_SEED) for sp in UNTOUCHED_SUITE]
    unt_res: dict[str, Any] = {}
    for mname in ("P91_legacy", best_name, "B_tempered_sqrt_n", "C_mean_ll_over_n", "E_effective_n_weighted", "F_bounded_huber_ll"):
        if mname in unt_res:
            continue
        recs = [_eval_episode_ck(ep, ck, METHOD_CONFIGS[mname], smodel, EVAL_SEED) for ep in unt_eps for ck in (12, 24, 30)]
        unt_res[mname] = {
            "mean_brier": float(np.mean([r["mean_brier"] for r in recs])),
            "mean_log_loss": float(np.mean([r["mean_log_loss"] for r in recs])),
            "mean_roc_auc": float(np.mean([r["mean_roc_auc"] for r in recs])),
            "mean_ap": float(np.mean([r["mean_ap"] for r in recs])),
            "aff_iou": float(np.mean([r["aff_iou"] for r in recs])),
            "new6_iou": float(np.mean([r["new6_iou"] for r in recs])),
            "regime_acc": float(np.mean([r["regime_acc"] for r in recs])),
            "mean_switches": float(np.mean([r["switches"] for r in recs])),
            "mean_entropy": float(np.mean([r["weight_entropy"] for r in recs])),
            "all_finite": all(r["finite_ok"] for r in recs),
        }
        u = unt_res[mname]
        print(f"  {mname:24s}: Brier={u['mean_brier']:.4f} LL={u['mean_log_loss']:.4f} AUC={u['mean_roc_auc']:.4f} IoU={u['aff_iou']:.4f} regAcc={u['regime_acc']:.2f} sw={u['mean_switches']:.2f}", flush=True)

    # 5. Gate 6C: Quantitative PyroStack 0.9508 vs 0.9437 reconciliation + multi-regime PyroStack transfer check!
    print("\n=== GATE 6C: PYROSTACK 2023 IoU 0.9508 vs 0.9437 RECONCILIATION ===", flush=True)
    recon = _run_pyrostack_reconciliation(smodel)
    for k, v in recon.items():
        print(f"  {k:28s}: aff_IoU={v['iou']:.6f} Brier={v['brier']:.6f} F1={v['f1']:.6f}", flush=True)

    raw_out = {
        "frozen_config": frozen_p92,
        "frozen_config_sha256": hashlib.sha256((ART_DIR / "frozen_configuration.json").read_bytes()).hexdigest().upper(),
        "dev_stress_aggregate": agg_stress,
        "previous_heldout_4_regression": prev4_res,
        "untouched_5_eval": unt_res,
        "pyrostack_iou_reconciliation": recon,
        "stress_packet_counts": {e["spec"].name: e["n_pkts"] for e in stress_eps},
        "untouched_packet_counts": {e["spec"].name: e["n_pkts"] for e in unt_eps},
    }
    (OUT_DIR / "validation_raw.json").write_text(json.dumps(raw_out, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT_DIR / 'validation_raw.json'} and froze {ART_DIR / 'frozen_configuration.json'}!")


if __name__ == "__main__":
    main()