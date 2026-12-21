"""Probability of a recorded estimated ODF start within a fixed 40 km study circle."""

from pathlib import Path
import json
import numpy as np
from scipy.special import expit

CENTERS = {
    "medford": [42.37, -122.87],
    "roseburg": [43.22, -123.35],
    "klamath": [42.23, -121.78],
    "bend": [44.06, -121.31],
    "pendleton": [45.67, -118.79],
    "eugene": [44.05, -123.09],
    "burns": [43.59, -119.05],
    "baker": [44.77, -117.83],
    "coos": [43.37, -124.22],
    "hillsboro": [45.52, -122.99],
}
HOLD = ("medford", "pendleton")
ROOT = Path("artifacts/models/phase5_v2")


def estimate(calendar, model=None, root=ROOT, raw=False):
    spec = json.loads((Path(root) / "odf.json").read_text())
    name = model or spec["selected"]
    m = spec[name]
    x = calendar[m["fields"]].to_numpy(dtype=float)
    if not np.isfinite(x).all():
        raise ValueError("Incomplete issue weather")
    if name == "lightgbm":
        import lightgbm as lgb

        z = lgb.Booster(model_file=str(Path(root) / "odf.txt")).predict(x, raw_score=True, num_threads=2)
    elif name == "xgboost":
        import xgboost as xgb

        b = xgb.Booster()
        b.load_model(Path(root) / "odf.ubj")
        b.set_param({"nthread": 2})
        z = b.inplace_predict(x, predict_type="margin")
    else:
        z = x @ np.asarray(m["beta"]) + m["bias"]
    a, b = m["cal"]
    if a <= 0:
        raise ValueError("Ranking reversal")
    return expit(z if raw else a * z + b)


def recorded_start(site, day, weather, root=ROOT):
    """Estimate one circle-day. Daily inputs must be issue-available and end on D-2."""
    import pandas as pd

    if site not in CENTERS:
        raise ValueError("Unsupported circle")
    day = pd.Timestamp(day)
    if day.tzinfo is not None or day != day.normalize():
        raise ValueError("Expected a local calendar date")
    expected = pd.date_range(end=day - pd.Timedelta(days=2), periods=30)
    if not weather.index.equals(expected):
        raise ValueError("Need the 30 local days ending D-2")
    w = weather[["T2M_MAX", "RH2M", "WS10M", "PRECTOTCORR"]]
    if (
        not np.isfinite(w.to_numpy()).all()
        or (w == -999).any().any()
        or not w.RH2M.between(0, 100).all()
        or (w[["WS10M", "PRECTOTCORR"]] < 0).any().any()
    ):
        raise ValueError("Missing or invalid weather")
    row = w.iloc[-1].to_dict()
    row.update(
        heat7=w.T2M_MAX.tail(7).mean(),
        rh7=w.RH2M.tail(7).mean(),
        rain7=w.PRECTOTCORR.tail(7).sum(),
        rain30=w.PRECTOTCORR.sum(),
        weekend=int(day.weekday() >= 5),
        sin=np.sin(day.dayofyear * 2 * np.pi / 365.25),
        cos=np.cos(day.dayofyear * 2 * np.pi / 365.25),
    )
    score = estimate(pd.DataFrame([row]), root=root)
    return dict(
        model_version="phase5_v2",
        data_origin="model_generated",
        target="odf_recorded_estimated_start",
        center_lat_lon=CENTERS[site],
        radius_km=40,
        site=site,
        day=str(day.date()),
        last_weather=str(expected[-1].date()),
        recorded_start_probability=float(score[0]),
        ignition_probability=None,
    )
