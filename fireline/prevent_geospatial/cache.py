"""Deterministic disk cache for Phase 10.2 acquired environmental bundles and PREVENT results."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from .spec import DATA_SOURCES_VERSION, MODEL_ID, PREPROCESSING_VERSION, normalize_bbox

CACHE_ROOT = Path("artifacts/prevent_geospatial_cache")
MAX_CACHE_ENTRIES = 64


def make_env_cache_key(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    weather_bucket: str | None = None,
) -> str:
    """Hash BBOX + grid + versions + hourly weather bucket for strict cache isolation."""
    norm = normalize_bbox(bbox)
    bucket = weather_bucket or datetime.now(timezone.utc).strftime("%Y%m%dT%H")
    raw = json.dumps(
        {
            "bbox": norm,
            "grid_size": int(grid_size),
            "data_sources_version": DATA_SOURCES_VERSION,
            "preprocessing_version": PREPROCESSING_VERSION,
            "weather_bucket": bucket,
        },
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def make_spatial_key(bbox: list[float] | tuple[float, float, float, float], grid_size: int) -> str:
    """Spatial-only key (used for offline lookup of latest cached real snapshot for this BBOX)."""
    norm = normalize_bbox(bbox)
    raw = json.dumps(
        {
            "bbox": norm,
            "grid_size": int(grid_size),
            "data_sources_version": DATA_SOURCES_VERSION,
            "preprocessing_version": PREPROCESSING_VERSION,
            "model_id": MODEL_ID,
        },
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def _ensure_dir() -> Path:
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    return CACHE_ROOT


def _prune_cache() -> None:
    root = _ensure_dir()
    metas = sorted(root.glob("env_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in metas[MAX_CACHE_ENTRIES:]:
        try:
            stale.unlink(missing_ok=True)
            stale.with_suffix(".npz").unlink(missing_ok=True)
        except OSError:
            pass


def save_env_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    arrays: dict[str, np.ndarray],
    metadata: dict[str, Any],
) -> str:
    """Atomically persist real acquired environmental bundle (arrays + provenance metadata)."""
    root = _ensure_dir()
    skey = make_spatial_key(bbox, grid_size)
    bucket = datetime.now(timezone.utc).strftime("%Y%m%dT%H")
    ekey = make_env_cache_key(bbox, grid_size, bucket)
    meta_out = {
        **metadata,
        "env_cache_key": ekey,
        "spatial_key": skey,
        "cached_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    npz_path = root / f"env_{skey}.npz"
    json_path = root / f"env_{skey}.json"
    tmp_npz = root / f".tmp_{skey}.npz"
    tmp_json = root / f".tmp_{skey}.json"

    np.savez_compressed(tmp_npz, **arrays)
    tmp_json.write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    os.replace(tmp_npz, npz_path)
    os.replace(tmp_json, json_path)
    _prune_cache()
    return ekey


def load_env_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    *,
    require_current_hour: bool = True,
) -> tuple[dict[str, np.ndarray], dict[str, Any]] | None:
    """Load cached environmental bundle if present (optionally enforcing current-hour weather freshness)."""
    root = CACHE_ROOT
    skey = make_spatial_key(bbox, grid_size)
    npz_path = root / f"env_{skey}.npz"
    json_path = root / f"env_{skey}.json"
    if not (npz_path.is_file() and json_path.is_file()):
        return None
    meta = json.loads(json_path.read_text(encoding="utf-8"))
    if require_current_hour:
        expected = make_env_cache_key(bbox, grid_size)
        if meta.get("env_cache_key") != expected:
            return None
    with np.load(npz_path, allow_pickle=False) as data:
        arrays = {k: data[k].copy() for k in data.files}
    return arrays, meta


def make_weather_v3_key(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    *,
    analysis_date: str | None = None,
    spinup_days: int = 120,
) -> str:
    """Deterministic key for a v3 historical+forecast weather bundle isolated by BBOX, date & spin-up."""
    norm = normalize_bbox(bbox)
    raw = json.dumps(
        {
            "bbox": norm,
            "grid_size": int(grid_size),
            "analysis_date": analysis_date or "operational",
            "spinup_days": int(spinup_days),
            "model_id": MODEL_ID,
            "data_sources_version": DATA_SOURCES_VERSION,
        },
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def make_static_v3_key(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    *,
    analysis_date: str | None = None,
) -> str:
    """Deterministic key for static terrain + land cover + optional causal Sentinel-2 NDVI/NDMI arrays.

    Operational calls (`analysis_date=None`) preserve the legacy spatial-only cache key.
    Historical replay calls isolate optional Sentinel-2 vegetation imagery by `analysis_date`
    so post-date scenes can never contaminate a pre-fire assessment.
    """
    norm = normalize_bbox(bbox)
    payload: dict[str, Any] = {
        "bbox": norm,
        "grid_size": int(grid_size),
        "preprocessing_version": PREPROCESSING_VERSION,
        "data_sources_version": DATA_SOURCES_VERSION,
    }
    if analysis_date:
        payload["analysis_date"] = str(analysis_date)
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def save_static_v3_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    arrays: dict[str, np.ndarray],
    metadata: dict[str, Any],
    *,
    analysis_date: str | None = None,
) -> str:
    """Atomically save static DEM/WorldCover/Sentinel-2 arrays for PREVENT v3."""
    root = _ensure_dir()
    key = make_static_v3_key(bbox, grid_size, analysis_date=analysis_date)
    meta_out = {
        **metadata,
        "static_key": key,
        "bbox_wgs84": list(normalize_bbox(bbox)),
        "grid_size": int(grid_size),
        "analysis_date": analysis_date,
        "cached_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    npz_path = root / f"static_v3_{key}.npz"
    json_path = root / f"static_v3_{key}.json"
    tmp_npz = root / f".tmp_sv3_{key}.npz"
    tmp_json = root / f".tmp_sv3_{key}.json"
    np.savez_compressed(tmp_npz, **arrays)
    tmp_json.write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    os.replace(tmp_npz, npz_path)
    os.replace(tmp_json, json_path)
    return key


def load_static_v3_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    *,
    analysis_date: str | None = None,
) -> tuple[dict[str, np.ndarray], dict[str, Any]] | None:
    root = CACHE_ROOT
    key = make_static_v3_key(bbox, grid_size, analysis_date=analysis_date)
    npz_path = root / f"static_v3_{key}.npz"
    json_path = root / f"static_v3_{key}.json"
    if not (npz_path.is_file() and json_path.is_file()):
        return None
    meta = json.loads(json_path.read_text(encoding="utf-8"))
    with np.load(npz_path, allow_pickle=False) as data:
        arrays = {k: data[k].copy() for k in data.files}
    return arrays, meta


def save_weather_v3_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    bundle: dict[str, Any],
    *,
    analysis_date: str | None = None,
    spinup_days: int = 120,
) -> str:
    """Atomically save historical+forecast weather bundle (including raw daily spin-up inputs)."""
    root = _ensure_dir()
    key = make_weather_v3_key(bbox, grid_size, analysis_date=analysis_date, spinup_days=spinup_days)
    payload = {
        **bundle,
        "weather_key": key,
        "bbox_wgs84": list(normalize_bbox(bbox)),
        "grid_size": int(grid_size),
        "cached_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    path = root / f"wx_v3_{key}.json"
    tmp = root / f".tmp_wxv3_{key}.json"
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    return key


def load_weather_v3_bundle(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int,
    *,
    analysis_date: str | None = None,
    spinup_days: int = 120,
    max_operational_age_hours: float = 3.0,
    offline_only: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Load cached v3 weather bundle with explicit freshness/staleness diagnostics."""
    root = CACHE_ROOT
    if not root.is_dir():
        return None
    norm = list(normalize_bbox(bbox))
    key = make_weather_v3_key(bbox, grid_size, analysis_date=analysis_date, spinup_days=spinup_days)
    path = root / f"wx_v3_{key}.json"
    if not path.is_file():
        return None
    bundle = json.loads(path.read_text(encoding="utf-8"))
    # Strict cache isolation check
    if bundle.get("bbox_wgs84") != norm or int(bundle.get("grid_size", -1)) != int(grid_size):
        return None

    cached_at_str = bundle.get("cached_at_utc") or bundle.get("retrieved_utc")
    age_hours = 0.0
    if cached_at_str:
        try:
            cdt = datetime.fromisoformat(str(cached_at_str).replace("Z", "+00:00"))
            age_hours = max(0.0, (datetime.now(timezone.utc) - cdt).total_seconds() / 3600.0)
        except Exception:
            age_hours = 999.0

    is_historical = bundle.get("mode") == "historical_reanalysis"
    if not is_historical and not offline_only and age_hours > max_operational_age_hours:
        return None

    is_stale_forecast = (not is_historical) and (age_hours > 6.0)
    return bundle, {
        "weather_key": key,
        "cached_at_utc": cached_at_str,
        "age_hours": round(age_hours, 2),
        "is_stale_forecast": is_stale_forecast,
    }


def describe_cached_region(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int = 64,
    *,
    analysis_date: str | None = None,
    spinup_days: int = 120,
) -> dict[str, Any]:
    """Return cache presence & timestamp metadata without returning fabricated predictions."""
    root = CACHE_ROOT
    skey_v3 = make_static_v3_key(bbox, grid_size, analysis_date=analysis_date)
    wkey_v3 = make_weather_v3_key(bbox, grid_size, analysis_date=analysis_date, spinup_days=spinup_days)
    v3_static_ok = (root / f"static_v3_{skey_v3}.json").is_file() and (root / f"static_v3_{skey_v3}.npz").is_file()
    v3_wx_path = root / f"wx_v3_{wkey_v3}.json"
    v3_wx_ok = v3_wx_path.is_file()
    if v3_static_ok and v3_wx_ok:
        wm = json.loads(v3_wx_path.read_text(encoding="utf-8"))
        cached_at = wm.get("cached_at_utc") or wm.get("retrieved_utc")
        age_h = None
        if cached_at:
            try:
                cdt = datetime.fromisoformat(str(cached_at).replace("Z", "+00:00"))
                age_h = round(max(0.0, (datetime.now(timezone.utc) - cdt).total_seconds() / 3600.0), 2)
            except Exception:
                age_h = None
        return {
            "cached": True,
            "cache_version": "v3",
            "cached_at_utc": cached_at,
            "weather_mode": wm.get("mode"),
            "weather_target_date": wm.get("target_date_local"),
            "cache_age_hours": age_h,
            "is_stale_forecast": bool(wm.get("mode") != "historical_reanalysis" and age_h is not None and age_h > 6.0),
            "static_key": skey_v3,
            "weather_key": wkey_v3,
        }

    skey = make_spatial_key(bbox, grid_size)
    json_path = root / f"env_{skey}.json"
    npz_path = root / f"env_{skey}.npz"
    if not (json_path.is_file() and npz_path.is_file()):
        return {"cached": False, "cache_version": None, "cached_at_utc": None, "spatial_key": skey}
    meta = json.loads(json_path.read_text(encoding="utf-8"))
    return {
        "cached": True,
        "cache_version": "legacy_v1_only",
        "cached_at_utc": meta.get("cached_at_utc"),
        "weather_observation_utc": (meta.get("sources") or {}).get("weather", {}).get("observation_timestamp_utc"),
        "spatial_key": skey,
    }
