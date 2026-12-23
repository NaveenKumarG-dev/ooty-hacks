"""Real-world environmental data acquisition adapters with strict host allowlist and safe timeouts."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
import numpy as np
from pyproj import CRS as PyprojCRS
import rasterio
from rasterio.crs import CRS
from rasterio.env import Env
from rasterio.warp import Resampling, reproject
from rasterio.windows import from_bounds
from rasterio.transform import from_bounds as transform_from_bounds

from .spec import ALLOWED_HOSTS, WORLDCOVER_LABELS, WORLDCOVER_TO_FBFM40_PROVISIONAL


def _safe_rasterio_crs(crs_str: str) -> CRS:
    """Build rasterio CRS without relying on conflicting PROJ database versions."""
    epsg = int(crs_str.split(":", 1)[1])
    if 32601 <= epsg <= 32660:
        zone = epsg - 32600
        return CRS.from_proj4(f"+proj=utm +zone={zone} +datum=WGS84 +units=m +no_defs")
    if 32701 <= epsg <= 32760:
        zone = epsg - 32700
        return CRS.from_proj4(f"+proj=utm +zone={zone} +south +datum=WGS84 +units=m +no_defs")
    return CRS.from_wkt(PyprojCRS.from_string(crs_str).to_wkt())

HTTP_TIMEOUT = 20.0
GDAL_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_USE_HEAD": "NO",
    "VSI_CACHE": True,
    "GDAL_HTTP_TIMEOUT": "20",
    "GDAL_HTTP_MAX_RETRY": "2",
    "GDAL_HTTP_RETRY_DELAY": "1",
}


class DataAcquisitionError(RuntimeError):
    """Structured acquisition error with HTTP-safe error code."""

    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _assert_allowed_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise DataAcquisitionError("BLOCKED_HOST", f"Disallowed external host: {parsed.hostname}", 400)


def simard_emc_pct(temp_c: np.ndarray | float, rh_pct: np.ndarray | float) -> np.ndarray:
    """Standard Simard (1968) / USDA NFDRS Equilibrium Moisture Content (%) proxy for 1-h dead fuel."""
    t_f = 1.8 * np.asarray(temp_c, dtype=np.float64) + 32.0
    rh = np.clip(np.asarray(rh_pct, dtype=np.float64), 0.0, 100.0)
    emc_low = 0.03229 + 0.281073 * rh - 0.000578 * rh * t_f
    emc_mid = 2.22749 + 0.160107 * rh - 0.01478 * t_f
    emc_hi = 21.0606 + 0.005565 * (rh ** 2) - 0.00035 * rh * t_f - 0.483199 * rh
    emc = np.where(rh <= 10.0, emc_low, np.where(rh <= 50.0, emc_mid, emc_hi))
    return np.clip(emc, 1.0, 40.0).astype(np.float32)


def _dem_tile_url(tile_id: str) -> str:
    url = f"https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{tile_id}_DEM/Copernicus_DSM_COG_10_{tile_id}_DEM.tif"
    _assert_allowed_url(url)
    return url


def _wc_tile_url(tile_id: str) -> str:
    url = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile_id}_Map.tif"
    _assert_allowed_url(url)
    return url


def _reproject_tiles_to_utm(
    urls: list[str],
    bbox_wgs84: tuple[float, float, float, float],
    dst_crs_str: str,
    dst_bounds: tuple[float, float, float, float],
    dst_h: int,
    dst_w: int,
    resampling: Resampling,
    dst_dtype: np.dtype,
    nodata_val: float | int,
    label: str,
) -> tuple[np.ndarray, list[str]]:
    """Read intersecting COG tiles into a projected north-up destination array (row 0 = NORTH)."""
    dst_crs = _safe_rasterio_crs(dst_crs_str)
    xmin, ymin, xmax, ymax = dst_bounds
    dst_transform = transform_from_bounds(xmin, ymin, xmax, ymax, dst_w, dst_h)
    dst = np.full((dst_h, dst_w), nodata_val, dtype=dst_dtype)
    used_tiles: list[str] = []
    missing_tiles: list[str] = []

    with Env(**GDAL_ENV):
        for url in urls:
            try:
                with rasterio.open(f"/vsicurl/{url}") as src:
                    # Allocate a tile buffer and reproject only valid pixels onto dst.
                    buf = np.full((dst_h, dst_w), nodata_val, dtype=dst_dtype)
                    reproject(
                        source=rasterio.band(src, 1),
                        destination=buf,
                        src_transform=src.transform,
                        src_crs=src.crs,
                        src_nodata=src.nodata,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=nodata_val,
                        resampling=resampling,
                    )
                    if np.issubdtype(dst_dtype, np.floating):
                        valid = np.isfinite(buf) & (buf != nodata_val)
                        dst = np.where(valid, buf, dst)
                    else:
                        valid = buf != nodata_val
                        dst = np.where(valid, buf, dst)
                    used_tiles.append(url)
            except rasterio.errors.RasterioIOError as exc:
                if "404" in str(exc) or "HTTP response code: 404" in str(exc):
                    missing_tiles.append(url)
                else:
                    raise DataAcquisitionError(
                        f"{label.upper()}_FETCH_FAILED",
                        f"Failed to read {label} tile ({url}): {exc}",
                        502,
                    ) from exc

    if not used_tiles:
        raise DataAcquisitionError(
            f"MISSING_{label.upper()}_COVERAGE",
            f"No {label} coverage found for BBOX {list(bbox_wgs84)} (possible ocean/unsupported area).",
            422,
        )
    return dst, used_tiles


def fetch_terrain_and_derivatives(geom: dict[str, Any]) -> dict[str, Any]:
    """Acquire Copernicus DEM GLO-30 elevation and derive metric slope/aspect in UTM CRS."""
    urls = [_dem_tile_url(t) for t in geom["dem_tiles"]]
    elev, used = _reproject_tiles_to_utm(
        urls=urls,
        bbox_wgs84=tuple(geom["bbox_wgs84"]),
        dst_crs_str=geom["projected_crs"],
        dst_bounds=tuple(geom["projected_bounds"]),
        dst_h=geom["grid_height"],
        dst_w=geom["grid_width"],
        resampling=Resampling.bilinear,
        dst_dtype=np.dtype("float32"),
        nodata_val=-9999.0,
        label="terrain",
    )
    elev_valid = np.isfinite(elev) & (elev > -500.0) & (elev < 9000.0) & (elev != -9999.0)
    if elev_valid.sum() < 2:
        raise DataAcquisitionError(
            "MISSING_TERRAIN_COVERAGE",
            "Insufficient valid elevation cells returned for the selected bounding box.",
            422,
        )
    # Fill isolated nodata for gradient computation only; keep elev_valid mask strict.
    elev_clean = np.where(elev_valid, elev, float(np.nanmedian(elev[elev_valid])))
    dx_m = float(geom["resolution_x_m"])
    dy_m = float(geom["resolution_y_m"])
    # Row 0 = NORTH, so increasing row goes SOUTH (-dy_m).
    dz_drow, dz_dcol = np.gradient(elev_clean.astype(np.float64), dy_m, dx_m)
    dz_dx = dz_dcol          # East component
    dz_dy = -dz_drow         # North component
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
    slope_deg = np.clip(np.degrees(slope_rad), 0.0, 89.99).astype(np.float32)
    aspect_deg = ((np.degrees(np.arctan2(-dz_dx, -dz_dy)) + 360.0) % 360.0).astype(np.float32)

    slope_deg = np.where(elev_valid, slope_deg, np.nan).astype(np.float32)
    aspect_deg = np.where(elev_valid & (slope_deg > 0.1), aspect_deg, np.nan).astype(np.float32)
    elev_out = np.where(elev_valid, elev, np.nan).astype(np.float32)

    return {
        "elevation_m": elev_out,
        "slope_deg": slope_deg,
        "aspect_deg": aspect_deg,
        "terrain_valid": elev_valid,
        "provenance": {
            "source": "Copernicus DEM GLO-30 (AWS Open Data)",
            "native_resolution_m": 30,
            "resampling": "bilinear",
            "derivative_method": "projected UTM central-difference gradient",
            "tiles": used,
            "retrieved_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "license": "Copernicus DEM — free public access with attribution",
        },
    }


def fetch_worldcover(geom: dict[str, Any]) -> dict[str, Any]:
    """Acquire ESA WorldCover 10 m v200 (2021) using categorical nearest-neighbour resampling."""
    urls = [_wc_tile_url(t) for t in geom["worldcover_tiles"]]
    wc, used = _reproject_tiles_to_utm(
        urls=urls,
        bbox_wgs84=tuple(geom["bbox_wgs84"]),
        dst_crs_str=geom["projected_crs"],
        dst_bounds=tuple(geom["projected_bounds"]),
        dst_h=geom["grid_height"],
        dst_w=geom["grid_width"],
        resampling=Resampling.nearest,
        dst_dtype=np.dtype("uint8"),
        nodata_val=0,
        label="landcover",
    )
    fuel_code = np.full(wc.shape, 99, dtype=np.int32)
    for wc_cls, (fbfm, _) in WORLDCOVER_TO_FBFM40_PROVISIONAL.items():
        fuel_code = np.where(wc == wc_cls, fbfm, fuel_code)

    vals, cnts = np.unique(wc, return_counts=True)
    class_counts = {
        f"{int(v)}:{WORLDCOVER_LABELS.get(int(v), 'Unknown')}": int(c)
        for v, c in zip(vals.tolist(), cnts.tolist())
    }
    return {
        "worldcover_class": wc,
        "fuel_model_40_provisional": fuel_code,
        "landcover_valid": wc > 0,
        "provenance": {
            "source": "ESA WorldCover 10 m v200 (2021, AWS Open Data)",
            "native_resolution_m": 10,
            "resampling": "nearest",
            "fuel_mapping": "provisional_worldcover_to_fbfm40_crosswalk (UNVALIDATED for India)",
            "class_counts": class_counts,
            "tiles": used,
            "retrieved_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "license": "CC BY 4.0",
        },
    }


def _idw_grid(
    pts_lonlat: list[tuple[float, float]],
    values: list[float],
    bbox_wgs84: tuple[float, float, float, float],
    grid_h: int,
    grid_w: int,
) -> np.ndarray:
    """Inverse-distance squared interpolation onto WGS84-aligned (grid_h, grid_w) cell centers (row 0 = NORTH)."""
    west, south, east, north = bbox_wgs84
    lons = west + (np.arange(grid_w) + 0.5) * (east - west) / grid_w
    lats = north - (np.arange(grid_h) + 0.5) * (north - south) / grid_h
    glon, glat = np.meshgrid(lons, lats)
    num = np.zeros((grid_h, grid_w), dtype=np.float64)
    den = np.zeros((grid_h, grid_w), dtype=np.float64)
    for (plon, plat), val in zip(pts_lonlat, values):
        d2 = (glon - plon) ** 2 + (glat - plat) ** 2 + 1e-10
        w = 1.0 / d2
        num += w * val
        den += w
    return (num / den).astype(np.float32)


def fetch_open_meteo_weather(geom: dict[str, Any]) -> dict[str, Any]:
    """Fetch real current weather + trailing 24h precipitation across 5 BBOX points via Open-Meteo."""
    west, south, east, north = geom["bbox_wgs84"]
    lat_c, lon_c = geom["center_wgs84"]
    pts = [
        (lat_c, lon_c),
        (south + 0.2 * (north - south), west + 0.2 * (east - west)),
        (south + 0.2 * (north - south), west + 0.8 * (east - west)),
        (south + 0.8 * (north - south), west + 0.2 * (east - west)),
        (south + 0.8 * (north - south), west + 0.8 * (east - west)),
    ]
    lats_q = ",".join(f"{p[0]:.5f}" for p in pts)
    lons_q = ",".join(f"{p[1]:.5f}" for p in pts)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats_q}&longitude={lons_q}"
        "&current=temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,surface_pressure,wind_speed_10m,wind_direction_10m"
        "&hourly=precipitation&past_days=1&forecast_days=1&wind_speed_unit=ms&timezone=GMT"
    )
    _assert_allowed_url(url)
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            r = client.get(url)
            r.raise_for_status()
            payload = r.json()
    except Exception as exc:
        raise DataAcquisitionError("WEATHER_FETCH_FAILED", f"Open-Meteo request failed: {exc}", 502) from exc

    records = payload if isinstance(payload, list) else [payload]
    if len(records) != len(pts):
        raise DataAcquisitionError("WEATHER_INVALID_RESPONSE", "Unexpected Open-Meteo batch response length.", 502)

    temps, rhs, dps, press, wspds, wdirs, rains24 = [], [], [], [], [], [], []
    obs_time = None
    pts_lonlat = [(p[1], p[0]) for p in pts]
    for rec in records:
        cur = rec.get("current") or {}
        if obs_time is None:
            obs_time = cur.get("time")
        temps.append(float(cur["temperature_2m"]))
        rhs.append(float(cur["relative_humidity_2m"]))
        dps.append(float(cur["dew_point_2m"]))
        press.append(float(cur["surface_pressure"]))
        wspds.append(max(0.0, float(cur["wind_speed_10m"])))
        wdirs.append(float(cur["wind_direction_10m"]) % 360.0)
        hourly = rec.get("hourly") or {}
        times = hourly.get("time") or []
        p_vals = hourly.get("precipitation") or []
        cur_hour = (cur.get("time") or "")[:13]
        idx_end = len(p_vals)
        for i, ts in enumerate(times):
            if ts[:13] == cur_hour:
                idx_end = i + 1
                break
        idx_start = max(0, idx_end - 24)
        window = [float(x) for x in p_vals[idx_start:idx_end] if x is not None and math.isfinite(float(x))]
        rains24.append(max(0.0, float(sum(window))))

    h, w = geom["grid_height"], geom["grid_width"]
    bbox_t = tuple(geom["bbox_wgs84"])
    temp_g = _idw_grid(pts_lonlat, temps, bbox_t, h, w)
    rh_g = np.clip(_idw_grid(pts_lonlat, rhs, bbox_t, h, w), 0.0, 100.0)
    dp_g = _idw_grid(pts_lonlat, dps, bbox_t, h, w)
    pr_g = _idw_grid(pts_lonlat, press, bbox_t, h, w)
    ws_g = np.clip(_idw_grid(pts_lonlat, wspds, bbox_t, h, w), 0.0, None)
    # Circular interpolation for wind direction via per-point u/v vector components.
    rad = np.radians(wdirs)
    u_pts = [-sp * float(np.sin(r)) for sp, r in zip(wspds, rad)]
    v_pts = [-sp * float(np.cos(r)) for sp, r in zip(wspds, rad)]
    u_g = _idw_grid(pts_lonlat, u_pts, bbox_t, h, w)
    v_g = _idw_grid(pts_lonlat, v_pts, bbox_t, h, w)
    wd_g = ((np.degrees(np.arctan2(-u_g, -v_g)) + 360.0) % 360.0).astype(np.float32)
    rn_g = np.clip(_idw_grid(pts_lonlat, rains24, bbox_t, h, w), 0.0, None)
    fm1_g = simard_emc_pct(temp_g, rh_g)

    obs_iso = f"{obs_time}:00Z" if obs_time and len(obs_time) == 16 else datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "temperature_c": temp_g,
        "relative_humidity_pct": rh_g,
        "dewpoint_c": dp_g,
        "surface_pressure_hpa": pr_g,
        "wind_speed_ms": ws_g,
        "wind_dir_from_deg": wd_g,
        "precipitation_24h_mm": rn_g,
        "dead_fm_1h_pct": fm1_g,
        "provenance": {
            "source": "Open-Meteo Forecast/Nowcast API (model grid ~9-11 km)",
            "native_resolution_km": 10,
            "interpolation": "IDW squared across 5 BBOX sample points",
            "temporal_origin": "current_model_estimate_and_trailing_24h_sum",
            "observation_timestamp_utc": obs_iso,
            "moisture_derivation": "Simard (1968) / USDA NFDRS EMC proxy from T and RH (NOT observed fm1)",
            "sample_points_count": len(pts),
            "retrieved_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "license": "Open-Meteo non-commercial / CC BY 4.0",
            "summary": {
                "temperature_c_mean": round(float(temp_g.mean()), 2),
                "relative_humidity_pct_mean": round(float(rh_g.mean()), 1),
                "wind_speed_ms_mean": round(float(ws_g.mean()), 2),
                "wind_dir_from_deg_mean": round(float(np.degrees(np.arctan2(-u_g.mean(), -v_g.mean())) % 360.0), 1),
                "precipitation_24h_mm_mean": round(float(rn_g.mean()), 2),
                "dead_fm_1h_pct_mean": round(float(fm1_g.mean()), 2),
            },
        },
    }


def fetch_sentinel2_ndvi_optional(geom: dict[str, Any]) -> dict[str, Any]:
    """Optional Sentinel-2 L2A STAC lookup + B04/B08 NDVI context layer (graceful degradation)."""
    stac_url = "https://earth-search.aws.element84.com/v1/search"
    _assert_allowed_url(stac_url)
    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.post(
                stac_url,
                json={
                    "collections": ["sentinel-2-l2a"],
                    "bbox": geom["bbox_wgs84"],
                    "limit": 1,
                    "query": {"eo:cloud_cover": {"lt": 25}},
                    "sortby": [{"field": "properties.datetime", "direction": "desc"}],
                },
            )
            r.raise_for_status()
            feats = r.json().get("features") or []
        if not feats:
            return {"ndvi": None, "provenance": {"available": False, "reason": "No low-cloud (<25%) Sentinel-2 L2A scene found."}}

        feat = feats[0]
        assets = feat.get("assets") or {}
        b04_url = (assets.get("red") or {}).get("href")
        b08_url = (assets.get("nir") or {}).get("href")
        props = feat.get("properties") or {}
        meta = {
            "available": True,
            "source": "Sentinel-2 L2A (Element84 Earth Search STAC, context only)",
            "scene_id": feat.get("id"),
            "datetime_utc": props.get("datetime"),
            "cloud_cover_pct": props.get("eo:cloud_cover"),
            "native_resolution_m": 10,
            "role": "descriptive_vegetation_context_only (NOT substituted for dead_fm_1h_pct)",
            "ndvi_computed": False,
        }
        if not b04_url or not b08_url:
            return {"ndvi": None, "provenance": meta}
        _assert_allowed_url(b04_url)
        _assert_allowed_url(b08_url)

        dst_crs = _safe_rasterio_crs(geom["projected_crs"])
        xmin, ymin, xmax, ymax = geom["projected_bounds"]
        dst_transform = transform_from_bounds(xmin, ymin, xmax, ymax, geom["grid_width"], geom["grid_height"])
        h, w = geom["grid_height"], geom["grid_width"]
        red = np.full((h, w), np.nan, dtype=np.float32)
        nir = np.full((h, w), np.nan, dtype=np.float32)
        with Env(**GDAL_ENV):
            for arr, url in ((red, b04_url), (nir, b08_url)):
                with rasterio.open(f"/vsicurl/{url}") as src:
                    reproject(
                        source=rasterio.band(src, 1),
                        destination=arr,
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=np.nan,
                        resampling=Resampling.bilinear,
                    )
        valid = np.isfinite(red) & np.isfinite(nir) & ((nir + red) > 1e-6)
        ndvi = np.where(valid, np.clip((nir - red) / (nir + red + 1e-8), -1.0, 1.0), np.nan).astype(np.float32)
        meta["ndvi_computed"] = bool(valid.any())
        if valid.any():
            meta["ndvi_mean"] = round(float(np.nanmean(ndvi)), 3)
        return {"ndvi": ndvi if valid.any() else None, "provenance": meta}
    except Exception as exc:
        return {
            "ndvi": None,
            "provenance": {
                "available": False,
                "reason": f"Optional Sentinel-2 L2A fetch skipped: {str(exc)[:180]}",
            },
        }
