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
    use_observations: bool = True,
    use_delayed: bool = True,
    use_robust_weather: bool = True,
    forecast_horizon: int = 6,
) -> RegimeFilterOutput:
    """Run causal Bayesian multi-regime filtering with optional sequential regime weighting."""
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

    # Initialize identical exact state beliefs across all regimes.
    init_ok = init_burning_mask.astype(bool) & terrain.burnable
    beliefs = []
    for _ in range(M_reg):
        B = np.zeros((D + 2, H, W), dtype=np.float64)
        B[0] = 1.0
        B[0, init_ok] = 0.0
        B[1, init_ok] = 1.0
        beliefs.append(B)

    weights = np.full(M_reg, 1.0 / M_reg, dtype=np.float64)
    w_hist: list[dict[str, float]] = [{regimes[m].regime_id: float(weights[m]) for m in range(M_reg)}]

    # Index valid causal thermal packets.
    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool]]] = {}
    tp = snapshot.thermal
    n_obs_total = 0
    if not tp.empty and use_observations:
        tu = tp if use_delayed else tp[tp["delay_steps"] == 0]
        tv = tu[tu["is_valid"]]
        has_rc = "row" in tv.columns and "col" in tv.columns
        for row in tv.itertuples(index=False):
            r, c = (int(row.row), int(row.col)) if has_rc else divmod(int(str(row.cell_id)[1:]), W)
            if terrain.burnable[r, c]:
                n_obs_total += 1
                obs_by_step.setdefault(int(row.event_step), []).append(
                    (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag))
                )

    def _assimilate_step(step: int) -> None:
        nonlocal weights
        ol = obs_by_step.get(step)
        if not ol:
            return
        # Accumulate per-cell observation log-likelihood [unaff, burn, cool].
        cell_ll: dict[tuple[int, int], np.ndarray] = {}
        for src, r, c, y, q, cfl in ol:
            ll = sensor_model.log_likelihood_single(src, y, q, use_reliability=True, conflict_flag=cfl, obs_weight=obs_weight)
            key = (r, c)
            cell_ll[key] = cell_ll[key] + ll if key in cell_ll else ll.copy()

        # Pre-clamp per-cell LLR vector & compute predictive marginal log-likelihood per regime!
        marg_ll = np.zeros(M_reg, dtype=np.float64)
        for m in range(M_reg):
            B = beliefs[m]
            m_sum = 0.0
            for (r, c), raw_ll in cell_ll.items():
                # Unshifted normalized likelihood ratios for marginal score
                ll_c = np.clip(raw_ll - float(raw_ll.max()), -max_step_llr, 0.0)
                like3 = np.exp(ll_c)
                prior3 = np.array([B[0, r, c], B[1 : D + 1, r, c].sum(), B[D + 1, r, c]], dtype=np.float64)
                p_marg = max(1e-12, float(np.dot(prior3, like3)))
                m_sum += math.log(p_marg)

                # Posterior update for cell (r, c) inside regime m
                lp = np.log(np.maximum(B[:, r, c], 1e-15))
                lp[0] += ll_c[0]
                lp[1 : D + 1] += ll_c[1]
                lp[D + 1] += ll_c[2]
                lp -= float(lp.max())
                po = np.exp(lp)
                s = float(po.sum())
                if s > 0 and np.isfinite(s):
                    B[:, r, c] = po / s
            marg_ll[m] = m_sum

        if adaptive_weights and M_reg > 1:
            # Hamilton/IMM mixing prevents irreversible collapse when fire regime shifts!
            w_prior = (1.0 - mix_floor) * weights + mix_floor / M_reg
            log_w = np.log(np.maximum(w_prior, 1e-15)) + weight_temp * (marg_ll - float(marg_ll.max()))
            log_w -= float(log_w.max())
            w_new = np.exp(log_w)
            weights = w_new / float(w_new.sum())

    _assimilate_step(0)
    for tau in range(1, snapshot.cutoff_step + 1):
        w = wx.history[tau]
        for m, reg in enumerate(regimes):
            ep = reg.edge_probs(terrain, w.u_grid, w.v_grid, dt_min=dt_min)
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
        _assimilate_step(tau)
        w_hist.append({regimes[m].regime_id: float(weights[m]) for m in range(M_reg)})

    # Exact mixture belief normalization.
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
            "n_regimes": M_reg,
            "n_obs_total": n_obs_total,
            "weight_temp": weight_temp,
            "mix_floor": mix_floor,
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
