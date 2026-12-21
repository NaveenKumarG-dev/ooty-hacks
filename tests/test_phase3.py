import numpy as np
import pytest

from fireline.predictive.inputs import features, overlap, project, CHANNELS
from scripts.build_phase3 import anchors, validate
from test_react_physics import _make_uniform_scenario, _make_uniform_weather


def test_locked_and_mismatched_id():
    for eid in ["CA12320240101", "../CA12320190309", "CA12320230101"]:
        with pytest.raises(ValueError):
            validate(dict(year=2019, split="train", cohort="wildfire_only", event_id=eid))


def test_native_subpixel_geometry():
    keep, m = overlap(np.array([-100.0, 50.0, 350.0, 6300.0]), 300, 0)
    assert keep.tolist() == [1, 2]
    assert np.allclose(m.sum(1), 1)
    # A 50 m x 50 m corner in a 300 m x 300 m cell.
    a = np.zeros((64, 64))
    a[0, 0] = 1
    assert project(a, m, m)[0, 0] == pytest.approx(1 / 36)
    assert project(a, m, m)[0, 1] == 0


def test_components_band_one():
    fire = np.eye(3, dtype=bool)
    fire[1, 1] = False
    assert anchors(fire, np.array([0, 20]), np.array([0, 20]), (5, 5, 15, 15)) == [(0, 0), (2, 2)]


def test_prior_right_censoring():
    t = np.full((3, 64, 64), np.inf)
    s = _make_uniform_scenario()
    w = _make_uniform_weather()
    a = features(s, w, np.zeros((64, 64)), t, 12)
    t[:] = 721
    b = features(s, w, np.zeros((64, 64)), t, 12)
    np.testing.assert_array_equal(a, b)
    assert a.shape == (len(CHANNELS), 64, 64)
    assert np.isfinite(a).all()


def test_temporal_gate():
    from fireline.predictive.forecast import history_safe

    init = np.array([[True, False]])
    p = np.array([[[0, 0.6]], [[0, 0.2]], [[0, 0.1]]])
    new, total = history_safe(init, p, 0.5, [False, True, True])
    assert total[:, 0, 0].all() and not new[:, 0, 0].any()
    assert new[:, 0, 1].tolist() == [False, True, True]


def test_offline_react_checkpoint(tmp_path):
    from pathlib import Path
    import torch
    from fireline.predictive.forecast import Predictor

    torch.set_num_threads(2)
    with pytest.raises(FileNotFoundError):
        Predictor(tmp_path)
    root = Path("artifacts/models/phase3_v1")
    if not (root / "config.json").exists():
        pytest.skip("Install the release archive")
    p = Predictor(root, all_models=True)
    a = p.predict(_make_uniform_scenario(), _make_uniform_weather(), hours=24)
    b = Predictor(root).predict(_make_uniform_scenario(), _make_uniform_weather(), hours=12)
    assert a.hours == (12, 24)
    assert (a.cumulative_mask[1] >= a.cumulative_mask[0]).all()
    assert (a.new_burn_probability[1] >= a.new_burn_probability[0]).all()
    assert np.allclose(a.new_burn_probability[0], b.new_burn_probability[0], atol=1e-5)
    assert np.allclose(a.growth_probability[0], b.growth_probability[0])
    assert (a.uncertainty <= 1).all() and (a.uncertainty >= 0).all()


def test_no_incident_leakage():
    import pandas as pd

    df = pd.read_csv("reports/phase_3/samples.csv")
    assert df.groupby("event_id").split.nunique().max() == 1
    assert df.groupby("event_id").fold.nunique().max() == 1
    assert set(df.year) == {2019, 2023}
    assert (pd.to_datetime(df.issue) == pd.to_datetime(df.weather)).all()
    assert (pd.to_datetime(df.target) - pd.to_datetime(df.issue) == pd.to_timedelta(df.h, unit="h")).all()
    assert df.groupby(["split", "cohort"]).event_id.nunique().tolist() == [174, 85, 178]


def test_future_corruption_and_missing_inputs():
    from types import SimpleNamespace as Record
    from fireline.predictive.forecast import from_canonical

    times = ["2019-01-01T00:00Z", "2019-01-01T01:00Z"]
    sp = Record(
        height=64,
        width=64,
        resolution_m=100,
        transform=(100, 0, 0, 0, -100, 6400),
        bounds=(0, 0, 6400, 6400),
        crs="EPSG:5070",
    )
    meta = Record(
        spatial=sp,
        forecast_issue_time_utc=None,
        fire_timestamps_utc=times,
        weather_timestamps_utc=times,
        static_channels=["elevation_m", "slope_deg", "fuel_model_40"],
        fire_channels=["fire_area", "frp_w_m2"],
        weather_channels=[
            "wind_speed_ms",
            "wind_dir_deg",
            "dead_fm_1h_pct",
            "dead_fm_10h_pct",
            "dead_fm_100h_pct",
            "live_herb_fm_pct",
            "live_woody_fm_pct",
        ],
    )
    sample = Record(metadata=meta)
    for name, shape in [("static", (3,)), ("fire", (2, 2)), ("weather", (2, 7))]:
        setattr(sample, name + "_data", np.ones((*shape, 64, 64)))
        setattr(sample, name + "_valid_mask", np.ones((*shape, 64, 64), bool))
    before = from_canonical(sample, times[0])
    sample.fire_data[1] = 0
    sample.weather_data[1] = np.nan
    after = from_canonical(sample, times[0])
    for a, b in zip(before[:2], after[:2]):
        for k, v in vars(a).items():
            np.testing.assert_equal(v, getattr(b, k))
    np.testing.assert_array_equal(before[2], after[2])
    sample.weather_valid_mask[0, 0] = False
    with pytest.raises(ValueError, match="wind_speed_ms"):
        from_canonical(sample, times[0])


def test_packaged_inference(tmp_path):
    from pathlib import Path
    import zipfile, hashlib, json
    from fireline.predictive import Predictor, FireDayProxy
    import torch

    torch.set_num_threads(2)
    archive = Path("releases/phase3_v1.zip")
    expected = json.loads(Path("reports/phase_3/release.json").read_text())
    frozen = json.loads(Path("reports/phase_3/react_freeze.json").read_text())
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected["sha256"]
    assert frozen.items() <= expected["files"].items()
    with zipfile.ZipFile(archive) as z:
        for k, digest in expected["files"].items():
            data = z.read("phase3_v1/" + k)
            assert hashlib.sha256(data).hexdigest() == digest
            if "/" not in k:
                (tmp_path / k).write_bytes(data)
    engine = Predictor(tmp_path, all_models=True)
    weather = _make_uniform_weather()
    sc = _make_uniform_scenario()
    result = engine.predict(sc, weather, hours=48)
    assert len(result.hours) == 4 and result.cumulative_mask[:, sc.initial_fire_mask].all()
    assert not (result.cumulative_mask[:-1] & ~result.cumulative_mask[1:]).any()
    assert np.all(np.diff(result.growth_probability) >= 0)
    assert FireDayProxy(tmp_path).features[-1] == "dmc"
    weather.wind_speed_ms = None
    with pytest.raises(ValueError, match="wind_speed_ms"):
        engine.predict(sc, weather)
    (tmp_path / "config.json").write_text('{"version":"unknown"}')
    with pytest.raises(ValueError, match="schema"):
        Predictor(tmp_path)
