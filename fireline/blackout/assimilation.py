"""Age-structured Bayesian spatiotemporal state assimilation for THE BLACKOUT.

Tracks mutually exclusive `(burn_duration + 2)` states per cell:
    0            : unaffected
    1 .. D       : actively burning (ignition age 0 .. D-1 steps)
    D + 1        : previously affected and cooled (inactive)

Replays strictly causal packets (`event_step <= cutoff AND available_step <= cutoff`)
from `t = 0` (`initial_ignition_cell = C2015`) up to `cutoff_step`, naturally assimilating
delayed packets at their true `event_step`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .config import GRID_H, GRID_W, IGNITION_CELL, NEIGHBORS_8, cell_id_to_rc
from .packet_store import AvailablePackets
from .sensor_fusion import SensorLikelihoodModel
from .terrain import TerrainGrid
from .transition_model import TransitionModelArtifact
from .weather import CausalWeatherTimeline, reconstruct_weather


@dataclass
class AssimilationResult:
    """Reconstructed belief distribution and observability diagnostics at `cutoff_step`."""

    scenario_id: str
    cutoff_step: int
    burn_duration: int
    state_probs: np.ndarray  # (D+2, 64, 64)
    p_burning: np.ndarray  # (64, 64)
    p_affected: np.ndarray  # (64, 64)
    obs_count_map: np.ndarray  # (64, 64) valid packets seen <= cutoff
    time_since_obs: np.ndarray  # (64, 64) steps since last valid packet
    conflict_map: np.ndarray  # (64, 64) conflict packets seen <= cutoff
    weather: CausalWeatherTimeline
    diagnostics: dict[str, Any]


def _shift_burn(p_burn: np.ndarray, k: int) -> np.ndarray:
    """Shift burning probabilities from neighbor `(r - dr, c - dc)` into target `(r, c)`."""
    dr, dc = NEIGHBORS_8[k][0], NEIGHBORS_8[k][1]
    out = np.zeros_like(p_burn)
    r_dst_lo, r_dst_hi = max(0, dr), min(GRID_H, GRID_H + dr)
    c_dst_lo, c_dst_hi = max(0, dc), min(GRID_W, GRID_W + dc)
    r_src_lo, r_src_hi = r_dst_lo - dr, r_dst_hi - dr
    c_src_lo, c_src_hi = c_dst_lo - dc, c_dst_hi - dc
    out[r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] = p_burn[r_src_lo:r_src_hi, c_src_lo:c_src_hi]
    return out


def compute_noisy_or_ignition(
    p_burn_prev: np.ndarray,
    edge_probs: np.ndarray,
    burnable: np.ndarray,
    rate_scale: float = 1.0,
) -> np.ndarray:
    """Exact 8-neighbor noisy-OR conditional-independence ignition probability."""
    log_not = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    for k in range(8):
        nb_b = _shift_burn(p_burn_prev, k)
        pe = np.clip(edge_probs[k] * rate_scale, 0.0, 0.999999)
        term = np.clip(1.0 - pe * nb_b, 1e-12, 1.0)
        log_not += np.log(term)
    p_ign = 1.0 - np.exp(log_not)
    return np.where(burnable, np.clip(p_ign, 0.0, 1.0), 0.0)


def _baseline_latest_thermal(
    packets: AvailablePackets,
    terrain: TerrainGrid,
    burn_duration: int,
    weather: CausalWeatherTimeline,
) -> AssimilationResult:
    """Baseline A: Latest valid thermal observation per cell only (no propagation)."""
    tok = packets.thermal[packets.thermal["is_valid"]].sort_values("event_step")
    p_b = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    p_a = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    obs_cnt = np.zeros((GRID_H, GRID_W), dtype=np.int32)
    last_t = np.full((GRID_H, GRID_W), -1, dtype=np.int32)
    conf = np.zeros((GRID_H, GRID_W), dtype=np.int32)
    ir, ic = cell_id_to_rc(IGNITION_CELL)
    p_a[ir, ic] = 1.0
    for row in tok.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        if not terrain.burnable[r, c]:
            continue
        obs_cnt[r, c] += 1
        last_t[r, c] = int(row.event_step)
        if row.conflict_flag:
            conf[r, c] += 1
        y = float(row.thermal_norm)
        p_b[r, c] = np.clip((y - 0.15) / 0.70, 0.0, 1.0)
        p_a[r, c] = max(p_a[r, c], p_b[r, c])
    p_b = np.where(terrain.burnable, np.minimum(p_b, p_a), 0.0)
    p_a = np.where(terrain.burnable, p_a, 0.0)
    sp = np.zeros((burn_duration + 2, GRID_H, GRID_W), dtype=np.float64)
    sp[0] = 1.0 - p_a
    sp[1 : burn_duration + 1] = p_b[None, :, :] / burn_duration
    sp[burn_duration + 1] = np.maximum(0.0, p_a - p_b)
    tso = np.where(last_t >= 0, packets.cutoff_step - last_t, packets.cutoff_step + 1)
    return AssimilationResult(
        packets.scenario_id,
        packets.cutoff_step,
        burn_duration,
        sp,
        p_b,
        p_a,
        obs_cnt,
        tso,
        conf,
        weather,
        {"mode": "latest_thermal"},
    )


def _baseline_interp_only(
    packets: AvailablePackets,
    terrain: TerrainGrid,
    burn_duration: int,
    weather: CausalWeatherTimeline,
) -> AssimilationResult:
    """Baseline B: Spatial IDW interpolation of valid thermal packets (no fire physics)."""
    from scipy.ndimage import gaussian_filter

    base = _baseline_latest_thermal(packets, terrain, burn_duration, weather)
    obs_mask = (base.obs_count_map > 0).astype(np.float64)
    den = gaussian_filter(obs_mask, sigma=2.5)
    pb = gaussian_filter(base.p_burning * obs_mask, sigma=2.5) / np.maximum(den, 1e-6)
    pa = gaussian_filter(base.p_affected * obs_mask, sigma=2.5) / np.maximum(den, 1e-6)
    pb = np.where(terrain.burnable & (den > 1e-4), np.clip(pb, 0.0, 1.0), 0.0)
    pa = np.where(terrain.burnable & (den > 1e-4), np.clip(np.maximum(pa, pb), 0.0, 1.0), 0.0)
    ir, ic = cell_id_to_rc(IGNITION_CELL)
    pa[ir, ic] = 1.0
    sp = np.zeros((burn_duration + 2, GRID_H, GRID_W), dtype=np.float64)
    sp[0] = 1.0 - pa
    sp[1 : burn_duration + 1] = pb[None, :, :] / burn_duration
    sp[burn_duration + 1] = np.maximum(0.0, pa - pb)
    return AssimilationResult(
        packets.scenario_id,
        packets.cutoff_step,
        burn_duration,
        sp,
        pb,
        pa,
        base.obs_count_map,
        base.time_since_obs,
        base.conflict_map,
        weather,
        {"mode": "interp_only"},
    )


def _baseline_physics_only(
    packets: AvailablePackets,
    terrain: TerrainGrid,
    burn_duration: int,
    weather: CausalWeatherTimeline,
    physics_rate: float = 0.025,
    physics_wind: float = 0.14,
) -> AssimilationResult:
    """Baseline C: Frozen FIRELINE Phase 2.1 anisotropic CA style (no learned model, no assimilation)."""
    from fireline.react.environment import SimulationScenario, WeatherState, WildfireSimEnv
    from fireline.react.models import AnisotropicCAModel

    # Approximate fuel code 102 where burnable, 99 where rock.
    # Note: fireline.react uses row-increases-SOUTH coords; flip vertically from BLACKOUT (row-increases-NORTH).
    elev_s = np.flipud(terrain.elevation_m.astype(np.float32))
    burn_s = np.flipud(terrain.burnable)
    fuel_code = np.where(burn_s, 102, 99).astype(np.float32)
    init_mask = np.zeros((GRID_H, GRID_W), dtype=bool)
    ir, ic = cell_id_to_rc(IGNITION_CELL)
    init_mask[GRID_H - 1 - ir, ic] = True
    # Derive slope magnitude and aspect (clockwise from North, pointing downslope) in South-down raster coords.
    gy_s, gx_s = np.gradient(elev_s, 100.0)
    slope_deg = np.rad2deg(np.arctan(np.hypot(gx_s, gy_s))).astype(np.float32)
    # Downslope vector in East/North: (-gx_s, +gy_s) because row increases South.
    aspect_deg = (np.rad2deg(np.arctan2(-gx_s, gy_s)) % 360.0).astype(np.float32)
    fm_s = np.flipud(np.clip(terrain.fuel_moisture * 100.0, 1.0, 100.0).astype(np.float32))
    sc = SimulationScenario(
        elev_s,
        slope_deg,
        aspect_deg,
        fuel_code,
        init_mask,
        burn_duration_min=burn_duration * 10.0,
    )
    env = WildfireSimEnv(sc, AnisotropicCAModel(base_ros_ms=physics_rate, wind_coeff=physics_wind), seed=2026)
    for tau in range(1, packets.cutoff_step + 1):
        w = weather.history[tau]
        wx = WeatherState(
            wind_speed_ms=np.full((GRID_H, GRID_W), w.speed_ms, dtype=np.float32),
            wind_dir_from_deg=np.full((GRID_H, GRID_W), w.wind_from_deg, dtype=np.float32),
            dead_fm_1h_pct=fm_s,
            dead_fm_10h_pct=np.full((GRID_H, GRID_W), 10.0, dtype=np.float32),
            dead_fm_100h_pct=np.full((GRID_H, GRID_W), 12.0, dtype=np.float32),
            live_herb_fm_pct=np.full((GRID_H, GRID_W), 60.0, dtype=np.float32),
            live_woody_fm_pct=np.full((GRID_H, GRID_W), 80.0, dtype=np.float32),
        )
        env.step(wx)
    pb = np.flipud((env.state == 1).astype(np.float64))
    pa = np.flipud(env.burned_or_burning_mask.astype(np.float64))
    pb = np.where(terrain.burnable, np.minimum(pb, pa), 0.0)
    pa = np.where(terrain.burnable, pa, 0.0)
    sp = np.zeros((burn_duration + 2, GRID_H, GRID_W), dtype=np.float64)
    sp[0] = 1.0 - pa
    sp[1 : burn_duration + 1] = pb[None, :, :] / burn_duration
    sp[burn_duration + 1] = np.maximum(0.0, pa - pb)
    return AssimilationResult(
        packets.scenario_id,
        packets.cutoff_step,
        burn_duration,
        sp,
        pb,
        pa,
        np.zeros((GRID_H, GRID_W), dtype=np.int32),
        np.full((GRID_H, GRID_W), packets.cutoff_step + 1, dtype=np.int32),
        np.zeros((GRID_H, GRID_W), dtype=np.int32),
        weather,
        {"mode": "physics_only"},
    )


def assimilate_state(
    packets: AvailablePackets,
    terrain: TerrainGrid,
    transition_model: TransitionModelArtifact,
    sensor_model: SensorLikelihoodModel,
    *,
    burn_duration: int = 6,
    rate_scale: float = 1.0,
    obs_weight: float = 0.85,
    max_step_llr: float = 4.0,
    use_observations: bool = True,
    use_reliability: bool = True,
    use_delayed: bool = True,
    use_robust_weather: bool = True,
    use_trend_forecast: bool = False,
    mode: str = "full",
) -> AssimilationResult:
    """Run causal spatiotemporal Bayesian filtering from `t=0` to `packets.cutoff_step`."""
    weather = reconstruct_weather(
        packets.weather,
        packets.cutoff_step,
        forecast_horizon=6,
        robust=use_robust_weather,
        use_trend_forecast=use_trend_forecast,
    )
    if mode == "latest_thermal":
        return _baseline_latest_thermal(packets, terrain, burn_duration, weather)
    if mode == "interp_only":
        return _baseline_interp_only(packets, terrain, burn_duration, weather)
    if mode == "physics_only":
        return _baseline_physics_only(packets, terrain, burn_duration, weather)

    D = int(burn_duration)
    n_states = D + 2
    B = np.zeros((n_states, GRID_H, GRID_W), dtype=np.float64)
    # All burnable cells start unaffected except known initial ignition C2015 at age 0.
    B[0] = 1.0
    ir, ic = cell_id_to_rc(IGNITION_CELL)
    B[0, ir, ic] = 0.0
    B[1, ir, ic] = 1.0

    # Index valid causal thermal packets by event_step.
    tp = packets.thermal
    if not use_delayed:
        tp = tp[tp["delay_steps"] == 0]
    tp_valid = tp[tp["is_valid"]]

    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool]]] = {}
    obs_cnt = np.zeros((GRID_H, GRID_W), dtype=np.int32)
    last_t = np.full((GRID_H, GRID_W), -1, dtype=np.int32)
    conf_cnt = np.zeros((GRID_H, GRID_W), dtype=np.int32)
    for row in tp_valid.itertuples(index=False):
        r, c = cell_id_to_rc(row.cell_id)
        if not terrain.burnable[r, c]:
            continue
        es = int(row.event_step)
        obs_cnt[r, c] += 1
        if es > last_t[r, c]:
            last_t[r, c] = es
        if row.conflict_flag:
            conf_cnt[r, c] += 1
        if use_observations:
            obs_by_step.setdefault(es, []).append(
                (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag))
            )

    # Assimilate any t=0 observations cleanly.
    def _apply_obs(step: int) -> None:
        obs_list = obs_by_step.get(step)
        if not obs_list:
            return
        # Accumulate per-cell weighted log-likelihood [unaffected, burning, cooled].
        cell_llr: dict[tuple[int, int], np.ndarray] = {}
        for src, r, c, y, q, cflag in obs_list:
            ll3 = sensor_model.log_likelihood_single(
                src,
                y,
                q,
                use_reliability=use_reliability,
                conflict_flag=cflag,
                obs_weight=obs_weight,
            )
            key = (r, c)
            if key in cell_llr:
                cell_llr[key] = cell_llr[key] + ll3
            else:
                cell_llr[key] = ll3.copy()
        for (r, c), ll3 in cell_llr.items():
            # Cap LLR spread to prevent correlated multi-packet overconfidence.
            ll3 = np.clip(ll3 - float(np.max(ll3)), -max_step_llr, 0.0)
            prior = B[:, r, c]
            log_p = np.log(np.maximum(prior, 1e-15))
            log_p[0] += ll3[0]
            log_p[1 : D + 1] += ll3[1]
            log_p[D + 1] += ll3[2]
            log_p -= float(np.max(log_p))
            post = np.exp(log_p)
            s = float(post.sum())
            if s > 0 and np.isfinite(s):
                B[:, r, c] = post / s

    _apply_obs(0)
    for tau in range(1, packets.cutoff_step + 1):
        w = weather.history[tau]
        edge_probs = transition_model.predict_edge_matrix(terrain, w.u_grid, w.v_grid)
        p_burn_prev = B[1 : D + 1].sum(axis=0)
        p_ign = compute_noisy_or_ignition(p_burn_prev, edge_probs, terrain.burnable, rate_scale=rate_scale)

        B_next = np.zeros_like(B)
        B_next[0] = B[0] * (1.0 - p_ign)
        B_next[1] = B[0] * p_ign
        if D > 1:
            B_next[2 : D + 1] = B[1:D]
        B_next[D + 1] = B[D + 1] + B[D]
        # Hard non-burnable invariant.
        B_next[0, ~terrain.burnable] = 1.0
        B_next[1:, ~terrain.burnable] = 0.0
        B = B_next
        _apply_obs(tau)

    # Final normalization & invariants.
    B[:, ~terrain.burnable] = 0.0
    B[0, ~terrain.burnable] = 1.0
    sums = np.maximum(B.sum(axis=0), 1e-15)
    B /= sums[None, :, :]
    p_burning = np.where(terrain.burnable, np.clip(B[1 : D + 1].sum(axis=0), 0.0, 1.0), 0.0)
    p_affected = np.where(terrain.burnable, np.clip(1.0 - B[0], 0.0, 1.0), 0.0)
    p_burning = np.minimum(p_burning, p_affected)
    tso = np.where(last_t >= 0, packets.cutoff_step - last_t, packets.cutoff_step + 1)

    return AssimilationResult(
        scenario_id=packets.scenario_id,
        cutoff_step=packets.cutoff_step,
        burn_duration=D,
        state_probs=B,
        p_burning=p_burning,
        p_affected=p_affected,
        obs_count_map=obs_cnt,
        time_since_obs=tso,
        conflict_map=conf_cnt,
        weather=weather,
        diagnostics={
            "mode": mode,
            "burn_duration": D,
            "rate_scale": rate_scale,
            "obs_weight": obs_weight,
            "use_observations": use_observations,
            "use_reliability": use_reliability,
            "use_delayed": use_delayed,
            "use_robust_weather": use_robust_weather,
            "n_thermal_available": int(len(packets.thermal)),
            "n_thermal_valid_used": int(len(tp_valid)),
            "n_delayed_used": int((tp_valid["delay_steps"] > 0).sum()),
            "n_conflicts_seen": int(tp_valid["conflict_flag"].sum()),
        },
    )
