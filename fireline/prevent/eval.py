"""Shared evaluation metrics, spatial blocking, and paired bootstrap CIs for Phase 6.1 PREVENT."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score


def spatial_connected_folds(
    df_incidents: pd.DataFrame,
    buffer_m: float = 20_000.0,
    n_folds: int = 5,
    seed: int = 2026,
) -> np.ndarray:
    """Assign incidents to spatially buffered folds via connected components of centroid distance.

    Any two incidents whose cube centers lie within `buffer_m` metres (plus half-diagonals
    approximated by center-to-center distance) are forced into the SAME fold so nearby
    landscapes cannot leak across train/validation splits.
    """
    n = len(df_incidents)
    if n == 0:
        return np.array([], dtype=np.int32)
    xy = df_incidents[["center_x_m", "center_y_m"]].to_numpy(dtype=np.float64)
    # Pairwise Euclidean distance <= buffer_m (including approximate cube extents)
    half_diag = 0.5 * np.hypot(
        df_incidents["w300"].to_numpy(dtype=np.float64) * 300.0,
        df_incidents["h300"].to_numpy(dtype=np.float64) * 300.0,
    )
    dx = xy[:, 0:1] - xy[:, 0:1].T
    dy = xy[:, 1:2] - xy[:, 1:2].T
    dist = np.hypot(dx, dy)
    edge_gap = dist - (half_diag[:, None] + half_diag[None, :])
    adj = edge_gap < buffer_m
    n_comp, comp_id = connected_components(adj, directed=False)

    # Greedy load-balancing of connected components (largest first) into n_folds
    comp_sizes = np.bincount(comp_id, minlength=n_comp)
    order = np.argsort(-comp_sizes)
    rng = np.random.default_rng(seed)
    fold_loads = np.zeros(n_folds, dtype=np.int64)
    comp_to_fold = np.zeros(n_comp, dtype=np.int32)
    for c in order:
        min_load = fold_loads.min()
        tied = np.flatnonzero(fold_loads == min_load)
        f = int(rng.choice(tied))
        comp_to_fold[c] = f
        fold_loads[f] += comp_sizes[c]
    return comp_to_fold[comp_id].astype(np.int32)


def check_spatial_overlap(
    train_df: pd.DataFrame, eval_df: pd.DataFrame, buffer_m: float = 10_000.0
) -> dict[str, int | float]:
    """Quantify spatial proximity between train and eval incident cubes."""
    if len(train_df) == 0 or len(eval_df) == 0:
        return {"n_eval": int(len(eval_df)), "n_within_buffer": 0, "n_direct_overlap": 0, "min_edge_gap_m": float("nan")}
    tx = train_df["center_x_m"].to_numpy(np.float64)
    ty = train_df["center_y_m"].to_numpy(np.float64)
    tr = 0.5 * np.hypot(train_df["w300"].to_numpy(np.float64) * 300.0, train_df["h300"].to_numpy(np.float64) * 300.0)
    ex = eval_df["center_x_m"].to_numpy(np.float64)
    ey = eval_df["center_y_m"].to_numpy(np.float64)
    er = 0.5 * np.hypot(eval_df["w300"].to_numpy(np.float64) * 300.0, eval_df["h300"].to_numpy(np.float64) * 300.0)
    dist = np.hypot(ex[:, None] - tx[None, :], ey[:, None] - ty[None, :])
    gap = dist - (er[:, None] + tr[None, :])
    min_gap = gap.min(axis=1)
    return {
        "n_eval": int(len(eval_df)),
        "n_direct_overlap": int((min_gap <= 0.0).sum()),
        "n_within_buffer": int((min_gap < buffer_m).sum()),
        "buffer_m": float(buffer_m),
        "min_edge_gap_m": float(min_gap.min()),
        "median_edge_gap_m": float(np.median(min_gap)),
    }


def ece_10bin(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> tuple[float, list[dict[str, float]]]:
    """Ten-bin equal-width Expected Calibration Error on [0, 1]."""
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(y_prob, dtype=np.float64), 0.0, 1.0)
    ok = np.isfinite(y) & np.isfinite(p)
    y, p = y[ok], p[ok]
    if len(y) == 0:
        return float("nan"), []
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        in_bin = (p >= lo) & (p <= hi if i == n_bins - 1 else p < hi)
        cnt = int(in_bin.sum())
        if cnt == 0:
            bins.append({"bin": i, "lo": float(lo), "hi": float(hi), "n": 0, "mean_prob": float("nan"), "obs_rate": float("nan")})
            continue
        mp = float(p[in_bin].mean())
        obs = float(y[in_bin].mean())
        ece += (cnt / len(y)) * abs(mp - obs)
        bins.append({"bin": i, "lo": float(lo), "hi": float(hi), "n": cnt, "mean_prob": mp, "obs_rate": obs})
    return float(ece), bins


def top_k_capture(y_true: np.ndarray, score: np.ndarray, frac: float = 0.20) -> float:
    """Fraction of positive cells captured in the top-`frac` highest-scored cells.

    Tie-safe via average rank weighting (matches midrank fairness when scores have ties).
    """
    y = np.asarray(y_true, dtype=np.float64)
    s = np.asarray(score, dtype=np.float64)
    pos_tot = y.sum()
    n = len(y)
    if n < 2 or pos_tot <= 0:
        return float("nan")
    k = max(1, int(round(frac * n)))
    # Order descending; average over ties at cutoff so constant scores yield exactly k/n
    order = np.argsort(-s, kind="mergesort")
    s_sorted = s[order]
    y_sorted = y[order]
    cutoff = s_sorted[k - 1]
    above = s_sorted > cutoff
    at_cut = s_sorted == cutoff
    n_above = int(above.sum())
    n_at = int(at_cut.sum())
    need = k - n_above
    captured = float(y_sorted[above].sum())
    if need > 0 and n_at > 0:
        captured += float(y_sorted[at_cut].sum()) * (need / n_at)
    return float(captured / pos_tot)


def evaluate_predictions_df(
    event_ids: np.ndarray,
    y_true: np.ndarray,
    scores: np.ndarray,
    is_probability: bool = False,
    threshold: float | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute incident-level ranking metrics and pooled metrics on identical eligible rows."""
    df = pd.DataFrame({"event_id": event_ids, "y": y_true.astype(np.int8), "s": scores.astype(np.float64)})
    df = df[np.isfinite(df["s"])]
    rows = []
    for eid, grp in df.groupby("event_id", sort=True):
        y = grp["y"].to_numpy()
        s = grp["s"].to_numpy()
        n = len(y)
        pos = int(y.sum())
        if n < 2 or pos == 0 or pos == n:
            continue
        # Handle constant score cleanly
        if np.all(s == s[0]):
            auc = 0.5
            ap = float(pos / n)
        else:
            auc = float(roc_auc_score(y, s))
            ap = float(average_precision_score(y, s))
        c10 = top_k_capture(y, s, 0.10)
        c20 = top_k_capture(y, s, 0.20)
        c40 = top_k_capture(y, s, 0.40)
        rec: dict[str, object] = {
            "event_id": eid,
            "n_cells": int(n),
            "n_pos": pos,
            "prev": float(pos / n),
            "auc": auc,
            "ap": ap,
            "capture_top10": c10,
            "capture_top20": c20,
            "capture_top40": c40,
            "lift_top20": float(c20 / 0.20),
        }
        if is_probability:
            p = np.clip(s, 1e-6, 1.0 - 1e-6)
            rec["brier"] = float(np.mean((p - y) ** 2))
            rec["logloss"] = float(log_loss(y, p, labels=[0, 1]))
        if threshold is not None:
            pred = (s >= threshold).astype(np.int8)
            tp = int((pred & y).sum())
            fp = int((pred & (1 - y)).sum())
            fn = int(((1 - pred) & y).sum())
            rec["iou"] = float(tp / max(tp + fp + fn, 1))
            rec["f1"] = float(2 * tp / max(2 * tp + fp + fn, 1))
            rec["precision"] = float(tp / max(tp + fp, 1))
            rec["recall"] = float(tp / max(tp + fn, 1))
        rows.append(rec)

    per_inc = pd.DataFrame(rows)
    summary: dict[str, float] = {
        "n_incidents": float(len(per_inc)),
        "n_pixels": float(len(df)),
        "prev_pooled": float(df["y"].mean()) if len(df) else float("nan"),
    }
    if len(per_inc):
        for col in ("auc", "ap", "capture_top10", "capture_top20", "capture_top40", "lift_top20"):
            summary[f"inc_{col}"] = float(per_inc[col].mean())
        if is_probability:
            summary["inc_brier"] = float(per_inc["brier"].mean())
            summary["inc_logloss"] = float(per_inc["logloss"].mean())
        if threshold is not None:
            for col in ("iou", "f1", "precision", "recall"):
                summary[f"inc_{col}"] = float(per_inc[col].mean())

    if len(df) and df["y"].nunique() == 2:
        yp = df["y"].to_numpy()
        sp = df["s"].to_numpy()
        if np.all(sp == sp[0]):
            summary["pooled_auc"] = 0.5
            summary["pooled_ap"] = float(yp.mean())
        else:
            summary["pooled_auc"] = float(roc_auc_score(yp, sp))
            summary["pooled_ap"] = float(average_precision_score(yp, sp))
        if is_probability:
            pp = np.clip(sp, 1e-6, 1.0 - 1e-6)
            summary["pooled_brier"] = float(np.mean((pp - yp) ** 2))
            summary["pooled_logloss"] = float(log_loss(yp, pp, labels=[0, 1]))
            summary["pooled_ece10"], _ = ece_10bin(yp, pp, 10)
        if threshold is not None:
            pred = (sp >= threshold).astype(np.int8)
            tp = int((pred & yp).sum())
            fp = int((pred & (1 - yp)).sum())
            fn = int(((1 - pred) & yp).sum())
            summary["pooled_iou"] = float(tp / max(tp + fp + fn, 1))
            summary["pooled_f1"] = float(2 * tp / max(2 * tp + fp + fn, 1))
            summary["pooled_precision"] = float(tp / max(tp + fp, 1))
            summary["pooled_recall"] = float(tp / max(tp + fn, 1))
    return per_inc, summary


def paired_bootstrap_delta(
    df_cand: pd.DataFrame,
    df_ref: pd.DataFrame,
    metric: str,
    n_boot: int = 5000,
    seed: int = 2026,
) -> dict[str, float]:
    """Paired incident-level delta (cand - ref) with 95% percentile bootstrap CI."""
    merged = df_cand[["event_id", metric]].merge(
        df_ref[["event_id", metric]], on="event_id", suffixes=("_c", "_r"), how="inner"
    )
    merged = merged.sort_values("event_id").dropna()
    n = len(merged)
    if n == 0:
        return {"n": 0, "mean_cand": float("nan"), "mean_ref": float("nan"), "delta": float("nan"), "lo": float("nan"), "hi": float("nan"), "win_rate": float("nan")}
    c = merged[f"{metric}_c"].to_numpy(np.float64)
    r = merged[f"{metric}_r"].to_numpy(np.float64)
    diff = c - r
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    boots = diff[idx].mean(axis=1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {
        "n": int(n),
        "mean_cand": float(c.mean()),
        "mean_ref": float(r.mean()),
        "delta": float(diff.mean()),
        "lo": float(lo),
        "hi": float(hi),
        "win_rate": float((diff > 0).mean()),
    }
