"""Separate candidate loader. Never overwrites phase3_v1 selections."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
import torch
from scipy.special import expit
from fireline.predictive.forecast import Prediction, Predictor, cumulative, from_canonical
from fireline.predictive.inputs import HOURS, simulate, features, summaries
from fireline.predictive.network import ProgressionNet

ROOT = Path("artifacts/models/phase5_v2")


def architecture(kind):
    net = ProgressionNet(kind in ("fixed", "fusion"))
    if kind == "fusion":
        net.guided = False  # keep the 28 input channels but learn the offset
    return net


def assemble(raw, growth, initial, cfg):
    a, b = cfg["cal"]
    q = expit(a * raw + b)
    pooled = 1 - np.cumprod(1 - q, axis=0) if cfg["kind"] == "hazard" else cumulative(q)
    return pooled * growth[:, None, None] ** cfg["power"] * (~initial)


class Refined:
    def __init__(self, root=ROOT, variant=None):
        root = Path(root)
        config = json.loads((root / "spatial.json").read_text())
        self.name = variant or config["selected"]
        self.cfg = (
            json.loads((root / "hazard.json").read_text())
            if self.name == "hazard"
            else config["variants"][self.name]
        )
        self.physics = config["physics"]
        self.net = architecture(self.cfg["kind"])
        self.net.load_state_dict(
            torch.load(root / (self.name + ".pt"), map_location="cpu", weights_only=True)
        )
        self.net.eval()

    def predict(self, scenario, weather, frp=None, hours=48, *, forecast=None, issued=None, as_of=None):
        if (
            hours not in HOURS
            or scenario.initial_fire_mask.shape != (64, 64)
            or scenario.resolution_m != 100
            or scenario.time_step_min != 10
        ):
            raise ValueError("Invalid domain")
        series = [weather]
        mode = "issue_persistence"
        if forecast is not None:
            if (
                issued is None
                or as_of is None
                or pd.Timestamp(issued).tzinfo is None
                or pd.Timestamp(as_of).tzinfo is None
                or pd.Timestamp(issued) > pd.Timestamp(as_of)
            ):
                raise ValueError("Forecast unavailable at issue")
            expected = pd.date_range(pd.Timestamp(as_of), periods=hours, freq="h")
            if any(t not in forecast for t in expected):
                raise ValueError("Missing forecast lead")
            series = [forecast[t] for t in expected]
            mode = "supplied_hourly_forecast"
        if frp is None:
            frp = np.zeros((64, 64))
        arr = simulate(scenario, series, self.physics, hours)
        x = np.stack([features(scenario, weather, frp, arr, h) for h in HOURS if h <= hours])
        with torch.inference_mode():
            raw = self.net(torch.from_numpy(x)).numpy()
        cfg = self.cfg
        table = pd.DataFrame([summaries(v) for v in x])
        g = cumulative(expit(table[cfg["fields"]].to_numpy() @ cfg["beta"] + cfg["bias"]))
        init = scenario.initial_fire_mask.astype(bool)
        p = assemble(raw, g, init, cfg)
        new = p >= cfg["threshold"]
        z = np.clip(p, 1e-10, 1 - 1e-10)
        return Prediction(
            HOURS[: len(x)],
            g,
            p,
            new,
            new | init,
            -z * np.log2(z) - (1 - z) * np.log2(1 - z),
            self.name,
            mode,
        )

    def predict_canonical(self, sample, issue_time, hours=48, **kwargs):
        return self.predict(*from_canonical(sample, issue_time), hours=hours, as_of=issue_time, **kwargs)


def predictor(version="phase3_v1", root=None):
    if version == "phase3_v1":
        return Predictor(root or "artifacts/models/phase3_v1")
    if version == "phase5_v2":
        return Refined(root or ROOT)
    raise ValueError("Unknown model version")
