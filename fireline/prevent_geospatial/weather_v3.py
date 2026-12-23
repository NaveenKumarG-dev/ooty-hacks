"""Historical (ERA5), gap-bridge (previous-runs), and forecast weather acquisition for PREVENT v3.

Scientific & temporal-integrity design (Phase 10.2.2):
- Acquires 120+ days (configurable up to 365 d) of hourly weather for CFFDRS moisture-code spin-up.
- Strictly uses Van Wagner (1987) standard observation time: 12:00 Local Solar Time (LST,
  rounded to nearest UTC hour = round(lon / 15)) with trailing 24-hour precipitation ending at
  12:00 LST (requiring >= 22/24 valid hourly values; NEVER silently filling missing hours with 0).
- Also computes an optional, separately labeled afternoon-peak diagnostic (daily T_max / RH_min)
  that is NEVER substituted into the primary 12:00 LST FWI calculation.
- Enforces strict causal ordering: historical target dates never query future observations or
  enable forecast horizons.
- Preserves native weather-grid resolution: maps each 100 m display cell either uniformly (when
  all probe points snap to 1 Open-Meteo model cell or FWI spread < 0.5) or to the nearest distinct
  native Open-Meteo cell (no micro-ripple IDW amplification).
- Strict host allowlist via `ALLOWED_HOSTS`. Zero synthetic fallback weather.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
import numpy as np

from .acquisition import DataAcquisitionError, HTTP_TIMEOUT, _assert_allowed_url
from .cffdrs import compute_vpd_kpa, run_fwi_timeseries
from .spec import DEFAULT_SPINUP_DAYS, SUPPORTED_HORIZONS_HOURS

# Open-Meteo ERA5 archive typically lags wall-clock UTC by ~5-6 days.
ERA5_LAG_DAYS = 6
MIN_PRECIP_HOURS_REQUIRED = 22
UNIFORM_FWI_SPREAD_THRESHOLD = 0.5


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _solar_noon_utc_hour(lon_deg: float) -> tuple[int, float]:
    """Return nearest UTC hour (0..23) corresponding to 12:00 LST and exact offset in hours."""
    exact_offset = lon_deg / 15.0  # hours ahead of UTC
    utc_hour = int(round(12.0 - exact_offset)) % 24
    return utc_hour, exact_offset


def _sample_points_for_bbox(geom: dict[str, Any]) -> list[tuple[float, float]]:
    """Return center + 4 inset probe points spanning the BBOX to detect multi-cell coverage."""
    west, south, east, north = geom["bbox_wgs84"]
    lat_c, lon_c = geom["center_wgs84"]
    if max(geom["width_m"], geom["height_m"]) < 4000.0:
        return [(lat_c, lon_c)]
    return [
        (lat_c, lon_c),
        (south + 0.15 * (north - south), west + 0.15 * (east - west)),
        (south + 0.15 * (north - south), west + 0.85 * (east - west)),
        (south + 0.85 * (north - south), west + 0.15 * (east - west)),
        (south + 0.85 * (north - south), west + 0.85 * (east - west)),
    ]


def _get_json(url: str, timeout: float = 25.0) -> Any:
    _assert_allowed_url(url)
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(url)
            r.raise_for_status()
            return r.json()
    except Exception as exc:
        raise DataAcquisitionError("WEATHER_FETCH_FAILED", f"Open-Meteo request failed ({url.split('?')[0]}): {exc}", 502) from exc


def _as_records(payload: Any, expected: int) -> list[dict[str, Any]]:
    recs = payload if isinstance(payload, list) else [payload]
    if len(recs) != expected:
        raise DataAcquisitionError(
            "WEATHER_INVALID_RESPONSE",
            f"Unexpected Open-Meteo batch length: got {len(recs)}, expected {expected}.",
            502,
        )
    return recs


def _merge_hourly_series(
    segments: list[tuple[str, dict[str, Any]]],
) -> tuple[dict[str, dict[str, float | str | None]], dict[str, Any]]:
    """Merge hourly dicts keyed by UTC timestamp `YYYY-MM-DDTHH:00` with explicit precedence & dedup stats.

    Segments are ordered from LOWEST to HIGHEST priority for filling nulls, EXCEPT that
    `reanalysis_era5` values are always preserved for historical dates where finite.
    """
    priority = {
        "forecast_open_meteo": 1,
        "gap_bridge_previous_runs": 2,
        "reanalysis_era5": 3,
    }
    merged: dict[str, dict[str, float | str | None]] = {}
    duplicate_count = 0
    replaced_count = 0
    fields = (
        ("temp_c", "temperature_2m"),
        ("rh_pct", "relative_humidity_2m"),
        ("wind_kmh", "wind_speed_10m"),
        ("wind_dir_deg", "wind_direction_10m"),
        ("precip_mm", "precipitation"),
    )

    for origin, rec in segments:
        hourly = rec.get("hourly") or {}
        times = hourly.get("time") or []
        p_new = priority.get(origin, 0)
        for i, raw_ts in enumerate(times):
            if not raw_ts or len(str(raw_ts)) < 13:
                continue
            ts = str(raw_ts)[:13] + ":00"
            row = merged.get(ts)
            if row is None:
                row = {"_prio": {}, "_origin": {}}  # type: ignore[assignment]
                merged[ts] = row
            else:
                duplicate_count += 1
            for out_k, in_k in fields:
                arr = hourly.get(in_k)
                if arr is None or i >= len(arr):
                    continue
                val = arr[i]
                if val is None:
                    continue
                fval = float(val)
                if not math.isfinite(fval):
                    continue
                old_p = row["_prio"].get(out_k, -1)  # type: ignore[union-attr]
                if out_k not in row or row[out_k] is None or p_new > old_p:
                    if out_k in row and row[out_k] is not None:
                        replaced_count += 1
                    row[out_k] = fval
                    row["_prio"][out_k] = p_new  # type: ignore[union-attr]
                    row["_origin"][out_k] = origin  # type: ignore[union-attr]

    # Drop empty timestamps and flatten dominant origin label.
    clean: dict[str, dict[str, float | str | None]] = {}
    for ts in sorted(merged.keys()):
        raw = merged[ts]
        origins = list(set((raw.get("_origin") or {}).values()))  # type: ignore[union-attr]
        clean[ts] = {
            "temp_c": raw.get("temp_c"),
            "rh_pct": raw.get("rh_pct"),
            "wind_kmh": raw.get("wind_kmh"),
            "wind_dir_deg": raw.get("wind_dir_deg"),
            "precip_mm": raw.get("precip_mm"),
            "origin": (
                "reanalysis_era5" if "reanalysis_era5" in origins and len(origins) == 1
                else "gap_bridge_previous_runs" if origins == ["gap_bridge_previous_runs"]
                else "forecast_open_meteo" if origins == ["forecast_open_meteo"]
                else "+".join(sorted(origins)) if origins
                else "missing"
            ),
        }
    return clean, {
        "total_unique_hours": len(clean),
        "duplicate_timestamps_merged": duplicate_count,
        "values_upgraded_by_higher_priority_source": replaced_count,
    }


def _build_daily_records(
    hourly_map: dict[str, dict[str, float | str | None]],
    start_day: date,
    end_day: date,
    noon_utc_hour: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build causal 12:00 LST daily records + separate non-standard T_max/RH_min peak diagnostics."""
    records: list[dict[str, Any]] = []
    missing_days = 0
    partial_precip_days = 0
    origin_counts: dict[str, int] = {}

    cur = start_day
    while cur <= end_day:
        noon_dt = datetime(cur.year, cur.month, cur.day, noon_utc_hour, tzinfo=timezone.utc)
        noon_key = noon_dt.strftime("%Y-%m-%dT%H:00")
        h_row = hourly_map.get(noon_key) or {}

        # Trailing 24 h precipitation ending at 12:00 LST (inclusive of noon hour, 24 hourly steps).
        p_sum = 0.0
        p_valid = 0
        t_window: list[float] = []
        rh_window: list[float] = []
        p_origins: set[str] = set()
        for back in range(24):
            dt_k = (noon_dt - timedelta(hours=back)).strftime("%Y-%m-%dT%H:00")
            hr = hourly_map.get(dt_k)
            if not hr:
                continue
            pv = hr.get("precip_mm")
            if isinstance(pv, (int, float)) and math.isfinite(float(pv)):
                p_sum += max(0.0, float(pv))
                p_valid += 1
                org = hr.get("origin")
                if isinstance(org, str) and org != "missing":
                    p_origins.add(org)
            tv = hr.get("temp_c")
            if isinstance(tv, (int, float)) and math.isfinite(float(tv)):
                t_window.append(float(tv))
            rv = hr.get("rh_pct")
            if isinstance(rv, (int, float)) and math.isfinite(float(rv)):
                rh_window.append(float(rv))

        temp_c = h_row.get("temp_c") if isinstance(h_row.get("temp_c"), (int, float)) else None
        rh_pct = h_row.get("rh_pct") if isinstance(h_row.get("rh_pct"), (int, float)) else None
        wind_kmh = h_row.get("wind_kmh") if isinstance(h_row.get("wind_kmh"), (int, float)) else None
        wind_dir = h_row.get("wind_dir_deg") if isinstance(h_row.get("wind_dir_deg"), (int, float)) else None

        precip_24h: float | None = None
        if p_valid >= MIN_PRECIP_HOURS_REQUIRED:
            precip_24h = round(p_sum, 3)
            if p_valid < 24:
                partial_precip_days += 1
        elif p_valid > 0:
            partial_precip_days += 1

        origin = str(h_row.get("origin") or "missing")
        if temp_c is None or rh_pct is None or wind_kmh is None or precip_24h is None:
            missing_days += 1
        origin_counts[origin] = origin_counts.get(origin, 0) + 1

        # Separate non-standard afternoon-peak diagnostic (NEVER fed to primary 12:00 LST FWI)
        t_max_diag = round(max(t_window), 2) if t_window else None
        rh_min_diag = round(min(rh_window), 1) if rh_window else None

        records.append({
            "date": cur.isoformat(),
            "month": cur.month,
            "valid_time_utc": noon_dt.isoformat().replace("+00:00", "Z"),
            "temp_c": None if temp_c is None else float(temp_c),
            "rh_pct": None if rh_pct is None else float(rh_pct),
            "wind_kmh": None if wind_kmh is None else max(0.0, float(wind_kmh)),
            "wind_dir_deg": None if wind_dir is None else float(wind_dir) % 360.0,
            "precip_mm": precip_24h,
            "precip_valid_hours": p_valid,
            "data_origin": origin,
            "diag_tmax_c": t_max_diag,
            "diag_rhmin_pct": rh_min_diag,
        })
        cur += timedelta(days=1)

    return records, {
        "total_days": len(records),
        "missing_days": missing_days,
        "partial_precip_days": partial_precip_days,
        "origin_counts": origin_counts,
    }


def _dedup_native_points(
    probe_pts: list[tuple[float, float]],
    archive_recs: list[dict[str, Any]],
    prev_recs: list[dict[str, Any]] | None,
    fc_recs: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Collapse probes snapped to the same native Open-Meteo model grid point."""
    seen: dict[tuple[float, float], int] = {}
    unique_nodes: list[dict[str, Any]] = []
    for idx, (plat, plon) in enumerate(probe_pts):
        ar = archive_recs[idx]
        # Use operational/forecast snapped coordinates when present, else archive coordinates.
        ref = fc_recs[idx] if fc_recs else ar
        slat = float(ref.get("latitude", plat))
        slon = float(ref.get("longitude", plon))
        key = (round(slat, 4), round(slon, 4))
        if key in seen:
            continue
        seen[key] = idx
        segments: list[tuple[str, dict[str, Any]]] = []
        if fc_recs is not None:
            segments.append(("forecast_open_meteo", fc_recs[idx]))
        if prev_recs is not None:
            segments.append(("gap_bridge_previous_runs", prev_recs[idx]))
        segments.append(("reanalysis_era5", ar))
        unique_nodes.append({
            "probe_lat": plat,
            "probe_lon": plon,
            "snapped_lat": slat,
            "snapped_lon": slon,
            "elevation_m": ref.get("elevation"),
            "segments": segments,
        })
    return unique_nodes


def fetch_historical_and_forecast_weather(
    geom: dict[str, Any],
    *,
    spinup_days: int = DEFAULT_SPINUP_DAYS,
    analysis_date: str | None = None,
) -> dict[str, Any]:
    """Acquire historical + gap-bridge + forecast hourly series and compute CFFDRS indices.

    Returns a compact, JSON-serializable weather bundle covering ALL supported horizons
    (`0, 24, 48, 72, 96 h` for operational runs; `0 h` only for causal historical replays)
    per distinct native Open-Meteo model grid cell, plus metadata for spatial mapping and cache.
    """
    retrieved_dt = _utc_now()
    retrieved_iso = retrieved_dt.isoformat().replace("+00:00", "Z")
    lat_c, lon_c = geom["center_wgs84"]
    noon_utc_hour, exact_lst_offset = _solar_noon_utc_hour(lon_c)

    # Determine causal target date `d0` (local solar date)
    lst_now = retrieved_dt + timedelta(hours=exact_lst_offset)
    is_historical = analysis_date is not None
    if is_historical:
        d0 = date.fromisoformat(analysis_date)  # type: ignore[arg-type]
        if d0 > retrieved_dt.date():
            raise DataAcquisitionError(
                "FUTURE_ANALYSIS_DATE",
                f"Historical analysis_date ({analysis_date}) cannot be in the future.",
                422,
            )
    else:
        d0 = lst_now.date()

    # Fetch spinup_days + 2 extra days so day 0 of spin-up has complete 24h trailing precip.
    hist_start = d0 - timedelta(days=int(spinup_days) + 2)
    era5_cutoff = retrieved_dt.date() - timedelta(days=ERA5_LAG_DAYS)
    hist_end_era5 = min(d0, era5_cutoff)
    need_recent_bridge = (not is_historical) or (d0 > era5_cutoff)

    probe_pts = _sample_points_for_bbox(geom)
    lats_q = ",".join(f"{p[0]:.5f}" for p in probe_pts)
    lons_q = ",".join(f"{p[1]:.5f}" for p in probe_pts)
    hourly_vars = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m"

    archive_url = (
        "https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lats_q}&longitude={lons_q}"
        f"&start_date={hist_start.isoformat()}&end_date={hist_end_era5.isoformat()}"
        f"&hourly={hourly_vars}&wind_speed_unit=kmh&timezone=GMT"
    )
    archive_recs = _as_records(_get_json(archive_url, timeout=30.0), len(probe_pts))

    prev_recs: list[dict[str, Any]] | None = None
    fc_recs: list[dict[str, Any]] | None = None
    endpoints_used = ["archive-api.open-meteo.com/v1/archive"]

    if need_recent_bridge:
        gap_days = max(7, min(20, (d0 - hist_end_era5).days + 4))
        prev_url = (
            "https://previous-runs-api.open-meteo.com/v1/forecast"
            f"?latitude={lats_q}&longitude={lons_q}"
            f"&past_days={gap_days}&forecast_days=1"
            f"&hourly={hourly_vars}&wind_speed_unit=kmh&timezone=GMT"
        )
        prev_recs = _as_records(_get_json(prev_url, timeout=HTTP_TIMEOUT), len(probe_pts))
        endpoints_used.append("previous-runs-api.open-meteo.com/v1/forecast")

    if not is_historical:
        fc_url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lats_q}&longitude={lons_q}"
            "&past_days=2&forecast_days=5"
            f"&hourly={hourly_vars}&wind_speed_unit=kmh&timezone=GMT"
        )
        fc_recs = _as_records(_get_json(fc_url, timeout=HTTP_TIMEOUT), len(probe_pts))
        endpoints_used.append("api.open-meteo.com/v1/forecast")

    unique_nodes = _dedup_native_points(probe_pts, archive_recs, prev_recs, fc_recs)

    series_start = d0 - timedelta(days=int(spinup_days))
    series_end = d0 if is_historical else (d0 + timedelta(days=4))

    cell_bundles: list[dict[str, Any]] = []
    for node in unique_nodes:
        hourly_map, merge_stats = _merge_hourly_series(node["segments"])
        daily_recs, daily_stats = _build_daily_records(hourly_map, series_start, series_end, noon_utc_hour)
        fwi_rows = run_fwi_timeseries(
            daily_recs,
            lat_deg=node["snapped_lat"],
            lat_adjust=True,
            strict_missing=True,
        )
        # Also evaluate the non-standard afternoon peak formulation (T_max / RH_min) SEPARATELY for comparison.
        peak_inputs = [
            {
                **r,
                "temp_c": r["diag_tmax_c"],
                "rh_pct": r["diag_rhmin_pct"],
            }
            for r in daily_recs
        ]
        peak_fwi_rows = run_fwi_timeseries(
            peak_inputs,
            lat_deg=node["snapped_lat"],
            lat_adjust=True,
            strict_missing=True,
        )
        by_horizon: dict[str, dict[str, Any]] = {}
        for h_hrs in SUPPORTED_HORIZONS_HOURS:
            target = d0 + timedelta(hours=h_hrs)
            t_str = target.isoformat()
            match_idx = next((i for i, r in enumerate(fwi_rows) if r["date"] == t_str), None)
            if match_idx is None:
                continue
            r_std = fwi_rows[match_idx]
            r_pk = peak_fwi_rows[match_idx]
            d_in = daily_recs[match_idx]
            by_horizon[str(h_hrs)] = {
                **r_std,
                "horizon_hours": h_hrs,
                "temp_c": d_in["temp_c"],
                "rh_pct": d_in["rh_pct"],
                "wind_kmh": d_in["wind_kmh"],
                "wind_ms": None if d_in["wind_kmh"] is None else round(d_in["wind_kmh"] / 3.6, 3),
                "wind_dir_deg": d_in["wind_dir_deg"],
                "precip_24h_mm": d_in["precip_mm"],
                "precip_valid_hours": d_in["precip_valid_hours"],
                "valid_time_utc": d_in["valid_time_utc"],
                "vpd_kpa": None if (d_in["temp_c"] is None or d_in["rh_pct"] is None) else round(compute_vpd_kpa(d_in["temp_c"], d_in["rh_pct"]), 3),
                "diag_afternoon_peak_fwi": r_pk.get("fwi"),
                "diag_afternoon_peak_tmax_c": d_in["diag_tmax_c"],
                "diag_afternoon_peak_rhmin_pct": d_in["diag_rhmin_pct"],
            }
        # Compact recent 14-day trail for audit/UI inspection without bloating cache.
        cell_bundles.append({
            "snapped_lat": node["snapped_lat"],
            "snapped_lon": node["snapped_lon"],
            "elevation_m": node["elevation_m"],
            "merge_stats": merge_stats,
            "daily_stats": daily_stats,
            "horizons": by_horizon,
            "recent_history": fwi_rows[-14:] if len(fwi_rows) >= 14 else fwi_rows,
            # Store daily raw meteorological inputs so offline spin-up / recomputation works cleanly!
            "daily_inputs": daily_recs,
        })

    # Determine horizon availability strictly from actual finite CFFDRS outputs across ALL cells.
    horizon_availability: dict[str, dict[str, Any]] = {}
    for h_hrs in SUPPORTED_HORIZONS_HOURS:
        hs = str(h_hrs)
        if is_historical and h_hrs > 0:
            horizon_availability[hs] = {
                "available": False,
                "reason": "Forecast horizons are disabled for historical reanalysis dates to preserve strict temporal causality.",
            }
            continue
        valid_cells = [cb["horizons"].get(hs) for cb in cell_bundles if cb["horizons"].get(hs, {}).get("valid")]
        if len(valid_cells) == len(cell_bundles) and len(valid_cells) > 0:
            horizon_availability[hs] = {
                "available": True,
                "valid_time_utc": valid_cells[0]["valid_time_utc"],
                "data_origin": valid_cells[0]["data_origin"],
            }
        else:
            horizon_availability[hs] = {
                "available": False,
                "reason": "Required 12:00 LST meteorological inputs are incomplete or unavailable for this horizon.",
            }

    return {
        "mode": "historical_reanalysis" if is_historical else "operational_forecast",
        "target_date_local": d0.isoformat(),
        "retrieved_utc": retrieved_iso,
        "forecast_issue_time_utc": None,
        "forecast_issue_time_note": (
            "Historical ERA5 reanalysis does not have a forecast issuance time."
            if is_historical
            else "Upstream NWP model issuance time is not exposed by Open-Meteo /v1/forecast; retrieved_utc records retrieval time only."
        ),
        "spinup_days": int(spinup_days),
        "spinup_start_date": series_start.isoformat(),
        "observation_time_convention": "12:00 LST (nearest UTC hour) with trailing 24h precipitation (Van Wagner 1987)",
        "noon_utc_hour": noon_utc_hour,
        "exact_lst_utc_offset_hours": round(exact_lst_offset, 3),
        "probe_points_requested": len(probe_pts),
        "distinct_native_cells": len(cell_bundles),
        "endpoints_used": endpoints_used,
        "native_resolution_description": (
            "ERA5 historical reanalysis (~25 km) + previous-runs / operational forecast (~9–11 km)"
            if not is_historical
            else "ERA5 historical reanalysis (~25 km)"
        ),
        "horizon_availability": horizon_availability,
        "cells": cell_bundles,
        "license": "Open-Meteo (Copernicus ERA5 / operational NWP) — non-commercial / CC BY 4.0",
    }


def map_weather_cells_to_grid(
    weather_bundle: dict[str, Any],
    geom: dict[str, Any],
    horizon_hours: int,
    *,
    force_recompute_cffdrs: bool = False,
) -> dict[str, Any]:
    """Project native weather-cell CFFDRS results onto the display grid honestly (no fake ripples).

    - When `force_recompute_cffdrs=True` (e.g., offline recomputation), recomputes ALL 6 CFFDRS
      indices fresh from the stored raw daily meteorological inputs.
    - If only 1 distinct native cell exists OR max FWI spread across cells < 0.5, fills uniformly
      with the cell nearest the BBOX center.
    - Otherwise assigns each display cell to its nearest native weather cell (coarse footprint).
    """
    from .cffdrs import classify_fwi_effis, classify_index_effis, ffmc_to_dfmc_pct

    hs = str(int(horizon_hours))
    h_avail = (weather_bundle.get("horizon_availability") or {}).get(hs) or {}
    if not h_avail.get("available"):
        raise DataAcquisitionError(
            "HORIZON_UNAVAILABLE",
            h_avail.get("reason") or f"Horizon +{horizon_hours}h is not supported for this analysis.",
            422,
        )

    target_date = (date.fromisoformat(weather_bundle["target_date_local"]) + timedelta(hours=int(horizon_hours))).isoformat()
    cells = weather_bundle["cells"]

    resolved: list[dict[str, Any]] = []
    for cb in cells:
        if force_recompute_cffdrs and cb.get("daily_inputs"):
            recomputed = run_fwi_timeseries(
                cb["daily_inputs"],
                lat_deg=cb["snapped_lat"],
                lat_adjust=True,
                strict_missing=True,
            )
            match_i = next((i for i, r in enumerate(recomputed) if r["date"] == target_date), None)
            if match_i is None:
                raise DataAcquisitionError("HORIZON_MISSING_IN_CACHE", f"Cached bundle lacks date {target_date}.", 404)
            r_std = recomputed[match_i]
            d_in = cb["daily_inputs"][match_i]
            item = {
                **r_std,
                "snapped_lat": cb["snapped_lat"],
                "snapped_lon": cb["snapped_lon"],
                "temp_c": d_in["temp_c"],
                "rh_pct": d_in["rh_pct"],
                "wind_kmh": d_in["wind_kmh"],
                "wind_ms": None if d_in["wind_kmh"] is None else round(d_in["wind_kmh"] / 3.6, 3),
                "wind_dir_deg": d_in["wind_dir_deg"],
                "precip_24h_mm": d_in["precip_mm"],
                "valid_time_utc": d_in["valid_time_utc"],
                "vpd_kpa": None if (d_in["temp_c"] is None or d_in["rh_pct"] is None) else round(compute_vpd_kpa(d_in["temp_c"], d_in["rh_pct"]), 3),
                "diag_afternoon_peak_fwi": cb["horizons"].get(hs, {}).get("diag_afternoon_peak_fwi"),
                "diag_afternoon_peak_tmax_c": d_in.get("diag_tmax_c"),
                "diag_afternoon_peak_rhmin_pct": d_in.get("diag_rhmin_pct"),
            }
        else:
            raw_item = cb["horizons"].get(hs)
            if not raw_item:
                raise DataAcquisitionError("HORIZON_MISSING_IN_CACHE", f"Horizon +{horizon_hours}h absent in bundle.", 404)
            item = {
                **raw_item,
                "snapped_lat": cb["snapped_lat"],
                "snapped_lon": cb["snapped_lon"],
            }
        resolved.append(item)

    h, w = geom["grid_height"], geom["grid_width"]
    west, south, east, north = geom["bbox_wgs84"]
    lat_c, lon_c = geom["center_wgs84"]
    center_idx = int(np.argmin([(r["snapped_lat"] - lat_c) ** 2 + (r["snapped_lon"] - lon_c) ** 2 for r in resolved]))

    fwi_vals = [float(r["fwi"]) for r in resolved if r.get("fwi") is not None]
    fwi_spread = (max(fwi_vals) - min(fwi_vals)) if len(fwi_vals) >= 2 else 0.0

    if len(resolved) == 1:
        assign = np.zeros((h, w), dtype=np.int32)
        spatial_mode = "uniform_single_native_weather_cell"
    elif fwi_spread < UNIFORM_FWI_SPREAD_THRESHOLD:
        assign = np.full((h, w), center_idx, dtype=np.int32)
        spatial_mode = f"uniform_subthreshold_spread (ΔFWI={fwi_spread:.2f} < {UNIFORM_FWI_SPREAD_THRESHOLD})"
    else:
        lons = west + (np.arange(w) + 0.5) * (east - west) / w
        lats = north - (np.arange(h) + 0.5) * (north - south) / h
        glon, glat = np.meshgrid(lons, lats)
        dists = np.stack(
            [(glat - r["snapped_lat"]) ** 2 + (glon - r["snapped_lon"]) ** 2 for r in resolved],
            axis=0,
        )
        assign = np.argmin(dists, axis=0).astype(np.int32)
        spatial_mode = f"nearest_native_weather_cell ({len(resolved)} distinct cells, ΔFWI={fwi_spread:.2f})"

    def fill(key: str) -> np.ndarray:
        vals = np.array(
            [np.nan if r.get(key) is None else float(r[key]) for r in resolved],
            dtype=np.float32,
        )
        return vals[assign]

    fwi_g = fill("fwi")
    ffmc_g = fill("ffmc")
    dmc_g = fill("dmc")
    dc_g = fill("dc")
    isi_g = fill("isi")
    bui_g = fill("bui")
    dfmc_g = np.where(np.isfinite(ffmc_g), ffmc_to_dfmc_pct(ffmc_g), np.nan).astype(np.float32)
    vpd_g = fill("vpd_kpa")
    temp_g = fill("temp_c")
    rh_g = fill("rh_pct")
    ws_ms_g = fill("wind_ms")
    ws_kmh_g = fill("wind_kmh")
    wdir_g = fill("wind_dir_deg")
    rain_g = fill("precip_24h_mm")

    c0 = resolved[center_idx]
    fwi_c = c0.get("fwi")
    # Build native-cell metadata for inspection & optional boundary display.
    native_cells_meta: list[dict[str, Any]] = []
    for idx_n, r in enumerate(resolved):
        fv = r.get("fwi")
        cls_m = classify_fwi_effis(fv) if fv is not None else {"key": "missing", "label": "Unavailable"}
        native_cells_meta.append({
            "cell_id": idx_n,
            "snapped_lat": round(float(r["snapped_lat"]), 4),
            "snapped_lon": round(float(r["snapped_lon"]), 4),
            "fwi": r.get("fwi"),
            "fwi_class": cls_m["key"],
            "fwi_class_label": cls_m["label"],
            "ffmc": r.get("ffmc"),
            "dmc": r.get("dmc"),
            "dc": r.get("dc"),
            "isi": r.get("isi"),
            "bui": r.get("bui"),
            "temp_c": r.get("temp_c"),
            "rh_pct": r.get("rh_pct"),
            "wind_kmh": r.get("wind_kmh"),
            "precip_24h_mm": r.get("precip_24h_mm"),
        })

    # Compute exact valid-time status relative to retrieval time (never claim future valid times are observed).
    valid_iso = c0.get("valid_time_utc")
    ret_iso = weather_bundle.get("retrieved_utc")
    is_future_valid = False
    if valid_iso and ret_iso:
        try:
            vd = datetime.fromisoformat(str(valid_iso).replace("Z", "+00:00"))
            rd = datetime.fromisoformat(str(ret_iso).replace("Z", "+00:00"))
            is_future_valid = vd > rd
        except ValueError:
            is_future_valid = int(horizon_hours) > 0
    else:
        is_future_valid = int(horizon_hours) > 0
    valid_time_status = (
        "historical_reanalysis"
        if weather_bundle.get("mode") == "historical_reanalysis"
        else ("forecast_future" if is_future_valid else "elapsed_model_estimate")
    )

    return {
        "grids": {
            "fwi": fwi_g,
            "ffmc": ffmc_g,
            "dmc": dmc_g,
            "dc": dc_g,
            "isi": isi_g,
            "bui": bui_g,
            "dfmc_pct": dfmc_g,
            "vpd_kpa": vpd_g,
            "temperature_c": temp_g,
            "relative_humidity_pct": rh_g,
            "wind_speed_ms": ws_ms_g,
            "wind_speed_kmh": ws_kmh_g,
            "wind_dir_from_deg": wdir_g,
            "precipitation_24h_mm": rain_g,
            "native_cell_index": assign.astype(np.int32),
        },
        "native_cells": native_cells_meta,
        "valid_time_status": valid_time_status,
        "is_future_valid_time": is_future_valid,
        "center_summary": {
            "date": target_date,
            "horizon_hours": int(horizon_hours),
            "valid_time_utc": valid_iso,
            "valid_time_status": valid_time_status,
            "is_future_valid_time": is_future_valid,
            "data_origin": c0.get("data_origin"),
            "fwi": c0.get("fwi"),
            "fwi_aggregation": "center_native_cell",
            "fwi_min": round(float(np.nanmin(fwi_g)), 2) if np.isfinite(fwi_g).any() else None,
            "fwi_max": round(float(np.nanmax(fwi_g)), 2) if np.isfinite(fwi_g).any() else None,
            "fwi_mean": round(float(np.nanmean(fwi_g)), 2) if np.isfinite(fwi_g).any() else None,
            "fwi_median": round(float(np.nanmedian(fwi_g)), 2) if np.isfinite(fwi_g).any() else None,
            "fwi_class": classify_fwi_effis(fwi_c)["key"] if fwi_c is not None else "missing",
            "fwi_class_label": classify_fwi_effis(fwi_c)["label"] if fwi_c is not None else "Unavailable",
            "fwi_below_5_2_very_low": bool(fwi_c is not None and fwi_c < 5.2),
            "ffmc": c0.get("ffmc"),
            "ffmc_class": classify_index_effis("ffmc", c0.get("ffmc"))["label"] if c0.get("ffmc") is not None else "Unavailable",
            "dmc": c0.get("dmc"),
            "dmc_class": classify_index_effis("dmc", c0.get("dmc"))["label"] if c0.get("dmc") is not None else "Unavailable",
            "dc": c0.get("dc"),
            "dc_class": classify_index_effis("dc", c0.get("dc"))["label"] if c0.get("dc") is not None else "Unavailable",
            "isi": c0.get("isi"),
            "isi_class": classify_index_effis("isi", c0.get("isi"))["label"] if c0.get("isi") is not None else "Unavailable",
            "bui": c0.get("bui"),
            "bui_class": classify_index_effis("bui", c0.get("bui"))["label"] if c0.get("bui") is not None else "Unavailable",
            "dfmc_pct": c0.get("dfmc_pct"),
            "dsr": c0.get("dsr"),
            "vpd_kpa": c0.get("vpd_kpa"),
            "temperature_c_mean": round(float(np.nanmean(temp_g)), 2) if np.isfinite(temp_g).any() else None,
            "relative_humidity_pct_mean": round(float(np.nanmean(rh_g)), 1) if np.isfinite(rh_g).any() else None,
            "wind_speed_ms_mean": round(float(np.nanmean(ws_ms_g)), 2) if np.isfinite(ws_ms_g).any() else None,
            "wind_speed_kmh_mean": round(float(np.nanmean(ws_kmh_g)), 1) if np.isfinite(ws_kmh_g).any() else None,
            "wind_dir_from_deg_mean": round(float(np.nanmean(wdir_g)), 1) if np.isfinite(wdir_g).any() else None,
            "precipitation_24h_mm_mean": round(float(np.nanmean(rain_g)), 2) if np.isfinite(rain_g).any() else None,
            "diag_afternoon_peak_fwi": c0.get("diag_afternoon_peak_fwi"),
            "diag_afternoon_peak_tmax_c": c0.get("diag_afternoon_peak_tmax_c"),
            "diag_afternoon_peak_rhmin_pct": c0.get("diag_afternoon_peak_rhmin_pct"),
        },
        "spatial_mode": spatial_mode,
        "fwi_spread_across_native_cells": round(fwi_spread, 3),
        "distinct_native_cells": len(resolved),
        "recomputed_from_raw_daily": force_recompute_cffdrs,
        "recent_history": cells[center_idx].get("recent_history", []),
    }
