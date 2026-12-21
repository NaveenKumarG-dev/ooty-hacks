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
