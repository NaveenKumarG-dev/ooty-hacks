"""Reproducible data cleaning, unit normalization, and validity flagging for THE BLACKOUT.

Preserves original raw values for auditability; flags sentinels and invalid ranges
without blindly clipping extreme errors into valid-looking measurements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

SENTINEL_VAL = -999.0
FT_TO_M = 0.3048
MAX_PLAUSIBLE_WIND_MS = 35.0
MIN_PLAUSIBLE_TEMP_C = -30.0
MAX_PLAUSIBLE_TEMP_C = 60.0


@dataclass(frozen=True)
class CleanAudit:
    table: str
    raw_rows: int
    clean_rows: int
    duplicates_removed: int
    details: dict[str, int]


def clean_terrain(df: pd.DataFrame) -> tuple[pd.DataFrame, CleanAudit]:
    """Deduplicate terrain by cell_id, convert elevation to m, flag -999 and missingness."""
    raw_n = len(df)
    out = df.copy()
    # Keep first exact record; verify no conflicting duplicates exist.
    dup_groups = out[out.duplicated("cell_id", keep=False)]
    conflicts = 0
    if not dup_groups.empty:
        for _, g in dup_groups.groupby("cell_id"):
            if g.drop_duplicates().shape[0] > 1:
                conflicts += 1
    out = out.drop_duplicates("cell_id", keep="first").copy()
    dup_removed = raw_n - len(out)

    # Convert elevation to meters.
    elev_raw = pd.to_numeric(out["elevation"], errors="coerce")
    unit = out["elevation_unit"].astype(str).str.strip().str.lower()
    elev_m = np.where(unit == "ft", elev_raw * FT_TO_M, elev_raw)
    elev_m = np.where(np.isclose(elev_m, SENTINEL_VAL) | ~np.isfinite(elev_m), np.nan, elev_m)
    out["elevation_m_raw"] = elev_m
    out["elevation_missing"] = np.isnan(elev_m).astype(int)

    # Fuel density: -999 -> NaN.
    fd_raw = pd.to_numeric(out["fuel_density"], errors="coerce")
    n_fd_sent = int(np.isclose(fd_raw.fillna(0.0), SENTINEL_VAL).sum())
    fd = np.where(np.isclose(fd_raw, SENTINEL_VAL) | (fd_raw < 0) | (fd_raw > 1.5), np.nan, fd_raw)
    out["fuel_density_clean"] = fd
    out["fuel_density_missing"] = np.isnan(fd).astype(int)

    # Fuel moisture: -999 -> NaN.
    fm_raw = pd.to_numeric(out["fuel_moisture"], errors="coerce")
    n_fm_miss = int(fm_raw.isna().sum())
    fm = np.where(np.isclose(fm_raw, SENTINEL_VAL) | (fm_raw < 0) | (fm_raw > 1.0), np.nan, fm_raw)
    out["fuel_moisture_clean"] = fm
    out["fuel_moisture_missing"] = np.isnan(fm).astype(int)

    # Burnable mask: rock is non-burnable (independently verified against CAL01: 206/206).
    lc = out["land_cover"].astype(str).str.strip().str.lower()
    out["land_cover_clean"] = lc
    out["burnable"] = (lc != "rock").astype(int)

    # Verify unique 4096 cells.
    if len(out) != 4096:
        raise ValueError(f"Expected 4096 unique terrain cells, got {len(out)}")

    # Impute missing fuel density/moisture with median within land_cover (then global median).
    out["fuel_density_imputed"] = out["fuel_density_clean"].copy()
    out["fuel_moisture_imputed"] = out["fuel_moisture_clean"].copy()
    global_fd_med = float(out["fuel_density_clean"].median())
    global_fm_med = float(out["fuel_moisture_clean"].median())
    for lcv in out["land_cover_clean"].unique():
        mask = out["land_cover_clean"] == lcv
        fd_med = out.loc[mask, "fuel_density_clean"].median()
        fm_med = out.loc[mask, "fuel_moisture_clean"].median()
        out.loc[mask & out["fuel_density_imputed"].isna(), "fuel_density_imputed"] = (
            global_fd_med if pd.isna(fd_med) else float(fd_med)
        )
        out.loc[mask & out["fuel_moisture_imputed"].isna(), "fuel_moisture_imputed"] = (
            global_fm_med if pd.isna(fm_med) else float(fm_med)
        )
    # Rock cells always have 0 effective fuel density.
    out.loc[out["burnable"] == 0, "fuel_density_imputed"] = 0.0
    out["elevation_m"] = pd.Series(out["elevation_m_raw"]).fillna(float(np.nanmedian(elev_m))).values

    # Sort canonically by cell index C0000..C4095.
    out["_idx"] = out["cell_id"].str[1:].astype(int)
    out = out.sort_values("_idx").drop(columns="_idx").reset_index(drop=True)

    return out, CleanAudit(
        table="terrain",
        raw_rows=raw_n,
        clean_rows=len(out),
        duplicates_removed=dup_removed,
        details={
            "conflicting_duplicates": conflicts,
            "ft_converted_to_m": int((unit == "ft").sum()),
            "fuel_density_sentinels": n_fd_sent,
            "fuel_moisture_missing": n_fm_miss,
            "rock_non_burnable": int((out["burnable"] == 0).sum()),
        },
    )


def clean_thermal_packets(df: pd.DataFrame) -> tuple[pd.DataFrame, CleanAudit]:
    """Deduplicate thermal packets, normalize fraction/pct, flag missing/sentinel/oob."""
    raw_n = len(df)
    out = df.drop_duplicates("packet_id", keep="first").copy()
    dup_removed = raw_n - len(out)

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
    out["quality_hint_clean"] = np.clip(
        pd.to_numeric(out["quality_hint"], errors="coerce").fillna(0.5), 0.0, 1.0
    )

    # Mark exact-cell-step conflicts across distinct sources (valid packets only).
    out["conflict_flag"] = False
    valid_df = out.loc[out["is_valid"], ["scenario_id", "cell_id", "event_step", "thermal_norm"]]
    if not valid_df.empty:
        spread = valid_df.groupby(["scenario_id", "cell_id", "event_step"])["thermal_norm"].agg(
            lambda s: (float(s.max() - s.min()) > 0.35) if len(s) >= 2 else False
        )
        conf_keys = set(spread[spread].index)
        if conf_keys:
            keys = list(zip(out["scenario_id"], out["cell_id"], out["event_step"]))
            out["conflict_flag"] = [k in conf_keys for k in keys]

    return out.reset_index(drop=True), CleanAudit(
        table="thermal_packets",
        raw_rows=raw_n,
        clean_rows=len(out),
        duplicates_removed=dup_removed,
        details={
            "missing_raw": int(is_missing.sum()),
            "sentinel_neg999": int(is_sentinel.sum()),
            "out_of_bounds_norm": int(is_oob.sum()),
            "valid_packets": int(is_valid.sum()),
            "pct_converted": int((unit == "pct").sum()),
            "conflict_packets": int(out["conflict_flag"].sum()),
            "max_delay_steps": int(out["delay_steps"].max()) if len(out) else 0,
        },
    )


def clean_weather_packets(df: pd.DataFrame) -> tuple[pd.DataFrame, CleanAudit]:
    """Deduplicate weather packets, normalize km/h->m/s, validate wind dir/speed/temp/RH."""
    raw_n = len(df)
    out = df.drop_duplicates("packet_id", keep="first").copy()
    dup_removed = raw_n - len(out)

    ws_raw = pd.to_numeric(out["wind_speed"], errors="coerce")
    unit = out["speed_unit"].astype(str).str.strip().str.lower()
    ws_ms = np.where(unit == "km/h", ws_raw / 3.6, ws_raw)
    ws_valid = (
        np.isfinite(ws_ms)
        & (~np.isclose(ws_raw.fillna(0.0), SENTINEL_VAL))
        & (ws_ms >= 0.0)
        & (ws_ms <= MAX_PLAUSIBLE_WIND_MS)
    )

    wd_raw = pd.to_numeric(out["wind_from_deg"], errors="coerce")
    wd_valid = (
        np.isfinite(wd_raw)
        & (~np.isclose(wd_raw.fillna(0.0), SENTINEL_VAL))
        & (wd_raw >= 0.0)
        & (wd_raw <= 360.0)
    )

    temp_raw = pd.to_numeric(out["temp_c"], errors="coerce")
    temp_valid = (
        np.isfinite(temp_raw)
        & (~np.isclose(temp_raw.fillna(0.0), SENTINEL_VAL))
        & (temp_raw >= MIN_PLAUSIBLE_TEMP_C)
        & (temp_raw <= MAX_PLAUSIBLE_TEMP_C)
    )

    rh_raw = pd.to_numeric(out["humidity_pct"], errors="coerce")
    rh_valid = (
        np.isfinite(rh_raw)
        & (~np.isclose(rh_raw.fillna(0.0), SENTINEL_VAL))
        & (rh_raw >= 0.0)
        & (rh_raw <= 100.0)
    )

    wind_vec_valid = ws_valid & wd_valid
    theta = np.deg2rad(np.where(wd_valid, wd_raw, 0.0))
    u = np.where(wind_vec_valid, -ws_ms * np.sin(theta), np.nan)
    v = np.where(wind_vec_valid, -ws_ms * np.cos(theta), np.nan)

    out["wind_speed_ms"] = np.where(ws_valid, ws_ms, np.nan)
    out["wind_from_deg_clean"] = np.where(wd_valid, wd_raw, np.nan)
    out["temp_c_clean"] = np.where(temp_valid, temp_raw, np.nan)
    out["humidity_pct_clean"] = np.where(rh_valid, rh_raw, np.nan)
    out["u_ms"] = u
    out["v_ms"] = v
    out["wind_valid"] = wind_vec_valid.astype(bool)
    out["temp_valid"] = temp_valid.astype(bool)
    out["rh_valid"] = rh_valid.astype(bool)
    out["delay_steps"] = (out["available_step"] - out["event_step"]).astype(int)

    return out.reset_index(drop=True), CleanAudit(
        table="weather_packets",
        raw_rows=raw_n,
        clean_rows=len(out),
        duplicates_removed=dup_removed,
        details={
            "kmh_converted": int((unit == "km/h").sum()),
            "wind_valid": int(wind_vec_valid.sum()),
            "wind_invalid": int((~wind_vec_valid).sum()),
            "wind_speed_outliers": int((ws_raw.notna() & (~np.isclose(ws_raw.fillna(0.0), SENTINEL_VAL)) & (ws_ms > MAX_PLAUSIBLE_WIND_MS)).sum()),
            "wind_dir_invalid": int((wd_raw.notna() & (~np.isclose(wd_raw.fillna(0.0), SENTINEL_VAL)) & ((wd_raw < 0) | (wd_raw > 360))).sum()),
            "temp_valid": int(temp_valid.sum()),
            "rh_valid": int(rh_valid.sum()),
            "max_delay_steps": int(out["delay_steps"].max()) if len(out) else 0,
        },
    )


def clean_core_weather(df: pd.DataFrame) -> tuple[pd.DataFrame, CleanAudit]:
    raw_n = len(df)
    out = df.drop_duplicates(["station_id", "hour"], keep="first").copy()
    ws_raw = pd.to_numeric(out["wind_speed"], errors="coerce")
    unit = out["speed_unit"].astype(str).str.strip().str.lower()
    out["wind_speed_ms"] = np.where(unit == "km/h", ws_raw / 3.6, ws_raw)
    return out.reset_index(drop=True), CleanAudit(
        table="core_weather",
        raw_rows=raw_n,
        clean_rows=len(out),
        duplicates_removed=raw_n - len(out),
        details={"missing_wind_speed": int(ws_raw.isna().sum())},
    )


def clean_historical_transitions(df: pd.DataFrame) -> tuple[pd.DataFrame, CleanAudit]:
    raw_n = len(df)
    out = df.copy()
    n_null_m = int(out["moisture"].isna().sum())
    out["moisture_missing"] = out["moisture"].isna().astype(int)
    return out, CleanAudit(
        table="historical_transitions",
        raw_rows=raw_n,
        clean_rows=len(out),
        duplicates_removed=0,
        details={"missing_moisture": n_null_m, "scenarios": int(out["scenario_id"].nunique())},
    )
