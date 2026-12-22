"""Gates 3, 4 & 7: Independent 9-regime synthetic wildfire benchmark (5 dev + 4 regime-disjoint held-out).

Zero BLACKOUT data, zero PyroStack 2024/D20 data used anywhere.
Selects frozen `weight_temp` and `mix_floor` strictly on the 5 DEV regimes, then evaluates
on the 4 HELD-OUT unseen regimes (including abrupt regime shift & 180-deg wind shift!).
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

from fireline.observability.corruption import CorruptionConfig, corrupt_trajectory
from fireline.observability.packet_store import GenericCausalPacketStore, normalize_thermal_packets, normalize_weather_packets
from fireline.observability.reconstruction import (
    GenericSensorModel,
    GenericTerrain,
    GenericTransitionModel,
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

OUT_DIR = Path("reports/phase_9_1")
ART_DIR = Path("artifacts/phase_9_1")
SEED = 2026
T_MAX = 36
EVAL_CKS = (12, 24, 30)


@dataclass(frozen=True)
class RegimeScenarioSpec:
    name: str
    split: str  # "dev" or "heldout_regime"
    ros_m_min_p1: float
    ros_m_min_p2: float  # optional regime switch after switch_step
    switch_step: int | None
    wind_speed_ms: float
    wind_from_deg_p1: float
    wind_from_deg_p2: float
    moisture: float
    slope_max_m: float
    multi_ignition: bool = False
    fuel_var: float = 0.20


SYNTH_REGIMES: tuple[RegimeScenarioSpec, ...] = (
    # 5 Development regimes (used to select weight_temp & mix_floor)
    RegimeScenarioSpec("slow_backing", "dev", 1.2, 1.2, None, 2.5, 90.0, 90.0, 0.28, 80.0),
    RegimeScenarioSpec("moderate_brush", "dev", 4.5, 4.5, None, 5.0, 210.0, 210.0, 0.16, 120.0),
    RegimeScenarioSpec("rapid_wind_driven", "dev", 10.5, 10.5, None, 9.0, 45.0, 45.0, 0.10, 60.0),
    RegimeScenarioSpec("terrain_upslope", "dev", 4.0, 4.0, None, 3.0, 180.0, 180.0, 0.18, 420.0),
    RegimeScenarioSpec("moist_variable_fuel", "dev", 3.2, 3.2, None, 4.5, 300.0, 300.0, 0.30, 100.0, fuel_var=0.45),
    # 4 Held-out regime-disjoint validation regimes (NEVER used to tune!)
    RegimeScenarioSpec("held_very_rapid_grass", "heldout_regime", 14.0, 14.0, None, 10.0, 130.0, 130.0, 0.08, 40.0),
    RegimeScenarioSpec("held_abrupt_regime_shift", "heldout_regime", 2.0, 12.0, 16, 6.0, 260.0, 260.0, 0.14, 100.0),
    RegimeScenarioSpec("held_disconnected_fronts", "heldout_regime", 6.5, 6.5, None, 6.5, 15.0, 15.0, 0.14, 90.0, multi_ignition=True),
    RegimeScenarioSpec("held_wind_shift_180", "heldout_regime", 7.5, 7.5, 15, 8.0, 80.0, 260.0, 0.12, 100.0),
)


def _simulate_regime(spec: RegimeScenarioSpec, idx: int) -> dict[str, Any]:
    rng = np.random.default_rng(SEED + idx * 131)
    H, W = 64, 64
    rr, cc = np.indices((H, W), dtype=np.float64)
    elev = 400.0 + spec.slope_max_m * (rr / 63.0)
    fd = np.clip(0.70 + rng.normal(0.0, spec.fuel_var, size=(H, W)), 0.15, 1.15)
    fm = np.clip(spec.moisture + rng.normal(0.0, 0.03, size=(H, W)), 0.04, 0.65)
    burn = np.ones((H, W), dtype=bool)
    # Natural rock ridge obstacle patch (~5% non-burnable)
    burn[12:18, 40:52] = False
    burn[46:50, 8:20] = False
    fd[~burn] = 0.0
    ter = build_generic_terrain(elev, fd, fm, burn, res_m=100.0)

    # True generator uses continuous-time hazard physics (not equal to any single grid speed!).
    reg1 = PhysicalRegime("true_p1", spec.ros_m_min_p1, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    reg2 = PhysicalRegime("true_p2", spec.ros_m_min_p2, moisture_coeff=2.4, wind_coeff=0.095, burn_duration_steps=6)
    D = 6
    states = np.zeros((T_MAX + 1, H, W), dtype=np.uint8)
    ages = np.zeros((H, W), dtype=np.int16)
    ages[32, 32] = 1
    if spec.multi_ignition:
        ages[20, 44] = 1
        ages[44, 20] = 1
    ws_seq = np.full(T_MAX + 1, spec.wind_speed_ms, dtype=np.float64)
    wd_seq = np.full(T_MAX + 1, spec.wind_from_deg_p1, dtype=np.float64)
    if spec.switch_step is not None:
        wd_seq[spec.switch_step :] = spec.wind_from_deg_p2

    def _enc(ag: np.ndarray) -> np.ndarray:
        return np.where(~burn, 3, np.where((ag >= 1) & (ag <= D), 1, np.where(ag > D, 2, 0))).astype(np.uint8)

    states[0] = _enc(ages)
    from fireline.observability.reconstruction import _step_ens
    for t in range(1, T_MAX + 1):
        reg = reg2 if (spec.switch_step is not None and t >= spec.switch_step) else reg1
        u = np.full((H, W), -ws_seq[t] * np.sin(np.deg2rad(wd_seq[t])))
        v = np.full((H, W), -ws_seq[t] * np.cos(np.deg2rad(wd_seq[t])))
        ep = reg.edge_probs(ter, u, v, dt_min=10.0)
        ages = _step_ens(ages[None, :, :], ep, D, burn, rng)[0]
        states[t] = _enc(ages)

    # Generate independent corrupted partial-observability packet stream.
    corr = CorruptionConfig(profile_name=f"reg_{spec.name}", seed=SEED + idx * 17)
    tp, wp, _ = corrupt_trajectory(spec.name, states, ws_seq, wd_seq, config=corr)
    store = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
    return {"spec": spec, "terrain": ter, "states": states, "store": store}


def _metrics(yt: np.ndarray, yp: np.ndarray) -> dict[str, Any]:
    ypc = np.clip(yp, 1e-12, 1 - 1e-12)
    both = len(np.unique(yt)) == 2
    pred = (yp >= 0.5).astype(int)
    tp = int(((pred == 1) & (yt == 1)).sum())
    fp = int(((pred == 1) & (yt == 0)).sum())
    fn = int(((pred == 0) & (yt == 1)).sum())
    return {
        "n": int(len(yt)), "pos": int(yt.sum()),
        "brier": float(brier_score_loss(yt, yp)),
        "log_loss": float(log_loss(yt, ypc, labels=[0, 1])),
        "roc_auc": float(roc_auc_score(yt, yp)) if both else None,
        "ap": float(average_precision_score(yt, yp)) if both else None,
        "iou": float(tp / max(1, tp + fp + fn)),
        "f1": float(2 * tp / max(1, 2 * tp + fp + fn)),
    }


def _eval_method(
    episodes: list[dict[str, Any]],
    method: str,
    smodel: GenericSensorModel,
    tmodel_p9: GenericTransitionModel,
    *,
    weight_temp: float = 0.08,
    mix_floor: float = 0.04,
) -> dict[str, Any]:
    targets = ("burning_now", "affected_now", "new_3", "new_6")
    yt_all = {t: [] for t in targets}
    yp_all = {t: [] for t in targets}
    area_mae = []
    dom_weights = []
    t0 = perf_counter()

    for ep in episodes:
        sc_id = ep["spec"].name
        init_m = ep["states"][0] == 1
        bm = ep["terrain"].burnable
        for ck in EVAL_CKS:
            snap = ep["store"].get_available(sc_id, ck)
            if method == "fixed_p9_pyrostack":
                rec = reconstruct_state_generalized(snap, ep["terrain"], init_m, tmodel_p9, smodel, burn_duration=6, rate_scale=0.45, obs_weight=1.0)
                fc = forecast_paired_generalized(rec, ep["terrain"], tmodel_p9, h1_steps=3, h2_steps=6, n_ensemble=48, rate_scale=0.45, seed=SEED)
            elif method == "fixed_moderate_R3":
                rf = run_multi_regime_filter(snap, ep["terrain"], init_m, smodel, regimes=(DEFAULT_PHYSICAL_REGIMES[2],), adaptive_weights=False)
                fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=48, seed=SEED)
            elif method == "uniform_multi_regime":
                rf = run_multi_regime_filter(snap, ep["terrain"], init_m, smodel, regimes=DEFAULT_PHYSICAL_REGIMES, adaptive_weights=False)
                fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=48, seed=SEED)
            elif method == "bayesian_regime_adaptive":
                rf = run_multi_regime_filter(snap, ep["terrain"], init_m, smodel, regimes=DEFAULT_PHYSICAL_REGIMES, adaptive_weights=True, weight_temp=weight_temp, mix_floor=mix_floor)
                fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=48, seed=SEED)
                dom_weights.append({"scenario": sc_id, "ck": ck, "dominant": rf.diagnostics["dominant_regime"], "weights": rf.regime_weights})
            elif method == "bayesian_adaptive_no_obs":
                rf = run_multi_regime_filter(snap, ep["terrain"], init_m, smodel, regimes=DEFAULT_PHYSICAL_REGIMES, adaptive_weights=True, use_observations=False)
                fc = forecast_multi_regime(rf, ep["terrain"], h1_steps=3, h2_steps=6, n_ensemble=48, seed=SEED)
            else:
                raise ValueError(method)

            aff_t = (ep["states"][ck] == 1) | (ep["states"][ck] == 2)
            brn_t = ep["states"][ck] == 1
            n3_t = (~aff_t) & ((ep["states"][ck + 3] == 1) | (ep["states"][ck + 3] == 2))
            n6_t = (~aff_t) & ((ep["states"][ck + 6] == 1) | (ep["states"][ck + 6] == 2))
            area_mae.append(abs(float(fc.affected_now[bm].sum()) - float(aff_t[bm].sum())))
            for k, yt, yp in (
                ("burning_now", brn_t[bm].astype(int), fc.burning_now[bm]),
                ("affected_now", aff_t[bm].astype(int), fc.affected_now[bm]),
                ("new_3", n3_t[bm].astype(int), fc.new_affected_h1[bm]),
                ("new_6", n6_t[bm].astype(int), fc.new_affected_h2[bm]),
            ):
                yt_all[k].append(yt)
                yp_all[k].append(yp)

    agg = {t: _metrics(np.concatenate(yt_all[t]), np.concatenate(yp_all[t])) for t in targets}
    agg["mean_brier"] = float(np.mean([agg[t]["brier"] for t in targets]))
    agg["mean_log_loss"] = float(np.mean([agg[t]["log_loss"] for t in targets]))
    agg["mean_roc_auc"] = float(np.mean([agg[t]["roc_auc"] for t in targets if agg[t]["roc_auc"] is not None]))
    agg["mean_ap"] = float(np.mean([agg[t]["ap"] for t in targets if agg[t]["ap"] is not None]))
    agg["aff_area_mae_cells"] = float(np.mean(area_mae))
    agg["wall_s"] = perf_counter() - t0
    if dom_weights:
        agg["sample_weights"] = dom_weights[:6]
    return agg


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)

    p9_cfg = json.loads(Path("artifacts/phase_9/generalized_frozen_config.json").read_text(encoding="utf-8"))
    tmodel_p9 = GenericTransitionModel.load(Path(p9_cfg["transition_model_path"]))
    sm_d = p9_cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability=sm_d["known_reliability"],
        r_unknown=sm_d["r_unknown"], conflict_penalty=sm_d["conflict_penalty"],
    )

    all_eps = [_simulate_regime(sp, i) for i, sp in enumerate(SYNTH_REGIMES)]
    dev_eps = [e for e in all_eps if e["spec"].split == "dev"]
    held_eps = [e for e in all_eps if e["spec"].split == "heldout_regime"]
    print(f"Generated {len(dev_eps)} dev + {len(held_eps)} held-out synthetic regimes (zero BLACKOUT data).")

    # Tune ONLY (weight_temp, mix_floor) on the 5 DEV regimes!
    best_hp = (0.08, 0.04)
    best_br = float("inf")
    print("=== DEV REGIME SELECTION (5 dev regimes ONLY) ===", flush=True)
    for wt in (0.04, 0.10, 0.25):
        for mf in (0.02, 0.05):
            r = _eval_method(dev_eps, "bayesian_regime_adaptive", smodel, tmodel_p9, weight_temp=wt, mix_floor=mf)
            print(f"  wt={wt:.2f} mf={mf:.2f}: brier={r['mean_brier']:.4f} auc={r['mean_roc_auc']:.4f} mae={r['aff_area_mae_cells']:.1f}", flush=True)
            if r["mean_brier"] < best_br:
                best_br = r["mean_brier"]
                best_hp = (wt, mf)
    print(f"SELECTED (dev only): weight_temp={best_hp[0]}, mix_floor={best_hp[1]}", flush=True)

    # Freeze Phase 9.1 configuration BEFORE touching held-out regimes OR BLACKOUT!
    frozen_cfg = {
        "config_id": "fireline_phase9_1_multiregime_v1",
        "created_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "development_data": "5 independent synthetic continuous-time hazard regimes (zero BLACKOUT, zero 2024, zero D20)",
        "blackout_bundle_used_for_training_or_tuning": False,
        "locked_2024_accessed": False,
        "d20_2014_accessed": False,
        "regimes": [r.__dict__ for r in DEFAULT_PHYSICAL_REGIMES],
        "regime_prior": "uniform (1/5 each)",
        "weight_temp": best_hp[0],
        "mix_floor": best_hp[1],
        "obs_weight": 1.0,
        "max_step_llr": 4.0,
        "dt_min": 10.0,
        "n_ensemble": 256,
        "seed": SEED,
        "sensor_model": sm_d,
    }
    (ART_DIR / "frozen_regime_config.json").write_text(json.dumps(frozen_cfg, indent=2), encoding="utf-8")
    (OUT_DIR / "FROZEN_CONFIGURATION.json").write_text(json.dumps(frozen_cfg, indent=2), encoding="utf-8")

    # Evaluate ALL 5 strategies on the 4 HELD-OUT regime-disjoint scenarios!
    methods = ("fixed_p9_pyrostack", "fixed_moderate_R3", "uniform_multi_regime", "bayesian_adaptive_no_obs", "bayesian_regime_adaptive")
    print("\n=== HELD-OUT REGIME-DISJOINT VALIDATION (4 unseen regimes!) ===", flush=True)
    held_results: dict[str, Any] = {}
    csv_rows: list[dict[str, Any]] = []
    for meth in methods:
        r = _eval_method(held_eps, meth, smodel, tmodel_p9, weight_temp=best_hp[0], mix_floor=best_hp[1])
        held_results[meth] = r
        print(
            f"  {meth:26s}: Brier={r['mean_brier']:.4f} LL={r['mean_log_loss']:.4f} "
            f"AP={r['mean_ap']:.4f} AUC={r['mean_roc_auc']:.4f} "
            f"aff_IoU={r['affected_now']['iou']:.4f} MAE={r['aff_area_mae_cells']:6.1f} ({r['wall_s']:.1f}s)",
            flush=True,
        )
        for tgt in ("burning_now", "affected_now", "new_3", "new_6"):
            m = r[tgt]
            csv_rows.append({"split": "heldout_4_regimes", "method": meth, "target": tgt, "brier": m["brier"], "log_loss": m["log_loss"], "roc_auc": m["roc_auc"], "ap": m["ap"], "iou": m["iou"], "f1": m["f1"], "aff_area_mae_cells": r["aff_area_mae_cells"]})

    # Also test on DEV regimes for completeness.
    dev_results = {meth: _eval_method(dev_eps, meth, smodel, tmodel_p9, weight_temp=best_hp[0], mix_floor=best_hp[1]) for meth in ("fixed_p9_pyrostack", "uniform_multi_regime", "bayesian_regime_adaptive")}

    pd.DataFrame(csv_rows).to_csv(OUT_DIR / "INDEPENDENT_MODEL_COMPARISON.csv", index=False)
    (OUT_DIR / "regime_benchmark_raw.json").write_text(json.dumps({"frozen_config": frozen_cfg, "dev_results": dev_results, "heldout_results": held_results}, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT_DIR / 'INDEPENDENT_MODEL_COMPARISON.csv'} and frozen config!")


if __name__ == "__main__":
    main()
