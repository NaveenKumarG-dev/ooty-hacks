"""Versioned, backward-compatible offline inference adapter for Phase 6.1 learned PREVENT.

Design guarantees:
- Strictly separate from frozen `within_grid_rank_v1` (never alters existing default).
- CPU-only deterministic offline inference.
- Explicitly sets `ignition_probability = None` (conditional event susceptibility != unconditional ignition).
- Reports per-cell feature-range OOD fraction and uncertainty flags so unsupported inputs
  are never presented as high-confidence predictions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import expit
from scipy.stats import rankdata

from fireline.prevent.features import CORE_FEATURES, compute_core_features


@dataclass(frozen=True)
class LearnedSusceptibility:
    model_id: str
    relative_percentile: np.ndarray  # [0, 100] within-grid midrank (compatible with within_grid_rank_v1)
    conditional_score: np.ndarray  # [0, 1] conditional burn susceptibility inside active-fire cubes
    raw_logit: np.ndarray  # unbounded raw model margin
    valid: np.ndarray  # bool mask of eligible burnable cells
    ood_feature_fraction: np.ndarray  # [0, 1] fraction of features outside [p01, p99] training envelope
    ood_flag: np.ndarray  # bool where ood_feature_fraction >= 0.15
    ignition_probability: None = None  # ALWAYS None — PyroStack cannot support unconditional ignition
    score_semantics: str = (
        "Conditional relative/calibrated burn susceptibility within active-fire event cubes "
        "(NOT unconditional ignition probability)."
    )
    risk_class: np.ndarray | None = None
    uncertainty_note: str = ""


class LearnedPreventModel:
    """Offline CPU loader for frozen Phase 6.1 PREVENT models (lightgbm, xgboost, logistic, torch)."""

    def __init__(self, model_dir: str | Path) -> None:
        self.root = Path(model_dir)
        spec_path = self.root / "model_spec.json"
        if not spec_path.is_file():
            raise FileNotFoundError(f"Missing model_spec.json in {self.root}")
        self.spec: dict[str, Any] = json.loads(spec_path.read_text(encoding="utf-8"))
        self.model_id: str = str(self.spec["model_id"])
        self.kind: str = str(self.spec["kind"])
        self.features: list[str] = list(self.spec["features"])
        self.calibration: list[float] = list(self.spec.get("calibration_ab", [1.0, 0.0]))
        if self.calibration[0] <= 0:
            raise ValueError(f"Non-monotone calibration slope {self.calibration[0]} rejected")
        self.scaler_mean = np.asarray(self.spec.get("scaler_mean", []), dtype=np.float64)
        self.scaler_std = np.asarray(self.spec.get("scaler_std", []), dtype=np.float64)
        self.q01 = np.asarray(self.spec["train_p01"], dtype=np.float64)
        self.q99 = np.asarray(self.spec["train_p99"], dtype=np.float64)
        self.fill_medians = np.asarray(self.spec["train_medians"], dtype=np.float64)
        self.incident_center: bool = bool(self.spec.get("incident_center", False))

        self._lgb = None
        self._xgb = None
        self._lr_coef = None
        self._lr_int = None
        self._torch_net = None

        artifact = self.root / self.spec["artifact_file"]
        if self.kind == "lightgbm":
            import lightgbm as lgb

            self._lgb = lgb.Booster(model_file=str(artifact))
        elif self.kind == "xgboost":
            import xgboost as xgb

            b = xgb.Booster()
            b.load_model(str(artifact))
            b.set_param({"nthread": 2, "device": "cpu"})
            self._xgb = b
        elif self.kind == "logistic":
            self._lr_coef = np.asarray(self.spec["coef"], dtype=np.float64)
            self._lr_int = float(self.spec["intercept"])
        elif self.kind in ("dilated_net", "unet"):
            import torch
            from fireline.prevent.spatial_net import PreventDilatedNet, PreventUNet

            torch.set_num_threads(2)
            net_cls = PreventDilatedNet if self.kind == "dilated_net" else PreventUNet
            net = net_cls(in_channels=len(self.features), **self.spec.get("arch_kwargs", {}))
            state = torch.load(artifact, map_location="cpu", weights_only=True)
            net.load_state_dict(state)
            net.eval()
            self._torch_net = net
        else:
            raise ValueError(f"Unsupported model kind: {self.kind!r}")

    def _compute_ood(self, x_2d: np.ndarray) -> np.ndarray:
        """Per-row fraction of finite features outside the training [p01, p99] envelope."""
        finite = np.isfinite(x_2d)
        outside = finite & ((x_2d < self.q01[None, :]) | (x_2d > self.q99[None, :]))
        denom = np.maximum(finite.sum(axis=1), 1)
        return (outside.sum(axis=1) / denom).astype(np.float32)

    def predict_matrix(self, x_2d: np.ndarray, *, calibrated: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Score a `(N, F)` feature matrix matching `self.features`. Returns `(logit, prob, ood_frac)`."""
        x = np.asarray(x_2d, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.features):
            raise ValueError(f"Expected (N, {len(self.features)}) matrix, got {x.shape}")
        if self.incident_center:
            mu = np.nanmean(x, axis=0)
            mu = np.where(np.isfinite(mu), mu, 0.0)
            x = x - mu[None, :]
        ood = self._compute_ood(x)
        if self.kind == "lightgbm":
            # LightGBM handles NaN natively
            z = self._lgb.predict(x.astype(np.float32), raw_score=True, num_threads=2)
        elif self.kind == "xgboost":
            z = self._xgb.inplace_predict(x.astype(np.float32), predict_type="margin")
        elif self.kind == "logistic":
            xf = np.where(np.isfinite(x), x, self.fill_medians[None, :])
            xs = (xf - self.scaler_mean[None, :]) / np.maximum(self.scaler_std[None, :], 1e-8)
            z = xs @ self._lr_coef + self._lr_int
        else:
            raise ValueError("Spatial neural model requires predict_grid()")
        z = np.asarray(z, dtype=np.float64)
        a, b = self.calibration if calibrated else (1.0, 0.0)
        p = expit(a * z + b)
        return z.astype(np.float32), p.astype(np.float32), ood

    def predict_grid(
        self,
        *,
        fuel_model_40: np.ndarray,
        elevation_m: np.ndarray,
        slope_deg: np.ndarray,
        aspect_deg: np.ndarray,
        wind_speed_ms: np.ndarray,
        wind_dir_from_deg: np.ndarray,
        dead_fm_1h_pct: np.ndarray,
        dead_fm_10h_pct: np.ndarray,
        dead_fm_100h_pct: np.ndarray,
        live_herb_fm_pct: np.ndarray,
        live_woody_fm_pct: np.ndarray,
        temperature_c: np.ndarray,
        dewpoint_c: np.ndarray | None = None,
        surface_pressure_hpa: np.ndarray | None = None,
        precip_24h_mm: np.ndarray | None = None,
        canopy_cover_pct: np.ndarray | None = None,
        day_of_year: int = 180,
        valid_mask: np.ndarray | None = None,
        resolution_m: float = 100.0,
        calibrated: bool = True,
    ) -> LearnedSusceptibility:
        """Predict susceptibility on a 2D canonical grid (e.g. 64 x 64 @ 100 m)."""
        missing_req = [k for k in self.features if k not in CORE_FEATURES]
        if missing_req:
            raise ValueError(
                f"Model {self.model_id} requires extended sub-grid features unavailable on 100 m grids: {missing_req}"
            )
        feats, ok, _ = compute_core_features(
            fuel_model_40=fuel_model_40,
            elevation_m=elevation_m,
            slope_deg=slope_deg,
            aspect_deg=aspect_deg,
            wind_speed_ms=wind_speed_ms,
            wind_dir_from_deg=wind_dir_from_deg,
            dead_fm_1h_pct=dead_fm_1h_pct,
            dead_fm_10h_pct=dead_fm_10h_pct,
            dead_fm_100h_pct=dead_fm_100h_pct,
            live_herb_fm_pct=live_herb_fm_pct,
            live_woody_fm_pct=live_woody_fm_pct,
            temperature_c=temperature_c,
            dewpoint_c=dewpoint_c,
            surface_pressure_hpa=surface_pressure_hpa,
            precip_24h_mm=precip_24h_mm,
            canopy_cover_pct=canopy_cover_pct,
            day_of_year=day_of_year,
            domain_valid_mask=valid_mask,
            resolution_m=resolution_m,
        )
        shape = ok.shape
        if ok.sum() < 2:
            raise ValueError("Need at least two valid burnable cells")

        stack = np.stack([feats[k] for k in self.features], axis=0)  # (F, H, W)
        raw_logit = np.full(shape, np.nan, dtype=np.float32)
        cond_prob = np.full(shape, np.nan, dtype=np.float32)
        ood_grid = np.full(shape, np.nan, dtype=np.float32)

        if self.kind in ("dilated_net", "unet"):
            import torch

            x_chw = stack.astype(np.float64)
            x_flat = x_chw.reshape(len(self.features), -1).T
            ood_flat = self._compute_ood(x_flat)
            xf = np.where(np.isfinite(x_chw), x_chw, self.fill_medians[:, None, None])
            xs = (xf - self.scaler_mean[:, None, None]) / np.maximum(self.scaler_std[:, None, None], 1e-8)
            xs = np.clip(xs, -8.0, 8.0).astype(np.float32)
            with torch.no_grad():
                z_all = self._torch_net(torch.from_numpy(xs[None])).numpy()[0]
            a, b = self.calibration if calibrated else (1.0, 0.0)
            raw_logit[ok] = z_all[ok].astype(np.float32)
            cond_prob[ok] = expit(a * z_all[ok] + b).astype(np.float32)
            ood_grid[ok] = ood_flat.reshape(shape)[ok]
        else:
            x_valid = stack[:, ok].T
            z_v, p_v, ood_v = self.predict_matrix(x_valid, calibrated=calibrated)
            raw_logit[ok] = z_v
            cond_prob[ok] = p_v
            ood_grid[ok] = ood_v

        rel_pct = np.full(shape, np.nan, dtype=np.float32)
        rel_pct[ok] = (100.0 * (rankdata(raw_logit[ok]) - 0.5) / ok.sum()).astype(np.float32)
        ood_flag = ok & (ood_grid >= 0.15)
        bands = np.where(ok, np.digitize(rel_pct, [20, 40, 60, 80]) + 1, 0).astype(np.int32)
        n_ood = int(ood_flag.sum())
        note = (
            f"{n_ood}/{int(ok.sum())} valid cells ({100.0*n_ood/ok.sum():.1f}%) have >=15% features "
            f"outside the training [p01, p99] envelope."
        )
        return LearnedSusceptibility(
            model_id=self.model_id,
            relative_percentile=rel_pct,
            conditional_score=cond_prob,
            raw_logit=raw_logit,
            valid=ok,
            ood_feature_fraction=ood_grid,
            ood_flag=ood_flag,
            ignition_probability=None,
            risk_class=bands,
            uncertainty_note=note,
        )


def select_prevent_model(
    *,
    model_id: str = "within_grid_rank_v1",
    model_dir: str | Path | None = None,
    **grid_kwargs: Any,
) -> dict[str, Any]:
    """Explicit backward-compatible selector preserving `within_grid_rank_v1` as default."""
    if model_id == "within_grid_rank_v1":
        from fireline.predictive.prevent import environmental_vulnerability

        vuln = environmental_vulnerability(
            fuel_model_40=grid_kwargs["fuel_model_40"],
            slope_deg=grid_kwargs["slope_deg"],
            dead_fm_1h_pct=grid_kwargs["dead_fm_1h_pct"],
            wind_speed_ms=grid_kwargs["wind_speed_ms"],
            temperature_c=grid_kwargs["temperature_c"],
            precipitation_24h_mm=grid_kwargs.get("precipitation_24h_mm", grid_kwargs.get("precip_24h_mm")),
            valid_mask=grid_kwargs.get("valid_mask"),
        )
        return {
            "model_id": vuln.model,
            "relative_percentile": vuln.relative_percentile,
            "valid_mask": vuln.valid,
            "factor_percentiles": vuln.factor_percentiles,
            "sensitivity_points": vuln.sensitivity_points,
            "ignition_probability": None,
            "conditional_score": None,
            "ood_feature_fraction": None,
            "ood_flag": None,
        }
    if model_dir is None:
        raise ValueError(f"model_dir is required for learned model_id={model_id!r}")
    learner = LearnedPreventModel(model_dir)
    res = learner.predict_grid(**grid_kwargs)
    return {
        "model_id": res.model_id,
        "relative_percentile": res.relative_percentile,
        "valid_mask": res.valid,
        "factor_percentiles": None,
        "sensitivity_points": None,
        "ignition_probability": None,
        "conditional_score": res.conditional_score,
        "raw_logit": res.raw_logit,
        "ood_feature_fraction": res.ood_feature_fraction,
        "ood_flag": res.ood_flag,
        "risk_class": res.risk_class,
        "score_semantics": res.score_semantics,
        "uncertainty_note": res.uncertainty_note,
    }
