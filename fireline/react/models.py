"""Candidate wildfire propagation engines paired with travel-time wavefront solver.

Models implemented (clearly distinguishing physical ROS from numerical solver):
1. `PersistenceModel`: Zero-growth baseline F(t + dt) = F(t).
2. `IsotropicCAModel`: Simplified uniform/fuel-gated isotropic spread baseline.
3. `AnisotropicCAModel`: Empirical wind-, slope-, and fuel-aware anisotropic spread
   (explicitly NOT a Rothermel formulation).
4. `RothermelTravelTimeModel`: Documented Rothermel (1972) + Scott & Burgan (2005)
   FBFM40 surface ROS combined with a continuous 16-neighbor Dijkstra / travel-time
   wavefront solver (CFL-free for ROS > 1 cell/step; minimal octagonal grid bias).
"""

from __future__ import annotations

import heapq
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np

from fireline.react.rothermel import RothermelParams, compute_rothermel_field

# 16-neighbor stencil: (dr, dc) -> reduces octagonal directional bias vs 8-neighbor
# Note: in raster coords, row increases SOUTH (-v North), col increases EAST (+u East).
NEIGHBORS_16: tuple[tuple[int, int, float, float, float], ...] = tuple(
    (
        dr,
        dc,
        math.hypot(dr, dc),  # distance in cell units
        dc / math.hypot(dr, dc),  # unit East (+u)
        -dr / math.hypot(dr, dc),  # unit North (+v)
    )
    for dr, dc in (
        # 8 cardinal + diagonal
        (-1, 0), (1, 0), (0, -1), (0, 1),
        (-1, -1), (-1, 1), (1, -1), (1, 1),
        # 8 knight-move (22.5/26.6 deg intermediate azimuths)
        (-2, -1), (-2, 1), (2, -1), (2, 1),
        (-1, -2), (-1, 2), (1, -2), (1, 2),
    )
)


@dataclass(slots=True)
class StepInputs:
    """Static + dynamic fields for one 10-minute external simulation step."""

    t_start_min: float
    dt_min: float
    resolution_m: float
    fuel_arrays: dict[str, np.ndarray]
    burnable_mask: np.ndarray  # (H, W) bool (already includes firebreak & invalid masking)
    slope_deg: np.ndarray
    aspect_deg: np.ndarray
    wind_speed_ms: np.ndarray
    wind_dir_from_deg: np.ndarray
    dead_fm_1h_pct: np.ndarray
    dead_fm_10h_pct: np.ndarray
    dead_fm_100h_pct: np.ndarray
    live_herb_fm_pct: np.ndarray
    live_woody_fm_pct: np.ndarray
    cell_progress: np.ndarray | None = None
    canopy_cover_pct: np.ndarray | None = None
    retardant_damping: np.ndarray | None = None
    water_moisture_bonus_pct: np.ndarray | None = None
    rng: np.random.Generator | None = None
    stochastic_sigma: float = 0.0


def _advance_travel_time_wavefront(
    arrival_time_min: np.ndarray,
    cell_progress: np.ndarray,
    burnable_mask: np.ndarray,
    ros_head_ms: np.ndarray,
    eccentricity: np.ndarray,
    head_u: np.ndarray,
    head_v: np.ndarray,
    t_start_min: float,
    t_end_min: float,
    resolution_m: float,
) -> np.ndarray:
    """Sub-cell-accurate 16-neighbor dynamic travel-time wavefront update on `[t_start, t_end]`.

    Handles **both** physical regimes accurately without CFL blow-up or sub-cell stall:
    1. **Slow fires (ROS < 1 cell / step):** Each unarrived burnable cell adjacent to
       already-burning cells accumulates exact fractional edge progress `cell_progress`
       in `[0, 1]` using the maximum directional speed among its active neighbors.
       Once `cell_progress >= 1.0`, the cell ignites at its exact interpolated arrival
       time inside `[t_start, t_end]` and enters the priority queue.
    2. **Fast fires (ROS >= 1 cell / step):** Continuous Dijkstra priority queue propagates
       arbitrarily many cells within a single external 10-minute step using exact
       midpoint-averaged elliptical slowness.
    """
    h, w = arrival_time_min.shape
    arr = arrival_time_min
    prog = cell_progress
    t_end = float(t_end_min)
    t_start = float(t_start_min)
    dt_step = t_end - t_start
    if dt_step <= 0.0:
        return arr

    # Check if any unreached burnable cell remains
    unreached = burnable_mask & (arr > t_end)
    if not unreached.any():
        return arr

    min_ros_ms = 1e-5
    pq: list[tuple[float, int, int]] = []

    # 1. Vectorized C-speed fractional progress update from arrived <= t_start cells
    #    (exact identical math to neighbor loop, ~15x faster than Python dicts).
    arrived_mask = np.isfinite(arr) & (arr <= t_start)
    if not arrived_mask.any():
        return arr

    best_rate = np.zeros((h, w), dtype=np.float32)
    best_t_eff = np.full((h, w), t_start, dtype=np.float32)
    one_minus_e = (1.0 - eccentricity).astype(np.float32)
    safe_ros = ros_head_ms.astype(np.float32)

    for dr, dc, dist_cells, du, dv in NEIGHBORS_16:
        r0_s, r1_s = max(0, -dr), min(h, h - dr)
        c0_s, c1_s = max(0, -dc), min(w, w - dc)
        r0_d, r1_d = max(0, dr), min(h, h + dr)
        c0_d, c1_d = max(0, dc), min(w, w + dc)

        src_arr = arrived_mask[r0_s:r1_s, c0_s:c1_s]
        dst_unr = unreached[r0_d:r1_d, c0_d:c1_d]
        pair_ok = src_arr & dst_unr
        if not pair_ok.any():
            continue

        du32, dv32 = np.float32(du), np.float32(dv)
        cos_s = head_u[r0_s:r1_s, c0_s:c1_s] * du32 + head_v[r0_s:r1_s, c0_s:c1_s] * dv32
        ros_s = safe_ros[r0_s:r1_s, c0_s:c1_s] * one_minus_e[r0_s:r1_s, c0_s:c1_s] / np.maximum(
            1.0 - eccentricity[r0_s:r1_s, c0_s:c1_s] * cos_s, np.float32(1e-4)
        )
        cos_d = head_u[r0_d:r1_d, c0_d:c1_d] * du32 + head_v[r0_d:r1_d, c0_d:c1_d] * dv32
        ros_d = safe_ros[r0_d:r1_d, c0_d:c1_d] * one_minus_e[r0_d:r1_d, c0_d:c1_d] / np.maximum(
            1.0 - eccentricity[r0_d:r1_d, c0_d:c1_d] * cos_d, np.float32(1e-4)
        )
        valid_pair = pair_ok & (ros_s > min_ros_ms) & (ros_d > min_ros_ms)
        if not valid_pair.any():
            continue
        dist_m = np.float32(dist_cells * resolution_m)
        rate = np.zeros_like(ros_s, dtype=np.float32)
        dt_edge = np.float32(0.5) * dist_m * (
            1.0 / np.maximum(ros_s, min_ros_ms) + 1.0 / np.maximum(ros_d, min_ros_ms)
        ) / np.float32(60.0)
        rate[valid_pair] = 1.0 / dt_edge[valid_pair]

        br_view = best_rate[r0_d:r1_d, c0_d:c1_d]
        bt_view = best_t_eff[r0_d:r1_d, c0_d:c1_d]
        better = rate > br_view
        br_view[better] = rate[better]
        src_t_eff = np.maximum(arr[r0_s:r1_s, c0_s:c1_s], np.float32(t_start))
        bt_view[better] = src_t_eff[better]

    cand_r, cand_c = np.where(best_rate > 0.0)
    for r, c in zip(cand_r.tolist(), cand_c.tolist()):
        rate_v = float(best_rate[r, c])
        t_eff = float(best_t_eff[r, c])
        avail_dt = max(0.0, t_end - t_eff)
        new_prog = float(prog[r, c]) + rate_v * avail_dt
        if new_prog >= 1.0 - 1e-6:
            rem = max(0.0, 1.0 - float(prog[r, c]))
            t_new = t_eff + rem / rate_v
            if t_new <= t_end + 1e-4 and t_new < float(arr[r, c]):
                arr[r, c] = np.float32(min(t_new, t_end))
                prog[r, c] = np.float32(1.0)
                heapq.heappush(pq, (float(arr[r, c]), r, c))
        else:
            prog[r, c] = np.float32(new_prog)

    # Also seed any cell that arrived strictly inside (t_start, t_end] already
    mid_r, mid_c = np.where(np.isfinite(arr) & (arr > t_start) & (arr <= t_end))
    for r, c in zip(mid_r.tolist(), mid_c.tolist()):
        heapq.heappush(pq, (float(arr[r, c]), r, c))

    # 2. Fast-fire multi-cell continuous Dijkstra propagation within [t_start, t_end]
    while pq:
        t_cur, r, c = heapq.heappop(pq)
        if t_cur > t_end:
            break
        if t_cur > float(arr[r, c]) + 1e-6:
            continue
        r_head_s = float(ros_head_ms[r, c])
        e_s = float(eccentricity[r, c])
        hu_s = float(head_u[r, c])
        hv_s = float(head_v[r, c])
        avail_dt = t_end - t_cur

        for dr, dc, dist_cells, du, dv in NEIGHBORS_16:
            nr, nc = r + dr, c + dc
            if nr < 0 or nr >= h or nc < 0 or nc >= w:
                continue
            if not burnable_mask[nr, nc]:
                continue
            cos_s = hu_s * du + hv_s * dv
            ros_s = r_head_s * (1.0 - e_s) / max(1.0 - e_s * cos_s, 1e-4)
            r_head_d = float(ros_head_ms[nr, nc])
            e_d = float(eccentricity[nr, nc])
            cos_d = float(head_u[nr, nc]) * du + float(head_v[nr, nc]) * dv
            ros_d = r_head_d * (1.0 - e_d) / max(1.0 - e_d * cos_d, 1e-4)
            if ros_s <= min_ros_ms or ros_d <= min_ros_ms:
                continue
            dist_m = dist_cells * resolution_m
            dt_edge_min = 0.5 * dist_m * (1.0 / ros_s + 1.0 / ros_d) / 60.0
            rate = 1.0 / dt_edge_min
            t_new = t_cur + dt_edge_min
            if t_new <= t_end + 1e-4 and t_new < float(arr[nr, nc]):
                arr[nr, nc] = np.float32(min(t_new, t_end))
                prog[nr, nc] = np.float32(1.0)
                heapq.heappush(pq, (float(arr[nr, nc]), nr, nc))
            elif arr[nr, nc] > t_end and avail_dt > 0.0:
                # Partial progress earned during the remainder of this step
                inc = rate * avail_dt
                if inc > float(prog[nr, nc]):
                    prog[nr, nc] = np.float32(min(0.999999, inc))

    return arr


class BasePropagationModel(ABC):
    name: str = "base"

    @abstractmethod
    def step(self, arrival_time_min: np.ndarray, inputs: StepInputs) -> np.ndarray:
        """Advance `arrival_time_min` in-place over `[t_start_min, t_start_min + dt_min]`."""

    @abstractmethod
    def get_params(self) -> dict[str, Any]:
        """Return serializable model configuration."""


class PersistenceModel(BasePropagationModel):
    """Zero-growth baseline: fire perimeter remains identical to initial state."""

    name = "persistence"

    def step(self, arrival_time_min: np.ndarray, inputs: StepInputs) -> np.ndarray:
        _ = inputs
        return arrival_time_min

    def get_params(self) -> dict[str, Any]:
        return {"model": self.name}


class IsotropicCAModel(BasePropagationModel):
    """Simplified isotropic fuel-gated spread baseline (travel-time solved, no wind/slope)."""

    name = "isotropic_ca"

    def __init__(self, base_ros_ms: float = 0.025) -> None:
        self.base_ros_ms = float(base_ros_ms)

    def step(self, arrival_time_min: np.ndarray, inputs: StepInputs) -> np.ndarray:
        h, w = arrival_time_min.shape
        ros = np.where(inputs.burnable_mask, self.base_ros_ms, 0.0).astype(np.float32)
        if inputs.retardant_damping is not None:
            ros *= np.clip(inputs.retardant_damping, 0.0, 1.0)
        if inputs.stochastic_sigma > 0 and inputs.rng is not None:
            noise = np.exp(inputs.rng.normal(0.0, inputs.stochastic_sigma, size=(h, w))).astype(np.float32)
            ros *= noise
        ecc = np.zeros((h, w), dtype=np.float32)
        hu = np.zeros((h, w), dtype=np.float32)
        hv = np.ones((h, w), dtype=np.float32)
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros((h, w), dtype=np.float32)
        return _advance_travel_time_wavefront(
            arrival_time_min, prog, inputs.burnable_mask, ros, ecc, hu, hv,
            inputs.t_start_min, inputs.t_start_min + inputs.dt_min, inputs.resolution_m,
        )

    def get_params(self) -> dict[str, Any]:
        return {"model": self.name, "base_ros_ms": self.base_ros_ms}


class AnisotropicCAModel(BasePropagationModel):
    """Empirical wind-, slope-, and moisture-aware anisotropic model (NOT Rothermel).

    Uses an exponential directional speed amplification paired with the 16-neighbor
    continuous travel-time wavefront solver.
    """

    name = "anisotropic_ca"

    def __init__(
        self,
        base_ros_ms: float = 0.025,
        wind_coeff: float = 0.14,
        slope_coeff: float = 2.0,
        moisture_coeff: float = 0.04,
        max_eccentricity: float = 0.85,
        max_ros_ms: float = 3.0,
    ) -> None:
        self.base_ros_ms = float(base_ros_ms)
        self.wind_coeff = float(wind_coeff)
        self.slope_coeff = float(slope_coeff)
        self.moisture_coeff = float(moisture_coeff)
        self.max_eccentricity = float(max_eccentricity)
        self.max_ros_ms = float(max_ros_ms)

    def step(self, arrival_time_min: np.ndarray, inputs: StepInputs) -> np.ndarray:
        h, w = arrival_time_min.shape
        ws = np.clip(np.nan_to_num(inputs.wind_speed_ms, nan=0.0), 0.0, 60.0)
        wd = np.deg2rad(np.nan_to_num(inputs.wind_dir_from_deg, nan=0.0))
        slp = np.clip(np.nan_to_num(inputs.slope_deg, nan=0.0), 0.0, 75.0)
        asp_ok = np.isfinite(inputs.aspect_deg) & (slp > 0.1)
        asp = np.deg2rad(np.where(asp_ok, inputs.aspect_deg, 0.0))
        m1 = np.clip(np.nan_to_num(inputs.dead_fm_1h_pct, nan=10.0), 0.0, 100.0)
        if inputs.water_moisture_bonus_pct is not None:
            m1 = m1 + inputs.water_moisture_bonus_pct

        # Meteorological FROM -> TO vector + upslope vector
        wu = -self.wind_coeff * ws * np.sin(wd)
        wv = -self.wind_coeff * ws * np.cos(wd)
        tan_s = np.tan(np.deg2rad(slp))
        su = np.where(asp_ok, -self.slope_coeff * (tan_s ** 2) * np.sin(asp), 0.0)
        sv = np.where(asp_ok, -self.slope_coeff * (tan_s ** 2) * np.cos(asp), 0.0)

        cu, cv = wu + su, wv + sv
        mag = np.hypot(cu, cv)
        hu = np.where(mag > 1e-6, cu / np.maximum(mag, 1e-6), 0.0).astype(np.float32)
        hv = np.where(mag > 1e-6, cv / np.maximum(mag, 1e-6), 1.0).astype(np.float32)

        ros = (
            self.base_ros_ms
            * np.exp(-self.moisture_coeff * m1)
            * np.exp(np.clip(mag, 0.0, 4.0))
        ).astype(np.float32)
        ros = np.where(inputs.burnable_mask, np.clip(ros, 0.0, self.max_ros_ms), 0.0)
        if inputs.retardant_damping is not None:
            ros *= np.clip(inputs.retardant_damping, 0.0, 1.0)
        if inputs.stochastic_sigma > 0 and inputs.rng is not None:
            ros *= np.exp(inputs.rng.normal(0.0, inputs.stochastic_sigma, size=(h, w))).astype(np.float32)

        ecc = np.clip(np.tanh(0.6 * mag) * self.max_eccentricity, 0.0, self.max_eccentricity).astype(np.float32)
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros((h, w), dtype=np.float32)
        return _advance_travel_time_wavefront(
            arrival_time_min, prog, inputs.burnable_mask, ros, ecc, hu, hv,
            inputs.t_start_min, inputs.t_start_min + inputs.dt_min, inputs.resolution_m,
        )

    def get_params(self) -> dict[str, Any]:
        return {
            "model": self.name,
            "base_ros_ms": self.base_ros_ms,
            "wind_coeff": self.wind_coeff,
            "slope_coeff": self.slope_coeff,
            "moisture_coeff": self.moisture_coeff,
            "max_eccentricity": self.max_eccentricity,
            "max_ros_ms": self.max_ros_ms,
        }


class RothermelTravelTimeModel(BasePropagationModel):
    """Rothermel (1972) + Scott & Burgan (2005) ROS paired with 16-neighbor wavefront solver."""

    name = "rothermel_travel_time"

    def __init__(self, params: RothermelParams | None = None) -> None:
        self.params = params or RothermelParams()
        self._last_weather_key: int | None = None
        self._last_field: Any = None

    def clear_cache(self) -> None:
        self._last_weather_key = None
        self._last_field = None

    def step(self, arrival_time_min: np.ndarray, inputs: StepInputs) -> np.ndarray:
        # Cache Rothermel field across identical hourly weather substeps (zero-loss 6x speedup).
        can_cache = (
            inputs.stochastic_sigma == 0.0
            and inputs.retardant_damping is None
            and inputs.water_moisture_bonus_pct is None
        )
        cache_key = None
        if can_cache:
            cache_key = (
                id(inputs.wind_speed_ms),
                id(inputs.wind_dir_from_deg),
                id(inputs.dead_fm_1h_pct),
                id(inputs.burnable_mask),
                id(inputs.fuel_arrays),
            )
        if can_cache and cache_key == self._last_weather_key and self._last_field is not None:
            field = self._last_field
        else:
            field = compute_rothermel_field(
                fuel_arrays=inputs.fuel_arrays,
                burnable_mask=inputs.burnable_mask,
                slope_deg=inputs.slope_deg,
                aspect_deg=inputs.aspect_deg,
                wind_speed_20ft_ms=inputs.wind_speed_ms,
                wind_dir_from_deg=inputs.wind_dir_from_deg,
                dead_fm_1h_pct=inputs.dead_fm_1h_pct,
                dead_fm_10h_pct=inputs.dead_fm_10h_pct,
                dead_fm_100h_pct=inputs.dead_fm_100h_pct,
                live_herb_fm_pct=inputs.live_herb_fm_pct,
                live_woody_fm_pct=inputs.live_woody_fm_pct,
                canopy_cover_pct=inputs.canopy_cover_pct,
                water_moisture_bonus_pct=inputs.water_moisture_bonus_pct,
                retardant_damping=inputs.retardant_damping,
                params=self.params,
            )
            if can_cache:
                self._last_weather_key = cache_key
                self._last_field = field
        ros = field.ros_head_ms
        if inputs.stochastic_sigma > 0 and inputs.rng is not None:
            noise = np.exp(
                inputs.rng.normal(0.0, inputs.stochastic_sigma, size=ros.shape)
            ).astype(np.float32)
            ros = np.clip(ros * noise, 0.0, self.params.max_ros_ms)
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros(ros.shape, dtype=np.float32)
        return _advance_travel_time_wavefront(
            arrival_time_min,
            prog,
            inputs.burnable_mask,
            ros,
            field.eccentricity,
            field.head_dir_u,
            field.head_dir_v,
            inputs.t_start_min,
            inputs.t_start_min + inputs.dt_min,
            inputs.resolution_m,
        )

    def get_params(self) -> dict[str, Any]:
        return {"model": self.name, **self.params.__dict__}
