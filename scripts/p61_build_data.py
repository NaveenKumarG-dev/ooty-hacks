"""Build leakage-safe, native 300 m exposure-aware PyroStack dataset for Phase 6.1 PREVENT.

Cohorts (CONUS only; 2024 is STRICTLY LOCKED and refused):
- 2019: Training & spatial block CV pool (from datasets/PyroStack/fires_2019/cubes/)
- 2023: Development evaluation cohort (previously inspected in earlier phases)
- 2014: Fresh temporal evaluation cohort (from local artifacts/phase5/2014.zip;
        flags the 71 incidents touched in Phase 5 REACT expanded.csv)

All features are strictly issue-time (`t0`), with deaccumulated precipitation over
strictly prior hours `[feds0-23 .. feds0]`. No future weather, no `farea`-derived
inputs, and no cube-position inputs enter any feature column.
"""

from __future__ import annotations

import io
import json
import re
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import fireline.data  # noqa: F401  (configures bundled PROJ_LIB on Windows)
import numpy as np
import pandas as pd
import rasterio
from rasterio.io import MemoryFile
from scipy.ndimage import distance_transform_edt

from fireline.data.discovery import match_veg_fm_topo_layer
from fireline.data.feature_registry import (
    VALID_FBFM40_CODES,
    convert_units,
    deaccumulate_era5_tp,
)
from fireline.data.splits import _macro_region
from fireline.prevent.features import (
    ALL_FEATURES,
    CORE_FEATURES,
    FUEL_GROUPS,
    build_fuel_lookup_arrays,
    compute_core_features,
    masked_local_mean,
)

OUT_DATA = Path("artifacts/prevent_p61")
OUT_REPORTS = Path("reports/phase_6_1")
ZIP_2014 = Path("artifacts/phase5/2014.zip")

FUEL_LUT = build_fuel_lookup_arrays()

VALID_RANGES: dict[str, tuple[float, float]] = {
    "elev": (-500.0, 9000.0),
    "slpd": (0.0, 89.99),
    "asp": (-1.0, 360.0),
    "cc": (0.0, 100.0),
    "ch": (0.0, 150.0),
    "cbh": (0.0, 100.0),
    "cbd": (0.0, 5.0),
    "t2m": (-60.0, 65.0),
    "d2m": (-70.0, 45.0),
    "sp": (500.0, 1100.0),
    "tp": (0.0, 500.0),
    "ws": (0.0, 80.0),
    "wd": (0.0, 360.0),
    "m1": (0.0, 100.0),
    "m10": (0.0, 100.0),
    "m100": (0.0, 100.0),
    "lh": (0.0, 400.0),
    "lw": (0.0, 400.0),
}


def _assert_not_2024(event_id: str, year: int) -> None:
    if int(year) == 2024 or "2024" in event_id:
        raise ValueError(f"REFUSED: locked 2024 holdout incident {event_id} (year={year})")
    if event_id.startswith("AK"):
        raise ValueError(f"REFUSED: Alaska incident {event_id} has 100% NaN RTMA")


def _clean_range(arr: np.ndarray, key: str) -> np.ndarray:
    lo, hi = VALID_RANGES[key]
    out = arr.astype(np.float32, copy=True)
    bad = (~np.isfinite(out)) | (out < lo) | (out > hi)
    out[bad] = np.nan
    return out


def _read_masked_band(src: rasterio.DatasetReader, band_idx: int) -> np.ndarray:
    ma = src.read(band_idx, masked=True)
    arr = ma.data.astype(np.float32)
    mask = np.ma.getmaskarray(ma)
    arr[mask] = np.nan
    if src.nodata is not None and np.isfinite(src.nodata):
        arr[arr == src.nodata] = np.nan
    return arr


def _block_stats_10x(
    arr30: np.ndarray, h300: int, w300: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact 10x10 30 m -> 300 m mean, std, and valid fraction."""
    if arr30.shape != (h300 * 10, w300 * 10):
        # Fallback center-align or trim if border differs
        hh = min(arr30.shape[0] // 10, h300)
        ww = min(arr30.shape[1] // 10, w300)
        mean = np.full((h300, w300), np.nan, dtype=np.float32)
        std = np.full((h300, w300), np.nan, dtype=np.float32)
        vfrac = np.zeros((h300, w300), dtype=np.float32)
        blk = arr30[: hh * 10, : ww * 10].reshape(hh, 10, ww, 10).transpose(0, 2, 1, 3).reshape(hh, ww, 100)
        ok = np.isfinite(blk)
        cnt = ok.sum(axis=2)
        s = np.where(ok, blk, 0.0).sum(axis=2)
        m = np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan)
        sq = np.where(ok, (blk - np.nan_to_num(m)[:, :, None]) ** 2, 0.0).sum(axis=2)
        mean[:hh, :ww] = m.astype(np.float32)
        std[:hh, :ww] = np.where(cnt > 1, np.sqrt(sq / np.maximum(cnt, 1)), 0.0).astype(np.float32)
        vfrac[:hh, :ww] = (cnt / 100.0).astype(np.float32)
        return mean, std, vfrac
    blk = arr30.reshape(h300, 10, w300, 10).transpose(0, 2, 1, 3).reshape(h300, w300, 100)
    ok = np.isfinite(blk)
    cnt = ok.sum(axis=2)
    s = np.where(ok, blk, 0.0).sum(axis=2)
    mean = np.where(cnt > 0, s / np.maximum(cnt, 1), np.nan).astype(np.float32)
    sq = np.where(ok, (blk - np.nan_to_num(mean)[:, :, None]) ** 2, 0.0).sum(axis=2)
    std = np.where(cnt > 1, np.sqrt(sq / np.maximum(cnt, 1)), 0.0).astype(np.float32)
    vfrac = (cnt / 100.0).astype(np.float32)
    return mean, std, vfrac


def _block_circular_mean_10x(
    deg30: np.ndarray, slp30: np.ndarray, h300: int, w300: int
) -> np.ndarray:
    """Circular mean aspect over 30 m pixels with slope > 0."""
    hh = min(deg30.shape[0] // 10, h300)
    ww = min(deg30.shape[1] // 10, w300)
    out = np.full((h300, w300), np.nan, dtype=np.float32)
    a = deg30[: hh * 10, : ww * 10].reshape(hh, 10, ww, 10).transpose(0, 2, 1, 3).reshape(hh, ww, 100)
    s = slp30[: hh * 10, : ww * 10].reshape(hh, 10, ww, 10).transpose(0, 2, 1, 3).reshape(hh, ww, 100)
    ok = np.isfinite(a) & (a >= 0.0) & (a <= 360.0) & np.isfinite(s) & (s > 0.0)
    rad = np.deg2rad(np.where(ok, a, 0.0))
    msin = np.where(ok, np.sin(rad), 0.0).sum(axis=2)
    mcos = np.where(ok, np.cos(rad), 0.0).sum(axis=2)
    cnt = ok.sum(axis=2)
    ang = (np.rad2deg(np.arctan2(msin, mcos)) + 360.0) % 360.0
    out[:hh, :ww] = np.where((cnt > 0) & (np.hypot(msin, mcos) > 1e-6), ang, np.nan).astype(np.float32)
    return out


def _block_fuel_agg_10x(
    fbfm30: np.ndarray, h300: int, w300: int
) -> dict[str, np.ndarray]:
    """Exact 30 m -> 300 m FBFM40 majority code + fuel group fractions."""
    hh = min(fbfm30.shape[0] // 10, h300)
    ww = min(fbfm30.shape[1] // 10, w300)
    blk = fbfm30[: hh * 10, : ww * 10].reshape(hh, 10, ww, 10).transpose(0, 2, 1, 3).reshape(hh, ww, 100)
    codes = np.where(np.isfinite(blk) & (blk >= 0) & (blk <= 255), np.rint(blk), 0).astype(np.int32)
    known = FUEL_LUT["is_known"][codes] > 0.5
    burn = FUEL_LUT["is_burnable"][codes] > 0.5
    kcnt = known.sum(axis=2)

    frac_burn = np.full((h300, w300), np.nan, dtype=np.float32)
    frac_burn[:hh, :ww] = np.where(kcnt > 0, burn.sum(axis=2) / np.maximum(kcnt, 1), np.nan).astype(np.float32)
    frac_nb = np.where(np.isfinite(frac_burn), 1.0 - frac_burn, np.nan).astype(np.float32)

    gid = FUEL_LUT["group_id"][codes]
    out: dict[str, np.ndarray] = {
        "frac_burnable": frac_burn,
        "frac_nb": frac_nb,
    }
    for gi, gname in enumerate(FUEL_GROUPS):
        arr = np.full((h300, w300), np.nan, dtype=np.float32)
        arr[:hh, :ww] = np.where(kcnt > 0, (gid == gi).sum(axis=2) / np.maximum(kcnt, 1), np.nan).astype(np.float32)
        out[f"frac_{gname}"] = arr

    # Majority valid known code (preferring burnable tie-breaker only if strictly equal count? No, pure mode!)
    maj = np.full((h300, w300), np.nan, dtype=np.float32)
    # Fast vectorized mode across unique valid codes present in the cube
    u_codes = [int(c) for c in np.unique(codes[:hh, :ww]) if c in VALID_FBFM40_CODES]
    if u_codes:
        best_cnt = np.zeros((hh, ww), dtype=np.int16)
        best_code = np.full((hh, ww), -1, dtype=np.int32)
        for c in u_codes:
            ccnt = (codes == c).sum(axis=2).astype(np.int16)
            take = ccnt > best_cnt
            best_cnt = np.where(take, ccnt, best_cnt)
            best_code = np.where(take, c, best_code)
        maj[:hh, :ww] = np.where(best_code >= 0, best_code, np.nan).astype(np.float32)
    out["fbfm40_majority"] = maj
    return out


def _upsample_600_to_300(arr600: np.ndarray, h300: int, w300: int, nearest: bool = False) -> np.ndarray:
    """Exact 2x2 upsampling from 600 m RTMA to 300 m FEDS grid."""
    if arr600.shape[0] * 2 == h300 and arr600.shape[1] * 2 == w300:
        if nearest:
            return np.repeat(np.repeat(arr600, 2, axis=0), 2, axis=1).astype(np.float32)
        return np.repeat(np.repeat(arr600, 2, axis=0), 2, axis=1).astype(np.float32)
    # Safe nearest-neighbor index fallback if odd border
    ri = np.clip((np.arange(h300) * arr600.shape[0]) // h300, 0, arr600.shape[0] - 1)
    ci = np.clip((np.arange(w300) * arr600.shape[1]) // w300, 0, arr600.shape[1] - 1)
    return arr600[np.ix_(ri, ci)].astype(np.float32)


def _broadcast_9000_to_300(arr9k: np.ndarray, h300: int, w300: int) -> np.ndarray:
    if arr9k.size == 1:
        return np.full((h300, w300), float(arr9k.ravel()[0]), dtype=np.float32)
    ri = np.clip((np.arange(h300) * arr9k.shape[0]) // h300, 0, arr9k.shape[0] - 1)
    ci = np.clip((np.arange(w300) * arr9k.shape[1]) // w300, 0, arr9k.shape[1] - 1)
    return arr9k[np.ix_(ri, ci)].astype(np.float32)


def _map_layer_name(rel_path: str) -> str | None:
    parts = rel_path.replace("\\", "/").split("/")
    if len(parts) < 2:
        return None
    subdir, fname = parts[-2], parts[-1]
    if not fname.lower().endswith((".tif", ".tiff")):
        return None
    if subdir == "veg_fm_topo":
        return match_veg_fm_topo_layer(fname)
    stem = Path(fname).stem.lower()
    if stem in {"farea", "fline", "nfp", "frp", "t2m", "d2m", "sp", "tp", "ws", "wd", "m1", "m10", "m100", "lh", "lw", "cbd", "cbh", "cc", "ch"}:
        return stem
    return None


def _process_incident_arrays(
    event_id: str,
    year: int,
    incid_type: str,
    source_kind: str,
    fire_times_bytes: bytes,
    read_tif: Any,
    layer_keys: set[str],
    meta_extra: dict[str, Any],
) -> tuple[dict[str, np.ndarray] | None, dict[str, Any]]:
    _assert_not_2024(event_id, year)
    required = {"farea", "elev", "slpd", "asp", "fbfm40", "ws", "wd", "m1", "m10", "m100", "lh", "lw", "t2m", "d2m", "sp", "tp"}
    missing = sorted(required - layer_keys)
    if missing:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": f"missing:{','.join(missing)}"}

    ft = pd.read_csv(io.BytesIO(fire_times_bytes))
    if "time" not in ft.columns or "feds" not in ft.columns:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "bad_fire_times"}
    ts = pd.to_datetime(ft["time"], utc=True)
    feds_mask = ft["feds"].astype(bool).values
    feds_indices = np.flatnonzero(feds_mask)
    if len(feds_indices) == 0:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "no_feds_steps"}
    i0 = int(feds_indices[0])
    t0 = ts.iloc[i0]
    doy = int(t0.dayofyear)
    month = int(t0.month)
    # 1-based band indices for rasterio
    b0 = i0 + 1
    b_start = max(1, b0 - 24)  # include 1 extra hour for ERA5 tp deaccumulation if needed

    # Read fire_spread/farea
    farea_all, farea_valid_all, farea_meta = read_tif("farea", None)
    if farea_all.ndim != 3:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "farea_ndim"}
    if farea_all.shape[0] != len(feds_indices):
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "farea_band_mismatch"}
    t_feds, h300, w300 = farea_all.shape
    if farea_meta["epsg"] != 5070 or abs(farea_meta["res_x"] - 300.0) > 1.0 or abs(farea_meta["res_y"] - 300.0) > 1.0:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "unexpected_farea_grid"}

    # Check consecutive regular 12h intervals starting at t0
    feds_ts = ts.iloc[feds_indices]
    diffs_h = feds_ts.diff().dt.total_seconds().values[1:] / 3600.0 if t_feds > 1 else np.array([])
    has_step_12h = bool(t_feds >= 2 and abs(diffs_h[0] - 12.0) < 0.1)
    has_step_24h = bool(t_feds >= 3 and np.allclose(diffs_h[:2], 12.0, atol=0.1))
    has_step_48h = bool(t_feds >= 5 and np.allclose(diffs_h[:4], 12.0, atol=0.1))

    y_init = (farea_all[0] > 0) & farea_valid_all[0]
    if not y_init.any():
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "empty_t0"}

    # Any future burn after t0 (final cumulative excluding t0)
    if t_feds > 1:
        after_valid = farea_valid_all[1:]
        after_burn = (farea_all[1:] > 0) & after_valid
        y_final_any = after_burn.any(axis=0)
        valid_final_any = farea_valid_all[0] & after_valid.any(axis=0)
        y_final = y_final_any & (~y_init) & valid_final_any
        y_12h = ((farea_all[1] > 0) & farea_valid_all[1] & (~y_init) & farea_valid_all[0]) if has_step_12h else np.zeros((h300, w300), dtype=bool)
        y_24h = (((farea_all[1:3] > 0) & farea_valid_all[1:3]).any(axis=0) & (~y_init) & farea_valid_all[0]) if has_step_24h else np.zeros((h300, w300), dtype=bool)
        y_48h = (((farea_all[1:5] > 0) & farea_valid_all[1:5]).any(axis=0) & (~y_init) & farea_valid_all[0]) if has_step_48h else np.zeros((h300, w300), dtype=bool)
        y_any_final = (farea_all > 0).any(axis=0) & farea_valid_all.any(axis=0)
    else:
        y_final = np.zeros((h300, w300), dtype=bool)
        valid_final_any = np.zeros((h300, w300), dtype=bool)
        y_12h = np.zeros((h300, w300), dtype=bool)
        y_24h = np.zeros((h300, w300), dtype=bool)
        y_48h = np.zeros((h300, w300), dtype=bool)
        y_any_final = y_init.copy()

    # Check static raster dimensions match 30 m grid (~10x farea)
    elev30 = _clean_range(read_tif("elev", 1), "elev")
    slp30 = _clean_range(read_tif("slpd", 1), "slpd")
    asp30 = _clean_range(read_tif("asp", 1), "asp")
    fbfm30 = read_tif("fbfm40", 1)

    if abs(elev30.shape[0] - h300 * 10) > 10 or abs(elev30.shape[1] - w300 * 10) > 10:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "static_shape_mismatch"}

    elev300, elev_std_sub, _ = _block_stats_10x(elev30, h300, w300)
    slp300, slp_std_sub, _ = _block_stats_10x(slp30, h300, w300)
    asp300 = _block_circular_mean_10x(asp30, slp30, h300, w300)
    fuel_agg = _block_fuel_agg_10x(fbfm30, h300, w300)

    # Canopy structure (30 m -> 300 m)
    def _read_canopy(key: str, conv: str) -> tuple[np.ndarray, np.ndarray]:
        if key not in layer_keys:
            return np.full((h300, w300), np.nan, dtype=np.float32), np.zeros((h300, w300), dtype=np.float32)
        raw = read_tif(key, 1)
        # Filter unmarked LANDFIRE -10000 sentinel BEFORE scaling!
        raw = np.where((raw == -10000.0) | (raw == 32767.0) | (raw == -9999.0), np.nan, raw)
        val = _clean_range(convert_units(raw, conv), key)
        m, _, vf = _block_stats_10x(val, h300, w300)
        return m, vf

    cc300, _ = _read_canopy("cc", "identity")
    ch300, _ = _read_canopy("ch", "tenths_m_to_m")
    cbh300, _ = _read_canopy("cbh", "tenths_m_to_m")
    cbd300, _ = _read_canopy("cbd", "landfire_cbd_to_kg_m3")
    canopy_struct_valid = (np.isfinite(ch300) & np.isfinite(cbh300) & np.isfinite(cbd300)).astype(np.float32)

    # Roads fraction (30 m -> 300 m; present in 100% of CONUS incidents)
    if "roads" in layer_keys:
        r30 = read_tif("roads", 1)
        r_bin = np.where(np.isfinite(r30), (r30 > 0).astype(np.float32), np.nan)
        frac_roads, _, r_vf = _block_stats_10x(r_bin, h300, w300)
        roads_valid = (r_vf > 0.5).astype(np.float32)
    else:
        frac_roads = np.full((h300, w300), np.nan, dtype=np.float32)
        roads_valid = np.zeros((h300, w300), dtype=np.float32)

    # Weather at exact issue band b0 (strictly <= t0, ZERO future weather!)
    t2m = _broadcast_9000_to_300(_clean_range(convert_units(read_tif("t2m", b0), "kelvin_to_celsius"), "t2m"), h300, w300)
    d2m = _broadcast_9000_to_300(_clean_range(convert_units(read_tif("d2m", b0), "kelvin_to_celsius"), "d2m"), h300, w300)
    sp = _broadcast_9000_to_300(_clean_range(convert_units(read_tif("sp", b0), "pa_to_hpa"), "sp"), h300, w300)

    # Deaccumulated 24h precipitation strictly preceding t0: [b_start .. b0]
    tp_bands = list(range(b_start, b0 + 1))
    tp_series = np.stack([convert_units(read_tif("tp", b), "m_to_mm") for b in tp_bands], axis=0)
    tp_series = np.where(np.isfinite(tp_series) & (tp_series >= 0.0) & (tp_series <= 500.0), tp_series, np.nan)
    hours_utc = ts.iloc[b_start - 1 : b0].dt.hour.values
    inc_tp = deaccumulate_era5_tp(tp_series, hours_utc, reset_hour_utc=1)
    # Sum last 24 strictly prior hourly increments ending at t0
    last24 = inc_tp[-24:]
    valid_cnt = np.isfinite(last24).sum(axis=0)
    tp24_raw = np.where(valid_cnt >= 18, np.nansum(last24, axis=0), np.nan).astype(np.float32)
    tp24 = _broadcast_9000_to_300(tp24_raw, h300, w300)

    # RTMA 600 m -> 300 m at exact b0
    ws = _upsample_600_to_300(_clean_range(convert_units(read_tif("ws", b0), "mph_to_ms"), "ws"), h300, w300)
    wd = _upsample_600_to_300(_clean_range(read_tif("wd", b0), "wd"), h300, w300, nearest=True)
    m1 = _upsample_600_to_300(_clean_range(read_tif("m1", b0), "m1"), h300, w300)
    m10 = _upsample_600_to_300(_clean_range(read_tif("m10", b0), "m10"), h300, w300)
    m100 = _upsample_600_to_300(_clean_range(read_tif("m100", b0), "m100"), h300, w300)
    lh = _upsample_600_to_300(_clean_range(read_tif("lh", b0), "lh"), h300, w300)
    lw = _upsample_600_to_300(_clean_range(read_tif("lw", b0), "lw"), h300, w300)

    # Domain validity: requires finite RTMA weather & topography
    domain_valid = farea_valid_all[0] & np.isfinite(ws) & np.isfinite(m1) & np.isfinite(t2m) & np.isfinite(elev300) & np.isfinite(slp300)
    if domain_valid.sum() < 4:
        return None, {"event_id": event_id, "year": year, "status": "skipped", "reason": "insufficient_valid_cells"}

    core, burnable_valid, baselines = compute_core_features(
        fuel_model_40=fuel_agg["fbfm40_majority"],
        elevation_m=elev300,
        slope_deg=slp300,
        aspect_deg=asp300,
        wind_speed_ms=ws,
        wind_dir_from_deg=wd,
        dead_fm_1h_pct=m1,
        dead_fm_10h_pct=m10,
        dead_fm_100h_pct=m100,
        live_herb_fm_pct=lh,
        live_woody_fm_pct=lw,
        temperature_c=t2m,
        dewpoint_c=d2m,
        surface_pressure_hpa=sp,
        precip_24h_mm=tp24,
        canopy_cover_pct=cc300,
        day_of_year=doy,
        domain_valid_mask=domain_valid,
        resolution_m=300.0,
    )

    # Extended 30 m sub-grid context features
    fb = fuel_agg["frac_burnable"]
    fb_ok = np.isfinite(fb)
    ext: dict[str, np.ndarray] = {
        "frac_burnable": fb,
        "frac_nb": fuel_agg["frac_nb"],
        "frac_GR": fuel_agg["frac_GR"],
        "frac_GS": fuel_agg["frac_GS"],
        "frac_SH": fuel_agg["frac_SH"],
        "frac_TU": fuel_agg["frac_TU"],
        "frac_TL": fuel_agg["frac_TL"],
        "frac_SB": fuel_agg["frac_SB"],
        "frac_burnable_nb_r1": masked_local_mean(fb, fb_ok, 1),
        "frac_burnable_nb_r2": masked_local_mean(fb, fb_ok, 2),
        "frac_roads": frac_roads,
        "roads_valid": roads_valid,
        "elev_std_sub": elev_std_sub,
        "slope_std_sub": slp_std_sub,
        "canopy_height_m": ch300,
        "canopy_base_height_m": cbh300,
        "canopy_bulk_density_kg_m3": cbd300,
        "canopy_struct_valid": canopy_struct_valid,
    }
    all_feat = {**core, **ext}

    # Audit-only geometry fields (NEVER used as features!)
    dist_t0_m = (distance_transform_edt(~y_init) * 300.0).astype(np.float32)
    rr, cc = np.indices((h300, w300))
    cy, cx = (h300 - 1) / 2.0, (w300 - 1) / 2.0
    max_r = max(np.hypot(cy, cx), 1.0)
    dist_center_norm = (np.hypot(rr - cy, cc - cx) / max_r).astype(np.float32)
    dist_edge_m = (np.minimum(np.minimum(rr, h300 - 1 - rr), np.minimum(cc, w300 - 1 - cc)) * 300.0).astype(np.float32)

    state = event_id[:2]
    macro_region = _macro_region(state)
    feature_stack = np.stack([all_feat[k] for k in ALL_FEATURES], axis=0).astype(np.float32)

    payload = {
        "features": feature_stack,
        "domain_valid": domain_valid.astype(bool),
        "burnable_valid": burnable_valid.astype(bool),
        "valid_final_any": valid_final_any.astype(bool),
        "y_init": y_init.astype(bool),
        "y_12h": y_12h.astype(bool),
        "y_24h": y_24h.astype(bool),
        "y_48h": y_48h.astype(bool),
        "y_final": y_final.astype(bool),
        "y_any_final": y_any_final.astype(bool),
        "dist_to_t0_m": dist_t0_m,
        "dist_to_center_norm": dist_center_norm,
        "dist_to_edge_m": dist_edge_m,
        "base_within_grid_rank_v1": baselines["within_grid_rank_v1"],
        "base_within_grid_rank_valid": baselines["within_grid_rank_valid"],
        "base_rothermel_ros_head_ms": baselines["rothermel_ros_head_ms"],
        "base_rothermel_ir": baselines["rothermel_ir"],
        "fbfm40_majority": fuel_agg["fbfm40_majority"],
    }

    info = {
        "event_id": event_id,
        "year": year,
        "state": state,
        "macro_region": macro_region,
        "incid_type": incid_type,
        "source_kind": source_kind,
        "status": "ok",
        "reason": "",
        "t0_utc": str(t0),
        "month": month,
        "doy": doy,
        "feds0_idx": i0,
        "n_feds_steps": int(t_feds),
        "has_step_12h": has_step_12h,
        "has_step_24h": has_step_24h,
        "has_step_48h": has_step_48h,
        "h300": int(h300),
        "w300": int(w300),
        "left_m": float(farea_meta["left"]),
        "top_m": float(farea_meta["top"]),
        "center_x_m": float(farea_meta["left"] + w300 * 150.0),
        "center_y_m": float(farea_meta["top"] - h300 * 150.0),
        "n_cells": int(h300 * w300),
        "n_domain_valid": int(domain_valid.sum()),
        "n_burnable_valid": int(burnable_valid.sum()),
        "n_y_init": int(y_init.sum()),
        "n_y_init_burnable": int((y_init & burnable_valid).sum()),
        "n_y_init_nonburnable": int((y_init & domain_valid & (~burnable_valid)).sum()),
        "n_y_final": int(y_final.sum()),
        "n_y_final_burnable": int((y_final & burnable_valid).sum()),
        "n_y_final_nonburnable": int((y_final & domain_valid & (~burnable_valid)).sum()),
        "n_y_48h_burnable": int((y_48h & burnable_valid).sum()),
        "n_unburned_valid_final": int((valid_final_any & (~y_init) & burnable_valid).sum()),
        "n_tp24_valid": int(np.isfinite(tp24).sum()),
        "n_base_rank_valid": int(baselines["within_grid_rank_valid"].sum()),
        **meta_extra,
    }
    return payload, info


def _run_dir_incident(task: tuple[str, int, str, str, dict[str, Any]]) -> tuple[str, dict[str, np.ndarray] | None, dict[str, Any]]:
    event_id, year, incid_type, inc_dir_str, meta_extra = task
    inc_dir = Path(inc_dir_str)
    try:
        layer_map: dict[str, Path] = {}
        for sub in ("fire_spread", "low_res_climate", "high_res_climate", "fuel_structure", "veg_fm_topo"):
            sp = inc_dir / sub
            if not sp.is_dir():
                continue
            for p in sorted(sp.iterdir()):
                if not p.is_file() or p.name.startswith("._"):
                    continue
                k = _map_layer_name(f"{sub}/{p.name}")
                if k is not None and k not in layer_map:
                    layer_map[k] = p
        ft_bytes = (inc_dir / "fire_times.csv").read_bytes()

        def read_tif(key: str, band: int | None):
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
                with rasterio.open(layer_map[key]) as src:
                    if band is None:
                        ma = src.read(masked=True)
                        data = ma.data.astype(np.float32)
                        mask = np.ma.getmaskarray(ma)
                        data[mask] = np.nan
                        if src.nodata is not None and np.isfinite(src.nodata):
                            data[data == src.nodata] = np.nan
                        meta = {
                            "epsg": src.crs.to_epsg() if src.crs else None,
                            "res_x": abs(src.res[0]),
                            "res_y": abs(src.res[1]),
                            "left": src.bounds.left,
                            "top": src.bounds.top,
                        }
                        return data, np.isfinite(data), meta
                    return _read_masked_band(src, band)

        payload, info = _process_incident_arrays(
            event_id, year, incid_type, "local_dir", ft_bytes, read_tif, set(layer_map.keys()), meta_extra
        )
        return event_id, payload, info
    except Exception as exc:
        return event_id, None, {"event_id": event_id, "year": year, "status": "error", "reason": f"{type(exc).__name__}:{exc}"}


def _run_zip_2014_incident(task: tuple[str, int, str, dict[str, str], str, dict[str, Any]]) -> tuple[str, dict[str, np.ndarray] | None, dict[str, Any]]:
    event_id, year, incid_type, member_map, ft_member, meta_extra = task
    try:
        with zipfile.ZipFile(ZIP_2014, "r") as zf:
            ft_bytes = zf.read(ft_member)
            # Pre-read only needed tif bytes per call
            def read_tif(key: str, band: int | None):
                raw_bytes = zf.read(member_map[key])
                with MemoryFile(raw_bytes) as mem:
                    with mem.open() as src:
                        if band is None:
                            ma = src.read(masked=True)
                            data = ma.data.astype(np.float32)
                            mask = np.ma.getmaskarray(ma)
                            data[mask] = np.nan
                            if src.nodata is not None and np.isfinite(src.nodata):
                                data[data == src.nodata] = np.nan
                            meta = {
                                "epsg": src.crs.to_epsg() if src.crs else None,
                                "res_x": abs(src.res[0]),
                                "res_y": abs(src.res[1]),
                                "left": src.bounds.left,
                                "top": src.bounds.top,
                            }
                            return data, np.isfinite(data), meta
                        return _read_masked_band(src, band)

            payload, info = _process_incident_arrays(
                event_id, year, incid_type, "zip_2014", ft_bytes, read_tif, set(member_map.keys()), meta_extra
            )
            return event_id, payload, info
    except Exception as exc:
        return event_id, None, {"event_id": event_id, "year": year, "status": "error", "reason": f"{type(exc).__name__}:{exc}"}


def _save_cohort_npz(year: int, results: list[tuple[str, dict[str, np.ndarray] | None, dict[str, Any]]]) -> list[dict[str, Any]]:
    out_dir = OUT_DATA / f"cubes_{year}"
    out_dir.mkdir(parents=True, exist_ok=True)
    infos = []
    for eid, payload, info in results:
        infos.append(info)
        if payload is not None:
            np.savez_compressed(out_dir / f"{eid}.npz", **payload)
    return infos


def main() -> None:
    t_start = time.perf_counter()
    OUT_DATA.mkdir(parents=True, exist_ok=True)
    OUT_REPORTS.mkdir(parents=True, exist_ok=True)

    manifest = pd.read_csv("datasets/PyroStack/manifest.csv")
    type_map = dict(zip(manifest["Event_ID"], manifest["Incid_Type"]))

    # Load BurnMD 2019 overlaps and Phase 5 2014 touched IDs
    s2 = pd.read_csv("reports/phase_1_1/split_assignments_v2.csv")
    burnmd_ids = set(s2.loc[s2["overlaps_burnmd_2019"] == True, "event_id"].astype(str))  # noqa: E712
    exp5_path = Path("reports/phase_5/expanded.csv")
    p5_2014_ids = set(pd.read_csv(exp5_path)["event_id"].astype(str)) if exp5_path.exists() else set()
    p5_cubes_dir = Path("artifacts/phase5/cubes")
    p5_2014_extracted = set(p.name for p in p5_cubes_dir.iterdir() if p.is_dir()) if p5_cubes_dir.is_dir() else set()
    p5_2014_touched = p5_2014_ids | p5_2014_extracted

    all_infos: list[dict[str, Any]] = []

    # 1. Process local CONUS 2019 and 2023 (NEVER 2024!)
    for year in (2019, 2023):
        cubes_dir = Path(f"datasets/PyroStack/fires_{year}/cubes")
        tasks = []
        for p in sorted(cubes_dir.iterdir()):
            if not p.is_dir() or p.name.startswith("AK"):
                continue
            eid = p.name
            _assert_not_2024(eid, year)
            tasks.append((
                eid,
                year,
                str(type_map.get(eid, "Unknown")),
                str(p),
                {"overlaps_burnmd_2019": eid in burnmd_ids, "touched_phase5_react": False},
            ))
        print(f"Processing {year} CONUS: {len(tasks)} incidents ...", flush=True)
        t0 = time.perf_counter()
        with ProcessPoolExecutor(max_workers=4) as pool:
            res = list(pool.map(_run_dir_incident, tasks))
        infos = _save_cohort_npz(year, res)
        ok_n = sum(1 for r in infos if r["status"] == "ok")
        print(f"  {year} done in {time.perf_counter()-t0:.1f}s: {ok_n}/{len(tasks)} ok", flush=True)
        all_infos.extend(infos)

    # 2. Process local CONUS 2014 directly from artifacts/phase5/2014.zip
    print(f"Indexing {ZIP_2014} ...", flush=True)
    by_eid: dict[str, tuple[dict[str, str], str | None]] = {}
    with zipfile.ZipFile(ZIP_2014, "r") as zf:
        for name in zf.namelist():
            norm = name.replace("\\", "/")
            if not norm.startswith("cubes/"):
                continue
            parts = norm.split("/")
            if len(parts) < 3:
                continue
            eid = parts[1]
            if not re.fullmatch(r"[A-Z]{2}\d+2014\d{4}", eid) or eid.startswith("AK"):
                continue
            mmap, ftm = by_eid.get(eid, ({}, None))
            if parts[-1] == "fire_times.csv" and len(parts) == 3:
                ftm = norm
            elif len(parts) == 4:
                k = _map_layer_name(f"{parts[2]}/{parts[3]}")
                if k is not None and k not in mmap:
                    mmap[k] = norm
            by_eid[eid] = (mmap, ftm)

    tasks_2014 = []
    for eid in sorted(by_eid):
        mmap, ftm = by_eid[eid]
        if ftm is None:
            all_infos.append({"event_id": eid, "year": 2014, "status": "skipped", "reason": "no_fire_times"})
            continue
        _assert_not_2024(eid, 2014)
        tasks_2014.append((
            eid,
            2014,
            str(type_map.get(eid, "Unknown")),
            mmap,
            ftm,
            {"overlaps_burnmd_2019": False, "touched_phase5_react": eid in p5_2014_touched},
        ))
    print(f"Processing 2014 CONUS: {len(tasks_2014)} incidents ...", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        res14 = list(pool.map(_run_zip_2014_incident, tasks_2014))
    infos14 = _save_cohort_npz(2014, res14)
    ok14 = sum(1 for r in infos14 if r["status"] == "ok")
    print(f"  2014 done in {time.perf_counter()-t0:.1f}s: {ok14}/{len(tasks_2014)} ok", flush=True)
    all_infos.extend(infos14)

    df = pd.DataFrame(all_infos)
    df.to_csv(OUT_REPORTS / "cube_inventory.csv", index=False)

    meta = {
        "core_features": list(CORE_FEATURES),
        "all_features": list(ALL_FEATURES),
        "n_core_features": len(CORE_FEATURES),
        "n_all_features": len(ALL_FEATURES),
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "counts_by_year_status": df.groupby(["year", "status"]).size().to_dict() if len(df) else {},
        "locked_2024_accessed": False,
    }
    # Convert tuple keys for JSON
    meta["counts_by_year_status"] = {f"{y}_{s}": int(v) for (y, s), v in meta["counts_by_year_status"].items()}
    (OUT_DATA / "feature_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    ok_df = df[df["status"] == "ok"]
    print("\n=== Summary (status == ok) ===")
    print(ok_df.groupby(["year", "incid_type"]).size().unstack(fill_value=0))
    print("\nSkipped/Error reasons:")
    bad_df = df[df["status"] != "ok"]
    if len(bad_df):
        print(bad_df.groupby(["year", "reason"]).size())
    print(f"\nTotal runtime: {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()
