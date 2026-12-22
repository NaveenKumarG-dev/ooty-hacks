"""Scientific probabilistic and spatial evaluation metrics for THE BLACKOUT."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score


def compute_ece(y_true: np.ndarray, p_pred: np.ndarray, n_bins: int = 10) -> float:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(p_pred, dtype=np.float64), 0.0, 1.0)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = max(1, len(y))
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (p >= lo) & (p <= hi if i == n_bins - 1 else p < hi)
        if mask.any():
            ece += (float(mask.sum()) / n) * abs(float(p[mask].mean()) - float(y[mask].mean()))
    return float(ece)


def binary_metrics(
    y_true: np.ndarray,
    p_pred: np.ndarray,
    threshold: float = 0.5,
) -> dict[str, Any]:
    y = np.asarray(y_true, dtype=int).ravel()
    p = np.clip(np.asarray(p_pred, dtype=np.float64).ravel(), 1e-7, 1.0 - 1e-7)
    n = len(y)
    pos = int(y.sum())
    prev = float(pos / max(1, n))
    brier = float(brier_score_loss(y, p))
    ll = float(log_loss(y, p, labels=[0, 1]))
    ece = compute_ece(y, p)
    auc = float(roc_auc_score(y, p)) if (0 < pos < n) else None
    ap = float(average_precision_score(y, p)) if pos > 0 else None

    pred_bin = (p >= threshold).astype(int)
    tp = int(((pred_bin == 1) & (y == 1)).sum())
    fp = int(((pred_bin == 1) & (y == 0)).sum())
    fn = int(((pred_bin == 0) & (y == 1)).sum())
    prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    iou = float(tp / (tp + fp + fn)) if (tp + fp + fn) > 0 else 0.0
    return {
        "n": int(n),
        "positives": pos,
        "prevalence": prev,
        "brier": brier,
        "log_loss": ll,
        "roc_auc": auc,
        "ap": ap,
        "ece": ece,
        "threshold": float(threshold),
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "iou": iou,
        "pred_area_cells": float(p.sum()),
        "obs_area_cells": float(pos),
        "area_error_cells": float(p.sum() - pos),
    }


def select_best_f1_threshold(y_true: np.ndarray, p_pred: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.05, 0.90, 35):
        m = binary_metrics(y_true, p_pred, threshold=float(t))
        if m["f1"] > best_f1:
            best_f1 = m["f1"]
            best_t = float(t)
    return best_t


def binary_entropy(p: np.ndarray) -> np.ndarray:
    pc = np.clip(np.asarray(p, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    h = -(pc * np.log(pc) + (1.0 - pc) * np.log(1.0 - pc))
    return np.where((p <= 0.0) | (p >= 1.0), 0.0, h)
