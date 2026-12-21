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
        (-1, 0),
        (1, 0),
        (0, -1),
        (0, 1),
        (-1, -1),
        (-1, 1),
        (1, -1),
        (1, 1),
        # 8 knight-move (26.6/63.4 deg intermediate azimuths)
        (-2, -1),
        (-2, 1),
        (2, -1),
        (2, 1),
        (-1, -2),
        (-1, 2),
        (1, -2),
        (1, 2),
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
    burn_duration_min: float = math.inf


# Optional acceleration of exactly the same scalar reference implementation.
try:
    from numba import njit
except ImportError:

    def njit(**kwargs):
        return lambda fn: fn


@njit(cache=True)
def _advance_travel_time_wavefront(
    arrival_time_min,
    cell_progress,
    burnable_mask,
    ros_head_ms,
    eccentricity,
    head_u,
    head_v,
    t_start_min,
    t_end_min,
    resolution_m,
    burn_duration_min=math.inf,
):
    """Advance directed edges in a piecewise constant field.

    Progress is fractional distance indexed by (outgoing direction, source row,
    source column). Only a burning source launches a new edge. Already moving
    fronts can complete slow crossings after the source has been consumed.
    """
    arr, progress = arrival_time_min, cell_progress
    h, w = arr.shape
    if (
        burnable_mask.shape != arr.shape
        or ros_head_ms.shape != arr.shape
        or eccentricity.shape != arr.shape
        or head_u.shape != arr.shape
        or head_v.shape != arr.shape
    ):
        raise ValueError("Invalid field shape")
    if progress.shape != (16, h, w):
        raise ValueError("Expected directed progress (16,H,W)")
    if t_end_min <= t_start_min:
        return arr
    # A negative first slot marks a source with no remaining destinations.
    # Cumulative arrivals and hard barriers are permanent until reset.
    # Seed and clear to fix the heterogeneous heap tuple type for Numba.
    pq = [(0.0, 0, 0)]
    pq.pop()
    for r in range(h):
        for c in range(w):
            if arr[r, c] <= t_start_min and progress[0, r, c] >= 0 and burnable_mask[r, c]:
                pq.append((t_start_min * 1.0, r, c))
    # Initial queue keys have identical times and row-major tie order.
    while pq:
        t, r, c = heapq.heappop(pq)
        if t > max(t_start_min, arr[r, c]):
            continue
        launching = t < arr[r, c] + burn_duration_min
        remaining = False
        for k in range(16):
            dr, dc, dist, du, dv = NEIGHBORS_16[k]
            y, x = r + dr, c + dc
            if y < 0 or y >= h or x < 0 or x >= w or arr[y, x] <= t:
                continue
            if not burnable_mask[y, x]:
                progress[k, r, c] = 0.0
                continue
            fraction = progress[k, r, c]
            if not launching and fraction == 0.0:
                continue
            # Conservative supercover. A diagonal touches two corners. A
            # knight crosses both central cells along its longer dimension.
            if dr and dc:
                a, b, i, j = r, x, y, c
                if abs(dr) == 2:
                    a = i = (r + y) // 2
                elif abs(dc) == 2:
                    b = j = (c + x) // 2
                if not burnable_mask[a, b] or not burnable_mask[i, j]:
                    progress[k, r, c] = 0.0
                    continue
                if not (ros_head_ms[a, b] > 0 and ros_head_ms[i, j] > 0):
                    remaining = True
                    continue
            remaining = True
            # Evaluate the SAME forward dot product at both endpoints.
            inverse_speed = 0.0
            for row, col in ((r, c), (y, x)):
                e = eccentricity[row, col]
                speed = ros_head_ms[row, col]
                if not (speed > 0 and 0 <= e < 1):
                    inverse_speed = math.inf
                    break
                dot = min(1.0, max(-1.0, du * head_u[row, col] + dv * head_v[row, col]))
                inverse_speed += (1.0 - e * dot) / (speed * (1.0 - e))
            travel = dist * resolution_m * inverse_speed / 120.0
            if not math.isfinite(travel) or travel <= 0:
                continue
            candidate = t + (1.0 - fraction) * travel
            if candidate <= t_end_min + 1e-10:
                candidate = min(candidate, t_end_min)
                if candidate < arr[y, x]:
                    arr[y, x] = candidate
                    heapq.heappush(pq, (candidate, y, x))
            else:
                progress[k, r, c] = fraction + (t_end_min - t) / travel
        if not remaining:
            progress[0, r, c] = -1.0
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
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros((16, h, w))
        return _advance_travel_time_wavefront(
            arrival_time_min,
            prog,
            inputs.burnable_mask,
            ros,
            ecc,
            hu,
            hv,
            inputs.t_start_min,
            inputs.t_start_min + inputs.dt_min,
            inputs.resolution_m,
            inputs.burn_duration_min,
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
        asp_ok = np.isfinite(inputs.aspect_deg) & (inputs.aspect_deg >= 0) & (slp > 0)
        asp = np.deg2rad(np.where(asp_ok, inputs.aspect_deg, 0.0))
        m1 = np.clip(np.nan_to_num(inputs.dead_fm_1h_pct, nan=10.0), 0.0, 100.0)
        if inputs.water_moisture_bonus_pct is not None:
            m1 = m1 + inputs.water_moisture_bonus_pct

        # Meteorological FROM -> TO vector + upslope vector
        wu = -self.wind_coeff * ws * np.sin(wd)
        wv = -self.wind_coeff * ws * np.cos(wd)
        tan_s = np.tan(np.deg2rad(slp))
        su = np.where(asp_ok, -self.slope_coeff * (tan_s**2) * np.sin(asp), 0.0)
        sv = np.where(asp_ok, -self.slope_coeff * (tan_s**2) * np.cos(asp), 0.0)

        cu, cv = wu + su, wv + sv
        mag = np.hypot(cu, cv)
        hu = np.where(mag > 1e-6, cu / np.maximum(mag, 1e-6), 0.0).astype(np.float32)
        hv = np.where(mag > 1e-6, cv / np.maximum(mag, 1e-6), 1.0).astype(np.float32)

        ros = (
            self.base_ros_ms * np.exp(-self.moisture_coeff * m1) * np.exp(np.clip(mag, 0.0, 4.0))
        ).astype(np.float32)
        ros = np.where(inputs.burnable_mask, np.clip(ros, 0.0, self.max_ros_ms), 0.0)
        if inputs.retardant_damping is not None:
            ros *= np.clip(inputs.retardant_damping, 0.0, 1.0)
        if inputs.stochastic_sigma > 0 and inputs.rng is not None:
            ros *= np.exp(inputs.rng.normal(0.0, inputs.stochastic_sigma, size=(h, w))).astype(np.float32)

        ecc = np.clip(np.tanh(0.6 * mag) * self.max_eccentricity, 0.0, self.max_eccentricity).astype(
            np.float32
        )
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros((16, h, w))
        return _advance_travel_time_wavefront(
            arrival_time_min,
            prog,
            inputs.burnable_mask,
            ros,
            ecc,
            hu,
            hv,
            inputs.t_start_min,
            inputs.t_start_min + inputs.dt_min,
            inputs.resolution_m,
            inputs.burn_duration_min,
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
        self._last_weather_key = None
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
            # Object IDs can be reused and callers may mutate weather in place.
            cache_key = (
                self.params,
                *(
                    (a.dtype, a.tobytes()) if a is not None else None
                    for a in (
                        inputs.wind_speed_ms,
                        inputs.wind_dir_from_deg,
                        inputs.dead_fm_1h_pct,
                        inputs.dead_fm_10h_pct,
                        inputs.dead_fm_100h_pct,
                        inputs.live_herb_fm_pct,
                        inputs.live_woody_fm_pct,
                        inputs.slope_deg,
                        inputs.aspect_deg,
                        inputs.canopy_cover_pct,
                        inputs.burnable_mask,
                        *inputs.fuel_arrays.values(),
                    )
                ),
                inputs.burnable_mask.shape,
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
            noise = np.exp(inputs.rng.normal(0.0, inputs.stochastic_sigma, size=ros.shape)).astype(
                np.float32
            )
            ros = np.clip(ros * noise, 0.0, self.params.max_ros_ms)
        prog = inputs.cell_progress if inputs.cell_progress is not None else np.zeros((16, *ros.shape))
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
            inputs.burn_duration_min,
        )

    def get_params(self) -> dict[str, Any]:
        return {"model": self.name, **self.params.__dict__}
