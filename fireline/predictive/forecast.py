"""Offline issue-time REACT. No dependency on a future perimeter, observation mask or weather sequence."""

from dataclasses import dataclass
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from fireline.react.environment import WeatherState, SimulationScenario
from fireline.predictive.inputs import CHANNELS, DIRECT, HOURS, prior_logit, summaries, features, simulate


def cumulative(p):
    if not np.isfinite(p).all():
        raise ValueError("Nonfinite prediction")
    return np.maximum.accumulate(np.clip(p, 0, 1), axis=0)


def history_safe(initial, probability, threshold, gate):
    added = (cumulative(probability) >= threshold) & np.asarray(gate)[:, None, None]
    added = np.logical_or.accumulate(added, axis=0) & ~initial
    return added, added | initial


@dataclass(frozen=True)
class Prediction:
    hours: tuple
    growth_probability: np.ndarray
    new_burn_probability: np.ndarray
    new_burn_mask: np.ndarray
    cumulative_mask: np.ndarray
    uncertainty: np.ndarray
    model: str
    weather_mode: str = "issue_persistence"


def from_canonical(sample, issue_time):
    """Require an observed fire band at issue. Weather defaults only apply within partially valid fields."""
    from fireline.react.benchmark import grid_north_offset

    m = sample.metadata
    sp = m.spatial
    if (
        (sp.height, sp.width, sp.resolution_m) != (64, 64, 100)
        or tuple(sp.transform[:2]) != (100, 0)
        or tuple(sp.transform[3:5]) != (0, -100)
    ):
        raise ValueError("Resample to a north-up 64x64 100 m grid first")
    issue = pd.to_datetime(issue_time, utc=True)
    if m.forecast_issue_time_utc and issue > pd.to_datetime(m.forecast_issue_time_utc, utc=True):
        raise ValueError("Issue exceeds available forecast information")
    ft = pd.to_datetime(m.fire_timestamps_utc, utc=True)
    wt = pd.to_datetime(m.weather_timestamps_utc, utc=True)
    if not wt.is_monotonic_increasing or not wt.is_unique or not ft.is_unique or issue not in ft:
        raise ValueError("Expected unique times and a fire observation at issue")
    i = ft.get_loc(issue)
    j = wt.searchsorted(issue, side="right") - 1
    if j < 0 or issue - wt[j] >= pd.Timedelta(hours=1):
        raise ValueError("No current issue-time weather")

    def get(group, name, default=0.0, optional=False):
        channels = getattr(m, group + "_channels")
        if name not in channels:
            if optional:
                return np.full((64, 64), default, np.float32)
            raise ValueError("Missing " + name)
        index = (channels.index(name),)
        if group != "static":
            index = (j if group == "weather" else i,) + index
        a = getattr(sample, group + "_data")[index]
        valid = getattr(sample, group + "_valid_mask")[index] & np.isfinite(a)
        if a.shape != (64, 64) or (not optional and not valid.any()):
            raise ValueError("Invalid " + name)
        return np.where(valid, a, default).astype(np.float32)

    elev = get("static", "elevation_m", np.nan)
    slope = get("static", "slope_deg", np.nan)
    sc = SimulationScenario(
        np.nan_to_num(elev),
        np.nan_to_num(slope),
        get("static", "aspect_deg", np.nan, True),
        get("static", "fuel_model_40", 99),
        get("fire", "fire_area") > 0,
        np.isfinite(elev) & np.isfinite(slope),
        get("static", "canopy_cover_pct", 0, True),
    )
    direction = "wind_dir_from_deg" if "wind_dir_from_deg" in m.weather_channels else "wind_dir_deg"
    wd = (get("weather", direction) + grid_north_offset(sp.bounds, sp.crs)) % 360
    weather = WeatherState(
        get("weather", "wind_speed_ms"),
        wd,
        *(
            get("weather", n, d)
            for n, d in zip(
                (
                    "dead_fm_1h_pct",
                    "dead_fm_10h_pct",
                    "dead_fm_100h_pct",
                    "live_herb_fm_pct",
                    "live_woody_fm_pct",
                ),
                (10, 12, 14, 100, 100),
            )
        ),
    )
    return sc, weather, get("fire", "frp_w_m2", 0, True)


class Predictor:
    def __init__(self, root, all_models=False):
        self.root = Path(root)
        self.config = json.loads((self.root / "config.json").read_text())
        if self.config["version"] != "phase3_v1" or tuple(self.config["channels"]) != CHANNELS:
            raise ValueError("Prediction schema mismatch")
        self.event = self.config["growth"]
        self.spatial = self.config["spatial"]
        self.models = {}
        for name in self.config["parameters"]:
            if all_models or name in (self.event, self.spatial):
                self.models[name] = self.load(name)

    def load(self, name):
        if name == "logistic":
            return json.loads((self.root / "logistic.json").read_text())
        if name == "xgboost":
            import xgboost as xgb

            b = xgb.Booster()
            b.load_model(self.root / "xgboost.ubj")
            b.set_param({"nthread": 2})
            return b
        if name.endswith("net"):
            import torch
            from fireline.predictive.network import ProgressionNet

            m = ProgressionNet(name.startswith("guided"))
            m.load_state_dict(torch.load(self.root / (name + ".pt"), map_location="cpu", weights_only=True))
            return m.eval()
        import lightgbm as lgb

        return lgb.Booster(model_file=str(self.root / (name + ".txt")))

    def probabilities(self, x):
        """Single tile, in chronological order. Never pool across incident boundaries."""
        feat = np.array([[s[k] for k in self.config["summary"]] for s in map(summaries, x)])
        probs = {}
        for name, m in self.models.items():
            if name == "logistic":
                z = feat @ np.asarray(m["beta"]) + m["intercept"]
            elif name == "xgboost":
                z = m.inplace_predict(feat, predict_type="margin")
            elif name == "lightgbm":
                z = m.predict(feat, raw_score=True, num_threads=2)
            elif name.endswith("tree"):
                n = len(CHANNELS if name.startswith("guided") else DIRECT)
                mat = np.moveaxis(x[:, :n], 1, -1).reshape(-1, n)
                z = m.predict(mat, raw_score=True, num_threads=2).reshape(-1, 64, 64)
                if name.startswith("guided"):
                    z += prior_logit(x)
            else:
                import torch

                with torch.inference_mode():
                    z = m(torch.from_numpy(x)).numpy()
            a, b = self.config["parameters"][name]["cal"]
            p = cumulative(expit(a * z + b))
            if p.ndim == 3:
                p[:, x[0, 0] > 0] = 0
            probs[name] = p
        return probs

    def result(self, x, probs):
        config = self.config["parameters"]
        p = probs[self.spatial]
        growth = probs[self.event]
        new, total = history_safe(
            x[0, 0] > 0, p, config[self.spatial]["threshold"], growth >= config[self.event]["threshold"]
        )
        q = np.clip(p.astype(float), 1e-9, 1 - 1e-9)
        entropy = -(q * np.log2(q) + (1 - q) * np.log2(1 - q))
        return Prediction(HOURS[: len(x)], growth, p, new, total, entropy, self.event + "+" + self.spatial)

    def predict(self, scenario, weather, frp=None, hours=48):
        if (
            hours not in HOURS
            or scenario.time_step_min != 10
            or scenario.resolution_m != 100
            or scenario.initial_fire_mask.shape != (64, 64)
        ):
            raise ValueError("Expected standard grid, tick and native forecast horizons")
        if not scenario.initial_fire_mask.any():
            raise ValueError("Expected an observed seed")
        for k in (
            "wind_speed_ms",
            "wind_dir_from_deg",
            "dead_fm_1h_pct",
            "dead_fm_10h_pct",
            "dead_fm_100h_pct",
            "live_herb_fm_pct",
            "live_woody_fm_pct",
        ):
            a = getattr(weather, k, None)
            if np.shape(a) != (64, 64) or not np.isfinite(a).all():
                raise ValueError("Missing or invalid " + k)
        if frp is not None and (np.shape(frp) != (64, 64) or not np.isfinite(frp).all()):
            raise ValueError("Invalid FRP")
        if frp is None:
            frp = np.zeros((64, 64))
        arr = simulate(scenario, [weather], self.config["physics"], hours)
        x = np.stack([features(scenario, weather, frp, arr, h) for h in HOURS if h <= hours])
        return self.result(x, self.probabilities(x))

    def predict_canonical(self, sample, issue_time, hours=48):
        return self.predict(*from_canonical(sample, issue_time), hours=hours)
