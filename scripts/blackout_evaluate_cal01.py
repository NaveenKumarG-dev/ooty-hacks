"""Gates 3 & 4: CAL01 calibration, Leave-One-Checkpoint-Out sensor diagnostics, baselines, and ablations."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.assimilation import assimilate_state
from fireline.blackout.config import (
    ARTIFACTS_DIR,
    CAL_SCENARIO,
    CHECKPOINTS,
    RAW_DIR,
    REPORTS_DIR,
    SEED,
)
from fireline.blackout.evaluation import binary_metrics, select_best_f1_threshold
from fireline.blackout.forecasting import generate_paired_forecast
from fireline.blackout.packet_store import CausalPacketStore
from fireline.blackout.quality_control import (
    clean_terrain,
    clean_thermal_packets,
    clean_weather_packets,
)
from fireline.blackout.sensor_fusion import fit_sensor_model_on_cal01
from fireline.blackout.terrain import build_terrain_grid
from fireline.blackout.transition_model import TransitionModelArtifact

TARGETS = ("burning_now", "affected_now", "new_affected_3", "new_affected_6")


def _eval_config_cal01(
    store: CausalPacketStore,
    terrain: Any,
    tmodel: TransitionModelArtifact,
    cal_tp: pd.DataFrame,
    cal_truth: pd.DataFrame,
    *,
    mode: str = "full",
    burn_duration: int = 6,
    rate_scale: float = 1.0,
    obs_weight: float = 0.85,
    use_observations: bool = True,
    use_reliability: bool = True,
    use_delayed: bool = True,
    use_robust_weather: bool = True,
    use_uncertainty: bool = True,
    use_trend_forecast: bool = False,
    n_ensemble: int = 128,
    loco_sensor: bool = True,
) -> tuple[dict[str, Any], dict[int, dict[str, Any]], float]:
    """Evaluate one configuration across all 5 CAL01 checkpoints."""
    t0 = perf_counter()
    preds_all: dict[str, list[np.ndarray]] = {k: [] for k in TARGETS}
    truth_all: dict[str, list[np.ndarray]] = {k: [] for k in TARGETS}
    per_ckpt: dict[int, dict[str, Any]] = {}

    full_sensor = None if loco_sensor else fit_sensor_model_on_cal01(cal_tp, cal_truth)
    for ck in CHECKPOINTS:
        sm = fit_sensor_model_on_cal01(cal_tp, cal_truth, exclude_cutoff=ck) if loco_sensor else full_sensor
        assert sm is not None
        pkts = store.get_available_packets(CAL_SCENARIO, ck)
        assim = assimilate_state(
            pkts,
            terrain,
            tmodel,
            sm,
            burn_duration=burn_duration,
            rate_scale=rate_scale,
            obs_weight=obs_weight,
            use_observations=use_observations,
            use_reliability=use_reliability,
            use_delayed=use_delayed,
            use_robust_weather=use_robust_weather,
            use_trend_forecast=use_trend_forecast,
            mode=mode,
        )
        fc = generate_paired_forecast(
            assim,
            terrain,
            tmodel,
            n_ensemble=n_ensemble,
            use_uncertainty=use_uncertainty,
            rate_scale=rate_scale,
            seed=SEED,
        )
        gt = cal_truth[cal_truth["cutoff_step"] == ck].copy()
        gt["_idx"] = gt["cell_id"].str[1:].astype(int)
        gt = gt.sort_values("_idx")
        # Evaluate on burnable cells (and verify non-burnable == 0!).
        burn_mask = gt["burnable"].values == 1
        ck_metrics: dict[str, Any] = {}
        for tgt in TARGETS:
            p = getattr(fc, tgt).ravel()
            y = gt[tgt].values.astype(int)
            assert np.all(p[~burn_mask] == 0.0), f"Non-zero prob on rock cell for {tgt}!"
            preds_all[tgt].append(p[burn_mask])
            truth_all[tgt].append(y[burn_mask])
            ck_metrics[tgt] = binary_metrics(y[burn_mask], p[burn_mask], threshold=0.5)
        per_ckpt[ck] = ck_metrics

    elapsed = perf_counter() - t0
    agg: dict[str, Any] = {}
    for tgt in TARGETS:
        yp = np.concatenate(preds_all[tgt])
        yt = np.concatenate(truth_all[tgt])
        th = select_best_f1_threshold(yt, yp)
        agg[tgt] = {
            **binary_metrics(yt, yp, threshold=0.5),
            "best_f1_threshold": th,
            "at_best_f1": binary_metrics(yt, yp, threshold=th),
        }
    agg["mean_brier"] = float(np.mean([agg[t]["brier"] for t in TARGETS]))
    agg["mean_ap"] = float(np.mean([agg[t]["ap"] for t in TARGETS if agg[t]["ap"] is not None]))
    agg["mean_roc_auc"] = float(np.mean([agg[t]["roc_auc"] for t in TARGETS if agg[t]["roc_auc"] is not None]))
    agg["mean_logloss"] = float(np.mean([agg[t]["log_loss"] for t in TARGETS]))
    return agg, per_ckpt, elapsed


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    ter_df, _ = clean_terrain(pd.read_csv(RAW_DIR / "core_reference/terrain.csv"))
    terrain = build_terrain_grid(ter_df)
    tp_df, _ = clean_thermal_packets(pd.read_csv(RAW_DIR / "thermal_packets.csv"))
    wp_df, _ = clean_weather_packets(pd.read_csv(RAW_DIR / "weather_packets.csv"))
    cal_truth = pd.read_csv(RAW_DIR / "calibration_truth.csv")
    store = CausalPacketStore(tp_df, wp_df)
    tmodel = TransitionModelArtifact.load(ARTIFACTS_DIR / "transition_model.pkl")
    cal_tp = tp_df[tp_df["scenario_id"] == CAL_SCENARIO].copy()

    # 1. Fit & save full CAL01 sensor model for blind inference (and print diagnostics).
    sensor_full = fit_sensor_model_on_cal01(cal_tp, cal_truth)
    sensor_full.save(ARTIFACTS_DIR / "sensor_model.pkl")
    (REPORTS_DIR / "sensor_diagnostics.json").write_text(
        json.dumps(sensor_full.source_diagnostics, indent=2), encoding="utf-8"
    )
    print("=== SENSOR RELIABILITY (CAL01) ===", flush=True)
    for s, d in sensor_full.source_diagnostics.items():
        print(
            f"  {s:9s}: valid={d['valid_fraction']:.3f} rel={d['reliability_weight']:.3f} "
            f"tpr={d['burning_tpr_at_0.5']:.3f} fpr={d['unburned_fpr_at_0.5']:.3f} "
            f"cooled_hi={d['cooled_gt_0.5_rate']:.3f} delay_med={d['delay_median']:.1f}",
            flush=True,
        )

    # 2. Small bounded CAL01 grid over burn_duration and rate_scale (evaluated with LOCO sensor model!).
    print("\n=== CAL01 BURN_DURATION & RATE_SCALE CHECK (LOCO) ===", flush=True)
    best_cfg = {"burn_duration": 6, "rate_scale": 1.0, "obs_weight": 0.85}
    best_brier = float("inf")
    for bd in (5, 6):
        for rs in (0.46, 0.50, 0.52, 0.55):
            agg, _, dt = _eval_config_cal01(
                store, terrain, tmodel, cal_tp, cal_truth,
                burn_duration=bd, rate_scale=rs, obs_weight=0.95, n_ensemble=64, loco_sensor=True,
            )
            print(
                f"  D={bd} rs={rs:.2f}: mean_brier={agg['mean_brier']:.4f} "
                f"burn={agg['burning_now']['brier']:.4f} aff={agg['affected_now']['brier']:.4f} "
                f"n3={agg['new_affected_3']['brier']:.4f} n6={agg['new_affected_6']['brier']:.4f} "
                f"AUC={agg['mean_roc_auc']:.4f} "
                f"aff_pred={agg['affected_now']['pred_area_cells']:.0f}/{agg['affected_now']['obs_area_cells']:.0f} ({dt:.1f}s)",
                flush=True,
            )
            if agg["mean_brier"] < best_brier:
                best_brier = agg["mean_brier"]
                best_cfg = {"burn_duration": bd, "rate_scale": rs, "obs_weight": 0.95}

    # Quick check of obs_weight around selected D, rs
    bd0, rs0 = best_cfg["burn_duration"], best_cfg["rate_scale"]
    for ow in (0.45, 0.95, 1.35, 1.80, 2.30):
        agg, _, _ = _eval_config_cal01(
            store, terrain, tmodel, cal_tp, cal_truth,
            burn_duration=bd0, rate_scale=rs0, obs_weight=ow, n_ensemble=64, loco_sensor=True,
        )
        print(
            f"  ow={ow:.2f} (D={bd0},rs={rs0:.2f}): mean_brier={agg['mean_brier']:.4f} "
            f"burn={agg['burning_now']['brier']:.4f} aff={agg['affected_now']['brier']:.4f} "
            f"n3={agg['new_affected_3']['brier']:.4f} n6={agg['new_affected_6']['brier']:.4f} "
            f"AUC={agg['mean_roc_auc']:.4f}",
            flush=True,
        )
        if agg["mean_brier"] < best_brier:
            best_brier = agg["mean_brier"]
            best_cfg["obs_weight"] = ow

    print(f"\nSELECTED CAL01 CONFIG: {best_cfg}", flush=True)

    # 3. Full Baselines (A-F) + Targeted Ablations (LOCO sensor model, M=128 ensemble!)
    experiments = [
        ("A_latest_thermal", dict(mode="latest_thermal", use_uncertainty=False)),
        ("B_interp_only", dict(mode="interp_only", use_uncertainty=False)),
        ("C_physics_only", dict(mode="physics_only", use_uncertainty=False)),
        ("D_transition_only", dict(mode="full", use_observations=False)),
        ("E_assim_no_uncertainty", dict(mode="full", use_uncertainty=False)),
        ("F_full_uncertainty", dict(mode="full", use_uncertainty=True)),
        ("F_trend_forecast", dict(mode="full", use_uncertainty=True, use_trend_forecast=True)),
        ("Abl_no_reliability", dict(mode="full", use_reliability=False)),
        ("Abl_no_delayed", dict(mode="full", use_delayed=False)),
        ("Abl_no_robust_wx", dict(mode="full", use_robust_weather=False)),
        ("Abl_no_uncertainty_full", dict(mode="full", use_uncertainty=False)),
    ]

    ablation_rows: list[dict[str, Any]] = []
    full_eval_payload: dict[str, Any] = {"selected_config": best_cfg, "experiments": {}}
    print("\n=== BASELINES & ABLATIONS (CAL01 LOCO, M=128) ===", flush=True)
    for label, kw in experiments:
        agg, per_ckpt, dt = _eval_config_cal01(
            store,
            terrain,
            tmodel,
            cal_tp,
            cal_truth,
            burn_duration=best_cfg["burn_duration"],
            rate_scale=best_cfg["rate_scale"],
            obs_weight=best_cfg["obs_weight"],
            n_ensemble=128,
            loco_sensor=True,
            **kw,
        )
        print(
            f"  {label:24s}: Brier={agg['mean_brier']:.4f} LL={agg['mean_logloss']:.4f} "
            f"AP={agg['mean_ap']:.4f} AUC={agg['mean_roc_auc']:.4f} | "
            f"burn={agg['burning_now']['brier']:.4f} aff={agg['affected_now']['brier']:.4f} "
            f"n3={agg['new_affected_3']['brier']:.4f} n6={agg['new_affected_6']['brier']:.4f} ({dt:.1f}s)",
            flush=True,
        )
        full_eval_payload["experiments"][label] = {"aggregate": agg, "per_checkpoint": per_ckpt, "wall_s": dt}
        for tgt in TARGETS:
            m = agg[tgt]
            ablation_rows.append(
                {
                    "experiment": label,
                    "target": tgt,
                    "brier": m["brier"],
                    "log_loss": m["log_loss"],
                    "ap": m["ap"],
                    "roc_auc": m["roc_auc"],
                    "ece": m["ece"],
                    "precision_0.5": m["precision"],
                    "recall_0.5": m["recall"],
                    "f1_0.5": m["f1"],
                    "iou_0.5": m["iou"],
                    "best_f1_threshold": m["best_f1_threshold"],
                    "f1_best": m["at_best_f1"]["f1"],
                    "iou_best": m["at_best_f1"]["iou"],
                    "pred_area_cells": m["pred_area_cells"],
                    "obs_area_cells": m["obs_area_cells"],
                    "wall_s": dt,
                }
            )

    pd.DataFrame(ablation_rows).to_csv(REPORTS_DIR / "ABLATION_RESULTS.csv", index=False)
    (REPORTS_DIR / "cal01_evaluation_raw.json").write_text(
        json.dumps(full_eval_payload, indent=2), encoding="utf-8"
    )
    # Save frozen inference config!
    infer_cfg = {
        "selected_experiment": "F_full_uncertainty",
        "burn_duration": best_cfg["burn_duration"],
        "rate_scale": best_cfg["rate_scale"],
        "obs_weight": best_cfg["obs_weight"],
        "max_step_llr": 4.0,
        "n_ensemble": 256,
        "use_observations": True,
        "use_reliability": True,
        "use_delayed": True,
        "use_robust_weather": True,
        "use_uncertainty": True,
        "use_trend_forecast": False,
        "transition_model_path": str(ARTIFACTS_DIR / "transition_model.pkl"),
        "sensor_model_path": str(ARTIFACTS_DIR / "sensor_model.pkl"),
        "seed": SEED,
        "cal01_only_selected": True,
        "blind_tuned": False,
    }
    (ARTIFACTS_DIR / "frozen_inference_config.json").write_text(
        json.dumps(infer_cfg, indent=2), encoding="utf-8"
    )
    print("\nSaved ABLATION_RESULTS.csv, cal01_evaluation_raw.json, and frozen_inference_config.json")


if __name__ == "__main__":
    main()
