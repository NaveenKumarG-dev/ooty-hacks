"""First-observation alternatives. Input preparation has no target or replay argument."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from scipy.special import expit, logit
from scipy.ndimage import distance_transform_edt
from fireline.predictive.network import ProgressionNet, block
from fireline.predictive.inputs import HOURS, DIRECT, features, summaries
from fireline.predictive.forecast import Prediction, cumulative

ROOT = Path("artifacts/models/phase52_v4")
EXTRA = ("detections", "line", "proximity", "vpd", "vpd_change", "phase")
NAMES = ("augment", "native", "context")


def deficit(t, td):
    """FAO-56 saturation relation in kPa with negative deficits floored at zero."""

    def sat(v):
        if not np.isfinite(v) or not -100 < v < 80:
            raise ValueError("Invalid temperature")
        return 0.6108 * np.exp(17.27 * v / (v + 237.3))

    return max(0.0, sat(t) - sat(td))


def context(issue, longitude, detections, line, history):
    t = pd.Timestamp(issue)
    if t.tzinfo is None or not np.isfinite(longitude) or not -180 <= longitude <= 180:
        raise ValueError("Missing location or UTC offset")
    t = t.tz_convert("UTC")
    if any(a.shape != (64, 64) or a.dtype != bool for a in (detections, line)):
        raise ValueError("Expected two issue-time boolean layers")
    if list(history.columns) != ["temperature_c", "dewpoint_c"]:
        raise ValueError("Expected temperature then dewpoint in Celsius")
    if not history.index.equals(pd.date_range(end=t, periods=7, freq="h")):
        raise ValueError("Expected seven hourly UTC rows ending at issue")
    v = deficit(*history.iloc[-1])
    old = deficit(*history.iloc[0])
    local = (t.hour + t.minute / 60 + longitude / 15) % 24
    dist = (
        np.exp(-distance_transform_edt(~detections) / 6.0)
        if detections.any()
        else np.zeros_like(detections)
    )
    return np.stack(
        [
            detections,
            line,
            dist,
            *[np.full((64, 64), v0) for v0 in (v / 3, (v - old) / 3, float(6 <= local < 18))],
        ]
    ).astype(np.float32)


def channels(x, extra):
    return np.concatenate([x[:, : len(DIRECT)], np.broadcast_to(extra, (len(x), *extra.shape))], axis=1)


def network(name):
    if name not in NAMES:
        raise ValueError(name)
    net = ProgressionNet(False)
    if name == "context":
        net.channels = len(DIRECT) + len(EXTRA)
        net.down = block(net.channels, 12)
    return net


def rotate(x, k):
    return torch.rot90(x, k, dims=(-2, -1))


def transform(x, k, mirror=False):
    """Rotate Cartesian east/north pairs along with the grid. Downwind is scalar."""
    z = rotate(x, k).clone()
    for i in (4, 12):
        east, north = z[:, i].clone(), z[:, i + 1].clone()
        for _ in range(k % 4):
            east, north = -north, east
        z[:, i], z[:, i + 1] = (-east if mirror else east), north
    return z.flip(-1) if mirror else z


def inverse(y, k, mirror):
    return rotate(y.flip(-1) if mirror else y, -k)


def logits(model, x):
    with torch.inference_mode():
        return torch.stack([inverse(model(transform(x, k)), k, False) for k in range(4)]).mean(0)


def descriptors(x, z, extended):
    # No cached physics features in the new event model.
    rows = []
    for a, b in zip(x, z):
        seed = a[0] > 0
        center = a[1] <= 0.25
        field = b[~seed]
        if not len(field):
            field = np.array([-20.0])
        row = [
            a[20, 0, 0],
            a[21, 0, 0],
            a[22].max(),
            a[22][seed].mean(),
            np.hypot(a[12], a[13])[center].mean(),
            *[a[i][center].mean() for i in (3, 7, 8, 9, 10, 11, 15, 16, 18, 19)],
            np.quantile(field, 0.99),
            np.log1p(expit(field).sum()),
        ]
        if extended:
            row.extend([a[23].sum() / seed.sum(), a[24].sum() / seed.sum(), *a[26:29, 0, 0]])
        rows.append(row)
    return np.asarray(rows, float)


def rank_cut(scores):
    """Maximize the ratio of expected intersection to expected union over prefixes."""
    s = np.sort(np.ravel(scores).astype(float))[::-1]
    if not len(s) or s[0] <= 0:
        return 1.0
    tp = np.cumsum(s)
    j = tp / (np.arange(1, len(s) + 1) + tp[-1] - tp)
    j[:-1][s[:-1] == s[1:]] = -1
    return float(s[np.argmax(j)])


def decode(x, z, cfg, rule):
    seed = x[0, 0] > 0
    a, b = cfg["cal"]
    p = cumulative(expit(a * z.astype(float) + b)) * (~seed)
    u = descriptors(x, z, cfg["name"] == "context")
    g = cumulative(expit(u @ cfg["beta"] + cfg["bias"]))
    if rule not in ("fixed", "rank", "open"):
        raise ValueError("Unknown mask rule")
    cut = np.array([rank_cut(q) if rule == "rank" else cfg["threshold"] for q in p])
    gate = 0 if rule == "open" else cfg["gate"]
    mask = np.logical_or.accumulate((p >= cut[:, None, None]) & (g >= gate)[:, None, None], axis=0)
    q = np.clip(p, 1e-10, 1 - 1e-10)
    ent = -q * np.log2(q) - (1 - q) * np.log2(1 - q)
    pred = Prediction(HOURS[: len(p)], g, p, mask, mask | seed, ent, cfg["name"] + "_" + rule)
    return pred, [(float(v), gate) for v in cut]


class Spread:
    def __init__(self, root=ROOT, name=None, rule=None):
        root = Path(root)
        spec = json.loads((root / "spread.json").read_text())
        self.name = name or spec["selected"]["name"]
        self.rule = rule or spec["selected"]["rule"]
        self.cfg = spec["models"][self.name]
        self.net = network(self.name)
        self.net.load_state_dict(
            torch.load(root / (self.name + ".pt"), map_location="cpu", weights_only=True)
        )
        self.net.eval()

    def run(self, sc, wx, frp, hours=48, *, extra=None):
        if (
            sc.resolution_m != 100
            or sc.time_step_min != 10
            or sc.initial_fire_mask.shape != (64, 64)
            or hours not in HOURS
        ):
            raise ValueError("Unsupported grid or lead")
        if frp is None or frp.shape != (64, 64) or not np.isfinite(frp).all():
            raise ValueError("Need issue FRP")
        arr = np.full((3, 64, 64), np.inf)
        x = np.stack([features(sc, wx, frp, arr, h) for h in HOURS if h <= hours])
        if self.name == "context":
            if extra is None or extra.shape != (6, 64, 64) or not np.isfinite(extra).all():
                raise ValueError("Need observed context")
            x = channels(x, extra).astype(np.float32)
        z = logits(self.net, torch.from_numpy(x)).numpy()
        return decode(x, z, self.cfg, self.rule)

    def predict(self, *args, **kwargs):
        return self.run(*args, **kwargs)[0]
