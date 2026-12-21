"""Scientific evaluation metrics for wildfire propagation against native observations.

Includes:
- Cumulative burned-area IoU, Dice/F1, Precision, Recall
- Newly burned-area IoU (delta-F IoU, critical against persistence cheating!)
- Burned-area MAE & bias (km^2)
- Symmetric boundary Chamfer distance & p95 Hausdorff distance (m)
- Spread direction angular error (deg) between simulated and observed centroid shifts
- Block aggregation from 100 m simulation grid to native 300 m FEDS resolution
- Bootstrap 95% confidence intervals across incidents
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.ndimage import binary_erosion
from scipy.spatial.distance import cdist


def aggregate_100m_to_300m(mask_64x64: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    """Aggregate a 100 m simulation mask `(64, 64)` to native 300 m blocks (`21, 21`)."""
    h, w = mask_64x64.shape
    bh, bw = h // 3, w // 3
    trimmed = mask_64x64[: bh * 3, : bw * 3].astype(np.float32)
    frac = trimmed.reshape(bh, 3, bw, 3).mean(axis=(1, 3))
    return frac >= threshold


def binary_classification_metrics(
    pred: np.ndarray, target: np.ndarray, valid_mask: np.ndarray | None = None
) -> dict[str, float]:
    """Compute IoU, Dice/F1, Precision, Recall on valid cells."""
    p = pred.astype(bool)
    t = target.astype(bool)
    if valid_mask is not None:
        vm = valid_mask.astype(bool)
        p = p & vm
        t = t & vm
    tp = int((p & t).sum())
    fp = int((p & (~t)).sum())
    fn = int(((~p) & t).sum())
    union = tp + fp + fn
    iou = (tp / union) if union > 0 else 1.0  # Both empty = exact agreement
    dice = (2.0 * tp / (2.0 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 1.0
    prec = (tp / (tp + fp)) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    rec = (tp / (tp + fn)) if (tp + fn) > 0 else (1.0 if fp == 0 else 0.0)
    return {
        "iou": float(iou),
        "dice": float(dice),
        "precision": float(prec),
        "recall": float(rec),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def _boundary_points(mask: np.ndarray, res_m: float) -> np.ndarray:
    if not mask.any():
        return np.empty((0, 2), dtype=np.float64)
    eroded = binary_erosion(mask, border_value=0)
    edge = mask & (~eroded)
    rr, cc = np.where(edge)
    return np.column_stack([rr * res_m, cc * res_m]).astype(np.float64)


def boundary_distance_errors_m(
    pred: np.ndarray, target: np.ndarray, res_m: float = 100.0
) -> dict[str, float | None]:
    """Compute symmetric Chamfer mean and p95 Hausdorff boundary distance errors (m)."""
    bp = _boundary_points(pred.astype(bool), res_m)
    bt = _boundary_points(target.astype(bool), res_m)
    if bp.shape[0] == 0 or bt.shape[0] == 0:
        return {"chamfer_m": None, "hausdorff_p95_m": None}
    d = cdist(bp, bt)
    d_pt = d.min(axis=1)
    d_tp = d.min(axis=0)
    chamfer = 0.5 * (float(d_pt.mean()) + float(d_tp.mean()))
    hp95 = max(float(np.percentile(d_pt, 95)), float(np.percentile(d_tp, 95)))
    return {"chamfer_m": chamfer, "hausdorff_p95_m": hp95}


def spread_direction_error_deg(
    init_mask: np.ndarray,
    pred_mask: np.ndarray,
    obs_mask: np.ndarray,
    min_shift_cells: float = 0.5,
) -> float | None:
    """Angular error (0–180 deg) between simulated and observed centroid displacement vectors."""
    ir, ic = np.where(init_mask)
    pr, pc = np.where(pred_mask)
    or_, oc = np.where(obs_mask)
    if ir.size == 0 or pr.size == 0 or or_.size == 0:
        return None
    dv_p = np.array([pr.mean() - ir.mean(), pc.mean() - ic.mean()], dtype=np.float64)
    dv_o = np.array([or_.mean() - ir.mean(), oc.mean() - ic.mean()], dtype=np.float64)
    np_p, np_o = float(np.linalg.norm(dv_p)), float(np.linalg.norm(dv_o))
    if np_p < min_shift_cells or np_o < min_shift_cells:
        return None
    cos_a = float(np.clip(np.dot(dv_p, dv_o) / (np_p * np_o), -1.0, 1.0))
    return float(math.degrees(math.acos(cos_a)))


def evaluate_prediction(
    init_mask: np.ndarray,
    pred_mask: np.ndarray,
    obs_mask: np.ndarray,
    valid_mask: np.ndarray | None = None,
    res_m: float = 100.0,
) -> dict[str, Any]:
    """Compute comprehensive wildfire spread metrics on total and newly burned area."""
    vm = valid_mask.astype(bool) if valid_mask is not None else np.ones_like(obs_mask, dtype=bool)
    cell_km2 = (res_m * res_m) / 1_000_000.0

    # Total burned area metrics
    tot = binary_classification_metrics(pred_mask, obs_mask, vm)
    # Newly burned area (delta from initial fire state)
    new_pred = pred_mask.astype(bool) & (~init_mask.astype(bool))
    new_obs = obs_mask.astype(bool) & (~init_mask.astype(bool))
    has_growth = bool((new_obs & vm).any())
    new_m = binary_classification_metrics(new_pred, new_obs, vm)

    pred_km2 = float((pred_mask.astype(bool) & vm).sum() * cell_km2)
    obs_km2 = float((obs_mask.astype(bool) & vm).sum() * cell_km2)
    err_km2 = pred_km2 - obs_km2

    # Native 300 m aggregated evaluation (exact FEDS observation scale)
    pred_300 = aggregate_100m_to_300m(pred_mask & vm, threshold=0.5)
    obs_300 = aggregate_100m_to_300m(obs_mask & vm, threshold=0.5)
    vm_300 = aggregate_100m_to_300m(vm, threshold=0.5)
    tot_300 = binary_classification_metrics(pred_300, obs_300, vm_300)

    bd = boundary_distance_errors_m(pred_mask & vm, obs_mask & vm, res_m=res_m)
    dir_err = spread_direction_error_deg(init_mask & vm, pred_mask & vm, obs_mask & vm)

    return {
        "iou": tot["iou"],
        "iou_300m": tot_300["iou"],
        "dice": tot["dice"],
        "precision": tot["precision"],
        "recall": tot["recall"],
        "new_burn_iou": new_m["iou"] if has_growth else None,
        "new_burn_dice": new_m["dice"] if has_growth else None,
        "has_observed_growth": has_growth,
        "pred_area_km2": pred_km2,
        "obs_area_km2": obs_km2,
        "area_mae_km2": abs(err_km2),
        "area_bias_km2": err_km2,
        "chamfer_m": bd["chamfer_m"],
        "hausdorff_p95_m": bd["hausdorff_p95_m"],
        "direction_err_deg": dir_err,
    }


def bootstrap_ci_mean(
    values: list[float] | np.ndarray,
    n_boot: int = 1000,
    ci: float = 0.95,
    seed: int = 2026,
) -> dict[str, float | None]:
    """Non-parametric bootstrap confidence interval for mean incident metric."""
    arr = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=np.float64)
    if arr.size == 0:
        return {"mean": None, "median": None, "ci_low": None, "ci_high": None, "n": 0}
    if arr.size == 1:
        v = float(arr[0])
        return {"mean": v, "median": v, "ci_low": v, "ci_high": v, "n": 1}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_boot, arr.size))
    means = arr[idx].mean(axis=1)
    alpha = 0.5 * (1.0 - ci)
    return {
        "mean": float(arr.mean()),
        "median": float(np.median(arr)),
        "ci_low": float(np.quantile(means, alpha)),
        "ci_high": float(np.quantile(means, 1.0 - alpha)),
        "n": int(arr.size),
    }
