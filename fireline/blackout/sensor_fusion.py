"""CAL01-calibrated multi-source thermal sensor reliability and robust observation likelihoods.

Models P(thermal_norm | state in {unaffected, burning, cooled}, source_id) using
Laplace-smoothed histogram densities mixed with a uniform outlier component:
    L_robust(y | c, s) = r_eff * L_hist(y | c, s) + (1 - r_eff) * 1.0
where r_eff accounts for empirical source reliability and packet quality_hint.
"""

from __future__ import annotations

import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import SOURCES

STATE_UNAFFECTED = 0
STATE_BURNING = 1
STATE_COOLED = 2
N_BINS = 10


@dataclass
class SensorLikelihoodModel:
    """Per-source smoothed likelihood tables and reliability weights fitted on CAL01 only."""

    n_bins: int
    bin_edges: np.ndarray  # (n_bins + 1,) on [0, 1]
    densities: dict[str, np.ndarray]  # source -> (3, n_bins) normalized PDF density
    source_reliability: dict[str, float]  # empirical r_source in [0.2, 0.95]
    source_diagnostics: dict[str, dict[str, Any]]

    def log_likelihood_single(
        self,
        source_id: str,
        y: float,
        quality_hint: float,
        *,
        use_reliability: bool = True,
        conflict_flag: bool = False,
        obs_weight: float = 1.0,
    ) -> np.ndarray:
        """Return weighted log-likelihood vector [ll_unaffected, ll_burning, ll_cooled]."""
        if not np.isfinite(y) or y < 0.0 or y > 1.0:
            return np.zeros(3, dtype=np.float64)
        b = int(np.clip(np.searchsorted(self.bin_edges, y, side="right") - 1, 0, self.n_bins - 1))
        if source_id not in self.densities:
            # Generic weakly informative fallback for unknown source.
            l_nom = np.array([1.2 if y < 0.4 else 0.5, 0.4 if y < 0.4 else 1.8, 1.0], dtype=np.float64)
            r_eff = 0.5
        else:
            l_nom = self.densities[source_id][:, b]
            if use_reliability:
                r_base = self.source_reliability[source_id]
                q = float(np.clip(quality_hint, 0.0, 1.0))
                r_eff = float(np.clip(r_base * (0.45 + 0.55 * q), 0.15, 0.95))
                if conflict_flag:
                    r_eff *= 0.65
            else:
                r_eff = 0.90
        # Robust mixture with Uniform(0, 1) outlier density = 1.0.
        l_rob = np.clip(r_eff * l_nom + (1.0 - r_eff) * 1.0, 1e-6, 1e6)
        return obs_weight * np.log(l_rob)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: Path) -> "SensorLikelihoodModel":
        with path.open("rb") as f:
            return pickle.load(f)


def fit_sensor_model_on_cal01(
    cal_thermal: pd.DataFrame,
    cal_truth: pd.DataFrame,
    *,
    n_bins: int = N_BINS,
    alpha_smooth: float = 1.5,
    exclude_cutoff: int | None = None,
) -> SensorLikelihoodModel:
    """Fit source-specific thermal PDFs strictly on CAL01 exact matches.

    `exclude_cutoff` enables Leave-One-Checkpoint-Out evaluation without label leakage.
    """
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bin_w = 1.0 / n_bins

    truth = cal_truth.copy()
    if exclude_cutoff is not None:
        truth = truth[truth["cutoff_step"] != exclude_cutoff]

    tok = cal_thermal[cal_thermal["is_valid"]].copy()
    merged = tok.merge(
        truth[["cutoff_step", "cell_id", "burning_now", "affected_now"]],
        left_on=["event_step", "cell_id"],
        right_on=["cutoff_step", "cell_id"],
        how="inner",
    )
    merged["state"] = np.where(
        merged["burning_now"] == 1,
        STATE_BURNING,
        np.where(merged["affected_now"] == 1, STATE_COOLED, STATE_UNAFFECTED),
    )

    densities: dict[str, np.ndarray] = {}
    reliability: dict[str, float] = {}
    diagnostics: dict[str, dict[str, Any]] = {}

    for src in SOURCES:
        sub = merged[merged["source_id"] == src]
        raw_src = cal_thermal[cal_thermal["source_id"] == src]
        pdf = np.zeros((3, n_bins), dtype=np.float64)
        for st in (STATE_UNAFFECTED, STATE_BURNING, STATE_COOLED):
            vals = sub.loc[sub["state"] == st, "thermal_norm"].values
            counts, _ = np.histogram(vals, bins=edges)
            probs = (counts + alpha_smooth) / (float(counts.sum()) + alpha_smooth * n_bins)
            pdf[st] = probs / bin_w  # density so Uniform(0,1) has density 1.0!
        densities[src] = pdf

        # Empirical reliability: valid fraction * balanced discrimination sharpness (burning vs unaffected).
        valid_frac = float(raw_src["is_valid"].mean()) if len(raw_src) else 0.0
        b_vals = sub.loc[sub["state"] == STATE_BURNING, "thermal_norm"].values
        u_vals = sub.loc[sub["state"] == STATE_UNAFFECTED, "thermal_norm"].values
        c_vals = sub.loc[sub["state"] == STATE_COOLED, "thermal_norm"].values
        # Empirical separation score (probability burning > median 0.5 minus false-alarm > 0.5 on unburned).
        tpr = float((b_vals >= 0.5).mean()) if len(b_vals) else 0.7
        fpr = float((u_vals >= 0.5).mean()) if len(u_vals) else 0.15
        youden = max(0.05, min(0.95, tpr - fpr))
        r_est = float(np.clip(valid_frac * (0.45 + 0.50 * youden), 0.35, 0.90))
        reliability[src] = r_est

        diagnostics[src] = {
            "total_packets_cal01": int(len(raw_src)),
            "valid_fraction": valid_frac,
            "missing_count": int(raw_src["is_missing"].sum()),
            "sentinel_count": int(raw_src["is_sentinel"].sum()),
            "oob_count": int(raw_src["is_out_of_bounds"].sum()),
            "conflict_fraction": float(raw_src["conflict_flag"].mean()) if len(raw_src) else 0.0,
            "delay_median": float(raw_src["delay_steps"].median()) if len(raw_src) else 0.0,
            "delay_p95": float(raw_src["delay_steps"].quantile(0.95)) if len(raw_src) else 0.0,
            "matched_truth_samples": int(len(sub)),
            "burning_tpr_at_0.5": tpr,
            "unburned_fpr_at_0.5": fpr,
            "cooled_gt_0.5_rate": float((c_vals >= 0.5).mean()) if len(c_vals) else 0.0,
            "reliability_weight": r_est,
        }

    return SensorLikelihoodModel(
        n_bins=n_bins,
        bin_edges=edges,
        densities=densities,
        source_reliability=reliability,
        source_diagnostics=diagnostics,
    )
