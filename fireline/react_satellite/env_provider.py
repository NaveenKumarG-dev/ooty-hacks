"""Environmental input acquisition for satellite-driven REACT forecasting.

Reuses `fireline.prevent_geospatial.acquisition` (Copernicus DEM GLO-30 30 m,
ESA WorldCover 10 m, Simard 1968 EMC proxy) and adds:
1. Optional static-only US PyroStack FBFM40 matcher (strictly reads ONLY static
   terrain/fuel GeoTIFFs from allowlisted 2019/2023 CONUS domains; NEVER accesses
   `farea`, `fline`, `frp`, or locked 2024 holdout directories!).
2. Causal Open-Meteo Archive / Forecast weather acquisition ending strictly at or
   before the satellite acquisition timestamp (`<= origin_utc`).
3. Explicit separation of causal `issue_persistence` vs non-causal
   `retrospective_historical_weather` hourly forcing.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.crs import CRS as RioCRS
from rasterio.transform import Affine, from_origin
from rasterio.warp import Resampling, reproject

from fireline.data.discovery import match_veg_fm_topo_layer
from fireline.prevent_geospatial.acquisition import (
    _idw_grid,
    fetch_terrain_and_derivatives,
    fetch_worldcover,
    simard_emc_pct,
)
from fireline.prevent_geospatial.spec import ALLOWED_HOSTS
from fireline.react.benchmark import grid_north_offset
from fireline.react.environment import SimulationScenario, WeatherState
from fireline.react.fuel_models import build_fuel_arrays
from fireline.react_historical.allowlist import (
    ALLOWED_DATASET_SUBPATHS,
    ALLOWED_YEARS,
    PYROSTACK_LOCAL_CS_OVERRIDE,
    PYROSTACK_LOCAL_CS_SUBSTRING,
    validate_incident_id,
)

STATIC_MATCH_CACHE: list[dict[str, Any]] | None = None


def _is_locked_or_disallowed(path: Path) -> bool:
    name = path.name.lower()
    return "2024" in name or "holdout" in name or "blind" in name


def _assert_allowed_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise RuntimeError(f"Disallowed external host: {parsed.hostname}")


def _compute_tile_ids(bbox_wgs84: list[float]) -> tuple[list[str], list[str]]:
    west, south, east, north = bbox_wgs84
    dem_tiles = [
        f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
        for lat in range(math.floor(south), math.floor(north) + 1)
        for lon in range(math.floor(west), math.floor(east) + 1)
    ]
    wc_tiles = [
        f"{'N' if lat0 >= 0 else 'S'}{abs(lat0):02d}{'E' if lon0 >= 0 else 'W'}{abs(lon0):03d}"
        for lat0 in range(3 * math.floor(south / 3), 3 * math.floor(north / 3) + 1, 3)
        for lon0 in range(3 * math.floor(west / 3), 3 * math.floor(east / 3) + 1, 3)
    ]
    return dem_tiles, wc_tiles


def _index_allowlisted_static_pyrostack_domains(repo_root: Path) -> list[dict[str, Any]]:
    """Index bounding boxes of static-only 2019/2023 PyroStack terrain/fuel rasters.

    HARD SECURITY INVARIANT: Never scans or touches 2024/holdout/blind directories,
    and never reads `farea`, `fline`, or `frp` rasters.
    """
    global STATIC_MATCH_CACHE
    if STATIC_MATCH_CACHE is not None:
        return STATIC_MATCH_CACHE

    entries: list[dict[str, Any]] = []
    ps_root = repo_root / "datasets" / "PyroStack"
    if not ps_root.is_dir():
        STATIC_MATCH_CACHE = entries
        return entries

    for year in ALLOWED_YEARS:
        cubes_dir = repo_root / ALLOWED_DATASET_SUBPATHS[year]
        if not cubes_dir.is_dir():
            continue
        for inc_dir in sorted(cubes_dir.iterdir()):
            if not inc_dir.is_dir():
                continue
            if _is_locked_or_disallowed(inc_dir):
                continue
            try:
                validate_incident_id(inc_dir.name)
            except Exception:
                continue
            # Strictly inspect static-only subdirectories (NEVER open fire_spread/!).
            static_files: dict[str, Path] = {}
            topo_dir = inc_dir / "veg_fm_topo"
            if topo_dir.is_dir():
                for tif in sorted(topo_dir.iterdir()):
                    if tif.is_file() and tif.suffix.lower() in {".tif", ".tiff"} and not tif.name.startswith("._"):
                        key = match_veg_fm_topo_layer(tif.name)
                        if key in ("elev", "slpd", "asp", "fbfm40") and key not in static_files:
                            static_files[key] = tif
            fs_dir = inc_dir / "fuel_structure"
            if fs_dir.is_dir():
                cc_path = fs_dir / "cc.tif"
                if cc_path.is_file():
                    static_files["cc"] = cc_path
            if not all(k in static_files for k in ("elev", "slpd", "asp", "fbfm40")):
                continue
            try:
                with rasterio.open(static_files["fbfm40"]) as src:
                    crs = src.crs
                    wkt = crs.to_wkt() if crs else ""
                    if crs is None or PYROSTACK_LOCAL_CS_SUBSTRING in wkt:
                        crs_str = PYROSTACK_LOCAL_CS_OVERRIDE
                    else:
                        crs_str = crs.to_string()
                    b = src.bounds
                    entries.append({
                        "incident_id": inc_dir.name,
                        "year": year,
                        "crs": crs_str,
                        "bounds_proj": [float(b.left), float(b.bottom), float(b.right), float(b.top)],
                        "files": static_files,
                    })
            except Exception:
                continue

    STATIC_MATCH_CACHE = entries
    return entries


def try_match_conus_static_fbfm40(repo_root: Path, window_5070: dict[str, Any]) -> dict[str, Any] | None:
    """Return validated US FBFM40 terrain/fuel grids if `window_5070` lies inside an allowed static cube."""
    if window_5070["crs"] != "EPSG:5070":
        return None
    w_l, w_b, w_r, w_t = window_5070["bounds_proj"]
    candidates = _index_allowlisted_static_pyrostack_domains(repo_root)
    match = None
    for e in candidates:
        if e["crs"] != "EPSG:5070":
            continue
        el, eb, er, et = e["bounds_proj"]
        # Strictly require complete spatial containment so zero artificial edge padding is invented.
        if el <= w_l and eb <= w_b and er >= w_r and et >= w_t:
            match = e
            break
    if match is None:
        return None

    dst_tr = Affine(*window_5070["transform"])
    dst_h, dst_w = int(window_5070["height"]), int(window_5070["width"])
    dst_crs = RioCRS.from_string("EPSG:5070")

    def _read_static(key: str, resamp: Resampling, dtype: np.dtype, nodata_out: float) -> tuple[np.ndarray, np.ndarray]:
        path = match["files"][key]
        out = np.full((dst_h, dst_w), nodata_out, dtype=dtype)
        with rasterio.open(path) as src:
            wkt = src.crs.to_wkt() if src.crs else ""
            src_crs = (
                RioCRS.from_string(PYROSTACK_LOCAL_CS_OVERRIDE)
                if src.crs is None or PYROSTACK_LOCAL_CS_SUBSTRING in wkt
                else src.crs
            )
            reproject(
                source=rasterio.band(src, 1),
                destination=out,
                src_transform=src.transform,
                src_crs=src_crs,
                src_nodata=src.nodata,
                dst_transform=dst_tr,
                dst_crs=dst_crs,
                dst_nodata=nodata_out,
                resampling=resamp,
            )
        valid = np.isfinite(out) & (out != nodata_out)
        return out, valid

    elev, elev_v = _read_static("elev", Resampling.bilinear, np.dtype("float32"), -9999.0)
    slpd, slpd_v = _read_static("slpd", Resampling.bilinear, np.dtype("float32"), -9999.0)
    asp, asp_v = _read_static("asp", Resampling.nearest, np.dtype("float32"), -9999.0)
    fbfm, fbfm_v = _read_static("fbfm40", Resampling.nearest, np.dtype("float32"), -9999.0)
    if "cc" in match["files"]:
        cc, cc_v = _read_static("cc", Resampling.bilinear, np.dtype("float32"), -9999.0)
        canopy = np.where(cc_v, np.clip(cc, 0.0, 100.0), 0.0).astype(np.float32)
    else:
        canopy = np.zeros((dst_h, dst_w), dtype=np.float32)

    valid = elev_v & slpd_v & fbfm_v
    fuel_grid = np.where(fbfm_v & np.isfinite(fbfm), fbfm, 99.0).astype(np.float32)
    _, burnable, unmapped = build_fuel_arrays(fuel_grid, valid_mask=valid)
    if unmapped > 0 or valid.sum() < 64:
        return None

    return {
        "elevation_m": np.where(elev_v, elev, np.nan).astype(np.float32),
        "slope_deg": np.where(slpd_v, np.clip(slpd, 0.0, 89.99), np.nan).astype(np.float32),
        "aspect_deg": np.where(asp_v, asp % 360.0, np.nan).astype(np.float32),
        "fuel_code_40": fuel_grid,
        "canopy_cover_pct": canopy,
        "worldcover_class": None,
        "valid_mask": valid,
        "burnable_mask": burnable & valid,
        "fuel_source_tier": "validated_conus_fbfm40",
        "fuel_validated": True,
        "provenance": {
            "source": f"PyroStack static terrain/fuel layers ({match['year']}/{match['incident_id']}, zero fire labels read)",
            "native_resolution_m": 30,
            "fuel_system": "Scott & Burgan (2005) FBFM40",
            "fire_labels_accessed": False,
        },
    }


def fetch_global_terrain_and_provisional_fuel(window: dict[str, Any]) -> dict[str, Any]:
    """Reuse PREVENT's Copernicus DEM GLO-30 & ESA WorldCover 10 m acquisition on the 64x64 @ 100 m window."""
    west, south, east, north = window["bounds_wgs84"]
    xmin, ymin, xmax, ymax = window["bounds_proj"]
    h, w = int(window["height"]), int(window["width"])
    res_m = float(window["resolution_m"])
    dem_tiles, wc_tiles = _compute_tile_ids(window["bounds_wgs84"])
    geom_spec = {
        "bbox_wgs84": [west, south, east, north],
        "projected_crs": window["crs"],
        "projected_bounds": [xmin, ymin, xmax, ymax],
        "grid_height": h,
        "grid_width": w,
        "resolution_x_m": res_m,
        "resolution_y_m": res_m,
        "dem_tiles": dem_tiles,
        "worldcover_tiles": wc_tiles,
    }
    ter = fetch_terrain_and_derivatives(geom_spec)
    wc = fetch_worldcover(geom_spec)
    valid = ter["terrain_valid"] & wc["landcover_valid"]
    fuel_grid = wc["fuel_model_40_provisional"].astype(np.float32)
    _, burnable, _ = build_fuel_arrays(fuel_grid, valid_mask=valid)
    # Approximate canopy presence only as metadata note; set canopy_cover_pct=0 so Rothermel uses WAF defaults safely.
    canopy_approx = np.where(wc["worldcover_class"] == 10, 50.0, 0.0).astype(np.float32)
    return {
        "elevation_m": ter["elevation_m"],
        "slope_deg": ter["slope_deg"],
        "aspect_deg": ter["aspect_deg"],
        "fuel_code_40": fuel_grid,
        "canopy_cover_pct": canopy_approx,
        "worldcover_class": wc["worldcover_class"],
        "valid_mask": valid,
        "burnable_mask": burnable & valid,
        "fuel_source_tier": "provisional_worldcover_fbfm40",
        "fuel_validated": False,
        "provenance": {
            "terrain": ter["provenance"],
            "landcover": wc["provenance"],
            "fuel_system": "PROVISIONAL ESA WorldCover 10 m → USDA FBFM40 crosswalk (UNVALIDATED)",
            "canopy_note": "Tree cover mapped to neutral 50% placeholder; not a field-measured LiDAR canopy raster.",
        },
    }


def _parse_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _weather_state_from_scalars(
    *,
    h: int,
    w: int,
    bbox_wgs84: list[float],
    pts_lonlat: list[tuple[float, float]],
    temp_vals: list[float],
    rh_vals: list[float],
    ws_vals: list[float],
    wd_vals: list[float],
    rain24_vals: list[float],
    rotation_deg: float,
) -> tuple[WeatherState, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    bbox_t = tuple(bbox_wgs84)
    temp_g = _idw_grid(pts_lonlat, temp_vals, bbox_t, h, w)
    rh_g = np.clip(_idw_grid(pts_lonlat, rh_vals, bbox_t, h, w), 0.0, 100.0)
    ws_g = np.clip(_idw_grid(pts_lonlat, ws_vals, bbox_t, h, w), 0.0, 60.0)
    rad = np.radians(wd_vals)
    u_pts = [-sp * float(np.sin(r)) for sp, r in zip(ws_vals, rad)]
    v_pts = [-sp * float(np.cos(r)) for sp, r in zip(ws_vals, rad)]
    u_g = _idw_grid(pts_lonlat, u_pts, bbox_t, h, w)
    v_g = _idw_grid(pts_lonlat, v_pts, bbox_t, h, w)
    wd_true = ((np.degrees(np.arctan2(-u_g, -v_g)) + 360.0) % 360.0).astype(np.float32)
    wd_grid = ((wd_true + rotation_deg) % 360.0).astype(np.float32)
    rn_g = np.clip(_idw_grid(pts_lonlat, rain24_vals, bbox_t, h, w), 0.0, None)

    fm1 = simard_emc_pct(temp_g, rh_g)
    # Explicit documented lag proxies (NOT field-observed dead/live fuel moisture sensors).
    fm10 = np.clip(fm1 + 2.0, 2.0, 40.0).astype(np.float32)
    fm100 = np.clip(fm1 + 4.0, 4.0, 45.0).astype(np.float32)
    lh = np.full((h, w), 90.0, dtype=np.float32)
    lw = np.full((h, w), 110.0, dtype=np.float32)

    ws_state = WeatherState(
        wind_speed_ms=ws_g,
        wind_dir_from_deg=wd_grid,
        dead_fm_1h_pct=fm1,
        dead_fm_10h_pct=fm10,
        dead_fm_100h_pct=fm100,
        live_herb_fm_pct=lh,
        live_woody_fm_pct=lw,
        temperature_c=temp_g,
    )
    return ws_state, wd_true, temp_g, rh_g, rn_g


def fetch_causal_weather_for_window(
    window: dict[str, Any],
    origin_utc: str,
    *,
    horizon_hours: int = 24,
    include_retrospective_hourly: bool = False,
    cache_dir: Path | None = None,
    offline_only: bool = False,
) -> dict[str, Any]:
    """Fetch Open-Meteo weather causally up to `origin_utc` (plus optional retrospective hindcast).

    Caches raw source weather JSON (NEVER forecast predictions!) under `cache_dir/weather/`
    for offline demonstration reliability, and surfaces `weather_from_cache` explicitly.
    """
    dt_origin = _parse_utc(origin_utc)
    # Round origin to nearest elapsed hour (never look ahead past acquisition timestamp!).
    dt_hour = dt_origin.replace(minute=0, second=0, microsecond=0)
    origin_hour_str = dt_hour.strftime("%Y-%m-%dT%H:00")
    now_utc = datetime.now(timezone.utc)
    age_days = (now_utc - dt_hour).total_seconds() / 86400.0

    west, south, east, north = window["bounds_wgs84"]
    lat_c = 0.5 * (south + north)
    lon_c = 0.5 * (west + east)
    pts = [
        (lat_c, lon_c),
        (south + 0.2 * (north - south), west + 0.2 * (east - west)),
        (south + 0.2 * (north - south), west + 0.8 * (east - west)),
        (south + 0.8 * (north - south), west + 0.2 * (east - west)),
        (south + 0.8 * (north - south), west + 0.8 * (east - west)),
    ]
    lats_q = ",".join(f"{p[0]:.5f}" for p in pts)
    lons_q = ",".join(f"{p[1]:.5f}" for p in pts)
    pts_lonlat = [(p[1], p[0]) for p in pts]

    start_date = (dt_hour - timedelta(days=2)).date().isoformat()
    end_date_dt = dt_hour + (timedelta(hours=horizon_hours + 1) if include_retrospective_hourly else timedelta(hours=0))
    end_date = min(end_date_dt.date(), now_utc.date()).isoformat()

    if age_days > 2.5:
        source_name = "Open-Meteo Historical Archive (ERA5/reanalysis, ~9–25 km native)"
        url = (
            "https://archive-api.open-meteo.com/v1/archive"
            f"?latitude={lats_q}&longitude={lons_q}"
            f"&start_date={start_date}&end_date={end_date}"
            "&hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m"
            "&wind_speed_unit=ms&timezone=GMT"
        )
    else:
        source_name = "Open-Meteo Forecast API (~9–11 km native)"
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lats_q}&longitude={lons_q}"
            "&hourly=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_direction_10m"
            "&past_days=2&forecast_days=3&wind_speed_unit=ms&timezone=GMT"
        )

    wx_cache_path = None
    wx_from_cache = False
    if cache_dir is not None:
        key_str = (
            f"{origin_hour_str}|retro={int(include_retrospective_hourly)}|h={horizon_hours}|"
            f"{','.join(f'{x:.4f}' for x in window['bounds_wgs84'])}"
        )
        wx_hash = hashlib.sha256(key_str.encode("utf-8")).hexdigest()[:20]
        wx_cache_path = cache_dir / "weather" / f"{wx_hash}.json"

    if wx_cache_path is not None and wx_cache_path.is_file():
        payload = json.loads(wx_cache_path.read_text(encoding="utf-8"))
        wx_from_cache = True
    else:
        if offline_only:
            raise RuntimeError(
                f"Weather source input not cached for origin {origin_hour_str} (offline_only=true)."
            )
        _assert_allowed_url(url)
        with httpx.Client(timeout=25.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()
        if wx_cache_path is not None:
            wx_cache_path.parent.mkdir(parents=True, exist_ok=True)
            wx_cache_path.write_text(json.dumps(payload), encoding="utf-8")

    records = payload if isinstance(payload, list) else [payload]
    if len(records) != len(pts):
        raise RuntimeError("Unexpected Open-Meteo response batch length.")

    # Locate exact origin hour index strictly <= dt_origin.
    ref_times = (records[0].get("hourly") or {}).get("time") or []
    idx_origin = None
    for i, ts in enumerate(ref_times):
        if ts == origin_hour_str:
            idx_origin = i
            break
    if idx_origin is None:
        # Fallback to latest timestamp <= dt_origin
        candidates = [i for i, ts in enumerate(ref_times) if ts <= origin_hour_str]
        if not candidates:
            raise RuntimeError(f"Weather archive returned no timestamps <= {origin_hour_str}.")
        idx_origin = candidates[-1]

    rotation_deg = float(grid_north_offset(tuple(window["bounds_proj"]), window["crs"]))
    h, w = int(window["height"]), int(window["width"])

    def _extract_step(idx: int) -> tuple[WeatherState, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        t_v, rh_v, ws_v, wd_v, r24_v = [], [], [], [], []
        for rec in records:
            hr = rec["hourly"]
            tv = hr["temperature_2m"][idx]
            rv = hr["relative_humidity_2m"][idx]
            wsv = hr["wind_speed_10m"][idx]
            wdv = hr["wind_direction_10m"][idx]
            if any(x is None or not math.isfinite(float(x)) for x in (tv, rv, wsv, wdv)):
                raise RuntimeError(f"Missing weather values at hour {hr['time'][idx]}.")
            t_v.append(float(tv))
            rh_v.append(float(rv))
            ws_v.append(max(0.0, float(wsv)))
            wd_v.append(float(wdv) % 360.0)
            p_arr = hr["precipitation"][max(0, idx - 23) : idx + 1]
            r24_v.append(max(0.0, sum(float(x) for x in p_arr if x is not None and math.isfinite(float(x)))))
        return _weather_state_from_scalars(
            h=h,
            w=w,
            bbox_wgs84=window["bounds_wgs84"],
            pts_lonlat=pts_lonlat,
            temp_vals=t_v,
            rh_vals=rh_v,
            ws_vals=ws_v,
            wd_vals=wd_v,
            rain24_vals=r24_v,
            rotation_deg=rotation_deg,
        )

    wx_issue, wd_true, temp_g, rh_g, rain24_g = _extract_step(idx_origin)

    retro_series: list[WeatherState] | None = None
    retro_available = False
    if include_retrospective_hourly and idx_origin + horizon_hours - 1 < len(ref_times):
        try:
            retro_series = [_extract_step(idx_origin + k)[0] for k in range(horizon_hours)]
            retro_available = True
        except Exception:
            retro_series = None
            retro_available = False

    mean_u = float(np.mean(-wx_issue.wind_speed_ms * np.sin(np.deg2rad(wd_true))))
    mean_v = float(np.mean(-wx_issue.wind_speed_ms * np.cos(np.deg2rad(wd_true))))
    mean_wd = float((np.degrees(np.arctan2(-mean_u, -mean_v)) + 360.0) % 360.0)

    return {
        "weather_issue": wx_issue,
        "weather_issue_raw_wd": wd_true,
        "temperature_c": temp_g,
        "relative_humidity_pct": rh_g,
        "precipitation_24h_mm": rain24_g,
        "weather_hourly_series": retro_series,
        "retrospective_weather_available": retro_available,
        "grid_north_offset_deg": round(rotation_deg, 3),
        "origin_weather_timestamp_utc": f"{ref_times[idx_origin]}:00Z",
        "causal_cutoff_enforced": True,
        "from_cache": wx_from_cache,
        "summary": {
            "temperature_c_mean": round(float(temp_g.mean()), 2),
            "relative_humidity_pct_mean": round(float(rh_g.mean()), 1),
            "wind_speed_ms_mean": round(float(wx_issue.wind_speed_ms.mean()), 2),
            "wind_speed_kmh_mean": round(float(wx_issue.wind_speed_ms.mean() * 3.6), 1),
            "wind_dir_from_deg_mean": round(mean_wd, 1),
            "precipitation_24h_mm_mean": round(float(rain24_g.mean()), 2),
            "dead_fm_1h_pct_mean": round(float(wx_issue.dead_fm_1h_pct.mean()), 2),
            "dead_fm_10h_pct_mean": round(float(wx_issue.dead_fm_10h_pct.mean()), 2),
            "dead_fm_100h_pct_mean": round(float(wx_issue.dead_fm_100h_pct.mean()), 2),
            "live_herb_fm_pct_proxy": 90.0,
            "live_woody_fm_pct_proxy": 110.0,
        },
        "provenance": {
            "source": source_name,
            "from_cache": wx_from_cache,
            "cache_type": "raw_source_weather_only_not_predictions",
            "temporal_origin": "causal_reanalysis_at_or_before_acquisition" if age_days > 2.5 else "current_api_at_or_before_acquisition",
            "moisture_derivation": "dead_fm_1h = Simard (1968) EMC; 10h = +2%, 100h = +4% lag proxy; live_herb=90%, live_woody=110% reference defaults (NOT field observations).",
            "grid_north_offset_deg": round(rotation_deg, 3),
            "native_resolution_km": "9–25 km",
        },
    }
