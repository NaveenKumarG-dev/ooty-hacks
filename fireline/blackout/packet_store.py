"""Hard causal as-of packet store preventing temporal and cross-scenario leakage.

Every downstream consumer (weather reconstruction, sensor fusion, state assimilation,
forecasting, containment) MUST retrieve observations solely via `get_available_packets()`.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .config import ALL_SCENARIOS


@dataclass(frozen=True)
class AvailablePackets:
    """Strictly causal packet snapshot available for `(scenario_id, cutoff_step)`."""

    scenario_id: str
    cutoff_step: int
    thermal: pd.DataFrame
    weather: pd.DataFrame


class CausalPacketStore:
    """Read-only causal store enforcing `scenario_id == s AND event_step <= t AND available_step <= t`."""

    def __init__(self, thermal_packets: pd.DataFrame, weather_packets: pd.DataFrame) -> None:
        self._thermal = thermal_packets.copy()
        self._weather = weather_packets.copy()

    def get_available_packets(self, scenario_id: str, cutoff_step: int) -> AvailablePackets:
        """Return defensive copies of packets eligible at `(scenario_id, cutoff_step)`."""
        if scenario_id not in ALL_SCENARIOS:
            raise ValueError(f"Unknown scenario_id: {scenario_id!r}")
        if type(cutoff_step) is not int or cutoff_step < 0:
            raise ValueError(f"Invalid cutoff_step: {cutoff_step!r}")
        tm = (
            (self._thermal["scenario_id"] == scenario_id)
            & (self._thermal["event_step"] <= cutoff_step)
            & (self._thermal["available_step"] <= cutoff_step)
        )
        wm = (
            (self._weather["scenario_id"] == scenario_id)
            & (self._weather["event_step"] <= cutoff_step)
            & (self._weather["available_step"] <= cutoff_step)
        )
        return AvailablePackets(
            scenario_id=scenario_id,
            cutoff_step=cutoff_step,
            thermal=self._thermal.loc[tm].copy().reset_index(drop=True),
            weather=self._weather.loc[wm].copy().reset_index(drop=True),
        )

    def with_perturbed_unavailable(
        self,
        scenario_id: str,
        cutoff_step: int,
        drop_all: bool = False,
        seed: int = 999,
    ) -> "CausalPacketStore":
        """Return a mutated copy altering ONLY packets unavailable at `(scenario_id, cutoff_step)`."""
        tp = self._thermal.copy()
        wp = self._weather.copy()
        t_unavail = (tp["scenario_id"] == scenario_id) & (
            (tp["event_step"] > cutoff_step) | (tp["available_step"] > cutoff_step)
        )
        w_unavail = (wp["scenario_id"] == scenario_id) & (
            (wp["event_step"] > cutoff_step) | (wp["available_step"] > cutoff_step)
        )
        if drop_all:
            tp = tp.loc[~t_unavail].copy()
            wp = wp.loc[~w_unavail].copy()
        else:
            tp.loc[t_unavail, "thermal_norm"] = 0.99
            tp.loc[t_unavail, "is_valid"] = True
            wp.loc[w_unavail, "u_ms"] = 25.0
            wp.loc[w_unavail, "v_ms"] = -25.0
            wp.loc[w_unavail, "wind_valid"] = True
        return CausalPacketStore(tp, wp)
