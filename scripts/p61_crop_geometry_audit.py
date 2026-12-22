"""Independent crop-geometry and negative-control audit for frozen Phase 6.1 CNNs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.special import expit

from fireline.prevent.eval import evaluate_predictions_df
from fireline.prevent.features import ALL_FEATURES
from fireline.prevent.model import LearnedPreventModel
from scripts.p61_evaluate_clean import _within_corr
from scripts.p61_train_clean import load_year_cubes


ROOT = Path("reports/phase_6_1_verification")
SOURCE_REPORTS = Path("reports/phase_6_1")
MODELS = Path("artifacts/prevent_p61/models_clean")
SEED = 2026


def _standardize(model: LearnedPreventModel, chw: np.ndarray) -> np.ndarray:
    med, mean = model.fill_medians, model.scaler_mean
    std = np.maximum(model.scaler_std, 1e-8)
    filled = np.where(np.isfinite(chw), chw, med[:, None, None])
    return np.clip((filled - mean[:, None, None]) / std[:, None, None], -8.0, 8.0).astype(np.float32)


def _run_net(model: LearnedPreventModel, chw: np.ndarray) -> np.ndarray:
    with torch.no_grad():
        return model._torch_net(torch.from_numpy(chw[None])).numpy()[0]


def _crop_metrics(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    delta = np.abs(a.astype(np.float64) - b.astype(np.float64))
    corr = float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 1e-8 and np.std(b) > 1e-8 else float("nan")
    return float(delta.mean()), float(np.median(delta)), corr


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    inv = pd.read_csv(SOURCE_REPORTS / "cube_inventory.csv")
    meta = inv[(inv["year"] == 2023) & (inv["status"] == "ok")].copy().reset_index(drop=True)
    cubes = load_year_cubes(2023, meta)
    rng = np.random.default_rng(SEED)
    eligible = [c for c in cubes if min(c["features"].shape[1:]) >= 24]
    chosen = [eligible[i] for i in rng.permutation(len(eligible))[: min(30, len(eligible))]]

    model_names = ("dilated_net_core_sp", "unet_core_sp", "unet_ext_sp")
    geometry_rows: list[dict[str, object]] = []
    crop_rows: list[dict[str, object]] = []
    for model_name in model_names:
        model = LearnedPreventModel(MODELS / model_name)
        fidx = np.array([ALL_FEATURES.index(name) for name in model.features], dtype=np.int32)
        all_ids: list[np.ndarray] = []
        all_y: list[np.ndarray] = []
        all_scores: dict[str, list[np.ndarray]] = {
            "model_full": [],
            "center_geometry": [],
            "edge_geometry": [],
            "constant_input_control": [],
            "permuted_feature_control": [],
        }
        case_abs_deltas: dict[str, list[float]] = {}
        case_corrs: dict[str, list[float]] = {}

        for cube in chosen:
            feat = cube["features"][fidx].astype(np.float64)
            x = _standardize(model, feat)
            logits_full = _run_net(model, x)
            h, w = x.shape[1:]
            r_center, c_center = h // 2, w // 2
            core_r = np.arange(max(0, r_center - 1), min(h, r_center + 2))
            core_c = np.arange(max(0, c_center - 1), min(w, c_center + 2))
            core_global = logits_full[np.ix_(core_r, core_c)]

            configs: list[tuple[str, np.ndarray, int, int]] = []
            for side in sorted(set((16, 20, 24, min(h, w)))):
                if side > min(h, w):
                    continue
                for dr, dc in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)):
                    r0 = r_center - side // 2 + dr
                    c0 = c_center - side // 2 + dc
                    if r0 < 0 or c0 < 0 or r0 + side > h or c0 + side > w:
                        continue
                    crop = x[:, r0 : r0 + side, c0 : c0 + side]
                    configs.append((f"crop{side}_shift{dr}_{dc}", crop, r0, c0))

            side = min(20, h, w)
            r0, c0 = r_center - side // 2, c_center - side // 2
            base_crop = x[:, r0 : r0 + side, c0 : c0 + side]
            for mode in ("edge", "reflect", "constant"):
                kwargs = {"constant_values": 0.0} if mode == "constant" else {}
                padded = np.pad(base_crop, ((0, 0), (2, 2), (2, 2)), mode=mode, **kwargs)
                configs.append((f"crop{side}_pad_{mode}", padded, r0 - 2, c0 - 2))

            for label, crop, origin_r, origin_c in configs:
                z_crop = _run_net(model, crop)
                local_r, local_c = core_r - origin_r, core_c - origin_c
                if (local_r < 0).any() or (local_c < 0).any() or (local_r >= z_crop.shape[0]).any() or (local_c >= z_crop.shape[1]).any():
                    continue
                z_core = z_crop[np.ix_(local_r, local_c)]
                mae, medae, corr = _crop_metrics(core_global.ravel(), z_core.ravel())
                p_full = expit(model.calibration[0] * core_global + model.calibration[1])
                p_crop = expit(model.calibration[0] * z_core + model.calibration[1])
                key = label
                case_abs_deltas.setdefault(key, []).append(mae)
                case_corrs.setdefault(key, []).append(corr)
                crop_rows.append({
                    "model": model_name,
                    "event_id": cube["event_id"],
                    "configuration": label,
                    "core_logit_mae_vs_full": mae,
                    "core_logit_median_abs_error_vs_full": medae,
                    "core_logit_correlation_vs_full": corr,
                    "core_probability_mae_vs_full": float(np.mean(np.abs(p_crop - p_full))),
                })

            mask = cube["valid_final_any"] & (~cube["y_init"]) & cube["burnable_valid"]
            if mask.sum() < 2:
                continue
            all_ids.append(np.full(int(mask.sum()), cube["event_id"], dtype=object))
            all_y.append(cube["y_final"][mask].astype(np.int8))
            all_scores["model_full"].append(logits_full[mask].astype(np.float32))
            all_scores["center_geometry"].append((-cube["dist_to_center_norm"][mask]).astype(np.float32))
            rr, cc = np.indices(mask.shape)
            edge_distance = np.minimum.reduce((rr, cc, h - 1 - rr, w - 1 - cc)).astype(np.float32)
            all_scores["edge_geometry"].append(edge_distance[mask])

            channel_means = np.nanmean(feat, axis=(1, 2), keepdims=True)
            constant_input = _standardize(model, np.broadcast_to(channel_means, feat.shape))
            all_scores["constant_input_control"].append(_run_net(model, constant_input)[mask].astype(np.float32))

            flat = feat.reshape(feat.shape[0], -1)
            shuffled = flat[:, rng.permutation(flat.shape[1])].reshape(feat.shape)
            shuffled_x = _standardize(model, shuffled)
            all_scores["permuted_feature_control"].append(_run_net(model, shuffled_x)[mask].astype(np.float32))

        for config, vals in case_abs_deltas.items():
            corrs = np.asarray(case_corrs[config], dtype=np.float64)
            crop_rows.append({
                "model": model_name,
                "event_id": "__mean__",
                "configuration": config,
                "core_logit_mae_vs_full": float(np.mean(vals)),
                "core_logit_median_abs_error_vs_full": float(np.median(vals)),
                "core_logit_correlation_vs_full": float(np.nanmean(corrs)),
                "core_probability_mae_vs_full": float("nan"),
            })

        ids = np.concatenate(all_ids)
        labels = np.concatenate(all_y)
        for control, scores in all_scores.items():
            _, summary = evaluate_predictions_df(ids, labels, np.concatenate(scores), is_probability=False)
            geometry_rows.append({
                "model": model_name,
                "control": control,
                "n_incidents": int(summary.get("n_incidents", 0)),
                "within_incident_auc": summary.get("inc_auc", float("nan")),
                "correlation_with_bbox_center": _within_corr(
                    ids, np.concatenate(scores), np.concatenate([
                        c["dist_to_center_norm"][c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]]
                        for c in chosen
                        if (c["valid_final_any"] & (~c["y_init"]) & c["burnable_valid"]).sum() >= 2
                    ]), np.ones(len(ids), dtype=bool)
                ),
            })

    crop_df = pd.DataFrame(crop_rows)
    geometry_df = pd.DataFrame(geometry_rows)
    crop_df.to_csv(ROOT / "crop_sensitivity.csv", index=False)
    geometry_df.to_csv(ROOT / "geometry_negative_controls.csv", index=False)
    import matplotlib.pyplot as plt

    pad_df = crop_df[
        crop_df["configuration"].isin(("crop20_pad_edge", "crop20_pad_reflect", "crop20_pad_constant"))
        & (crop_df["event_id"] != "__mean__")
    ]
    pad_summary = pad_df.groupby(["model", "configuration"])["core_probability_mae_vs_full"].mean().unstack()
    control_summary = geometry_df.pivot(index="model", columns="control", values="within_incident_auc")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    pad_summary.plot(kind="bar", ax=axes[0], color=("#377eb8", "#4daf4a", "#e41a1c"))
    axes[0].set_title("Same-cell probability change under external padding")
    axes[0].set_ylabel("Mean absolute probability difference")
    axes[0].set_xlabel("")
    axes[0].legend(title="Padding", labels=["constant zero", "edge replicate", "reflect"])
    control_summary.plot(kind="bar", ax=axes[1])
    axes[1].set_title("Within-incident AUC: model and geometry controls")
    axes[1].set_ylabel("Mean incident ROC-AUC")
    axes[1].set_xlabel("")
    axes[1].legend(title="Control", fontsize=7)
    fig.tight_layout()
    fig.savefig(ROOT / "crop_geometry_audit.png", dpi=180)
    plt.close(fig)
    summary = {
        "sampled_2023_cubes": len(chosen),
        "models": list(model_names),
        "crop_sides_cells": [16, 20, 24, "full"],
        "crop_offsets_cells": [[0, 0], [2, 0], [-2, 0], [0, 2], [0, -2]],
        "padding_modes": ["edge", "reflect", "constant_zero"],
        "same_cell_values_held_fixed": True,
        "feature_neighborhoods_recomputed": False,
        "locked_2024_accessed": False,
    }
    (ROOT / "crop_audit_metadata.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(crop_df.groupby(["model", "configuration"], as_index=False).agg(
        n=("event_id", "nunique"),
        logit_mae=("core_logit_mae_vs_full", "mean"),
        logit_corr=("core_logit_correlation_vs_full", "mean"),
        probability_mae=("core_probability_mae_vs_full", "mean"),
    ).to_string(index=False))
    print(geometry_df.to_string(index=False))


if __name__ == "__main__":
    main()
