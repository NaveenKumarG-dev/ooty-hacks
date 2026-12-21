"""PyroStack -> FIRELINE Canonical Schema v1.0.0 adapter.

Strict scientific guarantees:
- Window selection anchors on the earliest observed fire pixel / ignition point
  (never on the future final fire perimeter).
- Resampling (30 m -> 100 m, 600 m -> 100 m, 9000 m -> 100 m) preserves each
  layer's true `native_spatial_res_m` and flags `is_upsampled` / `is_downsampled`.
- Native 12-hour FEDS and 1-hour climate timestamps are preserved without
  fabricating 10-minute ground truth observations.
- Missing required variables raise `SchemaValidationError`.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from fireline.core.constants import GRID_HEIGHT, GRID_WIDTH, SPATIAL_RESOLUTION_M
from fireline.data.adapters.base import (
    AdapterConfig,
    BaseDatasetAdapter,
    CanonicalSample,
    FeatureMappingRule,
)
from fireline.data.discovery import resolve_pyrostack_layers
from fireline.data.feature_registry import FeatureRegistry, convert_units
from fireline.data.schema import (
    CanonicalSampleMetadata,
    DomainIntegrityMetrics,
    InitializationMode,
    LayerProvenance,
    ObservationMode,
    SampleOrigin,
    SchemaValidationError,
    SpatialMetadata,
    TemporalOrigin,
    validate_canonical_arrays,
)


def _resolve_src_crs(
    src_crs: Any,
    tif_path: Path,
    known_local_cs_substring: str | None = None,
    known_local_cs_crs_override: str | None = None,
) -> tuple[Any, bool]:
    """Resolve source CRS, handling documented LOCAL_CS overrides explicitly.

    Returns `(resolved_crs, used_override)`.
    """
    if src_crs is None:
        raise SchemaValidationError(f"Missing CRS on raster layer: {tif_path}")
    crs_wkt = str(src_crs)
    if (
        known_local_cs_crs_override
        and known_local_cs_substring
        and crs_wkt.startswith("LOCAL_CS")
        and known_local_cs_substring in crs_wkt
    ):
        return rasterio.crs.CRS.from_string(known_local_cs_crs_override), True
    if crs_wkt.startswith("LOCAL_CS"):
        raise SchemaValidationError(
            f"Unrecognized LOCAL_CS CRS on {tif_path}: {crs_wkt}. "
            "Configure an explicit CRS override only after verifying coordinates."
        )
    return src_crs, False


def _resampling_method(name: str) -> Resampling:
    return Resampling.nearest if name == "nearest" else Resampling.bilinear


def _compute_initial_anchor_xy(
    incident_dir: Path,
    farea_path: Path,
    target_crs: str,
    ignition_lonlat: tuple[float, float] | None = None,
    anchor_strategy: str = "initial_ignition",
    window: tuple[int, int, float] | None = None,
    known_local_cs_substring: str | None = None,
    known_local_cs_crs_override: str | None = None,
) -> tuple[float, float, str]:
    """Compute window center (x, y) in target_crs WITHOUT using future fire boundaries.

    If `anchor_strategy == "initial_ignition"`, anchors on:
    1. Centroid of the earliest FEDS fire observation (band 1 of farea.tif), if non-empty.
    2. Otherwise provided manifest ignition/initial lon-lat — never the final perimeter.
    3. Otherwise the static raster bounding-box center (flagged explicitly).
    """
    if anchor_strategy != "initial_ignition":
        raise SchemaValidationError(
            f"Unsupported window_anchor_strategy {anchor_strategy!r}; "
            "use 'initial_ignition' to prevent future boundary leakage."
        )

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(farea_path) as src:
            eff_crs, _ = _resolve_src_crs(
                src.crs, farea_path, known_local_cs_substring, known_local_cs_crs_override
            )
            b1 = src.read(1)
            nodata = src.nodata
            valid = np.isfinite(b1)
            if nodata is not None and not (isinstance(nodata, float) and math.isnan(nodata)):
                valid &= b1 != nodata
            rows, cols = np.where((b1 > 0) & valid)
            if rows.size > 0:
                xs, ys = src.xy(rows, cols)
                if str(eff_crs) != target_crs:
                    tr = Transformer.from_crs(eff_crs, target_crs, always_xy=True)
                    xs, ys = tr.transform(xs, ys)
                xs, ys = np.asarray(xs), np.asarray(ys)
                x, y = float(xs.mean()), float(ys.mean())
                if window:
                    h, w, res = window
                    left = math.floor(x / res - w / 2) * res
                    top = math.ceil(y / res + h / 2) * res
                    inside = (xs >= left) & (xs < left+w*res) & (ys <= top) & (ys > top-h*res)
                    if not inside.any():
                        # Separated clusters can straddle an entirely empty tile.
                        i = np.argmin((xs-x)**2 + (ys-y)**2)
                        return float(xs[i]), float(ys[i]), "earliest_feds_band1_pixel"
                return x, y, "earliest_feds_band1_centroid"

            if ignition_lonlat is not None:
                tr = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
                x_t, y_t = tr.transform(ignition_lonlat[0], ignition_lonlat[1])
                return float(x_t), float(y_t), "external_initial_point"

            # Fallback to raster spatial center (purely static bbox, flagged clearly)
            cx = 0.5 * (src.bounds.left + src.bounds.right)
            cy = 0.5 * (src.bounds.bottom + src.bounds.top)
            if str(eff_crs) != target_crs:
                tr = Transformer.from_crs(eff_crs, target_crs, always_xy=True)
                x_t, y_t = tr.transform(cx, cy)
                return float(x_t), float(y_t), "raster_center_fallback_empty_band1"
            return float(cx), float(cy), "raster_center_fallback_empty_band1"


def _apply_physical_bounds_mask(
    arr: np.ndarray,
    valid_mask: np.ndarray,
    valid_min: float | None,
    valid_max: float | None,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Mask physically impossible / unmarked sentinel values (e.g., -10000, -6000 K)."""
    out_of_range = np.zeros_like(valid_mask, dtype=bool)
    if valid_min is not None:
        out_of_range |= valid_mask & (arr < np.float32(valid_min))
    if valid_max is not None:
        out_of_range |= valid_mask & (arr > np.float32(valid_max))
    n_masked = int(out_of_range.sum())
    if n_masked > 0:
        arr = arr.copy()
        valid_mask = valid_mask.copy()
        arr[out_of_range] = np.nan
        valid_mask[out_of_range] = False
    return arr, valid_mask, n_masked


def _post_reproject_validate(
    arr: np.ndarray,
    valid_mask: np.ndarray,
    canonical_name: str,
    is_categorical: bool,
    source_unique_values: np.ndarray | None,
    valid_min: float | None,
    valid_max: float | None,
) -> None:
    """Independently validate categorical, circular, and continuous layers post-reprojection."""
    if not valid_mask.any():
        return
    vals = arr[valid_mask]
    if not np.isfinite(vals).all():
        raise SchemaValidationError(
            f"Post-reprojection validation failed for '{canonical_name}': "
            "non-finite values detected where valid_mask is True."
        )
    if is_categorical and source_unique_values is not None and source_unique_values.size > 0:
        # Nearest-neighbor resampling MUST never invent interpolated class IDs
        out_unique = np.unique(vals)
        unexpected = np.setdiff1d(out_unique, source_unique_values)
        if unexpected.size > 0:
            raise SchemaValidationError(
                f"Categorical layer '{canonical_name}' invented unexpected values after "
                f"resampling: {unexpected[:10].tolist()}"
            )
    if canonical_name in ("aspect_deg", "wind_dir_deg"):
        if (vals < -1.0).any() or (vals > 360.0).any():
            raise SchemaValidationError(
                f"Circular angle layer '{canonical_name}' out of [0, 360] bounds: "
                f"min={float(vals.min()):.2f}, max={float(vals.max()):.2f}"
            )
    if valid_min is not None and (vals < np.float32(valid_min) - 1e-4).any():
        raise SchemaValidationError(
            f"Continuous layer '{canonical_name}' below valid_min {valid_min}: "
            f"got min={float(vals.min()):.4f}"
        )
    if valid_max is not None and (vals > np.float32(valid_max) + 1e-4).any():
        raise SchemaValidationError(
            f"Continuous layer '{canonical_name}' above valid_max {valid_max}: "
            f"got max={float(vals.max()):.4f}"
        )


def _compute_domain_integrity(
    farea_path: Path,
    farea_in_domain: np.ndarray,
    farea_in_domain_valid: np.ndarray,
    valid_domain_mask: np.ndarray,
    fire_band_indices: list[int],
    grid_res_m: float,
    known_local_cs_substring: str | None = None,
    known_local_cs_crs_override: str | None = None,
) -> DomainIntegrityMetrics:
    """Compare in-domain 64x64 burned area vs complete native incident burned area."""
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(farea_path) as src:
            last_band_idx = fire_band_indices[-1]
            native_last = src.read(last_band_idx).astype(np.float32)
            nd = src.nodata
            n_valid = np.isfinite(native_last)
            if nd is not None and not (isinstance(nd, float) and math.isnan(nd)):
                n_valid &= native_last != np.float32(nd)
            native_res_x, native_res_y = abs(float(src.res[0])), abs(float(src.res[1]))
            native_cell_km2 = (native_res_x * native_res_y) / 1_000_000.0
            native_pos = int(((native_last > 0) & n_valid).sum())
            native_area_km2 = native_pos * native_cell_km2

    grid_cell_km2 = (grid_res_m * grid_res_m) / 1_000_000.0
    in_dom_last = (farea_in_domain[-1] > 0) & farea_in_domain_valid[-1]
    in_dom_pos = int(in_dom_last.sum())
    in_dom_area_km2 = in_dom_pos * grid_cell_km2

    # Clamp fraction to [0, 1] because nearest resampling 300m->100m can shift edge rounding slightly
    raw_frac = (in_dom_area_km2 / native_area_km2) if native_area_km2 > 0 else 1.0
    in_dom_frac = float(min(1.0, max(0.0, raw_frac)))
    lost_km2 = float(max(0.0, native_area_km2 - in_dom_area_km2))

    # Boundary contact detection across all fire timesteps
    active = (farea_in_domain > 0) & farea_in_domain_valid
    edge_contact = (
        active[:, 0, :].any(axis=1)
        | active[:, -1, :].any(axis=1)
        | active[:, :, 0].any(axis=1)
        | active[:, :, -1].any(axis=1)
    )
    contact_steps = int(edge_contact.sum())
    first_contact = int(np.argmax(edge_contact)) if edge_contact.any() else None

    return DomainIntegrityMetrics(
        in_domain_final_burned_px_64x64=in_dom_pos,
        in_domain_final_burned_area_km2=round(in_dom_area_km2, 6),
        total_incident_final_burned_px_native=native_pos,
        total_incident_final_burned_area_km2=round(native_area_km2, 6),
        in_domain_area_fraction=round(in_dom_frac, 6),
        lost_outside_domain_area_km2=round(lost_km2, 6),
        touches_domain_boundary=contact_steps > 0,
        boundary_contact_steps=contact_steps,
        first_boundary_contact_step=first_contact,
        valid_domain_fraction=round(float(valid_domain_mask.mean()), 6),
    )


def _reproject_layer_to_grid(
    tif_path: Path,
    band_indices: list[int],
    dst_crs: str,
    dst_transform: Any,
    dst_height: int,
    dst_width: int,
    resampling_name: str,
    conversion: str,
    known_local_cs_substring: str | None = None,
    known_local_cs_crs_override: str | None = None,
    valid_min: float | None = None,
    valid_max: float | None = None,
    is_categorical: bool = False,
    canonical_name: str = "",
) -> tuple[np.ndarray, np.ndarray, float, bool, int]:
    """Pre-masked, mask-aware reprojection from GeoTIFF to canonical grid.

    Guarantees:
    1. NoData, non-finite values, unmarked sentinels, and out-of-range source values
       are masked BEFORE unit conversion and BEFORE interpolation/reprojection.
    2. Bilinear resampling uses normalized convolution over the binary validity mask
       so NaN/sentinel neighbors never contaminate or artificially shrink valid edges.
    3. Post-reprojection validation checks categorical subset identity, circular angle
       bounds, and continuous physical bounds + finiteness.

    Returns `(data, valid_mask, native_res_m, used_crs_override, n_source_range_masked)`.
    """
    method = _resampling_method(resampling_name)
    out_data = np.full((len(band_indices), dst_height, dst_width), np.nan, dtype=np.float32)
    out_valid = np.zeros((len(band_indices), dst_height, dst_width), dtype=bool)
    used_crs_override = False
    n_source_masked = 0

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(tif_path) as src:
            eff_crs, used_crs_override = _resolve_src_crs(
                src.crs, tif_path, known_local_cs_substring, known_local_cs_crs_override
            )
            native_res = float(0.5 * (abs(src.res[0]) + abs(src.res[1])))
            src_nodata = src.nodata

            # 1. Read source stack & mask NoData / non-finite BEFORE conversion & reprojection
            src_raw = src.read(band_indices).astype(np.float32)  # (B, Hs, Ws)
            src_valid = np.isfinite(src_raw)
            if src_nodata is not None and not (
                isinstance(src_nodata, float) and math.isnan(src_nodata)
            ):
                src_valid &= src_raw != np.float32(src_nodata)

            # 2. Convert units strictly on valid source pixels, then mask physically impossible sentinels
            src_conv = np.full_like(src_raw, np.nan, dtype=np.float32)
            if src_valid.any():
                src_conv[src_valid] = convert_units(src_raw[src_valid], conversion)
                src_valid &= np.isfinite(src_conv)
            if valid_min is not None or valid_max is not None:
                src_conv, src_valid, n_source_masked = _apply_physical_bounds_mask(
                    src_conv, src_valid, valid_min, valid_max
                )
            src_conv[~src_valid] = np.nan

            # Track exact unique valid class IDs prior to categorical nearest resampling
            src_unique = (
                np.unique(src_conv[src_valid])
                if (is_categorical and src_valid.any())
                else None
            )

            # 3. Mask-aware chunked reprojection
            chunk = 64
            dst_stack = np.full(
                (len(band_indices), dst_height, dst_width), np.nan, dtype=np.float32
            )
            dst_valid_stack = np.zeros(
                (len(band_indices), dst_height, dst_width), dtype=bool
            )
            for start in range(0, len(band_indices), chunk):
                end = min(start + chunk, len(band_indices))
                if method == Resampling.nearest:
                    # Nearest preserves exact discrete/circular values & masks
                    dst_chunk = np.full(
                        (end - start, dst_height, dst_width), np.nan, dtype=np.float32
                    )
                    reproject(
                        source=src_conv[start:end],
                        destination=dst_chunk,
                        src_transform=src.transform,
                        src_crs=eff_crs,
                        src_nodata=np.nan,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=np.nan,
                        resampling=Resampling.nearest,
                    )
                    dst_stack[start:end] = dst_chunk
                    dst_valid_stack[start:end] = np.isfinite(dst_chunk)
                else:
                    # Normalized-convolution mask-aware bilinear resampling:
                    # reproject (val * mask) and mask separately, then divide by weight.
                    w_src = src_valid[start:end].astype(np.float32)
                    val_src = np.where(src_valid[start:end], src_conv[start:end], 0.0).astype(
                        np.float32
                    )
                    num_dst = np.zeros(
                        (end - start, dst_height, dst_width), dtype=np.float32
                    )
                    den_dst = np.zeros(
                        (end - start, dst_height, dst_width), dtype=np.float32
                    )
                    reproject(
                        source=val_src,
                        destination=num_dst,
                        src_transform=src.transform,
                        src_crs=eff_crs,
                        src_nodata=None,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=None,
                        resampling=Resampling.bilinear,
                    )
                    reproject(
                        source=w_src,
                        destination=den_dst,
                        src_transform=src.transform,
                        src_crs=eff_crs,
                        src_nodata=None,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=None,
                        resampling=Resampling.bilinear,
                    )
                    ok = den_dst > np.float32(1e-6)
                    dst_chunk = np.full_like(num_dst, np.nan, dtype=np.float32)
                    dst_chunk[ok] = num_dst[ok] / den_dst[ok]
                    dst_stack[start:end] = dst_chunk
                    dst_valid_stack[start:end] = ok & np.isfinite(dst_chunk)

            # 4. Clamp tiny float32 interpolation overshoot strictly within epsilon of bounds
            if not is_categorical and dst_valid_stack.any():
                if valid_min is not None:
                    tiny_lo = dst_valid_stack & (dst_stack < np.float32(valid_min)) & (
                        dst_stack >= np.float32(valid_min) - 1e-4
                    )
                    dst_stack[tiny_lo] = np.float32(valid_min)
                if valid_max is not None:
                    tiny_hi = dst_valid_stack & (dst_stack > np.float32(valid_max)) & (
                        dst_stack <= np.float32(valid_max) + 1e-4
                    )
                    dst_stack[tiny_hi] = np.float32(valid_max)

            out_data = dst_stack
            out_valid = dst_valid_stack

            # 5. Post-reprojection scientific validation
            _post_reproject_validate(
                arr=out_data,
                valid_mask=out_valid,
                canonical_name=canonical_name or tif_path.stem,
                is_categorical=is_categorical,
                source_unique_values=src_unique,
                valid_min=valid_min,
                valid_max=valid_max,
            )

    return out_data, out_valid, native_res, used_crs_override, n_source_masked


class PyroStackAdapter(BaseDatasetAdapter):
    """Loads a single PyroStack incident directory into a canonical 64x64 @ 100m sample."""

    def __init__(
        self,
        config: AdapterConfig,
        registry: FeatureRegistry | None = None,
    ) -> None:
        super().__init__(config)
        self.registry = registry or FeatureRegistry.load()

    def load_sample(
        self,
        source: Path,
        event_id: str | None = None,
        year: int | None = None,
        region: str | None = None,
        target_crs: str | None = None,
        grid_height: int | None = None,
        grid_width: int | None = None,
        resolution_m: float | None = None,
        max_weather_steps: int | None = None,
        max_fire_steps: int | None = None,
        anchor_strategy: str = "initial_ignition",
        ignition_lonlat: tuple[float, float] | None = None,
        min_valid_fraction: float = 0.0,
        observation_mode: ObservationMode = ObservationMode.HISTORICAL_HINDCAST,
        forecast_issue_time_utc: str | None = None,
        initial_pixel: tuple[int,int] | None = None,
    ) -> CanonicalSample:
        incident_dir = Path(source).resolve()
        if not incident_dir.is_dir():
            raise FileNotFoundError(f"PyroStack incident directory not found: {incident_dir}")

        eid = event_id or incident_dir.name
        ft_path = incident_dir / "fire_times.csv"
        if not ft_path.is_file():
            raise SchemaValidationError(f"Missing fire_times.csv for incident {eid}")

        ft_df = pd.read_csv(ft_path)
        if "time" not in ft_df.columns or "feds" not in ft_df.columns:
            raise SchemaValidationError(f"Invalid fire_times.csv schema for incident {eid}")

        ts_all = pd.to_datetime(ft_df["time"], utc=True, errors="coerce")
        if ts_all.isna().any():
            raise SchemaValidationError(f"Unparseable timestamps in fire_times.csv for {eid}")
        feds_mask = ft_df["feds"].astype(bool).to_numpy()
        weather_ts = [t.isoformat() for t in ts_all.tolist()]
        fire_ts = [t.isoformat() for t in ts_all[feds_mask].tolist()]
        if len(fire_ts) == 0:
            raise SchemaValidationError(f"Incident {eid} has zero FEDS fire observations")

        # Strict operational forecast anti-leakage guard: reject future timestamps
        w_indices = list(range(1, len(weather_ts) + 1))
        f_indices = list(range(1, len(fire_ts) + 1))
        if observation_mode == ObservationMode.OPERATIONAL_FORECAST:
            if not forecast_issue_time_utc:
                raise SchemaValidationError(
                    "forecast_issue_time_utc is required when observation_mode='operational_forecast'"
                )
            issue_ts = pd.to_datetime(forecast_issue_time_utc, utc=True)
            f_keep = [i for i, t in enumerate(fire_ts) if pd.to_datetime(t, utc=True) <= issue_ts]
            w_keep = [i for i, t in enumerate(weather_ts) if pd.to_datetime(t, utc=True) <= issue_ts]
            if not f_keep:
                raise SchemaValidationError(
                    f"No fire observations <= forecast_issue_time_utc ({forecast_issue_time_utc}) for {eid}"
                )
            f_indices = [f_indices[i] for i in f_keep]
            fire_ts = [fire_ts[i] for i in f_keep]
            w_indices = [w_indices[i] for i in w_keep]
            weather_ts = [weather_ts[i] for i in w_keep]

        # Optional deterministic truncation (never alters ordering or timestamps)
        if max_weather_steps is not None:
            w_indices = w_indices[:max_weather_steps]
            weather_ts = weather_ts[:max_weather_steps]
        if max_fire_steps is not None:
            f_indices = f_indices[:max_fire_steps]
            fire_ts = fire_ts[:max_fire_steps]

        yr = year if year is not None else int(ts_all.iloc[0].year)
        reg = region or ("AK" if eid[:2].upper() == "AK" else "CONUS")

        layers = resolve_pyrostack_layers(incident_dir)
        if "farea" not in layers:
            raise SchemaValidationError(f"Incident {eid} missing required fire layer 'farea'")

        crs = target_crs or self.config.grid.target_crs
        h = grid_height or self.config.grid.height or GRID_HEIGHT
        w = grid_width or self.config.grid.width or GRID_WIDTH
        res = resolution_m or self.config.grid.resolution_m or SPATIAL_RESOLUTION_M

        anchor_x, anchor_y, anchor_note = _compute_initial_anchor_xy(
            incident_dir=incident_dir,
            farea_path=layers["farea"],
            target_crs=crs,
            ignition_lonlat=ignition_lonlat,
            anchor_strategy=anchor_strategy,
            window=(h, w, res),
            known_local_cs_substring=self.config.known_local_cs_substring,
            known_local_cs_crs_override=self.config.known_local_cs_crs_override,
        )
        if initial_pixel is not None:
            # Optional disconnected-component window. Verify against band 1 only.
            with rasterio.open(layers["farea"]) as src:
                row, col = initial_pixel
                if (str(src.crs) != crs or not (0 <= row < src.height and 0 <= col < src.width)
                        or not (src.read(1, masked=True).filled(0)[row,col] > 0)):
                    raise SchemaValidationError("Expected an observed band-1 pixel in target CRS")
                anchor_x, anchor_y = src.xy(row,col)
                anchor_note = "earliest_feds_band1_pixel"
        # Snap top-left corner to exact grid multiples around initial anchor
        half_w = 0.5 * w * res
        half_h = 0.5 * h * res
        left = math.floor((anchor_x - half_w) / res) * res
        top = math.ceil((anchor_y + half_h) / res) * res
        dst_transform = from_origin(left, top, res, res)
        bounds = (left, top - h * res, left + w * res, top)

        layer_prov: dict[str, LayerProvenance] = {}
        any_crs_override = False
        range_masked_counts: dict[str, int] = {}

        def _process_group(
            mapping: dict[str, FeatureMappingRule],
            band_idx: list[int],
            is_static: bool,
        ) -> tuple[list[str], np.ndarray, np.ndarray]:
            nonlocal any_crs_override
            names: list[str] = []
            arrays: list[np.ndarray] = []
            masks: list[np.ndarray] = []
            for src_key, rule in mapping.items():
                if src_key not in layers:
                    continue
                spec = self.registry.features.get(rule.canonical)
                resamp = spec.resampling if spec else "bilinear"
                units = spec.canonical_units if spec else "unknown"
                is_cat = spec.is_categorical if spec else False
                arr, mask, measured_res, used_ov, n_masked = _reproject_layer_to_grid(
                    tif_path=layers[src_key],
                    band_indices=band_idx,
                    dst_crs=crs,
                    dst_transform=dst_transform,
                    dst_height=h,
                    dst_width=w,
                    resampling_name=resamp,
                    conversion=rule.conversion,
                    known_local_cs_substring=self.config.known_local_cs_substring,
                    known_local_cs_crs_override=self.config.known_local_cs_crs_override,
                    valid_min=spec.valid_min if spec else None,
                    valid_max=spec.valid_max if spec else None,
                    is_categorical=is_cat,
                    canonical_name=rule.canonical,
                )
                any_crs_override = any_crs_override or used_ov
                if n_masked > 0:
                    range_masked_counts[rule.canonical] = n_masked
                native_res = rule.native_spatial_res_m or measured_res
                vf = float(mask.mean()) if mask.size > 0 else 0.0
                layer_prov[rule.canonical] = LayerProvenance(
                    canonical_name=rule.canonical,
                    source_name=layers[src_key].name,
                    source_dataset=self.config.dataset_name,
                    units=units,
                    native_spatial_res_m=native_res,
                    native_temporal_res_hours=rule.native_temporal_res_hours,
                    grid_res_m=res,
                    is_categorical=is_cat,
                    is_upsampled=(native_res > res * 1.05),
                    is_downsampled=(native_res < res * 0.95),
                    temporal_origin=TemporalOrigin.OBSERVED_NATIVE,
                    valid_fraction=vf,
                    fill_policy="nan_masked",
                )
                names.append(rule.canonical)
                arrays.append(arr[0] if is_static else arr)
                masks.append(mask[0] if is_static else mask)

            if not names:
                shape = (0, h, w) if is_static else (len(band_idx), 0, h, w)
                return names, np.empty(shape, dtype=np.float32), np.empty(shape, dtype=bool)
            axis = 0 if is_static else 1
            return names, np.stack(arrays, axis=axis), np.stack(masks, axis=axis)

        s_names, s_data, s_mask = _process_group(self.config.static_mapping, [1], is_static=True)
        w_names, w_data, w_mask = _process_group(
            self.config.weather_mapping, w_indices, is_static=False
        )
        f_names, f_data, f_mask = _process_group(
            self.config.fire_mapping, f_indices, is_static=False
        )

        # Enforce minimum valid fraction on required non-circular static layers.
        # (Flat terrain with slope == 0 deg legitimately has undefined aspect_deg = NaN.)
        for req_name in self.config.required_fields.get("static", []):
            if req_name == "aspect_deg":
                continue
            if req_name in layer_prov and layer_prov[req_name].valid_fraction < min_valid_fraction:
                raise SchemaValidationError(
                    f"Incident {eid} layer '{req_name}' valid fraction "
                    f"{layer_prov[req_name].valid_fraction:.3f} < threshold {min_valid_fraction:.3f}"
                )

        # Explicit valid simulation domain mask (requires valid elevation & slope & fire observation)
        valid_domain_mask = np.ones((h, w), dtype=bool)
        for req_s in ("elevation_m", "slope_deg"):
            if req_s in s_names:
                valid_domain_mask &= s_mask[s_names.index(req_s)]
        if "fire_area" in f_names:
            fi_idx = f_names.index("fire_area")
            valid_domain_mask &= f_mask[:, fi_idx].all(axis=0)
            domain_integrity = _compute_domain_integrity(
                farea_path=layers["farea"],
                farea_in_domain=f_data[:, fi_idx],
                farea_in_domain_valid=f_mask[:, fi_idx],
                valid_domain_mask=valid_domain_mask,
                fire_band_indices=f_indices,
                grid_res_m=res,
                known_local_cs_substring=self.config.known_local_cs_substring,
                known_local_cs_crs_override=self.config.known_local_cs_crs_override,
            )
        else:
            domain_integrity = None

        init_mode_map = {
            "earliest_feds_band1_pixel": InitializationMode.OBSERVED_PIXEL,
            "earliest_feds_band1_centroid": InitializationMode.EARLIEST_OBSERVATION_CENTROID,
            "external_initial_point": InitializationMode.EXTERNAL_INITIAL_POINT,
            "raster_center_fallback_empty_band1": InitializationMode.RASTER_CENTER_FALLBACK,
        }
        init_mode = init_mode_map.get(anchor_note, InitializationMode.EARLIEST_OBSERVATION_CENTROID)

        metadata = CanonicalSampleMetadata(
            schema_version=self.config.schema_version,
            sample_id=f"pyrostack_{eid}_g{h}x{w}_{int(res)}m",
            incident_id=eid,
            source_dataset=self.config.dataset_name,
            sample_origin=SampleOrigin.HISTORICAL_OBSERVATION,
            observation_mode=observation_mode,
            forecast_issue_time_utc=forecast_issue_time_utc,
            initialization_mode=init_mode,
            year=yr,
            region=reg,
            spatial=SpatialMetadata(
                crs=crs,
                height=h,
                width=w,
                resolution_m=res,
                transform=(
                    float(dst_transform.a),
                    float(dst_transform.b),
                    float(dst_transform.c),
                    float(dst_transform.d),
                    float(dst_transform.e),
                    float(dst_transform.f),
                ),
                bounds=bounds,
                window_anchor_strategy=anchor_strategy,
                anchor_x=anchor_x,
                anchor_y=anchor_y,
            ),
            domain_integrity=domain_integrity,
            time_step_minutes=self.config.grid.time_step_minutes,
            fire_timestamps_utc=fire_ts,
            weather_timestamps_utc=weather_ts,
            fire_temporal_origin=TemporalOrigin.OBSERVED_NATIVE,
            weather_temporal_origin=TemporalOrigin.OBSERVED_NATIVE,
            static_channels=s_names,
            weather_channels=w_names,
            fire_channels=f_names,
            layer_provenance=layer_prov,
            notes=[
                f"window_anchor_source={anchor_note}",
                f"initialization_mode={init_mode.value} (NOT true physical ignition point)",
                (
                    f"crs_override_applied=LOCAL_CS('{self.config.known_local_cs_substring}')"
                    f"->{self.config.known_local_cs_crs_override}"
                    if any_crs_override
                    else "crs_override_applied=false"
                ),
                (
                    f"source_pre_reproject_range_masked_cells={range_masked_counts}"
                    if range_masked_counts
                    else "source_pre_reproject_range_masked_cells=none"
                ),
                "Mask-aware normalized bilinear resampling applied to continuous layers; "
                "nearest-neighbor verified for categorical and circular layers.",
                "Native weather (1h, 600m/9km) and fire (12h, 300m) resolutions preserved; "
                "not interpolated to 10-minute ground truth.",
            ],
        )

        validate_canonical_arrays(
            metadata=metadata,
            static_data=s_data,
            static_valid_mask=s_mask,
            weather_data=w_data,
            weather_valid_mask=w_mask,
            fire_data=f_data,
            fire_valid_mask=f_mask,
            required_static=tuple(self.config.required_fields.get("static", [])),
            required_weather=tuple(self.config.required_fields.get("weather", [])),
            required_fire=tuple(self.config.required_fields.get("fire", [])),
        )

        return CanonicalSample(
            metadata=metadata,
            static_data=s_data,
            static_valid_mask=s_mask,
            weather_data=w_data,
            weather_valid_mask=w_mask,
            fire_data=f_data,
            fire_valid_mask=f_mask,
            valid_domain_mask=valid_domain_mask,
        )
