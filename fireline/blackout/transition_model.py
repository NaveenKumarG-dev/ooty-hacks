"""Grouped-CV probabilistic local ignition transition model (`ignited_next_step`)."""

from __future__ import annotations

import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .config import GRID_H, GRID_W
from .terrain import TerrainGrid


def _make_base_features(df: pd.DataFrame, moisture_fill: float) -> np.ndarray:
    m_raw = pd.to_numeric(df["moisture"], errors="coerce").values.astype(np.float64)
    m_miss = np.isnan(m_raw).astype(np.float64)
    m = np.where(np.isnan(m_raw), moisture_fill, m_raw)
    fd = df["fuel_density"].values.astype(np.float64)
    sl = df["slope_deg"].values.astype(np.float64)
    wt = df["wind_toward_target_ms"].values.astype(np.float64)
    dist = df["distance_m"].values.astype(np.float64)
    return np.column_stack([fd, m, m_miss, sl, wt, dist])


def _make_physics_features(df: pd.DataFrame, moisture_fill: float) -> np.ndarray:
    base = _make_base_features(df, moisture_fill)
    fd, m, m_miss, sl, wt, dist = [base[:, i] for i in range(6)]
    sl_pos = np.maximum(0.0, sl)
    wt_pos = np.maximum(0.0, wt)
    fuel_dry = fd * np.maximum(0.0, 1.0 - m)
    is_diag = (dist > 120.0).astype(np.float64)
    return np.column_stack([fd, m, m_miss, sl, wt, dist, sl_pos, wt_pos, fuel_dry, is_diag])


def _build_estimator(name: str, seed: int = 2026) -> Any:
    if name == "logistic_linear":
        return Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=1.0, max_iter=1000, random_state=seed))])
    if name == "logistic_physics":
        return Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=1.0, max_iter=1000, random_state=seed))])
    if name == "hist_gbdt":
        return HistGradientBoostingClassifier(
            max_depth=4,
            learning_rate=0.05,
            max_iter=160,
            min_samples_leaf=40,
            l2_regularization=1.0,
            random_state=seed,
        )
    if name == "xgboost":
        import xgboost as xgb

        return xgb.XGBClassifier(
            n_estimators=160,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.9,
            reg_lambda=2.0,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=1,
        )
    raise ValueError(f"Unknown transition model: {name!r}")


@dataclass
class TransitionModelArtifact:
    """Self-contained fitted transition model + vectorized 8-neighbor grid predictor."""

    model_name: str
    feature_mode: str  # "base" | "physics"
    moisture_fill: float
    estimator: Any
    coefficients: dict[str, float] | None
    oof_metrics: dict[str, float]

    def predict_probs_flat(self, X_df: pd.DataFrame) -> np.ndarray:
        X = (
            _make_physics_features(X_df, self.moisture_fill)
            if self.feature_mode == "physics"
            else _make_base_features(X_df, self.moisture_fill)
        )
        return np.clip(self.estimator.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)

    def predict_edge_matrix(
        self,
        terrain: TerrainGrid,
        u_grid: np.ndarray,
        v_grid: np.ndarray,
    ) -> np.ndarray:
        """Compute `(8, 64, 64)` ignition probability from neighbor k -> target (r, c)."""
        fd = terrain.fuel_density
        fm = terrain.fuel_moisture
        fm_miss = terrain.fuel_moisture_missing.astype(np.float64)
        flat_n = GRID_H * GRID_W
        # Broadcast target-cell static arrays across all 8 incoming directions.
        fd_b = np.broadcast_to(fd, (8, GRID_H, GRID_W)).ravel()
        fm_b = np.broadcast_to(fm, (8, GRID_H, GRID_W)).ravel()
        fmm_b = np.broadcast_to(fm_miss, (8, GRID_H, GRID_W)).ravel()
        sl_b = terrain.dir_slope_deg.ravel()
        dist_b = np.repeat(terrain.distance_m, flat_n)
        # Wind toward target projected along unit vector src -> target.
        wt = (
            terrain.unit_u[:, None, None] * u_grid[None, :, :]
            + terrain.unit_v[:, None, None] * v_grid[None, :, :]
        )
        wt_b = wt.ravel()

        if self.feature_mode == "physics":
            X = np.column_stack(
                [
                    fd_b,
                    fm_b,
                    fmm_b,
                    sl_b,
                    wt_b,
                    dist_b,
                    np.maximum(0.0, sl_b),
                    np.maximum(0.0, wt_b),
                    fd_b * np.maximum(0.0, 1.0 - fm_b),
                    (dist_b > 120.0).astype(np.float64),
                ]
            )
        else:
            X = np.column_stack([fd_b, fm_b, fmm_b, sl_b, wt_b, dist_b])

        probs = self.estimator.predict_proba(X)[:, 1].reshape(8, GRID_H, GRID_W)
        probs = np.clip(probs, 0.0, 1.0)
        # Enforce hard non-burnable / out-of-bounds mask.
        probs = np.where(terrain.src_valid_mask, probs, 0.0)
        return probs

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: Path) -> "TransitionModelArtifact":
        with path.open("rb") as f:
            return pickle.load(f)


def train_and_select_transition_model(
    df: pd.DataFrame,
    *,
    n_splits: int = 5,
    seed: int = 2026,
) -> tuple[TransitionModelArtifact, dict[str, dict[str, float]]]:
    """Compare candidate models with strict GroupKFold by `scenario_id` (zero row-wise leakage)."""
    from .evaluation import binary_metrics

    y = df["ignited_next_step"].values.astype(int)
    groups = df["scenario_id"].values
    gkf = GroupKFold(n_splits=n_splits)

    candidates = [
        ("logistic_linear", "base"),
        ("logistic_physics", "physics"),
        ("hist_gbdt", "physics"),
    ]
    try:
        import xgboost  # noqa: F401

        candidates.append(("xgboost", "physics"))
    except ImportError:
        pass

    results: dict[str, dict[str, float]] = {}
    best_name = ""
    best_mode = ""
    best_logloss = float("inf")

    for name, fmode in candidates:
        oof = np.zeros(len(df), dtype=np.float64)
        for tr_idx, va_idx in gkf.split(df, y, groups):
            tr_df, va_df = df.iloc[tr_idx], df.iloc[va_idx]
            m_fill = float(np.nanmedian(tr_df["moisture"].values))
            X_tr = _make_physics_features(tr_df, m_fill) if fmode == "physics" else _make_base_features(tr_df, m_fill)
            X_va = _make_physics_features(va_df, m_fill) if fmode == "physics" else _make_base_features(va_df, m_fill)
            est = _build_estimator(name, seed=seed)
            est.fit(X_tr, y[tr_idx])
            oof[va_idx] = np.clip(est.predict_proba(X_va)[:, 1], 1e-6, 1.0 - 1e-6)
        m = binary_metrics(y, oof, threshold=0.5)
        results[name] = {k: float(v) for k, v in m.items() if v is not None}
        if m["log_loss"] < best_logloss:
            best_logloss = m["log_loss"]
            best_name = name
            best_mode = fmode

    # Refit selected model on all historical training scenarios (zero CAL01/BLIND access!).
    full_m_fill = float(np.nanmedian(df["moisture"].values))
    X_full = _make_physics_features(df, full_m_fill) if best_mode == "physics" else _make_base_features(df, full_m_fill)
    best_est = _build_estimator(best_name, seed=seed)
    best_est.fit(X_full, y)

    coeffs = None
    if best_name.startswith("logistic"):
        feat_names = (
            ["fuel_density", "moisture", "moisture_missing", "slope_deg", "wind_toward_target_ms", "distance_m"]
            if best_mode == "base"
            else [
                "fuel_density",
                "moisture",
                "moisture_missing",
                "slope_deg",
                "wind_toward_target_ms",
                "distance_m",
                "slope_pos",
                "wind_pos",
                "fuel_x_dryness",
                "is_diagonal",
            ]
        )
        scaler = best_est.named_steps["scaler"]
        clf = best_est.named_steps["clf"]
        # Convert standardized weights back to raw-scale coefficients for interpretability.
        raw_w = clf.coef_[0] / scaler.scale_
        raw_b = float(clf.intercept_[0] - np.sum(clf.coef_[0] * scaler.mean_ / scaler.scale_))
        coeffs = {"intercept": raw_b, **{n: float(w) for n, w in zip(feat_names, raw_w)}}

    artifact = TransitionModelArtifact(
        model_name=best_name,
        feature_mode=best_mode,
        moisture_fill=full_m_fill,
        estimator=best_est,
        coefficients=coeffs,
        oof_metrics=results[best_name],
    )
    return artifact, results
