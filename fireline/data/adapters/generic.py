"""Config-driven generic geospatial adapter for unseen organizer datasets."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.transform import from_origin

from fireline.data.adapters.base import (
    AdapterConfig,
    BaseDatasetAdapter,
    CanonicalSample,
    FeatureMappingRule,
)
from fireline.data.adapters.pyrostack import _reproject_layer_to_grid
from fireline.data.feature_registry import FeatureRegistry
from fireline.data.schema import (
    CanonicalSampleMetadata,
    LayerProvenance,
    SampleOrigin,
    SchemaValidationError,
    SpatialMetadata,
    TemporalOrigin,
    validate_canonical_arrays,
)


class GenericGeoAdapter(BaseDatasetAdapter):
    """Ingests arbitrary GeoTIFF bundles described by an `AdapterConfig` YAML.

    Never assumes fixed filenames, CRS, or units. Fails loudly with
    `SchemaValidationError` when essential scientific inputs are missing.
    """

    def __init__(
        self,
        config: AdapterConfig,
        registry: FeatureRegistry | None = None,
    ) -> None:
        super().__init__(config)
        self.registry = registry or FeatureRegistry.load()

    def load_sample(
        self,
        source: dict[str, Path],
        incident_id: str = "unknown_incident",
        year: int = 2026,
        fire_timestamps_utc: list[str] | None = None,
        weather_timestamps_utc: list[str] | None = None,
        sample_origin: SampleOrigin = SampleOrigin.HISTORICAL_OBSERVATION,
        anchor_xy: tuple[float, float] | None = None,
    ) -> CanonicalSample:
        """Load a dict mapping organizer source_key -> GeoTIFF path."""
        if not source:
            raise SchemaValidationError("No input raster files provided to GenericGeoAdapter")

        # Validate required fields are actually provided BEFORE loading rasters
        def _missing_required(
            group: str, mapping: dict[str, FeatureMappingRule]
        ) -> list[str]:
            provided_canonical = {
                rule.canonical for key, rule in mapping.items() if key in source
            }
            return [
                req
                for req in self.config.required_fields.get(group, [])
                if req not in provided_canonical
            ]

        miss_s = _missing_required("static", self.config.static_mapping)
        miss_w = _missing_required("weather", self.config.weather_mapping)
        miss_f = _missing_required("fire", self.config.fire_mapping)
        if miss_s or miss_w or miss_f:
            raise SchemaValidationError(
                f"Organizer dataset '{self.config.dataset_name}' is missing required fields — "
                f"static: {miss_s}, weather: {miss_w}, fire: {miss_f}. "
                "Update the adapter YAML mapping or supply the missing rasters; "
                "missing scientific inputs are never silently fabricated."
            )

        # Infer target grid bounds from the first available raster with CRS
        ref_path = next(iter(source.values()))
        with rasterio.open(ref_path) as ref:
            if ref.crs is None:
                raise SchemaValidationError(f"Reference raster is missing CRS: {ref_path}")
            crs = self.config.grid.target_crs or str(ref.crs)
            if anchor_xy is not None:
                cx, cy = anchor_xy
            else:
                cx = 0.5 * (ref.bounds.left + ref.bounds.right)
                cy = 0.5 * (ref.bounds.bottom + ref.bounds.top)

        h, w = self.config.grid.height, self.config.grid.width
        res = self.config.grid.resolution_m
        left = math.floor((cx - 0.5 * w * res) / res) * res
        top = math.ceil((cy + 0.5 * h * res) / res) * res
        dst_transform = from_origin(left, top, res, res)
        bounds = (left, top - h * res, left + w * res, top)

        layer_prov: dict[str, LayerProvenance] = {}

        def _load_group(
            mapping: dict[str, FeatureMappingRule],
            timestamps: list[str] | None,
            is_static: bool,
        ) -> tuple[list[str], np.ndarray, np.ndarray, list[str]]:
            names: list[str] = []
            arrays: list[np.ndarray] = []
            masks: list[np.ndarray] = []
            resolved_ts: list[str] = list(timestamps) if timestamps is not None else []
            for src_key, rule in mapping.items():
                if src_key not in source:
                    continue
                path = Path(source[src_key])
                with rasterio.open(path) as src:
                    band_count = src.count
                band_idx = [1] if is_static else list(range(1, band_count + 1))
                if not is_static and not resolved_ts:
                    resolved_ts = [f"step_{i}" for i in range(band_count)]
                if not is_static and len(resolved_ts) != band_count:
                    raise SchemaValidationError(
                        f"Band count mismatch for '{src_key}' ({path.name}): "
                        f"raster has {band_count} bands, but {len(resolved_ts)} timestamps provided"
                    )
                spec = self.registry.features.get(rule.canonical)
                resamp = spec.resampling if spec else "bilinear"
                units = spec.canonical_units if spec else "unknown"
                is_cat = spec.is_categorical if spec else False
                arr, mask, measured_res, _, _ = _reproject_layer_to_grid(
                    tif_path=path,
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
                native_res = rule.native_spatial_res_m or measured_res
                layer_prov[rule.canonical] = LayerProvenance(
                    canonical_name=rule.canonical,
                    source_name=path.name,
                    source_dataset=self.config.dataset_name,
                    units=units,
                    native_spatial_res_m=native_res,
                    native_temporal_res_hours=rule.native_temporal_res_hours,
                    grid_res_m=res,
                    is_categorical=is_cat,
                    is_upsampled=(native_res > res * 1.05),
                    is_downsampled=(native_res < res * 0.95),
                    temporal_origin=TemporalOrigin.OBSERVED_NATIVE,
                    valid_fraction=float(mask.mean()) if mask.size else 0.0,
                    fill_policy="nan_masked",
                )
                names.append(rule.canonical)
                arrays.append(arr[0] if is_static else arr)
                masks.append(mask[0] if is_static else mask)

            if not names:
                shape = (0, h, w) if is_static else (0, 0, h, w)
                return names, np.empty(shape, dtype=np.float32), np.empty(shape, dtype=bool), resolved_ts
            axis = 0 if is_static else 1
            return names, np.stack(arrays, axis=axis), np.stack(masks, axis=axis), resolved_ts

        s_names, s_data, s_mask, _ = _load_group(self.config.static_mapping, None, True)
        w_names, w_data, w_mask, w_ts = _load_group(
            self.config.weather_mapping, weather_timestamps_utc, False
        )
        f_names, f_data, f_mask, f_ts = _load_group(
            self.config.fire_mapping, fire_timestamps_utc, False
        )

        meta = CanonicalSampleMetadata(
            schema_version=self.config.schema_version,
            sample_id=f"{self.config.adapter_name}_{incident_id}_g{h}x{w}_{int(res)}m",
            incident_id=incident_id,
            source_dataset=self.config.dataset_name,
            sample_origin=sample_origin,
            year=year,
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
                window_anchor_strategy="configured_anchor",
                anchor_x=cx,
                anchor_y=cy,
            ),
            time_step_minutes=self.config.grid.time_step_minutes,
            fire_timestamps_utc=f_ts,
            weather_timestamps_utc=w_ts,
            static_channels=s_names,
            weather_channels=w_names,
            fire_channels=f_names,
            layer_provenance=layer_prov,
        )

        validate_canonical_arrays(
            metadata=meta,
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
            metadata=meta,
            static_data=s_data,
            static_valid_mask=s_mask,
            weather_data=w_data,
            weather_valid_mask=w_mask,
            fire_data=f_data,
            fire_valid_mask=f_mask,
        )
