"""Phase 1.1 comprehensive scientific & engineering verification tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

from fireline.core.config import FirelineConfig, resolve_repo_root
from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import (
    PyroStackAdapter,
    _reproject_layer_to_grid,
)
from fireline.data.compact_storage import load_compact_sample, save_compact_sample
from fireline.data.feature_registry import (
    VALID_FBFM13_CODES,
    VALID_FBFM40_CODES,
    FeatureRegistry,
    deaccumulate_era5_tp,
    wind_met_to_uv,
)
from fireline.data.schema import (
    InitializationMode,
    ObservationMode,
    SchemaValidationError,
)
from fireline.data.splits_v2 import build_splits_v2


def _write_tif(
    path: Path,
    arr: np.ndarray,
    crs: str = "EPSG:5070",
    res: float = 100.0,
    nodata: float | None = np.nan,
) -> None:
    if arr.ndim == 2:
        arr = arr[None, ...]
    c, h, w = arr.shape
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=h,
        width=w,
        count=c,
        dtype=arr.dtype,
        crs=crs,
        transform=from_origin(0.0, h * res, res, res),
        nodata=nodata if np.issubdtype(arr.dtype, np.floating) else nodata,
    ) as dst:
        dst.write(arr)


def test_pre_reproject_sentinel_masking_prevents_bleeding(tmp_path: Path) -> None:
    """A -10000 sentinel adjacent to valid 10.0 values MUST NOT corrupt bilinear interpolation."""
    src = np.full((10, 10), 10.0, dtype=np.float32)
    src[:, 5:] = -10000.0  # Unmarked sentinel covering right half
    tif = tmp_path / "cbd_sentinel.tif"
    _write_tif(tif, src, res=30.0, nodata=np.nan)

    dst_tr = from_origin(0.0, 300.0, 50.0, 50.0)
    data, valid, _, _, n_masked = _reproject_layer_to_grid(
        tif_path=tif,
        band_indices=[1],
        dst_crs="EPSG:5070",
        dst_transform=dst_tr,
        dst_height=6,
        dst_width=6,
        resampling_name="bilinear",
        conversion="landfire_cbd_to_kg_m3",
        valid_min=0.0,
        valid_max=5.0,
        is_categorical=False,
        canonical_name="canopy_bulk_density_kg_m3",
    )
    assert n_masked == 50  # Right half 10x5 masked BEFORE interpolation
    assert valid.any()
    # Every valid output pixel MUST equal 10.0 * 0.01 = 0.10 kg/m^3 with ZERO sentinel bleed
    assert np.allclose(data[valid], 0.10, atol=1e-4)


def test_categorical_resampling_preserves_exact_codes(tmp_path: Path) -> None:
    """Nearest resampling of FBFM40 MUST never invent intermediate class IDs."""
    src = np.array([[101, 101, 181, 181], [101, 142, 181, 203], [91, 91, 189, 189], [98, 99, 101, 203]], dtype=np.float32)
    tif = tmp_path / "fbfm40.tif"
    _write_tif(tif, src, res=30.0, nodata=np.nan)
    dst_tr = from_origin(0.0, 120.0, 20.0, 20.0)
    data, valid, _, _, _ = _reproject_layer_to_grid(
        tif_path=tif,
        band_indices=[1],
        dst_crs="EPSG:5070",
        dst_transform=dst_tr,
        dst_height=6,
        dst_width=6,
        resampling_name="nearest",
        conversion="identity",
        is_categorical=True,
        canonical_name="fuel_model_40",
    )
    assert set(np.unique(data[valid]).astype(int)).issubset({91, 98, 99, 101, 142, 181, 189, 203})
    assert set(np.unique(data[valid]).astype(int)).issubset(VALID_FBFM40_CODES)
    assert 1 in VALID_FBFM13_CODES and 99 in VALID_FBFM13_CODES


def test_nodata_propagation_and_mask_aware_bilinear(tmp_path: Path) -> None:
    """Explicit GeoTIFF nodata value (-9999) propagates to valid_mask=False without biasing neighbors."""
    src = np.full((6, 6), 25.0, dtype=np.float32)
    src[0:2, :] = -9999.0
    tif = tmp_path / "elev.tif"
    _write_tif(tif, src, res=100.0, nodata=-9999.0)
    dst_tr = from_origin(0.0, 600.0, 100.0, 100.0)
    data, valid, _, _, _ = _reproject_layer_to_grid(
        tif_path=tif,
        band_indices=[1],
        dst_crs="EPSG:5070",
        dst_transform=dst_tr,
        dst_height=6,
        dst_width=6,
        resampling_name="bilinear",
        conversion="identity",
        valid_min=-500.0,
        valid_max=9000.0,
        canonical_name="elevation_m",
    )
    assert not valid[0, 0:2, :].any()
    assert valid[0, 2:, :].all()
    assert np.allclose(data[0, 2:, :], 25.0, atol=1e-4)


def test_circular_wind_direction_and_uv_convention(tmp_path: Path) -> None:
    """Verify RTMA meteorological FROM convention + nearest resampling across 0/360 seam."""
    # North (0), East (90), South (180), West (270), North (360)
    spd = np.full(5, 10.0, dtype=np.float32)
    deg = np.array([0.0, 90.0, 180.0, 270.0, 360.0], dtype=np.float32)
    u, v = wind_met_to_uv(spd, deg)
    assert np.allclose(u, [0.0, -10.0, 0.0, 10.0, 0.0], atol=1e-4)
    assert np.allclose(v, [-10.0, 0.0, 10.0, 0.0, -10.0], atol=1e-4)

    # Nearest resampling across 1 deg / 359 deg seam must NOT produce 180 deg!
    wd = np.array([[1.0, 359.0], [1.0, 359.0]], dtype=np.float32)
    tif = tmp_path / "wd.tif"
    _write_tif(tif, wd, res=100.0, nodata=np.nan)
    data, valid, _, _, _ = _reproject_layer_to_grid(
        tif_path=tif,
        band_indices=[1],
        dst_crs="EPSG:5070",
        dst_transform=from_origin(0.0, 200.0, 50.0, 50.0),
        dst_height=4,
        dst_width=4,
        resampling_name="nearest",
        conversion="identity",
        valid_min=0.0,
        valid_max=360.0,
        canonical_name="wind_dir_deg",
    )
    assert set(np.unique(data[valid]).tolist()).issubset({1.0, 359.0})


def test_deaccumulate_era5_tp_reset_at_01_utc() -> None:
    """Verify ERA5-Land daily cumulative tp de-accumulates properly and preserves unknown t=0."""
    # Starts at 00:00 UTC (mid-accumulation -> t=0 is NaN), resets at 01:00 UTC
    cum_tp = np.array([2.0, 0.5, 1.5, 1.5, 3.0], dtype=np.float32)
    hrs = np.array([0, 1, 2, 3, 4], dtype=int)
    inc = deaccumulate_era5_tp(cum_tp, hrs, reset_hour_utc=1)
    assert np.isnan(inc[0])
    assert np.allclose(inc[1:], [0.5, 1.0, 0.0, 1.5], atol=1e-5)


def test_splits_v2_prevents_2024_and_burnmd_leakage() -> None:
    """Geographic dev split MUST exclude 2024 and keep ALL BurnMD-2019 overlaps out of val/test."""
    inv = pd.DataFrame(
        [
            {"event_id": "CA2019_BM", "year": 2019, "state": "CA", "region": "CONUS", "incid_type": "Wildfire", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 5, "temporal_aligned": True, "farea_burned_px_final": 40, "duration_hours": 80.0, "missing_layers": ""},
            {"event_id": "TX2019_PS", "year": 2019, "state": "TX", "region": "CONUS", "incid_type": "Prescribed Fire", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 3, "temporal_aligned": True, "farea_burned_px_final": 20, "duration_hours": 72.0, "missing_layers": ""},
            {"event_id": "FL2023_RX", "year": 2023, "state": "FL", "region": "CONUS", "incid_type": "Prescribed Fire", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 4, "temporal_aligned": True, "farea_burned_px_final": 30, "duration_hours": 72.0, "missing_layers": ""},
            {"event_id": "OR2024_WF", "year": 2024, "state": "OR", "region": "CONUS", "incid_type": "Wildfire", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 6, "temporal_aligned": True, "farea_burned_px_final": 50, "duration_hours": 96.0, "missing_layers": ""},
            {"event_id": "AK2019_AK", "year": 2019, "state": "AK", "region": "AK", "incid_type": "Wildfire", "has_fire_times": True, "n_corrupt_files": 0, "n_feds_steps": 10, "temporal_aligned": True, "farea_burned_px_final": 100, "duration_hours": 150.0, "missing_layers": "roads"},
        ]
    )
    bm = {"pyrostack_2019_overlap_matches": [{"pyrostack_event_id": "CA2019_BM"}]}
    sdf, man = build_splits_v2(inv, burnmd_audit=bm)
    assert man["leakage_checks"]["locked_2024_in_geo_dev"] == 0
    assert man["leakage_checks"]["burnmd_2019_in_chrono_val_or_test"] == 0
    assert man["leakage_checks"]["burnmd_2019_in_geo_dev_val_or_test"] == 0
    assert sdf.loc[sdf["event_id"] == "OR2024_WF", "split_geo_dev_2019_2023"].iloc[0] == "locked_2024_excluded"
    assert sdf.loc[sdf["event_id"] == "AK2019_AK", "conus_weather_ready"].iloc[0] == False  # noqa: E712
    assert man["cohorts"]["wildfire_only"]["total_incidents"] == 2
    assert man["cohorts"]["wildfire_only"]["total_feds_obs_pairs"] == 9  # (5-1)+(6-1)
    assert man["cohorts"]["prescribed_only"]["total_incidents"] == 2
    assert man["cohorts"]["prescribed_only"]["total_feds_obs_pairs"] == 5  # (3-1)+(4-1)


def test_real_pyrostack_integration_forecast_guard_and_compact_roundtrip(tmp_path: Path) -> None:
    """End-to-end integration test on a real local PyroStack CONUS cube (if present)."""
    root = resolve_repo_root()
    real_inc = root / "datasets/PyroStack/fires_2019/cubes/CA3433711905320191031"
    if not real_inc.is_dir():
        pytest.skip("Local PyroStack dataset not available")

    adapter_cfg = AdapterConfig.load(root / "configs/adapters/pyrostack.yaml")
    registry = FeatureRegistry.load()
    adapter = PyroStackAdapter(adapter_cfg, registry)

    # 1. Hindcast load + domain integrity + boundary clipping + valid_domain_mask
    sample = adapter.load_sample(source=real_inc, event_id="CA3433711905320191031", year=2019, region="CONUS")
    assert sample.metadata.initialization_mode == InitializationMode.EARLIEST_OBSERVATION_CENTROID
    assert sample.metadata.observation_mode == ObservationMode.HISTORICAL_HINDCAST
    assert sample.valid_domain_mask is not None and sample.valid_domain_mask.shape == (64, 64)
    assert sample.metadata.domain_integrity is not None
    assert sample.metadata.domain_integrity.valid_domain_fraction > 0.5
    assert sample.metadata.domain_integrity.total_incident_final_burned_area_km2 > 0
    assert sample.metadata.domain_integrity.in_domain_area_fraction <= 1.0

    # 2. Forecast mode rejects timestamps after forecast_issue_time_utc
    t_first = sample.metadata.fire_timestamps_utc[0]
    fcst = adapter.load_sample(
        source=real_inc,
        event_id="CA3433711905320191031",
        year=2019,
        region="CONUS",
        observation_mode=ObservationMode.OPERATIONAL_FORECAST,
        forecast_issue_time_utc=t_first,
    )
    assert len(fcst.metadata.fire_timestamps_utc) == 1
    assert all(
        pd.to_datetime(t, utc=True) <= pd.to_datetime(t_first, utc=True)
        for t in fcst.metadata.weather_timestamps_utc
    )

    # 3. Reject non-initial anchor strategy
    with pytest.raises(SchemaValidationError, match="window_anchor_strategy"):
        adapter.load_sample(
            source=real_inc, event_id="CA3433711905320191031", anchor_strategy="final_perimeter"
        )

    # 4. Compact native-res weather roundtrip (float32) preserves domain mask & valid weather
    p32, m32 = save_compact_sample(sample, real_inc, adapter_cfg, registry, tmp_path, "float32")
    loaded = load_compact_sample(p32, m32, resample_weather=True, registry=registry)
    assert loaded["metadata"]["storage_format"] in ("compact_v1", "compact_v1_cropped")
    assert "operational_domain_mask" in loaded["arrays"]
    assert "eval_fire_valid_mask" in loaded["arrays"]
    assert "valid_domain_mask" in loaded["arrays"]
    assert loaded["arrays"]["weather_data_resampled"].shape[2:] == (64, 64)
    assert loaded["arrays"]["weather_valid_mask_resampled"].any()


def test_real_pyrostack_missing_required_wind_fails_loudly(monkeypatch) -> None:
    """Exercise missing winds on development data without probing the locked year."""
    from fireline.data.adapters import pyrostack
    root = resolve_repo_root()
    cube = root / "datasets/PyroStack/fires_2019/cubes/CA3433711905320191031"
    if not cube.is_dir():
        pytest.skip("Local development incident not available")
    layers = pyrostack.resolve_pyrostack_layers(cube)
    del layers["ws"], layers["wd"]
    monkeypatch.setattr(pyrostack, "resolve_pyrostack_layers", lambda _: layers)
    adapter = PyroStackAdapter(AdapterConfig.load(root / "configs/adapters/pyrostack.yaml"))
    with pytest.raises(SchemaValidationError, match="Missing required scientific fields"):
        adapter.load_sample(source=cube, year=2019, region="CONUS")


def test_separated_clusters_anchor_on_observation(tmp_path):
    from fireline.data.adapters.pyrostack import _compute_initial_anchor_xy
    f = tmp_path / "farea.tif"
    mask = np.zeros((2, 100, 100), np.float32)
    mask[0, [10, 90], 50] = 1
    mask[1, 50, 50] = 1
    _write_tif(f, mask)
    x, y, source = _compute_initial_anchor_xy(tmp_path, f, "EPSG:5070", window=(64, 64, 100))
    assert (x, y, source) == (5050, 8950, "earliest_feds_band1_pixel")
