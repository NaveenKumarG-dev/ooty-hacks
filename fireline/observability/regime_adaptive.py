"""Dimensionally consistent multi-regime Bayesian wildfire state filtering & forecasting.

Zero BLACKOUT data or tuning used anywhere in this module:
- Physical regimes span standard documented surface wildfire spread velocities (m/min),
  inspired by Rothermel (1972) / Scott & Burgan (2005) broad fuel-class ranges:
  slow backing (~1 m/min) through rapid wind-driven grass/shrub (~15 m/min).
- Uses continuous-time hazard conversion:
      h_ij = v_ij [m/min] / d_ij [m]    [min^-1]
      p_ij(dt) = 1 - exp(-h_ij * dt)
  ensuring exact dimensional consistency across cell sizes and time steps.
- Causal Bayesian regime weights `w_{m,t}` update in log-space solely from incoming
  causal observations via predictive marginal likelihoods with Hamilton-style forgetting
  (`mix_floor`) so the filter tracks abrupt regime shifts without collapsing permanently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .packet_store import AvailableSnapshot
from .reconstruction import (
    GeneralizedForecast,
    GenericSensorModel,
    GenericTerrain,
    NEIGHBORS_8,
    _binary_entropy,
    _shift_burn,
    _step_ens,
)
from .weather_recon import GenericWeatherTimeline, reconstruct_vector_weather


def hazard_to_prob(hazard_per_min: np.ndarray | float, dt_min: float) -> np.ndarray | float:
    """Dimensionally consistent continuous-time conversion: p(dt) = 1 - exp(-h * dt)."""
    if dt_min < 0:
        raise ValueError("dt_min must be non-negative")
    h = np.maximum(hazard_per_min, 0.0)
    return 1.0 - np.exp(-h * float(dt_min))


def logsumexp_1d(log_vals: np.ndarray) -> float:
    """Overflow/underflow-safe log-sum-exp for a 1D finite array."""
    arr = np.asarray(log_vals, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("logsumexp_1d requires non-empty input")
    mx = float(np.max(arr))
    if not np.isfinite(mx):
        return mx
    return mx + float(np.log(np.sum(np.exp(arr - mx))))


def normalize_log_weights(log_w: np.ndarray) -> np.ndarray:
    """Convert unnormalized log-weights to normalized probabilities summing to 1.0 via log-sum-exp."""
    arr = np.asarray(log_w, dtype=np.float64)
    lse = logsumexp_1d(arr)
    w = np.exp(arr - lse)
    w = np.where(np.isfinite(w) & (w >= 0.0), w, 0.0)
    s = float(w.sum())
    if s <= 0.0 or not np.isfinite(s):
        return np.full(arr.shape, 1.0 / arr.size, dtype=np.float64)
    return w / s


def build_regime_transition_matrix(
    n_regimes: int,
    transition_mode: str = "mix_floor",
    *,
    mix_floor: float = 0.04,
    p_stay: float = 0.92,
) -> np.ndarray:
    """Construct row-stochastic transition matrix `T` (`T[j, m] = P(m_t | j_{t-1})`)."""
    M = int(n_regimes)
    if M <= 0:
        raise ValueError("n_regimes must be positive")
    if M == 1 or transition_mode == "fixed_identity":
        return np.eye(M, dtype=np.float64)
    if transition_mode == "mix_floor":
        mf = float(np.clip(mix_floor, 0.0, 1.0))
        return (1.0 - mf) * np.eye(M, dtype=np.float64) + (mf / M) * np.ones((M, M), dtype=np.float64)
    ps = float(np.clip(p_stay, 0.0, 1.0))
    if transition_mode == "persistent_diag_markov":
        off = (1.0 - ps) / (M - 1)
        T = np.full((M, M), off, dtype=np.float64)
        np.fill_diagonal(T, ps)
        return T
    if transition_mode == "tridiagonal_markov":
        T = np.zeros((M, M), dtype=np.float64)
        for i in range(M):
            T[i, i] = ps
            nbrs = [j for j in (i - 1, i + 1) if 0 <= j < M]
            for j in nbrs:
                T[i, j] = (1.0 - ps) / len(nbrs)
        return T
    raise ValueError(f"Unknown transition_mode: {transition_mode!r}")


@dataclass(frozen=True)
class PhysicalRegime:
    """One physically parameterized surface spread regime (velocity in m/min)."""

    regime_id: str
    base_ros_m_per_min: float
    fuel_exp: float = 1.0
    moisture_coeff: float = 3.0
    slope_coeff: float = 1.2
    wind_coeff: float = 0.08
    burn_duration_steps: int = 6
    max_ros_m_per_min: float = 40.0

    def edge_probs(
        self,
        terrain: GenericTerrain,
        u_grid: np.ndarray,
        v_grid: np.ndarray,
        dt_min: float = 10.0,
    ) -> np.ndarray:
        """Compute directed 8-neighbor ignition probabilities via p(dt) = 1 - exp(-(v/d)*dt)."""
        H, W = terrain.shape
        out = np.zeros((8, H, W), dtype=np.float64)
        fuel_fac = np.where(terrain.burnable, np.clip(terrain.fuel_density, 0.05, 1.5) ** self.fuel_exp, 0.0)
        moist_fac = np.exp(-self.moisture_coeff * np.clip(terrain.fuel_moisture, 0.0, 1.0))
        base_v = self.base_ros_m_per_min * fuel_fac * moist_fac
        for k in range(8):
            w_toward = u_grid * terrain.unit_u[k] + v_grid * terrain.unit_v[k]
            tan_slp = np.clip(np.tan(np.deg2rad(np.clip(terrain.dir_slope_deg[k], -45.0, 45.0))), -0.6, 1.0)
            v = base_v * np.exp(self.slope_coeff * tan_slp + self.wind_coeff * np.clip(w_toward, -15.0, 25.0))
            v = np.clip(v, 0.0, self.max_ros_m_per_min)
            h = v / np.maximum(terrain.distance_m[k], 1.0)
            p = np.clip(hazard_to_prob(h, dt_min), 0.0, 0.999999)
            out[k] = np.where(terrain.burnable & terrain.src_valid_mask[k], p, 0.0)
        return out


# Broad, independently defined literature-scale surface wildfire regimes (NOT tuned on BLACKOUT!).
DEFAULT_PHYSICAL_REGIMES: tuple[PhysicalRegime, ...] = (
    PhysicalRegime("R1_slow", 1.0, moisture_coeff=3.0, wind_coeff=0.07, burn_duration_steps=6),
    PhysicalRegime("R2_low_mod", 2.5, moisture_coeff=2.8, wind_coeff=0.08, burn_duration_steps=6),
    PhysicalRegime("R3_moderate", 5.0, moisture_coeff=2.5, wind_coeff=0.09, burn_duration_steps=6),
    PhysicalRegime("R4_high", 9.0, moisture_coeff=2.2, wind_coeff=0.10, burn_duration_steps=6),
    PhysicalRegime("R5_rapid", 15.0, moisture_coeff=2.0, wind_coeff=0.11, burn_duration_steps=6),
)


@dataclass
class RegimeFilterOutput:
    scenario_id: str
    cutoff_step: int
    regimes: tuple[PhysicalRegime, ...]
    regime_weights: dict[str, float]
    weight_history: list[dict[str, float]]
    state_probs_mix: np.ndarray  # (D+2, H, W)
    per_regime_state_probs: list[np.ndarray]
    p_burning: np.ndarray
    p_affected: np.ndarray
    weather: GenericWeatherTimeline
    diagnostics: dict[str, Any]


@dataclass
class RegimeCheckpoint:
    """Exact resumable filter state guaranteeing zero double-counting of assimilated packets."""

    step: int
    beliefs: list[np.ndarray]
    weights: np.ndarray
    assimilated_packet_ids: frozenset[str]
    assimilated_semantic_keys: frozenset[tuple[str, int, int, int]]


def _group_step_observations(
    obs_list: list[tuple[str, int, int, float, float, bool, str]],
    sensor_model: GenericSensorModel,
    *,
    obs_weight: float = 1.0,
    evidence_grouping: str = "raw_sum",
    max_n_eff_cell: float = 2.0,
) -> tuple[dict[tuple[int, int], np.ndarray], int, int]:
    """Group step observations into per-cell LLR vectors with optional semantic dedup & correlation discounting.

    Returns `(cell_ll_map, n_packets_used, n_semantic_dups_dropped)`.
    """
    n_sem_dropped = 0
    if evidence_grouping != "raw_sum":
        # Keep highest-quality packet per unique (source_id, row, col) at this step (deterministic tie-break).
        best: dict[tuple[str, int, int], tuple[str, int, int, float, float, bool, str]] = {}
        for rec in obs_list:
            skey = (rec[0], rec[1], rec[2])
            if skey in best:
                n_sem_dropped += 1
                if rec[4] > best[skey][4] or (rec[4] == best[skey][4] and rec[6] < best[skey][6]):
                    best[skey] = rec
            else:
                best[skey] = rec
        work = list(best.values())
    else:
        work = obs_list

    per_cell_terms: dict[tuple[int, int], list[tuple[np.ndarray, float]]] = {}
    for src, r, c, y, q, cfl, _ in work:
        ll = sensor_model.log_likelihood_single(src, y, q, use_reliability=True, conflict_flag=cfl, obs_weight=obs_weight)
        r_base = sensor_model.known_reliability.get(src, sensor_model.r_unknown)
        w_s = float(np.clip(r_base * (0.45 + 0.55 * float(np.clip(q, 0.0, 1.0))), 0.15, 0.92))
        if cfl:
            w_s *= sensor_model.conflict_penalty
        per_cell_terms.setdefault((r, c), []).append((ll, w_s))

    cell_ll: dict[tuple[int, int], np.ndarray] = {}
    for rc, items in per_cell_terms.items():
        if evidence_grouping in ("raw_sum", "semantic_dedup_sum"):
            acc = np.zeros(3, dtype=np.float64)
            for ll, _ in items:
                acc += ll
            cell_ll[rc] = acc
        elif evidence_grouping == "reliability_grouped":
            ws = np.array([w for _, w in items], dtype=np.float64)
            w_sum = max(1e-12, float(ws.sum()))
            acc = np.zeros(3, dtype=np.float64)
            for (ll, w) in items:
                acc += (w / w_sum) * ll
            cell_ll[rc] = acc
        elif evidence_grouping == "kish_effective_grouped":
            ws = np.array([w for _, w in items], dtype=np.float64)
            w_sum = max(1e-12, float(ws.sum()))
            w_sq = max(1e-12, float(np.sum(ws * ws)))
            n_eff = min(float(max_n_eff_cell), (w_sum * w_sum) / w_sq)
            mean_ll = np.zeros(3, dtype=np.float64)
            for ll, w in items:
                mean_ll += (w / w_sum) * ll
            cell_ll[rc] = math.sqrt(n_eff) * mean_ll
        else:
            raise ValueError(f"Unknown evidence_grouping: {evidence_grouping!r}")
    return cell_ll, len(work), n_sem_dropped


def _compute_regime_weight_update(
    weights: np.ndarray,
    marg_ll: np.ndarray,
    n_cells: int,
    *,
    fusion_mode: str = "legacy_p91",
    transition_mode: str = "mix_floor",
    weight_temp: float = 0.08,
    mix_floor: float = 0.04,
    p_stay: float = 0.92,
    n_ref_cells: float = 25.0,
    step_ll_cap: float = 2.5,
) -> tuple[np.ndarray, float]:
    """Update regime weights causally using log-sum-exp normalization & documented evidence scaling.

    NOTE: Tempered modes (`B_tempered_sqrt_n`, `C_mean_ll_over_n`, `E_effective_n_weighted`,
    `F_bounded_huber_ll`) modify effective evidence strength `tau` and must be described as
    tempered / robust power-posterior scoring rather than exact Bayesian inference.
    """
    M_reg = len(weights)
    if M_reg <= 1:
        return np.ones(M_reg, dtype=np.float64), 0.0
    T = build_regime_transition_matrix(M_reg, transition_mode, mix_floor=mix_floor, p_stay=p_stay)
    w_prior = np.maximum(weights @ T, 1e-15)
    w_prior = w_prior / float(w_prior.sum())

    delta = marg_ll - float(np.max(marg_ll))
    if fusion_mode == "legacy_p91":
        scaled_delta = weight_temp * delta
    elif fusion_mode == "A_incremental_raw":
        scaled_delta = delta
    elif fusion_mode == "B_tempered_sqrt_n":
        tau = 1.0 / math.sqrt(max(1.0, float(n_cells)))
        scaled_delta = weight_temp * tau * delta
    elif fusion_mode == "C_mean_ll_over_n":
        tau = 1.0 / max(1.0, float(n_cells))
        scaled_delta = weight_temp * tau * delta
    elif fusion_mode == "D_reliability_grouped":
        scaled_delta = weight_temp * delta
    elif fusion_mode == "E_effective_n_weighted":
        tau = min(1.0, math.sqrt(float(n_ref_cells) / max(1.0, float(n_cells))))
        scaled_delta = weight_temp * tau * delta
    elif fusion_mode == "F_bounded_huber_ll":
        cap = max(1e-6, float(step_ll_cap))
        scaled_delta = cap * np.tanh((weight_temp * delta) / cap)
    else:
        raise ValueError(f"Unknown fusion_mode: {fusion_mode!r}")

    log_w = np.log(np.maximum(w_prior, 1e-15)) + scaled_delta
    w_new = normalize_log_weights(log_w)
    return w_new, float(np.max(scaled_delta) - np.min(scaled_delta))


def step_regime_filter_incremental(
    ckpt: RegimeCheckpoint,
    target_step: int,
    step_obs: list[tuple[str, int, int, float, float, bool, str]],
    u_grid: np.ndarray,
    v_grid: np.ndarray,
    terrain: GenericTerrain,
    sensor_model: GenericSensorModel,
    *,
    regimes: tuple[PhysicalRegime, ...] = DEFAULT_PHYSICAL_REGIMES,
    dt_min: float = 10.0,
    obs_weight: float = 1.0,
    max_step_llr: float = 4.0,
    adaptive_weights: bool = True,
    fusion_mode: str = "F_bounded_huber_ll",
    evidence_grouping: str = "reliability_grouped",
    transition_mode: str = "tridiagonal_markov",
    weight_temp: float = 1.0,
    mix_floor: float = 0.04,
    p_stay: float = 0.92,
    n_ref_cells: float = 25.0,
    step_ll_cap: float = 2.5,
) -> tuple[RegimeCheckpoint, dict[str, Any]]:
    """Advance a saved `RegimeCheckpoint` exactly one chronological step with zero double-counting."""
    if target_step < ckpt.step:
        raise ValueError(f"target_step ({target_step}) < checkpoint step ({ckpt.step}); rewind explicitly for delayed replay")
    H, W = terrain.shape
    M_reg = len(regimes)
    D = regimes[0].burn_duration_steps
    beliefs = [b.copy() for b in ckpt.beliefs]
    weights = ckpt.weights.copy()

    if target_step > ckpt.step:
        for m, reg in enumerate(regimes):
            ep = reg.edge_probs(terrain, u_grid, v_grid, dt_min=dt_min)
            B = beliefs[m]
            pb_prev = B[1 : D + 1].sum(axis=0)
            log_not = np.zeros((H, W), dtype=np.float64)
            for k in range(8):
                nb = _shift_burn(pb_prev, k)
                log_not += np.log(np.clip(1.0 - ep[k] * nb, 1e-12, 1.0))
            p_ign = np.where(terrain.burnable, np.clip(1.0 - np.exp(log_not), 0.0, 1.0), 0.0)
            Bn = np.zeros_like(B)
            Bn[0] = B[0] * (1.0 - p_ign)
            Bn[1] = B[0] * p_ign
            if D > 1:
                Bn[2 : D + 1] = B[1:D]
            Bn[D + 1] = B[D + 1] + B[D]
            Bn[0, ~terrain.burnable] = 1.0
            Bn[1:, ~terrain.burnable] = 0.0
            beliefs[m] = Bn

    seen_ids = set(ckpt.assimilated_packet_ids)
    seen_sem = set(ckpt.assimilated_semantic_keys)
    fresh: list[tuple[str, int, int, float, float, bool, str]] = []
    n_skipped_seen = 0
    for rec in step_obs:
        pid = rec[6]
        skey = (rec[0], target_step, rec[1], rec[2])
        if pid in seen_ids or (evidence_grouping != "raw_sum" and skey in seen_sem):
            n_skipped_seen += 1
            continue
        fresh.append(rec)
        seen_ids.add(pid)
        if evidence_grouping != "raw_sum":
            seen_sem.add(skey)

    eff_span = 0.0
    n_sem_dropped = 0
    n_cells = 0
    n_pkts_used = 0
    if fresh:
        cell_ll, n_pkts_used, n_sem_dropped = _group_step_observations(
            fresh, sensor_model, obs_weight=obs_weight, evidence_grouping=evidence_grouping,
        )
        n_cells = len(cell_ll)
        marg_ll = np.zeros(M_reg, dtype=np.float64)
        for m in range(M_reg):
            B = beliefs[m]
            m_sum = 0.0
            for (r, c), raw_ll in cell_ll.items():
                ll_c = np.clip(raw_ll - float(raw_ll.max()), -max_step_llr, 0.0)
                like3 = np.exp(ll_c)
                # Strictly predictive likelihood (computed BEFORE updating posterior B[:, r, c]).
                prior3 = np.array([B[0, r, c], B[1 : D + 1, r, c].sum(), B[D + 1, r, c]], dtype=np.float64)
                p_marg = max(1e-12, float(np.dot(prior3, like3)))
                m_sum += math.log(p_marg)

                lp = np.log(np.maximum(B[:, r, c], 1e-15))
                lp[0] += ll_c[0]
                lp[1 : D + 1] += ll_c[1]
                lp[D + 1] += ll_c[2]
                B[:, r, c] = normalize_log_weights(lp)
            marg_ll[m] = m_sum

        if adaptive_weights and M_reg > 1:
            weights, eff_span = _compute_regime_weight_update(
                weights, marg_ll, n_cells,
                fusion_mode=fusion_mode, transition_mode=transition_mode,
                weight_temp=weight_temp, mix_floor=mix_floor, p_stay=p_stay,
                n_ref_cells=n_ref_cells, step_ll_cap=step_ll_cap,
            )

    new_ckpt = RegimeCheckpoint(
        step=target_step,
        beliefs=beliefs,
        weights=weights,
        assimilated_packet_ids=frozenset(seen_ids),
        assimilated_semantic_keys=frozenset(seen_sem),
    )
    info = {
        "step": target_step,
        "n_pkts_used": n_pkts_used,
        "n_cells": n_cells,
        "n_skipped_seen": n_skipped_seen,
        "n_sem_dropped": n_sem_dropped,
        "eff_ll_span_nats": eff_span,
    }
    return new_ckpt, info


def run_multi_regime_filter(
    snapshot: AvailableSnapshot,
    terrain: GenericTerrain,
    init_burning_mask: np.ndarray,
    sensor_model: GenericSensorModel,
    *,
    regimes: tuple[PhysicalRegime, ...] = DEFAULT_PHYSICAL_REGIMES,
    dt_min: float = 10.0,
    obs_weight: float = 1.0,
    max_step_llr: float = 4.0,
    adaptive_weights: bool = True,
    weight_temp: float = 0.08,
    mix_floor: float = 0.04,
    fusion_mode: str = "legacy_p91",
    evidence_grouping: str = "raw_sum",
    transition_mode: str = "mix_floor",
    p_stay: float = 0.92,
    n_ref_cells: float = 25.0,
    step_ll_cap: float = 2.5,
    use_observations: bool = True,
    use_delayed: bool = True,
    use_robust_weather: bool = True,
    forecast_horizon: int = 6,
) -> RegimeFilterOutput:
    """Run causal Bayesian multi-regime filtering with optional stable fusion & Markov transitions.

    Defaults preserve Phase 9.1 exact behavior (`fusion_mode='legacy_p91'`,
    `evidence_grouping='raw_sum'`, `transition_mode='mix_floor'`).
    """
    H, W = terrain.shape
    M_reg = len(regimes)
    if M_reg == 0:
        raise ValueError("Must supply at least one physical regime")
    D = regimes[0].burn_duration_steps
    if any(r.burn_duration_steps != D for r in regimes):
        raise ValueError("All regimes must share burn_duration_steps for exact mixture alignment")

    wx = reconstruct_vector_weather(
        snapshot.weather, snapshot.cutoff_step, grid_h=H, grid_w=W,
        forecast_horizon=forecast_horizon, robust=use_robust_weather,
    )

    init_ok = init_burning_mask.astype(bool) & terrain.burnable
    beliefs = []
    for _ in range(M_reg):
        B = np.zeros((D + 2, H, W), dtype=np.float64)
        B[0] = 1.0
        B[0, init_ok] = 0.0
        B[1, init_ok] = 1.0
        beliefs.append(B)

    ckpt = RegimeCheckpoint(
        step=0,
        beliefs=beliefs,
        weights=np.full(M_reg, 1.0 / M_reg, dtype=np.float64),
        assimilated_packet_ids=frozenset(),
        assimilated_semantic_keys=frozenset(),
    )

    # Index valid causal thermal packets (including stable packet_id for exact-once assimilation).
    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool, str]]] = {}
    tp = snapshot.thermal
    n_obs_total = 0
    if not tp.empty and use_observations:
        tu = tp if use_delayed else tp[tp["delay_steps"] == 0]
        tv = tu[tu["is_valid"]]
        has_rc = "row" in tv.columns and "col" in tv.columns
        has_pid = "packet_id" in tv.columns
        for idx, row in enumerate(tv.itertuples(index=False)):
            r, c = (int(row.row), int(row.col)) if has_rc else divmod(int(str(row.cell_id)[1:]), W)
            if terrain.burnable[r, c]:
                n_obs_total += 1
                pid = str(row.packet_id) if has_pid else f"P{idx}"
                obs_by_step.setdefault(int(row.event_step), []).append(
                    (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag), pid)
                )

    zero_uv = np.zeros((H, W), dtype=np.float64)
    n_sem_dropped_total = 0
    n_skipped_seen_total = 0
    n_pkts_used_total = 0
    max_eff_ll_span = 0.0
    common_kw = dict(
        regimes=regimes, dt_min=dt_min, obs_weight=obs_weight, max_step_llr=max_step_llr,
        adaptive_weights=adaptive_weights, fusion_mode=fusion_mode, evidence_grouping=evidence_grouping,
        transition_mode=transition_mode, weight_temp=weight_temp, mix_floor=mix_floor,
        p_stay=p_stay, n_ref_cells=n_ref_cells, step_ll_cap=step_ll_cap,
    )
    ckpt, info0 = step_regime_filter_incremental(
        ckpt, 0, obs_by_step.get(0, []), zero_uv, zero_uv, terrain, sensor_model, **common_kw,
    )
    n_sem_dropped_total += info0["n_sem_dropped"]
    n_skipped_seen_total += info0["n_skipped_seen"]
    n_pkts_used_total += info0["n_pkts_used"]
    max_eff_ll_span = max(max_eff_ll_span, info0["eff_ll_span_nats"])
    w_hist: list[dict[str, float]] = [{regimes[m].regime_id: float(ckpt.weights[m]) for m in range(M_reg)}]

    for tau in range(1, snapshot.cutoff_step + 1):
        w = wx.history[tau]
        ckpt, infot = step_regime_filter_incremental(
            ckpt, tau, obs_by_step.get(tau, []), w.u_grid, w.v_grid, terrain, sensor_model, **common_kw,
        )
        n_sem_dropped_total += infot["n_sem_dropped"]
        n_skipped_seen_total += infot["n_skipped_seen"]
        n_pkts_used_total += infot["n_pkts_used"]
        max_eff_ll_span = max(max_eff_ll_span, infot["eff_ll_span_nats"])
        w_hist.append({regimes[m].regime_id: float(ckpt.weights[m]) for m in range(M_reg)})

    weights = ckpt.weights
    beliefs = ckpt.beliefs
    B_mix = np.zeros((D + 2, H, W), dtype=np.float64)
    for m in range(M_reg):
        B_mix += weights[m] * beliefs[m]
    B_mix[:, ~terrain.burnable] = 0.0
    B_mix[0, ~terrain.burnable] = 1.0
    B_mix /= np.maximum(B_mix.sum(axis=0), 1e-15)[None, :, :]
    pb = np.where(terrain.burnable, np.clip(B_mix[1 : D + 1].sum(axis=0), 0.0, 1.0), 0.0)
    pa = np.where(terrain.burnable, np.clip(1.0 - B_mix[0], 0.0, 1.0), 0.0)
    pb = np.minimum(pb, pa)
    return RegimeFilterOutput(
        snapshot.scenario_id,
        snapshot.cutoff_step,
        regimes,
        {regimes[m].regime_id: float(weights[m]) for m in range(M_reg)},
        w_hist,
        B_mix,
        beliefs,
        pb,
        pa,
        wx,
        {
            "adaptive_weights": adaptive_weights,
            "fusion_mode": fusion_mode,
            "evidence_grouping": evidence_grouping,
            "transition_mode": transition_mode,
            "n_regimes": M_reg,
            "n_obs_total": n_obs_total,
            "n_pkts_used": n_pkts_used_total,
            "n_sem_dropped": n_sem_dropped_total,
            "n_skipped_seen": n_skipped_seen_total,
            "max_eff_ll_span_nats": max_eff_ll_span,
            "weight_temp": weight_temp,
            "mix_floor": mix_floor,
            "p_stay": p_stay,
            "n_ref_cells": n_ref_cells,
            "step_ll_cap": step_ll_cap,
            "dt_min": dt_min,
            "dominant_regime": regimes[int(np.argmax(weights))].regime_id,
        },
    )


def forecast_multi_regime(
    rf: RegimeFilterOutput,
    terrain: GenericTerrain,
    *,
    h1_steps: int = 3,
    h2_steps: int = 6,
    n_ensemble: int = 128,
    dt_min: float = 10.0,
    seed: int = 2026,
) -> GeneralizedForecast:
    """Paired multi-regime stochastic forecast strictly preserving all joint-event invariants."""
    H, W = terrain.shape
    D = rf.regimes[0].burn_duration_steps
    M = max(16, int(n_ensemble))
    w_arr = np.array([rf.regime_weights[r.regime_id] for r in rf.regimes], dtype=np.float64)
    w_arr = w_arr / float(w_arr.sum())
    # Allocate integer trajectory counts summing EXACTLY to M.
    counts = np.floor(w_arr * M).astype(int)
    rem = M - int(counts.sum())
    if rem > 0:
        frac = w_arr * M - counts
        for idx in np.argsort(-frac)[:rem]:
            counts[idx] += 1

    rng = np.random.default_rng(seed + rf.cutoff_step * 97 + (sum(ord(ch) for ch in rf.scenario_id) % 997))
    aff0_list, burn0_list, aff1_list, aff2_list = [], [], [], []
    for m, (reg, cnt) in enumerate(zip(rf.regimes, counts)):
        if cnt <= 0:
            continue
        cdf = np.cumsum(rf.per_regime_state_probs[m], axis=0)
        cdf[-1] = 1.0
        u = rng.random((cnt, H, W))
        ages = np.zeros((cnt, H, W), dtype=np.int16)
        for st in range(1, D + 2):
            ages += (u >= cdf[st - 1][None, :, :]).astype(np.int16)
        ages[:, ~terrain.burnable] = 0
        aff0_list.append(ages >= 1)
        burn0_list.append((ages >= 1) & (ages <= D))
        du = float(rng.normal(0.0, 1.0))
        dv = float(rng.normal(0.0, 1.0))
        cur = ages.copy()
        a1 = a2 = None
        for h in range(1, h2_steps + 1):
            wf = rf.weather.forecast[rf.cutoff_step + h]
            ep = reg.edge_probs(terrain, wf.u_grid + 0.5 * du * wf.sigma_uv_ms, wf.v_grid + 0.5 * dv * wf.sigma_uv_ms, dt_min=dt_min)
            cur = _step_ens(cur, ep, D, terrain.burnable, rng)
            if h == h1_steps:
                a1 = cur >= 1
            if h == h2_steps:
                a2 = cur >= 1
        assert a1 is not None and a2 is not None
        aff1_list.append(a1)
        aff2_list.append(a2)

    aff0 = np.concatenate(aff0_list, axis=0)
    burn0 = np.concatenate(burn0_list, axis=0)
    aff1 = np.concatenate(aff1_list, axis=0)
    aff2 = np.concatenate(aff2_list, axis=0)
    n1 = (~aff0) & aff1
    n2 = (~aff0) & aff2
    pb = np.where(terrain.burnable, burn0.mean(0), 0.0)
    pa = np.where(terrain.burnable, aff0.mean(0), 0.0)
    p1 = np.where(terrain.burnable, n1.mean(0), 0.0)
    p2 = np.where(terrain.burnable, n2.mean(0), 0.0)
    return GeneralizedForecast(
        rf.scenario_id, rf.cutoff_step, pb, pa, p1, p2,
        aff0.std(0), n2.std(0), _binary_entropy(pa), float(p2.sum()), int(aff0.shape[0]),
        {**rf.diagnostics, "regime_weights": rf.regime_weights, "n_ensemble": int(aff0.shape[0])},
    )
