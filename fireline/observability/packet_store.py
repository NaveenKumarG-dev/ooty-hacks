"""Generalized causal packet store with deduplication, QC, conflict flagging, and bounded replay."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

SENTINEL_VAL = -999.0
MAX_PLAUSIBLE_WIND_MS = 35.0


@dataclass(frozen=True)
class AvailableSnapshot:
    scenario_id: str
    cutoff_step: int
    thermal: pd.DataFrame
    weather: pd.DataFrame


def normalize_thermal_packets(df: pd.DataFrame) -> pd.DataFrame:
    """Generic deduplication, unit normalization (`pct`/`frac`), validity & conflict flags."""
    if df.empty:
        out = df.copy()
        for col, dt in (
            ("thermal_norm", float), ("is_missing", bool), ("is_sentinel", bool),
            ("is_out_of_bounds", bool), ("is_valid", bool), ("delay_steps", int),
            ("quality_hint_clean", float), ("conflict_flag", bool),
        ):
            out[col] = pd.Series(dtype=dt)
        return out
    out = df.drop_duplicates("packet_id", keep="first").copy()
    val_raw = pd.to_numeric(out["thermal_value"], errors="coerce")
    unit = out["thermal_unit"].astype(str).str.strip().str.lower()
    norm = np.where(unit == "pct", val_raw / 100.0, val_raw)
    is_missing = np.isnan(val_raw)
    is_sentinel = np.isclose(val_raw.fillna(0.0), SENTINEL_VAL)
    is_oob = (~is_missing) & (~is_sentinel) & ((norm < 0.0) | (norm > 1.0))
    is_valid = (~is_missing) & (~is_sentinel) & (~is_oob) & np.isfinite(norm)
    out["thermal_norm"] = np.where(is_valid, norm, np.nan)
    out["is_missing"] = is_missing.astype(bool)
    out["is_sentinel"] = is_sentinel.astype(bool)
    out["is_out_of_bounds"] = is_oob.astype(bool)
    out["is_valid"] = is_valid.astype(bool)
    out["delay_steps"] = (out["available_step"] - out["event_step"]).astype(int)
    out["quality_hint_clean"] = np.clip(pd.to_numeric(out["quality_hint"], errors="coerce").fillna(0.5), 0.0, 1.0)
    out["conflict_flag"] = False
    vdf = out.loc[out["is_valid"], ["scenario_id", "cell_id", "event_step", "thermal_norm"]]
    if not vdf.empty:
        spread = vdf.groupby(["scenario_id", "cell_id", "event_step"])["thermal_norm"].agg(
            lambda s: (float(s.max() - s.min()) > 0.35) if len(s) >= 2 else False
        )
        ck = set(spread[spread].index)
        if ck:
            out["conflict_flag"] = [k in ck for k in zip(out["scenario_id"], out["cell_id"], out["event_step"])]
    return out.reset_index(drop=True)


def normalize_weather_packets(df: pd.DataFrame) -> pd.DataFrame:
    """Generic deduplication, km/h->m/s normalization, range gating, and (u, v) projection."""
    if df.empty:
        out = df.copy()
        for col, dt in (
            ("wind_speed_ms", float), ("wind_from_deg_clean", float), ("temp_c_clean", float),
            ("humidity_pct_clean", float), ("u_ms", float), ("v_ms", float),
            ("wind_valid", bool), ("temp_valid", bool), ("rh_valid", bool), ("delay_steps", int),
        ):
            out[col] = pd.Series(dtype=dt)
        return out
    out = df.drop_duplicates("packet_id", keep="first").copy()
    ws_raw = pd.to_numeric(out["wind_speed"], errors="coerce")
    unit = out["speed_unit"].astype(str).str.strip().str.lower()
    ws_ms = np.where(unit == "km/h", ws_raw / 3.6, ws_raw)
    ws_ok = np.isfinite(ws_ms) & (~np.isclose(ws_raw.fillna(0.0), SENTINEL_VAL)) & (ws_ms >= 0.0) & (ws_ms <= MAX_PLAUSIBLE_WIND_MS)
    wd_raw = pd.to_numeric(out["wind_from_deg"], errors="coerce")
    wd_ok = np.isfinite(wd_raw) & (~np.isclose(wd_raw.fillna(0.0), SENTINEL_VAL)) & (wd_raw >= 0.0) & (wd_raw <= 360.0)
    t_raw = pd.to_numeric(out["temp_c"], errors="coerce")
    t_ok = np.isfinite(t_raw) & (~np.isclose(t_raw.fillna(0.0), SENTINEL_VAL)) & (t_raw >= -30.0) & (t_raw <= 60.0)
    rh_raw = pd.to_numeric(out["humidity_pct"], errors="coerce")
    rh_ok = np.isfinite(rh_raw) & (~np.isclose(rh_raw.fillna(0.0), SENTINEL_VAL)) & (rh_raw >= 0.0) & (rh_raw <= 100.0)
    wvec_ok = ws_ok & wd_ok
    theta = np.deg2rad(np.where(wd_ok, wd_raw, 0.0))
    out["wind_speed_ms"] = np.where(ws_ok, ws_ms, np.nan)
    out["wind_from_deg_clean"] = np.where(wd_ok, wd_raw, np.nan)
    out["temp_c_clean"] = np.where(t_ok, t_raw, np.nan)
    out["humidity_pct_clean"] = np.where(rh_ok, rh_raw, np.nan)
    out["u_ms"] = np.where(wvec_ok, -ws_ms * np.sin(theta), np.nan)
    out["v_ms"] = np.where(wvec_ok, -ws_ms * np.cos(theta), np.nan)
    out["wind_valid"] = wvec_ok.astype(bool)
    out["temp_valid"] = t_ok.astype(bool)
    out["rh_valid"] = rh_ok.astype(bool)
    out["delay_steps"] = (out["available_step"] - out["event_step"]).astype(int)
    return out.reset_index(drop=True)


class GenericCausalPacketStore:
    """Scenario-isolated, strictly causal packet store supporting bounded replay windows."""

    def __init__(self, thermal_df: pd.DataFrame, weather_df: pd.DataFrame) -> None:
        self._thermal = thermal_df.copy()
        self._weather = weather_df.copy()

    def get_available(
        self,
        scenario_id: str,
        cutoff_step: int,
        *,
        replay_window: int | None = None,
    ) -> AvailableSnapshot:
        """Return defensive copies strictly satisfying `event_step <= cutoff AND available_step <= cutoff`."""
        if not scenario_id or not isinstance(scenario_id, str):
            raise ValueError("Invalid scenario_id")
        if type(cutoff_step) is not int or cutoff_step < 0:
            raise ValueError(f"Invalid cutoff_step: {cutoff_step!r}")
        lo = 0 if replay_window is None else max(0, cutoff_step - replay_window)
        tm = (
            (self._thermal["scenario_id"] == scenario_id)
            & (self._thermal["event_step"] >= lo)
            & (self._thermal["event_step"] <= cutoff_step)
            & (self._thermal["available_step"] <= cutoff_step)
        )
        wm = (
            (self._weather["scenario_id"] == scenario_id)
            & (self._weather["event_step"] >= lo)
            & (self._weather["event_step"] <= cutoff_step)
            & (self._weather["available_step"] <= cutoff_step)
        )
        return AvailableSnapshot(
            scenario_id=scenario_id,
            cutoff_step=cutoff_step,
            thermal=self._thermal.loc[tm].copy().reset_index(drop=True),
            weather=self._weather.loc[wm].copy().reset_index(drop=True),
        )

    def with_perturbed_unavailable(
        self, scenario_id: str, cutoff_step: int, *, drop_all: bool = False
    ) -> "GenericCausalPacketStore":
        tp = self._thermal.copy()
        wp = self._weather.copy()
        tu = (tp["scenario_id"] == scenario_id) & ((tp["event_step"] > cutoff_step) | (tp["available_step"] > cutoff_step))
        wu = (wp["scenario_id"] == scenario_id) & ((wp["event_step"] > cutoff_step) | (wp["available_step"] > cutoff_step))
        if drop_all:
            tp = tp.loc[~tu].copy()
            wp = wp.loc[~wu].copy()
        else:
            tp.loc[tu, "thermal_norm"] = 0.99
            tp.loc[tu, "is_valid"] = True
            wp.loc[wu, "u_ms"] = 25.0
            wp.loc[wu, "v_ms"] = -25.0
            wp.loc[wu, "wind_valid"] = True
        return GenericCausalPacketStore(tp, wp)
