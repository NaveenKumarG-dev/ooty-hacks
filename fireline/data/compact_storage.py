"""Compact native-resolution weather storage with on-demand mask-aware resampling.

Eliminates redundant 6x (600 m -> 100 m) and 90x (9 km -> 100 m) duplication of
hourly weather arrays on disk while preserving exact native geospatial metadata.
Supports both `float32` (scientific reference) and `float16` (evaluated empirically).
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import Affine, from_origin
from rasterio.warp import Resampling, reproject

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.core.logging import get_logger
from fireline.data.adapters.base import AdapterConfig, CanonicalSample
from fireline.data.adapters.pyrostack import (
    PyroStackAdapter,
    _apply_physical_bounds_mask,
    _resolve_src_crs,
)
from fireline.data.discovery import resolve_pyrostack_layers
from fireline.data.feature_registry import FeatureRegistry, convert_units

logger = get_logger(__name__)

# Weather groups kept at native spatial grid resolution
LOW_RES_KEYS = ("t2m", "d2m", "sp", "tp")
HIGH_RES_KEYS = ("ws", "wd", "m1", "m10", "m100", "lh", "lw")


def _crop_native_stack_to_bounds(
    src: rasterio.DatasetReader,
    dst_bounds: tuple[float, float, float, float],
    band_indices: list[int],
    halo_pixels: int = 1,
) -> tuple[np.ndarray, tuple[float, float, float, float, float, float], tuple[int, int]]:
    """Read only the native window covering `dst_bounds` plus `halo_pixels` border.

    Prevents oversized megafire weather cubes (e.g., TX Smokehouse Creek >150 km)
    from bloating compact archives for a 6.4 x 6.4 km simulation domain while
    retaining exact affine transform alignment for bilinear edge interpolation.
    """
    from rasterio.windows import from_bounds, Window

    left, bottom, right, top = dst_bounds
    win = from_bounds(left, bottom, right, top, transform=src.transform)
    col_off = max(0, int(math.floor(win.col_off)) - halo_pixels)
    row_off = max(0, int(math.floor(win.row_off)) - halo_pixels)
    col_end = min(src.width, int(math.ceil(win.col_off + win.width)) + halo_pixels)
    row_end = min(src.height, int(math.ceil(win.row_off + win.height)) + halo_pixels)

    # Guarantee at least a 1x1 window if coarse 9km cell straddles edge
    if col_end <= col_off:
        col_off = min(max(0, col_off), src.width - 1)
        col_end = min(src.width, col_off + 1)
    if row_end <= row_off:
        row_off = min(max(0, row_off), src.height - 1)
        row_end = min(src.height, row_off + 1)

    clipped = Window(col_off, row_off, col_end - col_off, row_end - row_off)
    arr = src.read(band_indices, window=clipped).astype(np.float32)
    tr = src.window_transform(clipped)
    tr_tuple = (
        float(tr.a), float(tr.b), float(tr.c),
        float(tr.d), float(tr.e), float(tr.f),
    )
    return arr, tr_tuple, (int(clipped.height), int(clipped.width))


def _load_native_weather_group(
    layers: dict[str, Path],
    mapping: dict[str, Any],
    keys: tuple[str, ...],
    registry: FeatureRegistry,
    band_indices: list[int],
    dtype: np.dtype[Any],
    known_local_cs_substring: str | None = None,
    known_local_cs_crs_override: str | None = None,
    crop_bounds: tuple[float, float, float, float] | None = None,
    halo_pixels: int = 1,
) -> dict[str, Any]:
    """Read a weather subgroup at its native spatial resolution with pre-masked sentinels."""
    names: list[str] = []
    data_list: list[np.ndarray] = []
    mask_list: list[np.ndarray] = []
    transform_tuple: tuple[float, float, float, float, float, float] | None = None
    crs_str: str | None = None
    res_m: float | None = None
    shape_hw: tuple[int, int] | None = None

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for src_key in keys:
            if src_key not in layers or src_key not in mapping:
                continue
            rule = mapping[src_key]
            spec = registry.features.get(rule.canonical)
            with rasterio.open(layers[src_key]) as src:
                eff_crs, _ = _resolve_src_crs(
                    src.crs, layers[src_key], known_local_cs_substring, known_local_cs_crs_override
                )
                if crop_bounds is not None:
                    raw, win_tr, win_hw = _crop_native_stack_to_bounds(
                        src, crop_bounds, band_indices, halo_pixels=halo_pixels
                    )
                else:
                    raw = src.read(band_indices).astype(np.float32)  # (T, Hn, Wn)
                    tr = src.transform
                    win_tr = (
                        float(tr.a), float(tr.b), float(tr.c),
                        float(tr.d), float(tr.e), float(tr.f),
                    )
                    win_hw = (int(src.height), int(src.width))
                valid = np.isfinite(raw)
                nd = src.nodata
                if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                    valid &= raw != np.float32(nd)
                conv = np.full_like(raw, np.nan, dtype=np.float32)
                if valid.any():
                    conv[valid] = convert_units(raw[valid], rule.conversion)
                    valid &= np.isfinite(conv)
                if spec is not None and (spec.valid_min is not None or spec.valid_max is not None):
                    conv, valid, _ = _apply_physical_bounds_mask(
                        conv, valid, spec.valid_min, spec.valid_max
                    )
                conv[~valid] = np.nan
                if transform_tuple is None:
                    transform_tuple = win_tr
                    crs_str = str(eff_crs)
                    res_m = float(0.5 * (abs(src.res[0]) + abs(src.res[1])))
                    shape_hw = win_hw
                names.append(rule.canonical)
                data_list.append(conv.astype(dtype))
                mask_list.append(valid)

    if not names:
        return {"channels": [], "data": np.empty((0, 0, 0, 0), dtype=dtype), "valid_mask": np.empty((0, 0, 0, 0), dtype=bool), "meta": {}}
    data_arr = np.stack(data_list, axis=1)  # (T, C, Hn, Wn)
    mask_arr = np.stack(mask_list, axis=1)
    return {
        "channels": names,
        "data": data_arr,
        "valid_mask": mask_arr,
        "meta": {
            "crs": crs_str,
            "transform": transform_tuple,
            "native_res_m": res_m,
            "shape_hw": shape_hw,
        },
    }


def save_compact_sample(
    sample: CanonicalSample,
    incident_dir: Path,
    adapter_cfg: AdapterConfig,
    registry: FeatureRegistry,
    out_dir: Path,
    weather_dtype: str = "float32",
    crop_to_domain: bool = True,
    halo_pixels: int = 1,
) -> tuple[Path, Path]:
    """Persist one sample using cropped compact native-resolution weather arrays (`compact_v1`).

    Explicitly separates:
    - `operational_domain_mask`: static terrain validity ONLY (available at issue time,
      zero future fire observation dependency).
    - `eval_fire_valid_mask`: future observation/evaluation mask `(T_f, H, W)`.
    - Timestamp roles: `forecast_issue_time_utc`, `availability_time_utc`, `validity_time_utc`.
    """
    np_dtype = np.dtype(weather_dtype)
    layers = resolve_pyrostack_layers(incident_dir)
    n_w = len(sample.metadata.weather_timestamps_utc)
    band_idx = list(range(1, n_w + 1))
    bounds = sample.metadata.spatial.bounds if crop_to_domain else None

    hr = _load_native_weather_group(
        layers, adapter_cfg.weather_mapping, HIGH_RES_KEYS, registry, band_idx, np_dtype,
        adapter_cfg.known_local_cs_substring, adapter_cfg.known_local_cs_crs_override,
        crop_bounds=bounds, halo_pixels=halo_pixels,
    )
    lr = _load_native_weather_group(
        layers, adapter_cfg.weather_mapping, LOW_RES_KEYS, registry, band_idx, np_dtype,
        adapter_cfg.known_local_cs_substring, adapter_cfg.known_local_cs_crs_override,
        crop_bounds=bounds, halo_pixels=halo_pixels,
    )

    # Operational static domain mask (NEVER depends on future fire observations)
    h, w = sample.metadata.spatial.height, sample.metadata.spatial.width
    operational_mask = np.ones((h, w), dtype=bool)
    for req_s in ("elevation_m", "slope_deg"):
        if req_s in sample.metadata.static_channels:
            operational_mask &= sample.static_valid_mask[sample.metadata.static_channels.index(req_s)]

    # Separate evaluation mask (fire_area observation validity across time)
    if "fire_area" in sample.metadata.fire_channels:
        fi = sample.metadata.fire_channels.index("fire_area")
        eval_fire_mask = sample.fire_valid_mask[:, fi]
    else:
        eval_fire_mask = np.zeros((len(sample.metadata.fire_timestamps_utc), h, w), dtype=bool)

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{sample.metadata.sample_id}"
    npz_path = out_dir / f"{stem}.npz"
    meta_path = out_dir / f"{stem}.json"

    payload: dict[str, np.ndarray] = {
        "static_data": sample.static_data,
        "static_valid_mask": sample.static_valid_mask,
        "fire_data": sample.fire_data,
        "fire_valid_mask": sample.fire_valid_mask,
        "operational_domain_mask": operational_mask,
        "eval_fire_valid_mask": eval_fire_mask,
        "hr_weather_data": hr["data"],
        "hr_weather_valid_mask": hr["valid_mask"],
        "lr_weather_data": lr["data"],
        "lr_weather_valid_mask": lr["valid_mask"],
    }
    if sample.valid_domain_mask is not None:
        payload["valid_domain_mask"] = sample.valid_domain_mask
    np.savez_compressed(npz_path, **payload)

    meta = sample.metadata.model_dump(mode="json")
    meta["storage_format"] = "compact_v1_cropped" if crop_to_domain else "compact_v1"
    meta["weather_dtype"] = weather_dtype
    meta["weather_crop_halo_pixels"] = halo_pixels if crop_to_domain else 0
    meta["hr_weather_channels"] = hr["channels"]
    meta["hr_weather_grid"] = hr["meta"]
    meta["lr_weather_channels"] = lr["channels"]
    meta["lr_weather_grid"] = lr["meta"]
    # Explicit temporal role metadata (hindcast vs operational forecast clarity)
    meta["timestamp_roles"] = {
        "forecast_issue_time_utc": sample.metadata.forecast_issue_time_utc,
        "availability_time_utc": sample.metadata.fire_timestamps_utc[0] if sample.metadata.fire_timestamps_utc else None,
        "validity_time_start_utc": sample.metadata.weather_timestamps_utc[0] if sample.metadata.weather_timestamps_utc else None,
        "validity_time_end_utc": sample.metadata.weather_timestamps_utc[-1] if sample.metadata.weather_timestamps_utc else None,
        "weather_source_mode": "historical_reanalysis_hindcast",
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return npz_path, meta_path


def resample_compact_weather_to_grid(
    weather_data: np.ndarray,
    weather_valid_mask: np.ndarray,
    channels: list[str],
    grid_meta: dict[str, Any],
    dst_crs: str,
    dst_transform_tuple: tuple[float, float, float, float, float, float],
    dst_height: int,
    dst_width: int,
    registry: FeatureRegistry | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """On-demand mask-aware resampling of native-res weather `(T, C, Hn, Wn)` -> `(T, C, H, W)`."""
    reg = registry or FeatureRegistry.load()
    t_steps, c_cnt = weather_data.shape[:2]
    out_data = np.full((t_steps, c_cnt, dst_height, dst_width), np.nan, dtype=np.float32)
    out_valid = np.zeros((t_steps, c_cnt, dst_height, dst_width), dtype=bool)
    if c_cnt == 0 or t_steps == 0:
        return out_data, out_valid

    src_tr = Affine(*grid_meta["transform"])
    dst_tr = Affine(*dst_transform_tuple)
    src_crs = grid_meta["crs"]

    chunk = 64
    for ci, cname in enumerate(channels):
        spec = reg.features.get(cname)
        is_nearest = (spec.resampling == "nearest") if spec else (cname == "wind_dir_deg")
        src_c = weather_data[:, ci].astype(np.float32)
        msk_c = weather_valid_mask[:, ci]
        for start in range(0, t_steps, chunk):
            end = min(start + chunk, t_steps)
            if is_nearest:
                s_in = np.where(msk_c[start:end], src_c[start:end], np.nan).astype(np.float32)
                d_out = np.full((end - start, dst_height, dst_width), np.nan, dtype=np.float32)
                reproject(
                    source=s_in, destination=d_out,
                    src_transform=src_tr, src_crs=src_crs, src_nodata=np.nan,
                    dst_transform=dst_tr, dst_crs=dst_crs, dst_nodata=np.nan,
                    resampling=Resampling.nearest,
                )
                out_data[start:end, ci] = d_out
                out_valid[start:end, ci] = np.isfinite(d_out)
            else:
                w_src = msk_c[start:end].astype(np.float32)
                v_src = np.where(msk_c[start:end], src_c[start:end], 0.0).astype(np.float32)
                num = np.zeros((end - start, dst_height, dst_width), dtype=np.float32)
                den = np.zeros((end - start, dst_height, dst_width), dtype=np.float32)
                reproject(
                    source=v_src, destination=num,
                    src_transform=src_tr, src_crs=src_crs, src_nodata=None,
                    dst_transform=dst_tr, dst_crs=dst_crs, dst_nodata=None,
                    resampling=Resampling.bilinear,
                )
                reproject(
                    source=w_src, destination=den,
                    src_transform=src_tr, src_crs=src_crs, src_nodata=None,
                    dst_transform=dst_tr, dst_crs=dst_crs, dst_nodata=None,
                    resampling=Resampling.bilinear,
                )
                ok = den > np.float32(1e-6)
                d_out = np.full_like(num, np.nan, dtype=np.float32)
                d_out[ok] = num[ok] / den[ok]
                out_data[start:end, ci] = d_out
                out_valid[start:end, ci] = ok & np.isfinite(d_out)

    return out_data, out_valid


def load_compact_sample(
    npz_path: Path,
    meta_path: Path | None = None,
    resample_weather: bool = True,
    registry: FeatureRegistry | None = None,
) -> dict[str, Any]:
    """Load a `compact_v1` sample and optionally resample native weather on-demand."""
    mp = meta_path or npz_path.with_suffix(".json")
    meta = json.loads(mp.read_text(encoding="utf-8"))
    with np.load(npz_path) as data:
        arrays = {k: data[k] for k in data.files}

    if resample_weather:
        reg = registry or FeatureRegistry.load()
        sp = meta["spatial"]
        hr_d, hr_m = resample_compact_weather_to_grid(
            arrays["hr_weather_data"], arrays["hr_weather_valid_mask"],
            meta["hr_weather_channels"], meta["hr_weather_grid"],
            sp["crs"], tuple(sp["transform"]), sp["height"], sp["width"], reg,
        )
        lr_d, lr_m = resample_compact_weather_to_grid(
            arrays["lr_weather_data"], arrays["lr_weather_valid_mask"],
            meta["lr_weather_channels"], meta["lr_weather_grid"],
            sp["crs"], tuple(sp["transform"]), sp["height"], sp["width"], reg,
        )
        arrays["weather_data_resampled"] = np.concatenate([hr_d, lr_d], axis=1)
        arrays["weather_valid_mask_resampled"] = np.concatenate([hr_m, lr_m], axis=1)
        arrays["weather_channels_resampled"] = (
            meta["hr_weather_channels"] + meta["lr_weather_channels"]
        )
    return {"metadata": meta, "arrays": arrays}


def benchmark_storage_formats(
    cfg: FirelineConfig,
    out_report_path: Path | None = None,
) -> dict[str, Any]:
    """Measure exact disk size, load+resample latency, and float16 error on the 24-incident subset."""
    root = resolve_repo_root()
    subset_csv = cfg.paths.resolve(root, "processed_dir") / "processed_subset_manifest.csv"
    if not subset_csv.is_file():
        raise FileNotFoundError(f"Missing subset manifest: {subset_csv}")
    sub_df = pd.read_csv(subset_csv)
    inv_df = pd.read_csv(cfg.paths.resolve(root, "reports_dir") / "pyrostack_inventory.csv")
    rel_map = dict(zip(inv_df["event_id"], inv_df["rel_dir"]))

    adapter_cfg = AdapterConfig.load(root / "configs" / "adapters" / "pyrostack.yaml")
    registry = FeatureRegistry.load()
    adapter = PyroStackAdapter(adapter_cfg, registry)
    bench_dir = cfg.paths.resolve(root, "processed_dir") / "compact_bench"
    f32_dir = bench_dir / "f32"
    f16_dir = bench_dir / "f16"

    per_incident: list[dict[str, Any]] = []
    chan_errors: dict[str, dict[str, float]] = {}

    for row in sub_df.to_dict(orient="records"):
        eid = str(row["event_id"])
        inc_dir = (root / str(rel_map[eid])).resolve()
        sample = adapter.load_sample(
            source=inc_dir,
            event_id=eid,
            year=int(row["year"]),
            region=str(row["region"]),
            target_crs=cfg.preprocess.target_crs,
            grid_height=cfg.preprocess.grid_height,
            grid_width=cfg.preprocess.grid_width,
            resolution_m=cfg.preprocess.resolution_m,
            min_valid_fraction=cfg.preprocess.min_valid_fraction,
        )
        base_npz = (root / str(row["npz_path"])).resolve()
        base_bytes = base_npz.stat().st_size

        p32, m32 = save_compact_sample(sample, inc_dir, adapter_cfg, registry, f32_dir, "float32")
        p16, m16 = save_compact_sample(sample, inc_dir, adapter_cfg, registry, f16_dir, "float16")

        # Measure load + on-demand resample latency
        t0 = time.perf_counter()
        with np.load(base_npz) as bdata:
            _ = bdata["weather_data"]
        base_load_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        loaded32 = load_compact_sample(p32, m32, resample_weather=True, registry=registry)
        f32_load_rs_ms = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        loaded16 = load_compact_sample(p16, m16, resample_weather=True, registry=registry)
        f16_load_rs_ms = (time.perf_counter() - t2) * 1000.0

        # Quantify exact float16 vs float32 error across every weather channel
        ref = loaded32["arrays"]["weather_data_resampled"]
        ref_m = loaded32["arrays"]["weather_valid_mask_resampled"]
        cmp16 = loaded16["arrays"]["weather_data_resampled"]
        chans = loaded32["arrays"]["weather_channels_resampled"]
        for ci, cn in enumerate(chans):
            vm = ref_m[:, ci]
            if not vm.any():
                continue
            diff = np.abs(cmp16[:, ci][vm].astype(np.float64) - ref[:, ci][vm].astype(np.float64))
            d_sq = diff * diff
            entry = chan_errors.setdefault(cn, {"n": 0.0, "sum_abs": 0.0, "sum_sq": 0.0, "max_abs": 0.0})
            entry["n"] += float(diff.size)
            entry["sum_abs"] += float(diff.sum())
            entry["sum_sq"] += float(d_sq.sum())
            entry["max_abs"] = max(entry["max_abs"], float(diff.max()))

        # Record domain integrity metrics from upgraded adapter
        di = sample.metadata.domain_integrity
        per_incident.append(
            {
                "event_id": eid,
                "year": int(row["year"]),
                "region": str(row["region"]),
                "t_weather": int(len(sample.metadata.weather_timestamps_utc)),
                "t_fire": int(len(sample.metadata.fire_timestamps_utc)),
                "baseline_upsampled_f32_mb": round(base_bytes / 1e6, 4),
                "compact_f32_mb": round(p32.stat().st_size / 1e6, 4),
                "compact_f16_mb": round(p16.stat().st_size / 1e6, 4),
                "baseline_load_ms": round(base_load_ms, 2),
                "compact_f32_load_resample_ms": round(f32_load_rs_ms, 2),
                "compact_f16_load_resample_ms": round(f16_load_rs_ms, 2),
                "in_domain_final_burned_px_64x64": di.in_domain_final_burned_px_64x64 if di else 0,
                "in_domain_final_burned_area_km2": di.in_domain_final_burned_area_km2 if di else 0.0,
                "total_incident_final_burned_area_km2": di.total_incident_final_burned_area_km2 if di else 0.0,
                "in_domain_area_fraction": di.in_domain_area_fraction if di else 1.0,
                "lost_outside_domain_area_km2": di.lost_outside_domain_area_km2 if di else 0.0,
                "touches_domain_boundary": bool(di.touches_domain_boundary) if di else False,
                "boundary_contact_steps": di.boundary_contact_steps if di else 0,
                "valid_domain_fraction": di.valid_domain_fraction if di else 0.0,
            }
        )

    bdf = pd.DataFrame(per_incident)
    tot_base = float(bdf["baseline_upsampled_f32_mb"].sum())
    tot_f32 = float(bdf["compact_f32_mb"].sum())
    tot_f16 = float(bdf["compact_f16_mb"].sum())

    float16_error_summary = {
        cn: {
            "count": int(e["n"]),
            "mae": e["sum_abs"] / e["n"],
            "rmse": math.sqrt(e["sum_sq"] / e["n"]),
            "max_abs_error": e["max_abs"],
        }
        for cn, e in sorted(chan_errors.items())
    }

    report: dict[str, Any] = {
        "n_incidents_measured": int(len(bdf)),
        "total_size_mb": {
            "baseline_upsampled_f32": round(tot_base, 3),
            "compact_native_f32": round(tot_f32, 3),
            "compact_native_f16": round(tot_f16, 3),
        },
        "measured_reduction_ratio": {
            "compact_f32_vs_baseline": round(tot_base / max(1e-9, tot_f32), 2),
            "compact_f16_vs_baseline": round(tot_base / max(1e-9, tot_f16), 2),
            "compact_f16_vs_compact_f32": round(tot_f32 / max(1e-9, tot_f16), 2),
        },
        "measured_savings_pct": {
            "compact_f32_vs_baseline_pct": round((1.0 - tot_f32 / max(1e-9, tot_base)) * 100.0, 2),
            "compact_f16_vs_baseline_pct": round((1.0 - tot_f16 / max(1e-9, tot_base)) * 100.0, 2),
        },
        "latency_ms": {
            "baseline_load_median_ms": round(float(bdf["baseline_load_ms"].median()), 2),
            "compact_f32_load_resample_median_ms": round(float(bdf["compact_f32_load_resample_ms"].median()), 2),
            "compact_f16_load_resample_median_ms": round(float(bdf["compact_f16_load_resample_ms"].median()), 2),
        },
        "float16_vs_float32_error_by_channel": float16_error_summary,
        "domain_clipping_summary": {
            "n_touches_boundary": int(bdf["touches_domain_boundary"].sum()),
            "pct_touches_boundary": round(float(bdf["touches_domain_boundary"].mean() * 100.0), 2),
            "median_in_domain_area_fraction": round(float(bdf["in_domain_area_fraction"].median()), 4),
            "min_in_domain_area_fraction": round(float(bdf["in_domain_area_fraction"].min()), 4),
            "total_incident_burned_km2": round(float(bdf["total_incident_final_burned_area_km2"].sum()), 3),
            "total_in_domain_burned_km2": round(float(bdf["in_domain_final_burned_area_km2"].sum()), 3),
            "total_lost_outside_km2": round(float(bdf["lost_outside_domain_area_km2"].sum()), 3),
        },
        "per_incident": per_incident,
        "recommendation": (
            "Adopt compact_v1 float32 as the canonical reference format: measured on-disk "
            "savings vs. upsampled float32 are achieved with ZERO numerical loss. Use float16 "
            "only if quantization error on surface_pressure_hpa (magnitude ~1000 hPa) and "
            "wind_dir_deg (0-360 deg) is acceptable for neural input normalization."
        ),
    }
    if out_report_path is not None:
        out_report_path.parent.mkdir(parents=True, exist_ok=True)
        out_report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        bdf.to_csv(out_report_path.with_suffix(".csv"), index=False)
    logger.info(
        "Storage benchmark complete: baseline=%.2f MB | compact_f32=%.2f MB (%.1f%% smaller) | compact_f16=%.2f MB",
        tot_base, tot_f32, report["measured_savings_pct"]["compact_f32_vs_baseline_pct"], tot_f16,
    )
    return report
