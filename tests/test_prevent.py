from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fireline.predictive import environmental_vulnerability, FireDayProxy

ROOT = Path("artifacts/models/phase3_v1")
OUT = Path("reports/phase_3")


def grid():
    a = np.ones((2, 3))
    return dict(
        fuel_model_40=a * 101,
        slope_deg=10 * a,
        dead_fm_1h_pct=5 * a,
        wind_speed_ms=3 * a,
        temperature_c=20 * a,
        precipitation_24h_mm=a,
    )


def test_relative_ties_and_missing():
    g = grid()
    a = environmental_vulnerability(**g)
    assert a.ignition_probability is None
    assert (a.relative_percentile == 50).all()
    assert (a.sensitivity_points == 0).all()
    g["fuel_model_40"][0] = [99, 777, 91]
    g["temperature_c"][1, 0] = np.nan
    g["precipitation_24h_mm"][1, 1] = 0
    a = environmental_vulnerability(**g)
    assert a.valid.sum() == 2
    assert np.isnan(a.relative_percentile[~a.valid]).all()
    assert a.relative_percentile[1, 1] > a.relative_percentile[1, 2]
    assert a.sensitivity_points[1, 1] > 0
    with pytest.raises(ValueError):
        environmental_vulnerability(**g, valid_mask=np.zeros((2, 3), bool))
    g["wind_speed_ms"] = np.ones(3)
    with pytest.raises(ValueError):
        environmental_vulnerability(**g)


def test_lagged_calendar():
    df = pd.read_csv(OUT / "prevent_manifest.csv", parse_dates=["issue_day", "target"])
    assert (df.target - df.issue_day == pd.Timedelta(days=1)).all()
    assert df.groupby("region").target.nunique().tolist() == [121, 121]
    tr, ca, te, geo = [df[df.split == s] for s in ["train", "calibrate", "temporal", "transfer"]]
    assert tr.target.max() < ca.issue_day.min() and ca.target.max() < te.issue_day.min()
    assert te.target.tolist() == geo.target.tolist()
    assert not set(geo.region).intersection(pd.concat([tr, ca]).region)
    assert [len(d) for d in (tr, ca, te, geo)] == [49, 30, 40, 40]


def test_proxy_checkpoints():
    if not (ROOT / "prevent.json").exists():
        pytest.skip("Install the release archive")
    df = pd.read_csv(OUT / "prevent_predictions.csv")
    for k in ("logistic", "prevent_lightgbm", "prevent_xgboost", "logistic_weather"):
        proxy = FireDayProxy(ROOT, k)
        assert not set(proxy.features).intersection(["label", "target", "region", "split"])
        np.testing.assert_allclose(proxy.score(df), df[k], atol=1e-6)
        broken = df.copy()
        broken.loc[0, "ffmc"] = np.nan
        broken.loc[0, "temp_c"] = np.nan
        with pytest.raises(ValueError):
            proxy.score(broken)


def test_source_if_downloaded():
    from scripts.train_prevent import ARCHIVE, dataset

    if not ARCHIVE.exists():
        pytest.skip("UCI archive is optional for inference")
    df = dataset()
    assert df.iloc[0].temp_c == 29 and df.iloc[0].ffmc == 65.7
    pd.testing.assert_frame_equal(
        df, pd.read_csv(OUT / "prevent_manifest.csv", parse_dates=["target", "issue_day"])
    )
