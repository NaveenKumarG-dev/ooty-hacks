"""Tests for canonical schema validation, unit conversions, and generic adapter."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.generic import GenericGeoAdapter
from fireline.data.feature_registry import FeatureRegistry, convert_units
from fireline.data.schema import (
    CanonicalSampleMetadata,
    SampleOrigin,
    SchemaValidationError,
    SpatialMetadata,
    validate_canonical_arrays,
)


def _write_test_tif(path: Path, arr: np.ndarray, crs: str = "EPSG:5070", res: float = 100.0) -> None:
    if arr.ndim == 2:
        arr = arr[None, ...]
    count, h, w = arr.shape
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=h,
        width=w,
        count=count,
        dtype=arr.dtype,
        crs=crs,
        transform=from_origin(0.0, h * res, res, res),
        nodata=np.nan if np.issubdtype(arr.dtype, np.floating) else None,
    ) as dst:
        dst.write(arr)


def test_unit_conversions() -> None:
    assert np.isclose(convert_units(np.array([300.15]), "kelvin_to_celsius")[0], 27.0, atol=1e-3)
    assert np.isclose(convert_units(np.array([10.0]), "mph_to_ms")[0], 4.4704, atol=1e-4)
    assert np.isclose(convert_units(np.array([0.005]), "m_to_mm")[0], 5.0, atol=1e-4)
    assert np.isclose(convert_units(np.array([101325.0]), "pa_to_hpa")[0], 1013.25, atol=1e-2)
    assert np.isclose(convert_units(np.array([150.0]), "tenths_m_to_m")[0], 15.0, atol=1e-4)
    assert np.isclose(convert_units(np.array([12.0]), "landfire_cbd_to_kg_m3")[0], 0.12, atol=1e-4)
    assert np.array_equal(convert_units(np.array([0.0, 0.5, 2.0]), "binary_gt_zero"), [0.0, 1.0, 1.0])


def test_feature_registry_loads() -> None:
    reg = FeatureRegistry.load()
    assert "elevation_m" in reg.features
    assert "wind_speed_ms" in reg.features
    assert "fire_area" in reg.features
    assert reg.features["fuel_model_40"].resampling == "nearest"


def test_schema_rejects_nan_inside_valid_mask() -> None:
    meta = CanonicalSampleMetadata(
        sample_id="s1",
        incident_id="i1",
        source_dataset="test",
        sample_origin=SampleOrigin.HISTORICAL_OBSERVATION,
        year=2024,
        spatial=SpatialMetadata(
            crs="EPSG:5070",
            height=4,
            width=4,
            resolution_m=100.0,
            transform=(100.0, 0.0, 0.0, 0.0, -100.0, 400.0),
            bounds=(0.0, 0.0, 400.0, 400.0),
        ),
        fire_timestamps_utc=["2024-01-01T00:00:00+00:00"],
        weather_timestamps_utc=["2024-01-01T00:00:00+00:00"],
        static_channels=["elevation_m", "slope_deg", "aspect_deg"],
        weather_channels=["wind_speed_ms", "wind_dir_deg"],
        fire_channels=["fire_area"],
        layer_provenance={},
    )
    s = np.ones((3, 4, 4), dtype=np.float32)
    s[0, 0, 0] = np.nan
    sm = np.ones((3, 4, 4), dtype=bool)
    w = np.ones((1, 2, 4, 4), dtype=np.float32)
    wm = np.ones((1, 2, 4, 4), dtype=bool)
    f = np.zeros((1, 1, 4, 4), dtype=np.float32)
    fm = np.ones((1, 1, 4, 4), dtype=bool)

    with pytest.raises(SchemaValidationError, match="non-finite"):
        validate_canonical_arrays(meta, s, sm, w, wm, f, fm)


def test_generic_adapter_fails_on_missing_required_fields(tmp_path: Path) -> None:
    cfg = AdapterConfig.load(Path("configs/adapters/organizer_template.yaml"))
    adapter = GenericGeoAdapter(cfg)
    dem = tmp_path / "dem.tif"
    _write_test_tif(dem, np.full((64, 64), 1000.0, dtype=np.float32))

    with pytest.raises(SchemaValidationError, match="missing required fields"):
        adapter.load_sample({"dem": dem}, incident_id="org_001")


def test_generic_adapter_ingests_valid_synthetic_bundle(tmp_path: Path) -> None:
    cfg = AdapterConfig.load(Path("configs/adapters/organizer_template.yaml"))
    adapter = GenericGeoAdapter(cfg)

    files = {
        "dem": tmp_path / "dem.tif",
        "slope": tmp_path / "slope.tif",
        "aspect": tmp_path / "aspect.tif",
        "wind_speed": tmp_path / "ws.tif",
        "wind_direction": tmp_path / "wd.tif",
        "active_fire": tmp_path / "fire.tif",
    }
    _write_test_tif(files["dem"], np.full((64, 64), 1200.0, dtype=np.float32))
    _write_test_tif(files["slope"], np.full((64, 64), 12.0, dtype=np.float32))
    _write_test_tif(files["aspect"], np.full((64, 64), 180.0, dtype=np.float32))
    _write_test_tif(files["wind_speed"], np.full((2, 64, 64), 5.0, dtype=np.float32))
    _write_test_tif(files["wind_direction"], np.full((2, 64, 64), 225.0, dtype=np.float32))
    fire = np.zeros((2, 64, 64), dtype=np.float32)
    fire[0, 32, 32] = 1.0
    fire[1, 31:34, 31:34] = 1.0
    _write_test_tif(files["active_fire"], fire)

    sample = adapter.load_sample(
        source=files,
        incident_id="org_001",
        fire_timestamps_utc=["2026-06-01T00:00:00+00:00", "2026-06-01T00:10:00+00:00"],
        weather_timestamps_utc=["2026-06-01T00:00:00+00:00", "2026-06-01T00:10:00+00:00"],
    )
    assert sample.static_data.shape == (3, 64, 64)
    assert sample.weather_data.shape == (2, 2, 64, 64)
    assert sample.fire_data.shape == (2, 1, 64, 64)
    assert sample.metadata.spatial.resolution_m == 100.0
    assert sample.fire_data[1, 0].sum() == 9.0
