"""Reusable synthetic observation corruption engine for partial-observability evaluation.

Transforms clean simulated wildfire state trajectories `(T+1, H, W)` and weather histories
into realistic corrupted, delayed, sparse, and conflicting synthetic multi-source packet streams.

Design provenance:
- Generic synthetic source IDs (`SRC_ALPHA`, `SRC_BETA`, `SRC_GAMMA`) — NOT real sensors
  and NOT copied from THE BLACKOUT mission bundle.
- Independent documented defaults (no parameters fitted to CAL01/BLIND01/BLIND02).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SyntheticSourceSpec:
    source_id: str
    report_prob: float  # probability of sampling a burnable cell near front or randomly
    background_frac: float  # fraction of random background cells reported per step
    noise_std: float
    bias: float
    fp_rate: float  # false positive spike rate on unaffected cells
    fn_rate: float  # false negative drop rate on burning cells
    outlier_rate: float  # sentinel (-999) or out-of-bounds rate
    missing_rate: float
    max_delay_steps: int
    quality_mean: float
    report_every_n_steps: int = 1


DEFAULT_SYNTHETIC_SOURCES: tuple[SyntheticSourceSpec, ...] = (
    SyntheticSourceSpec("SRC_ALPHA", 0.35, 0.025, 0.11, 0.00, 0.04, 0.06, 0.03, 0.03, 4, 0.85, 1),
    SyntheticSourceSpec("SRC_BETA", 0.30, 0.020, 0.18, 0.04, 0.10, 0.12, 0.04, 0.04, 6, 0.68, 1),
    SyntheticSourceSpec("SRC_GAMMA", 0.28, 0.030, 0.14, -0.02, 0.06, 0.08, 0.05, 0.03, 5, 0.76, 2),
)


@dataclass(frozen=True)
class CorruptionConfig:
    """Deterministic corruption parameters (zero BLACKOUT-specific calibration)."""

    profile_name: str = "nominal_partial_obs"
    sources: tuple[SyntheticSourceSpec, ...] = DEFAULT_SYNTHETIC_SOURCES
    spatial_blackout_box: tuple[int, int, int, int] | None = None  # (r0, r1, c0, c1)
    temporal_outage_window: tuple[int, int] | None = None  # (t0, t1) inclusive
    correlated_failure_prob: float = 0.0
    conflict_injection_rate: float = 0.0
    duplicate_rate: float = 0.03
    wind_speed_noise_ms: float = 0.8
    wind_dir_noise_deg: float = 10.0
    weather_missing_rate: float = 0.08
    weather_outlier_rate: float = 0.03
    weather_max_delay: int = 3
    abrupt_wind_shift_step: int | None = None
    abrupt_wind_shift_deg: float = 0.0
    moisture_bias: float = 0.0
    n_weather_stations: int = 4
    seed: int = 2026

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_name": self.profile_name,
            "sources": [s.source_id for s in self.sources],
            "spatial_blackout_box": list(self.spatial_blackout_box) if self.spatial_blackout_box else None,
            "temporal_outage_window": list(self.temporal_outage_window) if self.temporal_outage_window else None,
            "correlated_failure_prob": self.correlated_failure_prob,
            "conflict_injection_rate": self.conflict_injection_rate,
            "duplicate_rate": self.duplicate_rate,
            "wind_speed_noise_ms": self.wind_speed_noise_ms,
            "wind_dir_noise_deg": self.wind_dir_noise_deg,
            "weather_missing_rate": self.weather_missing_rate,
            "weather_outlier_rate": self.weather_outlier_rate,
            "weather_max_delay": self.weather_max_delay,
            "abrupt_wind_shift_step": self.abrupt_wind_shift_step,
            "abrupt_wind_shift_deg": self.abrupt_wind_shift_deg,
            "moisture_bias": self.moisture_bias,
            "seed": self.seed,
        }


def corrupt_trajectory(
    scenario_id: str,
    states: np.ndarray,  # (T+1, H, W): 0=unburned, 1=burning, 2=burned/cooled, 3=nonburnable
    wind_speed_ms: np.ndarray,  # (T+1,)
    wind_from_deg: np.ndarray,  # (T+1,)
    temp_c: np.ndarray | None = None,
    humidity_pct: np.ndarray | None = None,
    *,
    config: CorruptionConfig = CorruptionConfig(),
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Generate synthetic thermal & weather observation packets with event/arrival metadata.

    NOTE: Outputs are synthetic simulated observation streams — NEVER real satellite/drone logs.
    """
    rng = np.random.default_rng(config.seed)
    T_p1, H, W = states.shape
    t_rows: list[dict[str, Any]] = []
    w_rows: list[dict[str, Any]] = []
    pid = 0
    wid = 0

    station_coords = [
        (1000.0, 1000.0),
        (1000.0, 5200.0),
        (5200.0, 1000.0),
        (5200.0, 5200.0),
    ][: max(1, config.n_weather_stations)]

    temp_arr = np.full(T_p1, 26.0) if temp_c is None else np.asarray(temp_c, dtype=np.float64)
    rh_arr = np.full(T_p1, 35.0) if humidity_pct is None else np.asarray(humidity_pct, dtype=np.float64)

    for t in range(T_p1):
        in_outage = (
            config.temporal_outage_window is not None
            and config.temporal_outage_window[0] <= t <= config.temporal_outage_window[1]
        )
        corr_fail = rng.random() < config.correlated_failure_prob

        # Weather packets
        wdir_true = float(wind_from_deg[t])
        if config.abrupt_wind_shift_step is not None and t >= config.abrupt_wind_shift_step:
            wdir_true = (wdir_true + config.abrupt_wind_shift_deg) % 360.0
        ws_true = float(wind_speed_ms[t])

        for si, (sx, sy) in enumerate(station_coords):
            if rng.random() < config.weather_missing_rate:
                continue
            delay = int(rng.integers(0, config.weather_max_delay + 1))
            if rng.random() < config.weather_outlier_rate:
                ws_obs = 290.0 if rng.random() < 0.5 else -999.0
                wd_obs = 725.0 if rng.random() < 0.5 else -999.0
                unit = "km/h"
            else:
                ws_obs = max(0.0, ws_true + float(rng.normal(0.0, config.wind_speed_noise_ms)))
                wd_obs = (wdir_true + float(rng.normal(0.0, config.wind_dir_noise_deg))) % 360.0
                unit = "m/s"
            wid += 1
            w_rows.append({
                "scenario_id": scenario_id,
                "packet_id": f"SW{wid:06d}",
                "station_id": f"STA_{si}",
                "event_step": t,
                "available_step": t + delay,
                "x_m": sx,
                "y_m": sy,
                "wind_speed": ws_obs,
                "speed_unit": unit,
                "wind_from_deg": wd_obs,
                "temp_c": float(temp_arr[t] + rng.normal(0.0, 1.0)),
                "humidity_pct": float(np.clip(rh_arr[t] + rng.normal(0.0, 3.0), 0.0, 100.0)),
                "is_synthetic_stream": True,
            })

        if in_outage or corr_fail:
            continue

        st_t = states[t]
        burnable = st_t != 3
        burning = st_t == 1
        cooled = st_t == 2
        # Candidate active-vicinity mask for realistic focused scanning
        active_rc = np.argwhere(burning)
        bg_rc = np.argwhere(burnable & (~burning))

        for src in config.sources:
            if t % src.report_every_n_steps != 0:
                continue
            selected: list[tuple[int, int]] = []
            if len(active_rc) > 0:
                keep = rng.random(len(active_rc)) < src.report_prob
                selected.extend((int(r), int(c)) for r, c in active_rc[keep])
            if len(bg_rc) > 0 and src.background_frac > 0:
                n_bg = max(1, int(len(bg_rc) * src.background_frac))
                idx = rng.choice(len(bg_rc), size=min(n_bg, len(bg_rc)), replace=False)
                selected.extend((int(bg_rc[i, 0]), int(bg_rc[i, 1])) for i in idx)

            for r, c in selected:
                if config.spatial_blackout_box is not None:
                    r0, r1, c0, c1 = config.spatial_blackout_box
                    if r0 <= r <= r1 and c0 <= c <= c1:
                        continue
                # True nominal thermal signal
                if burning[r, c]:
                    val = 0.08 if rng.random() < src.fn_rate else float(np.clip(rng.normal(0.78 + src.bias, src.noise_std), 0.0, 1.0))
                elif cooled[r, c]:
                    val = 0.80 if rng.random() < (src.fp_rate * 1.2) else float(np.clip(rng.normal(0.24 + src.bias, src.noise_std), 0.0, 1.0))
                else:
                    val = 0.82 if rng.random() < src.fp_rate else float(np.clip(rng.normal(0.11 + src.bias, src.noise_std), 0.0, 1.0))

                if config.conflict_injection_rate > 0 and rng.random() < config.conflict_injection_rate:
                    val = 0.02 if val > 0.5 else 0.96

                # Missing / sentinel / OOB corruptions
                if rng.random() < src.missing_rate:
                    raw_val: float = float("nan")
                elif rng.random() < src.outlier_rate:
                    raw_val = -999.0 if rng.random() < 0.6 else 1.45
                else:
                    raw_val = val

                delay = int(rng.integers(0, src.max_delay_steps + 1))
                q_hint = float(np.clip(rng.normal(src.quality_mean, 0.12), 0.05, 1.0))
                pid += 1
                rec = {
                    "scenario_id": scenario_id,
                    "packet_id": f"ST{pid:07d}",
                    "source_id": src.source_id,
                    "cell_id": f"C{r * W + c:04d}",
                    "row": r,
                    "col": c,
                    "event_step": t,
                    "available_step": t + delay,
                    "thermal_value": raw_val,
                    "thermal_unit": "frac",
                    "quality_hint": q_hint,
                    "is_synthetic_stream": True,
                }
                t_rows.append(rec)
                if config.duplicate_rate > 0 and rng.random() < config.duplicate_rate:
                    t_rows.append(dict(rec))

    tp_df = pd.DataFrame(t_rows) if t_rows else pd.DataFrame(
        columns=["scenario_id", "packet_id", "source_id", "cell_id", "row", "col", "event_step", "available_step", "thermal_value", "thermal_unit", "quality_hint", "is_synthetic_stream"]
    )
    wp_df = pd.DataFrame(w_rows) if w_rows else pd.DataFrame(
        columns=["scenario_id", "packet_id", "station_id", "event_step", "available_step", "x_m", "y_m", "wind_speed", "speed_unit", "wind_from_deg", "temp_c", "humidity_pct", "is_synthetic_stream"]
    )
    summary = {
        "scenario_id": scenario_id,
        "profile_name": config.profile_name,
        "thermal_packets": int(len(tp_df)),
        "weather_packets": int(len(wp_df)),
        "is_synthetic_stream": True,
    }
    return tp_df, wp_df, summary
