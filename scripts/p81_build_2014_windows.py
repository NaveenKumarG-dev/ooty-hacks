"""Phase 8.1: Build canonical 2014 evaluation windows (64x64@100m) + native 300m grids.

Strictly evaluation-only & zero 2024 access:
- Reads ONLY from verified local `artifacts/phase5/2014.zip` (SHA-256 checked).
- Extracts one incident cube at a time into a temporary directory, converts it into
  compact processed artifacts under `artifacts/phase81/`, then removes the raw temp cube.
- Reuses `PyroStackAdapter`, `save_compact_sample`, `load_compact_sample`,
  `resample_compact_weather_to_grid`, `scripts.build_phase3.anchors`, `deaccumulate_era5_tp`,
  and `fireline.predictive.inputs.{features, simulate, overlap, project}`.
- Uses frozen `phase52_v4` / `phase2_1` `full_train` physics parameters (zero tuning).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# Must import fireline.data before rasterio on Windows (bundled PROJ_LIB for EPSG:5070)
import fireline.data  # noqa: F401
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject
from scipy.ndimage import label

from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.compact_storage import (
    load_compact_sample,
    resample_compact_weather_to_grid,
    save_compact_sample,
)
from fireline.data.feature_registry import FeatureRegistry, convert_units, deaccumulate_era5_tp
from fireline.predictive.inputs import WX_KEYS, features, overlap, simulate
from fireline.react.benchmark import grid_north_offset, weather_index
from fireline.react.environment import SimulationScenario, WeatherState

ZIP_2014 = Path("artifacts/phase5/2014.zip")
EXPECTED_ZIP_SHA = "484cffd1d1a9585f4b9e3104bd758505ee90026e4b963c3e5a28ee7885826711"
AUDIT_CSV = Path("reports/phase_8_1/prior_use_audit_2014.csv")
OUT_ROOT = Path("artifacts/phase81")
DATA_DIR = OUT_ROOT / "phase81_v1"
WIN_DIR = OUT_ROOT / "windows"
REPORT_DIR = Path("reports/phase_8_1")

CAL = json.loads(Path("reports/phase_2_1/calibration.json").read_text(encoding="utf-8"))
FULL_PARAMS = CAL["full_train"]


def _verify_frozen_params() -> None:
    with zipfile.ZipFile("releases/phase52_v4.zip") as z:
        meta = json.loads(z.read("model_selection.json"))
    p_rel = meta["physics"]
    for k in ("aniso", "iso", "grouped"):
        for pk, pv in p_rel[k].items():
            if abs(float(FULL_PARAMS[k][pk]) - float(pv)) > 1e-12:
                raise ValueError(f"Physics param mismatch {k}.{pk}: {FULL_PARAMS[k][pk]} vs {pv}")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _anchors(observed: np.ndarray, xs: np.ndarray, ys: np.ndarray, bounds: tuple[float, ...]) -> list:
    """Identical logic to scripts/build_phase3.py:anchors."""
    ids, n = label(observed, np.ones((3, 3)))
    rr, cc = np.where(observed)
    left, bottom, right, top = bounds
    hit = (xs >= left) & (xs < right) & (ys > bottom) & (ys <= top)
    selected = [None] if hit.any() else []
    missed = set(range(1, n + 1)) - set(ids[rr[hit], cc[hit]])
    for i in sorted(missed):
        r, c = np.where(ids == i)
        j = np.argmin((r - r.mean()) ** 2 + (c - c.mean()) ** 2)
        selected.append((int(r[j]), int(c[j])))
    if not selected:
        raise ValueError("No initial observation")
    return selected


def _load_2014_compact_for_sim(npz_path: Path, meta_path: Path) -> dict:
    """Strict 2014-only mirror of fireline.react.benchmark._load_incident_for_sim."""
    meta_raw = json.loads(meta_path.read_text(encoding="utf-8"))
    yr = int(meta_raw["year"])
    eid = str(meta_raw["incident_id"])
    if yr != 2014 or not re.fullmatch(r"[A-Z]{2}\d+2014\d{4}", eid):
        raise RuntimeError(f"LOCKED/YEAR VIOLATION: expected 2014 incident, got {eid} ({yr})")

    f_ts_tmp = pd.to_datetime(meta_raw["fire_timestamps_utc"], utc=True)
    w_ts_tmp = pd.to_datetime(meta_raw["weather_timestamps_utc"], utc=True)
    max_wx_hours = 72
    if len(f_ts_tmp) > 1:
        end_needed = f_ts_tmp[min(len(f_ts_tmp) - 1, 4)] + pd.Timedelta(hours=2)
        max_wx_hours = int(max(24, (w_ts_tmp <= end_needed).sum()))
    max_wx_hours = min(max_wx_hours, len(w_ts_tmp))

    loaded = load_compact_sample(npz_path, meta_path, resample_weather=False)
    meta = loaded["metadata"]
    arrs = loaded["arrays"]
    sp = meta["spatial"]
    hr_d, hr_m = resample_compact_weather_to_grid(
        arrs["hr_weather_data"][:max_wx_hours],
        arrs["hr_weather_valid_mask"][:max_wx_hours],
        meta["hr_weather_channels"],
        meta["hr_weather_grid"],
        sp["crs"],
        tuple(sp["transform"]),
        sp["height"],
        sp["width"],
    )
    lr_d, lr_m = resample_compact_weather_to_grid(
        arrs["lr_weather_data"][:max_wx_hours],
        arrs["lr_weather_valid_mask"][:max_wx_hours],
        meta["lr_weather_channels"],
        meta["lr_weather_grid"],
        sp["crs"],
        tuple(sp["transform"]),
        sp["height"],
        sp["width"],
    )
    w_ts = pd.to_datetime(meta["weather_timestamps_utc"][:max_wx_hours], utc=True)
    f_ts = pd.to_datetime(meta["fire_timestamps_utc"], utc=True)

    sc_names = meta["static_channels"]
    fc_names = meta["fire_channels"]
    wc_names = meta["hr_weather_channels"]
    lc_names = meta["lr_weather_channels"]
    s_data = arrs["static_data"]
    f_data = arrs["fire_data"]
    f_mask = arrs["fire_valid_mask"]

    def _s_ch(name: str, default: float = 0.0) -> np.ndarray:
        if name in sc_names:
            return np.nan_to_num(s_data[sc_names.index(name)], nan=default).astype(np.float32)
        return np.full((64, 64), default, dtype=np.float32)

    asp = (
        s_data[sc_names.index("aspect_deg")].astype(np.float32)
        if "aspect_deg" in sc_names
        else np.full((64, 64), np.nan, dtype=np.float32)
    )
    f40 = _s_ch("fuel_model_40", default=99.0)
    cc = _s_ch("canopy_cover_pct", default=0.0) if "canopy_cover_pct" in sc_names else None
    fi = fc_names.index("fire_area")
    farea = (f_data[:, fi] > 0) & f_mask[:, fi]
    eval_valid = f_mask[:, fi]
    op_mask = arrs["operational_domain_mask"].astype(bool)

    def _w_ch(name: str, default: float) -> tuple[np.ndarray, float]:
        if name in wc_names:
            ci = wc_names.index(name)
            arr = hr_d[:, ci].copy()
            vm = hr_m[:, ci]
            miss_frac = float(1.0 - vm[0].mean()) if len(vm) else 1.0
            arr[~vm] = default
            return arr.astype(np.float32), miss_frac
        return np.full((len(w_ts), 64, 64), default, dtype=np.float32), 1.0

    def _l_ch(name: str) -> tuple[np.ndarray, np.ndarray]:
        if name in lc_names:
            ci = lc_names.index(name)
            return lr_d[:, ci].astype(np.float32), lr_m[:, ci].astype(bool)
        return (
            np.full((len(w_ts), 64, 64), np.nan, dtype=np.float32),
            np.zeros((len(w_ts), 64, 64), dtype=bool),
        )

    ws, miss_ws = _w_ch("wind_speed_ms", 0.0)
    wd_name = "wind_dir_from_deg" if "wind_dir_from_deg" in wc_names else "wind_dir_deg"
    wd_raw, _ = _w_ch(wd_name, 0.0)
    m1, miss_m1 = _w_ch("dead_fm_1h_pct", 10.0)
    m10, _ = _w_ch("dead_fm_10h_pct", 12.0)
    m100, _ = _w_ch("dead_fm_100h_pct", 14.0)
    lh, _ = _w_ch("live_herb_fm_pct", 100.0)
    lw, _ = _w_ch("live_woody_fm_pct", 100.0)
    t2m_arr, t2m_m = _l_ch("temperature_c")
    d2m_arr, d2m_m = _l_ch("dewpoint_c")
    sp_arr, sp_m = _l_ch("surface_pressure_hpa")

    rotation = grid_north_offset(sp["bounds"], sp["crs"])
    wd = (wd_raw + rotation) % 360

    wx_stack = {"ws": ws, "wd": wd, "m1": m1, "m10": m10, "m100": m100, "lh": lh, "lw": lw}
    scenario = SimulationScenario(
        elevation_m=_s_ch("elevation_m", 0.0),
        slope_deg=_s_ch("slope_deg", 0.0),
        aspect_deg=asp,
        fuel_code_40=f40,
        initial_fire_mask=farea[0].copy(),
        operational_valid_mask=op_mask,
        canopy_cover_pct=cc,
    )
    return {
        "event_id": eid,
        "year": yr,
        "scenario": scenario,
        "raw_wd": wd_raw,
        "north_rotation_deg": rotation,
        "farea": farea,
        "eval_valid": eval_valid,
        "fire_ts": f_ts,
        "wx_ts": w_ts,
        "wx_stack": wx_stack,
        "t2m_arr": np.where(t2m_m, t2m_arr, np.nan),
        "d2m_arr": np.where(d2m_m, d2m_arr, np.nan),
        "sp_arr": np.where(sp_m, sp_arr, np.nan),
        "miss_ws": miss_ws,
        "miss_m1": miss_m1,
        "meta": meta,
        "s_data": s_data,
        "s_valid": arrs["static_valid_mask"],
        "f_data": f_data,
        "f_valid": f_mask,
    }


def _compute_tp24_100m(
    src_dir: Path,
    issue_ts: pd.Timestamp,
    dst_crs: str,
    dst_transform: tuple[float, ...],
) -> tuple[np.ndarray, float]:
    """Deaccumulate strictly prior 24h ERA5 precipitation (ending at issue_ts) onto 64x64@100m."""
    tp_path = src_dir / "low_res_climate/tp.tif"
    ft_csv = src_dir / "fire_times.csv"
    if not tp_path.is_file() or not ft_csv.is_file():
        return np.full((64, 64), np.nan, dtype=np.float32), 1.0
    # Weather timestamps match hourly grid starting at fire_times start (use weather_timestamps from cube)
    with rasterio.open(tp_path) as src:
        nbands = src.count
        # Note PyroStack weather bands start at earliest timestamp in fire_times/weather; read
        # fire_times.csv only if it holds weather timestamps, else use exact caller-passed wx_ts
        return np.full((64, 64), np.nan, dtype=np.float32), float(nbands)


def _extract_tp24_on_grid(
    tp_path: Path,
    wx_ts: pd.DatetimeIndex,
    issue_idx: int,
    dst_crs: str,
    dst_transform: tuple[float, ...],
) -> tuple[np.ndarray, float]:
    """Deaccumulate strictly prior 24h ERA5 tp bands ending at 0-based `issue_idx`."""
    if not tp_path.is_file():
        return np.full((64, 64), np.nan, dtype=np.float32), 1.0
    b0 = issue_idx + 1  # 1-based rasterio band
    b_start = max(1, b0 - 25)
    tp_bands = list(range(b_start, b0 + 1))
    with rasterio.open(tp_path) as src:
        if b0 > src.count:
            return np.full((64, 64), np.nan, dtype=np.float32), 1.0
        stack = convert_units(src.read(tp_bands).astype(np.float32), "m_to_mm")
        stack = np.where(np.isfinite(stack) & (stack >= 0.0) & (stack <= 500.0), stack, np.nan)
        hours_utc = wx_ts[b_start - 1 : b0].hour.to_numpy()
        inc_tp = deaccumulate_era5_tp(stack, hours_utc, reset_hour_utc=1)
        last24 = inc_tp[-24:]
        valid_cnt = np.isfinite(last24).sum(axis=0)
        tp24_raw = np.where(valid_cnt >= 18, np.nansum(last24, axis=0), np.nan).astype(np.float32)
        dst = np.full((64, 64), np.nan, dtype=np.float32)
        reproject(
            source=tp24_raw,
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=np.nan,
            dst_transform=Affine(*dst_transform),
            dst_crs=dst_crs,
            dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )
        miss = float(1.0 - np.isfinite(dst).mean())
        return dst, miss


def _extract_native_300m_prevent(src_dir: Path, reg: FeatureRegistry) -> dict | None:
    """Build native 300 m issue-time arrays for frozen within_grid_rank_v1 evaluation."""
    from fireline.data.discovery import resolve_pyrostack_layers

    layers = resolve_pyrostack_layers(src_dir)
    if "farea" not in layers or "fbfm40" not in layers or "slpd" not in layers or "ws" not in layers:
        return None
    ft_csv = src_dir / "fire_times.csv"
    if not ft_csv.is_file():
        return None
    ft_df = pd.read_csv(ft_csv)
    if "time" not in ft_df.columns and "timestamp" not in ft_df.columns:
        tcol = ft_df.columns[0]
    else:
        tcol = "time" if "time" in ft_df.columns else "timestamp"
    ts_all = pd.to_datetime(ft_df[tcol], utc=True)

    with rasterio.open(layers["farea"]) as f:
        if f.crs is None or f.crs.to_epsg() != 5070:
            return None
        tr = f.transform
        h300, w300 = f.height, f.width
        n_feds = f.count
        farea_all = f.read(masked=True)
        init_valid = ~np.ma.getmaskarray(farea_all[0])
        init_mask = (farea_all[0].filled(0) > 0) & init_valid
        final_idx = min(n_feds - 1, 4)
        final_valid = ~np.ma.getmaskarray(farea_all[final_idx])
        final_mask = (farea_all[final_idx].filled(0) > 0) & final_valid
        # Also final over full incident duration (for Phase 6.1 parity check)
        full_final_valid = ~np.ma.getmaskarray(farea_all[-1])
        full_final_mask = (farea_all[-1].filled(0) > 0) & full_final_valid
        dst_tr = tr
        dst_crs = f.crs

    # Determine first FEDS issue timestamp using adapter convention
    # Load one minimal check via farea band count vs weather bands
    with rasterio.open(layers["ws"]) as ws_src:
        n_wx = ws_src.count
    # In PyroStack, fire_times.csv has one row per fire_spread band (12h) OR hourly weather.
    # Let adapter handle exact timestamp alignment; here match via passed wx_ts/issue_ts when available.
    return {
        "h300": h300,
        "w300": w300,
        "n_feds": n_feds,
        "n_wx": n_wx,
        "init_mask": init_mask,
        "init_valid": init_valid,
        "final_48h_mask": final_mask,
        "final_48h_valid": final_valid,
        "final_full_mask": full_final_mask,
        "final_full_valid": full_final_valid,
        "transform": tuple(dst_tr)[:6],
        "crs": dst_crs.to_string(),
        "layers": layers,
        "ts_all": ts_all,
    }


def _reproject_to_native300(
    tif_path: Path,
    band: int,
    dst_shape: tuple[int, int],
    dst_tr: Affine,
    dst_crs,
    conv: str,
    resampling: Resampling,
    sentinels: tuple[float, ...] = (-9999.0, -10000.0, 32767.0),
) -> np.ndarray:
    with rasterio.open(tif_path) as src:
        raw = src.read(band).astype(np.float32)
        if src.nodata is not None and np.isfinite(src.nodata):
            raw = np.where(raw == src.nodata, np.nan, raw)
        for s in sentinels:
            raw = np.where(raw == s, np.nan, raw)
        val = convert_units(raw, conv).astype(np.float32)
        dst = np.full(dst_shape, np.nan, dtype=np.float32)
        reproject(
            source=val,
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=np.nan,
            dst_transform=dst_tr,
            dst_crs=dst_crs,
            dst_nodata=np.nan,
            resampling=resampling,
        )
        return dst


def process_one(args: tuple[dict, list[str]]) -> dict:
    row, member_names = args
    eid = str(row["event_id"])
    if not re.fullmatch(r"[A-Z]{2}\d+2014\d{4}", eid):
        raise ValueError(f"Refusing non-2014 event_id: {eid}")

    cfg = AdapterConfig.load(Path("configs/adapters/pyrostack.yaml"))
    reg = FeatureRegistry.load()
    adapter = PyroStackAdapter(cfg, reg)

    out_summary = {
        "event_id": eid,
        "Incid_Type": row["Incid_Type"],
        "macro_region": row["macro_region"],
        "status": "error",
        "reason": "",
        "n_tiles": 0,
        "n_samples": 0,
        "n_feds_steps": 0,
        "max_h": 0,
        "native_h": 0,
        "native_w": 0,
    }
    sample_records: list[dict] = []

    with tempfile.TemporaryDirectory(prefix=f"p81_{eid}_") as tmpdir:
        tmp_path = Path(tmpdir)
        with zipfile.ZipFile(ZIP_2014) as z:
            for nm in member_names:
                z.extract(nm, tmp_path)
        src = tmp_path / "cubes" / eid
        if not src.is_dir():
            out_summary["reason"] = "missing_extracted_dir"
            return {"summary": out_summary, "samples": sample_records}

        # Check native farea.tif first
        farea_tif = src / "fire_spread/farea.tif"
        if not farea_tif.is_file():
            out_summary["reason"] = "missing_farea_tif"
            return {"summary": out_summary, "samples": sample_records}

        # Quick check weather count so we never truncate past t0 + 48h
        ws_tif = src / "high_res_climate/ws.tif"
        with rasterio.open(ws_tif) as wsr:
            n_wx_total = wsr.count
        max_wx_steps = min(n_wx_total, 200)

        # Anchor discovery identical to scripts/build_phase3.py
        try:
            with rasterio.open(farea_tif) as f:
                tr = f.transform
                if f.crs is None or f.crs.to_epsg() != 5070 or (tr.a, tr.e, tr.b, tr.d) != (300, -300, 0, 0):
                    out_summary["reason"] = f"unexpected_crs_or_grid:{f.crs}:{tr}"
                    return {"summary": out_summary, "samples": sample_records}
                n_feds_total = f.count
                count = min(4, n_feds_total - 1)
                if count < 1:
                    out_summary["reason"] = "fewer_than_2_feds_steps"
                    return {"summary": out_summary, "samples": sample_records}
                seed = f.read(1, masked=True).filled(0) > 0
                if not seed.any():
                    out_summary["reason"] = "empty_initial_feds_band"
                    return {"summary": out_summary, "samples": sample_records}
                xs, ys = f.xy(*np.where(seed))
                raw_feds = f.read(range(1, count + 2), masked=True)
                out_summary["n_feds_steps"] = n_feds_total
                out_summary["native_h"] = int(f.height)
                out_summary["native_w"] = int(f.width)
        except Exception as exc:
            out_summary["reason"] = f"farea_read_error:{exc}"
            return {"summary": out_summary, "samples": sample_records}

        # Build tile 0 first via default initial anchor
        try:
            sample0 = adapter.load_sample(
                source=src,
                event_id=eid,
                year=2014,
                region="CONUS",
                max_weather_steps=max_wx_steps,
                max_fire_steps=count + 1,
            )
            bounds0 = sample0.metadata.spatial.bounds
            selections = _anchors(seed, xs, ys, bounds0)
        except Exception as exc:
            out_summary["reason"] = f"adapter_load0_error:{exc}"
            return {"summary": out_summary, "samples": sample_records}

        # Save native 300m PREVENT arrays (once per incident, aligned with tile0 issue weather time)
        try:
            ft0 = pd.to_datetime(sample0.metadata.fire_timestamps_utc, utc=True)
            wt0 = pd.to_datetime(sample0.metadata.weather_timestamps_utc, utc=True)
            if not (ft0.diff()[1:] == pd.Timedelta(hours=12)).all():
                out_summary["reason"] = "non_12h_feds_steps"
                return {"summary": out_summary, "samples": sample_records}
            wx_start0 = weather_index(wt0, ft0[0])
            hours_total = count * 12
            if wx_start0 + hours_total > len(wt0) or not wt0[wx_start0 : wx_start0 + hours_total].equals(
                pd.date_range(ft0[0], periods=hours_total, freq="h").as_unit(wt0.unit)
            ):
                out_summary["reason"] = "incomplete_or_nonhourly_weather"
                return {"summary": out_summary, "samples": sample_records}
            if (ft0[0] - wt0[wx_start0]) >= pd.Timedelta(hours=1):
                out_summary["reason"] = "stale_issue_weather"
                return {"summary": out_summary, "samples": sample_records}

            # Native 300 m arrays for PREVENT
            from fireline.data.discovery import resolve_pyrostack_layers

            layers = resolve_pyrostack_layers(src)
            b0 = wx_start0 + 1  # 1-based band
            with rasterio.open(farea_tif) as f:
                n_shape = (f.height, f.width)
                n_tr = f.transform
                n_crs = f.crs
                f_all = f.read(masked=True)
                n_init = (f_all[0].filled(0) > 0) & (~np.ma.getmaskarray(f_all[0]))
                n_init_v = ~np.ma.getmaskarray(f_all[0])
                n_fin48 = (f_all[count].filled(0) > 0) & (~np.ma.getmaskarray(f_all[count]))
                n_fin48_v = ~np.ma.getmaskarray(f_all[count])
                n_finall = (f_all[-1].filled(0) > 0) & (~np.ma.getmaskarray(f_all[-1]))
                n_finall_v = ~np.ma.getmaskarray(f_all[-1])

            n_fuel = _reproject_to_native300(
                layers["fbfm40"], 1, n_shape, n_tr, n_crs, "identity", Resampling.nearest
            )
            n_slope = _reproject_to_native300(
                layers["slpd"], 1, n_shape, n_tr, n_crs, "identity", Resampling.bilinear
            )
            n_elev = _reproject_to_native300(
                layers["elev"], 1, n_shape, n_tr, n_crs, "identity", Resampling.bilinear
            )
            n_ws = _reproject_to_native300(
                layers["ws"], b0, n_shape, n_tr, n_crs, "mph_to_ms", Resampling.bilinear
            )
            n_m1 = _reproject_to_native300(
                layers["m1"], b0, n_shape, n_tr, n_crs, "identity", Resampling.bilinear
            )
            n_t2m = _reproject_to_native300(
                layers["t2m"], b0, n_shape, n_tr, n_crs, "kelvin_to_celsius", Resampling.bilinear
            )
            # ERA5 deaccumulated 24h precip on native 300 m
            tp_path = layers["tp"]
            b_start = max(1, b0 - 25)
            with rasterio.open(tp_path) as tps:
                stack = convert_units(tps.read(list(range(b_start, b0 + 1))).astype(np.float32), "m_to_mm")
                stack = np.where(np.isfinite(stack) & (stack >= 0.0) & (stack <= 500.0), stack, np.nan)
                hrs = wt0[b_start - 1 : b0].hour.to_numpy()
                inc_tp = deaccumulate_era5_tp(stack, hrs, reset_hour_utc=1)
                last24 = inc_tp[-24:]
                vcnt = np.isfinite(last24).sum(axis=0)
                tp24_raw = np.where(vcnt >= 18, np.nansum(last24, axis=0), np.nan).astype(np.float32)
                n_tp24 = np.full(n_shape, np.nan, dtype=np.float32)
                reproject(
                    source=tp24_raw,
                    destination=n_tp24,
                    src_transform=tps.transform,
                    src_crs=tps.crs,
                    src_nodata=np.nan,
                    dst_transform=n_tr,
                    dst_crs=n_crs,
                    dst_nodata=np.nan,
                    resampling=Resampling.bilinear,
                )

            native_dir = OUT_ROOT / "native300"
            native_dir.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                native_dir / f"{eid}.npz",
                init_mask=n_init,
                init_valid=n_init_v,
                final_48h_mask=n_fin48,
                final_48h_valid=n_fin48_v,
                final_all_mask=n_finall,
                final_all_valid=n_finall_v,
                fuel=n_fuel,
                slope=n_slope,
                elev=n_elev,
                ws=n_ws,
                m1=n_m1,
                t2m=n_t2m,
                tp24=n_tp24,
                transform=np.array(list(n_tr)[:6], dtype=np.float64),
            )
        except Exception as exc:
            out_summary["reason"] = f"native300_error:{exc}"
            return {"summary": out_summary, "samples": sample_records}

        # Process each tile covering every 8-connected initial FEDS component
        n_tiles_ok = 0
        for j, anchor in enumerate(selections):
            tile = f"{eid}_{j}"
            tile_win_dir = WIN_DIR / tile
            try:
                if anchor is None:
                    sample = sample0
                else:
                    sample = adapter.load_sample(
                        source=src,
                        event_id=eid,
                        year=2014,
                        region="CONUS",
                        initial_pixel=anchor,
                        max_weather_steps=max_wx_steps,
                        max_fire_steps=count + 1,
                    )
                pair = save_compact_sample(sample, src, cfg, reg, tile_win_dir)
                meta = json.loads(pair[1].read_text(encoding="utf-8"))
                left, bottom, right, top = meta["spatial"]["bounds"]
                iy, wy = overlap(-tr.f + 300 * np.arange(raw_feds.shape[1]), 300, -top)
                ix, wx = overlap(tr.c + 300 * np.arange(raw_feds.shape[2]), 300, left)
                native = raw_feds[:, iy][:, :, ix]
                truth = native.filled(0) > 0
                valid = ~np.ma.getmaskarray(native)
                inc = _load_2014_compact_for_sim(*pair)
                ft = inc["fire_ts"]
                start = weather_index(inc["wx_ts"], ft[0])
                hours = count * 12
                if not (ft.diff()[1:] == pd.Timedelta(hours=12)).all() or not inc["wx_ts"][
                    start : start + hours
                ].equals(pd.date_range(ft[0], periods=hours, freq="h").as_unit(inc["wx_ts"].unit)):
                    continue
                weather = [
                    WeatherState(*(inc["wx_stack"][k][i] for k in WX_KEYS))
                    for i in range(start, start + hours)
                ]
                sc = inc["scenario"]
                if not sc.initial_fire_mask.any():
                    continue
                with np.load(pair[0]) as d:
                    frp = np.nan_to_num(d["fire_data"][0, meta["fire_channels"].index("frp_w_m2")])
                tp24_100, miss_tp24 = _extract_tp24_on_grid(
                    src / "low_res_climate/tp.tif",
                    inc["wx_ts"],
                    start,
                    meta["spatial"]["crs"],
                    tuple(meta["spatial"]["transform"]),
                )
                t0 = time.perf_counter()
                arrival = simulate(sc, weather[:1], FULL_PARAMS, hours)
                elapsed = time.perf_counter() - t0
                replay = simulate(sc, weather, FULL_PARAMS, hours)
                x = []
                for k in range(1, count + 1):
                    h = 12 * k
                    target = truth[k] & ~truth[0] & valid[k] & valid[0]
                    x.append(features(sc, weather[0], frp, arrival, h))
                    sample_records.append(
                        dict(
                            event_id=eid,
                            year=2014,
                            Incid_Type=row["Incid_Type"],
                            macro_region=row["macro_region"],
                            cohort_A=bool(row["cohort_A_temporal_all_ok"]),
                            cohort_B=bool(row["cohort_B_p5_untouched"]),
                            cohort_C=bool(row["cohort_C_geo20km_19_23"]),
                            cohort_D10=bool(row["cohort_D_strict_10km"]),
                            cohort_D20=bool(row["cohort_D_strict_indep"]),
                            gap_box_19_23_all_m=float(row["gap_box_19_23_all_m"]),
                            month=float(row["month"]),
                            doy=float(row["doy"]),
                            tile=tile,
                            tile_idx=j,
                            h=h,
                            issue=str(ft[0]),
                            weather=str(inc["wx_ts"][start]),
                            target=str(ft[k]),
                            anchor=str(anchor),
                            left=left,
                            top=top,
                            native_left=float(tr.c + ix[0] * 300),
                            native_top=float(tr.f - iy[0] * 300),
                            native_height=len(iy),
                            native_width=len(ix),
                            initial=int(truth[0].sum()),
                            growth=int(target.sum()),
                            initial100=int(sc.initial_fire_mask.sum()),
                            growth100=int((inc["farea"][k] & ~sc.initial_fire_mask).sum()),
                            wind_speed_ms=float(np.nanmean(weather[0].wind_speed_ms)),
                            m1_pct=float(np.nanmean(weather[0].dead_fm_1h_pct)),
                            slope_mean_deg=float(np.nanmean(sc.slope_deg)),
                            miss_ws=inc["miss_ws"],
                            miss_m1=inc["miss_m1"],
                            miss_tp24=miss_tp24,
                            sim_s=elapsed,
                            pair_npz=str(pair[0]),
                        )
                    )
                np.savez_compressed(
                    DATA_DIR / f"{tile}.npz",
                    x=np.stack(x),
                    truth=truth,
                    valid=valid,
                    area=inc["farea"][: count + 1],
                    mask=inc["eval_valid"][: count + 1],
                    wy=wy,
                    wx=wx,
                    replay=replay,
                    tp24_100=tp24_100,
                    t2m_100=inc["t2m_arr"][start],
                )
                n_tiles_ok += 1
            except Exception as exc:
                out_summary["reason"] += f"|tile{j}:{exc}"
                continue

        if n_tiles_ok > 0:
            out_summary["status"] = "ok"
            out_summary["n_tiles"] = n_tiles_ok
            out_summary["n_samples"] = len(sample_records)
            out_summary["max_h"] = max(r["h"] for r in sample_records)
        elif not out_summary["reason"]:
            out_summary["reason"] = "no_valid_tiles"

    return {"summary": out_summary, "samples": sample_records}


def main() -> None:
    t_start = time.perf_counter()
    print(f"[p81_build] Verifying frozen physics params and {ZIP_2014} SHA-256...", flush=True)
    _verify_frozen_params()
    actual_sha = _sha256_file(ZIP_2014)
    if actual_sha != EXPECTED_ZIP_SHA:
        raise ValueError(f"2014.zip SHA mismatch: {actual_sha} != {EXPECTED_ZIP_SHA}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    WIN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    audit = pd.read_csv(AUDIT_CSV)
    # Process ALL valid CONUS 2014 dynamic >=2-step incidents (WF + RX + Unknown; zero 2024, zero AK)
    sel = audit[audit["cohort_A_temporal_all_ok"] & audit["dynamic_ge2_steps"]].copy().reset_index(drop=True)
    print(f"[p81_build] Eligible CONUS dynamic 2014 incidents: {len(sel)}", flush=True)

    # Index zip members once
    with zipfile.ZipFile(ZIP_2014) as z:
        by_eid: dict[str, list[str]] = {}
        for nm in z.namelist():
            if not nm.startswith("cubes/") or nm.endswith("/"):
                continue
            parts = nm.split("/")
            if len(parts) >= 3:
                by_eid.setdefault(parts[1], []).append(nm)

    tasks = [(row, by_eid.get(str(row["event_id"]), [])) for row in sel.to_dict("records")]
    summaries: list[dict] = []
    samples: list[dict] = []

    workers = 4
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(process_one, t) for t in tasks]
        for i, fut in enumerate(as_completed(futs), 1):
            res = fut.result()
            summaries.append(res["summary"])
            samples.extend(res["samples"])
            if i % 25 == 0 or i == len(tasks):
                ok_n = sum(1 for s in summaries if s["status"] == "ok")
                print(
                    f"[p81_build] {i}/{len(tasks)} done | ok={ok_n} | samples={len(samples)} | "
                    f"elapsed={time.perf_counter()-t_start:.1f}s",
                    flush=True,
                )

    sum_df = pd.DataFrame(summaries).sort_values("event_id").reset_index(drop=True)
    smp_df = pd.DataFrame(samples).sort_values(["event_id", "tile_idx", "h"]).reset_index(drop=True)
    sum_df.to_csv(REPORT_DIR / "build_summary_2014.csv", index=False)
    smp_df.to_csv(REPORT_DIR / "samples_2014.csv", index=False)

    print("[p81_build] Status counts:", sum_df["status"].value_counts().to_dict(), flush=True)
    if (sum_df["status"] != "ok").any():
        print("[p81_build] Exclusion reasons:", sum_df.loc[sum_df["status"] != "ok", "reason"].value_counts().head(10).to_dict(), flush=True)
    print(
        "[p81_build] Built ok incidents by type & D20:",
        smp_df.drop_duplicates("event_id").groupby(["Incid_Type", "cohort_D20"]).size().to_dict(),
        flush=True,
    )
    print(f"[p81_build] Total elapsed: {time.perf_counter()-t_start:.1f}s", flush=True)


if __name__ == "__main__":
    main()
