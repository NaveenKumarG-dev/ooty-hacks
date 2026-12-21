"""Versioned, prefix-consistent pixel calibration heads over frozen Phase 3 nets."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt
from scipy.special import expit
import torch
from fireline.predictive.inputs import HOURS, summaries, features, simulate
from fireline.predictive.forecast import Prediction, Predictor, cumulative

ROOT = Path("artifacts/models/phase51_v3")
MODES = ("direct_cal", "fusion", "joint", "adaptive")
LATER = ("single", "history")


def motion(current, previous):
    """Only adjacent observations, separated by 12 h. No future growth mask."""
    if (
        previous.shape != current.shape
        or not previous.any()
        or previous.dtype != bool
        or current.dtype != bool
    ):
        raise ValueError("Expected nonempty aligned boolean masks")
    recent = current & ~previous
    rate = np.log1p(recent.sum() / previous.sum())
    if not recent.any():
        return np.zeros((3, *current.shape))
    axis = np.argwhere(recent).mean(0) - np.argwhere(previous).mean(0)
    dist, idx = distance_transform_edt(~current, return_indices=True)
    align = np.einsum("i,ijk->jk", axis, np.indices(current.shape) - idx) / (
        max(np.linalg.norm(axis), 1) * np.maximum(dist, 1)
    )
    return np.stack([np.full(current.shape, rate), np.exp(-distance_transform_edt(~recent) / 5), align])


def design(mode, x, direct, guided=None, history=None):
    fields = [direct]
    if mode in MODES[1:]:
        fields.extend([guided, x[:, 24], x[:, 25]])
    if mode in LATER:
        fields.extend([x[:, 1], x[:, 2], x[:, 14]])
    if mode == "history":
        fields.extend(history.transpose(1, 0, 2, 3))
    return np.stack(fields, axis=-1)


def linear(x, b):
    return x @ np.asarray(b[:-1]) + b[-1]


def head(z, gate, seed, cfg):
    if len(z) > len(cfg["pixels"]) or len(z) != len(gate):
        raise ValueError("Unsupported forecast length")
    g = cumulative(np.array([expit(linear(r, b)) for r, b in zip(gate, cfg["event"])]))
    q = np.stack([expit(linear(r, b)) for r, b in zip(z, cfg["pixels"])])
    if cfg["conditional"]:
        q *= g[:, None, None]
    p = cumulative(q) * (~seed)
    return p, g


def decide(p, g, cfg):
    threshold, gate = np.asarray(cfg["cuts"][: len(p)]).T
    return np.logical_or.accumulate((p >= threshold[:, None, None]) & (g >= gate)[:, None, None], axis=0)


def raw_gate(base, x):
    m = base.models["logistic"]
    a = np.array([[r[k] for k in base.config["summary"]] for r in map(summaries, x)])
    return (a @ m["beta"] + m["intercept"])[:, None]


def later_gate(x, direct, history=None):
    fields = [direct.max((1, 2)), direct.mean((1, 2)), x[:, 21, 0, 0], x[:, 22].max((1, 2))]
    if history is not None:
        fields.append(history[:, 0, 0, 0])
    return np.stack(fields, axis=-1)


class Candidate:
    def __init__(self, mode="adaptive", root=ROOT, base="artifacts/models/phase3_v1"):
        self.mode = mode
        self.cfg = json.loads((Path(root) / "heads.json").read_text())[mode]
        self.base = Predictor(base)
        self.direct = self.base.load("direct_net")

    def predict(self, sc, wx, frp=None, hours=48, *, previous=None, previous_at=None, as_of=None):
        later = self.mode in LATER
        if (
            sc.resolution_m != 100
            or sc.time_step_min != 10
            or sc.initial_fire_mask.shape != (64, 64)
            or hours not in (HOURS[:3] if later else HOURS)
        ):
            raise ValueError("Invalid grid or horizon")
        hist = None
        if self.mode == "history":
            a, b = pd.Timestamp(previous_at), pd.Timestamp(as_of)
            if previous is None or a.tzinfo is None or b.tzinfo is None or b - a != pd.Timedelta(hours=12):
                raise ValueError("Need the observed footprint exactly 12 h before issue")
            hist = np.repeat(motion(sc.initial_fire_mask, previous)[None], hours // 12, axis=0)
        arr = (
            np.full((3, 64, 64), np.inf)
            if later
            else simulate(sc, [wx], self.base.config["physics"], hours)
        )
        if frp is None:
            frp = np.zeros((64, 64))
        x = np.stack([features(sc, wx, frp, arr, h) for h in HOURS if h <= hours])
        with torch.inference_mode():
            direct = self.direct(torch.from_numpy(x)).numpy()
            guided = None if later else self.base.models["guided_net"](torch.from_numpy(x)).numpy()
        u = later_gate(x, direct, hist) if later else raw_gate(self.base, x)
        p, g = head(design(self.mode, x, direct, guided, hist), u, x[0, 0] > 0, self.cfg)
        new = decide(p, g, self.cfg)
        q = np.clip(p, 1e-10, 1 - 1e-10)
        return Prediction(
            HOURS[: len(x)],
            g,
            p,
            new,
            new | (x[0, 0] > 0),
            -q * np.log2(q) - (1 - q) * np.log2(1 - q),
            self.mode,
        )
