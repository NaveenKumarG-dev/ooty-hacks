"""Extensible intervention interface reserved for future CONTAIN development.

Defines action types and spatial suppression buffers (firebreaks, retardant,
water moisture additions) applied cleanly inside `WildfireSimEnv` without
implementing any firefighting agents or optimization policies in Phase 2.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class InterventionActionType(str, Enum):
    CONTROL_LINE = "control_line"
    RETARDANT = "retardant"
    WATER = "water"
    BURNOUT = "burnout"


@dataclass(slots=True)
class InterventionRecord:
    step_index: int
    action_type: InterventionActionType
    rows: list[int]
    cols: list[int]
    strength: float


@dataclass
class InterventionBuffer:
    """Spatial suppression state coupled to `WildfireSimEnv`."""

    height: int
    width: int
    retardant_half_life_min: float = 240.0
    water_half_life_min: float = 90.0

    firebreak_mask: np.ndarray = field(init=False)
    retardant_damping: np.ndarray = field(init=False)  # multiplier in [0, 1]; 1.0 = no effect
    water_moisture_bonus_pct: np.ndarray = field(init=False)  # additive % moisture
    history: list[InterventionRecord] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.firebreak_mask = np.zeros((self.height, self.width), dtype=bool)
        self.retardant_damping = np.ones((self.height, self.width), dtype=np.float32)
        self.water_moisture_bonus_pct = np.zeros((self.height, self.width), dtype=np.float32)
        self.history.clear()

    @property
    def has_water(self):
        return bool(self.water_moisture_bonus_pct.any())

    @property
    def has_retardant(self):
        return bool((self.retardant_damping < 1.0).any())

    def apply(
        self,
        action_type: InterventionActionType | str,
        rows: list[int] | np.ndarray,
        cols: list[int] | np.ndarray,
        strength: float = 1.0,
        step_index: int = 0,
    ) -> int:
        """Apply a suppression action to valid in-bounds cells; returns count modified."""
        act = InterventionActionType(action_type)
        r_arr = np.asarray(rows, dtype=np.int32).ravel()
        c_arr = np.asarray(cols, dtype=np.int32).ravel()
        if r_arr.size != c_arr.size:
            raise ValueError("rows and cols must have identical length")
        in_bounds = (r_arr >= 0) & (r_arr < self.height) & (c_arr >= 0) & (c_arr < self.width)
        rr, cc = r_arr[in_bounds], c_arr[in_bounds]
        if rr.size == 0:
            return 0
        s = (
            float(np.clip(strength, 0.0, 1.0))
            if act in (InterventionActionType.RETARDANT, InterventionActionType.CONTROL_LINE)
            else float(max(0.0, strength))
        )

        if not np.isfinite(strength):
            raise ValueError("Non-finite intervention strength")
        if s == 0:
            return 0
        rr, cc = np.unique(np.stack((rr, cc)), axis=1)
        if act == InterventionActionType.CONTROL_LINE:
            self.firebreak_mask[rr, cc] = True
        elif act == InterventionActionType.RETARDANT:
            # Strength 1.0 -> full block (0.0 multiplier); strength 0.6 -> 0.4 multiplier
            new_mult = np.float32(1.0 - s)
            self.retardant_damping[rr, cc] = np.minimum(self.retardant_damping[rr, cc], new_mult)
        elif act == InterventionActionType.WATER:
            # Adds temporary surface moisture (%) capped at 150%
            self.water_moisture_bonus_pct[rr, cc] = np.minimum(
                150.0, self.water_moisture_bonus_pct[rr, cc] + np.float32(s)
            )
        elif act == InterventionActionType.BURNOUT:
            raise NotImplementedError("Burnout requires explicit ignition and consumption dynamics")

        self.history.append(
            InterventionRecord(
                step_index=step_index,
                action_type=act,
                rows=rr.tolist(),
                cols=cc.tolist(),
                strength=s,
            )
        )
        return int(rr.size)

    def step_decay(self, dt_minutes: float) -> None:
        """Apply physical evaporation/decay to transient retardant and water buffers."""
        if dt_minutes <= 0:
            return
        if self.has_retardant and self.retardant_half_life_min > 0:
            decay_r = float(0.5 ** (dt_minutes / self.retardant_half_life_min))
            # Multiplier relaxes back toward 1.0
            self.retardant_damping = (1.0 - (1.0 - self.retardant_damping) * np.float32(decay_r)).astype(
                np.float32
            )
            self.retardant_damping[self.retardant_damping > 1.0 - 1e-4] = 1.0
        if self.has_water and self.water_half_life_min > 0:
            decay_w = float(0.5 ** (dt_minutes / self.water_half_life_min))
            self.water_moisture_bonus_pct = (self.water_moisture_bonus_pct * np.float32(decay_w)).astype(
                np.float32
            )

            self.water_moisture_bonus_pct[self.water_moisture_bonus_pct < 0.01] = 0.0

    def serialize(self) -> dict[str, Any]:
        return {
            "height": self.height,
            "width": self.width,
            "retardant_half_life_min": self.retardant_half_life_min,
            "water_half_life_min": self.water_half_life_min,
            "firebreak_mask": self.firebreak_mask.copy(),
            "retardant_damping": self.retardant_damping.copy(),
            "water_moisture_bonus_pct": self.water_moisture_bonus_pct.copy(),
            "history": [asdict(record) for record in self.history],
            "n_records": len(self.history),
        }

    @classmethod
    def deserialize(cls, state: dict[str, Any]) -> "InterventionBuffer":
        buf = cls(
            height=int(state["height"]),
            width=int(state["width"]),
            retardant_half_life_min=float(state["retardant_half_life_min"]),
            water_half_life_min=float(state["water_half_life_min"]),
        )
        buf.firebreak_mask = np.asarray(state["firebreak_mask"], dtype=bool).copy()
        buf.retardant_damping = np.asarray(state["retardant_damping"], dtype=np.float32).copy()
        buf.water_moisture_bonus_pct = np.asarray(
            state["water_moisture_bonus_pct"], dtype=np.float32
        ).copy()
        buf.history = [InterventionRecord(**record) for record in state.get("history", [])]
        return buf
