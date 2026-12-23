"""Strict causal PyroStack loader for arbitrary eligible forecast checkpoints.

Key scientific guarantees:
- Enforces the 2019/2023 dataset allowlist via `resolve_allowed_incident_dir()`.
- Reads ONLY `farea` band `checkpoint_index + 1` (and optional `checkpoint_index` for
  the second-issue `history` model when separated by exactly 12 h). NEVER reads future
  fire bands `> checkpoint_index + 1`.
- Preserves native 300 m CRS, affine transform, dimensions, nodata masks, and origin
  area independently of the 64×64 @ 100 m EPSG:5070 production model window.
- Separates causal `issue_persistence` weather (bands <= issue_ts only) from explicit
  `retrospective_historical_weather` forcing (non-causal hindcast).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine, from_origin

from fireline.core.constants import GRID_HEIGHT, GRID_WIDTH, SPATIAL_RESOLUTION_M
from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import _reproject_layer_to_grid, _resolve_src_crs
from fireline.data.discovery import resolve_pyrostack_layers
from fireline.data.feature_registry import FeatureRegistry
from fireline.integration.contracts import utc
from fireline.integration.scenario import layer as to_json_layer
from fireline.react.benchmark import grid_north_offset
from fireline.react.environment import SimulationScenario, WeatherState
from fireline.react.fuel_models import build_fuel_arrays

from .allowlist import (
    CONUS_LAT_BOUNDS,
    CONUS_LON_BOUNDS,
    PYROSTACK_LOCAL_CS_OVERRIDE,
    PYROSTACK_LOCAL_CS_SUBSTRING,
    resolve_allowed_incident_dir,
)

TO_WGS = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True)


@dataclass
class CausalCheckpointBundle:
    """Self-contained causal inputs for one historical incident checkpoint."""

    incident_id: str
    year: int
    checkpoint_index: int
    feds_band_index: int
    issue_time_utc: str
    issue_ts: pd.Timestamp
    weather_forcing_mode: str
    is_causal_weather: bool
    # Native 300 m grid metadata (at checkpoint_index ONLY)
    native_crs: str
    native_shape: tuple[int, int]
    native_res_m: tuple[float, float]
    native_transform: tuple[float, float, float, float, float, float]
    native_bounds_5070: tuple[float, float, float, float]
    native_bounds_wgs84: list[float]
    native_initial_mask: np.ndarray  # (Hn, Wn) bool
    native_initial_valid: np.ndarray  # (Hn, Wn) bool
    native_initial_area_km2: float
    native_anchor_source: str
    # 64x64 @ 100 m production model window (EPSG:5070, north-up)
    model_transform: Affine
    model_transform_tuple: tuple[float, float, float, float, float, float]
    model_bounds_5070: tuple[float, float, float, float]
    model_bounds_wgs84: list[float]
    grid_north_offset_deg: float
    in_domain_origin_area_km2: float
    in_domain_origin_coverage: float
    # Arrays for simulation / visualization / Pipeline
    scenario: SimulationScenario
    weather_issue: WeatherState
    weather_issue_raw_wd: np.ndarray  # Meteorological FROM true north (for wind vectors)
    temperature_c: np.ndarray | None
    precipitation_24h_mm: np.ndarray | None
    frp_w_m2: np.ndarray
    frp_available: bool
    fline_available_at_origin: bool
    previous_12h_mask: np.ndarray | None
    previous_12h_time_utc: str | None
    # Retrospective hourly weather (populated ONLY when requested)
    weather_hourly_series: list[WeatherState] | None
    weather_hourly_raw_wd: list[np.ndarray] | None
    # Pipeline-compatible Environment dict (for Scene/Pipeline execution)
    environment_dict: dict[str, Any]
    # Exact band read audit log for leakage verification
    fire_bands_read: list[int] = field(default_factory=list)
    weather_bands_read: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    layer_provenance: dict[str, dict[str, Any]] = field(default_factory=dict)


def _cached_adapter_config(repo_root: Path) -> AdapterConfig:
    cfg = AdapterConfig.load(repo_root / "configs" / "adapters" / "pyrostack.yaml")
    return cfg.model_copy(
        update={
            "known_local_cs_substring": PYROSTACK_LOCAL_CS_SUBSTRING,
            "known_local_cs_crs_override": PYROSTACK_LOCAL_CS_OVERRIDE,
        }
    )


def load_causal_checkpoint(
    repo_root: Path,
    incident_id: str,
    checkpoint_index: int,
    *,
    fire_type: str = "Unknown",
    macro_region: str = "CONUS",
    weather_forcing_mode: str = "issue_persistence",
    max_horizon_hours: int = 48,
    load_prev_12h: bool = False,
) -> CausalCheckpointBundle:
    """Load strictly causal GeoTIFF inputs for one historical PyroStack checkpoint."""
    if weather_forcing_mode not in ("issue_persistence", "retrospective_historical_weather"):
        raise ValueError(f"Unsupported weather forcing mode: {weather_forcing_mode!r}")

    inc_dir, year = resolve_allowed_incident_dir(repo_root, incident_id)
    if not inc_dir.is_dir():
        raise FileNotFoundError(f"Historical incident directory not found: {incident_id}")

    ft_path = inc_dir / "fire_times.csv"
    if not ft_path.is_file():
        raise FileNotFoundError(f"Missing fire_times.csv for incident {incident_id}")

    ft_df = pd.read_csv(ft_path)
    if "time" not in ft_df.columns or "feds" not in ft_df.columns:
        raise ValueError(f"Invalid fire_times.csv schema for incident {incident_id}")

    wx_ts = pd.DatetimeIndex(pd.to_datetime(ft_df["time"], utc=True))
    feds_mask = ft_df["feds"].astype(bool).to_numpy()
    fire_ts = wx_ts[feds_mask]
    if checkpoint_index < 0 or checkpoint_index >= len(fire_ts):
        raise ValueError(
            f"checkpoint_index {checkpoint_index} out of range (0..{max(0, len(fire_ts) - 1)})."
        )

    issue_ts = fire_ts[checkpoint_index]
    feds_band = checkpoint_index + 1  # 1-indexed GeoTIFF band

    # Verify causal 24 h hourly weather ending at issue_ts
    w_idx = int(wx_ts.searchsorted(issue_ts, side="right")) - 1
    if w_idx < 24 or wx_ts[w_idx] != issue_ts:
        raise ValueError(
            "Selected origin lacks 25 consecutive hourly weather steps ending at the forecast origin."
        )
    expected_24h = pd.date_range(end=issue_ts, periods=25, freq="h").as_unit(wx_ts.unit)
    if not wx_ts[w_idx - 24 : w_idx + 1].equals(expected_24h):
        raise ValueError("Hourly weather timestamps preceding the forecast origin are not contiguous.")

    # Optional previous 12 h footprint (ONLY when `history` head explicitly requested)
    prev_band: int | None = None
    prev_ts_str: str | None = None
    if load_prev_12h:
        target_prev = issue_ts - pd.Timedelta(hours=12)
        matches = np.where(fire_ts == target_prev)[0]
        if matches.size == 0:
            raise ValueError("The `history` model requires an observed fire footprint exactly 12 h before the origin.")
        prev_band = int(matches[0]) + 1
        prev_ts_str = utc(target_prev)

    # Check retrospective hourly weather window availability
    is_causal_wx = weather_forcing_mode == "issue_persistence"
    retro_indices_1based: list[int] = []
    if not is_causal_wx:
        end_needed = issue_ts + pd.Timedelta(hours=max_horizon_hours - 1)
        expected_fwd = pd.date_range(start=issue_ts, end=end_needed, freq="h").as_unit(wx_ts.unit)
        fwd_slice = wx_ts[w_idx : w_idx + max_horizon_hours]
        if len(fwd_slice) != max_horizon_hours or not fwd_slice.equals(expected_fwd):
            raise ValueError(
                f"Retrospective hourly weather is unavailable for full +{max_horizon_hours} h horizon at this origin."
            )
        retro_indices_1based = list(range(w_idx + 1, w_idx + max_horizon_hours + 1))

    layers = resolve_pyrostack_layers(inc_dir)
    required_keys = ("farea", "elev", "slpd", "asp", "fbfm40", "ws", "wd", "m1", "m10", "m100", "lh", "lw", "t2m", "tp")
    missing_req = [k for k in required_keys if k not in layers]
    if missing_req:
        raise ValueError("Missing required raster layer(s): " + ", ".join(missing_req))

    warnings: list[str] = []
    fire_bands_read: list[int] = [feds_band]
    if prev_band is not None:
        fire_bands_read.insert(0, prev_band)

    # Step 1: Read ONLY band `feds_band` of farea.tif to anchor window and preserve native 300 m metadata
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(layers["farea"]) as src:
            eff_crs, _ = _resolve_src_crs(
                src.crs,
                layers["farea"],
                PYROSTACK_LOCAL_CS_SUBSTRING,
                PYROSTACK_LOCAL_CS_OVERRIDE,
            )
            native_crs_str = eff_crs.to_string() if hasattr(eff_crs, "to_string") else str(eff_crs)
            tr = src.transform
            if abs(tr.b) > 1e-9 or abs(tr.d) > 1e-9 or tr.a <= 0 or tr.e >= 0:
                raise ValueError("Expected north-up affine transform on native fire raster.")
            native_res = (abs(float(tr.a)), abs(float(tr.e)))
            native_shape = (int(src.height), int(src.width))
            native_tr = (float(tr.a), float(tr.b), float(tr.c), float(tr.d), float(tr.e), float(tr.f))
            native_bounds = (
                float(src.bounds.left),
                float(src.bounds.bottom),
                float(src.bounds.right),
                float(src.bounds.top),
            )
            if feds_band > src.count:
                raise ValueError(f"farea.tif has only {src.count} bands; requested band {feds_band}.")
            raw_b = src.read(feds_band).astype(np.float32)
            nd = src.nodata
            native_valid = np.isfinite(raw_b)
            if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                native_valid &= raw_b != np.float32(nd)
            native_init_mask = (raw_b > 0) & native_valid
            rows, cols = np.where(native_init_mask)
            if rows.size == 0:
                raise ValueError("Selected checkpoint has zero observed fire-area pixels.")
            xs, ys = src.xy(rows, cols)
            xs, ys = np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)
            if "5070" not in native_crs_str:
                to_5070 = Transformer.from_crs(eff_crs, "EPSG:5070", always_xy=True)
                xs, ys = to_5070.transform(xs, ys)
            ax, ay = float(xs.mean()), float(ys.mean())
            half_w = 0.5 * GRID_WIDTH * SPATIAL_RESOLUTION_M
            half_h = 0.5 * GRID_HEIGHT * SPATIAL_RESOLUTION_M
            left = math.floor((ax - half_w) / SPATIAL_RESOLUTION_M) * SPATIAL_RESOLUTION_M
            top = math.ceil((ay + half_h) / SPATIAL_RESOLUTION_M) * SPATIAL_RESOLUTION_M
            inside = (
                (xs >= left)
                & (xs < left + GRID_WIDTH * SPATIAL_RESOLUTION_M)
                & (ys <= top)
                & (ys > top - GRID_HEIGHT * SPATIAL_RESOLUTION_M)
            )
            anchor_source = "checkpoint_feds_centroid"
            if not inside.any():
                # Disconnected fire clusters straddling an empty center: snap to nearest observed pixel
                j = int(np.argmin((xs - ax) ** 2 + (ys - ay) ** 2))
                ax, ay = float(xs[j]), float(ys[j])
                left = math.floor((ax - half_w) / SPATIAL_RESOLUTION_M) * SPATIAL_RESOLUTION_M
                top = math.ceil((ay + half_h) / SPATIAL_RESOLUTION_M) * SPATIAL_RESOLUTION_M
                anchor_source = "checkpoint_feds_nearest_pixel"
                warnings.append(
                    "Observed fire at origin consists of separated clusters; model tile anchored on the nearest observed pixel to centroid."
                )

    native_cell_km2 = (native_res[0] * native_res[1]) / 1_000_000.0
    native_init_km2 = float(native_init_mask.sum() * native_cell_km2)
    native_bounds_wgs84 = list(TO_WGS.transform_bounds(*native_bounds, densify_pts=21, errcheck=True))

    dst_crs = "EPSG:5070"
    dst_transform = from_origin(left, top, SPATIAL_RESOLUTION_M, SPATIAL_RESOLUTION_M)
    dst_tr_tuple = (
        float(dst_transform.a),
        float(dst_transform.b),
        float(dst_transform.c),
        float(dst_transform.d),
        float(dst_transform.e),
        float(dst_transform.f),
    )
    model_bounds = (
        float(left),
        float(top - GRID_HEIGHT * SPATIAL_RESOLUTION_M),
        float(left + GRID_WIDTH * SPATIAL_RESOLUTION_M),
        float(top),
    )
    model_bounds_wgs84 = list(TO_WGS.transform_bounds(*model_bounds, densify_pts=21, errcheck=True))
    if not (
        CONUS_LON_BOUNDS[0] < model_bounds_wgs84[0] < model_bounds_wgs84[2] < CONUS_LON_BOUNDS[1]
        and CONUS_LAT_BOUNDS[0] < model_bounds_wgs84[1] < model_bounds_wgs84[3] < CONUS_LAT_BOUNDS[1]
    ):
        raise ValueError("Model domain falls outside CONUS EPSG:5070 bounds.")

    rotation = float(grid_north_offset(model_bounds, dst_crs))

    adapter_cfg = _cached_adapter_config(repo_root)
    reg = FeatureRegistry.load()
    layer_prov: dict[str, dict[str, Any]] = {}

    def _reproj(src_key: str, rule_map: dict[str, Any], bands: list[int]) -> tuple[np.ndarray, np.ndarray]:
        rule = rule_map[src_key]
        spec = reg.features.get(rule.canonical)
        arr, mask, measured_res, _, _ = _reproject_layer_to_grid(
            tif_path=layers[src_key],
            band_indices=bands,
            dst_crs=dst_crs,
            dst_transform=dst_transform,
            dst_height=GRID_HEIGHT,
            dst_width=GRID_WIDTH,
            resampling_name=spec.resampling if spec else "bilinear",
            conversion=rule.conversion,
            known_local_cs_substring=PYROSTACK_LOCAL_CS_SUBSTRING,
            known_local_cs_crs_override=PYROSTACK_LOCAL_CS_OVERRIDE,
            valid_min=spec.valid_min if spec else None,
            valid_max=spec.valid_max if spec else None,
            is_categorical=spec.is_categorical if spec else False,
            canonical_name=rule.canonical,
        )
        nat_res = rule.native_spatial_res_m or measured_res
        layer_prov[rule.canonical] = {
            "source_file": layers[src_key].name,
            "units": spec.canonical_units if spec else "unknown",
            "native_spatial_res_m": nat_res,
            "native_temporal_res_hours": rule.native_temporal_res_hours,
            "model_grid_res_m": SPATIAL_RESOLUTION_M,
            "is_categorical": bool(spec.is_categorical if spec else False),
            "is_upsampled": bool(nat_res > SPATIAL_RESOLUTION_M * 1.05),
            "is_downsampled": bool(nat_res < SPATIAL_RESOLUTION_M * 0.95),
            "valid_fraction": round(float(mask.mean()), 4),
        }
        return arr, mask

    # Static terrain & fuels
    elev_a, elev_m = _reproj("elev", adapter_cfg.static_mapping, [1])
    slp_a, slp_m = _reproj("slpd", adapter_cfg.static_mapping, [1])
    asp_a, asp_m = _reproj("asp", adapter_cfg.static_mapping, [1])
    fuel_a, fuel_m = _reproj("fbfm40", adapter_cfg.static_mapping, [1])
    canopy_a = None
    canopy_m = None
    if "cc" in layers:
        canopy_a, canopy_m = _reproj("cc", adapter_cfg.static_mapping, [1])

    # Fire at `feds_band` ONLY (strict causal boundary!)
    farea_a, farea_m = _reproj("farea", adapter_cfg.fire_mapping, fire_bands_read)
    if prev_band is not None:
        prev_fire_mask = (farea_a[0] > 0) & farea_m[0]
        init_fire_mask = (farea_a[1] > 0) & farea_m[1]
        init_fire_valid = farea_m[1]
    else:
        prev_fire_mask = None
        init_fire_mask = (farea_a[0] > 0) & farea_m[0]
        init_fire_valid = farea_m[0]

    frp_available = False
    frp_arr = np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.float32)
    if "frp" in layers:
        frp_raw, frp_valid = _reproj("frp", adapter_cfg.fire_mapping, [feds_band])
        if frp_valid[0].any():
            frp_arr = np.where(frp_valid[0], np.maximum(0.0, frp_raw[0]), 0.0).astype(np.float32)
            frp_available = True
        else:
            warnings.append("FRP unavailable at this origin; frozen REACT uses zero as missing FRP input.")
    else:
        warnings.append("FRP layer absent; frozen REACT uses zero as missing FRP input.")

    fline_available = False
    if "fline" in layers:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(layers["fline"]) as fl_src:
                if feds_band <= fl_src.count:
                    fl_raw = fl_src.read(feds_band)
                    fl_ok = np.isfinite(fl_raw) & (fl_raw > 0)
                    fline_available = bool(fl_ok.any())

    if not fline_available:
        warnings.append(
            "Active-burning line (`fline`) is unavailable/empty at this origin; `farea` represents cumulative affected area only."
        )

    valid_domain = elev_m[0] & slp_m[0] & init_fire_valid
    if not valid_domain.any():
        raise ValueError("No valid terrain/fire cells remain in the 64×64 model window.")
    if not (init_fire_mask & valid_domain).any():
        raise ValueError("Observed fire at origin does not intersect the valid model domain.")

    # Restrict initial mask strictly to valid domain
    init_fire_mask = init_fire_mask & valid_domain
    elev_grid = elev_a[0]
    slp_grid = slp_a[0]
    asp_grid = np.where(asp_m[0], asp_a[0], np.nan).astype(np.float32)
    fuel_grid = np.where(fuel_m[0] & np.isfinite(fuel_a[0]), fuel_a[0], 99.0).astype(np.float32)
    canopy_grid = (
        np.where(canopy_m[0] & np.isfinite(canopy_a[0]), canopy_a[0], 0.0).astype(np.float32)
        if canopy_a is not None and canopy_m is not None
        else np.zeros((GRID_HEIGHT, GRID_WIDTH), dtype=np.float32)
    )

    _, burnable_mask, unmapped_count = build_fuel_arrays(fuel_grid, valid_mask=valid_domain)
    if unmapped_count:
        raise ValueError(f"Unmapped FBFM40 fuel code(s) on valid terrain ({unmapped_count} cell(s)).")

    # Weather bands read strictly according to forcing mode
    issue_band_1 = w_idx + 1
    tp_bands_1 = list(range(w_idx - 23, w_idx + 2))  # 25 consecutive hourly steps ending at issue_ts
    wx_bands_read = sorted(set(tp_bands_1 + retro_indices_1based))

    wx_issue_bands = [issue_band_1]
    wx_fetch_bands = retro_indices_1based if retro_indices_1based else wx_issue_bands

    wx_issue_data: dict[str, np.ndarray] = {}
    wx_issue_valid: dict[str, np.ndarray] = {}
    wx_hourly_raw: dict[str, np.ndarray] = {}
    wx_defaults = {
        "ws": 0.0,
        "wd": 0.0,
        "m1": 10.0,
        "m10": 12.0,
        "m100": 14.0,
        "lh": 100.0,
        "lw": 100.0,
    }
    for key in ("ws", "wd", "m1", "m10", "m100", "lh", "lw"):
        arr, msk = _reproj(key, adapter_cfg.weather_mapping, wx_fetch_bands)
        if not msk[0].any():
            raise ValueError(f"Weather variable '{key}' is completely missing at the forecast origin.")
        if not msk[0][valid_domain].all():
            warnings.append(
                f"Weather '{key}' has partial nodata over model window; filled outside valid weather mask with canonical default ({wx_defaults[key]})."
            )
        filled = np.where(msk, arr, wx_defaults[key]).astype(np.float32)
        if key == "wd":
            filled = np.mod(filled, 360.0).astype(np.float32)
        wx_issue_data[key] = filled[0]
        wx_issue_valid[key] = msk[0]
        wx_hourly_raw[key] = filled

    t2m_a, t2m_m = _reproj("t2m", adapter_cfg.weather_mapping, [issue_band_1])
    tp_a, tp_m = _reproj("tp", adapter_cfg.weather_mapping, tp_bands_1)

    temp_grid: np.ndarray | None = None
    if t2m_m[0].any():
        temp_grid = np.where(t2m_m[0], t2m_a[0], np.nan).astype(np.float32)

    rain_24h_grid: np.ndarray | None = None
    if tp_m.all():
        increments = np.diff(tp_a.astype(np.float64), axis=0)
        resets = wx_ts[w_idx - 23 : w_idx + 1].hour == 1
        increments[resets] = tp_a[1:][resets]
        if float(np.nanmin(increments)) < -1e-3:
            warnings.append("Unexpected precipitation reset step detected; clamping small negative diffs to 0.")
        rain_24h_grid = np.clip(increments, 0.0, None).sum(axis=0).astype(np.float32)
    else:
        warnings.append("24 h precipitation history has missing cells at this origin; summary may be partial.")

    raw_wd_issue = wx_issue_data["wd"].copy()
    wx_issue_state = WeatherState(
        wind_speed_ms=wx_issue_data["ws"],
        wind_dir_from_deg=np.mod(raw_wd_issue + rotation, 360.0).astype(np.float32),
        dead_fm_1h_pct=wx_issue_data["m1"],
        dead_fm_10h_pct=wx_issue_data["m10"],
        dead_fm_100h_pct=wx_issue_data["m100"],
        live_herb_fm_pct=wx_issue_data["lh"],
        live_woody_fm_pct=wx_issue_data["lw"],
        temperature_c=np.nan_to_num(temp_grid, nan=0.0) if temp_grid is not None else None,
    )

    weather_hourly_series: list[WeatherState] | None = None
    weather_hourly_raw_wd: list[np.ndarray] | None = None
    if not is_causal_wx:
        weather_hourly_series = []
        weather_hourly_raw_wd = []
        for idx in range(max_horizon_hours):
            wd_raw_i = wx_hourly_raw["wd"][idx]
            weather_hourly_raw_wd.append(wd_raw_i.copy())
            weather_hourly_series.append(
                WeatherState(
                    wind_speed_ms=wx_hourly_raw["ws"][idx],
                    wind_dir_from_deg=np.mod(wd_raw_i + rotation, 360.0).astype(np.float32),
                    dead_fm_1h_pct=wx_hourly_raw["m1"][idx],
                    dead_fm_10h_pct=wx_hourly_raw["m10"][idx],
                    dead_fm_100h_pct=wx_hourly_raw["m100"][idx],
                    live_herb_fm_pct=wx_hourly_raw["lh"][idx],
                    live_woody_fm_pct=wx_hourly_raw["lw"][idx],
                )
            )
        warnings.append(
            "Retrospective mode: hourly observed/reanalysis weather AFTER the forecast origin was supplied (not operationally available)."
        )

    scenario = SimulationScenario(
        elevation_m=np.nan_to_num(elev_grid, nan=0.0).astype(np.float32),
        slope_deg=np.nan_to_num(slp_grid, nan=0.0).astype(np.float32),
        aspect_deg=asp_grid,
        fuel_code_40=fuel_grid,
        initial_fire_mask=init_fire_mask.copy(),
        operational_valid_mask=valid_domain.copy(),
        canopy_cover_pct=canopy_grid,
    )

    in_dom_km2 = float(init_fire_mask.sum() * 0.01)
    coverage = min(1.0, in_dom_km2 / native_init_km2) if native_init_km2 > 0 else 1.0
    if coverage < 0.95:
        warnings.append(
            f"Origin fire footprint extends beyond the 6.4×6.4 km production model tile ({coverage * 100:.1f}% covered in-domain)."
        )

    # Build Pipeline/Scene-compatible Environment dict (purely causal issue-time weather!)
    issue_iso = utc(issue_ts)
    w_env = {
        "timestamp_utc": issue_iso,
        "temporal_origin": "historical_observation",
        "wind_convention": "meteorological_from_true_north_deg",
        "wind_speed_ms": wx_issue_data["ws"].astype(float).tolist(),
        "wind_dir_from_deg": raw_wd_issue.astype(float).tolist(),
        "dead_fm_1h_pct": wx_issue_data["m1"].astype(float).tolist(),
        "dead_fm_10h_pct": wx_issue_data["m10"].astype(float).tolist(),
        "dead_fm_100h_pct": wx_issue_data["m100"].astype(float).tolist(),
        "live_herb_fm_pct": wx_issue_data["lh"].astype(float).tolist(),
        "live_woody_fm_pct": wx_issue_data["lw"].astype(float).tolist(),
        "temperature_c": to_json_layer(temp_grid) if temp_grid is not None else None,
        "precipitation_24h_mm": to_json_layer(rain_24h_grid) if rain_24h_grid is not None else None,
    }
    env_dict: dict[str, Any] = {
        "scenario_id": f"hist_{incident_id}_ck{checkpoint_index}",
        "incident_id": incident_id,
        "source_dataset": "PyroStack",
        "data_origin": "historical_observation",
        "year": year,
        "region": macro_region,
        "split": "train" if year == 2019 else "val",
        "forecast_issue_time_utc": issue_iso,
        "spatial": {
            "crs": "EPSG:5070",
            "height": GRID_HEIGHT,
            "width": GRID_WIDTH,
            "resolution_m": SPATIAL_RESOLUTION_M,
            "transform": list(dst_tr_tuple),
            "bounds": list(model_bounds),
            "bounds_wgs84": model_bounds_wgs84,
            "grid_north_offset_deg": rotation,
            "window_anchor_strategy": "initial_ignition",
            "anchor_x": ax,
            "anchor_y": ay,
        },
        "time_step_minutes": 10,
        "weather_issue_index": 0,
        "weather_sequence": [w_env],
        "elevation_m": to_json_layer(np.where(valid_domain, elev_grid, np.nan)),
        "slope_deg": to_json_layer(np.where(valid_domain, slp_grid, np.nan)),
        "aspect_deg": to_json_layer(asp_grid),
        "canopy_cover_pct": to_json_layer(canopy_grid),
        "fuel_model_40": fuel_grid.astype(int).tolist(),
        "valid_domain_mask": valid_domain.tolist(),
        "initial_fire_mask": init_fire_mask.tolist(),
        "initial_frp_w_m2": frp_arr.astype(float).tolist(),
        "observation_mode": "operational_forecast" if is_causal_wx else "historical_hindcast",
        "initialization_mode": anchor_source,
        "layer_provenance": layer_prov,
        "notes": [
            "PyroStack v1 by Kondur et al. CC BY 4.0 https://zenodo.org/records/20434804",
            f"Fire type: {fire_type}; causal fire bands read: {fire_bands_read}.",
            "Derived 64×64 @ 100 m production model window anchored strictly at origin checkpoint.",
        ],
    }

    return CausalCheckpointBundle(
        incident_id=incident_id,
        year=year,
        checkpoint_index=checkpoint_index,
        feds_band_index=feds_band,
        issue_time_utc=issue_iso,
        issue_ts=issue_ts,
        weather_forcing_mode=weather_forcing_mode,
        is_causal_weather=is_causal_wx,
        native_crs=native_crs_str,
        native_shape=native_shape,
        native_res_m=native_res,
        native_transform=native_tr,
        native_bounds_5070=native_bounds,
        native_bounds_wgs84=native_bounds_wgs84,
        native_initial_mask=native_init_mask,
        native_initial_valid=native_valid,
        native_initial_area_km2=native_init_km2,
        native_anchor_source=anchor_source,
        model_transform=dst_transform,
        model_transform_tuple=dst_tr_tuple,
        model_bounds_5070=model_bounds,
        model_bounds_wgs84=model_bounds_wgs84,
        grid_north_offset_deg=rotation,
        in_domain_origin_area_km2=in_dom_km2,
        in_domain_origin_coverage=coverage,
        scenario=scenario,
        weather_issue=wx_issue_state,
        weather_issue_raw_wd=raw_wd_issue,
        temperature_c=temp_grid,
        precipitation_24h_mm=rain_24h_grid,
        frp_w_m2=frp_arr,
        frp_available=frp_available,
        fline_available_at_origin=fline_available,
        previous_12h_mask=prev_fire_mask,
        previous_12h_time_utc=prev_ts_str,
        weather_hourly_series=weather_hourly_series,
        weather_hourly_raw_wd=weather_hourly_raw_wd,
        environment_dict=env_dict,
        fire_bands_read=fire_bands_read,
        weather_bands_read=wx_bands_read,
        warnings=warnings,
        layer_provenance=layer_prov,
    )
