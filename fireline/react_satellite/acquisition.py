"""Sentinel-2 L2A STAC catalogue search, causal date selection, and 20 m COG acquisition.

Reuses the strict HTTPS host allowlist from `fireline.prevent_geospatial.spec` and
local metric WGS84 UTM projection logic (`select_utm_epsg`).

Scientific notes:
- Element84 Earth Search `sentinel-2-l2a` exposes anonymous public HTTPS Cloud-Optimized
  GeoTIFFs including the 6 required detector bands (`B02, B03, B04, B8A, B11, B12`) plus
  Sen2Cor `SCL` (Scene Classification Layer).
- `sentinel-2-l1c` on Element84 points to requester-pays `s3://` JP2 objects and cannot
  be fetched anonymously via HTTPS COG streaming. Offline L1C GeoTIFF stacks remain supported.
- Processing Baseline >= 04.00 (`2022-01-25` onward) adds `+1000` DN offset; this module
  subtracts `1000` on valid pixels when `apply_pb04_offset=True` and records the exact flag.
- Temporal causality: searches strictly `<= requested_date 23:59:59Z`. Never silently returns
  imagery acquired after the requested forecast date.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.crs import CRS as RioCRS
from rasterio.env import Env
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from shapely.geometry import box as shapely_box, shape as shapely_shape

from fireline.prevent_geospatial.spec import ALLOWED_HOSTS, select_utm_epsg

from .schemas import MAX_AREA_KM2, MAX_ASPECT_RATIO, MIN_SIDE_KM

STAC_SEARCH_URL = "https://earth-search.aws.element84.com/v1/search"
# Exact Pyro Gaurd SegFormer v1.1 band order: B02, B03, B04, B8A, B11, B12
S2_ASSET_KEYS: tuple[str, ...] = ("blue", "green", "red", "nir08", "swir16", "swir22")
S2_BAND_NAMES: tuple[str, ...] = ("B02", "B03", "B04", "B8A", "B11", "B12")
S2_NATIVE_RES_M: dict[str, int] = {
    "B02": 10,
    "B03": 10,
    "B04": 10,
    "B8A": 20,
    "B11": 20,
    "B12": 20,
    "SCL": 20,
}

GDAL_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_USE_HEAD": "NO",
    "VSI_CACHE": True,
    "GDAL_HTTP_TIMEOUT": "35",
    "GDAL_HTTP_MAX_RETRY": "3",
    "GDAL_HTTP_RETRY_DELAY": "1",
    "GDAL_HTTP_MULTIRANGE": "NO",
}


class SatelliteAcquisitionError(RuntimeError):
    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def _assert_allowed_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise SatelliteAcquisitionError(
            "BLOCKED_HOST", f"Disallowed external host: {parsed.hostname}", 400
        )


def _utm_rio_crs(epsg: int) -> RioCRS:
    if 32601 <= epsg <= 32660:
        return RioCRS.from_proj4(f"+proj=utm +zone={epsg - 32600} +datum=WGS84 +units=m +no_defs")
    if 32701 <= epsg <= 32760:
        return RioCRS.from_proj4(f"+proj=utm +zone={epsg - 32700} +south +datum=WGS84 +units=m +no_defs")
    return RioCRS.from_epsg(epsg)


def compute_satellite_bbox_geometry(bbox: list[float] | tuple[float, float, float, float], res_m: float = 20.0) -> dict[str, Any]:
    west, south, east, north = (float(x) for x in bbox)
    lat_c = 0.5 * (south + north)
    lon_c = 0.5 * (west + east)
    epsg = select_utm_epsg(lat_c, lon_c)
    crs = f"EPSG:{epsg}"
    to_utm = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    lons = [west, lon_c, east, east, east, lon_c, west, west]
    lats = [south, south, south, lat_c, north, north, north, lat_c]
    xs, ys = to_utm.transform(lons, lats)
    xmin = math.floor(min(xs) / res_m) * res_m
    xmax = math.ceil(max(xs) / res_m) * res_m
    ymin = math.floor(min(ys) / res_m) * res_m
    ymax = math.ceil(max(ys) / res_m) * res_m
    width_m = xmax - xmin
    height_m = ymax - ymin
    area_km2 = (width_m * height_m) / 1e6

    if width_m < MIN_SIDE_KM * 1000.0 or height_m < MIN_SIDE_KM * 1000.0:
        raise SatelliteAcquisitionError(
            "BBOX_TOO_SMALL",
            f"Selected BBOX is too small ({width_m/1000:.2f} × {height_m/1000:.2f} km); minimum side is {MIN_SIDE_KM:.1f} km.",
            422,
        )
    if area_km2 > MAX_AREA_KM2:
        raise SatelliteAcquisitionError(
            "BBOX_TOO_LARGE",
            f"Selected BBOX ({area_km2:.1f} km²) exceeds max satellite detection area ({MAX_AREA_KM2:.0f} km²).",
            422,
        )
    aspect = max(width_m, height_m) / max(1.0, min(width_m, height_m))
    if aspect > MAX_ASPECT_RATIO:
        raise SatelliteAcquisitionError(
            "BBOX_ASPECT_RATIO",
            f"BBOX aspect ratio ({aspect:.1f}:1) exceeds max supported ratio ({MAX_ASPECT_RATIO:.0f}:1).",
            422,
        )

    width_px = max(1, int(round(width_m / res_m)))
    height_px = max(1, int(round(height_m / res_m)))
    return {
        "bbox_wgs84": [round(west, 6), round(south, 6), round(east, 6), round(north, 6)],
        "center_wgs84": [round(lat_c, 6), round(lon_c, 6)],
        "projected_crs": crs,
        "projected_epsg": epsg,
        "projected_bounds": [xmin, ymin, xmax, ymax],
        "width_m": round(width_m, 1),
        "height_m": round(height_m, 1),
        "width_km": round(width_m / 1000.0, 2),
        "height_km": round(height_m / 1000.0, 2),
        "area_km2": round(area_km2, 2),
        "aspect_ratio": round(aspect, 2),
        "resolution_m": res_m,
        "grid_width": width_px,
        "grid_height": height_px,
        "exceeds_react_window": bool(width_m > 6400.0 or height_m > 6400.0),
        "is_india_region": bool(6.0 <= lat_c <= 37.5 and 68.0 <= lon_c <= 97.5),
        "is_conus_region": bool(24.0 <= lat_c <= 50.0 and -126.0 <= lon_c <= -66.0),
    }


def _pb04_or_newer(props: dict[str, Any]) -> bool:
    pb = str(props.get("s2:processing_baseline", "")).strip()
    try:
        return float(pb) >= 4.0
    except ValueError:
        dt = str(props.get("datetime", ""))
        return dt >= "2022-01-25"


def _provider_boa_offset_already_applied(props: dict[str, Any]) -> bool:
    """Return True when STAC provider already subtracted PB04 +1000 DN BOA offset from COGs.

    Element84 Earth Search v1 (`sentinel-2-l2a`) sets `earthsearch:boa_offset_applied=True`
    on PB >= 04.00 items whose COG pixels are already zero-baseline reflectance × 10000.
    Subtracting 1000 a second time crushes dark conifer forest B02/B03/B04 pixels to 1.
    """
    return props.get("earthsearch:boa_offset_applied") is True


def _parse_iso_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def summarize_stac_feature(
    feature: dict[str, Any],
    bbox: list[float],
    requested_date: str,
) -> dict[str, Any]:
    props = feature.get("properties") or {}
    assets = feature.get("assets") or {}
    acq_iso = str(props.get("datetime") or "")
    req_d = date.fromisoformat(requested_date)
    acq_dt = _parse_iso_utc(acq_iso)
    acq_d = acq_dt.date()
    age_days = (req_d - acq_d).days
    is_exact = age_days == 0

    bbox_poly = shapely_box(*bbox)
    cov = 0.0
    geom = feature.get("geometry")
    if geom:
        try:
            sp = shapely_shape(geom)
            if not sp.is_empty and bbox_poly.area > 0:
                cov = float(sp.intersection(bbox_poly).area / bbox_poly.area)
        except Exception:
            cov = 0.0

    avail_bands = [b for k, b in zip(S2_ASSET_KEYS, S2_BAND_NAMES) if k in assets and assets[k].get("href")]
    missing_bands = [b for b in S2_BAND_NAMES if b not in avail_bands]
    has_scl = "scl" in assets and bool(assets["scl"].get("href"))
    cloud = props.get("eo:cloud_cover")
    cloud_f = round(float(cloud), 2) if cloud is not None and math.isfinite(float(cloud)) else None
    pb = str(props.get("s2:processing_baseline") or "unknown")
    eligible = len(missing_bands) == 0 and cov >= 0.05 and age_days >= 0

    issues: list[str] = []
    if missing_bands:
        issues.append(f"Missing required bands: {', '.join(missing_bands)}")
    if cov < 0.05:
        issues.append("Minimal spatial overlap with BBOX (<5%).")
    elif cov < 0.95:
        issues.append(f"Partial BBOX coverage ({cov*100:.1f}%).")
    if age_days < 0:
        issues.append("Scene is AFTER requested date (blocked by temporal causality).")
    elif age_days > 2:
        issues.append(f"Scene precedes requested date by {age_days} days.")
    if cloud_f is not None and cloud_f > 50.0:
        issues.append(f"High scene cloud cover ({cloud_f:.1f}%).")

    return {
        "scene_id": str(feature["id"]),
        "collection": "sentinel-2-l2a",
        "product": "Sentinel-2 L2A (BOA COG)",
        "acquisition_timestamp_utc": acq_dt.isoformat().replace("+00:00", "Z"),
        "acquisition_date": acq_d.isoformat(),
        "requested_date": requested_date,
        "is_exact_date": is_exact,
        "observation_age_days": age_days,
        "cloud_cover_pct": cloud_f,
        "bbox_coverage_fraction": round(min(1.0, cov), 4),
        "available_bands": avail_bands + (["SCL"] if has_scl else []),
        "missing_required_bands": missing_bands,
        "has_scl": has_scl,
        "native_resolution_m": S2_NATIVE_RES_M,
        "processing_baseline": pb,
        "provider_boa_offset_applied": _provider_boa_offset_already_applied(props),
        "pb04_offset_required": _pb04_or_newer(props) and not _provider_boa_offset_already_applied(props),
        "proj_epsg": props.get("proj:epsg"),
        "mgrs_grid_code": props.get("grid:code"),
        "platform": props.get("platform"),
        "eligible": eligible,
        "is_cached": False,
        "source_provider": "Element84 Earth Search STAC (AWS Open Data)",
        "issues": issues,
        "_asset_hrefs": {
            **{k: assets[k]["href"] for k in S2_ASSET_KEYS if k in assets and assets[k].get("href")},
            **({"scl": assets["scl"]["href"]} if has_scl else {}),
        },
        "_props": {
            "datetime": acq_dt.isoformat().replace("+00:00", "Z"),
            "eo:cloud_cover": cloud_f,
            "s2:processing_baseline": pb,
        },
    }


def _strip_internal_scene(meta: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in meta.items() if not k.startswith("_")}


def search_sentinel2_scenes(
    *,
    bbox: list[float],
    requested_date: str,
    lookback_days: int = 30,
    max_cloud_cover_pct: float = 80.0,
    limit: int = 20,
    collection: str = "sentinel-2-l2a",
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Search Element84 Earth Search STAC causally (`<= requested_date 23:59:59Z`)."""
    geom = compute_satellite_bbox_geometry(bbox)
    req_d = date.fromisoformat(requested_date)
    start_d = req_d - timedelta(days=int(lookback_days))
    dt_range = f"{start_d.isoformat()}T00:00:00Z/{req_d.isoformat()}T23:59:59Z"

    _assert_allowed_url(STAC_SEARCH_URL)
    payload: dict[str, Any] = {
        "collections": [collection],
        "bbox": geom["bbox_wgs84"],
        "datetime": dt_range,
        "limit": min(100, max(limit, 25)),
        "sortby": [{"field": "properties.datetime", "direction": "desc"}],
    }
    if max_cloud_cover_pct < 100.0:
        payload["query"] = {"eo:cloud_cover": {"lte": float(max_cloud_cover_pct)}}

    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(STAC_SEARCH_URL, json=payload)
            resp.raise_for_status()
            raw_features = resp.json().get("features", [])
    except Exception as exc:
        raise SatelliteAcquisitionError("STAC_SEARCH_FAILED", f"Sentinel-2 STAC search failed: {exc}", 502) from exc

    # Strictly enforce causal cutoff even if upstream STAC returns edge timestamps.
    cutoff_dt = datetime(req_d.year, req_d.month, req_d.day, 23, 59, 59, tzinfo=timezone.utc)
    scenes: list[dict[str, Any]] = []
    for feat in raw_features:
        ts = (feat.get("properties") or {}).get("datetime")
        if not ts:
            continue
        if _parse_iso_utc(ts) > cutoff_dt:
            continue
        sm = summarize_stac_feature(feat, geom["bbox_wgs84"], requested_date)
        if cache_dir is not None:
            sm["is_cached"] = _cache_paths(cache_dir, geom["bbox_wgs84"], sm["scene_id"], bool(sm["pb04_offset_required"]))[0].is_file()
        scenes.append(sm)

    # Rank strictly by documented data quality & temporal proximity (NEVER detection outcomes):
    # eligible first -> exact date -> coverage bucket -> recent date -> lower cloud cover
    scenes.sort(
        key=lambda s: (
            0 if s["eligible"] else 1,
            0 if s["is_exact_date"] else 1,
            0 if s["bbox_coverage_fraction"] >= 0.90 else (1 if s["bbox_coverage_fraction"] >= 0.50 else 2),
            s["observation_age_days"],
            s["cloud_cover_pct"] if s["cloud_cover_pct"] is not None else 100.0,
        )
    )
    scenes = scenes[:limit]

    exact_matches = [s for s in scenes if s["is_exact_date"] and s["eligible"]]
    recommended = next((s for s in scenes if s["eligible"]), None)

    if exact_matches:
        availability_status = "exact_date_available"
        availability_msg = (
            f"{len(exact_matches)} eligible Sentinel-2 L2A scene(s) acquired on {requested_date}."
        )
    elif recommended is not None:
        availability_status = "earlier_date_available"
        availability_msg = (
            f"No eligible Sentinel-2 L2A scene exists on exact date {requested_date}. "
            f"Nearest earlier eligible scene: {recommended['scene_id']} "
            f"({recommended['acquisition_date']}, {recommended['observation_age_days']} day(s) earlier, "
            f"{recommended['cloud_cover_pct']}% scene cloud, {recommended['bbox_coverage_fraction']*100:.0f}% coverage)."
        )
    else:
        availability_status = "no_eligible_imagery"
        availability_msg = (
            f"No eligible Sentinel-2 L2A scene found within {lookback_days} days up to {requested_date} "
            f"(max cloud {max_cloud_cover_pct:.0f}%). No future imagery was queried."
        )

    return {
        "geometry": geom,
        "requested_date": requested_date,
        "search_window_utc": dt_range,
        "temporal_causality_enforced": True,
        "future_imagery_queried": False,
        "collection": collection,
        "product_note": (
            "Element84 Sentinel-2 L2A provides anonymous public HTTPS COGs (including SCL cloud mask). "
            "L1C on Element84 uses requester-pays JP2; offline L1C GeoTIFF stacks remain supported."
        ),
        "selection_policy": "Ranked strictly by eligibility, exact-date match, BBOX coverage, recency (<= requested date), and scene cloud cover — never detection outcomes.",
        "availability_status": availability_status,
        "availability_message": availability_msg,
        "recommended_scene_id": recommended["scene_id"] if recommended else None,
        "scenes": scenes,
    }


def _cache_key(bbox: list[float], scene_id: str, apply_pb04: bool) -> str:
    payload = f"{scene_id}|{','.join(f'{x:.5f}' for x in bbox)}|pb04={int(apply_pb04)}|rad=zbo1|res=20"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def _cache_paths(cache_dir: Path, bbox: list[float], scene_id: str, apply_pb04: bool) -> tuple[Path, Path, Path]:
    key = _cache_key(bbox, scene_id, apply_pb04)
    base = cache_dir / "scenes"
    return base / f"{key}.tif", base / f"{key}_scl.tif", base / f"{key}.json"


def acquire_scene_subset(
    *,
    bbox: list[float],
    scene_meta: dict[str, Any],
    cache_dir: Path,
    res_m: float = 20.0,
    apply_pb04_offset: bool = True,
    offline_only: bool = False,
) -> dict[str, Any]:
    """Stream-clip and reproject 6-band (B02,B03,B04,B8A,B11,B12) + SCL 20 m subset with disk caching."""
    geom = compute_satellite_bbox_geometry(bbox, res_m=res_m)
    scene_id = str(scene_meta["scene_id"])
    effective_pb04 = bool(scene_meta.get("pb04_offset_required")) and apply_pb04_offset
    tif_path, scl_path, meta_path = _cache_paths(cache_dir, geom["bbox_wgs84"], scene_id, effective_pb04)

    if tif_path.is_file() and meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["from_cache"] = True
        meta["tif_path"] = str(tif_path)
        meta["scl_path"] = str(scl_path) if scl_path.is_file() else None
        return meta

    if offline_only:
        raise SatelliteAcquisitionError(
            "CACHE_MISS_OFFLINE",
            f"Scene {scene_id} is not present in local cache and offline_only=true.",
            404,
        )

    missing = scene_meta.get("missing_required_bands") or []
    if missing:
        raise SatelliteAcquisitionError(
            "MISSING_SPECTRAL_BANDS",
            f"Scene {scene_id} is missing required spectral band(s): {', '.join(missing)}.",
            422,
        )
    hrefs = scene_meta.get("_asset_hrefs") or {}
    missing_hrefs = [k for k in S2_ASSET_KEYS if k not in hrefs]
    if missing_hrefs:
        raise SatelliteAcquisitionError(
            "MISSING_SPECTRAL_BANDS",
            f"Scene {scene_id} lacks HTTPS COG URL(s) for: {', '.join(missing_hrefs)}.",
            422,
        )
    for k in (*S2_ASSET_KEYS, "scl"):
        if k in hrefs:
            _assert_allowed_url(hrefs[k])

    tif_path.parent.mkdir(parents=True, exist_ok=True)
    dst_crs = _utm_rio_crs(geom["projected_epsg"])
    xmin, ymin, xmax, ymax = geom["projected_bounds"]
    dst_h, dst_w = geom["grid_height"], geom["grid_width"]
    dst_transform = from_origin(xmin, ymax, res_m, res_m)

    is_pb04 = effective_pb04
    stack = np.zeros((len(S2_ASSET_KEYS), dst_h, dst_w), dtype=np.uint16)

    with Env(**GDAL_ENV):
        for i, key in enumerate(S2_ASSET_KEYS):
            url = hrefs[key]
            last_exc: Exception | None = None
            for attempt in range(3):
                try:
                    with rasterio.open(f"/vsicurl/{url}") as src:
                        buf = np.zeros((dst_h, dst_w), dtype=np.float32)
                        reproject(
                            source=rasterio.band(src, 1),
                            destination=buf,
                            src_transform=src.transform,
                            src_crs=src.crs,
                            dst_transform=dst_transform,
                            dst_crs=dst_crs,
                            resampling=Resampling.bilinear,
                            src_nodata=src.nodata if src.nodata is not None else 0,
                            dst_nodata=0.0,
                        )
                    if is_pb04:
                        valid = buf > 0.0
                        buf[valid] = np.maximum(buf[valid] - 1000.0, 1.0)
                    stack[i] = np.clip(np.rint(buf), 0, 65535).astype(np.uint16)
                    last_exc = None
                    break
                except Exception as exc:
                    last_exc = exc
                    time.sleep(1.0 * (attempt + 1))
            if last_exc is not None:
                raise SatelliteAcquisitionError(
                    "BAND_DOWNLOAD_FAILED",
                    f"Failed acquiring Sentinel-2 band {S2_BAND_NAMES[i]} for {scene_id}: {last_exc}",
                    502,
                ) from last_exc

        scl_saved = None
        if "scl" in hrefs:
            try:
                with rasterio.open(f"/vsicurl/{hrefs['scl']}") as s_src:
                    scl_buf = np.zeros((dst_h, dst_w), dtype=np.uint8)
                    reproject(
                        source=rasterio.band(s_src, 1),
                        destination=scl_buf,
                        src_transform=s_src.transform,
                        src_crs=s_src.crs,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        resampling=Resampling.nearest,
                        src_nodata=0,
                        dst_nodata=0,
                    )
                with rasterio.open(
                    scl_path,
                    "w",
                    driver="GTiff",
                    height=dst_h,
                    width=dst_w,
                    count=1,
                    dtype="uint8",
                    crs=dst_crs,
                    transform=dst_transform,
                    nodata=0,
                    compress="deflate",
                ) as s_dst:
                    s_dst.write(scl_buf, 1)
                    s_dst.descriptions = ("SCL",)
                scl_saved = str(scl_path)
            except Exception:
                scl_saved = None

    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=dst_h,
        width=dst_w,
        count=len(S2_ASSET_KEYS),
        dtype="uint16",
        crs=dst_crs,
        transform=dst_transform,
        nodata=0,
        compress="deflate",
    ) as dst:
        dst.write(stack)
        dst.descriptions = S2_BAND_NAMES

    clean_scene = _strip_internal_scene(scene_meta)
    meta = {
        "scene": clean_scene,
        "geometry": geom,
        "tif_path": str(tif_path),
        "scl_path": scl_saved,
        "bands": list(S2_BAND_NAMES),
        "crs": geom["projected_crs"],
        "transform": [
            float(dst_transform.a),
            float(dst_transform.b),
            float(dst_transform.c),
            float(dst_transform.d),
            float(dst_transform.e),
            float(dst_transform.f),
        ],
        "resolution_m": [res_m, res_m],
        "shape": [len(S2_ASSET_KEYS), dst_h, dst_w],
        "pb04_offset_applied": is_pb04,
        "provider_boa_offset_applied": bool(scene_meta.get("provider_boa_offset_applied", False)),
        "radiometric_offset_note": (
            "Provider COG already zero-baseline (`earthsearch:boa_offset_applied=true`); no local -1000 DN subtraction applied."
            if scene_meta.get("provider_boa_offset_applied")
            else ("Applied local -1000 DN PB04+ offset subtraction on valid pixels." if is_pb04 else "Pre-PB04 zero-baseline product; no offset subtracted.")
        ),
        "from_cache": False,
        "retrieved_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def find_cached_scene_metadata(cache_dir: Path, bbox: list[float], scene_id: str, apply_pb04_offset: bool = True) -> dict[str, Any] | None:
    """Return cached raw Sentinel-2 scene metadata if already downloaded locally (never cached predictions)."""
    geom = compute_satellite_bbox_geometry(bbox)
    for flag in (False, apply_pb04_offset) if apply_pb04_offset else (False,):
        tif_path, _scl_path, meta_path = _cache_paths(cache_dir, geom["bbox_wgs84"], scene_id, flag)
        if tif_path.is_file() and meta_path.is_file():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            sc = dict(meta.get("scene") or {})
            sc["is_cached"] = True
            return sc
    return None


def list_local_demo_scenes() -> list[dict[str, Any]]:
    """Return optional read-only local Sentinel-2 6-band scenes registered via `D:\\Pyro Gaurd` cache.

    Never modifies or moves source files; strictly read-only metadata discovery for offline testing.
    """
    candidates_root = Path(r"D:\Pyro Gaurd\dataset\cache\incident_replay_s2")
    if not candidates_root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for jp in sorted(candidates_root.glob("*_during*.json")):
        if "nbr_scl" in jp.name or "rgb" in jp.name:
            continue
        tif = jp.with_suffix(".tif")
        if not tif.is_file():
            continue
        try:
            meta = json.loads(jp.read_text(encoding="utf-8"))
            if list(meta.get("bands", [])) != list(S2_BAND_NAMES):
                continue
            with rasterio.open(tif) as src:
                crs_s = src.crs.to_string() if src.crs else None
                tr = Transformer.from_crs(crs_s, "EPSG:4326", always_xy=True) if crs_s else None
                bbox_wgs = list(tr.transform_bounds(*src.bounds, densify_pts=11)) if tr else None
                shape_hw = [src.height, src.width]
            out.append({
                "local_scene_id": tif.stem,
                "stac_id": meta.get("stac_id", tif.stem),
                "acquisition_timestamp_utc": meta.get("acquisition_timestamp"),
                "cloud_cover_pct": meta.get("cloud_cover_pct"),
                "processing_baseline": meta.get("processing_baseline"),
                "pb04_offset_applied": bool(meta.get("pb04_offset_applied", False)),
                "crs": crs_s,
                "shape": shape_hw,
                "bands": list(S2_BAND_NAMES),
                "bbox_wgs84": [round(float(x), 6) for x in bbox_wgs] if bbox_wgs else None,
                "source_note": "Read-only cached Sentinel-2 L2A Indian incident subset from D:\\Pyro Gaurd",
                "tif_path": str(tif),
            })
        except Exception:
            continue
    return out
