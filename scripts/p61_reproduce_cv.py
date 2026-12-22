"""Reproduce the selected 2019 Phase 6.1 spatial-CV models without saving checkpoints."""

from __future__ import annotations

import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import expit

from fireline.prevent.eval import evaluate_predictions_df, paired_bootstrap_delta
from fireline.prevent.features import ALL_FEATURES
from scripts.p61_train_clean import (
    CORE_SPATIAL,
    EXT_SPATIAL,
    OUT_DIR as SOURCE_OUT_DIR,
    SEED,
    _fit_stats,
    _train_spatial_net,
    _weights,
    build_tabular,
    fit_monotone_platt,
    load_year_cubes,
)


OUT = Path("reports/phase_6_1_verification")
MODEL_CONFIGS = (
    ("dilated_net_core_sp", "dilated_net", "core"),
    ("unet_core_sp", "unet", "core"),
    ("unet_ext_sp", "unet", "extended"),
)


def _metric_row(name: str, logits: np.ndarray, tab: dict[str, np.ndarray], ref: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    ids, y = tab["event_id"], tab["y"]
    wf = (tab["incid_type"] == "Wildfire") & tab["base_rank_valid"]
    pi, rank_summary = evaluate_predictions_df(ids[wf], y[wf], logits[wf], is_probability=False)

    calibration_mask = np.isfinite(logits)
    if name == "lgbm_core_sp_wf":
        calibration_mask &= tab["incid_type"] == "Wildfire"
    global_ab = fit_monotone_platt(logits[calibration_mask], y[calibration_mask])
    global_prob = expit(global_ab[0] * logits + global_ab[1]).astype(np.float32)
    _, global_summary = evaluate_predictions_df(ids[wf], y[wf], global_prob[wf], is_probability=True)
    ci_3k = paired_bootstrap_delta(pi, ref, "auc", n_boot=3000, seed=SEED)
    ci_5k = paired_bootstrap_delta(pi, ref, "auc", n_boot=5000, seed=SEED)
    row = {
        "model": name,
        "n_incidents": int(rank_summary["n_incidents"]),
        "within_incident_auc": rank_summary["inc_auc"],
        "delta_auc_vs_rank": ci_5k["delta"],
        "delta_auc_ci95_5000_lo": ci_5k["lo"],
        "delta_auc_ci95_5000_hi": ci_5k["hi"],
        "original_ci95_3000_lo": ci_3k["lo"],
        "original_ci95_3000_hi": ci_3k["hi"],
        "brier_global_oof_calibration_diagnostic": global_summary.get("pooled_brier", float("nan")),
        "ece_global_oof_calibration_diagnostic": global_summary.get("pooled_ece10", float("nan")),
        "calibration_oof_fitted_on_validation_labels": True,
        "calibration_metrics_are_unbiased": False,
    }
    per_inc = pi[["event_id", "n_cells", "auc", "ap", "capture_top20"]].copy()
    per_inc.insert(0, "model", name)
    return row, per_inc


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    inv = pd.read_csv(SOURCE_OUT_DIR / "cube_inventory.csv")
    folds_df = pd.read_csv(SOURCE_OUT_DIR / "train_2019_spatial_folds.csv")
    meta = inv[(inv["year"] == 2019) & (inv["status"] == "ok")].merge(
        folds_df[["event_id", "spatial_fold_20km"]], on="event_id", how="inner"
    )
    cubes = load_year_cubes(2019, meta)
    tab = build_tabular(cubes)
    features = ALL_FEATURES
    fold, labels, event_ids = tab["fold"], tab["y"], tab["event_id"]
    baseline_mask = (tab["incid_type"] == "Wildfire") & tab["base_rank_valid"]
    reference, baseline = evaluate_predictions_df(
        event_ids[baseline_mask], labels[baseline_mask], tab["base_rank"][baseline_mask], is_probability=False
    )
    print(
        f"Loaded 2019 spatial folds: incidents={len(cubes)} cells={len(labels):,} "
        f"baseline_incidents={int(baseline['n_incidents'])} baseline_auc={baseline['inc_auc']:.6f}",
        flush=True,
    )

    rows: list[dict] = []
    per_incident: list[pd.DataFrame] = []
    wf_model = "lgbm_core_sp_wf"
    wf_features = list(CORE_SPATIAL)
    wf_idx = np.array([features.index(name) for name in wf_features], dtype=np.int32)
    logits = np.full(len(labels), np.nan, dtype=np.float32)
    for f in range(5):
        tr = (fold != f) & (tab["incid_type"] == "Wildfire")
        va = fold == f
        weights = _weights(labels[tr], tab["dist_t0"][tr], event_ids[tr], "inc_exp_bal")
        booster = lgb.train({
            "objective": "binary", "metric": "binary_logloss", "learning_rate": 0.03,
            "num_leaves": 15, "max_depth": 4, "min_child_samples": 150, "subsample": 0.8,
            "subsample_freq": 1, "colsample_bytree": 0.75, "reg_alpha": 2.0, "reg_lambda": 20.0,
            "seed": SEED + f, "num_threads": 4, "verbose": -1,
        }, lgb.Dataset(tab["X"][tr][:, wf_idx], label=labels[tr], weight=weights, feature_name=wf_features),
            num_boost_round=180)
        logits[va] = booster.predict(tab["X"][va][:, wf_idx], raw_score=True, num_threads=4).astype(np.float32)
        print(f"{wf_model}: fold {f + 1}/5 complete", flush=True)
    row, per_inc = _metric_row(wf_model, logits, tab, reference)
    rows.append(row)
    per_incident.append(per_inc)

    eid_to_pos = {str(eid): np.flatnonzero(event_ids == eid) for eid in np.unique(event_ids)}
    for name, arch, feature_tier in MODEL_CONFIGS:
        feature_names = list(CORE_SPATIAL if feature_tier == "core" else EXT_SPATIAL)
        fidx = np.array([features.index(f) for f in feature_names], dtype=np.int32)
        oof = np.full(len(labels), np.nan, dtype=np.float32)
        for f in range(5):
            train_cubes = [c for c in cubes if c["spatial_fold"] != f]
            valid_cubes = [c for c in cubes if c["spatial_fold"] == f]
            stats = _fit_stats(tab["X"][fold != f][:, fidx])
            _, valid_predictions = _train_spatial_net(
                arch, train_cubes, valid_cubes, fidx, stats[0], stats[1], stats[2],
                epochs=24, seed=SEED + f,
            )
            for event_id, fold_logits in valid_predictions.items():
                positions = eid_to_pos.get(event_id)
                if positions is not None and len(positions) == len(fold_logits):
                    oof[positions] = fold_logits.astype(np.float32)
            print(f"{name}: fold {f + 1}/5 complete", flush=True)
        row, per_inc = _metric_row(name, oof, tab, reference)
        rows.append(row)
        per_incident.append(per_inc)

    result = pd.DataFrame(rows)
    result.to_csv(OUT / "cv_2019_reproduced.csv", index=False)
    pd.concat(per_incident, ignore_index=True).to_csv(OUT / "cv_2019_per_incident.csv", index=False)
    summary = {
        "folds": 5,
        "spatial_buffer_m": 20000,
        "models": [wf_model, *(row[0] for row in MODEL_CONFIGS)],
        "saved_checkpoints_used_for_cv": False,
        "reason_retraining_was_necessary": "No fold checkpoints or OOF logits are present in the saved artifacts.",
        "calibration_metrics_withheld_as_validation_estimates": True,
        "locked_2024_accessed": False,
        "elapsed_seconds": round(time.perf_counter() - t0, 1),
    }
    (OUT / "cv_2019_reproduction_metadata.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(result.to_string(index=False), flush=True)
    print(f"CV reproduction finished in {summary['elapsed_seconds']}s", flush=True)


if __name__ == "__main__":
    main()
