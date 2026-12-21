"""Relative environmental susceptibility only. No incident data or observed fire is required."""

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from scipy.special import expit
from scipy.stats import rankdata

from fireline.react.fuel_models import build_fuel_arrays


@dataclass(frozen=True)
class Vulnerability:
    relative_percentile: np.ndarray
    valid: np.ndarray
    factor_percentiles: dict[str, np.ndarray]
    sensitivity_points: np.ndarray
    ignition_probability: None = None
    model: str = "within_grid_rank_v1"


def environmental_vulnerability(
    *,
    fuel_model_40,
    slope_deg,
    dead_fm_1h_pct,
    wind_speed_ms,
    temperature_c,
    precipitation_24h_mm,
    valid_mask=None,
):
    """Within-grid midranks over mapped burnable cells. Supply only completed, issue-available fields."""
    arrays = [
        np.asarray(a, dtype=float)
        for a in (
            fuel_model_40,
            slope_deg,
            dead_fm_1h_pct,
            wind_speed_ms,
            temperature_c,
            precipitation_24h_mm,
        )
    ]
    fuel, slope, moisture, wind, temp, rain = arrays
    if fuel.ndim != 2 or any(a.shape != fuel.shape for a in arrays):
        raise ValueError("Require six matching 2D fields")
    ok = (
        np.isfinite(arrays).all(0)
        & (slope >= 0)
        & (slope < 90)
        & (moisture >= 0)
        & (wind >= 0)
        & (rain >= 0)
    )
    if valid_mask is not None:
        mask = np.asarray(valid_mask)
        if mask.shape != ok.shape or mask.dtype != bool:
            raise ValueError("Require matching boolean valid_mask")
        ok &= mask
    params, ok, _ = build_fuel_arrays(fuel, ok)
    if ok.sum() < 2:
        raise ValueError("Need at least two valid burnable cells")

    def percentile(v):
        out = np.full(ok.shape, np.nan)
        out[ok] = 100 * (rankdata(v[ok]) - 0.5) / ok.sum()
        return out

    factors = dict(
        heat=temp,
        dry_day=-rain,
        wind=wind * params["waf_default"],
        slope=slope,
        dryness=-moisture / np.maximum(params["mx_dead_pct"], 1),
        fine_load=params["load_1h_tac"] + params["load_lh_tac"] + params["load_lw_tac"],
    )
    ranks = {k: percentile(v) for k, v in factors.items()}
    total = sum(ranks.values())
    score = percentile(total)
    sensitivity = np.maximum.reduce([np.abs(percentile(total - v) - score) for v in ranks.values()])
    return Vulnerability(score, ok, ranks, sensitivity)


class FireDayProxy:
    """Reproduce the lagged UCI experiment. Scores are specific to the source fire-day label."""

    def __init__(self, root, model="logistic"):
        root = Path(root)
        spec = json.loads((root / "prevent.json").read_text())
        if spec["target"] != "uci547_next_day_fire_label":
            raise ValueError("Unexpected target")
        self.cfg = spec["models"][model]
        self.features = self.cfg["features"]
        self.kind = self.cfg["kind"]
        if self.kind == "lightgbm":
            import lightgbm as lgb

            self.tree = lgb.Booster(model_file=str(root / (model + ".txt")))
        elif self.kind == "xgboost":
            import xgboost as xgb

            self.tree = xgb.Booster()
            self.tree.load_model(root / (model + ".ubj"))
            self.tree.set_param({"nthread": 2})
        elif self.kind != "logistic":
            raise ValueError("Unexpected model")

    def score(self, completed_day, *, calibrated=True):
        """Rows of named features from day D only, for ranking day D+1."""
        x = np.asarray(completed_day[self.features], dtype=float)
        if x.ndim != 2 or not np.isfinite(x).all():
            raise ValueError("Require complete daily fields")
        if self.kind == "logistic":
            z = x @ self.cfg["beta"] + self.cfg["intercept"]
        elif self.kind == "lightgbm":
            z = self.tree.predict(x, raw_score=True, num_threads=2)
        else:
            z = self.tree.inplace_predict(x, predict_type="margin")
        a, b = self.cfg["cal"] if calibrated else (1, 0)
        return expit(a * z + b)
