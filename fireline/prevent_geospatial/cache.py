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


def describe_cached_region(
    bbox: list[float] | tuple[float, float, float, float],
    grid_size: int = 64,
) -> dict[str, Any]:
    """Return cache presence & timestamp metadata without returning fabricated predictions."""
    root = CACHE_ROOT
    skey = make_spatial_key(bbox, grid_size)
    json_path = root / f"env_{skey}.json"
    npz_path = root / f"env_{skey}.npz"
    if not (json_path.is_file() and npz_path.is_file()):
        return {"cached": False, "cached_at_utc": None, "spatial_key": skey}
    meta = json.loads(json_path.read_text(encoding="utf-8"))
    return {
        "cached": True,
        "cached_at_utc": meta.get("cached_at_utc"),
        "weather_observation_utc": (meta.get("sources") or {}).get("weather", {}).get("observation_timestamp_utc"),
        "spatial_key": skey,
    }
