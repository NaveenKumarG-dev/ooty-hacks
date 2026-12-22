"""Tests for Phase 6.1 data-driven PREVENT (leakage controls, features, offline inference,
missing/invalid handling, determinism, OOD flags, and Phase 6 default preservation).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from fireline.prevent import (
    ALL_FEATURES,
    CORE_FEATURES,
    FORBIDDEN_LEAKAGE_FEATURES,
    LearnedPreventModel,
    compute_core_features,
    magnus_rh_and_vpd,
    select_prevent_model,
)
from fireline.prevent.eval import (
    ece_10bin,
    paired_bootstrap_delta,
    spatial_connected_folds,
    top_k_capture,
)


def _synthetic_grid(h: int = 16, w: int = 16) -> dict:
    rng = np.random.default_rng(42)
    return dict(
        fuel_model_40=rng.choice([101, 102, 142, 161, 181, 91], size=(h, w)).astype(np.float32),
        elevation_m=rng.uniform(200, 1200, size=(h, w)).astype(np.float32),
        slope_deg=rng.uniform(0, 35, size=(h, w)).astype(np.float32),
        aspect_deg=rng.uniform(0, 360, size=(h, w)).astype(np.float32),
        canopy_cover_pct=rng.uniform(0, 80, size=(h, w)).astype(np.float32),
        wind_speed_ms=rng.uniform(1, 12, size=(h, w)).astype(np.float32),
        wind_dir_from_deg=rng.uniform(0, 360, size=(h, w)).astype(np.float32),
        dead_fm_1h_pct=rng.uniform(3, 18, size=(h, w)).astype(np.float32),
        dead_fm_10h_pct=rng.uniform(5, 22, size=(h, w)).astype(np.float32),
        dead_fm_100h_pct=rng.uniform(8, 25, size=(h, w)).astype(np.float32),
        live_herb_fm_pct=rng.uniform(40, 160, size=(h, w)).astype(np.float32),
        live_woody_fm_pct=rng.uniform(60, 150, size=(h, w)).astype(np.float32),
        temperature_c=rng.uniform(12, 38, size=(h, w)).astype(np.float32),
        dewpoint_c=rng.uniform(-2, 18, size=(h, w)).astype(np.float32),
        surface_pressure_hpa=np.full((h, w), 950.0, dtype=np.float32),
        precip_24h_mm=rng.uniform(0, 3, size=(h, w)).astype(np.float32),
        day_of_year=200,
    )


def test_no_forbidden_leakage_features():
    assert not (set(ALL_FEATURES) & FORBIDDEN_LEAKAGE_FEATURES)
    assert not (set(CORE_FEATURES) & FORBIDDEN_LEAKAGE_FEATURES)
    assert set(CORE_FEATURES).issubset(set(ALL_FEATURES))


def test_magnus_rh_vpd_physical_bounds():
    rh, vpd = magnus_rh_and_vpd(np.array([25.0, 25.0, np.nan]), np.array([25.0, 5.0, 10.0]))
    assert rh[0] == pytest.approx(100.0, abs=0.2)
    assert vpd[0] == pytest.approx(0.0, abs=1e-4)
    assert 20.0 < rh[1] < 35.0
    assert vpd[1] > 1.5
    assert np.isnan(rh[2]) and np.isnan(vpd[2])


def test_compute_core_features_masks_nonburnable_and_flat_aspect():
    g = _synthetic_grid()
    g["fuel_model_40"][0, 0] = 91  # urban non-burnable
    g["slope_deg"][1, 1] = 0.0
    g["aspect_deg"][1, 1] = np.nan
    feats, ok, base = compute_core_features(**g, resolution_m=100.0)
    assert not ok[0, 0]
    assert ok[1, 1]
    assert feats["asp_valid"][1, 1] == 0.0
    assert feats["asp_sin"][1, 1] == 0.0 and feats["asp_cos"][1, 1] == 0.0
    assert np.isfinite(feats["rothermel_ros_head_log1p"][ok]).all()
    assert base["within_grid_rank_valid"].sum() == ok.sum()


def test_spatial_connected_folds_enforces_buffer():
    import pandas as pd

    df = pd.DataFrame([
        {"event_id": "A", "center_x_m": 0.0, "center_y_m": 0.0, "h300": 30, "w300": 30},
        {"event_id": "B", "center_x_m": 10000.0, "center_y_m": 0.0, "h300": 30, "w300": 30},
        {"event_id": "C", "center_x_m": 500000.0, "center_y_m": 0.0, "h300": 30, "w300": 30},
    ])
    folds = spatial_connected_folds(df, buffer_m=20000.0, n_folds=2, seed=2026)
    # A and B are closer than 20 km edge gap -> MUST share the same fold
    assert folds[0] == folds[1]


def test_eval_metrics_tie_safe_and_bootstrap():
    import pandas as pd

    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0])
    assert top_k_capture(y, np.ones_like(y), frac=0.20) == pytest.approx(0.20)
    assert top_k_capture(y, np.arange(10, 0, -1), frac=0.20) == pytest.approx(1.0)
    ece, bins = ece_10bin(np.array([0, 0, 1, 1]), np.array([0.0, 0.0, 1.0, 1.0]))
    assert ece == pytest.approx(0.0)
    assert len(bins) == 10
    d1 = pd.DataFrame({"event_id": ["e1", "e2", "e3"], "auc": [0.7, 0.8, 0.75]})
    d2 = pd.DataFrame({"event_id": ["e1", "e2", "e3"], "auc": [0.6, 0.65, 0.7]})
    res = paired_bootstrap_delta(d1, d2, "auc", n_boot=500, seed=2026)
    assert res["delta"] > 0 and res["lo"] > 0 and res["win_rate"] == 1.0


def test_locked_2024_guard_in_build_script():
    from scripts.p61_build_data import _assert_not_2024

    with pytest.raises(ValueError, match="2024"):
        _assert_not_2024("AZ3338011031820240727", 2024)
    with pytest.raises(ValueError, match="2024"):
        _assert_not_2024("CA1234520240101", 2019)
    with pytest.raises(ValueError, match="Alaska"):
        _assert_not_2024("AK6657114321520190709", 2019)


def test_default_selector_preserves_within_grid_rank_v1():
    g = _synthetic_grid()
    out = select_prevent_model(
        fuel_model_40=g["fuel_model_40"],
        slope_deg=g["slope_deg"],
        dead_fm_1h_pct=g["dead_fm_1h_pct"],
        wind_speed_ms=g["wind_speed_ms"],
        temperature_c=g["temperature_c"],
        precipitation_24h_mm=g["precip_24h_mm"],
    )
    assert out["model_id"] == "within_grid_rank_v1"
    assert out["ignition_probability"] is None
    assert out["conditional_score"] is None


def test_learned_model_offline_inference_and_ood_if_present():
    mdir = Path("artifacts/prevent_p61/models_clean/unet_core_sp")
    if not (mdir / "model_spec.json").is_file():
        pytest.skip("Experimental model not trained yet")
    mdl = LearnedPreventModel(mdir)
    assert not (set(mdl.features) & FORBIDDEN_LEAKAGE_FEATURES)
    g = _synthetic_grid()
    r1 = mdl.predict_grid(**g, resolution_m=100.0)
    r2 = mdl.predict_grid(**g, resolution_m=100.0)
    assert r1.ignition_probability is None
    np.testing.assert_allclose(r1.conditional_score, r2.conditional_score, atol=0.0, equal_nan=True)
    assert np.nanmin(r1.conditional_score) >= 0.0
    assert np.nanmax(r1.conditional_score) <= 1.0
    assert r1.ood_feature_fraction.shape == (16, 16)

    # Extreme OOD inputs must trigger ood_flag
    g_ood = _synthetic_grid()
    g_ood["temperature_c"][:] = 60.0
    g_ood["wind_speed_ms"][:] = 50.0
    g_ood["dead_fm_1h_pct"][:] = 85.0
    g_ood["elevation_m"][:] = 5500.0
    r_ood = mdl.predict_grid(**g_ood, resolution_m=100.0)
    assert np.nanmean(r_ood.ood_feature_fraction[r_ood.valid]) > np.nanmean(r1.ood_feature_fraction[r1.valid])

    # Non-monotone calibration rejection
    with pytest.raises(ValueError, match="Wrong shape|Expected"):
        mdl.predict_matrix(np.zeros((5, 3)))

    # Extended model must refuse 100 m core-only grids explicitly
    ext_dir = Path("artifacts/prevent_p61/models_clean/unet_ext_sp")
    if (ext_dir / "model_spec.json").is_file():
        mdl_ext = LearnedPreventModel(ext_dir)
        with pytest.raises(ValueError, match="extended sub-grid"):
            mdl_ext.predict_grid(**g, resolution_m=100.0)


def test_phase6_json_example_if_present():
    p = Path("integration/mocks/phase61/prevent_unet_core_sp_example.json")
    if not p.is_file():
        pytest.skip("Release packaging not run yet")
    obj = json.loads(p.read_text(encoding="utf-8"))
    assert obj["ignition_probability"] is None
    assert obj["extension_version"] == "phase61_prevent_v1"
    assert sum(obj["risk_class_counts"].values()) == 4096
    assert "NOT unconditional ignition" in obj["score_semantics"]


def test_100m_input_paths_handle_null_anchor_and_nested_windows(tmp_path):
    from scripts.p61_eval_100m import sample_input_paths

    compact = tmp_path / "compact"
    windows = tmp_path / "windows"
    compact.mkdir()
    windows.mkdir()
    compact_npz = compact / "pyrostack_event_g64x64_100m.npz"
    compact_npz.touch()
    actual_window = windows / "tile_1"
    actual_window.mkdir()
    window_npz = actual_window / "window.npz"
    window_npz.touch()

    path, metadata = sample_input_paths(float("nan"), "tile_1", "event", windows, compact)
    assert path == compact_npz
    assert metadata == compact_npz.with_suffix(".json")

    path, _ = sample_input_paths("(10, 20)", "tile_1", "event", windows, compact)
    assert path == window_npz
