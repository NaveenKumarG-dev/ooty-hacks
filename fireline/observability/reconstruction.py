"""Generalized Bayesian age-structured wildfire state reconstruction & forecasting.

Zero dependency on BLACKOUT-specific fitted histograms or hyperparameters:
- Transition model: independently trained on PyroStack 2019 (or any compatible sklearn model
  using physical features `[fuel_density, moisture, moisture_missing, slope_deg,
  wind_toward_target_ms, distance_m]`).
- Observation likelihood: smooth Beta/Gaussian-style parametric likelihoods over
  `{unaffected, burning, cooled}` mixed with a Uniform(0,1) outlier density, handling
  KNOWN reliability estimates (from independent development data) AND UNKNOWN sensor IDs
  via a conservative documented prior (`r_unknown`).
"""

from __future__ import annotations

import math
import pickle
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .packet_store import AvailableSnapshot
from .weather_recon import GenericWeatherTimeline, reconstruct_vector_weather

NEIGHBORS_8: tuple[tuple[int, int, float, float, float], ...] = tuple(
    (
        dr,
        dc,
        100.0 * math.hypot(dr, dc),
        dc / math.hypot(dr, dc),  # unit East (+u)
        dr / math.hypot(dr, dc),  # unit North (+v; row increases North)
    )
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
)

FEATURE_COLS = (
    "fuel_density",
    "moisture",
    "moisture_missing",
    "slope_deg",
    "wind_toward_target_ms",
    "distance_m",
)


def _gauss_pdf(y: float, mu: float, sigma: float) -> float:
    z = (y - mu) / max(1e-6, sigma)
    return math.exp(-0.5 * z * z) / (math.sqrt(2.0 * math.pi) * max(1e-6, sigma))


@dataclass
class GenericTerrain:
    """Grid-aligned terrain & precomputed 8-neighbor geometry (`y_m = row*100`, `x_m = col*100`)."""

    elevation_m: np.ndarray  # (H, W)
    fuel_density: np.ndarray  # (H, W)
    fuel_moisture: np.ndarray  # (H, W)
    moisture_missing: np.ndarray  # (H, W)
    burnable: np.ndarray  # (H, W) bool
    dir_slope_deg: np.ndarray  # (8, H, W)
    distance_m: np.ndarray  # (8, H, W)
    unit_u: np.ndarray  # (8,)
    unit_v: np.ndarray  # (8,)
    src_valid_mask: np.ndarray  # (8, H, W) bool

    @property
    def shape(self) -> tuple[int, int]:
        return self.elevation_m.shape


def build_generic_terrain(
    elevation_m: np.ndarray,
    fuel_density: np.ndarray,
    fuel_moisture: np.ndarray,
    burnable: np.ndarray,
    moisture_missing: np.ndarray | None = None,
    res_m: float = 100.0,
) -> GenericTerrain:
    H, W = elevation_m.shape
    mm = np.zeros((H, W), dtype=np.float64) if moisture_missing is None else moisture_missing.astype(np.float64)
    elev = np.asarray(elevation_m, dtype=np.float64)
    fd = np.where(burnable, np.clip(fuel_density, 0.0, 1.5), 0.0)
    fm = np.clip(fuel_moisture, 0.0, 1.0)
    dir_slope = np.zeros((8, H, W), dtype=np.float64)
    dist_arr = np.zeros((8, H, W), dtype=np.float64)
    valid_arr = np.zeros((8, H, W), dtype=bool)
    uu = np.array([n[3] for n in NEIGHBORS_8], dtype=np.float64)
    uv = np.array([n[4] for n in NEIGHBORS_8], dtype=np.float64)
    for k, (dr, dc, d_base, _, _) in enumerate(NEIGHBORS_8):
        d_m = d_base * (res_m / 100.0)
        dist_arr[k] = d_m
        r_dst_lo, r_dst_hi = max(0, dr), min(H, H + dr)
        c_dst_lo, c_dst_hi = max(0, dc), min(W, W + dc)
        r_src_lo, r_src_hi = r_dst_lo - dr, r_dst_hi - dr
        c_src_lo, c_src_hi = c_dst_lo - dc, c_dst_hi - dc
        de = elev[r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] - elev[r_src_lo:r_src_hi, c_src_lo:c_src_hi]
        dir_slope[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] = np.rad2deg(np.arctan(de / d_m))
        valid_arr[k, r_dst_lo:r_dst_hi, c_dst_lo:c_dst_hi] = burnable[r_src_lo:r_src_hi, c_src_lo:c_src_hi]
    return GenericTerrain(elev, fd, fm, mm, burnable.astype(bool), dir_slope, dist_arr, uu, uv, valid_arr)


@dataclass
class GenericTransitionModel:
    """Linear/logistic physical transition model trained strictly on independent PyroStack 2019."""

    intercept: float
    coefs: np.ndarray  # shape (6,) matching FEATURE_COLS
    moisture_fill: float
    metadata: dict[str, Any] = field(default_factory=dict)

    def predict_edge_matrix(self, terrain: GenericTerrain, u_grid: np.ndarray, v_grid: np.ndarray) -> np.ndarray:
        H, W = terrain.shape
        out = np.zeros((8, H, W), dtype=np.float64)
        c = self.coefs
        base = self.intercept + c[0] * terrain.fuel_density + c[1] * terrain.fuel_moisture + c[2] * terrain.moisture_missing
        for k in range(8):
            w_toward = u_grid * terrain.unit_u[k] + v_grid * terrain.unit_v[k]
            z = base + c[3] * terrain.dir_slope_deg[k] + c[4] * w_toward + c[5] * terrain.distance_m[k]
            z = np.clip(z, -30.0, 30.0)
            p = 1.0 / (1.0 + np.exp(-z))
            out[k] = np.where(terrain.burnable & terrain.src_valid_mask[k], p, 0.0)
        return out

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: Path) -> "GenericTransitionModel":
        with path.open("rb") as f:
            return pickle.load(f)


@dataclass
class GenericSensorModel:
    """Parametric multi-source robust likelihood model (no mission-specific histograms!).

    Supports unknown observation sources via conservative prior `r_unknown`.
    Nominal signal means `(mu_unaff, mu_burn, mu_cool)` and sigmas are learned strictly on
    independent development data + synthetic corruptions.
    """

    mu_unaff: float = 0.12
    sig_unaff: float = 0.16
    mu_burn: float = 0.78
    sig_burn: float = 0.20
    mu_cool: float = 0.24
    sig_cool: float = 0.20
    known_reliability: dict[str, float] = field(default_factory=dict)
    r_unknown: float = 0.60
    conflict_penalty: float = 0.65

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
        if not np.isfinite(y) or y < 0.0 or y > 1.0:
            return np.zeros(3, dtype=np.float64)
        l_nom = np.array([
            _gauss_pdf(y, self.mu_unaff, self.sig_unaff),
            _gauss_pdf(y, self.mu_burn, self.sig_burn),
            _gauss_pdf(y, self.mu_cool, self.sig_cool),
        ], dtype=np.float64)
        # Normalize mixture scale relative to Uniform(0,1) outlier density = 1.0
        l_nom = np.clip(l_nom, 1e-4, 5.0)
        if use_reliability:
            r_base = self.known_reliability.get(source_id, self.r_unknown)
            q = float(np.clip(quality_hint, 0.0, 1.0))
            r_eff = float(np.clip(r_base * (0.45 + 0.55 * q), 0.15, 0.92))
            if conflict_flag:
                r_eff *= self.conflict_penalty
        else:
            r_eff = 0.85
        l_rob = np.clip(r_eff * l_nom + (1.0 - r_eff) * 1.0, 1e-6, 1e6)
        return obs_weight * np.log(l_rob)


@dataclass
class ReconstructionOutput:
    scenario_id: str
    cutoff_step: int
    burn_duration: int
    state_probs: np.ndarray  # (D+2, H, W)
    p_burning: np.ndarray
    p_affected: np.ndarray
    obs_count_map: np.ndarray
    conflict_map: np.ndarray
    weather: GenericWeatherTimeline
    diagnostics: dict[str, Any]


@dataclass
class GeneralizedForecast:
    scenario_id: str
    cutoff_step: int
    burning_now: np.ndarray
    affected_now: np.ndarray
    new_affected_h1: np.ndarray
    new_affected_h2: np.ndarray
    uncertainty_affected_std: np.ndarray
    uncertainty_h2_std: np.ndarray
    entropy_affected: np.ndarray
    expected_new_h2_cells: float
    sampled_trajectories: int
    diagnostics: dict[str, Any]


def _binary_entropy(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return -(pc * np.log(pc) + (1.0 - pc) * np.log(1.0 - pc))


def _shift_burn(arr: np.ndarray, k: int) -> np.ndarray:
    H, W = arr.shape
    dr, dc = NEIGHBORS_8[k][0], NEIGHBORS_8[k][1]
    out = np.zeros_like(arr)
    rd0, rd1 = max(0, dr), min(H, H + dr)
    cd0, cd1 = max(0, dc), min(W, W + dc)
    out[rd0:rd1, cd0:cd1] = arr[rd0 - dr : rd1 - dr, cd0 - dc : cd1 - dc]
    return out


def reconstruct_state_generalized(
    snapshot: AvailableSnapshot,
    terrain: GenericTerrain,
    init_burning_mask: np.ndarray,
    transition_model: GenericTransitionModel,
    sensor_model: GenericSensorModel,
    *,
    burn_duration: int = 12,
    rate_scale: float = 1.0,
    obs_weight: float = 1.0,
    max_step_llr: float = 4.0,
    use_observations: bool = True,
    use_reliability: bool = True,
    use_delayed: bool = True,
    use_robust_weather: bool = True,
    forecast_horizon: int = 6,
    mode: str = "full",
) -> ReconstructionOutput:
    """Run strictly causal `(D+2)`-state Bayesian reconstruction from `t=0` to `cutoff_step`."""
    H, W = terrain.shape
    wx = reconstruct_vector_weather(
        snapshot.weather, snapshot.cutoff_step, grid_h=H, grid_w=W,
        forecast_horizon=forecast_horizon, robust=use_robust_weather,
    )
    tp = snapshot.thermal
    if mode == "latest_obs":
        p_b = np.zeros((H, W))
        p_a = init_burning_mask.astype(np.float64).copy()
        oc = np.zeros((H, W), dtype=np.int32)
        cf = np.zeros((H, W), dtype=np.int32)
        if not tp.empty:
            for row in tp[tp["is_valid"]].sort_values("event_step").itertuples(index=False):
                r, c = (int(row.row), int(row.col)) if hasattr(row, "row") else divmod(int(str(row.cell_id)[1:]), W)
                if not terrain.burnable[r, c]:
                    continue
                oc[r, c] += 1
                if row.conflict_flag:
                    cf[r, c] += 1
                p_b[r, c] = np.clip((float(row.thermal_norm) - 0.15) / 0.70, 0.0, 1.0)
                p_a[r, c] = max(p_a[r, c], p_b[r, c])
        p_b = np.where(terrain.burnable, np.minimum(p_b, p_a), 0.0)
        p_a = np.where(terrain.burnable, p_a, 0.0)
        sp = np.zeros((burn_duration + 2, H, W))
        sp[0] = 1.0 - p_a
        sp[1 : burn_duration + 1] = p_b[None] / burn_duration
        sp[burn_duration + 1] = np.maximum(0.0, p_a - p_b)
        return ReconstructionOutput(snapshot.scenario_id, snapshot.cutoff_step, burn_duration, sp, p_b, p_a, oc, cf, wx, {"mode": "latest_obs"})

    if mode == "spatial_interp":
        from scipy.ndimage import gaussian_filter
        base = reconstruct_state_generalized(snapshot, terrain, init_burning_mask, transition_model, sensor_model, burn_duration=burn_duration, mode="latest_obs")
        om = (base.obs_count_map > 0).astype(np.float64)
        den = gaussian_filter(om, sigma=2.5)
        pb = np.where(terrain.burnable & (den > 1e-4), np.clip(gaussian_filter(base.p_burning * om, sigma=2.5) / np.maximum(den, 1e-6), 0.0, 1.0), 0.0)
        pa = np.where(terrain.burnable & (den > 1e-4), np.clip(gaussian_filter(base.p_affected * om, sigma=2.5) / np.maximum(den, 1e-6), 0.0, 1.0), 0.0)
        pa = np.maximum(pa, np.maximum(pb, init_burning_mask.astype(np.float64) * terrain.burnable))
        sp = np.zeros((burn_duration + 2, H, W))
        sp[0] = 1.0 - pa
        sp[1 : burn_duration + 1] = pb[None] / burn_duration
        sp[burn_duration + 1] = np.maximum(0.0, pa - pb)
        return ReconstructionOutput(snapshot.scenario_id, snapshot.cutoff_step, burn_duration, sp, pb, pa, base.obs_count_map, base.conflict_map, wx, {"mode": "spatial_interp"})

    D = int(burn_duration)
    B = np.zeros((D + 2, H, W), dtype=np.float64)
    B[0] = 1.0
    init_ok = init_burning_mask.astype(bool) & terrain.burnable
    B[0, init_ok] = 0.0
    B[1, init_ok] = 1.0

    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool]]] = {}
    oc = np.zeros((H, W), dtype=np.int32)
    cf = np.zeros((H, W), dtype=np.int32)
    n_valid_used = 0
    if not tp.empty:
        tp_u = tp if use_delayed else tp[tp["delay_steps"] == 0]
        tp_v = tp_u[tp_u["is_valid"]]
        has_rc = "row" in tp_v.columns and "col" in tp_v.columns
        for row in tp_v.itertuples(index=False):
            r, c = (int(row.row), int(row.col)) if has_rc else divmod(int(str(row.cell_id)[1:]), W)
            if not terrain.burnable[r, c]:
                continue
            n_valid_used += 1
            oc[r, c] += 1
            if row.conflict_flag:
                cf[r, c] += 1
            if use_observations:
                obs_by_step.setdefault(int(row.event_step), []).append(
                    (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag))
                )

    def _assimilate(step: int) -> None:
        ol = obs_by_step.get(step)
        if not ol:
            return
        acc: dict[tuple[int, int], np.ndarray] = {}
        for src, r, c, y, q, cfl in ol:
            ll = sensor_model.log_likelihood_single(src, y, q, use_reliability=use_reliability, conflict_flag=cfl, obs_weight=obs_weight)
            key = (r, c)
            acc[key] = acc[key] + ll if key in acc else ll.copy()
        for (r, c), ll in acc.items():
            ll = np.clip(ll - float(ll.max()), -max_step_llr, 0.0)
            lp = np.log(np.maximum(B[:, r, c], 1e-15))
            lp[0] += ll[0]
            lp[1 : D + 1] += ll[1]
            lp[D + 1] += ll[2]
            lp -= float(lp.max())
            po = np.exp(lp)
            s = float(po.sum())
            if s > 0 and np.isfinite(s):
                B[:, r, c] = po / s

    _assimilate(0)
    for tau in range(1, snapshot.cutoff_step + 1):
        w = wx.history[tau]
        ep = transition_model.predict_edge_matrix(terrain, w.u_grid, w.v_grid)
        pb_prev = B[1 : D + 1].sum(axis=0)
        log_not = np.zeros((H, W), dtype=np.float64)
        for k in range(8):
            nb = _shift_burn(pb_prev, k)
            pe = np.clip(ep[k] * rate_scale, 0.0, 0.999999)
            log_not += np.log(np.clip(1.0 - pe * nb, 1e-12, 1.0))
        p_ign = np.where(terrain.burnable, np.clip(1.0 - np.exp(log_not), 0.0, 1.0), 0.0)
        Bn = np.zeros_like(B)
        Bn[0] = B[0] * (1.0 - p_ign)
        Bn[1] = B[0] * p_ign
        if D > 1:
            Bn[2 : D + 1] = B[1:D]
        Bn[D + 1] = B[D + 1] + B[D]
        Bn[0, ~terrain.burnable] = 1.0
        Bn[1:, ~terrain.burnable] = 0.0
        B = Bn
        _assimilate(tau)

    B[:, ~terrain.burnable] = 0.0
    B[0, ~terrain.burnable] = 1.0
    B /= np.maximum(B.sum(axis=0), 1e-15)[None, :, :]
    pb = np.where(terrain.burnable, np.clip(B[1 : D + 1].sum(axis=0), 0.0, 1.0), 0.0)
    pa = np.where(terrain.burnable, np.clip(1.0 - B[0], 0.0, 1.0), 0.0)
    pb = np.minimum(pb, pa)
    return ReconstructionOutput(
        snapshot.scenario_id, snapshot.cutoff_step, D, B, pb, pa, oc, cf, wx,
        {"mode": mode, "n_valid_used": n_valid_used, "use_observations": use_observations, "use_delayed": use_delayed, "use_reliability": use_reliability},
    )


def _step_ens(ages: np.ndarray, ep: np.ndarray, D: int, burnable: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    M, H, W = ages.shape
    burning = (ages >= 1) & (ages <= D)
    unaff = (ages == 0) & burnable[None, :, :]
    log_not = np.zeros((M, H, W), dtype=np.float64)
    for k in range(8):
        dr, dc = NEIGHBORS_8[k][0], NEIGHBORS_8[k][1]
        rd0, rd1 = max(0, dr), min(H, H + dr)
        cd0, cd1 = max(0, dc), min(W, W + dc)
        nb = burning[:, rd0 - dr : rd1 - dr, cd0 - dc : cd1 - dc]
        pe = ep[k, rd0:rd1, cd0:cd1][None, :, :]
        log_not[:, rd0:rd1, cd0:cd1] += np.log(np.where(nb, np.clip(1.0 - pe, 1e-12, 1.0), 1.0))
    p_ign = np.where(unaff, 1.0 - np.exp(log_not), 0.0)
    new_i = unaff & (rng.random((M, H, W)) < p_ign)
    nxt = ages.copy()
    nxt[ages >= 1] = np.minimum(ages[ages >= 1] + 1, D + 1)
    nxt[new_i] = 1
    return nxt


def forecast_paired_generalized(
    rec: ReconstructionOutput,
    terrain: GenericTerrain,
    transition_model: GenericTransitionModel,
    *,
    h1_steps: int = 3,
    h2_steps: int = 6,
    n_ensemble: int = 128,
    use_uncertainty: bool = True,
    rate_scale: float = 1.0,
    seed: int = 2026,
) -> GeneralizedForecast:
    """Generate paired trajectory forecasts strictly preserving all joint-event invariants."""
    D = rec.burn_duration
    H, W = terrain.shape
    M = max(16, int(n_ensemble)) if use_uncertainty else 16
    rng = np.random.default_rng(seed + rec.cutoff_step * 97 + (sum(ord(ch) for ch in rec.scenario_id) % 997))
    cdf = np.cumsum(rec.state_probs, axis=0)
    cdf[-1] = 1.0
    u = rng.random((M, H, W))
    ages = np.zeros((M, H, W), dtype=np.int16)
    for st in range(1, D + 2):
        ages += (u >= cdf[st - 1][None, :, :]).astype(np.int16)
    ages[:, ~terrain.burnable] = 0
    aff0 = ages >= 1
    burn0 = (ages >= 1) & (ages <= D)

    if use_uncertainty:
        n_w = min(8, M)
        sidx = np.arange(M) % n_w
        du = rng.normal(0.0, 1.0, size=n_w)
        dv = rng.normal(0.0, 1.0, size=n_w)
        rsw = np.clip(rng.normal(1.0, 0.12, size=n_w), 0.70, 1.35)
    else:
        n_w, sidx, du, dv, rsw = 1, np.zeros(M, dtype=int), np.zeros(1), np.zeros(1), np.ones(1)

    cur = ages.copy()
    aff1 = aff2 = None
    for h in range(1, h2_steps + 1):
        wf = rec.weather.forecast[rec.cutoff_step + h]
        sig = wf.sigma_uv_ms if use_uncertainty else 0.0
        nx = np.empty_like(cur)
        for wi in range(n_w):
            ep = np.clip(transition_model.predict_edge_matrix(terrain, wf.u_grid + du[wi] * sig, wf.v_grid + dv[wi] * sig) * (rate_scale * rsw[wi]), 0.0, 0.999999)
            mm = sidx == wi
            nx[mm] = _step_ens(cur[mm], ep, D, terrain.burnable, rng)
        cur = nx
        if h == h1_steps:
            aff1 = cur >= 1
        if h == h2_steps:
            aff2 = cur >= 1
    assert aff1 is not None and aff2 is not None
    n1 = (~aff0) & aff1
    n2 = (~aff0) & aff2
    pb, pa, p1, p2 = burn0.mean(0), aff0.mean(0), n1.mean(0), n2.mean(0)
    # Zero rock cells (already guaranteed by raw trajectories; float safety).
    pb = np.where(terrain.burnable, pb, 0.0)
    pa = np.where(terrain.burnable, pa, 0.0)
    p1 = np.where(terrain.burnable, p1, 0.0)
    p2 = np.where(terrain.burnable, p2, 0.0)
    return GeneralizedForecast(
        rec.scenario_id, rec.cutoff_step, pb, pa, p1, p2,
        aff0.std(0), n2.std(0), _binary_entropy(pa), float(p2.sum()), M,
        {"n_ensemble": M, "burn_duration": D, "rate_scale": rate_scale, "use_uncertainty": use_uncertainty},
    )
