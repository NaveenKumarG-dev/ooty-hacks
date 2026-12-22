"""Paired stochastic trajectory ensemble generating strictly consistent 30-min and 60-min forecasts.

Guarantees:
    0 <= burning_now <= affected_now <= 1
    0 <= new_affected_3 <= new_affected_6 <= 1
    new_affected_6 + affected_now <= 1
    all probabilities == 0.0 on non-burnable rock cells.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .assimilation import AssimilationResult
from .config import GRID_H, GRID_W, HORIZON_1, HORIZON_2, NEIGHBORS_8
from .evaluation import binary_entropy
from .terrain import TerrainGrid
from .transition_model import TransitionModelArtifact


@dataclass
class BlackoutForecast:
    """Complete cell-level probabilities, uncertainty, and diagnostics for one checkpoint."""

    scenario_id: str
    cutoff_step: int
    burning_now: np.ndarray  # (64, 64)
    affected_now: np.ndarray  # (64, 64)
    new_affected_3: np.ndarray  # (64, 64)
    new_affected_6: np.ndarray  # (64, 64)
    uncertainty_affected_std: np.ndarray  # (64, 64)
    uncertainty_new6_std: np.ndarray  # (64, 64)
    entropy_affected: np.ndarray  # (64, 64)
    entropy_new6: np.ndarray  # (64, 64)
    sampled_trajectories_count: int
    diagnostics: dict[str, Any]


def _step_ensemble_noisy_or(
    ages: np.ndarray,
    edge_probs: np.ndarray,
    burn_duration: int,
    burnable: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Vectorized 8-neighbor noisy-OR step for an ensemble `ages` of shape `(M, 64, 64)`."""
    M = ages.shape[0]
    burning = (ages >= 1) & (ages <= burn_duration)
    unaffected = (ages == 0) & burnable[None, :, :]
    log_not = np.zeros((M, GRID_H, GRID_W), dtype=np.float64)
    for k in range(8):
        dr, dc = NEIGHBORS_8[k][0], NEIGHBORS_8[k][1]
        r_dst_lo, r_dst_hi = max(0, dr), min(GRID_H, GRID_H + dr)
        c_dst_lo, c_dst_hi = max(0, dc), min(GRID_W, GRID_W + dc)
        r_src_lo, r_src_hi = r_dst_lo - dr, r_dst_hi - dr
        c_src_lo, c_src_hi = c_dst_lo - dc, c_dst_hi - dc
        nb_b = burning[:, r_src_lo:r_src_hi, c_src_lo:c_src_hi]
        pe = edge_probs[:, k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] if edge_probs.ndim == 4 else edge_probs[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi][None, :, :]
        term = np.where(nb_b, np.clip(1.0 - pe, 1e-12, 1.0), 1.0)
        log_not[:, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] += np.log(term)
    p_ign = np.where(unaffected, 1.0 - np.exp(log_not), 0.0)
    new_ign = unaffected & (rng.random((M, GRID_H, GRID_W)) < p_ign)

    next_ages = ages.copy()
    # Advance existing burning/cooled ages.
    active_or_cooled = ages >= 1
    next_ages[active_or_cooled] = np.minimum(ages[active_or_cooled] + 1, burn_duration + 1)
    next_ages[new_ign] = 1
    return next_ages


def generate_paired_forecast(
    assim: AssimilationResult,
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    *,
    n_ensemble: int = 128,
    use_uncertainty: bool = True,
    rate_scale: float = 1.0,
    seed: int = 2026,
) -> BlackoutForecast:
    """Draw `M` paired cutoff states from posterior `B[cutoff]` and roll forward 6 steps."""
    D = assim.burn_duration
    n_states = D + 2
    M = int(max(16, n_ensemble)) if use_uncertainty else 16
    rng = np.random.default_rng(seed + assim.cutoff_step * 97 + (1 if assim.scenario_id == "BLIND01" else 2 if assim.scenario_id == "BLIND02" else 0))

    # Draw paired initial age states from categorical posterior at each cell.
    cdf = np.cumsum(assim.state_probs, axis=0)
    cdf[-1] = 1.0
    u = rng.random((M, GRID_H, GRID_W))
    ages = np.zeros((M, GRID_H, GRID_W), dtype=np.int16)
    for st in range(1, n_states):
        ages += (u >= cdf[st - 1][None, :, :]).astype(np.int16)
    ages[:, ~terrain.burnable] = 0

    affected_0 = ages >= 1
    burning_0 = (ages >= 1) & (ages <= D)

    # Weather perturbations per trajectory (propagating wind reconstruction & forecast uncertainty).
    if use_uncertainty:
        # Group into 8 weather strata for speed while capturing vector spread cleanly.
        n_w = min(8, M)
        # Recompute edge matrices for each weather stratum at each horizon step.
        stratum_idx = np.arange(M) % n_w
        du = rng.normal(0.0, 1.0, size=n_w)
        dv = rng.normal(0.0, 1.0, size=n_w)
        rs_w = np.clip(rng.normal(1.0, 0.12, size=n_w), 0.70, 1.35)
    else:
        n_w = 1
        stratum_idx = np.zeros(M, dtype=int)
        du = np.zeros(1)
        dv = np.zeros(1)
        rs_w = np.ones(1)

    cur_ages = ages.copy()
    affected_3 = None
    affected_6 = None

    for h in range(1, HORIZON_2 + 1):
        wf = assim.weather.forecast[assim.cutoff_step + h]
        sigma = wf.sigma_uv_ms if use_uncertainty else 0.0
        # Build (n_w, 8, 64, 64) edge matrices.
        ep_list = []
        for wi in range(n_w):
            ug = wf.u_grid + du[wi] * sigma
            vg = wf.v_grid + dv[wi] * sigma
            ep_w = transition_model.predict_edge_matrix(terrain, ug, vg) * (rate_scale * rs_w[wi])
            ep_list.append(np.clip(ep_w, 0.0, 0.999999))
        ep_stack = np.stack(ep_list, axis=0)
        # Advance each stratum batch!
        next_ages = np.empty_like(cur_ages)
        for wi in range(n_w):
            mask_m = stratum_idx == wi
            next_ages[mask_m] = _step_ensemble_noisy_or(cur_ages[mask_m], ep_stack[wi], D, terrain.burnable, rng)
        cur_ages = next_ages
        if h == HORIZON_1:
            affected_3 = cur_ages >= 1
        if h == HORIZON_2:
            affected_6 = cur_ages >= 1

    assert affected_3 is not None and affected_6 is not None
    new_3_m = (~affected_0) & affected_3
    new_6_m = (~affected_0) & affected_6

    p_burn = burning_0.mean(axis=0)
    p_aff = affected_0.mean(axis=0)
    p_new3 = new_3_m.mean(axis=0)
    p_new6 = new_6_m.mean(axis=0)

    # Hard structural invariants (numerical floating-point safety).
    p_burn = np.where(terrain.burnable, np.clip(p_burn, 0.0, 1.0), 0.0)
    p_aff = np.where(terrain.burnable, np.clip(np.maximum(p_aff, p_burn), 0.0, 1.0), 0.0)
    p_new3 = np.where(terrain.burnable, np.clip(p_new3, 0.0, 1.0 - p_aff), 0.0)
    p_new6 = np.where(terrain.burnable, np.clip(np.maximum(p_new6, p_new3), 0.0, 1.0 - p_aff), 0.0)

    return BlackoutForecast(
        scenario_id=assim.scenario_id,
        cutoff_step=assim.cutoff_step,
        burning_now=p_burn,
        affected_now=p_aff,
        new_affected_3=p_new3,
        new_affected_6=p_new6,
        uncertainty_affected_std=affected_0.std(axis=0),
        uncertainty_new6_std=new_6_m.std(axis=0),
        entropy_affected=binary_entropy(p_aff),
        entropy_new6=binary_entropy(p_new6),
        sampled_trajectories_count=M,
        diagnostics={
            "n_ensemble": M,
            "n_weather_strata": n_w,
            "use_uncertainty": use_uncertainty,
            "burn_duration": D,
            "rate_scale": rate_scale,
            "expected_burning_cells": float(p_burn.sum()),
            "expected_affected_cells": float(p_aff.sum()),
            "expected_new3_cells": float(p_new3.sum()),
            "expected_new6_cells": float(p_new6.sum()),
        },
    )
