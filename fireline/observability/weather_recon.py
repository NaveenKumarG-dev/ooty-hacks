"""Generalized robust vector wind reconstruction and causal shift segmentation.

Converts meteorological wind-from angles into physical `(u, v)` components (never averages
angles arithmetically), applies MAD outlier rejection and recency-weighted spatial IDW,
and segments wind regimes causally when abrupt shifts occur.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class GenericWeatherEstimate:
    step: int
    u_ms: float
    v_ms: float
    u_grid: np.ndarray
    v_grid: np.ndarray
    speed_ms: float
    wind_from_deg: float
    temp_c: float
    humidity_pct: float
    sigma_uv_ms: float
    n_valid_packets: int
    is_missing_fallback: bool
    shift_detected: bool


@dataclass(frozen=True)
class GenericWeatherTimeline:
    cutoff_step: int
    history: dict[int, GenericWeatherEstimate]
    forecast: dict[int, GenericWeatherEstimate]
    detected_shifts: list[dict[str, Any]]
    diagnostics: dict[str, Any]


def _robust_center(u: np.ndarray, v: np.ndarray, w: np.ndarray) -> tuple[float, float, float]:
    if len(u) == 0:
        return 0.0, 0.0, 3.0
    if len(u) == 1:
        return float(u[0]), float(v[0]), 2.0
    mu0, mv0 = float(np.median(u)), float(np.median(v))
    d = np.hypot(u - mu0, v - mv0)
    mad = float(np.median(d))
    if mad > 1e-6 and len(u) >= 4:
        keep = d <= max(2.5, 3.5 * 1.4826 * mad)
        if keep.sum() >= 2:
            u, v, w = u[keep], v[keep], w[keep]
    ws = float(np.sum(w))
    mu = float(np.sum(w * u) / ws) if ws > 1e-12 else float(np.median(u))
    mv = float(np.sum(w * v) / ws) if ws > 1e-12 else float(np.median(v))
    spread = float(np.sqrt(np.mean((u - mu) ** 2 + (v - mv) ** 2)))
    return mu, mv, max(0.5, spread)


def _idw_grid(xs: np.ndarray, ys: np.ndarray, u: np.ndarray, v: np.ndarray, mu: float, mv: float, bw: np.ndarray, H: int, W: int) -> tuple[np.ndarray, np.ndarray]:
    if len(u) == 0:
        return np.full((H, W), mu), np.full((H, W), mv)
    dc = np.hypot(u - mu, v - mv)
    keep = dc <= max(5.0, 3.0 * float(np.median(dc) + 1.0))
    if keep.sum() == 0:
        return np.full((H, W), mu), np.full((H, W), mv)
    xs, ys, u, v, bw = xs[keep], ys[keep], u[keep], v[keep], bw[keep]
    rr, cc = np.indices((H, W), dtype=np.float64)
    gx, gy = cc * 100.0, rr * 100.0
    un = np.zeros((H, W))
    vn = np.zeros((H, W))
    dn = np.zeros((H, W))
    for x0, y0, u0, v0, w0 in zip(xs, ys, u, v, bw):
        w = w0 / ((gx - x0) ** 2 + (gy - y0) ** 2 + 1e5)
        un += w * u0
        vn += w * v0
        dn += w
    ok = dn > 1e-12
    return np.where(ok, un / np.maximum(dn, 1e-12), mu), np.where(ok, vn / np.maximum(dn, 1e-12), mv)


def reconstruct_vector_weather(
    available_weather: pd.DataFrame,
    cutoff_step: int,
    *,
    grid_h: int = 64,
    grid_w: int = 64,
    forecast_horizon: int = 6,
    robust: bool = True,
    window_half_width: int = 3,
    shift_deg: float = 35.0,
    shift_ms: float = 3.0,
) -> GenericWeatherTimeline:
    vw = available_weather.loc[available_weather["wind_valid"]].copy() if not available_weather.empty else available_weather
    vt = available_weather.loc[available_weather["temp_valid"]].copy() if not available_weather.empty else available_weather
    vrh = available_weather.loc[available_weather["rh_valid"]].copy() if not available_weather.empty else available_weather

    centers: dict[int, tuple[float, float, int]] = {}
    for s in range(cutoff_step + 1):
        sub = vw[(vw["event_step"] >= s - 2) & (vw["event_step"] <= s + 1)] if not vw.empty else vw
        if len(sub) >= 3:
            if robust:
                mu, mv, _ = _robust_center(sub["u_ms"].values, sub["v_ms"].values, np.ones(len(sub)))
            else:
                mu, mv = float(sub["u_ms"].mean()), float(sub["v_ms"].mean())
            centers[s] = (mu, mv, len(sub))

    shifts: list[dict[str, Any]] = []
    shift_steps: set[int] = set()
    prev_v = None
    last_s = -99
    for s in sorted(centers):
        cur_v = (centers[s][0], centers[s][1])
        if prev_v is not None and s - last_s >= 6:
            md = float(np.hypot(cur_v[0] - prev_v[0], cur_v[1] - prev_v[1]))
            a1 = float(np.rad2deg(np.arctan2(-prev_v[0], -prev_v[1])) % 360.0)
            a2 = float(np.rad2deg(np.arctan2(-cur_v[0], -cur_v[1])) % 360.0)
            ad = abs((a2 - a1 + 180.0) % 360.0 - 180.0)
            if (ad >= shift_deg or md >= shift_ms) and centers[s][2] >= 4:
                shift_steps.add(s)
                last_s = s
                shifts.append({"step": s, "prev_from_deg": a1, "new_from_deg": a2, "angle_change_deg": ad, "vector_diff_ms": md})
        prev_v = cur_v

    bounds = sorted(shift_steps)
    seg_of = lambda step: sum(1 for b in bounds if b <= step)

    fallback_est = GenericWeatherEstimate(
        0, 0.0, 0.0, np.zeros((grid_h, grid_w)), np.zeros((grid_h, grid_w)),
        0.0, 0.0, 24.0, 40.0, 3.5, 0, True, False,
    )
    last_good = fallback_est
    history: dict[int, GenericWeatherEstimate] = {}
    for s in range(cutoff_step + 1):
        sub_w = vw[(vw["event_step"] >= s - window_half_width) & (vw["event_step"] <= s + window_half_width)] if not vw.empty else vw
        if robust and len(sub_w) > 0:
            same = sub_w["event_step"].apply(seg_of) == seg_of(s)
            if same.sum() >= 2:
                sub_w = sub_w.loc[same]
        if len(sub_w) == 0:
            prior = vw[vw["event_step"] <= s] if not vw.empty else vw
            if len(prior) > 0:
                sub_w = prior[prior["event_step"] == int(prior["event_step"].max())]
                is_fb = True
            else:
                history[s] = GenericWeatherEstimate(**{**last_good.__dict__, "step": s, "n_valid_packets": 0, "is_missing_fallback": True, "shift_detected": s in shift_steps})
                continue
        else:
            is_fb = False
        dt = np.abs(sub_w["event_step"].values.astype(np.float64) - s)
        rec = np.exp(-dt / 2.5)
        ua, va = sub_w["u_ms"].values.astype(np.float64), sub_w["v_ms"].values.astype(np.float64)
        if robust:
            mu, mv, sig = _robust_center(ua, va, rec)
            ug, vg = _idw_grid(sub_w["x_m"].values.astype(np.float64), sub_w["y_m"].values.astype(np.float64), ua, va, mu, mv, rec, grid_h, grid_w)
        else:
            mu, mv = float(ua.mean()), float(va.mean())
            sig = float(np.sqrt(np.mean((ua - mu) ** 2 + (va - mv) ** 2))) if len(ua) > 1 else 2.5
            ug, vg = np.full((grid_h, grid_w), mu), np.full((grid_h, grid_w), mv)
        sub_t = vt[(vt["event_step"] >= s - 6) & (vt["event_step"] <= s + 6)] if not vt.empty else vt
        sub_rh = vrh[(vrh["event_step"] >= s - 6) & (vrh["event_step"] <= s + 6)] if not vrh.empty else vrh
        tc = float(sub_t["temp_c_clean"].median()) if len(sub_t) > 0 else last_good.temp_c
        rh = float(sub_rh["humidity_pct_clean"].median()) if len(sub_rh) > 0 else last_good.humidity_pct
        sp = float(np.hypot(mu, mv))
        wd = float(np.rad2deg(np.arctan2(-mu, -mv)) % 360.0) if sp > 1e-6 else 0.0
        est = GenericWeatherEstimate(s, mu, mv, ug, vg, sp, wd, tc, rh, sig + (1.0 if is_fb else 0.0), int(len(sub_w)), is_fb, s in shift_steps)
        history[s] = est
        last_good = est

    first_ok = next((s for s in range(cutoff_step + 1) if not history[s].is_missing_fallback), None)
    if first_ok is not None and first_ok > 0:
        fv = history[first_ok]
        for s in range(first_ok):
            history[s] = GenericWeatherEstimate(**{**fv.__dict__, "step": s, "is_missing_fallback": True, "sigma_uv_ms": fv.sigma_uv_ms + 1.5})

    cur = history[cutoff_step]
    forecast: dict[int, GenericWeatherEstimate] = {}
    for h in range(1, forecast_horizon + 1):
        forecast[cutoff_step + h] = GenericWeatherEstimate(
            cutoff_step + h, cur.u_ms, cur.v_ms, cur.u_grid.copy(), cur.v_grid.copy(),
            cur.speed_ms, cur.wind_from_deg, cur.temp_c, cur.humidity_pct,
            cur.sigma_uv_ms + 0.35 * h, 0, True, False,
        )
    return GenericWeatherTimeline(
        cutoff_step=cutoff_step,
        history=history,
        forecast=forecast,
        detected_shifts=shifts,
        diagnostics={
            "n_available_weather": int(len(available_weather)),
            "n_valid_wind": int(len(vw)),
            "n_detected_shifts": len(shifts),
            "cutoff_wind_speed_ms": cur.speed_ms,
            "cutoff_wind_from_deg": cur.wind_from_deg,
            "cutoff_sigma_uv_ms": cur.sigma_uv_ms,
        },
    )
