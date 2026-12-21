"""Unified deterministic wildfire simulation environment (64 x 64, 100 m, 10 min).

Supports:
- Multi-source initial fire states.
- Terrain elevation, slope, aspect, fuel models (FBFM40), non-burnable & missing masks.
- Dynamic weather (wind, temperature, dead/live fuel moisture).
- Discrete states (UNBURNED=0, BURNING=1, BURNED=2, NON_BURNABLE=3, INVALID=4).
- Continuous fire arrival times, active fire-front tracking, boundary-crossing indicators.
- Reproducible stochasticity via explicit seed.
- Stable `InterventionBuffer` interface for future CONTAIN development.
- Full `reset()`, `step()`, `rollout()`, `serialize()`, and `deserialize()`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from fireline.core.constants import (
    GRID_HEIGHT,
    GRID_WIDTH,
    SPATIAL_RESOLUTION_M,
    TIME_STEP_MINUTES,
)
from fireline.react.fuel_models import build_fuel_arrays
from fireline.react.interventions import InterventionActionType, InterventionBuffer
from fireline.react.models import BasePropagationModel, StepInputs

# Cell state codes
STATE_UNBURNED = np.uint8(0)
STATE_BURNING = np.uint8(1)
STATE_BURNED = np.uint8(2)
STATE_NON_BURNABLE = np.uint8(3)
STATE_INVALID = np.uint8(4)


@dataclass
class WeatherState:
    """Instantaneous gridded dynamic weather for one 10-minute step."""

    wind_speed_ms: np.ndarray
    wind_dir_from_deg: np.ndarray
    dead_fm_1h_pct: np.ndarray
    dead_fm_10h_pct: np.ndarray
    dead_fm_100h_pct: np.ndarray
    live_herb_fm_pct: np.ndarray
    live_woody_fm_pct: np.ndarray
    temperature_c: np.ndarray | None = None


@dataclass
class SimulationScenario:
    """Immutable static terrain/fuel setup + initial fire state for one episode."""

    elevation_m: np.ndarray
    slope_deg: np.ndarray
    aspect_deg: np.ndarray
    fuel_code_40: np.ndarray
    initial_fire_mask: np.ndarray  # (H, W) bool (supports multi-source ignition)
    operational_valid_mask: np.ndarray | None = None
    canopy_cover_pct: np.ndarray | None = None
    resolution_m: float = SPATIAL_RESOLUTION_M
    time_step_min: float = float(TIME_STEP_MINUTES)
    burn_duration_min: float = 120.0  # Cells transition BURNING -> BURNED after 2h


class WildfireSimEnv:
    """Deterministic, extensible 64x64 @ 100m, 10-min wildfire simulation environment."""

    def __init__(
        self,
        scenario: SimulationScenario,
        model: BasePropagationModel,
        seed: int | None = None,
        stochastic_sigma: float = 0.0,
        n_substeps: int = 1,
    ) -> None:
        h, w = scenario.elevation_m.shape
        if (h, w) != (GRID_HEIGHT, GRID_WIDTH) and (h <= 0 or w <= 0):
            raise ValueError(f"Invalid grid shape: {(h, w)}")
        for name, arr in (
            ("slope_deg", scenario.slope_deg),
            ("aspect_deg", scenario.aspect_deg),
            ("fuel_code_40", scenario.fuel_code_40),
            ("initial_fire_mask", scenario.initial_fire_mask),
        ):
            if arr.shape != (h, w):
                raise ValueError(f"{name} shape {arr.shape} != expected {(h, w)}")
        for layer in (scenario.operational_valid_mask, scenario.canopy_cover_pct):
            if layer is not None and layer.shape != (h, w):
                raise ValueError("Optional grid shape mismatch")
        durations = (scenario.time_step_min, scenario.burn_duration_min, scenario.resolution_m)
        if (
            not all(np.isfinite(v) and v > 0 for v in durations)
            or n_substeps < 1
            or n_substeps != int(n_substeps)
        ):
            raise ValueError("resolution_m, time_step_min, and n_substeps must be positive")

        self.scenario = scenario
        self.model = model
        self.height = h
        self.width = w
        self.seed = seed
        self.stochastic_sigma = float(max(0.0, stochastic_sigma))
        self.n_substeps = int(n_substeps)

        if scenario.operational_valid_mask is not None:
            self.valid_mask = scenario.operational_valid_mask.astype(bool).copy()
        else:
            self.valid_mask = np.isfinite(scenario.elevation_m) & np.isfinite(scenario.slope_deg)

        self.valid_mask &= np.isfinite(scenario.elevation_m) & np.isfinite(scenario.slope_deg)
        self.fuel_arrays, self.static_burnable, self.n_unmapped_fuel_codes = build_fuel_arrays(
            scenario.fuel_code_40, valid_mask=self.valid_mask
        )
        self.interventions = InterventionBuffer(h, w)
        self.rng = np.random.default_rng(seed)

        # Dynamic state initialized by reset()
        self.step_index: int = 0
        self.time_min: float = 0.0
        self.arrival_time_min: np.ndarray = np.full((h, w), np.inf, dtype=np.float64)
        self.cell_progress: np.ndarray = np.zeros((16, h, w), dtype=np.float64)
        self.state: np.ndarray = np.zeros((h, w), dtype=np.uint8)
        self.boundary_contact_steps: int = 0
        self.first_boundary_contact_step: int | None = None
        self.reset()

    def reset(self, seed: int | None = None) -> dict[str, Any]:
        """Reset simulation strictly to initial fire state and clear interventions."""
        if seed is not None:
            self.seed = seed
        self.rng = np.random.default_rng(self.seed)
        self.step_index = 0
        self.time_min = 0.0
        self.interventions.reset()
        self.arrival_time_min = np.full((self.height, self.width), np.inf, dtype=np.float64)
        self.cell_progress = np.zeros((16, self.height, self.width), dtype=np.float64)
        init_fire = self.scenario.initial_fire_mask.astype(bool)
        self.arrival_time_min[init_fire] = 0.0
        self.boundary_contact_steps = 0
        self.first_boundary_contact_step = None
        if hasattr(self.model, "clear_cache"):
            self.model.clear_cache()
        self._update_discrete_state()
        return self.get_observation()

    def _effective_burnable_mask(self) -> np.ndarray:
        return self.valid_mask & self.static_burnable & (~self.interventions.firebreak_mask)

    def _update_discrete_state(self) -> None:
        st = np.full((self.height, self.width), STATE_UNBURNED, dtype=np.uint8)
        eligible = self._effective_burnable_mask()
        st[~eligible] = STATE_NON_BURNABLE
        st[~self.valid_mask] = STATE_INVALID
        arrived = np.isfinite(self.arrival_time_min) & (self.arrival_time_min <= self.time_min)
        burning = (
            arrived & eligible & ((self.time_min - self.arrival_time_min) < self.scenario.burn_duration_min)
        )
        burned = arrived & (~burning)
        st[burned] = STATE_BURNED
        st[burning] = STATE_BURNING
        self.state = st

    @property
    def active_front_mask(self) -> np.ndarray:
        """Burning cells adjacent (4-connected) to at least one unburned burnable cell."""
        burning = self.state == STATE_BURNING
        unb = self.state == STATE_UNBURNED
        if not burning.any() or not unb.any():
            return np.zeros((self.height, self.width), dtype=bool)
        adj = np.zeros_like(unb)
        adj[1:, :] |= unb[:-1, :]
        adj[:-1, :] |= unb[1:, :]
        adj[:, 1:] |= unb[:, :-1]
        adj[:, :-1] |= unb[:, 1:]
        return burning & adj

    @property
    def burned_or_burning_mask(self) -> np.ndarray:
        return (self.state == STATE_BURNING) | (self.state == STATE_BURNED)

    @property
    def boundary_crossed(self) -> bool:
        return self.boundary_contact_steps > 0

    def apply_intervention(
        self,
        action_type: InterventionActionType | str,
        rows: list[int] | np.ndarray,
        cols: list[int] | np.ndarray,
        strength: float = 1.0,
    ) -> int:
        r, c = np.asarray(rows).ravel(), np.asarray(cols).ravel()
        if r.size != c.size or not np.all(np.isfinite(r)) or not np.all(np.isfinite(c)):
            raise ValueError("Expected paired finite coordinates")
        if np.any(r != np.floor(r)) or np.any(c != np.floor(c)):
            raise ValueError("Expected integer coordinates")
        ok = (r >= 0) & (r < self.height) & (c >= 0) & (c < self.width)
        r, c = r[ok].astype(int), c[ok].astype(int)
        allowed = self._effective_burnable_mask()[r, c] & (self.state[r, c] != STATE_BURNED)
        if InterventionActionType(action_type) == InterventionActionType.CONTROL_LINE:
            allowed &= self.state[r, c] == STATE_UNBURNED
        rows, cols = r[allowed], c[allowed]
        count = self.interventions.apply(
            action_type=action_type,
            rows=rows,
            cols=cols,
            strength=strength,
            step_index=self.step_index,
        )
        self._update_discrete_state()
        return count

    def step(self, weather: WeatherState) -> dict[str, Any]:
        """Advance simulation by one external step (default 10 min) with optional substeps."""
        if any(a is not None and a.shape != self.state.shape for a in vars(weather).values()):
            raise ValueError("Weather grid shape mismatch")
        sub_dt = self.scenario.time_step_min / self.n_substeps
        eff_burnable = self._effective_burnable_mask()

        for sub in range(self.n_substeps):
            inp = StepInputs(
                t_start_min=self.time_min,
                dt_min=sub_dt,
                resolution_m=self.scenario.resolution_m,
                fuel_arrays=self.fuel_arrays,
                burnable_mask=eff_burnable,
                slope_deg=self.scenario.slope_deg,
                aspect_deg=self.scenario.aspect_deg,
                wind_speed_ms=weather.wind_speed_ms,
                wind_dir_from_deg=weather.wind_dir_from_deg,
                dead_fm_1h_pct=weather.dead_fm_1h_pct,
                dead_fm_10h_pct=weather.dead_fm_10h_pct,
                dead_fm_100h_pct=weather.dead_fm_100h_pct,
                live_herb_fm_pct=weather.live_herb_fm_pct,
                live_woody_fm_pct=weather.live_woody_fm_pct,
                cell_progress=self.cell_progress,
                burn_duration_min=self.scenario.burn_duration_min,
                canopy_cover_pct=self.scenario.canopy_cover_pct,
                retardant_damping=(
                    self.interventions.retardant_damping if self.interventions.has_retardant else None
                ),
                water_moisture_bonus_pct=(
                    self.interventions.water_moisture_bonus_pct if self.interventions.has_water else None
                ),
                rng=self.rng if self.stochastic_sigma > 0 else None,
                stochastic_sigma=self.stochastic_sigma,
            )
            self.arrival_time_min = self.model.step(self.arrival_time_min, inp)
            self.time_min = (self.step_index + (sub + 1) / self.n_substeps) * self.scenario.time_step_min
            self.interventions.step_decay(sub_dt)

        self.step_index += 1
        self._update_discrete_state()

        # Check boundary contact
        bmask = self.burned_or_burning_mask
        touches = bool(bmask[0, :].any() or bmask[-1, :].any() or bmask[:, 0].any() or bmask[:, -1].any())
        if touches:
            self.boundary_contact_steps += 1
            if self.first_boundary_contact_step is None:
                self.first_boundary_contact_step = self.step_index
        return self.get_observation()

    def get_observation(self) -> dict[str, Any]:
        bmask = self.burned_or_burning_mask
        cell_km2 = (self.scenario.resolution_m * self.scenario.resolution_m) / 1_000_000.0
        return {
            "step_index": self.step_index,
            "time_min": self.time_min,
            "state": self.state.copy(),
            "arrival_time_min": self.arrival_time_min.copy(),
            "burned_mask": bmask,
            "active_front_mask": self.active_front_mask,
            "burned_cells": int(bmask.sum()),
            "burned_area_km2": float(bmask.sum() * cell_km2),
            "boundary_crossed": self.boundary_crossed,
            "boundary_contact_steps": self.boundary_contact_steps,
        }

    def serialize(self) -> dict[str, Any]:
        """Serialize dynamic simulation state for checkpointing and replay."""
        return {
            "step_index": self.step_index,
            "time_min": self.time_min,
            "seed": self.seed,
            "rng_state": self.rng.bit_generator.state,
            "arrival_time_min": self.arrival_time_min.copy(),
            "cell_progress": self.cell_progress.copy(),
            "boundary_contact_steps": self.boundary_contact_steps,
            "first_boundary_contact_step": self.first_boundary_contact_step,
            "interventions": self.interventions.serialize(),
        }

    def deserialize(self, payload: dict[str, Any]) -> None:
        """Restore exact dynamic simulation state from `serialize()` output."""
        if np.shape(payload["arrival_time_min"]) != (self.height, self.width):
            raise ValueError("Arrival grid shape mismatch")
        if np.shape(payload["cell_progress"]) != (16, self.height, self.width):
            raise ValueError("Checkpoint requires directed edge progress")
        self.step_index = int(payload["step_index"])
        self.time_min = float(payload["time_min"])
        self.seed = payload["seed"]
        self.rng.bit_generator.state = payload["rng_state"]
        self.arrival_time_min = np.asarray(payload["arrival_time_min"], dtype=np.float64).copy()
        self.cell_progress = np.asarray(payload["cell_progress"], dtype=np.float64).copy()
        self.boundary_contact_steps = int(payload["boundary_contact_steps"])
        self.first_boundary_contact_step = payload["first_boundary_contact_step"]
        self.interventions = InterventionBuffer.deserialize(payload["interventions"])
        self._update_discrete_state()
