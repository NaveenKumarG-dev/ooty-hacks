"""Robust causal vector wind reconstruction, shift detection, and short-horizon forecasting.

Never averages angles arithmetically; reconstructs physical (u, v) vector components:
    u = -speed * sin(theta),  v = -speed * cos(theta)
with East = +u (x_m = col*100) and North = +v (y_m = row*100), verified against CAL01.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .config import GRID_H, GRID_W


@dataclass(frozen=True)
class WeatherEstimate:
    """Reconstructed weather state & uncertainty at a single simulation step."""

    step: int
    u_ms: float
    v_ms: float
    u_grid: np.ndarray  # (64, 64)
    v_grid: np.ndarray  # (64, 64)
    speed_ms: float
    wind_from_deg: float
    temp_c: float
    humidity_pct: float
    sigma_uv_ms: float
    n_valid_packets: int
    is_missing_fallback: bool
    shift_detected: bool


@dataclass(frozen=True)
class CausalWeatherTimeline:
    """Per-step reconstructed weather history up to `cutoff_step` plus future forecasts."""

    cutoff_step: int
    history: dict[int, WeatherEstimate]
    forecast: dict[int, WeatherEstimate]
    detected_shifts: list[dict[str, Any]]
    diagnostics: dict[str, Any]


def _robust_vector_center(u: np.ndarray, v: np.ndarray, weights: np.ndarray | None = None) -> tuple[float, float, float]:
    """Componentwise weighted median + MAD-rejected weighted mean (robust to single outliers)."""
    if len(u) == 0:
        return 0.0, 0.0, 3.0
    if len(u) == 1:
        return float(u[0]), float(v[0]), 2.0
    if weights is None:
        w = np.ones_like(u, dtype=np.float64)
    else:
        w = np.asarray(weights, dtype=np.float64)
    # Initial robust center via median.
    mu0, mv0 = float(np.median(u)), float(np.median(v))
    dists = np.hypot(u - mu0, v - mv0)
    mad = float(np.median(dists))
    if mad > 1e-6 and len(u) >= 4:
        # Reject isolated stations deviating > 3.5 * (1.4826 * MAD) from regional consensus.
        thresh = max(2.5, 3.5 * 1.4826 * mad)
        keep = dists <= thresh
        if keep.sum() >= 2:
            u, v, w = u[keep], v[keep], w[keep]
            dists = dists[keep]
    wsum = float(np.sum(w))
    if wsum <= 1e-12:
        mu, mv = float(np.median(u)), float(np.median(v))
    else:
        mu = float(np.sum(w * u) / wsum)
        mv = float(np.sum(w * v) / wsum)
    spread = float(np.sqrt(np.mean((u - mu) ** 2 + (v - mv) ** 2)))
    return mu, mv, max(0.5, spread)


def _spatial_idw_grid(
    xs: np.ndarray,
    ys: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    mu: float,
    mv: float,
    base_weights: np.ndarray,
    eps: float = 1e5,
) -> tuple[np.ndarray, np.ndarray]:
    """Quality/recency-weighted IDW vector field with regional outlier gating."""
    if len(u) == 0:
        return np.full((GRID_H, GRID_W), mu), np.full((GRID_H, GRID_W), mv)
    # Gate out extreme local outliers (> 6 m/s from robust consensus) before spatial interpolation.
    dists_c = np.hypot(u - mu, v - mv)
    keep = dists_c <= max(5.0, 3.0 * float(np.median(dists_c) + 1.0))
    if keep.sum() == 0:
        return np.full((GRID_H, GRID_W), mu), np.full((GRID_H, GRID_W), mv)
    xs, ys, u, v, bw = xs[keep], ys[keep], u[keep], v[keep], base_weights[keep]
    rr, cc = np.indices((GRID_H, GRID_W), dtype=np.float64)
    gx = cc * 100.0
    gy = rr * 100.0
    u_num = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    v_num = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    den = np.zeros((GRID_H, GRID_W), dtype=np.float64)
    for x0, y0, u0, v0, w0 in zip(xs, ys, u, v, bw):
        w = w0 / ((gx - x0) ** 2 + (gy - y0) ** 2 + eps)
        u_num += w * u0
        v_num += w * v0
        den += w
    ok = den > 1e-12
    u_grid = np.where(ok, u_num / np.maximum(den, 1e-12), mu)
    v_grid = np.where(ok, v_num / np.maximum(den, 1e-12), mv)
    return u_grid, v_grid


def reconstruct_weather(
    available_weather: pd.DataFrame,
    cutoff_step: int,
    *,
    forecast_horizon: int = 6,
    robust: bool = True,
    window_half_width: int = 3,
    shift_threshold_deg: float = 35.0,
    shift_threshold_ms: float = 3.0,
    use_trend_forecast: bool = False,
) -> CausalWeatherTimeline:
    """Reconstruct wind/temp/RH for steps `0..cutoff_step` and forecast `cutoff+1..cutoff+horizon`.

    Strictly consumes ONLY `available_weather` (already filtered by `event_step <= cutoff` and
    `available_step <= cutoff`).
    """
    valid_w = available_weather.loc[available_weather["wind_valid"]].copy()
    valid_t = available_weather.loc[available_weather["temp_valid"]].copy()
    valid_rh = available_weather.loc[available_weather["rh_valid"]].copy()

    # Pre-check causal abrupt shifts using 3-step rolling robust centers across available history.
    bin_centers: dict[int, tuple[float, float, int]] = {}
    for s in range(0, cutoff_step + 1):
        sub = valid_w[(valid_w["event_step"] >= s - 2) & (valid_w["event_step"] <= s + 1)]
        if len(sub) >= 3:
            if robust:
                mu, mv, _ = _robust_vector_center(sub["u_ms"].values, sub["v_ms"].values)
            else:
                mu, mv = float(sub["u_ms"].mean()), float(sub["v_ms"].mean())
            bin_centers[s] = (mu, mv, len(sub))

    detected_shifts: list[dict[str, Any]] = []
    shift_steps: set[int] = set()
    prev_vec = None
    last_shift_s = -99
    for s in sorted(bin_centers):
        cur_vec = (bin_centers[s][0], bin_centers[s][1])
        if prev_vec is not None and s - last_shift_s >= 6:
            mag_diff = float(np.hypot(cur_vec[0] - prev_vec[0], cur_vec[1] - prev_vec[1]))
            a1 = float(np.rad2deg(np.arctan2(-prev_vec[0], -prev_vec[1])) % 360.0)
            a2 = float(np.rad2deg(np.arctan2(-cur_vec[0], -cur_vec[1])) % 360.0)
            ang_diff = abs((a2 - a1 + 180.0) % 360.0 - 180.0)
            if (ang_diff >= shift_threshold_deg or mag_diff >= shift_threshold_ms) and bin_centers[s][2] >= 4:
                shift_steps.add(s)
                last_shift_s = s
                detected_shifts.append(
                    {
                        "step": int(s),
                        "prev_from_deg": a1,
                        "new_from_deg": a2,
                        "angle_change_deg": ang_diff,
                        "vector_diff_ms": mag_diff,
                        "n_supporting_packets": int(bin_centers[s][2]),
                    }
                )
        prev_vec = cur_vec

    # Segment boundaries so smoothing doesn't smear across confirmed wind shifts!
    boundaries = sorted(shift_steps)

    def _segment_id(step: int) -> int:
        return sum(1 for b in boundaries if b <= step)

    history: dict[int, WeatherEstimate] = {}
    last_good = WeatherEstimate(
        step=0,
        u_ms=0.0,
        v_ms=0.0,
        u_grid=np.zeros((GRID_H, GRID_W)),
        v_grid=np.zeros((GRID_H, GRID_W)),
        speed_ms=0.0,
        wind_from_deg=0.0,
        temp_c=24.0,
        humidity_pct=45.0,
        sigma_uv_ms=3.5,
        n_valid_packets=0,
        is_missing_fallback=True,
        shift_detected=False,
    )

    for s in range(0, cutoff_step + 1):
        seg = _segment_id(s)
        # Filter window inside same wind regime segment when robust=True!
        sub_w = valid_w[(valid_w["event_step"] >= s - window_half_width) & (valid_w["event_step"] <= s + window_half_width)]
        if robust and len(sub_w) > 0:
            same_seg = sub_w["event_step"].apply(_segment_id) == seg
            if same_seg.sum() >= 2:
                sub_w = sub_w.loc[same_seg]

        if len(sub_w) == 0:
            # Nearest valid fallback (backward preferred, else earliest available).
            prior = valid_w[valid_w["event_step"] <= s]
            if len(prior) > 0:
                nearest_t = int(prior["event_step"].max())
                sub_w = prior[prior["event_step"] == nearest_t]
                fallback = True
            else:
                history[s] = WeatherEstimate(
                    **{**last_good.__dict__, "step": s, "n_valid_packets": 0, "is_missing_fallback": True, "shift_detected": s in shift_steps}
                )
                continue
        else:
            fallback = False

        dt = np.abs(sub_w["event_step"].values.astype(np.float64) - s)
        recency = np.exp(-dt / 2.5)
        u_arr = sub_w["u_ms"].values.astype(np.float64)
        v_arr = sub_w["v_ms"].values.astype(np.float64)
        if robust:
            mu, mv, sigma_uv = _robust_vector_center(u_arr, v_arr, recency)
            u_grid, v_grid = _spatial_idw_grid(
                sub_w["x_m"].values.astype(np.float64),
                sub_w["y_m"].values.astype(np.float64),
                u_arr,
                v_arr,
                mu,
                mv,
                recency,
            )
        else:
            mu = float(np.mean(u_arr))
            mv = float(np.mean(v_arr))
            sigma_uv = float(np.sqrt(np.mean((u_arr - mu) ** 2 + (v_arr - mv) ** 2))) if len(u_arr) > 1 else 2.5
            u_grid = np.full((GRID_H, GRID_W), mu)
            v_grid = np.full((GRID_H, GRID_W), mv)

        # Temperature and RH (robust median in window).
        sub_t = valid_t[(valid_t["event_step"] >= s - 6) & (valid_t["event_step"] <= s + 6)]
        temp_c = float(sub_t["temp_c_clean"].median()) if len(sub_t) > 0 else last_good.temp_c
        sub_rh = valid_rh[(valid_rh["event_step"] >= s - 6) & (valid_rh["event_step"] <= s + 6)]
        rh_pct = float(sub_rh["humidity_pct_clean"].median()) if len(sub_rh) > 0 else last_good.humidity_pct

        spd = float(np.hypot(mu, mv))
        wd = float(np.rad2deg(np.arctan2(-mu, -mv)) % 360.0) if spd > 1e-6 else 0.0
        est = WeatherEstimate(
            step=s,
            u_ms=mu,
            v_ms=mv,
            u_grid=u_grid,
            v_grid=v_grid,
            speed_ms=spd,
            wind_from_deg=wd,
            temp_c=temp_c,
            humidity_pct=rh_pct,
            sigma_uv_ms=sigma_uv + (1.0 if fallback else 0.0),
            n_valid_packets=int(len(sub_w)),
            is_missing_fallback=fallback,
            shift_detected=s in shift_steps,
        )
        history[s] = est
        last_good = est

    # Backfill initial steps if missing packets at t=0..2 with earliest valid estimate inside cutoff.
    first_valid_s = next((s for s in range(cutoff_step + 1) if not history[s].is_missing_fallback), None)
    if first_valid_s is not None and first_valid_s > 0:
        fv = history[first_valid_s]
        for s in range(first_valid_s):
            history[s] = WeatherEstimate(**{**fv.__dict__, "step": s, "is_missing_fallback": True, "sigma_uv_ms": fv.sigma_uv_ms + 1.5})

    # Forecast future steps strictly from reconstructed history (no future weather packets!).
    cur = history[cutoff_step]
    du_dt = dv_dt = 0.0
    if use_trend_forecast and cutoff_step >= 6:
        prev = history[cutoff_step - 6]
        # Only extrapolate trend inside same wind regime (avoid runaway extrapolation across a jump).
        if _segment_id(cutoff_step) == _segment_id(cutoff_step - 6):
            du_dt = float(np.clip((cur.u_ms - prev.u_ms) / 6.0, -0.4, 0.4))
            dv_dt = float(np.clip((cur.v_ms - prev.v_ms) / 6.0, -0.4, 0.4))

    forecast: dict[int, WeatherEstimate] = {}
    for h in range(1, forecast_horizon + 1):
        fu = float(np.clip(cur.u_ms + du_dt * h, -25.0, 25.0))
        fv = float(np.clip(cur.v_ms + dv_dt * h, -25.0, 25.0))
        du_shift = fu - cur.u_ms
        dv_shift = fv - cur.v_ms
        fspd = float(np.hypot(fu, fv))
        fwd = float(np.rad2deg(np.arctan2(-fu, -fv)) % 360.0) if fspd > 1e-6 else 0.0
        forecast[cutoff_step + h] = WeatherEstimate(
            step=cutoff_step + h,
            u_ms=fu,
            v_ms=fv,
            u_grid=cur.u_grid + du_shift,
            v_grid=cur.v_grid + dv_shift,
            speed_ms=fspd,
            wind_from_deg=fwd,
            temp_c=cur.temp_c,
            humidity_pct=cur.humidity_pct,
            sigma_uv_ms=cur.sigma_uv_ms + 0.35 * h,
            n_valid_packets=0,
            is_missing_fallback=True,
            shift_detected=False,
        )

    return CausalWeatherTimeline(
        cutoff_step=cutoff_step,
        history=history,
        forecast=forecast,
        detected_shifts=detected_shifts,
        diagnostics={
            "n_available_weather_packets": int(len(available_weather)),
            "n_valid_wind_packets": int(len(valid_w)),
            "n_detected_shifts": len(detected_shifts),
            "cutoff_wind_speed_ms": cur.speed_ms,
            "cutoff_wind_from_deg": cur.wind_from_deg,
            "cutoff_sigma_uv_ms": cur.sigma_uv_ms,
            "trend_forecast": use_trend_forecast,
            "robust": robust,
        },
    )
